"""Cenas em vídeo e imagem (assets/video/, assets/cenas/): orçamento de peso, marcação e comportamento.

Os testes no navegador usam a fixture de animações, que tem duas cenas distantes uma da outra.
"""

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from tests.nomes_clientes import achar_nomes
from tests.test_site import PLAYWRIGHT_OK

PASTA_SITE = Path(__file__).resolve().parent.parent
PASTA_VIDEO = PASTA_SITE / "assets" / "video"
PASTA_CENAS = PASTA_SITE / "assets" / "cenas"
PAGINAS = [PASTA_SITE / "index.html", PASTA_SITE / "en" / "index.html"]
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "animacoes.html"
CODIFICAR = PASTA_SITE / "ferramentas" / "codificar.sh"

KB, MB = 1000, 1000 * 1000
LIMITE_VIDEO = {"topo": int(1.5 * MB), "topo-celular": 800 * KB}
LIMITE_VIDEO_PADRAO = 700 * KB
LIMITE_SOMA_VIDEOS = 12 * MB
LIMITE_POSTER = 90 * KB
LIMITE_CENA = 180 * KB
AVISO_IA = {
    "index.html": "As cenas de ambientação foram geradas por IA. As telas dos sistemas são capturas reais.",
    "en": "Background scenes are AI-generated. System screens are real captures.",
}
# o pôster é um <img class="cena-poster"> atrás do vídeo: o atributo poster do <video> não tem carregamento preguiçoso
ATRIBUTOS_VIDEO = ("muted", "loop", "playsinline", "width", "height", "data-mp4", "data-webm")

if PLAYWRIGHT_OK:
    from playwright.sync_api import sync_playwright


def _arquivos(pasta, *extensoes):
    return [p for p in pasta.glob("*") if p.suffix in extensoes] if pasta.is_dir() else []


