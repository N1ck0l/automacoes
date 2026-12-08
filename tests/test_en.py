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
COM_PARECIDO = SLUGS - {"app-rede"}  # o app de rede é código aberto, não serviço
# nomes de ferramenta que o dono do negócio não precisa ler
JARGAO = {"Node.js", "React", "Docker", "Supabase", "PostgreSQL", "Python", "Kotlin", "Django", "Spring Boot",
          "Express", "SQLite", "Vercel", "Room", "Material 3", "Full-stack", "full-stack", "APIs", "Webhooks",
          "Telegram API", "Local web app"}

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

    def test_secoes(self):
        for secao in ("services", "work", "about", "process", "faq", "contact"):
            self.assertIn(secao, self.doc.ids, secao)
        for removida in ("story", "stack"):
            self.assertNotIn(removida, self.doc.ids, removida)
        self.assertNotIn("linha-tempo", self.html)

    def test_etiquetas_e_selo_falam_com_o_dono_do_negocio(self):
        etiquetas = re.findall(r'<ul class="tags">(.*?)</ul>', self.html, re.S)
        etiquetas += re.findall(r'<li class="servico.*?<ul>(.*?)</ul>', self.html, re.S)
        textos = {t.strip() for bloco in etiquetas for t in re.findall(r"<li>(.*?)</li>", bloco)}
        self.assertTrue(textos)
        self.assertEqual(textos & JARGAO, set())
        selo = re.search(r'<p class="selo[^"]*">(.*?)</p>', self.html).group(1)
        self.assertNotIn("ull-stack", selo)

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

    def test_projetos_tem_mensagem_propria_no_whatsapp(self):
        pagina, _, _ = self._abrir()
        mensagens = pagina.eval_on_selector_all("[data-projeto]", """els => Object.fromEntries(els.map(e => {
            const a = e.querySelector('.js-whatsapp');
            return [e.dataset.projeto, a ? new URL(a.href).searchParams.get('text') : null];
        }))""")
        self.assertEqual({k for k, v in mensagens.items() if v}, COM_PARECIDO)
        for projeto in COM_PARECIDO:
            self.assertTrue(mensagens[projeto].startswith("Hi Nickolas, I saw"), projeto)
        self.assertEqual(len(set(mensagens[p] for p in COM_PARECIDO)), len(COM_PARECIDO))

    def test_chamada_para_conversa_depois_dos_projetos(self):
        pagina, _, _ = self._abrir()
        self.assertEqual(pagina.locator("#work .cta-meio .js-whatsapp").count(), 1)

    def test_menu_no_celular_mostra_so_tres_itens(self):
        pagina, _, _ = self._abrir(largura=375)
        visiveis = pagina.eval_on_selector_all(".pilula a", "els => els.filter(a => a.offsetWidth).map(a => a.textContent.trim())")
        self.assertEqual(visiveis, ["Services", "Work", "Contact"])
        self.assertLessEqual(pagina.evaluate("(() => { const n = document.querySelector('.pilula'); return n.scrollWidth - n.clientWidth })()"), 0)

    def test_botao_fixo_do_whatsapp_no_celular(self):
        pagina, _, _ = self._abrir(largura=375)
        visivel = """(() => { const b = document.querySelector('.whatsapp-fixo'); if (!b) return null;
            const r = b.getBoundingClientRect(); const c = getComputedStyle(b);
            return c.display !== 'none' && r.height > 0 && c.visibility !== 'hidden' && c.opacity !== '0'; })()"""
        self.assertIs(pagina.evaluate(visivel), False)
        pagina.evaluate("document.getElementById('services').scrollIntoView()")
        pagina.wait_for_function("document.querySelector('.whatsapp-fixo')?.classList.contains('mostrar')", timeout=3000)
        pagina.wait_for_timeout(400)
        self.assertIs(pagina.evaluate(visivel), True)
        texto = parse_qs(urlparse(pagina.locator(".whatsapp-fixo").get_attribute("href")).query)["text"][0]
        self.assertTrue(texto.startswith("Hi Nickolas"))

    def test_sem_rolagem_horizontal_em_320px(self):
        pagina, _, _ = self._abrir(largura=320)
        self.assertLessEqual(pagina.evaluate("document.documentElement.scrollWidth"), 320)


if __name__ == "__main__":
    unittest.main()
