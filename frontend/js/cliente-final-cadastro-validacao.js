(function () {
  "use strict";

  function validar(dados) {
    if (!dados || typeof dados !== "object") {
      return { valido: false, campo: "formulario" };
    }

    const nome = String(dados.nome || "").trim();
    const email = String(dados.email || "").trim();
    const telefone = String(dados.telefone || "")
      .replace(/\D/g, "");
    const senha = dados.senha;
    const confirmacao = dados.confirmarSenha;

    if (nome.length < 2 || nome.length > 160) {
      return { valido: false, campo: "nome" };
    }

    if (
      email.length > 255 ||
      !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)
    ) {
      return { valido: false, campo: "email" };
    }

    if (telefone.length < 10 || telefone.length > 13) {
      return { valido: false, campo: "telefone" };
    }

    if (typeof senha !== "string") {
      return { valido: false, campo: "senha" };
    }

    if (
      senha.length < 12 ||
      new TextEncoder().encode(senha).length > 72
    ) {
      return { valido: false, campo: "senha" };
    }

    if (confirmacao !== senha) {
      return { valido: false, campo: "confirmarSenha" };
    }

    if (dados.aceiteTermos !== true) {
      return { valido: false, campo: "aceiteTermos" };
    }

    return {
      valido: true,
      campo: null,
      dados: {
        nome,
        email,
        telefone,
        senha
      }
    };
  }

  const api = Object.freeze({ validar });

  if (typeof window !== "undefined") {
    window.BitsAgendaCadastroValidacao = api;
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})();
