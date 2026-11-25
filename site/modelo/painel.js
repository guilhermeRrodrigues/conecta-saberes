// Painel de uso: lê /api/uso e mostra os materiais mais abertos.
(function () {
  var resumo = document.getElementById("resumo"), caixa = document.getElementById("tabela");
  function txt(t) { return document.createTextNode(t); }
  fetch("/api/uso", { cache: "no-store" }).then(function (r) { return r.json(); }).then(function (d) {
    var dias = Object.keys(d.dias || {}).sort().reverse();
    var soma = {};
    dias.forEach(function (dia) {
      var itens = d.dias[dia];
      Object.keys(itens).forEach(function (k) { soma[k] = (soma[k] || 0) + itens[k]; });
    });
    var lista = Object.keys(soma).sort(function (a, b) { return soma[b] - soma[a]; });
    resumo.textContent = d.total + " aberturas em " + dias.length + (dias.length === 1 ? " dia" : " dias") + ".";
    if (!lista.length) return;
    var t = document.createElement("table"), cab = t.createTHead().insertRow();
    ["Material", "Aberturas"].forEach(function (c) { var th = document.createElement("th"); th.scope = "col"; th.appendChild(txt(c)); cab.appendChild(th); });
    var corpo = t.createTBody();
    lista.slice(0, 50).forEach(function (k) {
      var l = corpo.insertRow();
      l.insertCell().appendChild(txt(k.replace(/^pagina:/, "Página ")));
      l.insertCell().appendChild(txt(String(soma[k])));
    });
    caixa.appendChild(t);
  }).catch(function () { resumo.textContent = "Não consegui ler o painel agora."; });
})();
