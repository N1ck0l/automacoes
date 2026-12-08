# Site-portfólio Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Página principal em português + página em inglês no novo visual animado, mostrando projetos com capturas reais, e a demonstração de clínicas movida para `/clinicas/` sem quebrar links antigos.

**Architecture:** Três páginas estáticas no GitHub Pages (`/`, `/en/`, `/clinicas/`). `/` e `/en/` compartilham `assets/site.css` e `assets/site.js`; `/clinicas/` continua autocontida. Capturas são geradas fora do repositório (scripts no scratchpad, projetos locais em `~/Documents/PROJETOS PESSOAIS/`) e só os `.webp` finais entram em `assets/projetos/`.

**Tech Stack:** HTML/CSS/JS sem dependências, Python `unittest` + Playwright (Chromium) para testes, Pillow para recorte/desfoque/conversão das capturas.

**Spec:** `docs/superpowers/specs/2026-12-07-site-portfolio-design.md`

## Global Constraints

- Nenhuma requisição externa ao abrir qualquer página (fontes em `fonts/`, sem CDN).
- Nenhum nome de cliente em texto ou imagem. O repositório é público: os nomes **não** podem aparecer nem nos testes. `tests/nomes_clientes.py` guarda só `HASHES` (sha256 de cada nome em minúsculas) e `achar_nomes(texto: str) -> list[str]`, que compara janelas de 1 a 3 palavras do texto com os hashes e devolve os trechos encontrados.
- Selo "em produção"/"in production" só em: portal e agendamento da clínica de exames, caixa do restaurante, placas NFC/QR, triagem no WhatsApp.
- Animações só em `transform`/`opacity` (o canvas é a exceção), pausam fora da tela; com `prefers-reduced-motion: reduce` a página abre no estado final.
- Sem rolagem horizontal em 320 px.
- Links antigos `/?clinica=...&seg=...` continuam abrindo a demonstração personalizada.
- Nenhum `*.py` na raiz do repositório; nada da ferramenta de prospecção.
- Paleta: tinta `#0A1A14`, menta `#34D399`, papel `#F7F5F0`; fontes Plus Jakarta Sans, Inter, Instrument Serif, JetBrains Mono.

## Review Focus

- Link antigo com `?clinica=<script>` ou nome com acento: o redirecionamento repassa a query intacta e a página de clínicas segue escapando o nome (teste na Task 1).
- Aba em segundo plano / canvas fora da tela: o laço do fundo de código para (`requestAnimationFrame` não roda) — teste na Task 2.
- Sem JavaScript: todo o texto e todas as capturas visíveis (nada começa com `opacity:0` sem a classe `js`) — teste na Task 2.
- Celular 320 px com o título gigante e a palavra que troca: sem estouro horizontal — teste nas Tasks 3 e 4.
- Nome de cliente reaparecendo num teste ou doc público: `git grep` por cada nome antes de cada commit (Task 0, Step 3).
- Captura com dado de cliente esquecido: cada `.webp` passa por revisão visual antes do commit (passo explícito na Task 5).

---

### Task 0: Tirar os nomes de clientes dos testes públicos

**Files:**
- Create: `tests/nomes_clientes.py`
- Modify: `tests/test_en.py` (`test_clientes_descritos_pelo_tipo_sem_nome` passa a usar `achar_nomes`)

**Interfaces:**
- Produces: `achar_nomes(texto: str) -> list[str]` — usado pelas Tasks 3, 4 e 5.

- [ ] **Step 1:** Teste `test_achar_nomes_detecta_hash_conhecido` em `tests/test_nomes.py`: com `HASHES` temporariamente acrescido do hash de "nome ficticio teste", `achar_nomes("um Nome Ficticio Teste aqui")` devolve `["nome ficticio teste"]`; `achar_nomes("texto limpo")` devolve `[]`.
- [ ] **Step 2:** Implementar; gerar os hashes localmente a partir da lista de clientes (a lista nunca vai para o repositório).
- [ ] **Step 3:** `python3 -m unittest discover -s tests` → PASS; `git grep -i` por cada nome no repositório (fora do histórico) → vazio.
- [ ] **Step 4:** Commit `test: verificação de nomes de clientes por hash`. Avisar o Nickolas que o commit `8d82043` ainda tem os nomes no histórico; limpar o histórico exige force push, só com o aval dele.

### Task 1: Mover a demonstração para `/clinicas/` com redirecionamento

