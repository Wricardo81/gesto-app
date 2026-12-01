(function () {
  "use strict";

  function iniciar() {
    const validarModulo = window.BitsAgendaCadastroValidacao;

    const form = document.getElementById(
      "form-cadastro-cliente"
    );
    const mensagem = document.getElementById(
      "cadastro-mensagem"
    );
    const botao = document.getElementById(
      "cadastro-enviar"
    );

    if (!form || !mensagem || !botao) {
      return;
    }

    // Cadastro HTTP permanece bloqueado nesta etapa.
    botao.disabled = true;

    if (
      !validarModulo
      || typeof validarModulo.validar !== "function"
    ) {
      mensagem.textContent =
        "Valida\u00e7\u00e3o indispon\u00edvel.";
      return;
    }

    const campos = {
      nome: document.getElementById("cadastro-nome"),
      email: document.getElementById("cadastro-email"),
      telefone: document.getElementById(
        "cadastro-telefone"
      ),
      senha: document.getElementById("cadastro-senha"),
      confirmarSenha: document.getElementById(
        "cadastro-confirmar-senha"
      ),
      aceiteTermos: document.getElementById(
        "cadastro-aceite-termos"
      ),
      aceitaPromocoes: document.getElementById(
        "cadastro-promocoes"
      )
    };

    if (Object.values(campos).some(campo => !campo)) {
      mensagem.textContent =
        "N\u00e3o foi poss\u00edvel preparar o formul\u00e1rio.";
      return;
    }

    const orientacoes = Object.freeze({
      nome: "Informe seu nome completo.",
      email: "Informe um e-mail v\u00e1lido.",
      telefone:
        "Informe um telefone/WhatsApp com 10 a 13 d\u00edgitos.",
      senha:
        "A senha deve ter pelo menos 12 caracteres e " +
        "no m\u00e1ximo 72 bytes.",
      confirmarSenha: "As senhas n\u00e3o coincidem.",
      aceiteTermos:
        "O aceite dos termos \u00e9 obrigat\u00f3rio."
    });

    function coletarDados() {
      return {
        nome: campos.nome.value,
        email: campos.email.value,
        telefone: campos.telefone.value,
        senha: campos.senha.value,
        confirmarSenha: campos.confirmarSenha.value,
        aceiteTermos: campos.aceiteTermos.checked,
        aceitaPromocoes: campos.aceitaPromocoes.checked
      };
    }

    function atualizarMensagem() {
      const resultado = validarModulo.validar(
        coletarDados()
      );

      if (resultado.valido) {
        mensagem.textContent =
          "Dados validados. O cadastro ainda " +
          "n\u00e3o est\u00e1 habilitado.";
      } else {
        mensagem.textContent =
          orientacoes[resultado.campo]
          || "Confira os dados do formul\u00e1rio.";
      }

      // Valida\u00e7\u00e3o local nunca libera envio.
      botao.disabled = true;
    }

    form.addEventListener("input", atualizarMensagem);
    form.addEventListener("change", atualizarMensagem);

    form.addEventListener("submit", function (evento) {
      evento.preventDefault();
      atualizarMensagem();
      botao.disabled = true;
    });

    mensagem.textContent =
      "Preencha seus dados. O cadastro ainda " +
      "n\u00e3o est\u00e1 habilitado.";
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
