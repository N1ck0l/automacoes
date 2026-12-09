# Nickolas Felipe — site e demonstrações

Site estático publicado no GitHub Pages: <https://n1ck0l.github.io/automacoes/>.

Este repositório tem só o site. A ferramenta de prospecção fica num repositório
privado separado.

## Páginas

| Endereço | Arquivo | Para quem |
|---|---|---|
| `/` | `index.html` | Empresas do Brasil: todos os serviços, projetos, história e contato |
| `/en/` | `en/index.html` | Clientes de fora (Upwork, Contra), mesmo conteúdo em inglês |
| `/clinicas/` | `clinicas/index.html` | Demonstração para clínicas, com preços e simulação do atendimento |
| `/restaurantes/` | `restaurantes/index.html` | Caixa para bares e restaurantes, feito a partir do caixa em uso num bar de praia |
| `/en/restaurants/` | `en/restaurants/index.html` | A mesma página de restaurantes, em inglês, para clientes de fora |
| `/en/clinics/` | `en/clinics/index.html` | Página curta para clínicas de fora, com a triagem no WhatsApp e a plataforma da clínica de imagem (sem NFS-e e sem preço) |

`/`, `/en/`, `/restaurantes/`, `/en/restaurants/` e `/en/clinics/` usam o mesmo visual e as mesmas animações, em `assets/`.
A página de clínicas é independente (CSS e JS no próprio arquivo).

## Links antigos de clínicas

Os links enviados antes da mudança (`/automacoes/?clinica=Nome&seg=odonto`)
continuam funcionando: um script no topo do `index.html` da raiz manda qualquer
acesso com `?clinica=` ou `?seg=` para `/clinicas/`, mantendo os parâmetros.

Na página de clínicas:

- `?clinica=Nome` mostra o nome da clínica no topo e na mensagem do WhatsApp
  (até 60 caracteres, inserido como texto).
- `&seg=odonto` ou `&seg=medico` escolhe o exemplo da simulação.

## Arquivos

| Arquivo | O que é |
|---|---|
| `assets/site.css`, `assets/site.js` | Visual e animações de `/` e `/en/`, sem bibliotecas externas |
| `assets/foto.webp`, `assets/retrato.webp` | Foto da seção "Sobre" e o retrato redondo do topo |
| `assets/video/`, `assets/cenas/` | Cenas em vídeo (`<cena>.mp4` e `.webm`) e seus pôsteres, mais as imagens dos serviços |
| `ferramentas/codificar.sh` | Corta, comprime e confere o peso de uma cena (`codificar.sh <entrada> <cena> [--duracao s] [--fusao s] [--largura px] [--foco x,y,l,a]`) |
| `ferramentas/telas.py` | Põe uma captura real (ou a tela apagada) no lugar da tela verde-menta de uma cena (`telas.py <entrada> <saida> --tela X0,Y0,X1,Y1 <captura[@desfoque]\|gravacao.mp4\|apagada>`); precisa de numpy e Pillow |
| `assets/projetos/` | Capturas dos projetos (`<projeto>-<n>.webp`), com nome, logo e foto de exemplo no lugar dos do cliente |
| `fonts/` | Inter, JetBrains Mono, Plus Jakarta Sans e Instrument Serif (itálico), hospedadas aqui |
| `og-image.png`, `apple-touch-icon.png` | Prévia ao compartilhar e ícone da tela inicial |
| `demonstracao.pdf` | PDF baixado na página de clínicas |
| `tests/` | Testes das páginas, das animações e das capturas |

## Animações

Fundo de código, palavra que troca no título, títulos que acendem com a rolagem,
faixa corrida, menu em pílula, linha do tempo e capturas que entram ao rolar.
Em `/` e `/en/` há ainda efeitos de cinema: tarjas pretas no topo que abrem com a
rolagem (só em telas largas), a cena do projeto principal que cresce até as bordas
do cartão, títulos que sobem de trás de uma máscara e uma granulação leve e parada
sobre as cenas.
Animam só `transform` e `opacity` (o canvas é a exceção), param fora da tela e
respeitam o "reduzir movimento" do sistema: nesse caso a página abre no estado
final. Sem JavaScript, todo o conteúdo aparece.

## Cenas em vídeo

