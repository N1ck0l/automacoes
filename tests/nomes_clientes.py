"""Nomes de clientes que não podem aparecer no site.

O repositório é público: aqui ficam só os hashes (sha256 do nome em minúsculas,
sem acentos). Para acrescentar um nome, gere o hash localmente e cole abaixo;
nunca escreva o nome em texto claro neste repositório.
"""

import hashlib
import re
import unicodedata

HASHES = {
    "01c5aa2a4d69d28e552b29e57438f6fdccc928af2a23ff6b03921ef52dfd6aa6",
    "0545493de4891b35576aecdc44e0aacc9c08a4a26b39be3db4dcaa8f489a2bdc",
    "0867483ba62a2b8786ba79c6ccf6ba8fd2c01cb8fdc022ffe00d2235d17ffb8d",
    "0b458173f81bfe80965f7b3178ac7e8459af860560100af0e0094d27f2032d7f",
    "1591c5d0f8b4cdd796049d6464a28621d54556267ef3892d68aa7ddbdfcf9c59",
    "4381b323b64ed6806e15ba86a7f4c92c00735cd24d2279dd5794ecd0596fb97e",
    "694e9e892924130016f52372f6c7932167997ab07d8171c4e1fe1f06a917dce9",
    "b40a2900226e3042de649d3821298ef3a6323b6ebc24c784f964a5640a9990ff",
    "b8c84cb9d7842a2c84d997bcf575a6852f4690b9b5fbfae8c7e91a7fc8bd1229",
    "ba239ebefad77951badb1973089aac5b007a85c641193a00aee6b94f7aa95c58",
    "bda69ebd920464566992abb2a7a3235a1e65c2cde9d249fc1b222e7fcc4856bb",
    "bf8fafd5261a2c95a43edb901016e6ec3bcad302e84d8105a85a73f94d5ab7ba",
    "cff902ac2e410fd8eba6caedca89d26d7ee2294503844dbdee4525fbaa29d702",
    "d7258fdb9770fc262831627ac595ea4291d89544419250b63940678b6dc76a41",
    "dad4e1936df8d74a179216346daeb4e364a360b46ad431b5c2379d420d2fd7de",
    "e10605c80507d7b0b23f0b3e429e17a0cf2d337f6083f3cd79f8b62758f3b663",
    "e121ce4e4096bdecfb4d2e5538a1b376097f5e46fada72e117c608e78340c5af",
    "ee50b99d062956e6e9977732d5b2a80cd02ff833e4c0dbd0ec90144dabfe485a",
    "f213ec608766c3cf182a5e3ef04bf66992ed14f874910b99ad11dc2abcff30b7",
    "f39ed50f83a4fff5f98821bf17c5b98a0956fcab2235a17eadede42640142269",
    "f7290fe40db90f69b5f2cfd809c33f2e44467df087cd0213944f07ba150c606a",
}


def _normalizar(texto):
    sem_acento = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in sem_acento if not unicodedata.combining(c))


def achar_nomes(texto):
    """Devolve os trechos de 1 a 3 palavras do texto cujo hash está em HASHES."""
    palavras = re.findall(r"[a-z0-9]+", _normalizar(re.sub(r"<[^>]+>", " ", texto)))
    achados = []
    for tamanho in (1, 2, 3):
        for i in range(len(palavras) - tamanho + 1):
            trecho = " ".join(palavras[i:i + tamanho])
            if hashlib.sha256(trecho.encode("utf-8")).hexdigest() in HASHES and trecho not in achados:
                achados.append(trecho)
    return achados