**Files:**
- Create: `clinicas/index.html` (via `git mv index.html clinicas/index.html`)
- Modify: `tests/test_site.py` (`INDEX`, canonical esperado, caminhos relativos)
- Create (temporário, substituído na Task 3): `index.html` mínimo com o redirecionamento
- Test: `tests/test_raiz.py`

**Interfaces:**
- Produces: URL canônica da demonstração `https://n1ck0l.github.io/automacoes/clinicas/`; script de redirecionamento no `<head>` da raiz, com `id="redireciona-clinicas"`, que a Task 3 mantém.

- [ ] **Step 1:** Em `tests/test_raiz.py`, teste `test_query_de_clinica_vai_para_clinicas`: abrir `index.html?clinica=Odonto%20Sorriso&seg=odonto` no Playwright; esperar URL terminar em `clinicas/index.html?clinica=Odonto%20Sorriso&seg=odonto` (ou `clinicas/?...`) e o topo mostrar "Odonto Sorriso". Teste `test_raiz_sem_query_nao_redireciona`: abrir `index.html`, URL não contém `clinicas`. Teste estático `test_impact_meta_na_raiz`: a meta `impact-site-verification` (valor `19248667-2a94-4b0a-a5dc-e88672066f78`) é a primeira linha dentro do `<head>` da raiz.
- [ ] **Step 2:** Rodar `python3 -m unittest tests.test_raiz -v` → FAIL.
- [ ] **Step 3:** `git mv index.html clinicas/index.html`; prefixar com `../` todo caminho relativo (`fonts/`, `apple-touch-icon.png`, `og-image.png` se relativo, `demonstracao.pdf`); trocar canonical, `og:url` e `url` do JSON-LD para `.../automacoes/clinicas/`; manter `og:image` absoluto. Criar `index.html` raiz com a meta da Impact primeiro e o script `redireciona-clinicas`: se `URLSearchParams(location.search)` tem `clinica` ou `seg`, `location.replace("clinicas/" + location.search + location.hash)`.
- [ ] **Step 4:** Atualizar `tests/test_site.py`: `INDEX = PASTA_SITE / "clinicas" / "index.html"`, canonical esperado `https://n1ck0l.github.io/automacoes/clinicas/`, resolver arquivos referenciados a partir de `INDEX.parent`. Regerar `demonstracao.pdf` não é necessário (conteúdo igual).
- [ ] **Step 5:** `python3 -m unittest discover -s tests` → todos PASS.
- [ ] **Step 6:** Commit `refactor: demonstração de clínicas em /clinicas/ com redirecionamento dos links antigos`.

### Task 2: Biblioteca de animações compartilhada

**Files:**
- Create: `assets/site.css`, `assets/site.js`
- Create: `tests/fixtures/animacoes.html` (página mínima que usa cada componente)
- Test: `tests/test_animacoes.py`

**Interfaces:**
- Produces (marcação que `/` e `/en/` usam; `site.js` liga tudo sozinho no `DOMContentLoaded` e adiciona `js` no `<html>`):
  - `<canvas class="fundo-codigo" aria-hidden="true">` — caracteres flutuando; para o laço quando fora da tela ou `document.hidden`; expõe `window.__fundoCodigo = { rodando: boolean }` para teste.
  - `<span class="troca-palavra" data-palavras="sites|sistemas|bots|automações">sites</span>` — troca a cada 2,4 s; texto inicial é a 1ª palavra (sem JS fica nela).
  - `<h2 class="acende">` — divide em `<span class="palavra">` e acende conforme a rolagem.
  - `<div class="faixa"><ul>…</ul></div>` — faixa contínua (lista duplicada por JS, `aria-hidden` na cópia).
  - `<nav class="pilula">` com links `#secao` — `.indicador` desliza até o link da seção visível (`aria-current="true"`).
  - `<ol class="linha-tempo">` com `<li>` — linha se desenha (`--progresso` 0→1) e itens recebem `.visivel` em sequência.
  - `.revela` — qualquer bloco que entra com fade/subida ao aparecer.
  - `<figure class="moldura moldura-navegador|moldura-celular"><img …></figure>` — molduras das capturas.

