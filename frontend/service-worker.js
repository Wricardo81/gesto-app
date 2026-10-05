const CACHE_NAME = "bitsagenda-os-pwa-v65";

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

    const ehAssetEstatico = [
      "style",
      "script",
      "image",
      "font",
      "manifest",
    ].includes(destino);

    if (ehAssetEstatico) {
      evento.respondWith(
        buscarAssetComRevalidacao(
          request
        )
      );
    }
  }
);
