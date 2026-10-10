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

    const apiBase =
      String(
        config.API_BASE_URL || ""
      ).replace(/\/+$/, "");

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

  function obterApiBasePushPwa() {
    const config =
      window.GESTO_CONFIG || {};

    return String(
      config.API_BASE_URL || ""
    ).replace(/\/+$/, "");
  }

  function obterTokenPushPwa() {
    return localStorage.getItem(
      "gesto_token"
    );
  }

  function suportaPushPwa() {
    return (
      "Notification" in window
      && "PushManager" in window
      && "serviceWorker" in navigator
    );
  }

  function converterChaveVapid(
    chaveBase64
  ) {
    const padding =
      "=".repeat(
        (4 - chaveBase64.length % 4) % 4
      );

    const base64 =
      (chaveBase64 + padding)
        .replace(/-/g, "+")
        .replace(/_/g, "/");

    const rawData =
      window.atob(base64);

    const outputArray =
      new Uint8Array(rawData.length);

    for (
      let i = 0;
      i < rawData.length;
      i += 1
    ) {
      outputArray[i] =
        rawData.charCodeAt(i);
    }

    return outputArray;
  }

  async function obterChavePublicaPush() {
    const apiBase =
      obterApiBasePushPwa();

    if (!apiBase) {
      throw new Error(
        "API do BitsAgenda nao configurada."
      );
    }

    const resposta = await fetch(
      `${apiBase}/api/push/public-key`,
      {
        method: "GET",
        cache: "no-store",
      }
    );

    if (!resposta.ok) {
      throw new Error(
        "Nao foi possivel obter a chave Push."
      );
    }

    const dados = await resposta.json();

    if (!dados.public_key) {
      throw new Error(
        "Chave publica Push ausente."
      );
    }

    return dados.public_key;
  }

  async function registrarSubscriptionNoBackend(
    subscription
  ) {
    const apiBase =
      obterApiBasePushPwa();

    const token =
      obterTokenPushPwa();

    if (!apiBase) {
      throw new Error(
        "API do BitsAgenda nao configurada."
      );
    }

    if (!token) {
      throw new Error(
        "Sessao do administrador nao encontrada."
      );
    }

    const serializada =
      subscription.toJSON();

    if (
      !serializada.endpoint
      || !serializada.keys?.p256dh
      || !serializada.keys?.auth
    ) {
      throw new Error(
        "Subscription Push invalida."
      );
    }

    const resposta = await fetch(
      `${apiBase}/api/push/subscriptions`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization:
            `Bearer ${token}`,
        },
        body: JSON.stringify({
          endpoint:
            serializada.endpoint,
          keys: {
            p256dh:
              serializada.keys.p256dh,
            auth:
              serializada.keys.auth,
          },
          contexto: "admin",
        }),
      }
    );

    if (!resposta.ok) {
      let detalhe =
        "Nao foi possivel registrar notificacoes.";

      try {
        const erro =
          await resposta.json();

        detalhe =
          erro.detail || detalhe;
      } catch (erro) {
        // Mantem mensagem padrao.
      }

      throw new Error(detalhe);
    }

    return resposta.json();
  }

  async function ativarNotificacoesPushPwa() {
    if (!suportaPushPwa()) {
      return {
        ok: false,
        motivo: "nao_suportado",
        mensagem:
          "Este navegador nao oferece suporte a notificacoes Push.",
      };
    }

    if (Notification.permission === "denied") {
      return {
        ok: false,
        motivo: "bloqueado",
        mensagem:
          "As notificacoes estao bloqueadas nas configuracoes do navegador.",
      };
    }

    let permissao =
      Notification.permission;

    if (permissao !== "granted") {
      permissao =
        await Notification.requestPermission();
    }

    if (permissao !== "granted") {
      return {
        ok: false,
        motivo: "nao_autorizado",
        mensagem:
          "Permissao para notificacoes nao concedida.",
      };
    }

    const registro =
      await navigator.serviceWorker.ready;

    let subscription =
      await registro.pushManager.getSubscription();

    if (!subscription) {
      const chavePublica =
        await obterChavePublicaPush();

      subscription =
        await registro.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey:
            converterChaveVapid(
              chavePublica
            ),
        });
    }

    const resultadoBackend =
      await registrarSubscriptionNoBackend(
        subscription
      );

    return {
      ok: true,
      subscription,
      backend: resultadoBackend,
      mensagem:
        "Notificacoes ativadas com sucesso.",
    };
  }

  window.ativarNotificacoesBitsAgenda =
    ativarNotificacoesPushPwa;

  window.bitsAgendaSuportaPush =
    suportaPushPwa;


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

  async function atualizarEstadoVisualPushPwa() {
    const card =
      document.getElementById(
        "push-notificacoes-admin"
      );

    const botao =
      document.getElementById(
        "btn-push-notificacoes-admin"
      );

    const status =
      document.getElementById(
        "push-notificacoes-admin-status"
      );

    if (!card || !botao || !status) {
      return;
    }

    if (!suportaPushPwa()) {
      card.dataset.status = "nao-suportado";

      botao.disabled = true;
      botao.textContent =
        "Nao disponivel";

      status.textContent =
        "Este navegador nao oferece suporte a notificacoes Push.";

      return;
    }

    if (Notification.permission === "denied") {
      card.dataset.status = "bloqueado";

      botao.disabled = true;
      botao.textContent =
        "Notificacoes bloqueadas";

      status.textContent =
        "As notificacoes foram bloqueadas. Libere a permissao nas configuracoes do navegador.";

      return;
    }

    if (Notification.permission === "granted") {
      try {
        const registro =
          await navigator.serviceWorker.ready;

        const subscription =
          await registro.pushManager.getSubscription();

        if (subscription) {
          try {
            await registrarSubscriptionNoBackend(
              subscription
            );

            card.dataset.status = "ativo";

            botao.disabled = true;
            botao.textContent =
              "Notificacoes ativadas";

            status.textContent =
              "Este dispositivo esta inscrito e sincronizado para receber notificacoes do BitsAgenda.";

            return;

          } catch (erroSincronizacao) {
            console.warn(
              "Subscription Push existe no navegador, mas nao foi sincronizada com o backend.",
              erroSincronizacao
            );

            card.dataset.status =
              "dessincronizado";

            botao.disabled = false;
            botao.textContent =
              "Sincronizar notificacoes";

            status.textContent =
              erroSincronizacao?.message
              || "A inscricao deste dispositivo precisa ser sincronizada novamente.";

            return;
          }
        }
      } catch (erro) {
        console.warn(
          "Nao foi possivel verificar a inscricao Push.",
          erro
        );
      }
    }

    card.dataset.status = "disponivel";

    botao.disabled = false;
    botao.textContent =
      "Ativar notificacoes";

    status.textContent =
      "Receba alertas importantes mesmo quando o painel nao estiver aberto.";
  }


  async function tratarCliqueAtivarPushPwa(
    botao
  ) {
    const card =
      document.getElementById(
        "push-notificacoes-admin"
      );

    const status =
      document.getElementById(
        "push-notificacoes-admin-status"
      );

    botao.disabled = true;
    botao.textContent =
      "Ativando...";

    if (card) {
      card.dataset.status =
        "carregando";
    }

    if (status) {
      status.textContent =
        "Solicitando permissao e preparando este dispositivo...";
    }

    try {
      const resultado =
        await ativarNotificacoesPushPwa();

      if (!resultado.ok) {
        if (card) {
          card.dataset.status =
            resultado.motivo || "erro";
        }

        if (status) {
          status.textContent =
            resultado.mensagem;
        }

        await atualizarEstadoVisualPushPwa();
        return;
      }

      await atualizarEstadoVisualPushPwa();

    } catch (erro) {
      console.error(
        "Falha ao ativar notificacoes Push.",
        erro
      );

      if (card) {
        card.dataset.status = "erro";
      }

      botao.disabled = false;
      botao.textContent =
        "Tentar novamente";

      if (status) {
        status.textContent =
          erro?.message
          || "Nao foi possivel ativar as notificacoes.";
      }
    }
  }


  document.addEventListener(
    "DOMContentLoaded",
    function () {
      atualizarEstadoVisualPushPwa();
    }
  );


  window.addEventListener(
    "click",
    async function (evento) {
      const botaoPush =
        evento.target.closest(
          "[data-push-enable]"
        );

      if (botaoPush) {
        evento.preventDefault();

        await tratarCliqueAtivarPushPwa(
          botaoPush
        );

        return;
      }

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
