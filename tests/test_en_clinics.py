"""Página em inglês para clínicas (en/clinics/index.html), feita em cima dos dois casos reais de clínica."""

import json
import re
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from tests.nomes_clientes import achar_nomes
from tests.test_site import PLAYWRIGHT_OK, _Coletor

PASTA_SITE = Path(__file__).resolve().parent.parent
PAGINA = PASTA_SITE / "en" / "clinics" / "index.html"
URL = "https://n1ck0l.github.io/automacoes/en/clinics/"
URL_PT = "https://n1ck0l.github.io/automacoes/clinicas/"

if PLAYWRIGHT_OK:
    from playwright.sync_api import sync_playwright


class TestClinicsEstatico(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = PAGINA.read_text(encoding="utf-8")
        cls.doc = _Coletor()
        cls.doc.feed(cls.html)

    def test_idioma_canonical_e_dados_estruturados(self):
        self.assertIn('<html lang="en">', self.html)
        canonical = [lk["href"] for lk in self.doc.links if lk.get("rel") == "canonical"]
        self.assertEqual(canonical, [URL])
        self.assertEqual(json.loads(self.doc.scripts[0])["url"], URL)

    def test_serve_clinicas_de_qualquer_lugar(self):
        selo = re.search(r'<p class="selo[^"]*">(.*?)</p>', self.html).group(1)
        self.assertNotIn("Aracaju", selo)
        self.assertIn("worldwide", selo)

    def test_versoes_em_portugues_e_ingles_ligadas(self):
        alternativos = {lk.get("hreflang"): lk["href"] for lk in self.doc.links if lk.get("rel") == "alternate"}
        self.assertEqual(alternativos, {"en": URL, "pt-BR": URL_PT})
        self.assertIn('href="../../clinicas/"', self.html)
        pt = (PASTA_SITE / "clinicas" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="../en/clinics/"', pt)
        self.assertIn(f'hreflang="en" href="{URL}"', pt)

    def test_sem_texto_em_portugues_esquecido(self):
        corpo = re.sub(r"<style.*?</style>|<script.*?</script>", "", self.html, flags=re.S)
        corpo = re.sub(r'<a [^>]*lang="pt-BR"[^>]*>.*?</a>', "", corpo)  # o link para a versão em português
        corpo = re.sub(r"<[^>]+>", " ", corpo)  # só o texto visível, sem nomes de arquivo
        for palavra in ("clínica", "recepção", "paciente", "triagem", "Atendo", "Brasil", "Dúvidas", "NFS-e", "Pix", "LGPD"):
            self.assertNotIn(palavra, corpo)

    def test_sem_nomes_de_clientes(self):
        self.assertEqual(achar_nomes(self.html), [])

    def test_sem_preco_nem_numero_inventado(self):
        # preço e resultados só entram quando o Nickolas passar os valores reais
        self.assertNotIn("R$", self.html)
        self.assertNotRegex(self.html, r"(US)?\$\s?\d")
        self.assertNotRegex(self.html, r"\d+\s?%")

    def test_ids_unicos_e_ancoras_existem(self):
        repetidos = {i for i in self.doc.ids if self.doc.ids.count(i) > 1}
        self.assertEqual(repetidos, set())
        for alvo in re.findall(r'href="#([^"]+)"', self.html):
            self.assertIn(alvo, self.doc.ids, alvo)

    def test_arquivos_relativos_existem(self):
        caminhos = re.findall(r'(?:href|src)="(?!https?:|data:|#|mailto:)([^"?#]*)"', self.html)
        self.assertTrue(caminhos)
        for caminho in caminhos:
            alvo = (PAGINA.parent / caminho).resolve()
            if caminho.endswith("/"):
                alvo = alvo / "index.html"
            self.assertTrue(alvo.is_file(), caminho)

    def test_mostra_os_dois_casos_reais_em_producao(self):
        self.assertIn('data-projeto="triagem"', self.html)
        self.assertIn('data-projeto="clinica-imagem"', self.html)
        self.assertEqual(self.html.count('class="vivo"') + self.html.count("caso-tag vivo"), 2)

    def test_pagina_em_ingles_aponta_para_clinics(self):
        en = (PASTA_SITE / "en" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="clinics/"', en)


@unittest.skipUnless(PLAYWRIGHT_OK, "Playwright/Chromium indisponível")
class TestClinicsNavegador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw = sync_playwright().start()
        cls.navegador = cls._pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.navegador.close()
        cls._pw.stop()

    def _abrir(self, largura=1280):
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
        pagina.goto(PAGINA.resolve().as_uri())
        pagina.wait_for_load_state("load")
        self.addCleanup(pagina.close)
        return pagina, externas, erros

    def test_sem_requisicao_externa_e_sem_erro_js(self):
        pagina, externas, erros = self._abrir()
        pagina.wait_for_timeout(300)
        self.assertEqual(externas, [])
        self.assertEqual(erros, [])
        self.assertTrue(pagina.evaluate("document.fonts.check('16px Inter')"))

    def test_whatsapp_fala_da_clinica(self):
        pagina, _, _ = self._abrir()
        hrefs = pagina.eval_on_selector_all(".js-whatsapp", "els => els.map(e => e.href)")
        self.assertGreaterEqual(len(hrefs), 3)  # topo, contato e botão fixo
        for href in hrefs:
            url = urlparse(href)
            self.assertEqual(url.netloc + url.path, "wa.me/5579981677954")
            texto = parse_qs(url.query)["text"][0]
            self.assertTrue(texto.startswith("Hi Nickolas"), texto)
            self.assertIn("clinic", texto)

    def test_menu_cabe_no_celular(self):
        pagina, _, _ = self._abrir(largura=375)
        self.assertLessEqual(pagina.evaluate(
            "(() => { const n = document.querySelector('.pilula'); return n.scrollWidth - n.clientWidth })()"), 0)

    def test_card_escuro_tem_texto_claro_mesmo_em_secao_clara(self):
        pagina, _, _ = self._abrir()
        cores = pagina.evaluate("""[...document.querySelectorAll('#intake .caso h3, #intake .etapa strong')]
            .map(e => getComputedStyle(e).color)""")
        self.assertTrue(cores)
        self.assertEqual(set(cores), {"rgb(247, 245, 240)"})  # --papel sobre o fundo escuro do card

    def test_sem_rolagem_horizontal_em_320px(self):
        pagina, _, _ = self._abrir(largura=320)
        self.assertLessEqual(pagina.evaluate("document.documentElement.scrollWidth"), 320)

    def test_sem_js_tudo_visivel(self):
        contexto = self.navegador.new_context(java_script_enabled=False)
        self.addCleanup(contexto.close)
        pagina = contexto.new_page()
        pagina.goto(PAGINA.resolve().as_uri())
        opacidades = pagina.evaluate(
            "[...document.querySelectorAll('.revela, .acende')].map(e => getComputedStyle(e).opacity)")
        self.assertTrue(opacidades)
        self.assertEqual(set(opacidades), {"1"})


if __name__ == "__main__":
    unittest.main()
