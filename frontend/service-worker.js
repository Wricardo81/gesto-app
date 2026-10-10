const CACHE_NAME = "bitsagenda-os-pwa-v74";

const APP_SHELL = [
  "./offline.html",
  "./css/pwa.css",
  "./js/pwa.js",
  "./icons/bitsagenda-icon-192.png",
  "./icons/bitsagenda-icon-512.png",
  "./icons/bitsagenda-maskable-512.png",
];

function montarUrl(caminho) {
  return new URL(
    caminho,
    self.registration.scope
  ).toString();
}

function respostaOfflineApi() {
  return new Response(
    JSON.stringify({
      offline: true,
      message:
        "Sem conexao com o servidor no momento.",
    }),
    {
      status: 503,
      headers: {
        "Content-Type": "application/json",
      },
    }
  );
}

async function buscarComFallbackNavegacao(
  request
) {
  try {
    const response = await fetch(request);

    if (
      response
      && response.ok
    ) {
      const cache =
        await caches.open(CACHE_NAME);

      await cache.put(
        request,
        response.clone()
      );
    }

    return response;
  } catch (erro) {
    const cached =
      await caches.match(request);

    if (cached) {
      return cached;
    }

    return caches.match(
      montarUrl("./offline.html")
    );
  }
}

async function buscarAssetAtualizado(
  request
) {
  const cache =
    await caches.open(CACHE_NAME);

  try {
    const response =
      await fetch(request);

    if (
      response
      && response.ok
    ) {
      await cache.put(
        request,
        response.clone()
      );
    }

    return response;
  } catch (erro) {
    let cached =
      await cache.match(request);

    if (!cached) {
      cached = await cache.match(
        request,
        {
          ignoreSearch: true,
        }
      );
    }

    if (cached) {
      return cached;
    }

    return Response.error();
  }
}


async function buscarAssetComRevalidacao(
  request
) {
  const cache =
    await caches.open(CACHE_NAME);

  let cached =
    await cache.match(request);

  if (!cached) {
    cached = await cache.match(
      request,
      {
        ignoreSearch: true,
      }
    );
  }

  const networkPromise =
    fetch(request)
      .then(async function (response) {
        if (
          response
          && response.ok
        ) {
          await cache.put(
            request,
            response.clone()
          );
        }

        return response;
      })
      .catch(function () {
        return null;
      });

  if (cached) {
    networkPromise.catch(function () {
      return null;
    });

    return cached;
  }

  const networkResponse =
    await networkPromise;

  if (networkResponse) {
    return networkResponse;
  }

  return Response.error();
}

self.addEventListener(
  "install",
  function (evento) {
    evento.waitUntil(
      caches
        .open(CACHE_NAME)
        .then(function (cache) {
          return cache.addAll(
            APP_SHELL.map(montarUrl)
          );
        })
        .then(function () {
          return self.skipWaiting();
        })
    );
  }
);

self.addEventListener(
  "activate",
  function (evento) {
    evento.waitUntil(
      caches
        .keys()
        .then(function (nomesCaches) {
          return Promise.all(
            nomesCaches
              .filter(function (nomeCache) {
                return (
                  nomeCache !== CACHE_NAME
                );
              })
              .map(function (nomeCache) {
                return caches.delete(
                  nomeCache
                );
              })
          );
        })
        .then(function () {
          return self.clients.claim();
        })
    );
  }
);

self.addEventListener(
  "fetch",
  function (evento) {
    const request = evento.request;

    if (request.method !== "GET") {
      return;
    }

    const url =
      new URL(request.url);

    if (
      url.origin
      !== self.location.origin
    ) {
      return;
    }

    /*
     * Sonda de conectividade do runtime PWA.
     * Deve consultar somente a rede.
     * Nunca pode cair no cache, pois isso geraria
     * falso positivo quando o dispositivo estiver offline.
     */
    if (
      url.searchParams.has(
        "bitsagenda_ping"
      )
    ) {
      evento.respondWith(
        fetch(request)
      );

      return;
    }

    if (
      url.pathname.includes("/api/")
    ) {
      evento.respondWith(
        fetch(request)
          .catch(function () {
            return respostaOfflineApi();
          })
      );

      return;
    }

    if (
      request.mode === "navigate"
    ) {
      evento.respondWith(
        buscarComFallbackNavegacao(
          request
        )
      );

      return;
    }

    const destino =
      request.destination;

    const ehAssetCritico = [
      "style",
      "script",
      "manifest",
    ].includes(destino);

    if (ehAssetCritico) {
      evento.respondWith(
        buscarAssetAtualizado(
          request
        )
      );

      return;
    }

    const ehAssetVisual = [
      "image",
      "font",
    ].includes(destino);

    if (ehAssetVisual) {
      evento.respondWith(
        buscarAssetComRevalidacao(
          request
        )
      );
    }
  }
);

// =========================================================
// WEB PUSH
// =========================================================

self.addEventListener("push", function (event) {
  let dados = {};

  try {
    dados = event.data
      ? event.data.json()
      : {};
  } catch (erro) {
    dados = {
      body: event.data
        ? event.data.text()
        : "",
    };
  }

  const titulo =
    dados.title
    || dados.titulo
    || "BitsAgenda";

  const corpo =
    dados.body
    || dados.mensagem
    || "Voce recebeu uma nova notificacao.";

  const url =
    dados.url
    || "./admin.html";

  const opcoes = {
    body: corpo,

    icon:
      dados.icon
      || "./icons/icon-192.png",

    badge:
      dados.badge
      || "./icons/icon-192.png",

    tag:
      dados.tag
      || "bitsagenda-notificacao",

    renotify:
      Boolean(dados.renotify),

    data: {
      url: url,
      ...(dados.data || {}),
    },
  };

  event.waitUntil(
    self.registration.showNotification(
      titulo,
      opcoes
    )
  );
});


self.addEventListener(
  "notificationclick",
  function (event) {
    event.notification.close();

    const destino =
      event.notification.data?.url
      || "./admin.html";

    event.waitUntil(
      clients.matchAll({
        type: "window",
        includeUncontrolled: true,
      }).then(function (janelas) {
        const destinoAbsoluto =
          new URL(
            destino,
            self.location.origin
          ).href;

        for (const janela of janelas) {
          if (
            janela.url === destinoAbsoluto
            && "focus" in janela
          ) {
            return janela.focus();
          }
        }

        if (clients.openWindow) {
          return clients.openWindow(
            destinoAbsoluto
          );
        }

        return undefined;
      })
    );
  }
);
