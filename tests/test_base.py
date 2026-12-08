"""Base das páginas principais (/ e /en/): topo estável, menu, alvos de toque e botão fixo."""

import re
import struct
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from tests.test_site import PLAYWRIGHT_OK

PASTA_SITE = Path(__file__).resolve().parent.parent
PAGINAS = [PASTA_SITE / "index.html", PASTA_SITE / "en" / "index.html"]
# páginas que usam assets/ (a de clínicas tem prévia própria desde o começo)
COM_ASSETS = PAGINAS + [PASTA_SITE / p / "index.html" for p in ("restaurantes", "en/restaurants", "en/clinics")]
TODAS = COM_ASSETS + [PASTA_SITE / "clinicas" / "index.html"]
BASE = "https://n1ck0l.github.io/automacoes/"
# o que o dedo precisa alcançar no celular
ALVOS = "nav a, .acoes a, .acoes button, a.parecido, .duvidas summary, .rodape a"

if PLAYWRIGHT_OK:
    from playwright.sync_api import sync_playwright


class TestBaseEstatico(unittest.TestCase):
    def test_descricao_sem_jargao(self):
        for pagina in PAGINAS:
            html = pagina.read_text(encoding="utf-8")
            descricao = re.search(r'<meta name="description"\s+content="([^"]*)"', html).group(1)
            self.assertNotIn("ull-stack", descricao, pagina.parent.name)

    def test_selo_fala_de_todo_o_brasil(self):
        html = PAGINAS[0].read_text(encoding="utf-8")
        selo = re.search(r'<p class="selo[^"]*">(.*?)</p>', html).group(1)
        self.assertIn("todo o Brasil", selo)

    def test_sem_nome_vazado_atras_da_foto(self):
        for pagina in PAGINAS:
            self.assertNotIn("hero-nome", pagina.read_text(encoding="utf-8"), pagina.parent.name)

    def test_icone_do_whatsapp_definido_uma_vez(self):
        for pagina in PAGINAS:
            html = pagina.read_text(encoding="utf-8")
            self.assertEqual(html.count("M12 2a10 10 0 0 0-8.66 15"), 1, pagina.parent.name)
            self.assertIn('<symbol id="i-whatsapp"', html)
            self.assertGreaterEqual(html.count('<use href="#i-whatsapp"'), 3)

    def test_botao_pausar_no_rodape(self):
        for pagina in COM_ASSETS:
            html = pagina.read_text(encoding="utf-8")
            rodape = re.search(r'<footer class="rodape">.*?</footer>', html, re.S).group(0)
            self.assertRegex(rodape, r'<button class="pausar-movimento" type="button" aria-pressed="false">(Pausar animações|Pause animations)</button>',
                             str(pagina.parent.relative_to(PASTA_SITE)))

    def test_entradas_variadas(self):
        for pagina in PAGINAS:
            entradas = set(re.findall(r'data-entra="([a-z]+)"', pagina.read_text(encoding="utf-8")))
            self.assertEqual(entradas, {"abre", "escala", "lado"}, pagina.parent.name)


class TestPreviasEGoogle(unittest.TestCase):
    @staticmethod
    def _meta(html, chave):
        m = re.search(r'<meta (?:property|name)="%s" content="([^"]*)"' % re.escape(chave), html)
        return m and m.group(1)

    def test_previa_de_link(self):
        for pagina in COM_ASSETS:
            nome = str(pagina.parent.relative_to(PASTA_SITE))
            html = pagina.read_text(encoding="utf-8")
            imagem = self._meta(html, "og:image")
            self.assertTrue(imagem and imagem.startswith(BASE), f"{nome}: og:image {imagem}")
            arquivo = PASTA_SITE / imagem[len(BASE):]
            self.assertTrue(arquivo.is_file(), f"{nome}: {arquivo.name}")
            cabecalho = arquivo.read_bytes()[:24]
            self.assertEqual(cabecalho[:8], b"\x89PNG\r\n\x1a\n", arquivo.name)
            self.assertEqual(struct.unpack(">II", cabecalho[16:24]), (1200, 630), arquivo.name)
            self.assertLess(arquivo.stat().st_size, 150_000, arquivo.name)
            self.assertEqual(self._meta(html, "og:image:width"), "1200", nome)
            self.assertEqual(self._meta(html, "og:image:height"), "630", nome)
            self.assertTrue(self._meta(html, "og:image:alt"), nome)
            self.assertEqual(self._meta(html, "twitter:card"), "summary_large_image", nome)

    def test_sitemap_lista_todas_as_paginas(self):
        canonicos = {re.search(r'<link rel="canonical" href="([^"]+)"', p.read_text(encoding="utf-8")).group(1)
                     for p in TODAS}
        raiz = ET.parse(PASTA_SITE / "sitemap.xml").getroot()
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        self.assertEqual({loc.text.strip() for loc in raiz.findall("s:url/s:loc", ns)}, canonicos)

    def test_404_leva_para_a_raiz(self):
        html = (PASTA_SITE / "404.html").read_text(encoding="utf-8")
        self.assertIn('href="/automacoes/assets/site.css"', html)
        self.assertIn('href="/automacoes/"', html)
        self.assertIn('href="/automacoes/en/"', html)
        self.assertIn('<meta name="robots" content="noindex">', html)
        self.assertNotRegex(html, r'(?:href|src)="(?!/automacoes/|https?:|#|data:)')  # vale em qualquer pasta


