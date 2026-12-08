#!/usr/bin/env bash
# Prepara um clipe (Google Flow ou gravação de tela) para o site:
# corta, tira o áudio, reduz para 24 quadros por segundo, codifica em MP4 (H.264) e WebM (VP9)
# e salva o primeiro quadro como pôster WebP. Recusa o resultado se passar do orçamento de peso.
#
# uso: ferramentas/codificar.sh <entrada> <slug> [--inicio s] [--duracao s] [--largura px] [--fusao s]
#
#   --inicio   segundo onde o trecho começa (padrão 0)
#   --duracao  duração do trecho em segundos (obrigatória com --fusao)
#   --largura  largura final em pixels (padrão 1280; use 720 para topo-celular)
#   --fusao    funde os últimos s segundos com o começo, para o laço não ter salto
#
# Saída: assets/video/<slug>.mp4, assets/video/<slug>.webm, assets/cenas/<slug>-poster.webp
# Variáveis: FFMPEG (padrão "ffmpeg"), DESTINO (padrão: raiz do repositório).

set -euo pipefail

uso() {
  echo "uso: $0 <entrada> <slug> [--inicio s] [--duracao s] [--largura px] [--fusao s]" >&2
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
while [ $# -gt 0 ]; do
  [ $# -ge 2 ] || uso  # toda opção leva um valor
  case $1 in
    --inicio) INICIO=$2 ;;
    --duracao) DURACAO=$2 ;;
    --largura) LARGURA=$2 ;;
    --fusao) FUSAO=$2 ;;
    *) uso ;;
  esac
  shift 2
done

[[ $SLUG =~ ^[a-z-]+$ ]] || erro "o slug deve ter só letras minúsculas e hífen (ex.: restaurante, topo-celular): $SLUG"
[ -z "$FUSAO" ] || [ -n "$DURACAO" ] || erro "--fusao precisa de --duracao (o tamanho do trecho)"
[[ $LARGURA =~ ^[0-9]+$ ]] || erro "--largura deve ser um número de pixels: $LARGURA"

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
if [ -n "$FUSAO" ]; then
  # corpo = [F, D]; o fim do corpo se dissolve no começo [0, F]: o último quadro vira o primeiro.
  FIM_DO_CORPO=$(awk "BEGIN { print $DURACAO - 2 * $FUSAO }")
  awk "BEGIN { exit !($FIM_DO_CORPO > 0) }" || erro "--fusao deve ser menor que metade de --duracao"
  FILTRO=(-filter_complex "[0:v]split[a][b];[a]trim=start=$FUSAO,setpts=PTS-STARTPTS[corpo];[b]trim=end=$FUSAO,setpts=PTS-STARTPTS[inicio];[corpo][inicio]xfade=transition=fade:duration=$FUSAO:offset=$FIM_DO_CORPO,$ESCALA[v]" -map "[v]")
else
  FILTRO=(-vf "$ESCALA")
fi

"$FFMPEG" -hide_banner -loglevel error -y "${CORTE[@]}" -i "$ENTRADA" "${FILTRO[@]}" -an \
  -c:v libx264 -preset slow -crf 28 -profile:v high -movflags +faststart "$MP4"
# o WebM sai da mesma entrada filtrada, não do MP4 já comprimido (evita perder qualidade duas vezes)
"$FFMPEG" -hide_banner -loglevel error -y "${CORTE[@]}" -i "$ENTRADA" "${FILTRO[@]}" -an \
  -c:v libvpx-vp9 -b:v 0 -crf 40 -row-mt 1 -deadline good "$WEBM"
"$FFMPEG" -hide_banner -loglevel error -y -i "$MP4" -frames:v 1 -c:v libwebp -quality 72 "$POSTER"

ESTOURO=0
for arquivo in "$MP4" "$WEBM"; do
  tamanho=$(stat -c %s "$arquivo")
  echo "$(basename "$arquivo"): $((tamanho / 1000)) KB (limite $((LIMITE / 1000)) KB)"
  [ "$tamanho" -le "$LIMITE" ] || ESTOURO=1
done
tamanho=$(stat -c %s "$POSTER")
echo "$(basename "$POSTER"): $((tamanho / 1000)) KB (limite $((LIMITE_POSTER / 1000)) KB)"
[ "$tamanho" -le "$LIMITE_POSTER" ] || ESTOURO=1
[ "$ESTOURO" -eq 0 ] || erro "passou do orçamento: encurte o trecho (--duracao) ou reduza --largura" 4
