#!/usr/bin/env python3
"""Põe capturas reais nas telas verde-menta de uma cena (vídeo ou imagem), ou apaga a tela.

uso: telas.py <entrada> <saida> --tela X0,Y0,X1,Y1 <captura[@desfoque]|apagada> [--tela ...]

A caixa X0,Y0,X1,Y1 (em pixels da entrada) diz onde procurar a tela. Dentro dela, o que é verde-menta
claro é tela; os quatro cantos dessa área viram os cantos da captura, em perspectiva. O que está na frente
da tela (um dedo, um reflexo branco) não é menta e fica como está. No vídeo, os cantos de cada quadro
passam por uma mediana móvel, para a captura não tremer.

Com oito números (X1,Y1,...,X4,Y4, do canto de cima à esquerda, no sentido do relógio), os cantos são
esses e a troca vale para tudo dentro deles, menta ou não: serve para um quadro de parede.
"captura.png@3" desfoca a captura em 3 px, para uma tela fora de foco na cena.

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
    """Cantos (sup. esq., sup. dir., inf. dir., inf. esq.) da área menta dentro da caixa, ou None."""
    if len(caixa) == 8:
        return np.array(caixa, float).reshape(4, 2)
    x0, y0, x1, y1 = caixa
    ys, xs = np.nonzero(chave[y0:y1, x0:x1] > 0.5)
    if len(xs) < 50:
        return None
    xs, ys = xs + x0, ys + y0
    soma, dif = xs + ys, xs - ys
    quad = np.array([(xs[i], ys[i]) for i in (soma.argmin(), dif.argmax(), soma.argmax(), dif.argmin())], float)
    return refinar(quad, chave[y0:y1, x0:x1] > 0.5, (x0, y0))


def refinar(quad, area, origem):
    """Os pontos extremos caem dentro dos cantos quando a tela tem canto redondo (celular). Aqui cada lado vira
    uma reta ajustada à borda da área menta, longe dos cantos, e os cantos passam a ser os cruzamentos das retas."""
    dentro = area.copy()
    dentro[1:-1, 1:-1] = area[1:-1, 1:-1] & area[:-2, 1:-1] & area[2:, 1:-1] & area[1:-1, :-2] & area[1:-1, 2:]
    ys, xs = np.nonzero(area & ~dentro)
    borda = np.stack([xs + origem[0], ys + origem[1]], axis=1).astype(float)
    retas = []
    for i in range(4):
        a, b = quad[i], quad[(i + 1) % 4]
        lado = b - a
        comprimento = np.hypot(*lado)
        if comprimento < 8:
            return quad
        direcao = lado / comprimento
        normal = np.array([-direcao[1], direcao[0]])
        rel = borda - a
        t = rel @ direcao / comprimento
        d = rel @ normal
        perto = (t > 0.2) & (t < 0.8) & (np.abs(d) < 0.08 * comprimento)
        # fica só a parte mais de fora da borda: o entalhe da câmera de um celular entra para dentro da tela
        fora = np.sign((quad.mean(axis=0) - a) @ normal) * -1
        if perto.sum() >= 6:
            externo = d[perto] * fora
            perto &= (d * fora) >= np.percentile(externo, 90) - 2
        pontos = borda[perto]
        if len(pontos) < 6:
            return quad
        centro = pontos.mean(axis=0)
        _, _, v = np.linalg.svd(pontos - centro)
        # poucos pontos de um lado só do entalhe dão uma direção torta: aí vale a direção do lado original
        ajustada = v[0] if abs(v[0] @ direcao) > np.cos(np.radians(8)) else direcao
        retas.append((centro, ajustada))
    novos = []
    for i in range(4):
        (p1, d1), (p2, d2) = retas[i - 1], retas[i]
        m = np.array([d1, -d2]).T
        if abs(np.linalg.det(m)) < 1e-6:
            return quad
        t = np.linalg.solve(m, p2 - p1)
        novos.append(p1 + t[0] * d1)
    novos = np.array(novos)
    # canto por canto: só vale o novo se ficou perto do antigo (algo cobrindo a borda engana o ajuste)
    longe = np.hypot(*(novos - quad).T) > 0.15 * np.hypot(*(quad[2] - quad[0]))
    novos[longe] = quad[longe]
    return novos


def coeficientes(destino, origem):
    """Coeficientes de Image.PERSPECTIVE que levam cada ponto do quadro (destino) ao ponto da captura (origem)."""
    a, b = [], []
    for (x, y), (u, v) in zip(destino, origem):
        a += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        b += [u, v]
    return tuple(np.linalg.solve(np.array(a, float), np.array(b, float)))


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
        else:
            # a perspectiva amostra pixel a pixel: encolher muitas vezes direto serrilha o texto. Antes, a captura
            # desce (com filtro) para perto do tamanho que a tela tem na cena; a perspectiva só termina o serviço.
            lado = max(np.hypot(*(quad[(i + 1) % 4] - quad[i])) for i in range(4))
            if max(captura.size) > 1.2 * lado:
                escala = 1.2 * lado / max(captura.size)
                captura = captura.resize((max(1, round(captura.width * escala)), max(1, round(captura.height * escala))),
                                         Image.LANCZOS)
            w, h = captura.size
            c = coeficientes(quad, [(0, 0), (w, 0), (w, h), (0, h)])
            conteudo = np.asarray(captura.transform(tamanho, Image.PERSPECTIVE, c, Image.BICUBIC), float)
            limite = Image.new("L", captura.size, 255).transform(tamanho, Image.PERSPECTIVE, c, Image.BILINEAR)
            alfa = (np.asarray(limite, float) / 255) * (np.asarray(mascara, float) / 255)
            # a tela acesa mantém a luz da cena (mais escura onde a tela original era mais escura) e brilha menos que um print
            sombra = np.clip((luz / max(referencia, 1)) ** 0.6, 0.6, 1.1)[..., None]
            conteudo = conteudo * 0.86 * sombra
        alfa = alfa[..., None]
        px = px * (1 - alfa) + conteudo * alfa
    return np.clip(px + 0.5, 0, 255).astype(np.uint8)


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


def main():
    entrada, saida, telas = ler_argumentos()
    if entrada.suffix.lower() not in (".mp4", ".mov", ".webm"):
        quadro = np.asarray(Image.open(entrada).convert("RGB"))
        chave = chave_menta(quadro.astype(float))
        quads = [cantos(chave, caixa) for caixa, _ in telas]
        if any(q is None for q in quads):
            erro("não achei tela verde-menta numa das caixas", 3)
        imagem = Image.fromarray(compor(quadro, telas, quads))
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
        meia = JANELA // 2
        suaves.append(np.array([np.median(cheios[max(0, i - meia):i + meia + 1], axis=0) for i in range(len(cheios))]))
    codificador = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                                    "-r", fps, "-i", "-", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "12",
                                    "-pix_fmt", "yuv420p", str(saida)], stdin=subprocess.PIPE)
    for i, q in enumerate(quadros):
        codificador.stdin.write(compor(q, telas, [s[i] for s in suaves]).tobytes())
    codificador.stdin.close()
    if codificador.wait() != 0:
        erro("o ffmpeg falhou ao gravar a saída", 4)


if __name__ == "__main__":
    main()
