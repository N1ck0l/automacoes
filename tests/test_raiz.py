"""Página principal (index.html na raiz)."""

import unittest
from pathlib import Path
from urllib.parse import unquote, urlparse

from tests.test_site import PLAYWRIGHT_OK

PASTA_SITE = Path(__file__).resolve().parent.parent
RAIZ = PASTA_SITE / "index.html"
META_IMPACT = "<meta name='impact-site-verification' value='19248667-2a94-4b0a-a5dc-e88672066f78'>"

if PLAYWRIGHT_OK:
    from playwright.sync_api import sync_playwright


class TestRaizEstatico(unittest.TestCase):
    def test_impact_meta_na_raiz(self):
        html = RAIZ.read_text(encoding="utf-8")
        depois_do_head = html.split("<head>", 1)[1].lstrip()
        self.assertTrue(depois_do_head.startswith(META_IMPACT))


@unittest.skipUnless(PLAYWRIGHT_OK, "Playwright/Chromium indisponível")
class TestRaizNavegador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw = sync_playwright().start()
        cls.navegador = cls._pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.navegador.close()
        cls._pw.stop()

    @staticmethod
    def _rota(route):
        """Só arquivos locais; pasta vira index.html, como no GitHub Pages."""
        url = urlparse(route.request.url)
        if url.scheme != "file":
            return route.abort()
        caminho = Path(unquote(url.path))
        if caminho.is_dir():
            return route.fulfill(path=str(caminho / "index.html"), content_type="text/html; charset=utf-8")
        return route.continue_()

    def _abrir(self, consulta=""):
        pagina = self.navegador.new_page()
        pagina.route("**/*", self._rota)
        pagina.goto(RAIZ.resolve().as_uri() + consulta)
        pagina.wait_for_load_state("load")
        self.addCleanup(pagina.close)
        return pagina

    def test_query_de_clinica_vai_para_clinicas(self):
        pagina = self._abrir("?clinica=Odonto%20Sorriso&seg=odonto")
        pagina.wait_for_url("**/clinicas/**")
        pagina.wait_for_load_state("load")
        self.assertTrue(pagina.url.endswith("?clinica=Odonto%20Sorriso&seg=odonto"), pagina.url)
        self.assertIn("Odonto Sorriso", pagina.locator(".hero .selo").text_content())

    def test_nome_com_html_continua_escapado(self):
        pagina = self._abrir("?clinica=%3Cimg%20src%3Dx%20onerror%3Dalert(1)%3E")
        pagina.wait_for_url("**/clinicas/**")
        pagina.wait_for_load_state("load")
        self.assertEqual(pagina.evaluate("document.querySelectorAll('img[onerror]').length"), 0)

    def test_raiz_sem_query_nao_redireciona(self):
        pagina = self._abrir()
        self.assertNotIn("clinicas", pagina.url)


if __name__ == "__main__":
    unittest.main()
