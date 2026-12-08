"""Gera as imagens de prévia de link (1200×630) das páginas que usam assets/.

Uso, na raiz do repositório:  python3 ferramentas/gerar_previas.py
Precisa de Playwright com Chromium e de Pillow (só na máquina; o site não depende disso).
Cada imagem sai em PNG com paleta, para ficar abaixo de 150 KB.
"""

import io
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent

FOTO = '<img class="foto" src="assets/foto.webp" alt="">'
CAIXA = ('<figure class="tela"><img src="assets/projetos/restaurante-1.webp" alt=""></figure>')

PREVIAS = {
    "og-principal.png": ("pt-BR", "Sites, sistemas e automações · Para todo o Brasil",
                         "Eu construo <em>sistemas</em> que fazem sua empresa andar sozinha.", FOTO),
    "og-principal-en.png": ("en", "Websites, systems and automation · Remote from Brazil",
                            "I build <em>systems</em> that give your team its hours back.", FOTO),
    "og-restaurantes.png": ("pt-BR", "Caixa para bares e restaurantes · Funciona sem internet",
                            "Um caixa que não para quando a <em>internet</em> cai.", CAIXA),
    "og-restaurants-en.png": ("en", "Point of sale for bars and restaurants · Works offline",
                              "A point of sale that keeps going when the <em>internet</em> drops.", CAIXA),
    "og-clinics-en.png": ("en", "WhatsApp intake and clinic systems · Remote, worldwide",
                          "Patients get answered. Your front desk gets it <em>organized</em>.", FOTO),
}

MOLDE = """<!DOCTYPE html><html lang="{lang}"><head><meta charset="UTF-8"><style>
@font-face {{ font-family: "Jakarta"; font-weight: 800; src: url("fonts/plus-jakarta-sans-latin.woff2"); }}
@font-face {{ font-family: "Serifa"; font-style: italic; src: url("fonts/instrument-serif-italic-latin.woff2"); }}
@font-face {{ font-family: "Mono"; font-weight: 500; src: url("fonts/jetbrains-mono-latin.woff2"); }}
@font-face {{ font-family: "Inter"; font-weight: 600; src: url("fonts/inter-latin.woff2"); }}
* {{ box-sizing: border-box; margin: 0; }}
body {{ width: 1200px; height: 630px; overflow: hidden; position: relative; color: #F7F5F0;
  background: radial-gradient(55% 70% at 85% 80%, rgba(52, 211, 153, .22), transparent 70%), #0A1A14; }}
.texto {{ position: absolute; left: 72px; top: 70px; width: 640px; z-index: 2; }}
.selo {{ display: inline-flex; align-items: center; gap: 10px; padding: 8px 16px; border-radius: 999px;
  border: 1px solid rgba(247, 245, 240, .14); font: 500 17px/1.3 "Mono"; color: #A7F3D0; }}
.selo::before {{ content: ""; width: 9px; height: 9px; border-radius: 50%; background: #34D399; }}
h1 {{ margin-top: 30px; font: 800 66px/1.02 "Jakarta"; letter-spacing: -.04em; }}
em {{ font: italic 400 72px/1 "Serifa"; letter-spacing: 0; color: #34D399; }}
.marca {{ position: absolute; left: 72px; bottom: 56px; display: flex; align-items: center; gap: 14px;
  font: 600 22px/1 "Inter"; z-index: 2; }}
.marca b {{ display: grid; place-items: center; width: 46px; height: 46px; border-radius: 12px;
  background: #34D399; color: #0A1A14; font: 800 24px/1 "Jakarta"; }}
.foto {{ position: absolute; right: 40px; bottom: 0; height: 600px; z-index: 1;
  -webkit-mask-image: linear-gradient(90deg, transparent, #000 22%, #000 78%, transparent), linear-gradient(180deg, #000 70%, transparent);
  -webkit-mask-composite: source-in; }}
.tela {{ position: absolute; right: -120px; top: 150px; width: 640px; border-radius: 16px; overflow: hidden;
  border: 1px solid rgba(247, 245, 240, .14); box-shadow: 0 40px 80px -20px rgba(0, 0, 0, .7);
  transform: perspective(1400px) rotateY(-14deg); background: #12291F; z-index: 1; }}
.tela::before {{ content: ""; display: block; height: 30px; background:
  radial-gradient(circle at 18px 15px, #F87171 5px, transparent 5.5px),
  radial-gradient(circle at 36px 15px, #FBBF24 5px, transparent 5.5px),
  radial-gradient(circle at 54px 15px, #34D399 5px, transparent 5.5px), #12291F; }}
.tela img {{ display: block; width: 100%; }}
</style></head><body>
<div class="texto"><p class="selo">{selo}</p><h1>{titulo}</h1></div>
{visual}
<p class="marca"><b>N</b>Nickolas Felipe</p>
</body></html>"""


def main():
    with sync_playwright() as p:
        navegador = p.chromium.launch()
        pagina = navegador.new_page(viewport={"width": 1200, "height": 630})
        temporario = RAIZ / "_previa.html"
        try:
            for nome, (lang, selo, titulo, visual) in PREVIAS.items():
                temporario.write_text(MOLDE.format(lang=lang, selo=selo, titulo=titulo, visual=visual), encoding="utf-8")
                pagina.goto(temporario.as_uri())
                pagina.wait_for_load_state("load")
                pagina.evaluate("document.fonts.ready")
                imagem = Image.open(io.BytesIO(pagina.screenshot())).convert("RGB")
                imagem.quantize(colors=128, method=Image.Quantize.MEDIANCUT).save(RAIZ / nome, optimize=True)
                print(nome, (RAIZ / nome).stat().st_size // 1024, "KB")
        finally:
            temporario.unlink(missing_ok=True)
            navegador.close()


if __name__ == "__main__":
    main()
