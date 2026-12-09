"""Efeitos de cinema de / e /en/: tarjas no topo, cena do caso que cresce, granulação e títulos que sobem.
Todos somem com "reduzir movimento" e com o botão de pausa (a granulação fica: é textura parada, não movimento)."""
import unittest

from tests.test_redesenho import PAGINAS
from tests.test_site import PLAYWRIGHT_OK

if PLAYWRIGHT_OK:
    from playwright.sync_api import sync_playwright

# altura visível da tarja de cima: altura do ::before vezes a escala vertical da transformação
TARJA = """() => {
    const e = getComputedStyle(document.querySelector('.hero-filme'), '::before');
    if (e.content === 'none' || e.display === 'none') return 0;
    const m = new DOMMatrix(e.transform === 'none' ? undefined : e.transform);
    return parseFloat(e.height) * m.d;
}"""
SOBE = """(sel) => [...document.querySelectorAll(sel + ' .palavra-sobe')]
    .map(p => new DOMMatrix(getComputedStyle(p).transform === 'none' ? undefined : getComputedStyle(p).transform).f)"""


@unittest.skipUnless(PLAYWRIGHT_OK, "Playwright/Chromium indisponível")
class TestCinema(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw = sync_playwright().start()
        cls.navegador = cls._pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.navegador.close()
        cls._pw.stop()

    def _abrir(self, arquivo, largura=1440, altura=900, movimento="no-preference", pausado=False):
        contexto = self.navegador.new_context(viewport={"width": largura, "height": altura}, reduced_motion=movimento)
        self.addCleanup(contexto.close)
        pagina = contexto.new_page()
        if pausado:
            pagina.add_init_script("localStorage.setItem('movimento', 'pausado')")
        pagina.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())
        pagina.goto(arquivo.resolve().as_uri())
        pagina.wait_for_load_state("load")
        pagina.wait_for_timeout(200)
        return pagina

    def _rolar(self, pagina, y):
        pagina.evaluate(f"window.scrollTo(0, {y})")
        pagina.wait_for_timeout(400)

    def _centro(self, pagina, seletor, onde="center"):
        pagina.evaluate(f"document.querySelector('{seletor}').scrollIntoView({{behavior: 'instant', block: '{onde}'}})")
        pagina.wait_for_timeout(400)

    def test_tarjas_de_cinema_abrem_com_a_rolagem(self):
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo)
            self.assertGreater(pagina.evaluate(TARJA), 20, arquivo.parent.name)
            self._rolar(pagina, 400)
            self.assertLess(pagina.evaluate(TARJA), 1, arquivo.parent.name)

    def test_tarja_de_baixo_aparece_na_primeira_tela(self):
        for largura, altura in ((1440, 900), (1920, 1080), (1280, 720)):
            pagina = self._abrir(PAGINAS[0], largura, altura)
            fundo = pagina.evaluate("""() => { const h = document.querySelector('.hero-filme');
                const e = getComputedStyle(h, '::after'); return h.getBoundingClientRect().top + parseFloat(e.top) + parseFloat(e.height); }""")
            self.assertLessEqual(fundo, altura + 1, f"{largura}x{altura}")
            self.assertGreater(fundo, altura - 120, f"{largura}x{altura}")

    def test_tarjas_nao_cobrem_o_texto_do_topo(self):
        # as tarjas ficam entre a cena e o texto: o texto e o botão continuam por cima
        pagina = self._abrir(PAGINAS[0])
        z = pagina.evaluate("""() => [getComputedStyle(document.querySelector('.hero-filme'), '::before').zIndex,
            getComputedStyle(document.querySelector('.hero-filme .hero-grade')).zIndex].map(Number)""")
        self.assertLess(z[0], z[1])

    def test_sem_tarjas_no_celular_sem_movimento_ou_pausado(self):
        for opcoes in ({"largura": 390, "altura": 844}, {"movimento": "reduce"}, {"pausado": True}):
            pagina = self._abrir(PAGINAS[0], **opcoes)
            self.assertEqual(pagina.evaluate(TARJA), 0, opcoes)

    def test_tela_do_caixa_fica_a_vista_no_topo(self):
        # a tela do caixa está à direita na cena: no celular o recorte vem para cima dela; no computador a cena vai
        # para a direita, longe do texto. Pôster e vídeo têm o mesmo enquadramento, para nada pular quando o vídeo entra.
        posicao = """() => ['.cena-poster', 'video'].map(s => getComputedStyle(document.querySelector('.hero-cena ' + s)).objectPosition)"""
        for arquivo in PAGINAS:
            celular = self._abrir(arquivo, 390, 844).evaluate(posicao)
            self.assertEqual(celular[0], celular[1], arquivo.parent.name)
            self.assertGreater(float(celular[0].split("%")[0]), 55, arquivo.parent.name)
            computador = self._abrir(arquivo).evaluate(posicao)
            self.assertEqual(computador[0], computador[1], arquivo.parent.name)
            self.assertLess(float(computador[0].split("%")[0]), 50, arquivo.parent.name)

    def test_cartao_das_lojas_tem_foto_do_tamanho_das_cenas_vizinhas(self):
        # o cartão das lojas não tem vídeo, mas não fica só no texto ao lado de dois cartões com cena: leva uma foto
        # parada, com descrição, no mesmo formato das cenas vizinhas, para os títulos ficarem na mesma linha
        medidas = """() => {
            const caixa = s => document.querySelector(s).getBoundingClientRect();
            const foto = document.querySelector('[data-projeto="lojas"] .cena img');
            return foto && {
                carregou: foto.complete && foto.naturalWidth > 0, descricao: foto.alt, preguica: foto.loading,
                foto: caixa('[data-projeto="lojas"] .cena').height, vizinha: caixa('[data-projeto="triagem"] .cena').height,
                titulo: caixa('[data-projeto="lojas"] h3').top, titulo_vizinho: caixa('[data-projeto="placas"] h3').top,
            };
        }"""
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo)
            self._centro(pagina, '[data-projeto="lojas"]')
            pagina.wait_for_timeout(600)
            m = pagina.evaluate(medidas)
            self.assertIsNotNone(m, f"{arquivo.parent.name}: cartão das lojas sem foto")
            self.assertTrue(m["carregou"], arquivo.parent.name)
            self.assertGreater(len(m["descricao"]), 30, arquivo.parent.name)
            self.assertEqual(m["preguica"], "lazy", arquivo.parent.name)
            self.assertAlmostEqual(m["foto"], m["vizinha"], delta=2, msg=arquivo.parent.name)
            self.assertAlmostEqual(m["titulo"], m["titulo_vizinho"], delta=2, msg=arquivo.parent.name)

    def test_janelinha_pequena_tem_um_so_jogo_de_botoes_inteiros(self):
        # a janela pequena dos projetos encolhe a barra do navegador: os três pontinhos não podem repetir nem sair cortados
        import base64
        # lê a foto da barra dentro da própria página (canvas), para o teste não depender de Pillow
        vermelhos = """async (b64) => {
            const foto = new Image(); foto.src = 'data:image/png;base64,' + b64; await foto.decode();
            const tela = document.createElement('canvas'); tela.width = foto.naturalWidth; tela.height = 16;
            const c = tela.getContext('2d'); c.drawImage(foto, 0, 0);
            const px = c.getImageData(0, 0, tela.width, 16).data, linhas = [];
            for (let y = 0; y < 16; y++) { const linha = [];
                for (let x = 0; x < tela.width; x++) { const i = (y * tela.width + x) * 4; linha.push(px[i] > 200 && px[i + 1] < 150 && px[i + 2] < 150); }
                linhas.push(linha); }
            return linhas;
        }"""
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo)
            pagina.add_style_tag(content=".js .moldura { opacity: 1 !important; transform: none !important; transition: none !important; animation: none !important; }")
            alvo = pagina.locator(".ampliavel-mini .moldura-navegador").first
            alvo.scroll_into_view_if_needed()
            pagina.wait_for_timeout(300)
            vermelho = pagina.evaluate(vermelhos, base64.b64encode(alvo.screenshot()).decode())
            largura = len(vermelho[0])
            colunas = [any(linha[x] for linha in vermelho) for x in range(largura)]
            grupos = sum(1 for x in range(largura) if colunas[x] and (x == 0 or not colunas[x - 1]))
            self.assertEqual(grupos, 1, f"{arquivo.parent.name}: {grupos} botões vermelhos na barra")
            linhas = [y for y in range(16) if any(vermelho[y])]
            self.assertGreater(min(linhas), 1, f"{arquivo.parent.name}: botão cortado em cima")
            self.assertLess(max(linhas), 14, f"{arquivo.parent.name}: botão cortado embaixo")

    def test_video_do_topo_certo_para_cada_tela(self):
        # em pé no celular, o recorte vertical; deitado ou no computador, a cena inteira, com o MP4 (que tem foco na tela) na frente
        for arquivo in PAGINAS:
            for largura, altura, esperado in ((390, 844, ["topo-celular.mp4"]), (844, 390, ["topo.mp4", "topo.webm"]), (1440, 900, ["topo.mp4", "topo.webm"])):
                pagina = self._abrir(arquivo, largura, altura)
                pagina.wait_for_timeout(600)
                fontes = pagina.evaluate("[...document.querySelectorAll('#topo video source')].map(s => s.getAttribute('src').split('/').pop())")
                self.assertEqual(fontes, esperado, f"{arquivo.parent.name} {largura}x{altura}")

    def test_celular_deitado_mostra_o_botao_na_primeira_tela(self):
        # com o celular deitado sobra pouca altura: o título encolhe para o botão do WhatsApp caber sem rolar
        for arquivo in PAGINAS:
            for largura, altura in ((750, 340), (844, 390)):
                pagina = self._abrir(arquivo, largura, altura)
                botao = pagina.evaluate("document.querySelector('#topo .acoes .btn').getBoundingClientRect().bottom")
                self.assertLessEqual(botao, altura, f"{arquivo.parent.name} {largura}x{altura}")

    def test_blocos_de_servico_sem_vao_no_fim(self):
        # os quatro blocos têm a mesma altura: nenhum termina com um vão bem maior que o dos vizinhos depois do último serviço
        sobras = """() => [...document.querySelectorAll('.bloco-servico')].map(b =>
            b.getBoundingClientRect().bottom - [...b.querySelectorAll('.servico-item')].pop().getBoundingClientRect().bottom)"""
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo)
            self._centro(pagina, ".blocos-servico")
            pagina.wait_for_timeout(600)
            vaos = pagina.evaluate(sobras)
            self.assertEqual(len(vaos), 4, arquivo.parent.name)
            self.assertLess(max(vaos) - min(vaos), 70, f"{arquivo.parent.name}: {vaos}")

    def test_cena_do_caso_cresce_com_a_rolagem(self):
        escala = "() => new DOMMatrix(getComputedStyle(document.querySelector('.caso-cena')).transform === 'none' ? undefined : getComputedStyle(document.querySelector('.caso-cena')).transform).a * (parseFloat(getComputedStyle(document.querySelector('.caso-cena')).scale) || 1)"
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo)
            self._centro(pagina, ".caso-cena", "start")
            pagina.evaluate("window.scrollBy(0, -window.innerHeight * 0.85)")
            pagina.wait_for_timeout(400)
            self.assertLess(pagina.evaluate(escala), 0.92, arquivo.parent.name)
            self._centro(pagina, ".caso-cena")
            self.assertAlmostEqual(pagina.evaluate(escala), 1, delta=0.01, msg=arquivo.parent.name)

    def test_texto_do_caso_entra_depois_da_cena(self):
        opacidade = "() => parseFloat(getComputedStyle(document.querySelector('.caso-texto')).opacity)"
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo)
            self._centro(pagina, ".caso-texto", "start")
            pagina.evaluate("window.scrollBy(0, -window.innerHeight * 0.95)")
            pagina.wait_for_timeout(400)
            self.assertLess(pagina.evaluate(opacidade), 0.5, arquivo.parent.name)
            self._centro(pagina, ".caso-texto")
            self.assertEqual(pagina.evaluate(opacidade), 1, arquivo.parent.name)

    def test_paginas_de_setor_sem_efeito_de_cinema(self):
        # /en/clinics/ usa os mesmos cartões de caso: o texto deles não pode ganhar a entrada ligada à rolagem
        pagina = self._abrir(PAGINAS[0].parent / "en/clinics/index.html")
        self.assertEqual(pagina.evaluate("getComputedStyle(document.querySelector('.caso-texto')).animationName"), "none")

    def test_cena_do_caso_parada_sem_movimento_ou_pausado(self):
        for opcoes in ({"movimento": "reduce"}, {"pausado": True}):
            pagina = self._abrir(PAGINAS[0], **opcoes)
            self._centro(pagina, ".caso-cena", "end")
            for seletor in (".caso-cena", ".caso-texto"):
                self.assertEqual(pagina.evaluate(f"getComputedStyle(document.querySelector('{seletor}')).animationName"), "none", opcoes)

    def test_granulacao_leve_sobre_toda_cena(self):
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo)
            graos = pagina.evaluate("""() => [...document.querySelectorAll('.cena')].map(c => {
                const e = getComputedStyle(c, '::after');
                return [e.backgroundImage.includes('feTurbulence'), e.pointerEvents, parseFloat(e.opacity), Number(e.zIndex)];
            })""")
            self.assertTrue(graos, arquivo.parent.name)
            for tem, eventos, opacidade, z in graos:
                self.assertTrue(tem, arquivo.parent.name)
                self.assertEqual(eventos, "none")
                self.assertGreater(opacidade, 0)
                self.assertLessEqual(opacidade, 0.12)
                self.assertGreater(z, 1)  # por cima do vídeo (z-index 1)

    def test_titulos_sobem_de_tras_da_mascara(self):
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo)
            antes = pagina.evaluate(SOBE, "#t-contato")
            self.assertTrue(antes, arquivo.parent.name)
            self.assertTrue(all(f > 0 for f in antes), arquivo.parent.name)
            self._centro(pagina, "#t-contato")
            pagina.wait_for_timeout(1600)
            self.assertTrue(all(abs(f) < 0.5 for f in pagina.evaluate(SOBE, "#t-contato")), arquivo.parent.name)

    def test_no_fim_da_pagina_todo_titulo_visivel_subiu(self):
        # numa tela baixa, o último título pode nunca chegar aos 90% de cima: no fim da página ele sobe mesmo assim
        for arquivo in PAGINAS:
            pagina = self._abrir(arquivo, 1440, 420)
            self._rolar(pagina, 10 ** 6)
            pagina.wait_for_timeout(1600)
            presos = pagina.evaluate("""() => [...document.querySelectorAll('.acende')]
                .filter(t => { const r = t.getBoundingClientRect(); return r.top < innerHeight && r.bottom > 0 && !t.classList.contains('subiu'); })
                .map(t => t.id)""")
            self.assertEqual(presos, [], arquivo.parent.name)

    def test_titulos_parados_sem_movimento_ou_pausado(self):
        for opcoes in ({"movimento": "reduce"}, {"pausado": True}):
            pagina = self._abrir(PAGINAS[0], **opcoes)
            deslocamentos = pagina.evaluate(SOBE, "#t-contato")
            self.assertTrue(deslocamentos, opcoes)
            self.assertTrue(all(f == 0 for f in deslocamentos), opcoes)


if __name__ == "__main__":
    unittest.main()
