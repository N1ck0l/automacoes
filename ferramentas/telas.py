#!/usr/bin/env python3
"""Põe capturas reais nas telas verde-menta de uma cena (vídeo ou imagem), ou apaga a tela.

uso: telas.py <entrada> <saida> --tela X0,Y0,X1,Y1 <captura[@desfoque]|gravacao.mp4|apagada> [--tela ...]

A caixa X0,Y0,X1,Y1 (em pixels da entrada) diz onde procurar a tela. Dentro dela, o que é verde-menta
claro é tela; os quatro cantos dessa área viram os cantos da captura, em perspectiva. O que está na frente
da tela (um dedo, um reflexo branco) não é menta e fica como está. No vídeo de câmera parada, os cantos são
os mesmos do começo ao fim; se a tela se move (celular na mão), passam por uma mediana móvel, para não tremer.

Com oito números (X1,Y1,...,X4,Y4, do canto de cima à esquerda, no sentido do relógio), os cantos são
esses e a troca vale para tudo dentro deles, menta ou não: serve para um quadro de parede.
"captura.png@3" desfoca a captura em 3 px, para uma tela fora de foco na cena. A captura também pode ser um
vídeo (uma gravação do sistema em uso): ela anda junto com a cena e, se for mais curta, para no último quadro.

Entrada .mp4 sai .mp4 quase sem perda (para depois passar pelo codificar.sh); imagem sai imagem.
Precisa de numpy e Pillow (e ffmpeg para vídeo). Saída 2: uso; 3: caixa sem tela menta.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

JANELA = 3  # quadros da mediana móvel dos cantos: tira o tremor de um quadro sem atrasar um celular que se move
VIDEOS = (".mp4", ".mov", ".webm")
PARADA = 1.5  # px: se os cantos variam menos que isso na maior parte do vídeo, a câmera está parada


def erro(mensagem, codigo=2):
    print(f"telas.py: {mensagem}", file=sys.stderr)
    sys.exit(codigo)


def chave_menta(px):
    """0 a 1: quanto o pixel parece a tela verde-menta (clara, com o verde bem acima do vermelho e não abaixo
    do azul). Papel bege e madeira têm o vermelho perto do verde, então ficam de fora."""
    r, g, b = px[..., 0], px[..., 1], px[..., 2]
    verde = np.minimum(g - r, g - b + 15)
    luz = 0.299 * r + 0.587 * g + 0.114 * b
    return np.clip((verde - 6) / 10, 0, 1) * np.clip((luz - 70) / 25, 0, 1)


def cantos(chave, caixa):
    """Cantos (sup. esq., sup. dir., inf. dir., inf. esq.) da tela menta dentro da caixa, ou None."""
    if len(caixa) == 8:
        return np.array(caixa, float).reshape(4, 2)
    x0, y0, x1, y1 = caixa
    area = chave[y0:y1, x0:x1] > 0.5
    if area.sum() < 50:
        return None
    tela = mancha_maior(area)
    if tela.sum() < 50:
        return None
    quad = quadrilatero(casco(tela))
    return None if quad is None else quad + (x0, y0)


def mancha_maior(area):
    """Só a maior mancha menta da caixa (a tela). Tecla ou parede refletindo o verde é mancha solta e fica de fora."""
    limpa = Image.fromarray(area.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    passo = max(1, max(area.shape) // 200)  # a busca é numa cópia pequena: rápida, e o resultado volta ao tamanho cheio
    pequena = limpa.resize((max(1, area.shape[1] // passo), max(1, area.shape[0] // passo)), Image.BOX).point(lambda v: 255 if v > 127 else 0)
    cheia = np.asarray(pequena) > 0
    if not cheia.any():
        return np.zeros_like(area)
    # semente no miolo da maior mancha: o ponto mais claro da cópia bem desfocada
    borrada = np.asarray(pequena.filter(ImageFilter.GaussianBlur(max(2, min(pequena.size) // 10))), float) * cheia
    y, x = np.unravel_index(borrada.argmax(), borrada.shape)
    ImageDraw.floodfill(pequena, (int(x), int(y)), 128)
    mancha = Image.fromarray(((np.asarray(pequena) == 128) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))
    mancha = mancha.resize((area.shape[1], area.shape[0]), Image.NEAREST)
    if passo > 1:
        mancha = mancha.filter(ImageFilter.MaxFilter(2 * passo + 1))
    return (np.asarray(mancha) > 0) & (np.asarray(limpa) > 0)


def casco(tela):
    """Casco convexo da mancha (no sentido do relógio, na imagem). O entalhe da câmera e um reflexo no meio da tela
    são reentrâncias: o casco passa por cima."""
    linhas = np.nonzero(tela.any(axis=1))[0]
    colunas = np.nonzero(tela.any(axis=0))[0]
    pontos = np.concatenate([
        np.stack([tela[linhas].argmax(axis=1), linhas], axis=1),
        np.stack([tela.shape[1] - 1 - tela[linhas, ::-1].argmax(axis=1), linhas], axis=1),
        np.stack([colunas, tela[:, colunas].argmax(axis=0)], axis=1),
        np.stack([colunas, tela.shape[0] - 1 - tela[::-1, colunas].argmax(axis=0)], axis=1)])
    pontos = np.unique(pontos, axis=0).tolist()  # já sai em ordem de x, depois y

    def meia_volta(lista):
        saida = []
        for p in lista:
            while len(saida) >= 2 and ((saida[-1][0] - saida[-2][0]) * (p[1] - saida[-2][1])
                                       - (saida[-1][1] - saida[-2][1]) * (p[0] - saida[-2][0])) <= 0:
                saida.pop()
            saida.append(p)
        return saida[:-1]

    return np.array(meia_volta(pontos) + meia_volta(pontos[::-1]), float)


def quadrilatero(v):
    """O menor quadrilátero que contém o casco: some um lado por vez, o que custa menos área ao prolongar os dois
    vizinhos até se cruzarem. Canto redondo e canto coberto por um dedo viram o canto reto que a tela tem."""
    def cruz(a, b):
        return a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]

    while len(v) > 4:
        a, c, d = np.roll(v, 1, axis=0), np.roll(v, -1, axis=0), np.roll(v, -2, axis=0)
        d1, d2, e = v - a, c - d, c - v
        det = cruz(d1, d2)
        with np.errstate(divide="ignore", invalid="ignore"):  # lados paralelos não se cruzam: custo infinito
            t, u = cruz(e, d2) / det, cruz(e, d1) / det
            cruzamento = v + t[:, None] * d1
            custo = np.where((np.abs(det) > 1e-9) & (t > 0) & (u > 0), np.abs(cruz(cruzamento - v, e)), np.inf)
        i = int(custo.argmin())
        if not np.isfinite(custo[i]):
            return None
        v[i] = cruzamento[i]
        v = np.delete(v, (i + 1) % len(v), axis=0)
    if len(v) < 4:
        return None
    # ordem: canto de cima à esquerda primeiro, depois no sentido do relógio
    if cruz(v[1:2] - v[0:1], v[2:3] - v[1:2])[0] < 0:
        v = v[::-1]
    return np.roll(v, -int(v.sum(axis=1).argmin()), axis=0)


def firmar(cantos_por_quadro):
    """Cantos de cada quadro, sem tremor. Câmera parada (quase todo quadro concorda, a menos de PARADA px): valem os
    mesmos cantos no vídeo inteiro, a mediana de todos, e o quadro em que algo cobriu um canto não entorta a captura.
    Tela que se move (celular na mão): mediana móvel curta, que acompanha o movimento."""
    mediana = np.median(cantos_por_quadro, axis=0)
    if np.median(np.abs(cantos_por_quadro - mediana), axis=0).max() < PARADA:
        return np.repeat(mediana[None], len(cantos_por_quadro), axis=0)
    meia = JANELA // 2
    return np.array([np.median(cantos_por_quadro[max(0, i - meia):i + meia + 1], axis=0) for i in range(len(cantos_por_quadro))])


def coeficientes(destino, origem):
    """Coeficientes de Image.PERSPECTIVE que levam cada ponto do quadro (destino) ao ponto da captura (origem)."""
    a, b = [], []
    for (x, y), (u, v) in zip(destino, origem):
        a += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        b += [u, v]
    return tuple(np.linalg.solve(np.array(a, float), np.array(b, float)))


def com_reflexo(captura):
    """A captura com cara de tela acesa num ambiente: o preto sobe um pouco (a luz da sala bate no vidro) e uma faixa
    de reflexo bem leve atravessa a tela na diagonal. Entra antes da perspectiva, então acompanha o plano da tela."""
    px = np.asarray(captura, float)
    h, w = px.shape[:2]
    px = px * 0.95 + 0.05 * np.array([200, 205, 205])
    diagonal = (np.arange(w)[None, :] / w + np.arange(h)[:, None] / h) / 2
    faixa = 0.07 * np.exp(-((diagonal - 0.3) / 0.18) ** 2)[..., None]
    return Image.fromarray(np.clip(px + faixa * (255 - px) + 0.5, 0, 255).astype(np.uint8))


def compor(quadro, telas, quads):
    """Um quadro (array HxWx3) com cada tela trocada pela sua captura (ou apagada)."""
    px = quadro.astype(float)
    chave = chave_menta(px)
    tamanho = (quadro.shape[1], quadro.shape[0])
    for (caixa, captura), quad in zip(telas, quads):
        centro = quad.mean(axis=0)
        quad = quad + np.sign(quad - centro) * 1.5  # meio pixel para fora: sem fio verde na borda
        if len(caixa) == 8:
            # cantos fixos: vale tudo dentro do quadrilátero
            mascara = Image.new("L", tamanho, 0)
            ImageDraw.Draw(mascara).polygon([tuple(p) for p in np.array(caixa, float).reshape(4, 2)], fill=255)
            so_caixa = np.asarray(mascara, float) / 255
        else:
            x0, y0, x1, y1 = caixa
            # o que é menta na caixa, sem pontinhos soltos; a borda do quadrilátero limita
            so_caixa = np.zeros_like(chave)
            so_caixa[y0:y1, x0:x1] = chave[y0:y1, x0:x1]
            mascara = Image.fromarray((so_caixa * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
        luz = 0.299 * px[..., 0] + 0.587 * px[..., 1] + 0.114 * px[..., 2]
        referencia = np.median(luz[so_caixa > 0.5])
        if captura is None:
            conteudo = px * 0.1 + np.array([6, 9, 8])  # tela desligada: escura, com o mesmo reflexo
            alfa = np.asarray(mascara, float) / 255
            cobre = np.ones_like(alfa)
        else:
            # a perspectiva amostra pixel a pixel: encolher muitas vezes direto serrilha o texto. Antes, a captura
            # desce (com filtro) para perto do tamanho que a tela tem na cena; a perspectiva só termina o serviço.
            lado = max(np.hypot(*(quad[(i + 1) % 4] - quad[i])) for i in range(4))
            if max(captura.size) > 1.2 * lado:
                escala = 1.2 * lado / max(captura.size)
                captura = captura.resize((max(1, round(captura.width * escala)), max(1, round(captura.height * escala))),
                                         Image.LANCZOS)
            captura = com_reflexo(captura)
            w, h = captura.size
            c = coeficientes(quad, [(0, 0), (w, 0), (w, h), (0, h)])
            conteudo = np.asarray(captura.transform(tamanho, Image.PERSPECTIVE, c, Image.BICUBIC), float)
            limite = Image.new("L", captura.size, 255).transform(tamanho, Image.PERSPECTIVE, c, Image.BILINEAR)
            cobre = np.asarray(limite, float) / 255
            alfa = cobre * (np.asarray(mascara, float) / 255)
            # a tela acesa mantém a luz da cena (mais escura onde a tela original era mais escura), e o branco da
            # captura fica no brilho que a tela menta tinha: numa cena escura, um print estourado denuncia a montagem
            sombra = np.clip((luz / max(referencia, 1)) ** 0.6, 0.6, 1.1)[..., None]
            conteudo = conteudo * np.clip(referencia / 255, 0.65, 0.86) * sombra
        alfa = alfa[..., None]
        novo = px * (1 - alfa) + conteudo * alfa
        if len(caixa) == 4:
            novo = sem_fio_menta(px, novo, conteudo, alfa, so_caixa > 0.5, quad)
            novo = sem_filete_claro(quadro, novo, conteudo, alfa, cobre, quad)
        px = novo
    return np.clip(px + 0.5, 0, 255).astype(np.uint8)


def sem_fio_menta(px, novo, conteudo, alfa, tela, quad):
    """Na borda da tela, o pixel da foto é uma mistura de moldura com menta, escura demais para a máscara pegar
    inteira: sobra um fio esverdeado, que aparece em volta de uma captura escura. Aqui o tanto de menta de cada
    pixel da borda (medido pelo verde, não pelo brilho) sai e dá lugar ao mesmo tanto de captura."""
    menta = np.median(px[tela], axis=0)
    verde_da_tela = max(min(menta[1] - menta[0], menta[1] - menta[2] + 15), 1)
    verde = np.minimum(px[..., 1] - px[..., 0], px[..., 1] - px[..., 2] + 15)
    parte = np.clip(verde / verde_da_tela, 0, 1)[..., None]
    borda = Image.new("L", (px.shape[1], px.shape[0]), 0)
    centro = quad.mean(axis=0)
    ImageDraw.Draw(borda).polygon([tuple(p) for p in quad + np.sign(quad - centro) * 1.5], fill=255)
    onde = (np.asarray(borda)[..., None] > 0) & (parte > alfa)
    limpo = np.clip(px - parte * menta, 0, None) + parte * conteudo
    return np.where(onde, limpo, novo)


def sem_filete_claro(quadro, novo, conteudo, alfa, cobre, quad):
    """Entre a moldura preta e a tela, a foto tem um filete claro de 1 a 3 px (o vidro pegando luz). Não é menta,
    então a máscara o deixa de fora e ele sobra como um tracejado claro em volta de uma captura escura. Numa faixa
    estreita sobre a borda da tela, o que passa do escuro da moldura vizinha sai e dá lugar à captura (onde ela
    alcança) ou à própria moldura. Canto arredondado e mão na frente da tela não mudam: ali não há claro sobre escuro."""
    centro = quad.mean(axis=0)
    anel = Image.new("L", (quadro.shape[1], quadro.shape[0]), 0)
    desenho = ImageDraw.Draw(anel)
    desenho.polygon([tuple(p) for p in quad + np.sign(quad - centro) * 3], fill=255)
    desenho.polygon([tuple(p) for p in quad - np.sign(quad - centro) * 6], fill=0)
    faixa = (np.asarray(anel) > 0) & (alfa[..., 0] < 0.999)
    if not faixa.any():
        return novo
    # só o retângulo em volta da tela entra na conta: o filtro no quadro inteiro custa segundos por quadro
    ys, xs = np.nonzero(faixa)
    y0, y1, x0, x1 = max(ys.min() - 6, 0), ys.max() + 7, max(xs.min() - 6, 0), xs.max() + 7
    aqui = (slice(y0, y1), slice(x0, x1))
    recorte = quadro[aqui]
    moldura = np.asarray(Image.fromarray(recorte).filter(ImageFilter.MinFilter(11)), float)  # o vizinho mais escuro
    luz = lambda a: 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    sobra = (np.clip((luz(recorte.astype(float)) - luz(moldura) - 12) / 30, 0, 1) * faixa[aqui])[..., None]
    cobre = cobre[aqui][..., None]
    por_cima = conteudo[aqui] * cobre + moldura * (1 - cobre)
    novo = novo.copy()
    novo[aqui] += (por_cima - novo[aqui]) * sobra
    return novo


def ler_argumentos():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("entrada", type=Path)
    p.add_argument("saida", type=Path)
    p.add_argument("--tela", nargs=2, action="append", metavar=("CAIXA", "CAPTURA"), required=True)
    a = p.parse_args()
    telas = []
    for caixa, captura in a.tela:
        try:
            numeros = tuple(int(v) for v in caixa.split(","))
        except ValueError:
            numeros = ()
        if len(numeros) not in (4, 8):
            erro(f"caixa inválida: {caixa} (quatro números X0,Y0,X1,Y1 ou oito, os cantos)")
        if captura == "apagada":
            telas.append((numeros, None))
            continue
        arquivo, _, desfoque = captura.partition("@")
        if Path(arquivo).suffix.lower() in VIDEOS:
            telas.append((numeros, Gravacao(arquivo, float(desfoque or 0))))
            continue
        imagem = Image.open(arquivo).convert("RGB")
        if desfoque:
            imagem = imagem.filter(ImageFilter.GaussianBlur(float(desfoque)))
        telas.append((numeros, imagem))
    return a.entrada, a.saida, telas


def sonda(entrada):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                        "-of", "json", str(entrada)], capture_output=True, text=True, check=True)
    s = json.loads(r.stdout)["streams"][0]
    return s["width"], s["height"], s["r_frame_rate"]


class Gravacao:
    """Gravação de tela (o sistema em uso) no lugar da captura parada: cada quadro da cena recebe o quadro da gravação
    daquele instante. Quando a gravação acaba antes da cena, fica o último quadro."""

    def __init__(self, arquivo, desfoque):
        self.arquivo, self.desfoque = arquivo, desfoque
        self.quadro = None

    def abrir(self, fps, quad):
        """Começa a ler, no ritmo da cena e já perto do tamanho que a tela tem nela."""
        w, h, _ = sonda(self.arquivo)
        lado = max(np.hypot(*(quad[(i + 1) % 4] - quad[i])) for i in range(4))
        escala = min(1, 1.2 * lado / max(w, h))
        self.tamanho = (max(2, round(w * escala)), max(2, round(h * escala)))
        filtros = [f"fps={fps}", f"scale={self.tamanho[0]}:{self.tamanho[1]}:flags=lanczos"]
        if self.desfoque:
            filtros.append(f"gblur=sigma={self.desfoque * escala:.2f}")
        self.leitor = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(self.arquivo), "-vf", ",".join(filtros),
                                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)

    def proximo(self):
        dados = self.leitor.stdout.read(self.tamanho[0] * self.tamanho[1] * 3)
        if len(dados) == self.tamanho[0] * self.tamanho[1] * 3:
            self.quadro = Image.frombytes("RGB", self.tamanho, dados)
        if self.quadro is None:
            erro(f"não consegui ler a gravação {self.arquivo}", 4)
        return self.quadro

    def fechar(self):
        self.leitor.kill()  # a cena pode acabar antes da gravação: encerra o leitor sem ele reclamar do cano fechado
        self.leitor.stdout.close()
        self.leitor.wait()


def da_vez(telas):
    """As telas com a captura deste quadro: a gravação anda um quadro, a captura parada é sempre a mesma."""
    return [(caixa, captura.proximo() if isinstance(captura, Gravacao) else captura) for caixa, captura in telas]


def main():
    entrada, saida, telas = ler_argumentos()
    gravacoes = [(i, captura) for i, (_, captura) in enumerate(telas) if isinstance(captura, Gravacao)]
    if entrada.suffix.lower() not in VIDEOS:
        quadro = np.asarray(Image.open(entrada).convert("RGB"))
        chave = chave_menta(quadro.astype(float))
        quads = [cantos(chave, caixa) for caixa, _ in telas]
        if any(q is None for q in quads):
            erro("não achei tela verde-menta numa das caixas", 3)
        for i, gravacao in gravacoes:
            gravacao.abrir("24", quads[i])  # numa imagem, vale o primeiro quadro da gravação
        imagem = Image.fromarray(compor(quadro, da_vez(telas), quads))
        for _, gravacao in gravacoes:
            gravacao.fechar()
        imagem.save(saida, **({"quality": 95} if saida.suffix.lower() in (".jpg", ".jpeg", ".webp") else {}))
        return

    w, h, fps = sonda(entrada)
    bruto = subprocess.run(["ffmpeg", "-v", "error", "-i", str(entrada), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           capture_output=True, check=True).stdout
    quadros = np.frombuffer(bruto, np.uint8).reshape(-1, h, w, 3)
    # cantos de cada quadro; onde não achar (algo cobriu a tela), fica o do quadro vizinho
    achados = [[cantos(chave_menta(q.astype(float)), caixa) for q in quadros] for caixa, _ in telas]
    suaves = []
    for lista in achados:
        validos = [i for i, q in enumerate(lista) if q is not None]
        if not validos:
            erro("não achei tela verde-menta numa das caixas", 3)
        cheios = np.array([lista[min(validos, key=lambda j: abs(j - i))] for i in range(len(lista))])
        suaves.append(firmar(cheios))
    codificador = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                                    "-r", fps, "-i", "-", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "12",
                                    "-pix_fmt", "yuv420p", str(saida)], stdin=subprocess.PIPE)
    for i, gravacao in gravacoes:
        gravacao.abrir(fps, np.median(suaves[i], axis=0))
    for i, q in enumerate(quadros):
        codificador.stdin.write(compor(q, da_vez(telas), [s[i] for s in suaves]).tobytes())
    for _, gravacao in gravacoes:
        gravacao.fechar()
    codificador.stdin.close()
    if codificador.wait() != 0:
        erro("o ffmpeg falhou ao gravar a saída", 4)


if __name__ == "__main__":
    main()
