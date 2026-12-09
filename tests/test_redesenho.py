"""Seções redesenhadas de / e /en/ (Tarefas 6 a 10 do plano): topo com cena, serviços por resultado,
projetos com cena e ampliação, sobre com foto, processo com linha, dúvidas, contato e rodapé."""

import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

from tests.nomes_clientes import achar_nomes
from tests.test_site import PLAYWRIGHT_OK

PASTA_SITE = Path(__file__).resolve().parent.parent
PT, EN = PASTA_SITE / "index.html", PASTA_SITE / "en" / "index.html"
PAGINAS = [PT, EN]
IDS = {PT: {"sobre": "sobre", "projetos": "projetos", "servicos": "servicos", "contato": "contato"},
       EN: {"sobre": "about", "projetos": "work", "servicos": "services", "contato": "contact"}}
RETRATO = {PT: "Você fala direto com o Nickolas", EN: "You talk directly to Nickolas"}
# os números do "sobre" são fatos; quem muda um valor aqui precisa da confirmação do Nickolas
NUMEROS_COMBINADOS = ["4", "1", "30 min"]
SEM_PROVA = ("tráfego pago", "paid traffic", "paid ads", "google ads", "meta ads")
VITRINES = ["restaurante", "estudos", "estrelas", "psicologas"]
EMAIL = "nickolasfelipe225@gmail.com"

if PLAYWRIGHT_OK:
    from playwright.sync_api import sync_playwright


class _Arvore(HTMLParser):
    """Árvore mínima: cada elemento guarda tag, atributos, filhos e texto."""

    VAZIOS = {"img", "source", "br", "meta", "link", "input", "hr", "use", "path", "rect", "circle"}

    def __init__(self):
        super().__init__()
        self.raiz = {"tag": "#", "a": {}, "filhos": [], "texto": ""}
        self._pilha = [self.raiz]

    def handle_starttag(self, tag, attrs):
        el = {"tag": tag, "a": dict(attrs), "filhos": [], "texto": ""}
        self._pilha[-1]["filhos"].append(el)
        if tag not in self.VAZIOS:
            self._pilha.append(el)

    def handle_startendtag(self, tag, attrs):
        self._pilha[-1]["filhos"].append({"tag": tag, "a": dict(attrs), "filhos": [], "texto": ""})

    def handle_endtag(self, tag):
        for i in range(len(self._pilha) - 1, 0, -1):
            if self._pilha[i]["tag"] == tag:
                del self._pilha[i:]
                return

    def handle_data(self, data):
        for el in self._pilha:
            el["texto"] += data


def _arvore(pagina):
    a = _Arvore()
    a.feed(pagina.read_text(encoding="utf-8"))
    return a.raiz


def _todos(el, teste):
    achados = []
    for f in el["filhos"]:
        if teste(f):
            achados.append(f)
        achados += _todos(f, teste)
    return achados


def _classe(nome):
    return lambda el: nome in (el["a"].get("class") or "").split()


def _id(valor):
    return lambda el: el["a"].get("id") == valor


def _um(el, teste):
    achados = _todos(el, teste)
    return achados[0] if achados else None