class _Videos(HTMLParser):
    """Junta cada <video> e diz se ele está dentro de um <figure class="cena">; guarda o pôster de cada cena."""

    def __init__(self):
        super().__init__()
        self.videos, self.posteres, self._figuras = [], [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "figure":
            self._figuras.append("cena" in (a.get("class") or "").split())
        elif tag == "video":
            self.videos.append((a, bool(self._figuras and self._figuras[-1])))
        elif tag == "img" and "cena-poster" in (a.get("class") or "").split():
            self.posteres.append(a)

    def handle_endtag(self, tag):
        if tag == "figure" and self._figuras:
            self._figuras.pop()


def _videos_da_pagina(pagina):
    return _documento(pagina).videos


def _documento(pagina):
    doc = _Videos()
    doc.feed(pagina.read_text(encoding="utf-8"))
    return doc


class TestOrcamento(unittest.TestCase):
    def test_videos_dentro_do_orcamento(self):
        for arquivo in _arquivos(PASTA_VIDEO, ".mp4", ".webm"):
            limite = LIMITE_VIDEO.get(arquivo.stem, LIMITE_VIDEO_PADRAO)
            self.assertLessEqual(arquivo.stat().st_size, limite, arquivo.name)

    def test_cenas_leves(self):
        for arquivo in _arquivos(PASTA_CENAS, ".webp"):
            limite = LIMITE_POSTER if arquivo.stem.endswith("-poster") else LIMITE_CENA
            self.assertLessEqual(arquivo.stat().st_size, limite, arquivo.name)

    def test_soma_dos_videos(self):
        soma = sum(a.stat().st_size for a in _arquivos(PASTA_VIDEO, ".mp4", ".webm"))
        self.assertLessEqual(soma, LIMITE_SOMA_VIDEOS)

    def test_nomes_sem_cliente(self):
        for pasta, padrao in ((PASTA_VIDEO, r"^[a-z-]+\.(mp4|webm)$"), (PASTA_CENAS, r"^[a-z0-9-]+\.webp$")):
            for arquivo in (pasta.iterdir() if pasta.is_dir() else []):
                self.assertRegex(arquivo.name, padrao)
                self.assertEqual(achar_nomes(arquivo.stem.replace("-", " ")), [], arquivo.name)


class TestMarcacao(unittest.TestCase):
    def test_todo_video_bem_formado(self):
        for pagina in PAGINAS:
            for atributos, dentro_de_cena in _videos_da_pagina(pagina):
                nome = f"{pagina.parent.name}: {atributos.get('data-mp4')}"
                self.assertTrue(dentro_de_cena, nome)
                for atributo in ATRIBUTOS_VIDEO:
                    self.assertIn(atributo, atributos, f"{nome} sem {atributo}")
                self.assertEqual(atributos.get("preload"), "none", nome)
                self.assertNotIn("autoplay", atributos, nome)
                self.assertNotIn("src", atributos, nome)
                self.assertNotIn("poster", atributos, nome)
                for chave in ("data-mp4", "data-webm", "data-mp4-celular"):
                    if chave in atributos:
                        self.assertTrue((pagina.parent / atributos[chave]).is_file(), f"{nome}: {atributos[chave]}")

    def test_cada_cena_tem_poster_em_img(self):
        for pagina in PAGINAS:
            doc = _documento(pagina)
            self.assertEqual(len(doc.posteres), len(doc.videos), pagina.parent.name)
            for img, (video, _) in zip(doc.posteres, doc.videos):
                cena = Path(video["data-mp4"]).stem
                self.assertTrue(img["src"].endswith(f"assets/cenas/{cena}-poster.webp"), img["src"])
                self.assertTrue((pagina.parent / img["src"]).is_file(), img["src"])
                self.assertEqual(img.get("alt"), "", img["src"])  # a cena é ambientação; quem lê a tela pula
                self.assertEqual((img.get("width"), img.get("height")), (video["width"], video["height"]), img["src"])

    def test_so_o_poster_do_topo_carrega_na_hora(self):
        for pagina in PAGINAS:
            topo, *resto = _documento(pagina).posteres
            self.assertEqual(topo.get("fetchpriority"), "high", pagina.parent.name)
            self.assertNotIn("loading", topo, pagina.parent.name)
            # celular em pé recebe o recorte vertical da cena (o mesmo do vídeo do celular); o resto, a cena inteira
            html = pagina.read_text(encoding="utf-8")
            self.assertRegex(html, r'<picture>\s*<source media="\(max-width: 900px\) and \(max-aspect-ratio: 3/4\)" '
                                   r'srcset="[./]*assets/cenas/topo-celular-poster\.webp"[^>]*>\s*<img class="cena-poster" src="[./]*assets/cenas/topo-poster\.webp"',
                             pagina.parent.name)
            self.assertNotIn("srcset", topo, pagina.parent.name)
            for img in resto:
                self.assertEqual(img.get("loading"), "lazy", img["src"])

    def test_mesmas_cenas_nas_duas_paginas(self):
        def cenas(pagina):
            return {Path(a["data-mp4"]).name for a, _ in _videos_da_pagina(pagina) if "data-mp4" in a}
        self.assertEqual(cenas(PAGINAS[0]), cenas(PAGINAS[1]))

    def test_aviso_de_ia_no_rodape(self):
        for pagina, aviso in zip(PAGINAS, AVISO_IA.values()):
            if not _videos_da_pagina(pagina) and 'src="assets/cenas/' not in pagina.read_text(encoding="utf-8"):
                continue  # sem cena feita por IA, sem aviso
            rodape = re.search(r'<footer class="rodape">.*?</footer>', pagina.read_text(encoding="utf-8"), re.S).group(0)
            self.assertIn(aviso, rodape, pagina.parent.name)


class TestCodificar(unittest.TestCase):
    def _rodar(self, *argumentos, **ambiente):
        return subprocess.run(["bash", str(CODIFICAR), *argumentos], capture_output=True, text=True,
                              env={**os.environ, **ambiente}, timeout=60)

    def test_sem_argumentos_mostra_o_uso(self):
        r = self._rodar()
        self.assertEqual(r.returncode, 2)
        self.assertIn("uso:", r.stderr)

    def test_fusao_exige_duracao(self):
        r = self._rodar("entrada.mp4", "topo", "--fusao", "1", FFMPEG="true")
        self.assertEqual(r.returncode, 2)
        self.assertIn("--duracao", r.stderr)

    def test_slug_com_nome_invalido(self):
        r = self._rodar("entrada.mp4", "Topo_1", FFMPEG="true")
        self.assertEqual(r.returncode, 2)
        self.assertIn("slug", r.stderr)

    def test_sem_ffmpeg_explica_como_instalar(self):
        r = self._rodar("entrada.mp4", "topo", FFMPEG="ffmpeg-que-nao-existe")
        self.assertEqual(r.returncode, 3)
        self.assertIn("apt install ffmpeg", r.stderr)

    def test_opcao_sem_valor_mostra_o_uso(self):
        r = self._rodar("entrada.mp4", "topo", "--inicio", FFMPEG="true")
        self.assertEqual(r.returncode, 2)
        self.assertIn("uso:", r.stderr)

    def test_foco_fora_do_quadro_e_recusado(self):
        # o foco é a área da tela, em frações do quadro: x,y,largura,altura entre 0 e 1
        for foco in ("tela", "0.5,0.5,0.4", "0.5,0.5,0.8,0.2", "1.2,0,0.1,0.1"):
            r = self._rodar("entrada.mp4", "topo", "--foco", foco, FFMPEG="true")
            self.assertEqual(r.returncode, 2, foco)
            self.assertIn("--foco", r.stderr, foco)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg indisponível")
class TestCodificarDePontaAPonta(unittest.TestCase):
    """Roda o codificar.sh de verdade num clipe sintético, gravando numa pasta temporária."""

    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.pasta)

    def _clipe(self, nome, fonte, segundos=6):
        saida = self.pasta / nome
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                        "-f", "lavfi", "-i", fonte,
                        "-f", "lavfi", "-i", f"sine=frequency=440:duration={segundos}",
                        "-t", str(segundos), "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(saida)], check=True)
        return saida

    def _sonda(self, arquivo):
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,r_frame_rate:format=duration",
                            "-of", "default=nw=1", str(arquivo)], capture_output=True, text=True, check=True)
        return r.stdout

    def _rodar(self, *argumentos):
        return subprocess.run(["bash", str(CODIFICAR), *argumentos], capture_output=True, text=True,
                              env={**os.environ, "DESTINO": str(self.pasta)}, timeout=300)

    def test_gera_mp4_webm_e_poster_sem_audio(self):
        entrada = self._clipe("bruto.mp4", "testsrc2=s=1280x720:r=30")
        r = self._rodar(str(entrada), "restaurante", "--duracao", "4", "--fusao", "1", "--largura", "640")
        self.assertEqual(r.returncode, 0, r.stderr)
        mp4, webm = self.pasta / "assets/video/restaurante.mp4", self.pasta / "assets/video/restaurante.webm"
        poster = self.pasta / "assets/cenas/restaurante-poster.webp"
        for arquivo in (mp4, webm, poster):
            self.assertTrue(arquivo.is_file(), arquivo.name)
        for arquivo in (mp4, webm):
            sonda = self._sonda(arquivo)
            self.assertNotIn("codec_type=audio", sonda, arquivo.name)
            self.assertIn("width=640", sonda, arquivo.name)
            self.assertIn("r_frame_rate=24/1", sonda, arquivo.name)
            duracao = float(re.search(r"duration=([\d.]+)", sonda).group(1))
            self.assertAlmostEqual(duracao, 3.0, delta=0.15, msg=arquivo.name)  # 4 s menos 1 s de fusão
        self.assertIn("width=640", self._sonda(poster))
        self.assertIn(b"WEBP", poster.read_bytes()[:16])

    def _cor_media(self, imagem, recorte):
        """Cor média (R, G, B) de um recorte "l:a:x:y" da imagem, lida pelo próprio ffmpeg."""
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(imagem), "-vf", f"crop={recorte},scale=1:1:flags=area",
                            "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
        return tuple(r.stdout[:3])

    def test_toda_cena_sai_com_o_mesmo_tratamento_de_cor(self):
        # cinza liso na entrada: no pôster, os cantos ficam mais escuros que o meio e o meio puxa para o verde-menta
        entrada = self._clipe("cinza.mp4", "color=c=0x808080:s=640x360:r=24", segundos=2)
        r = self._rodar(str(entrada), "estudos", "--duracao", "1", "--largura", "640")
        self.assertEqual(r.returncode, 0, r.stderr)
        poster = self.pasta / "assets/cenas/estudos-poster.webp"
        meio = self._cor_media(poster, "160:90:240:135")
        canto = self._cor_media(poster, "64:36:0:0")
        self.assertLess(sum(canto), sum(meio) - 30, f"canto {canto}, meio {meio}")
        self.assertGreater(meio[1], meio[0], f"meio {meio} sem puxar para o verde")

    def test_sobra_de_orcamento_vira_qualidade(self):
        # clipe leve: cabe com folga, então sai na melhor qualidade da escada, e o pôster vem da cena, não do vídeo comprimido
        entrada = self._clipe("leve.mp4", "testsrc2=s=640x360:r=24", segundos=2)
        r = self._rodar(str(entrada), "restaurante", "--duracao", "1", "--largura", "640")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(r.stdout, r"restaurante\.mp4: \d+ KB \(limite 700 KB, crf 24\)")
        self.assertRegex(r.stdout, r"restaurante-poster\.webp: \d+ KB \(limite 90 KB, qualidade 88\)")

    def test_cena_pesada_desce_a_escada_ate_caber(self):
        # ruído que só cabe na qualidade mais baixa: o MP4 sai no último degrau, dentro do orçamento
        # (o WebM de ruído puro pesa diferente a cada versão do libvpx, então o código de saída não entra na conta)
        entrada = self._clipe("pesado.mp4", "nullsrc=s=384x216:r=24,geq=random(1)*255:128:128", segundos=2)
        r = self._rodar(str(entrada), "restaurante", "--duracao", "1", "--largura", "384")
        self.assertRegex(r.stdout, r"restaurante\.mp4: \d+ KB \(limite 700 KB, crf 28\)")
        self.assertLessEqual((self.pasta / "assets/video/restaurante.mp4").stat().st_size, 700 * KB)

    def test_foco_gasta_mais_bits_na_area_da_tela(self):
        entrada = self._clipe("tela.mp4", "testsrc2=s=640x360:r=24", segundos=2)
        mp4 = self.pasta / "assets/video/restaurante.mp4"
        self.assertEqual(self._rodar(str(entrada), "restaurante", "--duracao", "1", "--largura", "640").returncode, 0)
        sem = mp4.stat().st_size
        r = self._rodar(str(entrada), "restaurante", "--duracao", "1", "--largura", "640", "--foco", "0.3,0.2,0.5,0.6", "--foco", "0,0,0.1,0.1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("foco", r.stdout)
        self.assertGreater(mp4.stat().st_size, sem * 1.08, "o foco não mudou o peso do vídeo")

    def test_recusa_o_que_passa_do_orcamento(self):
        # 1 s de ruído em 480×270 não comprime: o MP4 sai com ~940 KB, acima dos 700 KB, e o teste leva ~2 s
        entrada = self._clipe("ruido.mp4", "nullsrc=s=480x270:r=24,geq=random(1)*255:128:128", segundos=2)
        r = self._rodar(str(entrada), "estrelas", "--duracao", "1", "--largura", "480")
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertIn("orçamento", r.stderr)


@unittest.skipUnless(PLAYWRIGHT_OK, "Playwright/Chromium indisponível")
class TestCenasNavegador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw = sync_playwright().start()
        cls.navegador = cls._pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.navegador.close()
        cls._pw.stop()

    def _abrir(self, movimento="no-preference", js=True, antes=None):
        contexto = self.navegador.new_context(viewport={"width": 1280, "height": 900},
                                              reduced_motion=movimento, java_script_enabled=js)
        self.addCleanup(contexto.close)
        pagina = contexto.new_page()
        if antes:
            pagina.add_init_script(antes)
        videos, pedidos, erros = [], [], []
        pagina.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())
        pagina.on("request", lambda r: (videos if re.search(r"\.(mp4|webm)$", r.url) else pedidos).append(r.url))
        pagina.on("pageerror", lambda e: erros.append(str(e)))
        pagina.goto(FIXTURE.as_uri())
        pagina.wait_for_load_state("load")
        return pagina, videos, pedidos, erros

    def _rolar_ate(self, pagina, seletor):
        pagina.evaluate(f"document.querySelector('{seletor}').scrollIntoView({{behavior: 'instant', block: 'center'}})")
        pagina.wait_for_timeout(700)

    def _altura(self, pagina, seletor="#cena-1"):
        return pagina.evaluate(f"document.querySelector('{seletor}').getBoundingClientRect().height")

    def test_video_so_carrega_perto_da_tela(self):
        pagina, videos, _, _ = self._abrir()
        pagina.wait_for_timeout(500)
        self.assertEqual(pagina.evaluate("window.__cenas.carregadas"), 0)
        self.assertEqual(videos, [])
        self._rolar_ate(pagina, "#cena-1")
        self.assertEqual(pagina.evaluate("window.__cenas.carregadas"), 1)

    def test_so_toca_o_que_esta_visivel(self):
        pagina, _, _, _ = self._abrir()
        self._rolar_ate(pagina, "#cena-1")
        pagina.wait_for_function("window.__cenas.tocando === 1", timeout=3000)
        self._rolar_ate(pagina, "#cena-2")
        pagina.wait_for_function("document.querySelector('#cena-1 video').paused === true", timeout=3000)
        self.assertLessEqual(pagina.evaluate("window.__cenas.tocando"), 1)
        pagina.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
        pagina.wait_for_function("window.__cenas.tocando === 0", timeout=3000)

    def test_pausar_animacoes_para_os_videos(self):
        pagina, _, _, _ = self._abrir()
        self._rolar_ate(pagina, "#cena-1")
        pagina.wait_for_function("window.__cenas.tocando === 1", timeout=3000)
        pagina.evaluate("document.querySelector('.pausar-movimento').click()")
        pagina.wait_for_function("window.__cenas.tocando === 0", timeout=3000)

    def test_animacoes_pausadas_nao_baixam_video(self):
        pagina, videos, _, _ = self._abrir(antes="localStorage.setItem('movimento', 'pausado')")
        self._rolar_ate(pagina, "#cena-1")
        self.assertEqual(pagina.evaluate("window.__cenas.carregadas"), 0)
        self.assertEqual(videos, [])
        # ao retomar, a cena visível carrega e toca
        pagina.evaluate("document.querySelector('.pausar-movimento').click()")
        pagina.wait_for_function("window.__cenas.tocando === 1", timeout=3000)

    def test_movimento_reduzido_nao_baixa_video(self):
        pagina, videos, _, _ = self._abrir(movimento="reduce")
        for seletor in ("#cena-1", "#cena-2"):
            self._rolar_ate(pagina, seletor)
        self.assertEqual(videos, [])
        self.assertGreater(self._altura(pagina), 0)

    def test_economia_de_dados_nao_baixa_video(self):
        pagina, videos, _, _ = self._abrir(antes="""Object.defineProperty(Navigator.prototype, 'connection',
            {get: () => ({saveData: true})});""")
        self._rolar_ate(pagina, "#cena-1")
        self.assertEqual(videos, [])

    def test_sem_js_poster_visivel(self):
        pagina, videos, pedidos, _ = self._abrir(js=False)
        self._rolar_ate(pagina, "#cena-1")
        self.assertGreater(self._altura(pagina), 100)
        self.assertTrue(any(p.endswith("cena-teste-poster.webp") for p in pedidos))
        self.assertEqual(videos, [])

    def test_play_recusado_mantem_poster(self):
        pagina, _, _, erros = self._abrir(antes="""window.__tentativas = 0;
            HTMLMediaElement.prototype.play = function () { window.__tentativas++;
              return Promise.reject(new DOMException('bloqueado', 'NotAllowedError')); };""")
        antes = self._altura(pagina)
        self._rolar_ate(pagina, "#cena-1")
        pagina.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
        pagina.wait_for_timeout(300)
        self._rolar_ate(pagina, "#cena-1")
        self.assertEqual(pagina.evaluate("window.__tentativas"), 1)  # não insiste
        self.assertEqual(self._altura(pagina), antes)
        self.assertEqual(erros, [])

    def test_video_nao_muda_o_layout(self):
        pagina, _, _, _ = self._abrir()
        antes = self._altura(pagina)
        self.assertAlmostEqual(antes, 480 * 180 / 320, delta=1)  # proporção vem de width/height
        self._rolar_ate(pagina, "#cena-1")
        pagina.wait_for_function("document.querySelector('#cena-1 video').readyState >= 2", timeout=3000)
        self.assertEqual(self._altura(pagina), antes)


if __name__ == "__main__":
    unittest.main()
