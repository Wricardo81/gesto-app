(function (global) {
  "use strict";

  let contextoAtual = null;
  let podeAcessarAtual = null;

  function obterEstado() {
    if (!global.BitsAgendaTour || !contextoAtual) {
      return null;
    }

    return global.BitsAgendaTour.obterEstado(
      contextoAtual,
      global.localStorage,
      podeAcessarAtual
    );
  }


  function prepararCardFlutuante() {
    const card = document.getElementById("card-onboarding-admin");

    if (!card) {
      return;
    }

    if (!card.dataset.tourPosicaoOriginal) {
      card.dataset.tourPosicaoOriginal = "dashboard";
    }

    if (card.parentElement !== document.body) {
      document.body.appendChild(card);
    }

    card.classList.add("onboarding-tour-flutuante");

    card.style.removeProperty("position");
    card.style.removeProperty("right");
    card.style.removeProperty("bottom");
    card.style.removeProperty("left");
    card.style.removeProperty("top");
    card.style.removeProperty("width");
    card.style.removeProperty("max-height");
    card.style.removeProperty("overflow-y");
    card.style.removeProperty("z-index");
  }

  function navegarParaEtapa(etapa) {
    if (!etapa || !etapa.secao) {
      return;
    }

    if (
      typeof podeAcessarAtual !== "function" ||
      podeAcessarAtual(etapa.secao) !== true
    ) {
      return;
    }

    const destino = document.getElementById(etapa.secao);

    if (!destino || !destino.classList.contains("secao-admin")) {
      return;
    }

    const botao = Array.from(
      document.querySelectorAll(".admin-tab[data-secao]")
    ).find(function (item) {
      return (
        item.dataset.secao === etapa.secao &&
        !item.disabled &&
        !item.hidden
      );
    });

    if (botao) {
      botao.click();
    }
  }

  function renderizar() {
    const card = document.getElementById("card-onboarding-admin");
    const titulo = document.getElementById("onboarding-proximo-titulo");
    const descricao = document.getElementById("onboarding-proximo-descricao");
    const principal = document.getElementById("onboarding-proximo-botao");
    const progresso = document.getElementById("onboarding-admin-progresso");
    const barra = document.getElementById("onboarding-v2-barra");

    if (!card || !titulo || !descricao || !principal || !progresso) {
      return;
    }

    const estado = obterEstado();

    if (!estado?.disponivel || estado.concluido) {
      card.hidden = true;
      card.style.display = "none";
      return;
    }

    const etapa = estado.etapas[estado.indice];
    prepararCardFlutuante();
    navegarParaEtapa(etapa);

    const atual = estado.indice + 1;
    const total = estado.etapas.length;
    const percentual = Math.round((atual / total) * 100);

    card.hidden = false;
    card.style.display = "block";
    card.removeAttribute("aria-hidden");

    titulo.textContent = etapa.titulo;
    descricao.textContent = etapa.descricao;
    progresso.textContent = `${atual}/${total}`;

    if (barra) {
      barra.style.width = `${percentual}%`;
      barra.setAttribute("role", "progressbar");
      barra.setAttribute("aria-valuemin", "0");
      barra.setAttribute("aria-valuemax", "100");
      barra.setAttribute("aria-valuenow", String(percentual));
      barra.setAttribute("aria-label", "Progresso do tour");
    }

    principal.textContent = atual === total ? "Concluir" : "Próximo";
    principal.onclick = avancar;

    let controles = document.getElementById("onboarding-v2-controles");

    if (!controles) {
      controles = document.createElement("div");
      controles.id = "onboarding-v2-controles";
      controles.className = "onboarding-v2-controles";

      const area = document.getElementById("onboarding-proximo-passo");

      if (area) {
        area.insertAdjacentElement("afterend", controles);
      }
    }

    if (!controles) {
      return;
    }

    controles.replaceChildren();

    const voltar = document.createElement("button");
    voltar.type = "button";
    voltar.textContent = "Voltar";
    voltar.className = "onboarding-v2-secundario";
    voltar.disabled = estado.indice === 0;
    voltar.addEventListener("click", retroceder);

    const pular = document.createElement("button");
    pular.type = "button";
    pular.textContent = "Pular apresentação";
    pular.className = "onboarding-v2-secundario";
    pular.addEventListener("click", concluir);

    controles.append(voltar, pular);
  }

  function salvar(estado) {
    return global.BitsAgendaTour.salvarEstado(
      estado,
      global.localStorage
    );
  }

  function avancar() {
    const estado = obterEstado();

    if (!estado?.disponivel || estado.concluido) {
      return;
    }

    if (estado.indice >= estado.etapas.length - 1) {
      concluir();
      return;
    }

    estado.indice += 1;
    salvar(estado);
    renderizar();
  }

  function retroceder() {
    const estado = obterEstado();

    if (!estado?.disponivel || estado.concluido) {
      return;
    }

    estado.indice = Math.max(0, estado.indice - 1);
    salvar(estado);
    renderizar();
  }

  function concluir() {
    const estado = obterEstado();

    if (!estado?.disponivel) {
      return;
    }

    estado.concluido = true;

    if (salvar(estado)) {
      renderizar();
    }
  }

  function iniciar(contexto, podeAcessar) {
    contextoAtual = contexto;
    podeAcessarAtual = podeAcessar;
    renderizar();
  }

  function estaConcluido() {
    const estado = obterEstado();
    return estado?.disponivel === true && estado.concluido === true;
  }

  function manterOcultoSeConcluido() {
    if (!estaConcluido()) {
      return;
    }

    const card = document.getElementById("card-onboarding-admin");

    if (card) {
      card.hidden = true;
      card.style.display = "none";
      card.setAttribute("aria-hidden", "true");
    }
  }

  function reabrir() {
    const estado = obterEstado();

    if (!estado?.disponivel) {
      return;
    }

    estado.indice = 0;
    estado.concluido = false;

    if (salvar(estado)) {
      renderizar();
    }
  }

  global.BitsAgendaTourUI = Object.freeze({
    iniciar,
    renderizar,
    avancar,
    retroceder,
    concluir,
    reabrir,
    estaConcluido,
    manterOcultoSeConcluido
  });
})(window);