class TestTopo(unittest.TestCase):
    def test_primeira_imagem_e_o_poster(self):
        for pagina in PAGINAS:
            html = pagina.read_text(encoding="utf-8")
            precargas = re.findall(r'<link rel="preload"[^>]*>', html)
            imagens = [p for p in precargas if 'as="image"' in p]
            # uma pré-carga para cada formato de tela; a condição de uma é o contrário da outra, então só uma vale
            self.assertEqual(len(imagens), 2, pagina.parent.name)
            celular = "(max-width: 900px) and (max-aspect-ratio: 3/4)"
            self.assertIn("assets/cenas/topo-celular-poster.webp", imagens[0], pagina.parent.name)
            self.assertIn(f'media="{celular}"', imagens[0], pagina.parent.name)
            self.assertIn("assets/cenas/topo-poster.webp", imagens[1], pagina.parent.name)
            self.assertIn(f'media="not all and {celular}"', imagens[1], pagina.parent.name)
            self.assertFalse([p for p in precargas if 'as="video"' in p or ".mp4" in p or ".webm" in p])
            self.assertNotIn('assets/foto.webp" as="image"', html)

    def test_topo_com_cena_veu_e_sem_canvas(self):
        for pagina in PAGINAS:
            topo = _um(_arvore(pagina), _id("topo"))
            video = _um(_um(topo, _classe("cena")), lambda e: e["tag"] == "video")
            self.assertTrue(video["a"]["data-mp4"].endswith("assets/video/topo.mp4"), pagina.parent.name)
            self.assertTrue(video["a"]["data-mp4-celular"].endswith("assets/video/topo-celular.mp4"))
            self.assertIsNotNone(_um(topo, _classe("hero-veu")), pagina.parent.name)
            self.assertNotIn("fundo-codigo", pagina.read_text(encoding="utf-8"), pagina.parent.name)

    def test_retrato_ao_lado_do_botao(self):
        for pagina in PAGINAS:
            topo = _um(_arvore(pagina), _id("topo"))
            retrato = _um(topo, _classe("retrato"))
            self.assertIsNotNone(retrato, pagina.parent.name)
            self.assertIn(RETRATO[pagina], " ".join(retrato["texto"].split()))
            img = _um(retrato, lambda e: e["tag"] == "img")
            self.assertEqual((img["a"].get("width"), img["a"].get("height")), ("56", "56"))


class TestServicos(unittest.TestCase):
    def test_servicos_em_quatro_blocos(self):
        for pagina in PAGINAS:
            blocos = _todos(_arvore(pagina), _classe("bloco-servico"))
            self.assertEqual(len(blocos), 4, pagina.parent.name)
            fontes = set()
            for bloco in blocos:
                img = _um(bloco, lambda e: e["tag"] == "img")
                self.assertRegex(img["a"].get("src", ""), r"assets/cenas/servicos-[a-z]+-1\.webp$")
                for atributo in ("alt", "width", "height"):
                    self.assertTrue(img["a"].get(atributo), f"{pagina.parent.name}: {atributo}")
                self.assertEqual(img["a"].get("loading"), "lazy")
                fontes.add(img["a"]["src"])
                self.assertGreaterEqual(len(_todos(bloco, lambda e: e["tag"] == "h4")), 1)
            self.assertEqual(len(fontes), 4, pagina.parent.name)

    def test_cada_bloco_lista_dois_servicos(self):
        # um bloco com um serviço só deixa um vão ao lado dos vizinhos: os quatro listam dois, cada um com texto e etiquetas
        for pagina in PAGINAS:
            for bloco in _todos(_arvore(pagina), _classe("bloco-servico")):
                itens = _todos(bloco, _classe("servico-item"))
                titulo = _um(bloco, lambda e: e["tag"] == "h3")["texto"].strip()
                self.assertEqual(len(itens), 2, f"{pagina.parent.name}: {titulo}")
                for item in itens:
                    self.assertTrue(_um(item, lambda e: e["tag"] == "h4")["texto"].strip())
                    self.assertGreater(len(_um(item, lambda e: e["tag"] == "p")["texto"].strip()), 40)
                    self.assertEqual(len(_todos(_um(item, _classe("tags")), lambda e: e["tag"] == "li")), 3)

    def test_sem_servico_sem_prova(self):
        for pagina in PAGINAS:
            html = pagina.read_text(encoding="utf-8").lower()
            for termo in SEM_PROVA:
                self.assertNotIn(termo, html, f"{pagina.parent.name}: {termo}")