- [ ] **Step 1:** Testes em `tests/test_animacoes.py` (abrindo a fixture, rotas externas abortadas):
  - `test_sem_requisicao_externa_e_sem_erro_js`.
  - `test_troca_palavra_muda_o_texto`: após 3 s o texto de `.troca-palavra` ≠ "sites" e está em `data-palavras`.
  - `test_fundo_para_em_aba_oculta`: com o canvas visível `__fundoCodigo.rodando` é `true`; após rolar até o fim (canvas fora da tela) vira `false`.
  - `test_movimento_reduzido_estado_final`: com `reduced_motion="reduce"`, `.troca-palavra` fixa em "sites", todas as `.palavra` acesas, todos os `.linha-tempo li` com `.visivel`, `__fundoCodigo.rodando === false`.
  - `test_sem_js_tudo_visivel`: com `java_script_enabled=False`, opacidade computada de `.revela`, `.linha-tempo li` e `.palavra` é `"1"`.
  - `test_pilula_marca_secao_atual`: rolar até `#b` → link `a[href="#b"]` tem `aria-current="true"`.
- [ ] **Step 2:** `python3 -m unittest tests.test_animacoes -v` → FAIL.
- [ ] **Step 3:** Implementar `assets/site.css` (tokens da paleta, componentes acima, estados iniciais ocultos só sob `.js`, bloco `prefers-reduced-motion`) e `assets/site.js` (IntersectionObserver para tudo; canvas com ~1 caractere por 9000 px², limite de 160, 30 fps, devicePixelRatio ≤ 2).
- [ ] **Step 4:** `python3 -m unittest tests.test_animacoes -v` → PASS.
- [ ] **Step 5:** Commit `feat: biblioteca de animações do site (fundo de código, troca de palavra, rolagem)`.

### Task 3: Página principal em português

**Files:**
- Modify: `index.html` (substitui o mínimo da Task 1; mantém meta da Impact e `redireciona-clinicas` no topo do `<head>`)
- Test: `tests/test_raiz.py` (acrescentar)

**Interfaces:**
- Consumes: componentes da Task 2; `redireciona-clinicas` da Task 1.
- Produces: seções com ids `servicos`, `projetos`, `historia`, `stack`, `processo`, `duvidas`, `contato`; cartões de projeto `<li class="projeto" data-projeto="<slug>">` com slugs `clinica-imagem`, `restaurante`, `triagem`, `placas`, `estudos`, `estrelas`, `lojas`, `psicologas`, `bot-ofertas`, `app-rede` (a Task 6 encaixa as capturas por esses slugs).

- [ ] **Step 1:** Testes: `test_canonical_raiz` (`https://n1ck0l.github.io/automacoes/`, `lang="pt-BR"`), `test_link_para_clinicas_e_en` (há `href="clinicas/"` e `href="en/"`), `test_sem_nomes_de_clientes` (`achar_nomes` no HTML inteiro → `[]`), `test_selo_em_producao_so_nos_permitidos` (os `data-projeto` com selo são exatamente `clinica-imagem`, `restaurante`, `triagem`, `placas`), `test_whatsapp_com_mensagem_em_portugues` (todos `.js-whatsapp` → `wa.me/5579981677954`, texto começa "Olá, Nickolas"), `test_sem_rolagem_horizontal_em_320px`, `test_sem_requisicao_externa_e_sem_erro_js`.
- [ ] **Step 2:** Rodar → FAIL.
- [ ] **Step 3:** Escrever a página: topo escuro com `fundo-codigo`, título "Eu construo **[troca-palavra: sites|sistemas|bots|automações]** que fazem sua empresa andar sozinha." (espaço `.foto-topo` vazio e oculto até existir `assets/foto.webp`), faixa ("Sites", "Lojas virtuais", "Sistemas sob medida", "Bots de WhatsApp e Telegram", "Automações", "Apps", "Tráfego pago"), 8 serviços (mesmos da versão em inglês publicada, traduzidos), projetos (destaque + 9 cartões, textos traduzidos da versão em inglês), linha do tempo (2022 primeiros jogos em Python · 2023 primeiro blog · 2026 monitor de rede e app Android · 2026 primeiros sites para clientes · 2026 sistemas em produção para clínica e restaurante · hoje plataformas com pagamento), stack, processo, dúvidas, contato, rodapé com "Demonstração para clínicas" e "English".
- [ ] **Step 4:** Rodar `python3 -m unittest discover -s tests` → PASS.
- [ ] **Step 5:** Commit `feat: página principal em português com todos os serviços e projetos`.

### Task 4: Página em inglês no novo visual

