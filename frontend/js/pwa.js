(function () {
  "use strict";

  if (!("serviceWorker" in navigator)) {
    return;
  }

  const CHAVE_RELOAD_SW =
    "bitsagenda_pwa_reload_sw";

  function estaEmModoInstalado() {
    return (
      window.matchMedia(
        "(display-mode: standalone)"
      ).matches
      || window.matchMedia(
        "(display-mode: fullscreen)"
      ).matches
      || window.navigator.standalone === true
    );
  }

  function atualizarClasseModoPwa() {
    const instalado = estaEmModoInstalado();

    document.documentElement.classList.toggle(
      "pwa-instalado",
      instalado
    );

    document.documentElement.classList.toggle(
      "pwa-navegador",
      !instalado
    );

    return instalado;
  }

  let ultimoStatusConexaoPwa =
    navigator.onLine !== false;

  function obterUrlHealthPwa() {
    const config =
      window.GESTO_CONFIG || {};

    const ambiente =
      config.AMBIENTE || "production";

    const apiConfigurada =
      String(
        config.API_BASE_URL || ""
      ).replace(/\/+$/, "");

    /*
     * Durante desenvolvimento local, localhost continua
     * acessivel mesmo sem internet. Para validar conectividade
     * real, usamos o backend publico do BitsAgenda.
     */
    const apiBase =
      ambiente === "development"
        ? "https://gesto-app.onrender.com"
        : apiConfigurada;

    if (!apiBase) {
      return null;
    }

    return (
      apiBase
      + "/health?bitsagenda_ping="
      + Date.now()
    );
  }

  function obterUrlHealthPwa() {
    const config =
      window.GESTO_CONFIG || {};

    const ambiente =
      config.AMBIENTE || "production";

    const apiConfigurada =
      String(
        config.API_BASE_URL || ""
      ).replace(/\/+$/, "");

    /*
     * Durante desenvolvimento local, localhost continua
     * acessivel mesmo sem internet. Para validar conectividade
     * real, usamos o backend publico do BitsAgenda.
     */
    const apiBase =
      ambiente === "development"
        ? "https://gesto-app.onrender.com"
        : apiConfigurada;

    if (!apiBase) {
      return null;
    }

    return (
      apiBase
      + "/health?bitsagenda_ping="
      + Date.now()
    );
  }

  async function verificarConexaoRealPwa() {
    if (navigator.onLine === false) {
      return false;
    }

    const urlHealth =
      obterUrlHealthPwa();

    if (!urlHealth) {
      return false;
    }

    const controller =
      new AbortController();

    const timeout =
      window.setTimeout(
        function () {
          controller.abort();
        },
        8000
      );

    try {
      const resposta =
        await fetch(
          urlHealth,
          {
            method: "GET",
            cache: "no-store",
            signal: controller.signal,
          }
        );

      return resposta.ok;
    } catch (erro) {
      return false;
    } finally {
      window.clearTimeout(timeout);
    }
  }

  function obterStatusConexaoPwa() {
    return ultimoStatusConexaoPwa;
  }

  function obterOuCriarAvisoConexaoPwa() {
    let aviso = document.getElementById(
      "pwa-status-conexao"
    );

    if (aviso) {
      return aviso;
    }

    aviso = document.createElement("div");

    aviso.id = "pwa-status-conexao";
    aviso.className = "pwa-status-conexao";
    aviso.setAttribute(
      "role",
      "status"
    );
    aviso.setAttribute(
      "aria-live",
      "polite"
    );
    aviso.setAttribute(
      "aria-atomic",
      "true"
    );

    aviso.innerHTML = `
      <span
        class="pwa-status-conexao-ponto"
        aria-hidden="true"
      ></span>

      <span
        class="pwa-status-conexao-texto"
      ></span>
    `;

    document.body.appendChild(aviso);

    return aviso;
  }

  async function atualizarStatusConexaoPwa() {
    const online =
      await verificarConexaoRealPwa();

    ultimoStatusConexaoPwa =
      online;

    const aviso =
      obterOuCriarAvisoConexaoPwa();

    const texto =
      aviso.querySelector(
        ".pwa-status-conexao-texto"
      );

    document.documentElement.classList.toggle(
      "pwa-offline",
      !online
    );

    document.documentElement.classList.toggle(
      "pwa-online",
      online
    );

    aviso.classList.toggle(
      "visivel",
      !online
    );

    aviso.classList.toggle(
      "offline",
      !online
    );

    if (texto) {
      texto.textContent = online
        ? "Conexao restaurada."
        : "Modo offline - dados podem estar desatualizados e alteracoes exigem internet.";
    }

    document.dispatchEvent(
      new CustomEvent(
        "bitsagenda:conexao-alterada",
        {
          detail: {
            online,
          },
        }
      )
    );

    return online;
  }

  function atualizarBotoesInstalacaoPwa(
    disponivel
  ) {
    const botoes =
      document.querySelectorAll(
        "[data-pwa-install]"
      );

    const instalado =
      atualizarClasseModoPwa();

    botoes.forEach(function (botao) {
      const deveExibir =
        Boolean(disponivel)
        && !instalado;

      botao.style.display =
        deveExibir
          ? "inline-flex"
          : "none";

      botao.disabled =
        !deveExibir;

      botao.setAttribute(
        "aria-hidden",
        String(!deveExibir)
      );
    });
  }

  async function registrarServiceWorker() {
    try {
      const registro =
        await navigator.serviceWorker.register(
          "./service-worker.js"
        );

      console.info(
        "PWA registrado:",
        registro.scope
      );

      await registro.update();

      return registro;
    } catch (erro) {
      console.warn(
        "Nao foi possivel registrar o PWA:",
        erro
      );

      return null;
    }
  }

  function prepararAtualizacaoServiceWorker() {
    navigator.serviceWorker.addEventListener(
      "controllerchange",
      function () {
        const jaRecarregou =
          sessionStorage.getItem(
            CHAVE_RELOAD_SW
          );

        if (jaRecarregou === "1") {
          return;
        }

        sessionStorage.setItem(
          CHAVE_RELOAD_SW,
          "1"
        );

        window.location.reload();
      }
    );

    window.addEventListener(
      "pageshow",
      function () {
        sessionStorage.removeItem(
          CHAVE_RELOAD_SW
        );
      }
    );
  }

  window.addEventListener(
    "load",
    async function () {
      atualizarClasseModoPwa();

      await atualizarStatusConexaoPwa();

      prepararAtualizacaoServiceWorker();

      await registrarServiceWorker();

      atualizarBotoesInstalacaoPwa(
        Boolean(
          window.bitsAgendaInstallPrompt
        )
      );
    }
  );

  window.addEventListener(
    "online",
    function () {
      atualizarStatusConexaoPwa();
    }
  );

  window.addEventListener(
    "offline",
    function () {
      atualizarStatusConexaoPwa();
    }
  );

  document.addEventListener(
    "visibilitychange",
    function () {
      if (!document.hidden) {
        atualizarStatusConexaoPwa();
      }
    }
  );

  window.setInterval(
    function () {
      atualizarStatusConexaoPwa();
    },
    10000
  );

  window.addEventListener(
    "beforeinstallprompt",
    function (evento) {
      evento.preventDefault();

      if (estaEmModoInstalado()) {
        return;
      }

      console.info(
        "PWA: instalacao disponivel."
      );

      window.bitsAgendaInstallPrompt =
        evento;

      atualizarBotoesInstalacaoPwa(
        true
      );

      document.dispatchEvent(
        new CustomEvent(
          "bitsagenda:pwa-instalacao-disponivel"
        )
      );
    }
  );

  window.addEventListener(
    "appinstalled",
    function () {
      console.info(
        "BitsAgenda OS instalado como app."
      );

      window.bitsAgendaInstallPrompt =
        null;

      atualizarClasseModoPwa();

      atualizarBotoesInstalacaoPwa(
        false
      );

      document.dispatchEvent(
        new CustomEvent(
          "bitsagenda:pwa-instalado"
        )
      );
    }
  );

  window.instalarBitsAgenda =
    async function () {
      if (estaEmModoInstalado()) {
        return {
          disponivel: false,
          instalado: true,
          mensagem:
            "O BitsAgenda OS ja esta aberto como aplicativo.",
        };
      }

      const promptInstalacao =
        window.bitsAgendaInstallPrompt;

      if (!promptInstalacao) {
        return {
          disponivel: false,
          instalado: false,
          mensagem:
            "A instalacao ainda nao esta disponivel neste navegador.",
        };
      }

      promptInstalacao.prompt();

      const escolha =
        await promptInstalacao.userChoice;

      window.bitsAgendaInstallPrompt =
        null;

      atualizarBotoesInstalacaoPwa(
        false
      );

      return {
        disponivel: true,
        instalado: false,
        resultado: escolha.outcome,
      };
    };

  window.instalarGestoApp =
    window.instalarBitsAgenda;

  window.bitsAgendaPwaInstalado =
    estaEmModoInstalado;

  window.bitsAgendaEstaOnline =
    obterStatusConexaoPwa;

  window.bitsAgendaAtualizarConexao =
    atualizarStatusConexaoPwa;

  document.addEventListener(
    "bitsagenda:mutacao-offline-bloqueada",
    function (evento) {
      const aviso =
        obterOuCriarAvisoConexaoPwa();

      const texto =
        aviso.querySelector(
          ".pwa-status-conexao-texto"
        );

      if (texto) {
        texto.textContent =
          evento.detail?.message
          || "Acao indisponivel no modo offline.";
      }

      aviso.classList.add(
        "visivel",
        "offline"
      );

      window.setTimeout(
        function () {
          if (
            obterStatusConexaoPwa()
            === false
          ) {
            atualizarStatusConexaoPwa();
          }
        },
        3200
      );
    }
  );

  window.addEventListener(
    "click",
    async function (evento) {
      const botao =
        evento.target.closest(
          "[data-pwa-install]"
        );

      if (!botao) {
        return;
      }

      evento.preventDefault();

      const resultado =
        await window.instalarBitsAgenda();

      if (
        !resultado.disponivel
        && !resultado.instalado
      ) {
        alert(
          resultado.mensagem
        );
      }
    }
  );
})();
