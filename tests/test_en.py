"""Página em inglês (en/index.html): verificações estáticas e no navegador (Playwright)."""

import json
import re
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from tests.nomes_clientes import achar_nomes
from tests.test_site import PLAYWRIGHT_OK, _Coletor

PASTA_SITE = Path(__file__).resolve().parent.parent
PAGINA = PASTA_SITE / "en" / "index.html"
EM_PRODUCAO = {"clinica-imagem", "restaurante", "triagem", "placas"}
SLUGS = EM_PRODUCAO | {"estudos", "estrelas", "lojas", "psicologas", "bot-ofertas", "app-rede"}

if PLAYWRIGHT_OK:
    from playwright.sync_api import sync_playwright


class TestIngles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = PAGINA.read_text(encoding="utf-8")
        cls.doc = _Coletor()
        cls.doc.feed(cls.html)

    def test_idioma_canonical_e_dados_estruturados(self):
        self.assertIn('<html lang="en">', self.html)
        canonical = [lk["href"] for lk in self.doc.links if lk.get("rel") == "canonical"]
        self.assertEqual(canonical, ["https://n1ck0l.github.io/automacoes/en/"])
        dados = json.loads(self.doc.scripts[0])
        self.assertEqual(dados["url"], canonical[0])

    def test_ids_unicos(self):
        repetidos = {i for i in self.doc.ids if self.doc.ids.count(i) > 1}
        self.assertEqual(repetidos, set())

    def test_ancoras_internas_existem(self):
        for alvo in re.findall(r'href="#([^"]+)"', self.html):
            self.assertIn(alvo, self.doc.ids, alvo)

    def test_arquivos_relativos_existem(self):
        self.assertNotIn("fonts.googleapis.com", self.html)
        caminhos = re.findall(r'(?:href|src)="(?!https?:|data:|#|mailto:)([^"?#]*)"', self.html)
        caminhos += re.findall(r'url\("(\.\./fonts/[^"]+)"\)', self.html)
        for caminho in caminhos:
            alvo = (PAGINA.parent / caminho).resolve()
            if caminho.endswith("/") or caminho == "..":
                alvo = alvo / "index.html"
            self.assertTrue(alvo.is_file(), caminho)

    def test_sem_texto_em_portugues_esquecido(self):
        corpo = re.sub(r"<style.*?</style>|<script.*?</script>", "", self.html, flags=re.S)
        for palavra in ("clínica", "recepção", "Fale comigo", "Agende"):
            self.assertNotIn(palavra, corpo)

    def test_clientes_descritos_pelo_tipo_sem_nome(self):
        # Decisão: o portfólio não mostra nomes de clientes (lista guardada só como hash)
        self.assertEqual(achar_nomes(self.html), [])

    def test_link_para_portugues(self):
        self.assertIn('href="../"', self.html)

    def test_usa_assets_compartilhados_e_mesmos_projetos(self):
        self.assertIn('href="../assets/site.css"', self.html)
        self.assertIn('src="../assets/site.js"', self.html)
        self.assertIn('data-palavras="websites|systems|bots|automations"', self.html)
        self.assertEqual(set(re.findall(r'data-projeto="([^"]+)"', self.html)), SLUGS)


@unittest.skipUnless(PLAYWRIGHT_OK, "Playwright/Chromium indisponível")
class TestInglesNavegador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw = sync_playwright().start()
        cls.navegador = cls._pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.navegador.close()
        cls._pw.stop()

    def _abrir(self, largura=1280, movimento="no-preference"):
        pagina = self.navegador.new_page(viewport={"width": largura, "height": 900},
                                         reduced_motion=movimento)
        externas, erros = [], []

        def rota(route):
            if route.request.url.startswith("file:"):
                route.continue_()
            else:
                externas.append(route.request.url)
                route.abort()

        pagina.route("**/*", rota)
        pagina.on("pageerror", lambda e: erros.append(str(e)))
        pagina.goto(PAGINA.resolve().as_uri())
        pagina.wait_for_load_state("load")
        self.addCleanup(pagina.close)
        return pagina, externas, erros

    def test_sem_requisicao_externa_e_sem_erro_js(self):
        pagina, externas, erros = self._abrir()
        self.assertEqual(externas, [])
        self.assertEqual(erros, [])
        self.assertTrue(pagina.evaluate("document.fonts.check('16px Inter')"))

    def test_links_do_whatsapp_com_mensagem_em_ingles(self):
        pagina, _, _ = self._abrir()
        hrefs = pagina.eval_on_selector_all(".js-whatsapp", "els => els.map(e => e.href)")
        self.assertGreaterEqual(len(hrefs), 2)
        for href in hrefs:
            url = urlparse(href)
            self.assertEqual(url.netloc + url.path, "wa.me/5579981677954")
            self.assertTrue(parse_qs(url.query)["text"][0].startswith("Hi Nickolas"))

    def test_selo_in_production_so_nos_permitidos(self):
        pagina, _, _ = self._abrir()
        com_selo = pagina.eval_on_selector_all(
            "[data-projeto]", "els => els.filter(e => e.querySelector('.vivo')).map(e => e.dataset.projeto)")
        self.assertEqual(set(com_selo), EM_PRODUCAO)

    def test_sem_rolagem_horizontal_em_320px(self):
        pagina, _, _ = self._abrir(largura=320)
        self.assertLessEqual(pagina.evaluate("document.documentElement.scrollWidth"), 320)


if __name__ == "__main__":
    unittest.main()
