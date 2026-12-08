"""Biblioteca de animações compartilhada (assets/site.css e assets/site.js), via fixture."""

import unittest
from pathlib import Path

from tests.test_site import PLAYWRIGHT_OK

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "animacoes.html"

if PLAYWRIGHT_OK:
    from playwright.sync_api import sync_playwright


@unittest.skipUnless(PLAYWRIGHT_OK, "Playwright/Chromium indisponível")
class TestAnimacoes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw = sync_playwright().start()
        cls.navegador = cls._pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.navegador.close()
        cls._pw.stop()

    def _abrir(self, movimento="no-preference", js=True):
        contexto = self.navegador.new_context(viewport={"width": 1280, "height": 900},
                                              reduced_motion=movimento, java_script_enabled=js)
        pagina = contexto.new_page()
        externas, erros = [], []

        def rota(route):
            if route.request.url.startswith("file:"):
                route.continue_()
            else:
                externas.append(route.request.url)
                route.abort()

        pagina.route("**/*", rota)
        pagina.on("pageerror", lambda e: erros.append(str(e)))
        pagina.goto(FIXTURE.as_uri())
        pagina.wait_for_load_state("load")
        self.addCleanup(contexto.close)
        return pagina, externas, erros

    def test_sem_requisicao_externa_e_sem_erro_js(self):
        pagina, externas, erros = self._abrir()
        pagina.wait_for_timeout(300)
        self.assertEqual(externas, [])
        self.assertEqual(erros, [])
        self.assertTrue(pagina.evaluate("document.documentElement.classList.contains('js')"))

    def test_troca_palavra_muda_o_texto(self):
        pagina, _, _ = self._abrir()
        pagina.wait_for_timeout(3000)
        texto = pagina.locator(".troca-palavra").text_content().strip()
        self.assertNotEqual(texto, "sites")
        self.assertIn(texto, ["sites", "sistemas", "bots", "automações"])

    def test_fundo_para_em_aba_oculta(self):
        pagina, _, _ = self._abrir()
        pagina.wait_for_function("window.__fundoCodigo && window.__fundoCodigo.rodando === true")
        pagina.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        pagina.wait_for_function("window.__fundoCodigo.rodando === false", timeout=5000)

    def test_movimento_reduzido_estado_final(self):
        pagina, _, _ = self._abrir(movimento="reduce")
        pagina.wait_for_timeout(3000)
        self.assertEqual(pagina.locator(".troca-palavra").text_content().strip(), "sites")
        self.assertTrue(pagina.evaluate(
            "[...document.querySelectorAll('.acende .palavra')].every(p => p.classList.contains('acesa'))"))
        self.assertTrue(pagina.evaluate(
            "[...document.querySelectorAll('.linha-tempo li')].every(li => li.classList.contains('visivel'))"))
        self.assertFalse(pagina.evaluate("window.__fundoCodigo.rodando"))

    def test_sem_js_tudo_visivel(self):
        pagina, _, _ = self._abrir(js=False)
        opacidades = pagina.evaluate("""
            [...document.querySelectorAll('.revela, .linha-tempo li, .acende, .moldura')]
              .map(e => getComputedStyle(e).opacity)""")
        self.assertTrue(opacidades)
        self.assertEqual(set(opacidades), {"1"})

    def test_pilula_marca_secao_atual(self):
        pagina, _, _ = self._abrir()
        pagina.locator("#b").scroll_into_view_if_needed()
        pagina.evaluate("document.getElementById('b').scrollIntoView({block: 'start'})")
        pagina.wait_for_function(
            "document.querySelector('.pilula a[href=\"#b\"]').getAttribute('aria-current') === 'true'",
            timeout=5000)
        self.assertEqual(pagina.locator('.pilula a[aria-current="true"]').count(), 1)


if __name__ == "__main__":
    unittest.main()
