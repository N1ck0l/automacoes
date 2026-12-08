import hashlib
import unittest
from unittest import mock

from tests import nomes_clientes


def _hash(texto):
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


class TestAcharNomes(unittest.TestCase):
    def test_achar_nomes_detecta_hash_conhecido(self):
        hashes = set(nomes_clientes.HASHES) | {_hash("nome ficticio teste")}
        with mock.patch.object(nomes_clientes, "HASHES", hashes):
            self.assertEqual(nomes_clientes.achar_nomes("um Nome Ficticio Teste aqui"),
                             ["nome ficticio teste"])
            self.assertEqual(nomes_clientes.achar_nomes("texto limpo"), [])

    def test_ignora_tags_e_pontuacao(self):
        hashes = set(nomes_clientes.HASHES) | {_hash("nome ficticio")}
        with mock.patch.object(nomes_clientes, "HASHES", hashes):
            self.assertEqual(nomes_clientes.achar_nomes("<b>Nome</b> Ficticio, ok"), ["nome ficticio"])

    def test_lista_real_carregada(self):
        self.assertGreaterEqual(len(nomes_clientes.HASHES), 12)


if __name__ == "__main__":
    unittest.main()
