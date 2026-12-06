# Automações para clínicas — página de demonstração

Página estática publicada no GitHub Pages: <https://n1ck0l.github.io/automacoes/>.

Este repositório tem só o site. A ferramenta de prospecção fica num repositório
privado separado.

## Arquivos

| Arquivo | O que é |
|---|---|
| `index.html` | A página inteira: HTML, CSS e JavaScript, sem dependências externas |
| `fonts/` | Inter, JetBrains Mono e Plus Jakarta Sans hospedadas aqui (sem Google Fonts) |
| `og-image.png` | Imagem de prévia ao compartilhar o link |
| `demonstracao.pdf` | PDF baixado pelo botão da página, gerado a partir do `index.html` |
| `tests/test_site.py` | Testes da página (estáticos e no navegador) |

## Personalização pelo link

- `?clinica=Nome` mostra o nome da clínica no topo e na mensagem do WhatsApp
  (até 60 caracteres, inserido como texto).
- `&seg=odonto` ou `&seg=medico` escolhe o exemplo da simulação.

## Medição de acesso

Desligada. Para ligar, crie um site no [GoatCounter](https://www.goatcounter.com)
(sem cookies) e preencha `CONTADOR_URL` no fim do `index.html`. Cada acesso
registra o `?clinica=`, ou seja, qual clínica abriu a demonstração.

## PDF da demonstração

O `demonstracao.pdf` sai da folha de impressão (`@media print`) do
`index.html`. Ele é gerado pelo `gerar_demo_pdf.py` do repositório da
ferramenta, que lê o `index.html` desta pasta e grava o PDF aqui.

## Testes

```bash
pip install playwright && playwright install chromium
python -m unittest discover -s tests -v
```

O teste no navegador abre o arquivo local e bloqueia qualquer requisição
externa. O CI (`.github/workflows/testes.yml`) roda os mesmos testes a cada push.

## Licença

Código sob a licença MIT (ver `LICENSE`). As fontes em `fonts/` seguem a
SIL Open Font License 1.1.
