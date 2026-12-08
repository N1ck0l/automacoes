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
# projetos que levam o link "Quero algo parecido" (o app de rede é código aberto, não serviço)
COM_PARECIDO = SLUGS - {"app-rede"}
# nomes de ferramenta que o dono do negócio não precisa ler na página em português
JARGAO = {"Node.js", "React", "Docker", "Supabase", "PostgreSQL", "Python", "Kotlin", "Django",
          "Spring Boot", "Express", "SQLite", "Vercel", "Room", "Material 3", "full-stack", "APIs"}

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
        for secao in ("servicos", "projetos", "sobre", "processo", "duvidas", "contato"):
            self.assertIn(secao, self.doc.ids, secao)
        for removida in ("historia", "stack"):
            self.assertNotIn(removida, self.doc.ids, removida)
        self.assertNotIn("linha-tempo", self.html)
        self.assertEqual(set(re.findall(r'data-projeto="([^"]+)"', self.html)), SLUGS)

    def test_etiquetas_e_selo_falam_com_o_dono_do_negocio(self):
        etiquetas = re.findall(r'<ul class="tags">(.*?)</ul>', self.html, re.S)
        etiquetas += re.findall(r'<li class="servico.*?<ul>(.*?)</ul>', self.html, re.S)
        self.assertTrue(etiquetas)
        textos = {t.strip() for bloco in etiquetas for t in re.findall(r"<li>(.*?)</li>", bloco)}
        self.assertEqual(textos & JARGAO, set())
        selo = re.search(r'<p class="selo[^"]*">(.*?)</p>', self.html).group(1)
        self.assertNotIn("full-stack", selo)
        self.assertIn("Aracaju", selo)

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

    def test_projetos_tem_mensagem_propria_no_whatsapp(self):
        pagina, _, _ = self._abrir_vigiado()
        mensagens = pagina.eval_on_selector_all("[data-projeto]", """els => Object.fromEntries(els.map(e => {
            const a = e.querySelector('.js-whatsapp');
            return [e.dataset.projeto, a ? new URL(a.href).searchParams.get('text') : null];
        }))""")
        self.assertEqual({k for k, v in mensagens.items() if v}, COM_PARECIDO)
        for projeto in COM_PARECIDO:
            self.assertTrue(mensagens[projeto].startswith("Olá, Nickolas! Vi no seu site"), projeto)
        self.assertEqual(len(set(mensagens[p] for p in COM_PARECIDO)), len(COM_PARECIDO))

    def test_chamada_para_conversa_depois_dos_projetos(self):
        pagina, _, _ = self._abrir_vigiado()
        self.assertEqual(pagina.locator("#projetos .cta-meio .js-whatsapp").count(), 1)

    def test_menu_no_celular_mostra_so_tres_itens(self):
        pagina, _, _ = self._abrir_vigiado(largura=375)
        visiveis = pagina.eval_on_selector_all(".pilula a", "els => els.filter(a => a.offsetWidth).map(a => a.textContent.trim())")
        self.assertEqual(visiveis, ["Serviços", "Projetos", "Contato"])
        self.assertLessEqual(pagina.evaluate("(() => { const n = document.querySelector('.pilula'); return n.scrollWidth - n.clientWidth })()"), 0)
        pagina, _, _ = self._abrir_vigiado(largura=1280)
        self.assertEqual(pagina.eval_on_selector_all(".pilula a", "els => els.filter(a => a.offsetWidth).length"), 6)

    def _botao_fixo_visivel(self, pagina):
        return pagina.evaluate("""(() => { const b = document.querySelector('.whatsapp-fixo');
            if (!b) return null; const r = b.getBoundingClientRect(); const c = getComputedStyle(b);
            return c.display !== 'none' && r.height > 0 && c.visibility !== 'hidden' && c.opacity !== '0' && r.bottom <= innerHeight && r.top >= 0; })()""")

    def test_botao_fixo_do_whatsapp_no_celular(self):
        pagina, _, _ = self._abrir_vigiado(largura=375)
        self.assertIs(self._botao_fixo_visivel(pagina), False)  # no topo já tem o botão do hero
        pagina.evaluate("document.getElementById('projetos').scrollIntoView()")
        pagina.wait_for_function("document.querySelector('.whatsapp-fixo')?.classList.contains('mostrar')", timeout=3000)
        pagina.wait_for_timeout(400)
        self.assertIs(self._botao_fixo_visivel(pagina), True)
        texto = parse_qs(urlparse(pagina.locator(".whatsapp-fixo").get_attribute("href")).query)["text"][0]
        self.assertTrue(texto.startswith("Olá, Nickolas"))
        pagina.evaluate("document.querySelector('.cta-meio').scrollIntoView({block: 'center'})")
        pagina.wait_for_function("!document.querySelector('.whatsapp-fixo').classList.contains('mostrar')", timeout=3000)
        pagina.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        pagina.wait_for_function("!document.querySelector('.whatsapp-fixo').classList.contains('mostrar')", timeout=3000)
        pagina.wait_for_timeout(400)
        self.assertIs(self._botao_fixo_visivel(pagina), False)  # no fim já tem o botão do contato

    def test_botao_fixo_nao_aparece_no_computador(self):
        pagina, _, _ = self._abrir_vigiado(largura=1280)
        pagina.evaluate("document.getElementById('projetos').scrollIntoView()")
        pagina.wait_for_timeout(500)
        self.assertIs(self._botao_fixo_visivel(pagina), False)

    def test_sem_rolagem_horizontal_em_320px(self):
        pagina, _, _ = self._abrir_vigiado(largura=320)
        self.assertLessEqual(pagina.evaluate("document.documentElement.scrollWidth"), 320)


if __name__ == "__main__":
    unittest.main()
