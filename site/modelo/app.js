// Acessibilidade: contraste, tamanho da letra, botão "ouvir" e links do Kolibri.
(function () {
  var raiz = document.documentElement;

  function ler(chave) { try { return localStorage.getItem(chave); } catch (e) { return null; } }
  function gravar(chave, valor) { try { localStorage.setItem(chave, valor); } catch (e) {} }

  // tema
  var botaoContraste = document.getElementById("contraste");
  function aplicarTema(tema) {
    if (tema === "claro") raiz.setAttribute("data-tema", "claro");
    else raiz.removeAttribute("data-tema");
    if (botaoContraste) botaoContraste.setAttribute("aria-pressed", tema === "claro" ? "false" : "true");
  }
  aplicarTema(ler("tema"));
  if (botaoContraste) botaoContraste.addEventListener("click", function () {
    var novo = raiz.getAttribute("data-tema") === "claro" ? "contraste" : "claro";
    aplicarTema(novo);
    gravar("tema", novo);
  });

  // tamanho da letra: 100% a 200%, passo de 15
  var tamanho = parseInt(ler("letra"), 10) || 125;
  function aplicarLetra() { raiz.style.fontSize = tamanho + "%"; gravar("letra", String(tamanho)); }
  aplicarLetra();
  function passo(d) { return function () { tamanho = Math.max(100, Math.min(200, tamanho + d)); aplicarLetra(); }; }
  var menor = document.getElementById("menor"), maior = document.getElementById("maior");
  if (menor) menor.addEventListener("click", passo(-15));
  if (maior) maior.addEventListener("click", passo(15));

  // ouvir: um áudio por vez; clicar de novo para
  var tocador = new Audio();
  var atual = null;
  function parar() {
    tocador.pause();
    if (atual) { atual.classList.remove("tocando"); atual.setAttribute("aria-pressed", "false"); }
    atual = null;
  }
  tocador.addEventListener("ended", parar);
  document.addEventListener("click", function (ev) {
    var b = ev.target.closest && ev.target.closest("button.ouvir");
    if (!b) return;
    if (atual === b) { parar(); return; }
    parar();
    atual = b;
    b.classList.add("tocando");
    b.setAttribute("aria-pressed", "true");
    tocador.src = b.getAttribute("data-audio");
    tocador.play().catch(parar);
  });

  // painel de uso: conta aberturas por item, sem IP e sem identificar quem abriu
  function contar(item) {
    if (!item) return;
    var corpo = JSON.stringify({ item: item.slice(0, 200) });
    try {
      if (navigator.sendBeacon && navigator.sendBeacon("/api/abriu", new Blob([corpo], { type: "application/json" }))) return;
    } catch (e) {}
    try { fetch("/api/abriu", { method: "POST", headers: { "Content-Type": "application/json" }, body: corpo, keepalive: true }); } catch (e) {}
  }
  contar("pagina:" + location.pathname);
  function itemDe(el) { var a = el.closest && el.closest("[data-item]"); return a ? a.getAttribute("data-item") : ""; }
  document.addEventListener("click", function (ev) {
    var alvo = ev.target.closest && ev.target.closest("a.botao, button.ouvir, details.libras > summary");
    if (alvo) contar(itemDe(alvo));
  });
  document.addEventListener("play", function (ev) {
    var m = ev.target;
    if (m.dataset && !m.dataset.contado) { m.dataset.contado = "1"; contar(itemDe(m)); }
  }, true);

  // Kolibri roda na porta 8080 do mesmo aparelho
  var links = document.querySelectorAll("a[data-kolibri]");
  for (var i = 0; i < links.length; i++) {
    links[i].href = location.protocol + "//" + location.hostname + ":8080" + links[i].getAttribute("data-kolibri");
  }
})();