class TestProjetos(unittest.TestCase):
    def _projeto(self, pagina, slug):
        return _um(_arvore(pagina), lambda e: e["a"].get("data-projeto") == slug)

    def test_projeto_principal_tem_visual(self):
        for pagina in PAGINAS:
            caso = self._projeto(pagina, "clinica-imagem")
            self.assertIsNotNone(_um(caso, _classe("cena")), pagina.parent.name)
            self.assertEqual(len(_todos(_um(caso, _classe("construi")), lambda e: e["tag"] == "li")), 6)
            self.assertEqual(len(_todos(caso, _classe("etapa"))), 4)

    def test_cada_vitrine_tem_cena(self):
        for pagina in PAGINAS:
            vitrines = _todos(_arvore(pagina), _classe("vitrine"))
            self.assertEqual([v["a"]["data-projeto"] for v in vitrines], VITRINES, pagina.parent.name)
            for v in vitrines:
                cenas = _todos(v, _classe("cena"))
                self.assertEqual(len(cenas), 1, v["a"]["data-projeto"])
                video = _um(cenas[0], lambda e: e["tag"] == "video")
                self.assertTrue(video["a"]["data-mp4"].endswith(f"assets/video/{v['a']['data-projeto']}.mp4"))
                self.assertEqual(len(_todos(v, _classe("ampliavel"))), 2, v["a"]["data-projeto"])

    def test_cartoes_com_cena(self):
        for pagina in PAGINAS:
            for slug in ("triagem", "placas"):
                self.assertIsNotNone(_um(self._projeto(pagina, slug), _classe("cena")), f"{pagina.parent.name} {slug}")

    def test_ampliavel_aponta_para_a_captura(self):
        for pagina in PAGINAS:
            for link in _todos(_arvore(pagina), _classe("ampliavel")):
                self.assertEqual(link["tag"], "a")
                img = _um(link, lambda e: e["tag"] == "img")
                self.assertEqual(link["a"]["href"], img["a"]["src"])
                self.assertTrue((pagina.parent / link["a"]["href"]).is_file(), link["a"]["href"])


class TestSobre(unittest.TestCase):
    def test_sobre_tem_foto(self):
        for pagina in PAGINAS:
            sobre = _um(_arvore(pagina), _id(IDS[pagina]["sobre"]))
            img = _um(sobre, lambda e: e["tag"] == "img")
            self.assertIn("Nickolas", img["a"].get("alt", ""), pagina.parent.name)
            self.assertEqual(img["a"].get("loading"), "lazy")

    def test_numeros_sao_os_combinados(self):
        for pagina in PAGINAS:
            fatos = _um(_arvore(pagina), _classe("sobre-fatos"))
            valores = [" ".join(e["texto"].split()) for e in _todos(fatos, lambda e: e["tag"] == "strong")]
            self.assertEqual(valores, NUMEROS_COMBINADOS, pagina.parent.name)

    def test_depoimento_so_com_tipo_de_negocio(self):
        for pagina in PAGINAS:
            for d in _todos(_arvore(pagina), _classe("depoimento")):
                self.assertTrue(d["a"].get("data-negocio"), pagina.parent.name)
                self.assertEqual(achar_nomes(d["texto"]), [])


class TestFim(unittest.TestCase):
    def test_duvidas_ampliadas(self):
        for pagina in PAGINAS:
            self.assertGreaterEqual(len(_todos(_arvore(pagina), lambda e: e["tag"] == "details")), 8, pagina.parent.name)

    def test_contato_tem_cena(self):
        for pagina in PAGINAS:
            contato = _um(_arvore(pagina), _id(IDS[pagina]["contato"]))
            video = _um(_um(contato, _classe("cena")), lambda e: e["tag"] == "video")
            self.assertTrue(video["a"]["data-mp4"].endswith("assets/video/contato.mp4"))
            self.assertIsNotNone(_um(contato, _classe("contato-veu")))

    def test_contato_tem_dois_caminhos(self):
        for pagina in PAGINAS:
            contato = _um(_arvore(pagina), _id(IDS[pagina]["contato"]))
            links = [a["a"].get("href", "") for a in _todos(contato, lambda e: e["tag"] == "a")]
            self.assertTrue(any(h.startswith("https://wa.me/") for h in links), pagina.parent.name)
            self.assertIn(f"mailto:{EMAIL}", links, pagina.parent.name)

    def test_rodape_completo(self):
        outros = {PT: ('href="clinicas/"', 'href="restaurantes/"', 'href="en/"'),
                  EN: ('href="clinics/"', 'href="restaurants/"', 'href="../"')}
        for pagina in PAGINAS:
            rodape = re.search(r'<footer class="rodape">.*?</footer>', pagina.read_text(encoding="utf-8"), re.S).group(0)
            self.assertIn('class="aviso-ia"', rodape)
            self.assertIn('class="pausar-movimento"', rodape)
            for link in outros[pagina]:
                self.assertIn(link, rodape, f"{pagina.parent.name}: {link}")


