// Envio de aula local: manda o arquivo cru, com título e PIN nos cabeçalhos.
(function () {
  var f = document.getElementById("aula"), estado = document.getElementById("estado");
  function v(id) { return document.getElementById(id).value.trim(); }
  f.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var arq = document.getElementById("arquivo").files[0];
    if (!arq) return;
    estado.textContent = "Enviando…";
    fetch("/api/aula-local", {
      method: "POST",
      headers: {
        "Content-Type": arq.type || "application/octet-stream",
        "X-PIN": encodeURIComponent(v("pin")),
        "X-Titulo": encodeURIComponent(v("titulo")),
        "X-Descricao": encodeURIComponent(v("descricao")),
        "X-Autor": encodeURIComponent(v("autor"))
      },
      body: arq
    }).then(function (r) { return r.json().then(function (d) { return [r.ok, d]; }); }).then(function (x) {
      estado.textContent = x[0] ? "Aula recebida. Ela segue com o Mensageiro na próxima visita." : "Não foi: " + (x[1].erro || "erro");
      if (x[0]) f.reset();
    }).catch(function () { estado.textContent = "Não foi possível enviar. Confira o Wi-Fi da Central."; });
  });
})();
