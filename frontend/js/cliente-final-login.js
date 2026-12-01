"use strict";

/*
 * Controlador do login do cliente final.
 *
 * Este arquivo ainda nao sera carregado pelo HTML.
 * O formulario so sera habilitado apos validacao da
 * integracao e disponibilidade segura do backend.
 */
(function () {
  function iniciar() {
    const form = document.getElementById("form-login-cliente");
    const email = document.getElementById("cliente-email");
    const senha = document.getElementById("cliente-senha");
    const botao = document.getElementById("cliente-login-enviar");
    const mensagem = document.getElementById("cliente-login-mensagem");

    if (!form || !email || !senha || !botao || !mensagem) {
      return;
    }

    const auth = window.BitsAgendaClienteFinalAuth;

    if (
      !auth
      || typeof auth.entrar !== "function"
      || typeof auth.obterMinhaConta !== "function"
      || typeof auth.sair !== "function"
    ) {
      mensagem.textContent =
        "Acesso temporariamente indisponivel.";
      botao.disabled = true;
      return;
    }

    let enviando = false;

    function informar(texto) {
      mensagem.textContent = texto;
    }

    // Liberacao somente para desenvolvimento local explicito.
    // Esta chave nao substitui autenticacao no backend.
    function ambienteLocalAutorizado() {
      try {
        const pagina = new URL(window.location.href);
        const configuracao = window.GESTO_CONFIG;

        if (
          !configuracao
          || configuracao.AMBIENTE !== "development"
        ) {
          return false;
        }

        const api = new URL(configuracao.API_BASE_URL);

        const hostsPermitidos = [
          "localhost",
          "127.0.0.1"
        ];

        return (
          pagina.protocol === "http:"
          && hostsPermitidos.includes(pagina.hostname)
          && api.protocol === "http:"
          && hostsPermitidos.includes(api.hostname)
          && pagina.searchParams.get("teste_login_cliente") === "1"
        );
      } catch (_) {
        return false;
      }
    }

    const testeLocalHabilitado = ambienteLocalAutorizado();

    botao.disabled = !testeLocalHabilitado;

    if (testeLocalHabilitado) {
      informar(
        "Modo de teste local. Nao utilize credenciais reais."
      );
    }

    form.addEventListener("submit", async function (evento) {
      evento.preventDefault();

      if (enviando || botao.disabled) {
        return;
      }

      const emailInformado = String(email.value || "").trim();
      const senhaInformada = String(senha.value || "");

      if (!emailInformado || !senhaInformada) {
        informar("Informe seu email e sua senha.");
        return;
      }

      if (
        typeof email.checkValidity === "function"
        && !email.checkValidity()
      ) {
        informar("Informe um email valido.");
        return;
      }

      enviando = true;
      botao.disabled = true;
      informar("Verificando acesso...");

      try {
        await auth.entrar(emailInformado, senhaInformada);

        // O login nao esta completo ate o backend validar
        // o token e a identidade autenticada.
        const conta = await auth.obterMinhaConta();

        if (
          !conta
          || !Number.isInteger(conta.id)
          || conta.id <= 0
          || conta.email_confirmado !== true
        ) {
          throw new Error("Nao foi possivel confirmar a conta.");
        }

        senha.value = "";

        informar(
          "Acesso confirmado. Abrindo Minha Conta..."
        );

        // Navegacao habilitada somente no teste local.
        if (testeLocalHabilitado) {
          window.location.replace(
            "./cliente-minha-conta.html?teste_login_cliente=1&rev=648"
          );
        }
      } catch (erro) {
        auth.sair();

        informar(
          erro instanceof Error && erro.message
            ? erro.message
            : "Nao foi possivel entrar. Tente novamente."
        );
      } finally {
        enviando = false;

        // Permite nova tentativa apenas no ambiente
        // local explicitamente habilitado.
        botao.disabled = !testeLocalHabilitado;
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener(
      "DOMContentLoaded",
      iniciar,
      { once: true }
    );
  } else {
    iniciar();
  }
})();
