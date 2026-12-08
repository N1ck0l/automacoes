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

    def _pausar(self, pagina):
        pagina.click(".pausar-movimento")
        pagina.wait_for_function("window.__movimento && window.__movimento.pausado === true", timeout=2000)

    def test_botao_pausar_para_tudo(self):
        pagina, _, erros = self._abrir()
        pagina.wait_for_function("window.__fundoCodigo && window.__fundoCodigo.rodando === true")
        self._pausar(pagina)
        self.assertEqual(pagina.get_attribute(".pausar-movimento", "aria-pressed"), "true")
        self.assertTrue(pagina.evaluate("document.documentElement.classList.contains('sem-movimento')"))
        self.assertFalse(pagina.evaluate("window.__fundoCodigo.rodando"))
        self.assertEqual(pagina.evaluate("getComputedStyle(document.querySelector('.faixa ul')).animationPlayState"), "paused")
        palavra = pagina.locator(".troca-palavra").text_content()
        pagina.wait_for_timeout(3000)
        self.assertEqual(pagina.locator(".troca-palavra").text_content(), palavra)
        # e volta
        pagina.click(".pausar-movimento")
        pagina.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")  # o clique levou a página até o rodapé
        pagina.wait_for_function("window.__fundoCodigo.rodando === true", timeout=2000)
        self.assertEqual(pagina.get_attribute(".pausar-movimento", "aria-pressed"), "false")
        self.assertEqual(erros, [])

    def test_pausa_fica_guardada(self):
        pagina, _, _ = self._abrir()
        self._pausar(pagina)
        pagina.reload()
        pagina.wait_for_load_state("load")
        self.assertTrue(pagina.evaluate("window.__movimento.pausado"))
        self.assertEqual(pagina.get_attribute(".pausar-movimento", "aria-pressed"), "true")
        self.assertFalse(pagina.evaluate("window.__fundoCodigo.rodando"))

    def test_botao_pausar_escondido_sem_js(self):
        pagina, _, _ = self._abrir(js=False)
        self.assertFalse(pagina.is_visible(".pausar-movimento"))

    def _estado_entradas(self, pagina):
        return pagina.evaluate("""[...document.querySelectorAll('.entrada')].map(e => {
            const c = getComputedStyle(e); return [e.dataset.entra, c.opacity, c.transform, c.clipPath]; })""")

    def test_entradas_comecam_escondidas_e_diferentes(self):
        pagina, _, _ = self._abrir()
        estados = self._estado_entradas(pagina)
        self.assertEqual({e[1] for e in estados}, {"0"})
        self.assertEqual(len({e[2] for e in estados}), 4, estados)  # cada entrada tem o próprio ponto de partida

    def test_entradas_terminam_visiveis(self):
        for movimento, js in (("no-preference", True), ("reduce", True), ("no-preference", False)):
            pagina, _, _ = self._abrir(movimento=movimento, js=js)
            pagina.evaluate("document.querySelector('.entrada').scrollIntoView({behavior: 'instant', block: 'start'})")
            pagina.wait_for_timeout(1600)
            for entra, opacidade, transform, clip in self._estado_entradas(pagina):
                self.assertEqual((opacidade, transform, clip), ("1", "none", "none"), f"{entra} {movimento} js={js}")

    def test_paralaxe_so_com_movimento(self):
        pagina, _, _ = self._abrir()
        linha = "getComputedStyle(document.querySelector('.moldura')).animationTimeline"
        self.assertIn("view", pagina.evaluate(linha))
        self._pausar(pagina)
        self.assertNotIn("view", pagina.evaluate(linha))
        pagina, _, _ = self._abrir(movimento="reduce")
        self.assertNotIn("view", pagina.evaluate(linha))

    def _mudancas_no_numero(self, pagina):
        pagina.evaluate("""window.__mudancas = 0;
            new MutationObserver(() => window.__mudancas++).observe(document.querySelector('.sobre-fatos strong'),
              {childList: true, characterData: true, subtree: true});""")
        pagina.evaluate("document.querySelector('.sobre-fatos').scrollIntoView({behavior: 'instant'})")
        pagina.wait_for_timeout(1500)
        return pagina.evaluate("window.__mudancas"), pagina.locator(".sobre-fatos strong").text_content()

    def test_numeros_contam_ate_o_valor_real(self):
        pagina, _, _ = self._abrir()
        mudancas, texto = self._mudancas_no_numero(pagina)
        self.assertGreater(mudancas, 3)
        self.assertEqual(texto, "30 min")
        pagina, _, _ = self._abrir(movimento="reduce")
        self.assertEqual(self._mudancas_no_numero(pagina), (0, "30 min"))

    def test_brilho_segue_o_ponteiro(self):
        pagina, _, _ = self._abrir()
        cartao = pagina.locator(".servico")
        cartao.scroll_into_view_if_needed()
        caixa = cartao.bounding_box()
        pagina.mouse.move(caixa["x"] + 30, caixa["y"] + 20)
        pagina.wait_for_timeout(100)
        self.assertEqual(cartao.evaluate("e => e.style.getPropertyValue('--brilho-x')"), "30px")


if __name__ == "__main__":
    unittest.main()
