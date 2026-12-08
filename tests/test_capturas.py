"""Capturas dos projetos (assets/projetos/*.webp): leves, referenciadas e com texto alternativo limpo."""

import re
import unittest
from pathlib import Path

from tests.nomes_clientes import achar_nomes
from tests.test_site import _Coletor

PASTA_SITE = Path(__file__).resolve().parent.parent
PASTA_CAPTURAS = PASTA_SITE / "assets" / "projetos"
PAGINAS = [PASTA_SITE / "index.html", PASTA_SITE / "en" / "index.html"]
LIMITE_BYTES = 120_000


class _Molduras(_Coletor):
    """Junta os <img> que estão dentro de <figure class="moldura ...">."""

    def __init__(self):
        super().__init__()
        self.imagens = []
        self._dentro = 0

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        a = dict(attrs)
        if tag == "figure" and "moldura" in (a.get("class") or "").split():
            self._dentro += 1
        elif tag == "img" and self._dentro:
            self.imagens.append(a)

    def handle_endtag(self, tag):
        super().handle_endtag(tag)
        if tag == "figure" and self._dentro:
            self._dentro -= 1


class TestCapturas(unittest.TestCase):
    def test_existem_capturas(self):
        self.assertTrue(list(PASTA_CAPTURAS.glob("*.webp")), "nenhuma captura em assets/projetos/")

    def test_capturas_leves(self):
        for arquivo in PASTA_CAPTURAS.glob("*.webp"):
            self.assertLessEqual(arquivo.stat().st_size, LIMITE_BYTES, arquivo.name)

    def test_nomes_dos_arquivos_sem_cliente(self):
        for arquivo in PASTA_CAPTURAS.iterdir():
            self.assertRegex(arquivo.name, r"^[a-z-]+-\d+\.webp$")
            self.assertEqual(achar_nomes(arquivo.stem.replace("-", " ")), [], arquivo.name)

    def test_capturas_referenciadas_existem(self):
        for pagina in PAGINAS:
            html = pagina.read_text(encoding="utf-8")
            for src in re.findall(r'src="([^"]*assets/projetos/[^"]+)"', html):
                self.assertTrue((pagina.parent / src).resolve().is_file(), f"{pagina.parent.name}: {src}")

    def test_cada_captura_aparece_nas_duas_paginas_no_projeto_certo(self):
        for pagina in PAGINAS:
            html = pagina.read_text(encoding="utf-8")
            for arquivo in PASTA_CAPTURAS.glob("*.webp"):
                slug = arquivo.stem.rsplit("-", 1)[0]
                bloco = re.search(r'data-projeto="%s".*?</(?:li|article)>' % slug, html, re.S)
                self.assertIsNotNone(bloco, f"{pagina.parent.name}: projeto {slug}")
                self.assertIn(f"assets/projetos/{arquivo.name}", bloco.group(0), f"{pagina.parent.name}: {arquivo.name}")
                img = re.search(r'<img[^>]*assets/projetos/%s[^>]*>' % re.escape(arquivo.name), bloco.group(0)).group(0)
                for atributo in ('loading="lazy"', "width=", "height="):
                    self.assertIn(atributo, img, f"{arquivo.name}: {atributo}")

    def test_toda_captura_tem_alt(self):
        for pagina in PAGINAS:
            doc = _Molduras()
            doc.feed(pagina.read_text(encoding="utf-8"))
            for img in doc.imagens:
                alt = (img.get("alt") or "").strip()
                self.assertTrue(alt, f"{pagina.parent.name}: {img.get('src')} sem alt")
                self.assertEqual(achar_nomes(alt), [], alt)


if __name__ == "__main__":
    unittest.main()