**Files:**
- Modify: `en/index.html` (reescrita sobre `assets/`, mesmo conteúdo publicado + linha do tempo)
- Modify: `tests/test_en.py` (ajustar seletores; manter testes de nomes, WhatsApp em inglês, 320 px)

**Interfaces:**
- Consumes: Task 2; mesmos `data-projeto` da Task 3; `troca-palavra` com `websites|systems|bots|automations`.

- [ ] **Step 1:** Ajustar `tests/test_en.py`: acrescentar `test_selo_in_production_so_nos_permitidos` (mesma regra da Task 3) e `test_link_para_portugues` (`href="../"`).
- [ ] **Step 2:** Rodar → FAIL nos novos.
- [ ] **Step 3:** Reescrever `en/index.html` com a estrutura da Task 3 em inglês (CSS/JS via `../assets/`).
- [ ] **Step 4:** `python3 -m unittest discover -s tests` → PASS.
- [ ] **Step 5:** Commit `feat: página em inglês no novo visual animado`.

### Task 5: Capturas dos projetos

**Files:**
- Create (fora do repo): `$SCRATCH/capturas/capturar.py` — sobe cada projeto local e captura com Playwright; `$SCRATCH/capturas/tratar.py` — recorta, desfoca regiões listadas e converte para webp.
- Create: `assets/projetos/<slug>-1.webp` (e `-2` quando houver), largura 1440 px (navegador) ou 780 px (celular), ≤ 120 KB cada.
- Test: `tests/test_capturas.py`

**Interfaces:**
- Produces: arquivos `assets/projetos/<slug>-<n>.webp` com os slugs da Task 3.

Projetos e como capturar (só os que rodam localmente com dados fictícios; as pastas ficam em `~/Documents/PROJETOS PESSOAIS/` e o mapeamento slug → pasta fica só no script fora do repo):
- `estudos`: as duas plataformas de estudo (Node ≥ 22.13, contas de teste criadas localmente, questões de demonstração).
- `estrelas`: a loja de estrelas (`npm install && npm run dev`, prévia do certificado sem `.env`).
- `lojas`: a loja de jogos (dados de demonstração).
- `restaurante`: o caixa do restaurante (`python iniciar.py`, banco de treino).
- `psicologas`: os três sites servidos localmente; desfocar nome, registro profissional, fotos de rosto e contatos.
- `clinica-imagem`: totem/painel de senhas em modo local; o portal em si depende de capturas do Nickolas.
- Sem captura: `triagem` (usa a conversa animada), `placas`, `bot-ofertas`, `app-rede` (só texto).

- [ ] **Step 1:** `tests/test_capturas.py`: `test_capturas_leves` (cada `assets/projetos/*.webp` ≤ 120 000 bytes), `test_capturas_referenciadas_existem` (todo `src="…assets/projetos/…"` em `/` e `/en/` existe), `test_toda_captura_tem_alt` (todo `<img>` em `.moldura` tem `alt` não vazio e `achar_nomes(alt) == []`).
- [ ] **Step 2:** Rodar `capturar.py` para cada projeto da lista; depois `tratar.py`.
- [ ] **Step 3:** Revisão visual de cada `.webp` (abrir a imagem): nenhum nome, logo, rosto de cliente, telefone, e-mail ou dado de paciente legível. Refazer o desfoque se houver.
- [ ] **Step 4:** `python3 -m unittest tests.test_capturas -v` → PASS.
- [ ] **Step 5:** Commit `feat: capturas dos projetos com dados de clientes escondidos`.

### Task 6: Encaixar capturas e publicar

**Files:**
- Modify: `index.html`, `en/index.html` (moldura em cada `data-projeto` que tem captura; `loading="lazy"`, `width`/`height` fixos)
- Modify: `README.md` (nova estrutura `/`, `/en/`, `/clinicas/`, redirecionamento, onde ficam as capturas)

- [ ] **Step 1:** Inserir as molduras; rodar `python3 -m unittest discover -s tests` → PASS.
- [ ] **Step 2:** Capturas de tela do site em 1366 px e 390 px, conferidas visualmente (topo, projetos, linha do tempo).
- [ ] **Step 3:** Commit `feat: projetos com capturas reais`; perguntar ao Nickolas antes de `git push`.
- [ ] **Step 4:** Após o push: conferir build do Pages, CI verde, `/?clinica=Teste` abrindo `/clinicas/`.
