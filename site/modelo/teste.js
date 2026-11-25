// Ficha do teste de uso: cronômetro por tarefa e envio para a Central.
(function () {
  var tarefas = {};
  var blocos = document.querySelectorAll(".tarefa");

  Array.prototype.forEach.call(blocos, function (bloco) {
    var n = bloco.getAttribute("data-tarefa");
    var t = { inicio: null, segundos: null, conseguiu: null, relogio: null };
    tarefas[n] = t;
    var mostrador = bloco.querySelector(".tempo");

    function fim(conseguiu) {
      if (t.inicio === null) { mostrador.textContent = "Clique em Iniciar primeiro"; return; }
      clearInterval(t.relogio);
      t.segundos = Math.round((Date.now() - t.inicio) / 1000);
      t.conseguiu = conseguiu;
      mostrador.textContent = t.segundos + " s · " + (conseguiu ? "conseguiu" : "não conseguiu");
    }

    bloco.querySelector(".iniciar").addEventListener("click", function () {
      clearInterval(t.relogio);
      t.inicio = Date.now(); t.segundos = null; t.conseguiu = null;
      t.relogio = setInterval(function () {
        mostrador.textContent = Math.round((Date.now() - t.inicio) / 1000) + " s";
      }, 500);
      mostrador.textContent = "0 s";
    });
    bloco.querySelector(".conseguiu").addEventListener("click", function () { fim(true); });
    bloco.querySelector(".nao").addEventListener("click", function () { fim(false); });
  });

  var form = document.getElementById("ficha");
  var resultado = document.getElementById("resultado");

  form.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var pendentes = Object.keys(tarefas).filter(function (k) { return tarefas[k].conseguiu === null; });
    if (pendentes.length) {
      resultado.textContent = "Falta terminar a tarefa " + pendentes.join(", ") + ".";
      return;
    }
    var nota = form.querySelector("input[name=nota]:checked");
    var dados = {
      participante: document.getElementById("participante").value,
      perfil: document.getElementById("perfil").value,
      tarefas: Object.keys(tarefas).map(function (k) {
        return { tarefa: Number(k), conseguiu: tarefas[k].conseguiu, segundos: tarefas[k].segundos };
      }),
      nota: nota ? Number(nota.value) : null,
      comentario: document.getElementById("comentario").value
    };
    resultado.textContent = "Salvando…";
    fetch("/api/teste-de-uso", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(dados)
    }).then(function (r) {
      return r.json().then(function (j) { return { ok: r.ok, j: j }; });
    }).then(function (r) {
      if (!r.ok) throw new Error(r.j.erro || "erro");
      resultado.textContent = "Salvo: " + dados.participante + ". Pode chamar o próximo participante.";
      form.reset();
      Object.keys(tarefas).forEach(function (k) {
        clearInterval(tarefas[k].relogio);
        tarefas[k].inicio = tarefas[k].segundos = tarefas[k].conseguiu = null;
      });
      Array.prototype.forEach.call(document.querySelectorAll(".tarefa .tempo"), function (m) { m.textContent = "0 s"; });
    }).catch(function (e) {
      resultado.textContent = "Não salvou: " + e.message;
    });
  });
})();
