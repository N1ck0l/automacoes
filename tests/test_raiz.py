"""Página principal (index.html na raiz)."""

import re
import unittest
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from tests.nomes_clientes import achar_nomes
from tests.test_site import PLAYWRIGHT_OK, _Coletor

PASTA_SITE = Path(__file__).resolve().parent.parent
RAIZ = PASTA_SITE / "index.html"
META_IMPACT = "<meta name='impact-site-verification' value='19248667-2a94-4b0a-a5dc-e88672066f78'>"
EM_PRODUCAO = {"clinica-imagem", "restaurante", "triagem", "placas"}
SLUGS = EM_PRODUCAO | {"estudos", "estrelas", "lojas", "psicologas", "bot-ofertas", "app-rede"}

if PLAYWRIGHT_OK:
    from playwright.sync_api import sync_playwright


class TestRaizEstatico(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = RAIZ.read_text(encoding="utf-8")
        cls.doc = _Coletor()
        cls.doc.feed(cls.html)

    def test_impact_meta_na_raiz(self):
        depois_do_head = self.html.split("<head>", 1)[1].lstrip()
        self.assertTrue(depois_do_head.startswith(META_IMPACT))

    def test_canonical_raiz(self):
        self.assertIn('<html lang="pt-BR">', self.html)
        canonical = [lk["href"] for lk in self.doc.links if lk.get("rel") == "canonical"]
        self.assertEqual(canonical, ["https://n1ck0l.github.io/automacoes/"])

    def test_link_para_clinicas_e_en(self):
        self.assertIn('href="clinicas/"', self.html)
        self.assertIn('href="en/"', self.html)

    def test_sem_nomes_de_clientes(self):
        self.assertEqual(achar_nomes(self.html), [])

    def test_secoes_e_projetos(self):
        for secao in ("servicos", "projetos", "historia", "stack", "processo", "duvidas", "contato"):
            self.assertIn(secao, self.doc.ids, secao)
        self.assertEqual(set(re.findall(r'data-projeto="([^"]+)"', self.html)), SLUGS)

    def test_ids_unicos_e_ancoras_existem(self):
        repetidos = {i for i in self.doc.ids if self.doc.ids.count(i) > 1}
        self.assertEqual(repetidos, set())
        for alvo in re.findall(r'href="#([^"]+)"', self.html):
            self.assertIn(alvo, self.doc.ids, alvo)

    def test_arquivos_relativos_existem(self):
        caminhos = re.findall(r'(?:href|src)="(?!https?:|data:|#|mailto:)([^"?#]*)"', self.html)
        for caminho in caminhos:
            alvo = (RAIZ.parent / caminho).resolve()
            if caminho.endswith("/"):
                alvo = alvo / "index.html"
            self.assertTrue(alvo.is_file(), caminho)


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

    def _abrir_vigiado(self, largura=1280):
        pagina = self.navegador.new_page(viewport={"width": largura, "height": 900})
        externas, erros = [], []

        def rota(route):
            if route.request.url.startswith("file:"):
                route.continue_()
            else:
                externas.append(route.request.url)
                route.abort()

        pagina.route("**/*", rota)
        pagina.on("pageerror", lambda e: erros.append(str(e)))
        pagina.goto(RAIZ.resolve().as_uri())
        pagina.wait_for_load_state("load")
        self.addCleanup(pagina.close)
        return pagina, externas, erros

    def test_sem_requisicao_externa_e_sem_erro_js(self):
        pagina, externas, erros = self._abrir_vigiado()
        pagina.wait_for_timeout(300)
        self.assertEqual(externas, [])
        self.assertEqual(erros, [])
        self.assertTrue(pagina.evaluate("document.fonts.check('16px Inter')"))

    def test_selo_em_producao_so_nos_permitidos(self):
        pagina, _, _ = self._abrir_vigiado()
        com_selo = pagina.eval_on_selector_all(
            "[data-projeto]", "els => els.filter(e => e.querySelector('.vivo')).map(e => e.dataset.projeto)")
        self.assertEqual(set(com_selo), EM_PRODUCAO)

    def test_whatsapp_com_mensagem_em_portugues(self):
        pagina, _, _ = self._abrir_vigiado()
        hrefs = pagina.eval_on_selector_all(".js-whatsapp", "els => els.map(e => e.href)")
        self.assertGreaterEqual(len(hrefs), 2)
        for href in hrefs:
            url = urlparse(href)
            self.assertEqual(url.netloc + url.path, "wa.me/5579981677954")
            self.assertTrue(parse_qs(url.query)["text"][0].startswith("Olá, Nickolas"))

    def test_sem_rolagem_horizontal_em_320px(self):
        pagina, _, _ = self._abrir_vigiado(largura=320)
        self.assertLessEqual(pagina.evaluate("document.documentElement.scrollWidth"), 320)


if __name__ == "__main__":
    unittest.main()