As cenas de `/` e `/en/` são ambientação feita por IA (imagens no Gemini, vídeo no
Google Flow). Regras: telas em branco verde-menta, sem texto ou logotipo legível,
sem rosto em foco, câmera parada e volta sem emenda. As telas dos sistemas são
sempre capturas reais: o `telas.py` acha a tela menta em cada quadro e encaixa a
captura em perspectiva (a triagem usa a simulação de `/clinicas/`; o totem da clínica e o painel das placas
são as telas reais dos repositórios privados, sem logo nem nome do cliente e com dados de exemplo); celular sem
captura que sirva fica com a tela apagada. Tela pequena na cena recebe um recorte aproximado do sistema
(`midia-bruta/telas/caixa-*-perto.png`), não a tela inteira encolhida: letra miúda vira rabisco. A captura
ganha o brilho que a tela tinha na cena e um reflexo leve. O filete claro que a foto deixa entre a moldura preta e a
tela (o vidro pegando luz) é escurecido até a cor da moldura: sobre tela escura ele vira uma borda tracejada. Onde a tela muda durante o vídeo, entra uma gravação
(`midia-bruta/telas/*-tela.mp4`): na triagem, a simulação de `/clinicas/` rodando (a conversa no celular e, no monitor,
a ficha da recepção sendo preenchida no mesmo passo); nas outras, o próprio sistema em uso numa cópia com banco de teste
e dados de exemplo: o caixa abre uma mesa, lança itens e fecha uma conta com troco; o totem emite uma senha; o painel das
placas abre o QR e os toques de uma placa; o site da psicóloga é rolado; no Raio X ENEM, uma questão é respondida. Nome,
logo e foto de cliente não aparecem: no lugar entram um nome de exemplo ("Seu Restaurante", "Nome da Psicóloga"), um
ícone neutro e um retrato genérico, todos nítidos, porque mancha desfocada no meio da tela parece defeito de imagem.
O cursor é desenhado na gravação, porque a foto do navegador não o mostra.
A captura tem de ter a proporção da tela da cena (o `telas.py` estica para caber), então é recortada antes.
Na cena das placas, o QR do cartão é um QR de verdade, que abre este site: a IA desenha um que não abre nada e muda de um
quadro para outro, e ele é coberto quadro a quadro antes de a tela entrar. O `midia-bruta/qr_confere.py` lê o código de
volta no vídeo final, módulo por módulo, e acusa se a compressão trocou algum. Na cena da loja das estrelas, a folha
que a IA deixou em branco na moldura da parede recebe um certificado de exemplo impresso: o
`midia-bruta/certificado_moldura.py` acha os cantos da folha, apaga o arabesco que a IA desenhou e multiplica a tinta do
certificado sobre o papel, para a luz e a sombra da cena continuarem por cima. Depois, o vídeo passa pelo `codificar.sh`.
O rodapé avisa isso em toda página que usa uma cena.

Toda cena passa pelo mesmo tratamento de cor (`VISUAL` no `codificar.sh`): menos
saturação, meios-tons puxando para o verde-menta e cantos mais escuros. As imagens
dos serviços usam o mesmo filtro, em 1200×900 e qualidade 74.

Nitidez das telas: o vídeo sai tão largo quanto o material permite onde a página o mostra grande (topo e cena da
clínica em 1920, a largura do bruto) e com folga para telas de alta densidade nas outras (1280; a das placas,
960×960), e cada `--foco x,y,l,a` (frações do quadro) marca a área
de uma tela para o H.264 gastar mais qualidade ali do que no cenário. O `codificar.sh` tenta primeiro a melhor
qualidade e desce uma escada (crf 24, 26, 28, depois foco mais fraco) até o arquivo caber no orçamento; o pôster sai do
primeiro quadro da cena já tratada, na maior qualidade que cabe em 90 KB. A página oferece o MP4 antes do WebM, porque
o VP9 ignora o foco; o WebM fica para quem não toca H.264. No celular em pé, o topo usa um recorte vertical da mesma
cena (`topo-celular`, 810×1080): o quadro largo encolhido deixava a tela do notebook com um sexto dos pixels do
aparelho.

O vídeo só é baixado perto da tela e só toca com metade dele visível. Com
"reduzir movimento", economia de dados ou animações pausadas, fica o pôster.

Orçamento de peso (conferido pelos testes e pelo `codificar.sh`): topo até
1,5 MB, topo no celular até 800 KB, demais vídeos até 700 KB, todos os vídeos
juntos até 12 MB, pôsteres até 90 KB e imagens até 180 KB. O material bruto
fica em `midia-bruta/`, fora do Git.

## Nomes de clientes

O site descreve os clientes pelo tipo de negócio. Os testes conferem isso
comparando o texto das páginas com uma lista de nomes guardada só como hash
(`tests/nomes_clientes.py`), para a lista não ficar pública.

## PDF da demonstração

O `demonstracao.pdf` sai da folha de impressão (`@media print`) de
`clinicas/index.html`, gerado pelo `gerar_demo_pdf.py` do repositório da
ferramenta.

## Testes

```bash
pip install playwright && playwright install chromium
python -m unittest discover -s tests -v
```

Os testes no navegador abrem os arquivos locais e bloqueiam qualquer requisição
externa. O CI (`.github/workflows/testes.yml`) roda os mesmos testes a cada push.

## Licença

Código sob a licença MIT (ver `LICENSE`). As fontes em `fonts/` seguem a
SIL Open Font License 1.1.
