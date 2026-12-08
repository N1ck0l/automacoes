# Site-portfólio: página principal, inglês e demonstração para clínicas

Data: 2026-12-07

## Intenção

O Nickolas vende tecnologia para qualquer empresa (sites, lojas, plataformas com
pagamento, sistemas internos, bots, automações, apps e tráfego pago) e quer
ganhar em dólar com clientes de fora. O site atual só fala com clínicas e, na
versão em inglês, descreve os projetos em vez de mostrá-los. O objetivo é um
site que **mostra o que já foi construído**, com animações marcantes, e que
funciona para empresas do Brasil e de fora.

## Metas

- Página principal em português para empresas do Brasil, com todos os serviços.
- Página em inglês (`/en/`) no mesmo nível visual, para Upwork/Contra.
- Demonstração para clínicas preservada em `/clinicas/`, como página de setor.
- Projetos mostrados com capturas reais em molduras de navegador/celular.
- Animações inspiradas nas técnicas que o Nickolas gostou (ver abaixo), com
  identidade própria.

## Não-metas

- Escolher e configurar domínio próprio (fica para depois; tudo segue no
  `n1ck0l.github.io/automacoes/` até lá).
- Mudar preços, textos ou fluxo da demonstração para clínicas.
- Blog, CMS ou qualquer back-end.

## Anti-metas (falharia mesmo funcionando)

- Parecer cópia do site "Viver de Sites" (cores, layout, foto atrás do título
  com o mesmo enquadramento azul). Usamos as técnicas, não a identidade.
- Mostrar nome, logo ou dado pessoal de cliente em texto ou imagem.
- Afirmar algo que os READMEs não sustentam (ex.: "em produção" sem prova).
- Quebrar links já enviados a clínicas (`/automacoes/?clinica=...&seg=...`).
- Página pesada ou com animação que trava no celular, ou que ignora
  "reduzir movimento".

## Restrições

- GitHub Pages, arquivos estáticos, sem build. HTML/CSS/JS sem dependências
  externas (mesma regra do site atual: fontes locais, nenhuma requisição fora).
- Testes em `tests/` (unittest + Playwright) continuam passando no CI.
- Repositório público: nada da ferramenta de prospecção, nada de segredo.

## Abordagens consideradas

1. **Um site com três páginas estáticas (escolhida).** `/` em português,
   `/en/` em inglês, `/clinicas/` com a demonstração atual. CSS/JS de animação
   compartilhados num arquivo `assets/`. Simples, rápido, mantém o padrão do repo.
2. **Gerador estático (Astro/Vite).** Reaproveitaria componentes entre PT e EN,
   mas traz build, dependências e muda o fluxo de publicação. Exagero para três
   páginas.
3. **Uma página só com troca de idioma em JS.** Menos arquivos, mas pior para
   Google/prévias de link e mistura públicos (Brasil × fora).

## Decisões do Nickolas

- Domínio: depois. Nomes testados e recusados: nome próprio, Engenho, Lâmina,
  Alavanca, Nickode, Xaxado, Circuito.
- Capturas de tela: sim, com nomes, logos e dados pessoais escondidos.
- Clientes descritos pelo tipo de negócio.
- Foto: vai tirar uma foto nova (fundo liso, luz de janela, camiseta escura).
  Até lá, o topo funciona sem foto; o espaço da foto fica pronto.

## Desenho

### Estrutura de arquivos

```
index.html            página principal em português (nova)
en/index.html         página em inglês (reescrita no novo visual)
clinicas/index.html   demonstração atual, movida da raiz, caminhos ajustados
assets/site.css       estilos e animações compartilhados por / e /en/
assets/site.js        animações compartilhadas
assets/projetos/      capturas (webp) já com nomes e logos escondidos
fonts/, og-image.png, apple-touch-icon.png, demonstracao.pdf   ficam onde estão
```

Redirecionamento: se `/` recebe `?clinica=` ou `?seg=`, um script no `<head>`
faz `location.replace("clinicas/" + location.search)` antes de pintar a página.

### Animações (técnicas, não identidade)

1. Fundo de código: canvas com caracteres (letras, `{}`, `<>`, `01`) flutuando
   devagar, alguns acendendo em verde-menta. Pausa fora da tela e em aba oculta.
2. Título gigante com a palavra que troca: "sites", "sistemas", "bots",
   "automações" (EN: websites, systems, bots, automations).
3. Títulos que acendem palavra por palavra conforme a rolagem.
4. Faixa correndo com frases curtas.
5. Menu flutuante em pílula com destaque que desliza até a seção atual.
6. Linha do tempo da história (2022 primeiros jogos → hoje sistemas em
   produção), com a linha se desenhando e cartões em sequência.
7. Projetos: capturas em moldura de navegador/celular que entram com leve
   paralaxe.

Todas animam só `transform`/`opacity`, pausam fora da tela e, com
`prefers-reduced-motion`, a página abre no estado final.

### Conteúdo

- Mesmos projetos da página em inglês publicada (clínica de exames em destaque,
  caixa de restaurante, triagem no WhatsApp, placas NFC/QR, plataformas de
  estudo, loja de estrelas, lojas virtuais, sites de psicólogas, bot de
  ofertas, app Android), agora com capturas.
- Selo "em produção" só onde o README confirma uso real.
- Linha do tempo com datas tiradas do GitHub (repositórios de 2022 a 2026).
- Português: preços continuam só na página de clínicas.

### Capturas

Rodar localmente, com dados fictícios, os projetos que têm modo de
demonstração; esconder nomes/logos com recorte ou desfoque antes de salvar.
Projetos que só existem no servidor do cliente dependem de capturas enviadas
pelo Nickolas. Sem captura, o cartão continua só com texto (nunca com imagem
falsa).

## Fica a critério de quem constrói

Paleta exata dentro da identidade atual (tinta verde-escura + menta), textos
finais, ordem dos projetos, quais capturas entram primeiro.

## Regras da mídia feita por IA (2026-12-08)

As cenas de `/` e `/en/` são só ambientação, geradas por IA. Telas em branco
verde-menta, sem texto, logotipo ou QR legível, sem rosto em foco (mãos podem),
câmera parada e primeiro quadro igual ao último, para o vídeo voltar sem emenda.
O que mostra um sistema é sempre captura real, com nomes desfocados. Toda página
com cena leva no rodapé o aviso de que as cenas foram geradas por IA.
