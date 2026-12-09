"""ferramentas/telas.py: põe capturas reais nas telas verde-menta das cenas (ou apaga a tela).
Roda só onde há numpy e Pillow (na máquina de quem edita as cenas); no CI, pula."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TELAS = Path(__file__).resolve().parent.parent / "ferramentas" / "telas.py"
try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    DEPENDENCIAS = True
except ImportError:
    DEPENDENCIAS = False

FUNDO, MENTA, PELE = (90, 80, 70), (195, 232, 208), (205, 150, 120)
QUADRO = (640, 360)
TELA = [(200, 100), (440, 110), (430, 260), (190, 250)]  # um pouco torta, como nas cenas


@unittest.skipUnless(DEPENDENCIAS, "numpy/Pillow indisponíveis")
class TestTelas(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.pasta)
        quadro = Image.new("RGB", QUADRO, FUNDO)
        desenho = ImageDraw.Draw(quadro)
        desenho.polygon(TELA, fill=MENTA)
        desenho.ellipse((400, 200, 470, 270), fill=PELE)  # um dedo na frente do canto da tela
        self.quadro = self.pasta / "quadro.png"
        quadro.save(self.quadro)
        self.captura = self.pasta / "captura.png"
        Image.new("RGB", (320, 200), (200, 30, 40)).save(self.captura)

    def _rodar(self, *argumentos):
        saida = self.pasta / "saida.png"
        r = subprocess.run([sys.executable, str(TELAS), str(self.quadro), str(saida), *argumentos],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stderr, "", "a ferramenta soltou avisos")
        return np.asarray(Image.open(saida).convert("RGB")).astype(int)

    def test_captura_entra_no_lugar_da_tela(self):
        px = self._rodar("--tela", "150,80,480,290", str(self.captura))
        r, g, b = px[175, 310]  # meio da tela
        self.assertGreater(r, 120, px[175, 310])
        self.assertLess(g, 90, px[175, 310])

    def test_tela_de_cantos_redondos_nao_deixa_fio_menta(self):
        # celular: tela de cantos bem redondos; os cantos achados ficam para dentro, e a borda menta não pode sobrar
        quadro = Image.new("RGB", QUADRO, FUNDO)
        desenho = ImageDraw.Draw(quadro)
        desenho.rounded_rectangle((250, 60, 390, 320), radius=28, fill=MENTA)
        desenho.rounded_rectangle((285, 55, 355, 82), radius=10, fill=(20, 20, 20))  # o entalhe da câmera, no meio do lado de cima
        quadro.save(self.quadro)
        px = self._rodar("--tela", "200,30,440,340", str(self.captura))
        r, g, b = px[..., 0], px[..., 1], px[..., 2]
        sobra = ((g - r > 20) & (g > 150)).sum()
        self.assertLess(sobra, 15, f"{sobra} pixels menta sobrando")

    def test_tela_escura_nao_deixa_fio_menta_na_borda(self):
        # numa foto, a borda da tela é uma mistura de moldura preta com menta; com uma captura escura por cima,
        # essa mistura não pode sobrar como um fio esverdeado em volta da tela
        quadro = Image.new("RGB", QUADRO, FUNDO)
        desenho = ImageDraw.Draw(quadro)
        desenho.polygon([(188, 88), (452, 98), (442, 272), (178, 262)], fill=(20, 20, 20))  # a moldura do aparelho
        desenho.polygon(TELA, fill=MENTA)
        quadro.filter(ImageFilter.GaussianBlur(1.3)).save(self.quadro)
        Image.new("RGB", (320, 200), (40, 20, 60)).save(self.captura)
        px = self._rodar("--tela", "150,80,480,290", str(self.captura))
        r, g = px[..., 0], px[..., 1]
        sobra = (g - r > 8).sum()
        self.assertLess(sobra, 10, f"{sobra} pixels esverdeados em volta da tela")

    def test_filete_claro_entre_moldura_e_tela_nao_sobra_tracejado(self):
        # nas fotos, entre a moldura preta e a tela há um filete claro de 1 a 2 px (o vidro pegando luz). Ele não é
        # menta, então ficava de fora da máscara e sobrava como um tracejado claro em volta de uma captura escura
        quadro = Image.new("RGB", QUADRO, FUNDO)
        desenho = ImageDraw.Draw(quadro)
        desenho.polygon([(188, 88), (452, 98), (442, 272), (178, 262)], fill=(20, 20, 20))  # a moldura do aparelho
        desenho.polygon([(198, 98), (442, 108), (432, 262), (188, 252)], fill=(214, 218, 212))  # o filete claro
        desenho.polygon(TELA, fill=MENTA)
        quadro.filter(ImageFilter.GaussianBlur(0.6)).save(self.quadro)
        Image.new("RGB", (320, 200), (40, 20, 60)).save(self.captura)
        px = self._rodar("--tela", "150,80,480,290", str(self.captura)).astype(float)
        luz = 0.299 * px[..., 0] + 0.587 * px[..., 1] + 0.114 * px[..., 2]
        sobra = (luz[92:268, 182:448] > 110).sum()
        self.assertLess(sobra, 10, f"{sobra} pixels claros em volta da tela")

    def test_captura_grande_numa_tela_pequena_nao_serrilha(self):
        # texto miúdo (listras de 1 px) encolhido muitas vezes: precisa virar um cinza liso, não um padrão de riscos
        listrada = Image.new("L", (1440, 900), 255)
        d = ImageDraw.Draw(listrada)
        for y in range(0, 900, 2):
            d.line([(0, y), (1440, y)], fill=0)
        for x in range(0, 1440, 3):
            d.line([(x, 0), (x, 900)], fill=0)
        listrada.convert("RGB").save(self.captura)
        px = self._rodar("--tela", "150,80,480,290", str(self.captura))[140:220, 240:380]
        self.assertLess(px.std(), 12, "a captura encolhida ficou serrilhada")

    def test_tela_inclinada_com_reflexo_menta_solto_fica_toda_coberta(self):
        # notebook visto de lado: tela em paralelogramo, e teclas refletindo o menta logo abaixo (não são tela)
        tela = [(260, 100), (470, 120), (440, 270), (215, 235)]
        quadro = Image.new("RGB", QUADRO, FUNDO)
        desenho = ImageDraw.Draw(quadro)
        desenho.polygon(tela, fill=MENTA)
        for x in (225, 245, 265):
            desenho.rectangle((x, 282, x + 9, 288), fill=MENTA)
        quadro.save(self.quadro)
        px = self._rodar("--tela", "180,80,500,300", str(self.captura))
        dentro = Image.new("L", QUADRO, 0)
        ImageDraw.Draw(dentro).polygon(tela, fill=255)
        dentro = np.asarray(dentro) > 0
        r, g = px[..., 0], px[..., 1]
        sobra = ((g - r > 20) & (g > 150) & dentro).sum()
        self.assertLess(sobra, 15, f"{sobra} pixels menta sobrando na tela")
        self.assertEqual(tuple(px[285, 230]), MENTA)  # o reflexo na tecla fica como estava

    def test_captura_segue_a_perspectiva_da_tela_inclinada(self):
        # os quatro cantos da captura caem nos quatro cantos da tela, mesmo com um reflexo menta solto por perto
        tela = [(260, 100), (470, 120), (440, 270), (215, 235)]
        quadro = Image.new("RGB", QUADRO, FUNDO)
        desenho = ImageDraw.Draw(quadro)
        desenho.polygon(tela, fill=MENTA)
        desenho.rectangle((245, 282, 254, 288), fill=MENTA)
        quadro.save(self.quadro)
        cores = [(220, 30, 30), (30, 30, 220), (220, 200, 30), (200, 30, 200)]  # um quarto da captura para cada canto
        captura = Image.new("RGB", (320, 200))
        d = ImageDraw.Draw(captura)
        for (x, y), cor in zip(((0, 0), (160, 0), (160, 100), (0, 100)), cores):
            d.rectangle((x, y, x + 160, y + 100), fill=cor)
        captura.save(self.captura)
        px = self._rodar("--tela", "180,80,500,300", str(self.captura))
        centro = np.mean(tela, axis=0)
        for canto, cor in zip(tela, cores):
            x, y = (np.array(canto) * 0.8 + centro * 0.2).round().astype(int)  # um pouco para dentro do canto
            self.assertTrue(np.all(np.abs(px[y, x] - np.array(cor) * 0.86) < 40), (canto, px[y, x], cor))

    def test_fora_da_tela_nada_muda(self):
        px = self._rodar("--tela", "150,80,480,290", str(self.captura))
        for y, x in ((20, 20), (330, 600), (175, 100)):
            self.assertEqual(tuple(px[y, x]), FUNDO, (y, x))

    def test_o_que_esta_na_frente_da_tela_continua_na_frente(self):
        px = self._rodar("--tela", "150,80,480,290", str(self.captura))
        self.assertTrue(np.all(np.abs(px[235, 435] - PELE) < 12), px[235, 435])

    def test_papel_bege_ao_lado_da_tela_continua_igual(self):
        # páginas de livro (bege, verde quase igual ao vermelho) dentro da caixa não são tela
        quadro = Image.open(self.quadro); ImageDraw.Draw(quadro).rectangle((455, 120, 475, 200), fill=(230, 225, 200)); quadro.save(self.quadro)
        px = self._rodar("--tela", "150,80,480,290", "apagada")
        self.assertEqual(tuple(px[160, 465]), (230, 225, 200))

    def test_tela_apagada_fica_escura(self):
        px = self._rodar("--tela", "150,80,480,290", "apagada")
        self.assertLess(px[175, 310].sum(), 120, px[175, 310])

    def test_tela_acesa_nao_brilha_mais_que_a_tela_da_cena(self):
        # cena mais escura (menta de brilho médio): o branco da captura fica no brilho que a tela tinha, não estourado
        menta_media = (150, 185, 160)
        quadro = Image.new("RGB", QUADRO, FUNDO)
        ImageDraw.Draw(quadro).polygon(TELA, fill=menta_media)
        quadro.save(self.quadro)
        Image.new("RGB", (320, 200), (255, 255, 255)).save(self.captura)
        px = self._rodar("--tela", "150,80,480,290", str(self.captura))[150:200, 260:360]
        brilho_da_cena = 0.299 * 150 + 0.587 * 185 + 0.114 * 160
        self.assertLess(px.mean(), brilho_da_cena * 1.06, "a captura branca ficou mais clara que a tela da cena")
        self.assertGreater(px.mean(), brilho_da_cena * 0.8, "a captura branca ficou escura demais")

    def test_tela_acesa_tem_reflexo_suave(self):
        # tela de verdade nunca é uma cor chapada: um reflexo leve atravessa a tela, sem esconder o conteúdo
        Image.new("RGB", (320, 200), (40, 60, 120)).save(self.captura)
        px = self._rodar("--tela", "150,80,480,290", str(self.captura))[125:240, 215:390]  # sem o dedo do canto
        brilho = px.mean(axis=2)
        variacao = np.percentile(brilho, 98) - np.percentile(brilho, 2)
        self.assertGreater(variacao, 3, "tela chapada, sem reflexo")
        self.assertLess(variacao, 22, "reflexo forte demais")

    def test_cantos_fixos_trocam_o_que_nao_e_menta(self):
        # um quadro de parede (papel creme, não menta): os oito números são os cantos, na ordem do relógio
        px = self._rodar("--tela", "20,20,120,20,120,160,20,160", str(self.captura))
        self.assertGreater(px[90, 70][0], 120, px[90, 70])
        self.assertLess(px[90, 70][1], 90, px[90, 70])
        self.assertEqual(tuple(px[175, 100]), FUNDO)

    def test_tela_menta_mais_escura_tambem_e_achada(self):
        # tela fora de foco, num canto mais escuro da cena: menta apagado
        Image.new("RGB", QUADRO, FUNDO).save(self.quadro)
        quadro = Image.open(self.quadro); ImageDraw.Draw(quadro).polygon(TELA, fill=(96, 120, 99)); quadro.save(self.quadro)
        px = self._rodar("--tela", "150,80,480,290", str(self.captura))
        self.assertLess(px[175, 310][1], 70, px[175, 310])

    def test_desfoque_opcional_da_captura(self):
        listrada = Image.new("RGB", (320, 200), (255, 255, 255))
        d = ImageDraw.Draw(listrada)
        for x in range(0, 320, 4):
            d.line([(x, 0), (x, 200)], fill=(0, 0, 0), width=2)
        listrada.save(self.captura)
        nitida = self._rodar("--tela", "150,80,480,290", str(self.captura))[150:200, 260:360]
        borrada = self._rodar("--tela", "150,80,480,290", f"{self.captura}@3")[150:200, 260:360]
        self.assertLess(borrada.std(), nitida.std() * 0.6)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg indisponível")
    def test_tela_que_se_move_no_video_nao_fica_para_tras(self):
        # celular na mão andando 12 px por quadro: a captura acompanha, sem faixa menta do lado
        quadros = self.pasta / "q%02d.png"
        for i in range(16):
            q = Image.new("RGB", QUADRO, FUNDO)
            ImageDraw.Draw(q).rectangle((150 + 12 * i, 80, 290 + 12 * i, 300), fill=MENTA)
            q.save(str(quadros) % i)
        video = self.pasta / "movendo.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "24", "-i", str(quadros), "-c:v", "libx264",
                        "-crf", "1", "-pix_fmt", "yuv444p", str(video)], check=True)
        saida = self.pasta / "saida.mp4"
        r = subprocess.run([sys.executable, str(TELAS), str(video), str(saida), "--tela", "100,40,560,340", str(self.captura)],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        bruto = subprocess.run(["ffmpeg", "-v", "error", "-i", str(saida), "-vf", "select=eq(n\\,8)", "-frames:v", "1",
                                "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        px = np.frombuffer(bruto, np.uint8).reshape(QUADRO[1], QUADRO[0], 3).astype(int)
        r_, g, b = px[..., 0], px[..., 1], px[..., 2]
        self.assertLess(((g - r_ > 40) & (g > 170)).sum(), 60)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg indisponível")
    def test_tela_parada_no_video_nao_treme(self):
        # câmera parada: algo passa na frente de um canto por alguns quadros, e a captura não pode sair do lugar
        quadros = self.pasta / "p%02d.png"
        for i in range(24):
            q = Image.new("RGB", QUADRO, FUNDO)
            d = ImageDraw.Draw(q)
            d.polygon(TELA, fill=MENTA)
            if 8 <= i < 13:
                d.ellipse((170, 70, 250, 150), fill=PELE)  # cobre o canto de cima à esquerda
            q.save(str(quadros) % i)
        video = self.pasta / "parada.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "24", "-i", str(quadros), "-c:v", "libx264",
                        "-crf", "1", "-pix_fmt", "yuv444p", str(video)], check=True)
        metades = Image.new("RGB", (320, 200), (30, 30, 220))
        ImageDraw.Draw(metades).rectangle((160, 0, 320, 200), fill=(220, 30, 30))  # azul à esquerda, vermelho à direita
        metades.save(self.captura)
        saida = self.pasta / "saida.mp4"
        r = subprocess.run([sys.executable, str(TELAS), str(video), str(saida), "--tela", "150,60,480,290", str(self.captura)],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        bruto = subprocess.run(["ffmpeg", "-v", "error", "-i", str(saida), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                               capture_output=True, check=True).stdout
        px = np.frombuffer(bruto, np.uint8).reshape(-1, QUADRO[1], QUADRO[0], 3).astype(int)
        linha = px[:, 215, 240:400]  # uma linha na parte de baixo da tela, longe do canto coberto
        divisa = [float(np.interp(0, (l[:, 0] - l[:, 2]), np.arange(240, 400))) for l in linha]  # onde o azul vira vermelho
        self.assertLess(max(divisa) - min(divisa), 0.75, [round(v, 1) for v in divisa])

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg indisponível")
    def test_gravacao_de_tela_anda_junto_com_a_cena(self):
        # a captura pode ser um vídeo (gravação do sistema em uso): cada quadro da cena mostra o quadro da gravação
        # daquele instante; quando a gravação acaba antes da cena, fica o último quadro
        cena = self.pasta / "c%02d.png"
        for i in range(24):
            q = Image.new("RGB", QUADRO, FUNDO)
            ImageDraw.Draw(q).polygon(TELA, fill=MENTA)
            q.save(str(cena) % i)
        video = self.pasta / "cena.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "24", "-i", str(cena), "-c:v", "libx264",
                        "-crf", "1", "-pix_fmt", "yuv444p", str(video)], check=True)
        tela = self.pasta / "t%02d.png"
        for i in range(12):
            Image.new("RGB", (320, 200), (220, 30, 30) if i < 6 else (30, 30, 220)).save(str(tela) % i)
        gravacao = self.pasta / "gravacao.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "24", "-i", str(tela), "-c:v", "libx264",
                        "-crf", "1", "-pix_fmt", "yuv444p", str(gravacao)], check=True)
        saida = self.pasta / "saida.mp4"
        r = subprocess.run([sys.executable, str(TELAS), str(video), str(saida), "--tela", "150,60,480,290", str(gravacao)],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        bruto = subprocess.run(["ffmpeg", "-v", "error", "-i", str(saida), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                               capture_output=True, check=True).stdout
        px = np.frombuffer(bruto, np.uint8).reshape(-1, QUADRO[1], QUADRO[0], 3).astype(int)
        self.assertEqual(len(px), 24)
        meio = px[:, 175, 310]
        self.assertGreater(meio[2][0] - meio[2][2], 60, meio[2])    # começo: vermelho
        self.assertGreater(meio[9][2] - meio[9][0], 60, meio[9])    # depois: azul
        self.assertGreater(meio[22][2] - meio[22][0], 60, meio[22])  # gravação acabou: continua no último quadro

    def test_gravacao_de_tela_numa_imagem_usa_o_primeiro_quadro(self):
        if not shutil.which("ffmpeg"):
            self.skipTest("ffmpeg indisponível")
        tela = self.pasta / "t%02d.png"
        for i in range(6):
            Image.new("RGB", (320, 200), (220, 30, 30) if i < 3 else (30, 30, 220)).save(str(tela) % i)
        gravacao = self.pasta / "gravacao.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "24", "-i", str(tela), "-c:v", "libx264",
                        "-crf", "1", "-pix_fmt", "yuv444p", str(gravacao)], check=True)
        px = self._rodar("--tela", "150,80,480,290", str(gravacao))
        self.assertGreater(px[175, 310][0] - px[175, 310][2], 60, px[175, 310])

    def test_recusa_caixa_sem_tela_menta(self):
        r = subprocess.run([sys.executable, str(TELAS), str(self.quadro), str(self.pasta / "s.png"),
                            "--tela", "0,0,100,60", str(self.captura)], capture_output=True, text=True, timeout=120)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("menta", r.stderr)


if __name__ == "__main__":
    unittest.main()
