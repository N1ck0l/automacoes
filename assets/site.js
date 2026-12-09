/* Animações e links compartilhados por / , /en/ e as páginas de setor. Sem dependências. Liga tudo sozinho. */
(function () {
  "use strict";

  var raiz = document.documentElement;
  raiz.classList.add("js");

  var consultaMovimento = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
  var semMovimento = !!(consultaMovimento && consultaMovimento.matches);
  var temIO = "IntersectionObserver" in window;

  /* Pausa escolhida pela pessoa (botão .pausar-movimento), guardada entre visitas. */
  var CHAVE_MOVIMENTO = "movimento";
  try { if (localStorage.getItem(CHAVE_MOVIMENTO) === "pausado") raiz.classList.add("sem-movimento"); } catch (e) { /* sem armazenamento */ }
  function pausado() { return raiz.classList.contains("sem-movimento"); }
  function parado() { return semMovimento || pausado(); }
  window.__movimento = { pausado: pausado() };

  function todos(seletor, base) {
    return Array.prototype.slice.call((base || document).querySelectorAll(seletor));
  }
  function limitar(v, min, max) { return Math.max(min, Math.min(max, v)); }

  /* Um único laço de rolagem (rAF) para quem depende da posição. */
  var aoRolar = [];
  var rolagemAgendada = false;
  function agendarRolagem() {
    if (rolagemAgendada) return;
    rolagemAgendada = true;
    requestAnimationFrame(function () {
      rolagemAgendada = false;
      for (var i = 0; i < aoRolar.length; i++) aoRolar[i]();
    });
  }
  window.addEventListener("scroll", agendarRolagem, { passive: true });
  window.addEventListener("resize", agendarRolagem);

  /* ---------- Links do WhatsApp ---------- */
  // Cada .js-whatsapp leva a própria data-mensagem ou a mensagem padrão do <body data-mensagem-padrao>.
  var WHATSAPP = "5579981677954";
  function iniciarLinks() {
    var padrao = document.body.getAttribute("data-mensagem-padrao") || "";
    todos(".js-whatsapp").forEach(function (a) {
      var texto = a.getAttribute("data-mensagem") || padrao;
      a.href = "https://wa.me/" + WHATSAPP + (texto ? "?text=" + encodeURIComponent(texto) : "");
    });
  }

  /* ---------- Revelar ao rolar (.revela e .moldura) ---------- */
  function iniciarRevela() {
    var itens = todos(".revela, .moldura");
    if (semMovimento || !temIO) {
      itens.forEach(function (el) { el.classList.add("visivel"); });
      return;
    }
    var io = new IntersectionObserver(function (entradas) {
      entradas.forEach(function (e) {
        if (e.isIntersecting) {
          e.target.classList.add("visivel");
          io.unobserve(e.target);
        }
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -6% 0px" });
    itens.forEach(function (el) { io.observe(el); });
    document.addEventListener("movimento", function () {
      if (!pausado()) return;
      itens.forEach(function (el) { el.classList.add("visivel"); io.unobserve(el); });
    });
  }

  /* ---------- Palavra que troca ---------- */
  function iniciarTrocaPalavra() {
    todos(".troca-palavra").forEach(function (el) {
      var palavras = (el.getAttribute("data-palavras") || "").split("|").filter(Boolean);
      if (palavras.length < 2 || semMovimento) return;
      var indice = Math.max(0, palavras.indexOf(el.textContent.trim()));
      var visivel = true;
      if (temIO) {
        new IntersectionObserver(function (e) { visivel = e[0].isIntersecting; }).observe(el);
      }
      setInterval(function () {
        if (!visivel || document.hidden || pausado()) return;
        el.classList.add("saindo");
        setTimeout(function () {
          indice = (indice + 1) % palavras.length;
          el.textContent = palavras[indice];
          el.classList.remove("saindo");
          el.classList.add("entrando");
          void el.offsetWidth; // aplica a posição de entrada antes de animar
          el.classList.remove("entrando");
        }, 450);
      }, 2400);
    });
  }

  /* ---------- Título que acende palavra por palavra ---------- */
  function iniciarAcende() {
    var titulos = todos(".acende");
    titulos.forEach(function (t) {
      var texto = t.textContent.trim().split(/\s+/);
      t.setAttribute("aria-label", texto.join(" "));
      t.textContent = "";
      texto.forEach(function (p, i) {
        var s = document.createElement("span");
        s.className = "palavra";
        s.setAttribute("aria-hidden", "true");
        // a palavra de dentro é a que sobe de trás da máscara (só em / e /en/, pelo CSS), uma depois da outra
        var sobe = document.createElement("span");
        sobe.className = "palavra-sobe";
        sobe.style.setProperty("--i", i);
        sobe.textContent = p;
        s.appendChild(sobe);
        t.appendChild(s);
        if (i < texto.length - 1) t.appendChild(document.createTextNode(" "));
      });
    });
    if (semMovimento) {
      todos(".acende .palavra").forEach(function (p) { p.classList.add("acesa"); });
      return;
    }
    aoRolar.push(function () {
      var alto = window.innerHeight;
      // No fim da página, o que está na tela acende inteiro (o último título não chega ao meio da tela).
      var noFim = window.scrollY + alto >= document.documentElement.scrollHeight - 4;
      titulos.forEach(function (t) {
        var r = t.getBoundingClientRect();
        if (r.top < alto * 0.9) t.classList.add("subiu"); // sobe uma vez e fica
        if (r.bottom < -alto || r.top > alto * 2) return;
        var progresso = limitar((alto * 0.9 - r.top) / (alto * 0.45), 0, 1);
        if (noFim && r.top < alto) progresso = 1;
        var palavras = t.querySelectorAll(".palavra");
        var acesas = Math.round(progresso * palavras.length);
        for (var i = 0; i < palavras.length; i++) palavras[i].classList.toggle("acesa", i < acesas);
      });
    });
  }

  /* ---------- Linha do tempo ---------- */
  function iniciarLinhaTempo() {
    var linhas = todos(".linha-tempo");
    if (semMovimento) {
      linhas.forEach(function (ol) {
        ol.style.setProperty("--progresso", "1");
        todos("li", ol).forEach(function (li) { li.classList.add("visivel"); });
      });
      return;
    }
    aoRolar.push(function () {
      var alto = window.innerHeight;
      linhas.forEach(function (ol) {
        var r = ol.getBoundingClientRect();
        var progresso = pausado() ? 1 : limitar((alto * 0.75 - r.top) / Math.max(r.height, 1), 0, 1);
        ol.style.setProperty("--progresso", progresso.toFixed(3));
        todos("li", ol).forEach(function (li) {
          if (li.offsetTop <= progresso * r.height + 4) li.classList.add("visivel");
        });
      });
    });
  }

  /* ---------- Linhas que se desenham com a rolagem ([data-linha]) ---------- */
  // O CSS desenha a linha com --progresso (0 a 1); sem JS, com movimento reduzido ou pausa, ela já aparece inteira.
  function iniciarLinhas() {
    var linhas = todos("[data-linha]");
    if (!linhas.length) return;
    if (semMovimento) {
      linhas.forEach(function (el) { el.style.setProperty("--progresso", "1"); });
      return;
    }
    aoRolar.push(function () {
      var alto = window.innerHeight;
      linhas.forEach(function (el) {
        var r = el.getBoundingClientRect();
        if (r.bottom < -alto || r.top > alto * 2) return;
        var progresso = pausado() ? 1 : limitar((alto * 0.8 - r.top) / Math.max(r.height, alto * 0.35), 0, 1);
        el.style.setProperty("--progresso", progresso.toFixed(3));
      });
    });
  }

  /* ---------- Captura ampliada ---------- */
  // Cada a.ampliavel aponta para a própria imagem (sem JS, abre o arquivo). Com JS, abre num <dialog>:
  // fecha com Esc, com o botão ou com um clique fora da imagem, e o foco volta para a captura.
  function iniciarAmpliar() {
    var links = todos("a.ampliavel");
    if (!links.length || typeof HTMLDialogElement === "undefined") return;
    var ingles = (document.documentElement.lang || "").indexOf("en") === 0;
    var dialogo = document.createElement("dialog");
    dialogo.className = "ampliar";
    dialogo.innerHTML = '<button class="fechar" type="button"></button><img alt="">';
    var fechar = dialogo.querySelector(".fechar");
    fechar.setAttribute("aria-label", ingles ? "Close" : "Fechar");
    fechar.innerHTML = '<span aria-hidden="true">&times;</span>';
    var img = dialogo.querySelector("img");
    document.body.appendChild(dialogo);
    var origem = null;

    links.forEach(function (a) {
      a.addEventListener("click", function (e) {
        if (e.metaKey || e.ctrlKey || e.shiftKey || e.button > 0) return; // nova aba continua funcionando
        e.preventDefault();
        var miniatura = a.querySelector("img");
        img.src = a.getAttribute("href");
        img.alt = miniatura ? miniatura.alt : "";
        origem = a;
        dialogo.showModal();
        fechar.focus();
      });
    });
    fechar.addEventListener("click", function () { dialogo.close(); });
    dialogo.addEventListener("click", function (e) { if (e.target === dialogo) dialogo.close(); });
    dialogo.addEventListener("close", function () {
      if (origem) origem.focus();
      origem = null;
    });
  }

  /* ---------- Faixa corrida ---------- */
  function iniciarFaixa() {
    todos(".faixa").forEach(function (faixa) {
      var lista = faixa.querySelector("ul");
      if (!lista || semMovimento) return;
      var originais = todos("li", lista);
      // Repete os itens até a lista cobrir a largura da faixa, para não abrir buraco.
      var voltas = 0;
      while (lista.scrollWidth < faixa.clientWidth && voltas < 8) {
        originais.forEach(function (li) {
          var c = li.cloneNode(true);
          c.setAttribute("aria-hidden", "true");
          lista.appendChild(c);
        });
        voltas++;
      }
      var copia = lista.cloneNode(true);
      copia.setAttribute("aria-hidden", "true");
      faixa.appendChild(copia);
      faixa.style.setProperty("--faixa-duracao", Math.max(20, lista.scrollWidth / 60) + "s");
      if (temIO) {
        new IntersectionObserver(function (e) {
          faixa.classList.toggle("parada", !e[0].isIntersecting);
        }).observe(faixa);
      }
    });
  }

  /* ---------- Menu em pílula ---------- */
  function iniciarPilula() {
    todos(".pilula").forEach(function (nav) {
      var links = todos('a[href^="#"]', nav);
      var secoes = links.map(function (a) { return document.getElementById(a.getAttribute("href").slice(1)); });
      var indicador = document.createElement("span");
      indicador.className = "indicador";
      indicador.setAttribute("aria-hidden", "true");
      nav.insertBefore(indicador, nav.firstChild);
      var atual = null;

      function marcar(link) {
        if (link === atual) return;
        atual = link;
        links.forEach(function (a) {
          if (a === link) a.setAttribute("aria-current", "true");
          else a.removeAttribute("aria-current");
        });
        if (!link) { indicador.classList.remove("ativo"); return; }
        indicador.style.width = link.offsetWidth + "px";
        indicador.style.transform = "translateX(" + link.offsetLeft + "px)";
        indicador.classList.add("ativo");
        if (nav.scrollWidth > nav.clientWidth) {
          nav.scrollTo({ left: link.offsetLeft - nav.clientWidth / 2 + link.offsetWidth / 2, behavior: semMovimento ? "auto" : "smooth" });
        }
      }

      // Some ao descer (para não cobrir o texto) e volta ao subir; perto do topo fica sempre.
      var ultimoY = window.scrollY;
      aoRolar.push(function () {
        var y = window.scrollY;
        if (y < 200 || y < ultimoY - 4) nav.classList.remove("recolhida");
        else if (y > ultimoY + 4) nav.classList.add("recolhida");
        ultimoY = y;
      });

      aoRolar.push(function () {
        var meio = window.innerHeight * 0.4;
        var escolhido = null;
        secoes.forEach(function (s, i) {
          if (!s || !links[i].offsetWidth) return; // item escondido no celular
          var r = s.getBoundingClientRect();
          if (r.top <= meio && r.bottom > meio) escolhido = links[i];
        });
        marcar(escolhido);
      });
      window.addEventListener("resize", function () { var a = atual; atual = null; marcar(a); });
    });
  }

  /* ---------- Botão fixo do WhatsApp (só aparece no celular, pelo CSS) ---------- */
  // Aparece depois que os botões do topo saem da tela e some quando o contato do fim aparece.
  function iniciarWhatsappFixo() {
    var botao = document.querySelector(".whatsapp-fixo");
    if (!botao) return;
    var acoesTopo = document.querySelector(".hero .acoes");
    var contato = document.querySelector(".contato");
    var chamadas = todos(".cta-meio");
    function naTela(el) { var r = el.getBoundingClientRect(); return r.bottom > 0 && r.top < window.innerHeight; }
    aoRolar.push(function () {
      var passouTopo = !acoesTopo || acoesTopo.getBoundingClientRect().bottom < 0;
      var antesDoContato = !contato || contato.getBoundingClientRect().top > window.innerHeight;
      var outraChamada = chamadas.some(naTela); // não repete o botão que já está na tela
      var mostrar = passouTopo && antesDoContato && !outraChamada;
      botao.classList.toggle("mostrar", mostrar);
      raiz.classList.toggle("com-botao-fixo", mostrar);
    });
  }

  /* ---------- Fundo de código (canvas) ---------- */
  function iniciarFundoCodigo() {
    var estado = { rodando: false };
    window.__fundoCodigo = estado;
    var canvas = document.querySelector(".fundo-codigo");
    if (!canvas || !canvas.getContext) return;
    var ctx = canvas.getContext("2d");
    var simbolos = "{ } < > / ; = ( ) [ ] 0 1 => && || ++ fn if <> </> $ # * : .".split(" ");
    var particulas = [];
    var largura = 0, altura = 0, dpr = 1;
    var naTela = true;
    var ultimo = 0;
    var ponteiro = { x: -9999, y: -9999 };
    var pedido = null;

    function semear() {
      var quantidade = Math.min(160, Math.round((largura * altura) / 9000));
      particulas = [];
      for (var i = 0; i < quantidade; i++) {
        particulas.push({
          x: Math.random() * largura,
          y: Math.random() * altura,
          v: 6 + Math.random() * 14,            // px por segundo, subindo
          t: 11 + ((Math.random() * 9) | 0),
          a: 0.07 + Math.random() * 0.16,
          s: simbolos[(Math.random() * simbolos.length) | 0],
          brilho: Math.random() < 0.08 ? 1 : 0
        });
      }
      particulas.sort(function (a, b) { return a.t - b.t; });
    }

    function medir() {
      var r = canvas.getBoundingClientRect();
      dpr = Math.min(2, window.devicePixelRatio || 1);
      largura = Math.max(1, r.width);
      altura = Math.max(1, r.height);
      canvas.width = Math.round(largura * dpr);
      canvas.height = Math.round(altura * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      semear();
      desenhar(0);
    }

    function desenhar(dt) {
      ctx.clearRect(0, 0, largura, altura);
      var fonteAtual = 0;
      for (var i = 0; i < particulas.length; i++) {
        var p = particulas[i];
        p.y -= p.v * dt;
        if (p.y < -20) { p.y = altura + 20; p.x = Math.random() * largura; }
        if (p.brilho > 0) p.brilho = Math.max(0, p.brilho - dt * 0.25);
        else if (dt && Math.random() < 0.0008) p.brilho = 1;
        var dx = p.x - ponteiro.x, dy = p.y - ponteiro.y;
        var perto = limitar(1 - Math.sqrt(dx * dx + dy * dy) / 140, 0, 1);
        var luz = Math.max(p.brilho, perto);
        if (p.t !== fonteAtual) { fonteAtual = p.t; ctx.font = "500 " + p.t + "px 'JetBrains Mono', monospace"; }
        if (luz > 0.05) {
          ctx.fillStyle = "rgba(52, 211, 153, " + (p.a + luz * 0.7).toFixed(3) + ")";
        } else {
          ctx.fillStyle = "rgba(247, 245, 240, " + p.a.toFixed(3) + ")";
        }
        ctx.fillText(p.s, p.x, p.y);
      }
    }

    function quadro(agora) {
      pedido = requestAnimationFrame(quadro);
      if (agora - ultimo < 1000 / 30) return;   // ~30 quadros por segundo
      var dt = ultimo ? Math.min(0.1, (agora - ultimo) / 1000) : 0;
      ultimo = agora;
      desenhar(dt);
    }

    function atualizar() {
      var deve = naTela && !document.hidden && !parado();
      if (deve && !estado.rodando) {
        estado.rodando = true;
        ultimo = 0;
        pedido = requestAnimationFrame(quadro);
      } else if (!deve && estado.rodando) {
        estado.rodando = false;
        cancelAnimationFrame(pedido);
      }
    }

    medir();
    if ("ResizeObserver" in window) {
      var tamanhoAnterior = "";
      new ResizeObserver(function () {
        var r = canvas.getBoundingClientRect();
        var chave = Math.round(r.width) + "x" + Math.round(r.height);
        if (chave !== tamanhoAnterior) { tamanhoAnterior = chave; medir(); }
      }).observe(canvas);
    }
    if (temIO) {
      new IntersectionObserver(function (e) {
        naTela = e[0].isIntersecting;
        atualizar();
      }).observe(canvas);
    }
    document.addEventListener("visibilitychange", atualizar);
    document.addEventListener("movimento", atualizar);
    var area = canvas.parentElement;
    if (area && !semMovimento) {
      area.addEventListener("pointermove", function (e) {
        var r = canvas.getBoundingClientRect();
        ponteiro.x = e.clientX - r.left;
        ponteiro.y = e.clientY - r.top;
      }, { passive: true });
      area.addEventListener("pointerleave", function () { ponteiro.x = ponteiro.y = -9999; });
    }
    atualizar();
  }

  /* ---------- Botão para pausar as animações ---------- */
  function iniciarPausa() {
    var botoes = todos(".pausar-movimento");
    function mostrar() {
      botoes.forEach(function (b) { b.setAttribute("aria-pressed", pausado() ? "true" : "false"); });
    }
    botoes.forEach(function (b) {
      b.addEventListener("click", function () {
        raiz.classList.toggle("sem-movimento");
        try {
          if (pausado()) localStorage.setItem(CHAVE_MOVIMENTO, "pausado");
          else localStorage.removeItem(CHAVE_MOVIMENTO);
        } catch (e) { /* sem armazenamento: vale só nesta visita */ }
        window.__movimento.pausado = pausado();
        mostrar();
        document.dispatchEvent(new CustomEvent("movimento"));
        agendarRolagem();
      });
    });
    mostrar();
  }

  /* ---------- Cenas em vídeo ---------- */
  // O vídeo só ganha fonte a até 600 px da tela e só toca com metade dele visível.
  // Com "reduzir movimento", economia de dados ou sem IntersectionObserver, fica o pôster.
  function iniciarCenas() {
    var videos = todos(".cena video");
    var estado = {
      carregadas: 0,
      get tocando() { return videos.filter(function (v) { return !v.paused; }).length; }
    };
    window.__cenas = estado;
    var economia = !!(navigator.connection && navigator.connection.saveData);
    if (!videos.length || semMovimento || economia || !temIO) return;
    // celular em pé: o topo usa o recorte vertical da cena (a mesma condição do <picture> do pôster)
    var celular = !!(window.matchMedia && window.matchMedia("(max-width: 900px) and (max-aspect-ratio: 3/4)").matches);

    function carregar(v) {
      if (v.__carregado) return;
      v.__carregado = true;
      estado.carregadas++;
      var celularMp4 = celular && v.getAttribute("data-mp4-celular");
      var fontes = celularMp4 ? [[celularMp4, "video/mp4"]]
        // o MP4 vai na frente: é nele que a área das telas recebe mais qualidade; o WebM fica para quem não toca H.264
        : [[v.getAttribute("data-mp4"), "video/mp4"], [v.getAttribute("data-webm"), "video/webm"]];
      fontes.forEach(function (f) {
        if (!f[0]) return;
        var s = document.createElement("source");
        s.src = f[0];
        s.type = f[1];
        v.appendChild(s);
      });
      v.preload = "auto";
      v.load();
    }
    function tocar(v) {
      if (!v.__visivel || v.__recusado || pausado() || document.hidden) return;
      carregar(v);
      var p = v.play();
      if (p && p.catch) {
        p.catch(function (e) {
          // AbortError = pausado antes de começar (saiu da tela); qualquer outro = navegador recusou: fica o pôster
          if (!e || e.name !== "AbortError") v.__recusado = true;
        });
      }
    }
    function pausarTodos() { videos.forEach(function (v) { if (!v.paused) v.pause(); }); }

    var perto = new IntersectionObserver(function (entradas) {
      entradas.forEach(function (e) {
        // pausado pela pessoa: não gasta dados com um vídeo que não vai tocar (tocar() carrega ao retomar)
        if (e.isIntersecting && !pausado()) { carregar(e.target); perto.unobserve(e.target); }
      });
    }, { rootMargin: "600px 0px" });
    var visivel = new IntersectionObserver(function (entradas) {
      entradas.forEach(function (e) {
        e.target.__visivel = e.intersectionRatio >= 0.5;  // isIntersecting continua true abaixo da metade
        if (e.target.__visivel) tocar(e.target);
        else if (!e.target.paused) e.target.pause();
      });
    }, { threshold: 0.5 });
    videos.forEach(function (v) { perto.observe(v); visivel.observe(v); });

    function retomar() {
      if (pausado() || document.hidden) pausarTodos();
      else videos.forEach(tocar);
    }
    document.addEventListener("movimento", retomar);
    document.addEventListener("visibilitychange", retomar);
  }

  /* ---------- Números que contam até o valor real ---------- */
  // "30 min" conta 0 → 30 e mantém o resto do texto. Sem movimento, o número já aparece pronto.
  function iniciarContagem() {
    var numeros = todos(".sobre-fatos strong");
    if (parado() || !temIO || !numeros.length) return;
    var io = new IntersectionObserver(function (entradas) {
      entradas.forEach(function (e) {
        if (!e.isIntersecting) return;
        io.unobserve(e.target);
        contar(e.target);
      });
    }, { threshold: 0.6 });
    numeros.forEach(function (el) { io.observe(el); });

    function contar(el) {
      var final = el.textContent;
      var m = /^(\d+)(.*)$/.exec(final);
      if (!m || +m[1] < 2) return;
      var alvo = +m[1], resto = m[2], inicio = null, duracao = 800;
      function passo(agora) {
        if (inicio === null) inicio = agora;
        var t = Math.min(1, (agora - inicio) / duracao);
        if (pausado()) t = 1;
        var v = Math.round(alvo * (1 - Math.pow(1 - t, 3)));
        el.textContent = t < 1 ? v + resto : final;
        if (t < 1) requestAnimationFrame(passo);
      }
      requestAnimationFrame(passo);
    }
  }

  /* ---------- Brilho que segue o ponteiro nos cartões ---------- */
  function iniciarBrilho() {
    if (semMovimento || !window.matchMedia || !window.matchMedia("(hover: hover)").matches) return;
    todos(".servico, .projeto, .bloco-servico").forEach(function (card) {
      card.addEventListener("pointermove", function (e) {
        var r = card.getBoundingClientRect();
        card.style.setProperty("--brilho-x", Math.round(e.clientX - r.left) + "px");
        card.style.setProperty("--brilho-y", Math.round(e.clientY - r.top) + "px");
      }, { passive: true });
    });
  }

  function iniciar() {
    iniciarLinks();
    iniciarAcende();
    iniciarLinhaTempo();
    iniciarLinhas();
    iniciarAmpliar();
    iniciarFaixa();
    iniciarPilula();
    iniciarWhatsappFixo();
    iniciarRevela();
    iniciarTrocaPalavra();
    iniciarFundoCodigo();
    iniciarPausa();
    iniciarCenas();
    iniciarContagem();
    iniciarBrilho();
    agendarRolagem();
    // Entrada do topo: dois quadros depois, para a transição partir do estado oculto.
    requestAnimationFrame(function () {
      requestAnimationFrame(function () {
        todos(".hero").forEach(function (h) { h.classList.add("pronto"); });
      });
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar);
  else iniciar();
})();