@unittest.skipUnless(PLAYWRIGHT_OK, "Playwright/Chromium indisponível")
class TestBaseNavegador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw = sync_playwright().start()
        cls.navegador = cls._pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.navegador.close()
        cls._pw.stop()

    def _abrir(self, arquivo, largura=1280, movimento="no-preference"):
        pagina = self.navegador.new_page(viewport={"width": largura, "height": 844 if largura < 900 else 900},
                                         reduced_motion=movimento)
        pagina.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())
        pagina.goto(arquivo.resolve().as_uri())
        pagina.wait_for_load_state("load")
        self.addCleanup(pagina.close)
        return pagina

    def test_titulo_nao_muda_de_altura(self):
        for arquivo in PAGINAS:
            for largura in (320, 390, 1024, 1440):
                pagina = self._abrir(arquivo, largura, movimento="reduce")
                alturas = pagina.evaluate("""() => {
                    const el = document.querySelector('.troca-palavra'), h1 = document.querySelector('h1');
                    return el.dataset.palavras.split('|').map(p => { el.textContent = p; return h1.getBoundingClientRect().height; });
                }""")
                self.assertEqual(len(set(alturas)), 1, f"{arquivo.parent.name} {largura}px: {alturas}")

    def test_alvos_de_toque(self):
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo, 390, movimento="reduce")
            pequenos = pagina.evaluate("""(sel) => [...document.querySelectorAll(sel)]
                .filter(a => a.offsetWidth)
                .filter(a => a.getBoundingClientRect().height < 44)
                .map(a => a.textContent.trim().slice(0, 30) + ': ' + Math.round(a.getBoundingClientRect().height))""", ALVOS)
            self.assertEqual(pequenos, [], arquivo.parent.name)

    def _menu(self, pagina):
        return pagina.evaluate("""() => { const n = document.querySelector('.pilula'), r = n.getBoundingClientRect();
            return {recolhida: n.classList.contains('recolhida'), topo: r.top, base: r.bottom}; }""")

    def test_menu_recolhe_ao_descer_e_volta_ao_subir(self):
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo)
            self.assertGreaterEqual(self._menu(pagina)["topo"], 0)
            for y in (600, 1200, 1800):
                pagina.evaluate(f"window.scrollTo(0, {y})")
                pagina.wait_for_timeout(120)
            pagina.wait_for_timeout(600)
            menu = self._menu(pagina)
            self.assertTrue(menu["recolhida"], arquivo.parent.name)
            self.assertLessEqual(menu["base"], 0, arquivo.parent.name)
            # o teclado traz o menu de volta
            pagina.focus(".pilula a")
            pagina.wait_for_timeout(600)
            self.assertGreaterEqual(self._menu(pagina)["topo"], 0, arquivo.parent.name)
            pagina.evaluate("document.activeElement.blur()")
            pagina.evaluate("window.scrollTo(0, 1500)")
            pagina.wait_for_timeout(600)
            menu = self._menu(pagina)
            self.assertFalse(menu["recolhida"], arquivo.parent.name)
            self.assertGreaterEqual(menu["topo"], 0, arquivo.parent.name)

    def test_botao_fixo_nao_cobre_texto(self):
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo, 390)
            veu = """() => { const v = getComputedStyle(document.body, '::after');
                return {posicao: v.position, opacidade: v.opacity, altura: parseFloat(v.height),
                        botao: document.querySelector('.whatsapp-fixo').getBoundingClientRect().height}; }"""
            self.assertEqual(pagina.evaluate(veu)["opacidade"], "0", arquivo.parent.name)
            pagina.evaluate("document.getElementById(document.querySelector('.pilula a').hash.slice(1)).nextElementSibling.scrollIntoView({behavior: 'instant'})")
            pagina.evaluate("window.scrollBy({top: 400, behavior: 'instant'})")
            pagina.wait_for_function("document.querySelector('.whatsapp-fixo').classList.contains('mostrar')", timeout=3000)
            pagina.wait_for_timeout(500)
            v = pagina.evaluate(veu)
            self.assertEqual(v["posicao"], "fixed", arquivo.parent.name)
            self.assertEqual(v["opacidade"], "1", arquivo.parent.name)
            self.assertGreaterEqual(v["altura"], v["botao"] + 24, arquivo.parent.name)


if __name__ == "__main__":
    unittest.main()