@unittest.skipUnless(PLAYWRIGHT_OK, "Playwright/Chromium indisponível")
class TestRedesenhoNavegador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw = sync_playwright().start()
        cls.navegador = cls._pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.navegador.close()
        cls._pw.stop()

    def _abrir(self, arquivo, largura=1280, altura=900, movimento="reduce", js=True):
        contexto = self.navegador.new_context(viewport={"width": largura, "height": altura},
                                              reduced_motion=movimento, java_script_enabled=js)
        self.addCleanup(contexto.close)
        pagina = contexto.new_page()
        erros = []
        pagina.on("pageerror", lambda e: erros.append(str(e)))
        pagina.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())
        pagina.goto(arquivo.resolve().as_uri())
        pagina.wait_for_load_state("load")
        pagina.__erros = erros
        return pagina

    def _altura(self, pagina, seletor):
        return pagina.evaluate(f"document.querySelector('{seletor}').getBoundingClientRect().height")

    def test_topo_cabe_na_primeira_tela(self):
        for arquivo in PAGINAS:
            for largura, altura in ((390, 844), (1440, 900)):
                pagina = self._abrir(arquivo, largura, altura)
                base = pagina.evaluate("""() => [document.querySelector('h1'), document.querySelector('.hero .btn')]
                    .map(e => e.getBoundingClientRect().bottom)""")
                for b in base:
                    self.assertLess(b, altura, f"{arquivo.parent.name} {largura}px: {base}")

    def test_titulo_visivel_desde_o_primeiro_quadro(self):
        # o h1 é o maior elemento da primeira tela: se nasce transparente, o LCP espera a animação de entrada
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo, 390, 844, movimento="no-preference")
            self.assertEqual(pagina.evaluate("getComputedStyle(document.querySelector('h1')).opacity"), "1", arquivo.parent.name)

    def test_palavras_apagadas_com_contraste(self):
        # título que acende: a palavra ainda apagada precisa de contraste 3:1 (texto grande), o que pede opacidade >= 0,5
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo, 1280, 900, movimento="no-preference")
            opacidades = pagina.evaluate("""() => [...document.querySelectorAll('.acende .palavra:not(.acesa)')]
                .map(p => parseFloat(getComputedStyle(p).opacity))""")
            self.assertTrue(opacidades, arquivo.parent.name)
            self.assertGreaterEqual(min(opacidades), 0.5, arquivo.parent.name)

    def test_ao_abrir_so_baixa_o_poster_do_topo(self):
        for arquivo in PAGINAS:
            # celular em pé (em qualquer densidade de tela) recebe o recorte vertical; deitado e computador, a cena inteira
            for largura, altura, densidade, esperado in ((390, 844, 1, "topo-celular-poster.webp"), (390, 844, 3, "topo-celular-poster.webp"),
                                                         (844, 390, 3, "topo-poster.webp"), (1440, 900, 1, "topo-poster.webp")):
                contexto = self.navegador.new_context(viewport={"width": largura, "height": altura}, device_scale_factor=densidade)
                self.addCleanup(contexto.close)
                pagina = contexto.new_page()
                pedidos = []
                pagina.on("request", lambda r: pedidos.append(r.url.rsplit("/", 1)[-1]) if r.url.endswith("-poster.webp") else None)
                pagina.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())
                pagina.goto(arquivo.resolve().as_uri())
                pagina.wait_for_load_state("load")
                pagina.wait_for_timeout(300)
                nome = f"{arquivo.parent.name} {largura}x{altura} @{densidade}: {pedidos}"
                self.assertEqual(pedidos[0], esperado, nome)
                outro_topo = {"topo-poster.webp", "topo-celular-poster.webp"} - {esperado}
                self.assertFalse(outro_topo & set(pedidos), nome)
                # o navegador adianta imagens preguiçosas a até ~2.500 px da tela; o resto da página espera a rolagem
                for longe in ("placas-poster.webp", "contato-poster.webp"):
                    self.assertNotIn(longe, pedidos, nome)

    def test_texto_do_topo_legivel(self):
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo)
            camadas = pagina.evaluate("""() => ['.hero .cena', '.hero-veu', '.hero-texto'].map(s => {
                const el = document.querySelector(s), r = el.getBoundingClientRect();
                return {z: +getComputedStyle(el.closest('.hero > *') || el).zIndex || 0, w: r.width}; })""")
            cena, veu, texto = camadas
            self.assertLess(cena["z"], veu["z"], arquivo.parent.name)
            self.assertLess(veu["z"], texto["z"], arquivo.parent.name)
            self.assertGreater(veu["w"], 300)

    def test_servicos_curtos_no_celular(self):
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo, 390, 844)
            self.assertLessEqual(self._altura(pagina, f"#{IDS[arquivo]['servicos']}"), 1500, arquivo.parent.name)

    def test_projetos_curtos_no_celular(self):
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo, 390, 844)
            self.assertLessEqual(self._altura(pagina, f"#{IDS[arquivo]['projetos']}"), 4500, arquivo.parent.name)

    def test_pagina_no_celular_mais_curta(self):
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo, 390, 844)
            self.assertLessEqual(pagina.evaluate("document.documentElement.scrollHeight"), 10000, arquivo.parent.name)

    def test_captura_abre_ampliada(self):
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo, 1280, 900)
            link = pagina.locator(".vitrine .ampliavel").first
            link.scroll_into_view_if_needed()
            link.focus()
            pagina.keyboard.press("Enter")
            pagina.wait_for_selector("dialog.ampliar[open]", timeout=2000)
            largura = pagina.evaluate("document.querySelector('dialog.ampliar img').getBoundingClientRect().width")
            self.assertGreaterEqual(largura, 1280 * 0.8, arquivo.parent.name)
            pagina.keyboard.press("Escape")
            pagina.wait_for_selector("dialog.ampliar:not([open])", state="attached", timeout=2000)
            self.assertTrue(pagina.evaluate("document.activeElement === document.querySelector('.vitrine .ampliavel')"))
            # clique fora da imagem também fecha
            link.click()
            pagina.wait_for_selector("dialog.ampliar[open]", timeout=2000)
            pagina.mouse.click(5, 5)
            pagina.wait_for_selector("dialog.ampliar:not([open])", state="attached", timeout=2000)
            self.assertEqual(pagina.__erros, [])

    def test_processo_com_linha(self):
        for arquivo in PAGINAS:
            for js in (True, False):
                pagina = self._abrir(arquivo, 1280, 900, movimento="reduce", js=js)
                valor = pagina.evaluate("getComputedStyle(document.querySelector('.passos')).getPropertyValue('--progresso').trim()")
                self.assertEqual(valor, "1", f"{arquivo.parent.name} js={js}")

    def test_processo_linha_cresce_com_a_rolagem(self):
        pagina = self._abrir(PT, 1280, 900, movimento="no-preference")
        progresso = "+getComputedStyle(document.querySelector('.passos')).getPropertyValue('--progresso')"
        self.assertEqual(pagina.evaluate(progresso), 0)
        pagina.evaluate("document.querySelector('.passos').scrollIntoView({behavior: 'instant', block: 'center'})")
        pagina.wait_for_timeout(300)
        self.assertGreater(pagina.evaluate(progresso), 0)


if __name__ == "__main__":
    unittest.main()
