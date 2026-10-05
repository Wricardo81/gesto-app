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
