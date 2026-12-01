"use strict";

/*
 * Sessao global do cliente final do BitsAgenda OS.
 *
 * Nao reutilizar o token administrativo.
 * Nao armazenar senha.
 * Nao ativar acesso a agendamentos por telefone ou email.
 * O backend deve autorizar cada operacao.
 *
 * sessionStorage protege contra persistencia entre sessoes
 * independentes, mas nao protege contra XSS.
 */
(function () {
  const CHAVE_SESSAO = "bitsagenda_cliente_final_sessao_v1";
  const PREFIXO_API = "/api/cliente-final";

  function obterBaseApi() {
    const config = window.GESTO_CONFIG;
    const base = config && config.API_BASE_URL;

    if (typeof base !== "string" || !base.trim()) {
      throw new Error("API do cliente indisponivel.");
    }

    let url;

    try {
      url = new URL(base);
    } catch (_) {
      throw new Error("API do cliente indisponivel.");
    }

    const local = (
      url.hostname === "localhost"
      || url.hostname === "127.0.0.1"
    );

    if (
      (url.protocol !== "https:" && !(local && url.protocol === "http:"))
      || url.username
      || url.password
      || url.search
      || url.hash
    ) {
      throw new Error("Configuracao insegura da API.");
    }

    return url.href.replace(/\/+$/, "");
  }

  function lerToken() {
    try {
      const valor = window.sessionStorage.getItem(CHAVE_SESSAO);
      return typeof valor === "string" && valor.trim()
        ? valor
        : null;
    } catch (_) {
      return null;
    }
  }

  function guardarToken(token) {
    if (
      typeof token !== "string"
      || !token.trim()
      || /[\r\n]/.test(token)
    ) {
      throw new Error("Sessao recebida invalida.");
    }

    try {
      window.sessionStorage.setItem(CHAVE_SESSAO, token);
    } catch (_) {
      throw new Error("Armazenamento de sessao indisponivel.");
    }
  }

  function sair() {
    try {
      window.sessionStorage.removeItem(CHAVE_SESSAO);
    } catch (_) {
      // Sem armazenamento acessivel, nao existe token recuperavel.
    }
  }

  function autenticadoLocalmente() {
    // Presenca local nao substitui validacao da sessao no backend.
    return lerToken() !== null;
  }

  async function requisitar(caminho, opcoes) {
    if (
      typeof caminho !== "string"
      || !caminho.startsWith("/")
      || caminho.startsWith("//")
      || caminho.includes("..")
      || caminho.includes("?")
      || caminho.includes("#")
    ) {
      throw new Error("Caminho de API invalido.");
    }

    const ajustes = opcoes || {};
    const autenticada = ajustes.autenticada === true;
    const token = autenticada ? lerToken() : null;

    if (autenticada && !token) {
      throw new Error("Autenticacao necessaria.");
    }

    const headers = {
      "Accept": "application/json",
      "Content-Type": "application/json"
    };

    if (autenticada) {
      headers.Authorization = "Bearer " + token;
    }

    const resposta = await fetch(
      obterBaseApi() + PREFIXO_API + caminho,
      {
        method: ajustes.method || "GET",
        headers,
        body: ajustes.body === undefined
          ? undefined
          : JSON.stringify(ajustes.body),
        credentials: "omit",
        cache: "no-store",
        redirect: "error"
      }
    );

    if (resposta.status === 401) {
      if (autenticada) {
        sair();
      }
      throw new Error(
        autenticada
          ? "Sessao invalida. Faca login novamente."
          : "Email ou senha invalidos."
      );
    }

    if (resposta.status === 429) {
      throw new Error(
        "Muitas tentativas. Tente novamente mais tarde."
      );
    }

    if (!resposta.ok) {
      throw new Error(
        resposta.status >= 500
          ? "Servico temporariamente indisponivel."
          : "Nao foi possivel concluir a solicitacao."
      );
    }

    try {
      return await resposta.json();
    } catch (_) {
      throw new Error("Resposta invalida da API.");
    }
  }

  async function entrar(email, senha) {
    if (
      typeof email !== "string"
      || !email.trim()
      || typeof senha !== "string"
      || !senha
    ) {
      throw new Error("Informe email e senha.");
    }

    // Nao manter uma sessao antiga durante novo login.
    sair();

    const resultado = await requisitar("/login", {
      method: "POST",
      body: {
        email: email.trim(),
        senha
      }
    });

    if (
      !resultado
      || typeof resultado.access_token !== "string"
      || String(resultado.token_type || "").toLowerCase()
        !== "bearer"
    ) {
      throw new Error("Resposta de autenticacao invalida.");
    }

    guardarToken(resultado.access_token);

    return {
      autenticado: true
    };
  }

  async function obterMinhaConta() {
    return requisitar("/me", {
      autenticada: true
    });
  }

  async function requisitarAutenticado(caminho, opcoes) {
    const ajustes = opcoes || {};

    return requisitar(caminho, {
      ...ajustes,
      autenticada: true
    });
  }

  window.BitsAgendaClienteFinalAuth = Object.freeze({
    entrar,
    sair,
    lerToken,
    autenticadoLocalmente,
    obterMinhaConta,
    requisitarAutenticado
  });
})();
