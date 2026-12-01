"use strict";

(function () {
  function iniciar() {
    const estado = document.getElementById("estado-conta");
    const dados = document.getElementById("dados-conta");
    const sair = document.getElementById("sair-conta");
    const nome = document.getElementById("conta-nome");
    const email = document.getElementById("conta-email");
    const id = document.getElementById("conta-id");

    const auth = window.BitsAgendaClienteFinalAuth;
    const config = window.GESTO_CONFIG;

    const pagina = new URL(window.location.href);
    const ambienteValido = (
      config
      && config.AMBIENTE === "development"
      && pagina.protocol === "http:"
      && ["127.0.0.1", "localhost"].includes(pagina.hostname)
      && pagina.searchParams.get("teste_login_cliente") === "1"
      && config.API_BASE_URL === "http://127.0.0.1:8001"
    );

    if (!ambienteValido || !auth) {
      estado.textContent =
        "Esta area esta disponivel somente no teste local.";
      return;
    }

    if (!auth.lerToken()) {
      estado.textContent =
        "Sessao nao encontrada. Entre novamente.";
      return;
    }

    sair.addEventListener("click", function () {
      auth.sair();
      window.location.replace(
        "./cliente-entrar.html?teste_login_cliente=1&rev=648"
      );
    });

    async function carregarConta() {
      try {
        const conta = await auth.obterMinhaConta();

        if (
          !conta
          || !Number.isInteger(conta.id)
          || conta.id <= 0
          || conta.email_confirmado !== true
        ) {
          throw new Error("Identidade nao confirmada.");
        }

        nome.textContent = String(conta.nome || "Cliente");
        email.textContent = String(conta.email || "");
        id.textContent = String(conta.id);

        dados.hidden = false;
        sair.disabled = false;
        estado.textContent = "Sessao autenticada e validada.";
      } catch (_) {
        auth.sair();
        dados.hidden = true;
        sair.disabled = true;
        estado.textContent =
          "Sessao invalida ou expirada. Entre novamente.";
      }
    }

    carregarConta();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", iniciar, {
      once: true
    });
  } else {
    iniciar();
  }
})();
