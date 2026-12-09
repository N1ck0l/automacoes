#!/usr/bin/env bash
# Prepara um clipe (Google Flow ou gravação de tela) para o site:
# corta, tira o áudio, reduz para 24 quadros por segundo, codifica em MP4 (H.264) e WebM (VP9)
# e salva o primeiro quadro como pôster WebP. Recusa o resultado se passar do orçamento de peso.
#
# uso: ferramentas/codificar.sh <entrada> <slug> [--inicio s] [--duracao s] [--largura px] [--fusao s] [--foco x,y,l,a]...
#
#   --inicio   segundo onde o trecho começa (padrão 0)
#   --duracao  duração do trecho em segundos (obrigatória com --fusao)
#   --largura  largura final em pixels (padrão 1280)
#   --fusao    funde os últimos s segundos com o começo, para o laço não ter salto
#   --foco     área da tela de um aparelho, em frações do quadro (x,y,largura,altura de 0 a 1); pode repetir.
#              O MP4 gasta mais bits ali, onde há letra miúda, e menos no fundo desfocado.
#
# Qualidade: o MP4 sai no melhor degrau que couber em 3/4 do orçamento (do mais nítido para o mais leve);
# o último degrau é o de sempre (crf 28) e só é recusado se passar do orçamento inteiro.
# O pôster é o primeiro quadro da cena tratada, não do vídeo já comprimido.
#
# Saída: assets/video/<slug>.mp4, assets/video/<slug>.webm, assets/cenas/<slug>-poster.webp
# Variáveis: FFMPEG (padrão "ffmpeg"), DESTINO (padrão: raiz do repositório).

set -euo pipefail

uso() {
  echo "uso: $0 <entrada> <slug> [--inicio s] [--duracao s] [--largura px] [--fusao s] [--foco x,y,l,a]..." >&2
  exit 2
}
erro() { echo "erro: $1" >&2; exit "${2:-2}"; }

[ $# -ge 2 ] || uso
ENTRADA=$1
SLUG=$2
shift 2
INICIO=0
DURACAO=""
LARGURA=1280
FUSAO=""
FOCOS=()
while [ $# -gt 0 ]; do
  [ $# -ge 2 ] || uso  # toda opção leva um valor
  case $1 in
    --inicio) INICIO=$2 ;;
    --duracao) DURACAO=$2 ;;
    --largura) LARGURA=$2 ;;
    --fusao) FUSAO=$2 ;;
    --foco) FOCOS+=("$2") ;;
    *) uso ;;
  esac
  shift 2
done

[[ $SLUG =~ ^[a-z-]+$ ]] || erro "o slug deve ter só letras minúsculas e hífen (ex.: restaurante, topo-celular): $SLUG"
[ -z "$FUSAO" ] || [ -n "$DURACAO" ] || erro "--fusao precisa de --duracao (o tamanho do trecho)"
[[ $LARGURA =~ ^[0-9]+$ ]] || erro "--largura deve ser um número de pixels: $LARGURA"
for foco in ${FOCOS[@]+"${FOCOS[@]}"}; do
  [[ $foco =~ ^[0-9.]+,[0-9.]+,[0-9.]+,[0-9.]+$ ]] || erro "--foco é x,y,largura,altura em frações do quadro (ex.: 0.44,0.20,0.40,0.58): $foco"
  awk -F, '{ exit !($1 >= 0 && $2 >= 0 && $3 > 0 && $4 > 0 && $1 + $3 <= 1 && $2 + $4 <= 1) }' <<<"$foco" \
    || erro "--foco sai do quadro (x + largura e y + altura vão até 1): $foco"
done

FFMPEG=${FFMPEG:-ffmpeg}
command -v "$FFMPEG" >/dev/null 2>&1 || erro "ffmpeg não encontrado. Instale com: sudo apt install ffmpeg" 3
[ -f "$ENTRADA" ] || erro "arquivo de entrada não existe: $ENTRADA"

RAIZ=${DESTINO:-$(cd "$(dirname "$0")/.." && pwd)}
mkdir -p "$RAIZ/assets/video" "$RAIZ/assets/cenas"
MP4="$RAIZ/assets/video/$SLUG.mp4"
WEBM="$RAIZ/assets/video/$SLUG.webm"
POSTER="$RAIZ/assets/cenas/$SLUG-poster.webp"

# Orçamento (o mesmo de tests/test_midia.py)
case $SLUG in
  topo) LIMITE=1500000 ;;
  topo-celular) LIMITE=800000 ;;
  *) LIMITE=700000 ;;
esac
LIMITE_POSTER=90000

CORTE=(-ss "$INICIO")
[ -z "$DURACAO" ] || CORTE+=(-t "$DURACAO")
# O "visual do site", igual em toda cena: menos saturação, meios-tons puxando para o verde-menta,
# sombras um pouco mais frias e cantos mais escuros. Sem granulação aqui: ela pesaria no vídeo,
# e o site já põe a sua por cima, em CSS.
VISUAL="eq=contrast=1.07:saturation=0.86:gamma=0.97,colorbalance=rs=-0.04:gs=0.02:bs=0.03:rm=-0.04:gm=0.03:bm=0.02:rh=0.01:gh=0.02:bh=0,vignette=angle=PI/5"
ESCALA="scale=$LARGURA:-2:flags=lanczos,$VISUAL,fps=24,format=yuv420p"

