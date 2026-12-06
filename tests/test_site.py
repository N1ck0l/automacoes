"""Landing page (index.html): verificações estáticas e no navegador (Playwright).

O teste no navegador abre o arquivo local, bloqueia qualquer requisição externa
e confere personalização, link do WhatsApp, impressão e ausência de rolagem
horizontal no celular. É pulado sem Playwright/Chromium.
"""

import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlparse

PASTA_SITE = Path(__file__).resolve().parent.parent
INDEX = PASTA_SITE / "index.html"

try:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as _p:
        _p.chromium.launch().close()
    PLAYWRIGHT_OK = True
except Exception:  # sem pacote ou sem navegador baixado
    PLAYWRIGHT_OK = False


class _Coletor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.scripts, self.ids, self._em_ld = [], [], [], False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.append(a["id"])
        if tag == "link":
            self.links.append(a)
        self._em_ld = tag == "script" and a.get("type") == "application/ld+json"

    def handle_data(self, data):
        if self._em_ld:
            self.scripts.append(data)
            self._em_ld = False


class TestSiteEstatico(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = INDEX.read_text(encoding="utf-8")
        cls.doc = _Coletor()
        cls.doc.feed(cls.html)

    def test_ids_unicos(self):
        repetidos = {i for i in self.doc.ids if self.doc.ids.count(i) > 1}
        self.assertEqual(repetidos, set())

    def test_canonical_e_dados_estruturados(self):
        canonical = [lk["href"] for lk in self.doc.links if lk.get("rel") == "canonical"]
        self.assertEqual(canonical, ["https://n1ck0l.github.io/automacoes/"])
        self.assertEqual(len(self.doc.scripts), 1)
        dados = json.loads(self.doc.scripts[0])
        self.assertEqual(dados["@context"], "https://schema.org")
        self.assertEqual(dados["url"], canonical[0])
        self.assertIn("<noscript>", self.html)

    def test_fontes_locais_sem_google_fonts(self):
        self.assertNotIn("fonts.googleapis.com", self.html)
        self.assertNotIn("fonts.gstatic.com", self.html)
        for arquivo in re.findall(r'url\("(fonts/[^"]+)"\)', self.html):
            self.assertTrue((PASTA_SITE / arquivo).is_file(), arquivo)

    def test_contador_desligado_por_padrao(self):
        self.assertRegex(self.html, r'var CONTADOR_URL = "";')

    def test_link_whatsapp_com_roi_e_limite_do_parametro(self):
        self.assertIn("atualizarLinkWhatsApp", self.html)
        self.assertIn("simulei ~", self.html)
        self.assertIn('params.get("clinica") || "").trim().slice(0, 60)', self.html)

    def test_imagens_leves(self):
        self.assertLess((PASTA_SITE / "og-image.png").stat().st_size, 150_000)

    def test_arquivos_referenciados_existem(self):
        for arquivo in re.findall(r'href="(?!https?:|data:|#|mailto:)([^"?#]+)"', self.html):
            self.assertTrue((PASTA_SITE / arquivo).is_file(), arquivo)

    def test_so_arquivos_do_site(self):
        # Repositório público: nenhum dado da ferramenta de prospecção pode vir parar aqui
        proibidos = {"prospeccao.csv", "historico_envios.jsonl", "eventos_contatos.jsonl",
                     "config.local.json", ".minerados_pendentes.jsonl"}
        presentes = {p.name for p in PASTA_SITE.rglob("*") if ".git" not in p.parts}
        self.assertEqual(presentes & proibidos, set())
        self.assertEqual(list(PASTA_SITE.glob("*.py")), [])


@unittest.skipUnless(PLAYWRIGHT_OK, "Playwright/Chromium indisponível")
class TestSiteNavegador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw = sync_playwright().start()
        cls.navegador = cls._pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.navegador.close()
        cls._pw.stop()

    def _abrir(self, consulta="", largura=1280):
        pagina = self.navegador.new_page(viewport={"width": largura, "height": 900})
        externas = []

        def rota(route):
            if route.request.url.startswith("file:"):
                route.continue_()
            else:
                externas.append(route.request.url)
                route.abort()

        pagina.route("**/*", rota)
        erros = []
        pagina.on("pageerror", lambda e: erros.append(str(e)))
        pagina.goto(INDEX.resolve().as_uri() + consulta)
        pagina.wait_for_load_state("load")
        self.addCleanup(pagina.close)
        return pagina, externas, erros

    def test_sem_requisicao_externa_e_sem_erro_js(self):
        pagina, externas, erros = self._abrir("?clinica=Odonto%20Teste")
        self.assertEqual(externas, [])
        self.assertEqual(erros, [])
        self.assertTrue(pagina.evaluate("document.fonts.check('16px Inter')"))

    def test_personalizacao_por_clinica_limitada_e_sem_html(self):
        nome = "<b>X</b>" + "a" * 80
        pagina, _, _ = self._abrir("?clinica=" + nome)
        selo = pagina.locator(".hero .selo").text_content()  # sem o text-transform do CSS
        self.assertTrue(selo.startswith("Demonstração · <b>X</b>"))   # texto, não HTML
        self.assertEqual(len(selo) - len("Demonstração · "), 60)
        self.assertEqual(pagina.locator(".hero .selo b").count(), 0)

    def test_calculadora_atualiza_link_do_whatsapp(self):
        pagina, _, _ = self._abrir("?clinica=Odonto%20Teste")
        pagina.locator("#roiMsgs").fill("100")
        pagina.locator("#roiMsgs").dispatch_event("input")
        href = pagina.locator(".btn-whatsapp").get_attribute("href")
        texto = parse_qs(urlparse(href).query)["text"][0]
        self.assertIn("sou da Odonto Teste", texto)
        horas = re.search(r"simulei ~(\d+) h/mês", texto).group(1)
        self.assertNotEqual(horas, "29")  # valor padrão (40 mensagens/dia)
        # o número na tela anima até o valor final
        pagina.wait_for_function("h => document.getElementById('roiHoras').textContent.includes(h)",
                                 arg=horas, timeout=5000)

    def test_sem_rolagem_horizontal_em_320px(self):
        pagina, _, _ = self._abrir(largura=320)
        largura = pagina.evaluate("document.documentElement.scrollWidth")
        self.assertLessEqual(largura, 320)

    def test_impressao_esconde_o_que_e_so_de_tela(self):
        pagina, _, _ = self._abrir()
        pagina.emulate_media(media="print")
        for seletor in ("#roi", "#solucoes", "#duvidas", ".nav-topo", ".cta-botoes"):
            self.assertFalse(pagina.locator(seletor).first.is_visible(), seletor)
        for seletor in ("#triagem", "#nfe", "#implantacao", "#contato .numero"):
            self.assertTrue(pagina.locator(seletor).first.is_visible(), seletor)


if __name__ == "__main__":
    unittest.main()