# monta FILTRO; $1 = quanto o foco pesa (0 = sem foco; negativo = mais qualidade na área)
filtro() {
  local cadeia=$ESCALA foco x y l a
  if [ "$1" != 0 ]; then
    for foco in ${FOCOS[@]+"${FOCOS[@]}"}; do
      IFS=, read -r x y l a <<<"$foco"
      cadeia+=",addroi=x=iw*$x:y=ih*$y:w=iw*$l:h=ih*$a:qoffset=$1"
    done
  fi
  if [ -n "$FUSAO" ]; then
    # corpo = [F, D]; o fim do corpo se dissolve no começo [0, F]: o último quadro vira o primeiro.
    FILTRO=(-filter_complex "[0:v]split[a][b];[a]trim=start=$FUSAO,setpts=PTS-STARTPTS[corpo];[b]trim=end=$FUSAO,setpts=PTS-STARTPTS[inicio];[corpo][inicio]xfade=transition=fade:duration=$FUSAO:offset=$FIM_DO_CORPO,$cadeia[v]" -map "[v]")
  else
    FILTRO=(-vf "$cadeia")
  fi
}
if [ -n "$FUSAO" ]; then
  FIM_DO_CORPO=$(awk "BEGIN { print $DURACAO - 2 * $FUSAO }")
  awk "BEGIN { exit !($FIM_DO_CORPO > 0) }" || erro "--fusao deve ser menor que metade de --duracao"
fi

# Escada do MP4, do mais nítido para o mais leve: "crf foco teto". Vale o primeiro degrau que cabe no teto.
ALVO=$((LIMITE * 3 / 4))
if [ ${#FOCOS[@]} -gt 0 ]; then
  DEGRAUS=("24 -0.2 $ALVO" "26 -0.2 $ALVO" "28 -0.2 $ALVO" "28 -0.12 $LIMITE" "28 -0.06 $LIMITE" "28 0 $LIMITE")
else
  DEGRAUS=("24 0 $ALVO" "26 0 $ALVO" "28 0 $LIMITE")
fi
for degrau in "${DEGRAUS[@]}"; do
  read -r CRF FOCO TETO <<<"$degrau"
  filtro "$FOCO"
  "$FFMPEG" -hide_banner -loglevel error -y "${CORTE[@]}" -i "$ENTRADA" "${FILTRO[@]}" -an \
    -c:v libx264 -preset slow -crf "$CRF" -profile:v high -movflags +faststart "$MP4"
  [ "$(stat -c %s "$MP4")" -gt "$TETO" ] || break
done
QUALIDADE_MP4="crf $CRF"
[ "$FOCO" = 0 ] || QUALIDADE_MP4+=", foco $FOCO"

# o WebM é a reserva para navegador sem H.264: sai da mesma cena tratada, sem foco (o VP9 não o aplica neste modo)
filtro 0
"$FFMPEG" -hide_banner -loglevel error -y "${CORTE[@]}" -i "$ENTRADA" "${FILTRO[@]}" -an \
  -c:v libvpx-vp9 -b:v 0 -crf 40 -row-mt 1 -deadline good "$WEBM"
# pôster: o primeiro quadro da cena tratada, na melhor qualidade que cabe no orçamento
for QUALIDADE_POSTER in 88 82 76 70 64 58; do
  "$FFMPEG" -hide_banner -loglevel error -y "${CORTE[@]}" -i "$ENTRADA" "${FILTRO[@]}" -frames:v 1 -c:v libwebp -quality "$QUALIDADE_POSTER" "$POSTER"
  [ "$(stat -c %s "$POSTER")" -gt "$LIMITE_POSTER" ] || break
done

ESTOURO=0
for arquivo in "$MP4" "$WEBM"; do
  tamanho=$(stat -c %s "$arquivo")
  qualidade=$QUALIDADE_MP4
  [ "$arquivo" = "$MP4" ] || qualidade="crf 40"
  echo "$(basename "$arquivo"): $((tamanho / 1000)) KB (limite $((LIMITE / 1000)) KB, $qualidade)"
  [ "$tamanho" -le "$LIMITE" ] || ESTOURO=1
done
tamanho=$(stat -c %s "$POSTER")
echo "$(basename "$POSTER"): $((tamanho / 1000)) KB (limite $((LIMITE_POSTER / 1000)) KB, qualidade $QUALIDADE_POSTER)"
[ "$tamanho" -le "$LIMITE_POSTER" ] || ESTOURO=1
[ "$ESTOURO" -eq 0 ] || erro "passou do orçamento: encurte o trecho (--duracao) ou reduza --largura" 4
