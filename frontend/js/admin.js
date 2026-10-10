let tenantSlugLogado = "";
let contextoUsuarioAdmin = null;
let catalogoPerfisOperacionaisAdmin = [];
let configuracaoAtual = {};
let listenersDePreviewRegistrados = false;
let listenersCRMRegistrados = false;
let listenersBloqueiosRegistrados = false;
let listenersAgendaVisualRegistrados = false;
let listenersNavegacaoAdminRegistrados = false;

const secoesAdminCarregadas = new Set();
const secoesAdminCarregando = new Set();
let timeoutAtualizacaoAgendaVisual = null;
const WHATSAPP_SUPORTE_ADMIN = "5581988996085";

let agendaVisualEmCarregamento = false;
let agendaVisualRecarregarDepois = false;
let avisosAdminCache = [];
let chamadosAdminCache = [];
let agendamentosAdminCache = [];
let carregandoAcessosEquipeAdmin = false;
let configuracoesAdminCache = {};
let monitorNovosAgendamentosTimer = null;
let painelAdminAtualizando = false;
let intervaloNovosAgendamentosAdmin = null;
let ultimoCarregamentoConfiguracaoAdmin = 0;
let ultimoCarregamentoAvisosAdmin = 0;
let ultimoCarregamentoAgendamentosAdmin = 0;
let ultimoCarregamentoServicosAdmin = 0;
let ultimoCarregamentoProfissionaisAdmin = 0;
let proximoPassoOnboardingAdmin = null;
let atualizandoResumoAdmin = false;

const TEMPO_CACHE_CURTO_ADMIN_MS = 10000;
const TEMPO_CACHE_AGENDAMENTOS_ADMIN_MS = 15000;

let carregandoConfiguracaoAdmin = false;
let carregandoAvisosAdmin = false;
let carregandoAgendamentosAdmin = false;
let carregandoServicosAdmin = false;
let servicosAdminGestaoCache = [];
let profissionaisAdminGestaoCache = [];
let carregandoProfissionaisAdmin = false;

let onboardingAdminCarregando = false;
let ultimoCarregamentoOnboardingAdmin = 0;
const TEMPO_CACHE_ONBOARDING_ADMIN_MS = 12000;



/* =========================================================
   UTILITÁRIOS
========================================================= */

function renderizarEstadoVazioEmElementoAdmin(elementoId, htmlEstadoVazio) {
  const elemento = document.getElementById(elementoId);

  if (!elemento) {
    console.warn(`Elemento não encontrado para estado vazio: ${elementoId}`);
    return;
  }

  elemento.innerHTML = htmlEstadoVazio;
}

function renderizarEstadoVazioEmTabelaAdmin(
  tabelaId,
  htmlEstadoVazio,
  colspan = 8,
) {
  const tabela = document.getElementById(tabelaId);

  if (!tabela) {
    console.warn(`Tabela não encontrada para estado vazio: ${tabelaId}`);
    return;
  }

  tabela.innerHTML = `
        <tr>
            <td colspan="${colspan}">
                ${htmlEstadoVazio}
            </td>
        </tr>
    `;
}

function criarEstadoVazioAgendamentosAdmin() {
  return `
        <div class="estado-vazio-inteligente-admin">
            <div class="estado-vazio-inteligente-icone">◴</div>

            <div>
                <h3>Nenhum agendamento recebido ainda</h3>
                <p>Copie o link público e envie para seus clientes pelo WhatsApp, Instagram ou site.</p>

                <button
                    type="button"
                    class="btn-primary estado-vazio-admin-botao"
                    onclick="copiarLinkPublicoAdmin()"
                >
                    Copiar link público
                </button>
            </div>
        </div>
    `;
}


function criarEstadoVazioAdmin({
  icone = "◇",
  titulo = "Nenhum registro encontrado",
  descricao = "Cadastre o primeiro item para começar.",
  textoBotao = "",
  secaoDestino = "",
}) {
  const botao =
    textoBotao && secaoDestino
      ? `
            <button
                type="button"
                class="btn-primary estado-vazio-admin-botao"
                onclick="mostrarSecaoAdmin('${secaoDestino}')"
            >
                ${textoBotao}
            </button>
        `
      : "";

  return `
        <div class="estado-vazio-inteligente-admin">
            <div class="estado-vazio-inteligente-icone">${icone}</div>

            <div>
                <h3>${titulo}</h3>
                <p>${descricao}</p>
                ${botao}
            </div>
        </div>
    `;
}


function limparCachesAdminEmMemoria() {
    avisosAdminCache = [];
    chamadosAdminCache = [];
    agendamentosAdminCache = [];
    configuracoesAdminCache = {};

    ultimoCarregamentoConfiguracaoAdmin = 0;
    ultimoCarregamentoAvisosAdmin = 0;
    ultimoCarregamentoAgendamentosAdmin = 0;
    ultimoCarregamentoServicosAdmin = 0;
    ultimoCarregamentoProfissionaisAdmin = 0;

    if (typeof ultimoCarregamentoOnboardingAdmin !== "undefined") {
        ultimoCarregamentoOnboardingAdmin = 0;
    }

    secoesAdminCarregadas.clear();
    secoesAdminCarregando.clear();
}





function atualizarUrlTenantAdmin() {
  if (!tenantSlugLogado) {
    return;
  }

  const parametros = new URLSearchParams(window.location.search);
  const tenantUrl = parametros.get("tenant");

  if (tenantUrl === tenantSlugLogado) {
    return;
  }

  const novaUrl = `${window.location.origin}${window.location.pathname}?tenant=${encodeURIComponent(tenantSlugLogado)}`;

  window.history.replaceState({}, document.title, novaUrl);
}




function cacheAdminAindaValido(ultimoCarregamento, tempoMaximo) {
    if (!ultimoCarregamento) {
        return false;
    }

    return Date.now() - ultimoCarregamento < tempoMaximo;
}


function exibirMensagemAdmin(mensagem, tipo = "sucesso") {
    const toast = document.getElementById("toast-admin");
    const texto = document.getElementById("toast-admin-texto");

    if (!toast || !texto) {
        console.log(mensagem);
        return;
    }

    texto.innerText = mensagem;

    toast.classList.remove(
        "sucesso",
        "erro",
        "aviso"
    );

    toast.classList.add(tipo);
    toast.style.display = "flex";

    window.clearTimeout(window.toastAdminTimeout);

    window.toastAdminTimeout = window.setTimeout(() => {
        toast.style.display = "none";
    }, 4200);
}


function tratarErroAdmin(erro) {
  tratarErro(erro);
}


function obterChaveUltimoAgendamentoVisto() {
    return `gesto_ultimo_agendamento_visto_${tenantSlugLogado || "sem_tenant"}`;
}


function obterUltimoAgendamentoVisto() {
    return Number(
        localStorage.getItem(obterChaveUltimoAgendamentoVisto()) || 0
    );
}


function salvarUltimoAgendamentoVisto(id) {
    localStorage.setItem(
        obterChaveUltimoAgendamentoVisto(),
        String(Number(id) || 0)
    );
}


function obterMaiorIdAgendamento(agendamentos) {
    if (!Array.isArray(agendamentos) || !agendamentos.length) {
        return 0;
    }

    return Math.max(
        ...agendamentos.map((item) => Number(item.id) || 0)
    );
}


function garantirIndicadorNovosAgendamentos() {
    let indicador = document.getElementById("indicador-novos-agendamentos");

    if (indicador) {
        return indicador;
    }

    const secaoAgenda =
        document.getElementById("secao-agenda")
        || document.querySelector(".secao-admin");

    if (!secaoAgenda) {
        return null;
    }

    indicador = document.createElement("div");
    indicador.id = "indicador-novos-agendamentos";
    indicador.className = "indicador-novos-agendamentos";
    indicador.style.display = "none";

    indicador.innerHTML = `
        <div>
            <strong id="texto-novos-agendamentos">
                Novos agendamentos
            </strong>
            <p>
                Existem agendamentos recentes que ainda não foram visualizados.
            </p>
        </div>

        <button
            type="button"
            onclick="marcarAgendamentosComoVistos()"
        >
            Marcar como visualizados
        </button>
    `;

    secaoAgenda.prepend(indicador);

    return indicador;
}


function atualizarIndicadorNovosAgendamentos(agendamentos) {
    const indicador = garantirIndicadorNovosAgendamentos();

    if (!indicador) {
        return;
    }

    const ultimoVisto = obterUltimoAgendamentoVisto();

    const novos = (agendamentos || []).filter((agendamento) => {
        return Number(agendamento.id) > ultimoVisto;
    });

    const texto = document.getElementById("texto-novos-agendamentos");

    if (!novos.length) {
        indicador.style.display = "none";
        return;
    }

    indicador.style.display = "flex";

    if (texto) {
        texto.textContent =
            novos.length === 1
                ? "1 novo agendamento"
                : `${novos.length} novos agendamentos`;
    }
}


function marcarAgendamentosComoVistos() {
    const maiorId = obterMaiorIdAgendamento(
        agendamentosAdminCache || []
    );

    salvarUltimoAgendamentoVisto(maiorId);

    atualizarIndicadorNovosAgendamentos(
        agendamentosAdminCache || []
    );

    document
        .querySelectorAll(".linha-agendamento-novo")
        .forEach((linha) => {
            linha.classList.remove("linha-agendamento-novo");
        });
}


async function verificarNovosAgendamentosAdmin() {
    if (document.hidden) {
        return;
    }

    if (!adminProntoParaRequisicao()) {
        return;
    }

    try {
        await carregarAgendamentos();

    } catch (erro) {
        console.warn(
            "Não foi possível verificar novos agendamentos:",
            erro
        );
    }
}



function iniciarMonitorNovosAgendamentos() {
    if (intervaloNovosAgendamentosAdmin) {
        return;
    }

    intervaloNovosAgendamentosAdmin = window.setInterval(
        verificarNovosAgendamentosAdmin,
        60000
    );
}


function normalizarTelefoneWhatsApp(numero) {
    const apenasNumeros = String(numero || "").replace(/\D/g, "");

    if (!apenasNumeros) {
        return "";
    }

    if (apenasNumeros.startsWith("55")) {
        return apenasNumeros;
    }

    return `55${apenasNumeros}`;
}


function formatarDataMensagemWhatsApp(data) {
    if (!data) {
        return "";
    }

    const partes = String(data).split("-");

    if (partes.length !== 3) {
        return data;
    }

    return `${partes[2]}/${partes[1]}/${partes[0]}`;
}





function obterNomePublicoEmpresaWhatsAppAdmin() {
    return String(
        configuracoesAdminCache?.nome_publico
        || configuracoesAdminCache?.nome_empresa
        || configuracoesAdminCache?.nome
        || configuracoesAdminCache?.nome_estabelecimento
        || configuracaoAtual?.nome_publico
        || configuracaoAtual?.nome_empresa
        || configuracaoAtual?.nome
        || configuracaoAtual?.nome_estabelecimento
        || ""
    ).trim();
}


async function garantirNomePublicoEmpresaWhatsAppAdmin() {
    const existente =
        obterNomePublicoEmpresaWhatsAppAdmin();

    if (existente) {
        return existente;
    }

    try {
        const config = await apiRequest(
            `/api/${tenantSlugLogado}/configuracoes`,
            {
                auth: true,
            }
        );

        configuracoesAdminCache = {
            ...configuracoesAdminCache,
            ...(config || {}),
        };

        configuracaoAtual = {
            ...configuracaoAtual,
            ...(config || {}),
        };
    }
    catch (erro) {
        console.warn(
            "Nao foi possivel carregar o nome publico para WhatsApp.",
            erro
        );
    }

    return (
        obterNomePublicoEmpresaWhatsAppAdmin()
        || "nossa empresa"
    );
}


async function abrirWhatsAppAgendamento(agendamentoId, tipo = "confirmacao") {
    const agendamento = agendamentosAdminCache.find(
        (item) => Number(item.id) === Number(agendamentoId)
    );

    if (!agendamento) {
        exibirMensagemAdmin("Agendamento não encontrado.");
        return;
    }

    const telefone = normalizarTelefoneWhatsApp(
        agendamento.telefone_cliente
    );

    if (!telefone) {
        exibirMensagemAdmin("Este cliente não possui telefone cadastrado.");
        return;
    }

    await garantirNomePublicoEmpresaWhatsAppAdmin();

    if (tipo === "confirmacao_pendente") {
        try {
            const respostaSolicitacao =
                await apiRequest(
                    (
                        `/api/${tenantSlugLogado}/admin/`
                        + `agendamentos/${Number(agendamentoId)}`
                        + "/solicitacao-confirmacao"
                    ),
                    {
                        method: "PUT",
                        auth: true,
                    }
                );

            const atualizado =
                respostaSolicitacao?.agendamento;

            if (
                atualizado
                && atualizado.confirmacao_solicitada_em
            ) {
                agendamento.confirmacao_solicitada_em =
                    atualizado.confirmacao_solicitada_em;
            }
        }
        catch (erro) {
            tratarErro(erro);
            return;
        }
    }

    const mensagem = montarMensagemWhatsAppAgendamento(
        agendamento,
        tipo
    );

    const url = `https://wa.me/${telefone}?text=${encodeURIComponent(mensagem)}`;

    window.open(
        url,
        "_blank",
        "noopener,noreferrer"
    );

    if (tipo === "confirmacao_pendente") {
        window.setTimeout(() => {
            carregarAgendaVisualDia({
                forcar: true,
            });
        }, 150);
    }
}


function traduzirStatusAssinaturaAdmin(status) {
    const mapa = {
        trial: "Teste gratuito",
        checkout_criado: "Checkout criado",
        checkout_concluido: "Checkout concluído",
        active: "Ativa",
        trialing: "Teste ativo",
        past_due: "Pagamento atrasado",
        unpaid: "Não pago",
        canceled: "Cancelada",
        mercado_pago_aprovado: "Ativa via pagamento online",
        mercado_pago_pendente: "Pagamento pendente",
    };

    return mapa[status] || status || "Não definida";
}


function traduzirStatusPagamento(status) {
    const mapa = {
        em_dia: "Em dia",
        pendente: "Pendente",
        vencido: "Vencido",
        cancelado: "Cancelado",
        teste: "Teste gratuito",
    };

    return mapa[status] || status || "Não definido";
}


function assinaturaAdminEstaAtiva(config) {
    const statusPagamento = String(
        config?.status_pagamento || ""
    )
        .trim()
        .toLowerCase();

    const statusAssinatura = String(
        config?.status_assinatura || ""
    )
        .trim()
        .toLowerCase();

    const gatewayPagamento = String(
        config?.gateway_pagamento || ""
    )
        .trim()
        .toLowerCase();

    const planoCodigo = String(
        config?.plano_codigo || ""
    )
        .trim()
        .toLowerCase();

    if (config?.assinatura_ativa === true) {
        return true;
    }

    if (statusPagamento === "em_dia") {
        return true;
    }

    if (
        [
            "active",
            "checkout_concluido",
            "mercado_pago_aprovado",
        ].includes(statusAssinatura)
    ) {
        return true;
    }

    if (
        gatewayPagamento
        && planoCodigo
        && statusPagamento !== "teste"
        && statusPagamento !== "trial"
        && statusPagamento !== "pendente"
        && statusPagamento !== "vencido"
        && statusPagamento !== "cancelado"
    ) {
        return true;
    }

    return false;
}

function renderizarCardTrialAdmin(config = {}) {
  const card = document.getElementById("card-trial-admin");
  const titulo = document.getElementById("trial-admin-titulo");
  const descricao = document.getElementById("trial-admin-descricao");
  const dias = document.getElementById("trial-admin-dias");
  const agendamentos = document.getElementById("trial-admin-agendamentos");

  if (!card || !titulo || !descricao || !dias || !agendamentos) {
    return;
  }

  const statusAssinatura = String(config.status_assinatura || "").toLowerCase();

  const statusPagamento = String(config.status_pagamento || "").toLowerCase();

  const trialAtivo =
    statusAssinatura === "trial" || statusPagamento === "trial";

  const trialExpirado = Boolean(config.trial_expirado);
  const acessoLiberado = Boolean(config.acesso_liberado);

  const assinaturaAtiva =
    assinaturaAdminEstaAtiva(config);

  const deveMostrarTrial =
    trialAtivo
    && !trialExpirado
    && acessoLiberado
    && !assinaturaAtiva;

  if (!deveMostrarTrial) {
    card.style.display = "none";
    return;
  }

  card.style.display = "grid";

  const diasRestantes = Number(config.trial_dias_restantes || 0);
  const agendamentosRestantes = Number(
    config.trial_agendamentos_restantes || 0,
  );

  dias.textContent = diasRestantes;
  agendamentos.textContent = agendamentosRestantes;

  card.classList.remove("trial-admin-card-alerta", "trial-admin-card-expirado");

  if (trialExpirado || !acessoLiberado) {
    card.classList.add("trial-admin-card-expirado");

    titulo.textContent = "Teste grátis encerrado";

    descricao.textContent =
      "Seu período gratuito terminou. Ative uma assinatura para continuar recebendo agendamentos.";

    dias.textContent = "0";
    agendamentos.textContent = "0";

    return;
  }

  if (diasRestantes <= 2 || agendamentosRestantes <= 5) {
    card.classList.add("trial-admin-card-alerta");

    titulo.textContent = "Seu teste grátis está quase acabando";

    descricao.textContent =
      `Restam ${diasRestantes} dia(s) ou ${agendamentosRestantes} agendamento(s). ` +
      "Quando um dos limites acabar, será necessário ativar uma assinatura.";

    return;
  }

  titulo.textContent = "Teste grátis ativo";

  descricao.textContent =
    `Você ainda tem ${diasRestantes} dia(s) ou ${agendamentosRestantes} ` +
    "agendamento(s) disponíveis no teste grátis.";
}


function renderizarAssinaturaAdmin(config) {
    renderizarCardTrialAdmin(config);
    const card = document.getElementById("card-assinatura-admin");
    const planos = document.getElementById("planos-assinatura-admin");

    if (!card) {
        return;
    }

    const ativa = assinaturaAdminEstaAtiva(config);

    const trialDiasRestantes = Number(
        config?.trial_dias_restantes ?? 0
    );

    const trialLimiteAgendamentos = Number(
        config?.trial_limite_agendamentos ?? 0
    );

    const trialTotalAgendamentos = Number(
        config?.trial_total_agendamentos ?? 0
    );

    const trialAgendamentosRestantes = Number(
        config?.trial_agendamentos_restantes ?? 0
    );

    const trialExpirado = Boolean(
        config?.trial_expirado
    );

    if (ativa) {
        document.body.classList.add("assinatura-ativa-admin");

        if (planos) {
            planos.style.display = "none";
        }

    } else {
        document.body.classList.remove("assinatura-ativa-admin");

        if (planos) {
            planos.style.display = "grid";
        }
    }

    let titulo = "Teste grátis ativo";
    let descricao =
      "Você pode usar o sistema gratuitamente por 7 dias ou até 30 agendamentos. Depois disso, será necessário ativar uma assinatura para continuar recebendo novos agendamentos.";

    if (ativa) {
      titulo = "Sua assinatura está ativa";
      descricao =
        "Seu acesso está liberado. Os banners de assinatura não serão exibidos enquanto o pagamento estiver em dia.";
    } else if (trialExpirado) {
      titulo = "Seu teste gratuito terminou";

      if (config?.trial_expirado_por_agendamentos) {
        descricao =
          "O limite de 30 agendamentos gratuitos foi atingido. Para continuar recebendo novos agendamentos, escolha um plano.";
      } else {
        descricao =
          "O período gratuito de 7 dias terminou. Para continuar recebendo novos agendamentos, escolha um plano.";
      }
    } else {
      titulo = "Você está no teste gratuito";
      descricao = `Restam ${trialDiasRestantes} dia(s) ou ${trialAgendamentosRestantes} agendamento(s) grátis.`;
    }

    card.innerHTML = `
        <h3>${titulo}</h3>

        <p>${descricao}</p>

        <div class="assinatura-admin-meta">
            <span>Status: ${traduzirStatusAssinaturaAdmin(config?.status_assinatura)}</span>
            <span>Pagamento: ${traduzirStatusPagamento(config?.status_pagamento)}</span>
            <span>Plano: ${config?.plano_codigo || config?.plano_nome || "Não definido"}</span>
            <span>Gateway: ${config?.gateway_pagamento || "Não definido"}</span>
            <span>Vencimento: ${formatarDataBR(config?.vencimento_plano)}</span>
        </div>

        ${
            !ativa
                ? `
                    <div class="trial-admin-box">
                        <div>
                            <span>Dias restantes</span>
                            <strong>${trialDiasRestantes}</strong>
                        </div>

                        <div>
                            <span>Agendamentos usados</span>
                            <strong>${trialTotalAgendamentos}/${trialLimiteAgendamentos}</strong>
                        </div>

                        <div>
                            <span>Agendamentos restantes</span>
                            <strong>${trialAgendamentosRestantes}</strong>
                        </div>
                    </div>
                `
                : ""
        }
    `;
}


async function carregarAssinaturaAdmin() {
    const card = document.getElementById("card-assinatura-admin");

    if (!tenantSlugLogado) {
        if (card) {
            card.innerHTML = `
                <h3>Empresa não identificada</h3>
                <p>Faça login novamente para carregar os dados da assinatura.</p>
            `;
        }

        return;
    }

    if (card) {
        card.innerHTML = "Carregando informações da assinatura...";
    }

    try {
        const config = await apiRequest(
            `/api/${tenantSlugLogado}/configuracoes`,
            {
                auth: true,
            }
        );

        renderizarAssinaturaAdmin(config);
        exibirBannerFuncionalidadesAdmin(config);

    } catch (erro) {
        console.error("Erro ao carregar assinatura admin:", erro);

        if (card) {
            card.innerHTML = `
                <h3>Não foi possível carregar a assinatura</h3>
                <p>${montarMensagemErroComDiagnostico(
                  erro.message || "Erro ao buscar dados do plano.",
                  erro,
                ).replace(/\n/g, "<br>")}</p>
            `;
        }
    }
}


async function assinarPlanoAdmin(planoCodigo) {
    const seletorPeriodicidade = document.getElementById(
        "periodicidade-assinatura-admin"
    );

    const periodicidade = String(
        seletorPeriodicidade?.value || "mensal"
    ).trim().toLowerCase();

    const confirmar = window.confirm(
        `Deseja assinar o plano ${planoCodigo.toUpperCase()} com ciclo ${periodicidade.toUpperCase()}?`
    );

    if (!confirmar) {
        return;
    }

    if (!tenantSlugLogado) {
        exibirMensagemAdmin("Tenant não identificado. Faça login novamente.");
        return;
    }

    const token = obterToken();

    if (!token) {
        exibirMensagemAdmin("Sessão expirada. Faça login novamente.");
        fazerLogout();
        return;
    }

    try {
        const respostaHttp = await fetch(
            `${API_BASE_URL}/api/${tenantSlugLogado}/admin/assinaturas/stripe/checkout`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${token}`,
                },
                body: JSON.stringify({
                    barbearia_id: 0,
                    plano_codigo: planoCodigo,
                    periodicidade,
                }),
            }
        );

        const dados = await respostaHttp.json();

        if (!respostaHttp.ok) {
            throw new Error(
                dados.detail
                || "Não foi possível gerar o checkout."
            );
        }

        console.log(
            "Resposta pagamento seguro:",
            dados
        );

        if (!dados.checkout_url) {
            exibirMensagemAdmin("Pagamento iniciado, mas não foi possível abrir a página de pagamento.");
            return;
        }

        window.location.href = dados.checkout_url;

    } catch (erro) {
        console.error("Erro no checkout admin:", erro);

       exibirMensagemAdmin(
         montarMensagemErroComDiagnostico(
           erro.message || "Erro ao carregar dados.",
           erro,
         ),
       );
    }
}


async function assinarPlanoMercadoPagoAdmin(planoCodigo) {
    if (!adminProntoParaRequisicao()) {
        return;
    }

    const seletorPeriodicidade = document.getElementById(
        "periodicidade-assinatura-admin"
    );

    const periodicidade = String(
        seletorPeriodicidade?.value || "mensal"
    ).trim().toLowerCase();

    const confirmar = window.confirm(
        `Deseja assinar o plano ${planoCodigo.toUpperCase()} com ciclo ${periodicidade.toUpperCase()} por pagamento online?`
    );

    if (!confirmar) {
        return;
    }

    try {
        const token = localStorage.getItem("gesto_token");

        const resposta = await fetch(
            `${API_BASE_URL}/api/${tenantSlugLogado}/admin/assinaturas/mercado-pago/checkout`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${token}`,
                },
                body: JSON.stringify({
                    plano_codigo: planoCodigo,
                    periodicidade,
                }),
            }
        );

        const dados = await resposta.json();

        if (!resposta.ok) {
            throw new Error(
                dados.detail
                || "Não foi possível iniciar o pagamento online."
            );
        }

        if (!dados.checkout_url) {
            throw new Error(
                "Pagamento iniciado, mas não foi possível abrir a página de pagamento."
            );
        }

        window.location.href = dados.checkout_url;

    } catch (erro) {
        exibirMensagemAdmin(
          montarMensagemErroComDiagnostico(
            erro.message || "Erro ao carregar dados.",
            erro,
          ),
        );
    }
}


function tratarRetornoCadastroAdmin() {
  const parametros = new URLSearchParams(window.location.search);

  const cadastroStatus = parametros.get("cadastro");
  const pagamentoStatus = parametros.get("pagamento");

  if (cadastroStatus === "sucesso") {
    exibirMensagemAdmin(
      "Conta criada com sucesso. Seu teste grátis de 7 dias ou 30 agendamentos já começou. Configure seus serviços, profissionais e horários para começar a receber agendamentos.",
    );
  }

  if (pagamentoStatus === "pendente") {
    exibirMensagemAdmin(
      "Sua conta foi criada, mas o pagamento ainda não foi concluído. Você pode continuar usando o teste grátis por 7 dias ou até 30 agendamentos.",
    );
  }

  if (!cadastroStatus && !pagamentoStatus) {
    return;
  }

  const urlLimpa = `${window.location.origin}${window.location.pathname}?tenant=${tenantSlugLogado}`;

  window.history.replaceState({}, document.title, urlLimpa);
}


async function tratarRetornoPagamentoAdmin() {
    const parametros = new URLSearchParams(
        window.location.search
    );

    const statusStripe = parametros.get("stripe");

    if (!statusStripe) {
        return;
    }

    localStorage.setItem(
        "gesto_admin_secao_ativa",
        "secao-admin-assinatura"
    );

    if (statusStripe === "sucesso") {
        exibirMensagemAdmin(
            "Pagamento recebido. Sua assinatura será atualizada automaticamente."
        );
    }

    if (statusStripe === "cancelado") {
        exibirMensagemAdmin(
            "Checkout cancelado. Nenhuma alteração foi feita."
        );
    }

    await carregarAssinaturaAdmin();
    await atualizarResumoAdminAposMudanca();
    iniciarMonitorNovosAgendamentos();

    const urlLimpa =
        `${window.location.origin}${window.location.pathname}?tenant=${tenantSlugLogado}`;

    window.history.replaceState(
        {},
        document.title,
        urlLimpa
    );
}


window.assinarPlanoAdmin = assinarPlanoAdmin;

const BANNER_FUNCIONALIDADES_ADMIN_KEY =
    "gesto_banner_funcionalidades_admin_dispensado";


    function exibirBannerFuncionalidadesAdmin(config = null) {
        const banner = document.getElementById(
            "banner-funcionalidades-admin"
        );

        if (!banner) {
            return;
        }

        if (
            config
            && assinaturaAdminEstaAtiva(config)
        ) {
            banner.classList.remove("visivel");
            return;
        }

        const dispensado = localStorage.getItem(
            BANNER_FUNCIONALIDADES_ADMIN_KEY
        );

        if (dispensado === "true") {
            banner.classList.remove("visivel");
            return;
        }

        banner.classList.add("visivel");
    }


function dispensarBannerFuncionalidadesAdmin() {
    localStorage.setItem(
        BANNER_FUNCIONALIDADES_ADMIN_KEY,
        "true"
    );

    const banner = document.getElementById(
        "banner-funcionalidades-admin"
    );

    if (banner) {
        banner.classList.remove("visivel");
    }
}


window.dispensarBannerFuncionalidadesAdmin =
    dispensarBannerFuncionalidadesAdmin;


function formatarMoeda(valor) {
    return Number(valor || 0).toLocaleString(
        "pt-BR",
        {
            style: "currency",
            currency: "BRL"
        }
    );
}


function formatarDataBR(dataISO) {
    if (!dataISO) {
        return "-";
    }

    const partes = String(dataISO).split("-");

    if (partes.length !== 3) {
        return dataISO;
    }

    return `${partes[2]}/${partes[1]}/${partes[0]}`;
}

function formatarDataHoraBR(dataHoraISO) {
    if (!dataHoraISO) {
        return "-";
    }

    const data = new Date(dataHoraISO);

    if (Number.isNaN(data.getTime())) {
        return dataHoraISO;
    }

    return data.toLocaleString("pt-BR");
}


function normalizarTelefoneCliente(telefone) {
    return String(telefone || "").replace(/\D/g, "");
}


function valorCampo(id, padrao = "") {
    const elemento = document.getElementById(id);

    if (!elemento) {
        return padrao;
    }

    return elemento.value?.trim?.() ?? padrao;
}

function traduzirStatusAgendamento(status) {
    const mapa = {
        confirmado: "Confirmado",
        concluido: "Concluído",
        cancelado: "Cancelado",
        faltou: "Faltou",
    };

    return mapa[status] || "Confirmado";
}


function classeStatusAgendamento(status) {
    const mapa = {
        confirmado: "status-confirmado",
        concluido: "status-concluido",
        cancelado: "status-cancelado",
        faltou: "status-faltou",
    };

    return mapa[status] || "status-confirmado";
}


function marcarCheckbox(id, valor) {
    const elemento = document.getElementById(id);

    if (elemento) {
        elemento.checked = Boolean(valor);
    }
}


function checkboxMarcado(id) {
    const elemento = document.getElementById(id);

    return Boolean(elemento && elemento.checked);
}


function exibirMensagemPainel(mensagem, tipo = "sucesso") {
    const area = document.getElementById("mensagem-painel");

    if (!area) {
        return;
    }

    area.textContent = mensagem;
    area.style.display = "block";

    if (tipo === "erro") {
        area.style.color = "var(--cor-perigo)";
        area.style.background = "rgba(239, 68, 68, 0.12)";
    } else {
        area.style.color = "var(--cor-sucesso)";
        area.style.background = "rgba(16, 185, 129, 0.12)";
    }

    setTimeout(() => {
        area.style.display = "none";
    }, 3500);
}


function atualizarPreviewMarca() {
    const nome = valorCampo("nome-publico", "Nome da empresa");
    const endereco = valorCampo("endereco", "Endereço ainda não informado.");
    const logoUrl = valorCampo("logo-url", "");

    const previewNome = document.getElementById("preview-nome-publico");
    const previewEndereco = document.getElementById("preview-endereco");
    const previewLogoBox = document.getElementById("preview-logo-box");

    if (previewNome) {
        previewNome.textContent = nome || "Nome da empresa";
    }

    if (previewEndereco) {
        previewEndereco.textContent = endereco || "Endereço ainda não informado.";
    }

    if (previewLogoBox) {
        if (logoUrl) {
            previewLogoBox.innerHTML = `
                <img
                    src="${logoUrl}"
                    alt="Logo da empresa"
                    onerror="this.parentElement.textContent='Logo inválida';"
                >
            `;
        } else {
            previewLogoBox.textContent = "Logo";
        }
    }
}


async function uploadImagemMarca(
    campoArquivoId,
    campoUrlId,
    tipo
) {
    const inputArquivo = document
        .getElementById(campoArquivoId);

    const campoUrl = document
        .getElementById(campoUrlId);

    const arquivo = inputArquivo
        ?.files
        ?.[0];

    if (!arquivo) {
        return;
    }

    if (!arquivo.type.startsWith("image/")) {
        exibirMensagemAdmin("Selecione um arquivo de imagem.");
        inputArquivo.value = "";
        return;
    }

    const tamanhoMaximo = 5 * 1024 * 1024;

    if (arquivo.size > tamanhoMaximo) {
        exibirMensagemAdmin("A imagem deve ter no máximo 5MB.");
        inputArquivo.value = "";
        return;
    }

    const formData = new FormData();

    formData.append("arquivo", arquivo);
    formData.append("tipo", tipo);

    try {
        const resposta = await fetch(
            `${API_BASE_URL}/api/${tenantSlugLogado}/admin/uploads/branding`,
            {
                method: "POST",
                headers: {
                    Authorization: `Bearer ${obterToken()}`
                },
                body: formData,
            }
        );

        const dados = await resposta.json();

        if (!resposta.ok) {
            throw new Error(
                dados.detail
                || "Não foi possível enviar a imagem."
            );
        }

        campoUrl.value = dados.url;

        await salvarConfiguracao({
            silencioso: true,
        });

        atualizarPreviewMarca();

        exibirMensagemPainel(
            "Imagem enviada e configuração salva com sucesso."
        );

    } catch (erro) {
        console.error(erro);
        exibirMensagemAdmin(
          montarMensagemErroComDiagnostico(
            erro.message || "Erro ao carregar dados.",
            erro,
          ),
        );

    } finally {
        inputArquivo.value = "";
    }
}


function atualizarLinkPublico() {
    const link = document.getElementById("link-pagina-publica");

    if (!link || !tenantSlugLogado) {
        return;
    }

    link.href = `./agendamento.html?tenant=${tenantSlugLogado}`;
}

function adminProntoParaRequisicao() {
    return Boolean(tenantSlugLogado && tenantSlugLogado.trim());
}


/* =========================================================
   TRATAMENTO CENTRALIZADO DE ERROS
========================================================= */

function tratarErro(erro) {
  console.error(erro);

  if (erro.status === 401) {
    exibirMensagemAdmin(
      montarMensagemErroComDiagnostico(
        "Sua sessão expirou ou é inválida. Faça login novamente.",
        erro,
      ),
      "erro",
    );

    if (existeSessaoLocal()) {
      fazerLogout();
      return;
    }

    const telaLogin = document.getElementById("tela-login");
    const painelPrincipal = document.getElementById("painel-principal");

    if (telaLogin) {
      telaLogin.style.display = "flex";
    }

    if (painelPrincipal) {
      painelPrincipal.style.display = "none";
    }

    return;
  }

  if (erro.status === 403) {
    exibirMensagemAdmin(
      montarMensagemErroComDiagnostico(
        "Você não possui permissão para executar esta ação.",
        erro,
      ),
      "erro",
    );

    return;
  }

  exibirMensagemAdmin(
    montarMensagemErroComDiagnostico(
      erro.message || "Erro ao carregar dados.",
      erro,
    ),
    "erro",
  );
}


/* =========================================================
   LOGIN E INICIALIZAÇÃO
========================================================= */

function decodificarTokenAdmin(token) {
  if (!token || typeof token !== "string") {
    return null;
  }

  try {
    const partes = token.split(".");

    if (partes.length < 2) {
      return null;
    }

    const payloadBase64 = partes[1].replace(/-/g, "+").replace(/_/g, "/");

    const payloadJson = decodeURIComponent(
      atob(payloadBase64)
        .split("")
        .map((caractere) => {
          return "%" + ("00" + caractere.charCodeAt(0).toString(16)).slice(-2);
        })
        .join(""),
    );

    return JSON.parse(payloadJson);
  } catch (erro) {
    console.warn("Não foi possível decodificar token do Admin.", erro);
    return null;
  }
}

function obterTenantDoTokenAdmin() {
  const token = localStorage.getItem("gesto_token");
  const payload = decodificarTokenAdmin(token);

  return (
    payload?.sub ||
    payload?.tenant_slug ||
    payload?.barbearia_slug ||
    payload?.tenant ||
    payload?.slug ||
    ""
  );
}

function obterTenantDaUrlAdmin() {
  const parametros = new URLSearchParams(window.location.search);

  return parametros.get("tenant") || "";
}


function atualizarUrlTenantAdmin() {
  if (!tenantSlugLogado) {
    return;
  }

  const parametros = new URLSearchParams(window.location.search);
  const tenantUrl = parametros.get("tenant");

  if (tenantUrl === tenantSlugLogado) {
    return;
  }

  const novaUrl =
    `${window.location.origin}${window.location.pathname}` +
    `?tenant=${encodeURIComponent(tenantSlugLogado)}`;

  window.history.replaceState({}, document.title, novaUrl);
}


function sincronizarTenantAdminComToken() {
  const tenantToken = obterTenantDoTokenAdmin();
  const tenantUrl = obterTenantDaUrlAdmin();

  if (!tenantToken) {
    return "";
  }

  localStorage.setItem("gesto_tenant", tenantToken);

  if (tenantUrl !== tenantToken) {
    const novaUrl =
      `${window.location.origin}${window.location.pathname}` +
      `?tenant=${encodeURIComponent(tenantToken)}`;

    window.history.replaceState({}, document.title, novaUrl);
  }

  return tenantToken;
}


function alternarVisibilidadeSenhaLogin() {
    const input = document.getElementById(
        "login-senha"
    );

    const botao = document.getElementById(
        "btn-toggle-login-senha"
    );

    if (!input || !botao) {
        return;
    }

    const senhaVisivel = (
        input.type === "text"
    );

    input.type = (
        senhaVisivel
            ? "password"
            : "text"
    );

    botao.textContent = (
        senhaVisivel
            ? "Mostrar"
            : "Ocultar"
    );

    botao.setAttribute(
        "aria-label",
        senhaVisivel
            ? "Mostrar senha"
            : "Ocultar senha"
    );

    botao.setAttribute(
        "aria-pressed",
        String(
            !senhaVisivel
        )
    );

    input.focus();
}


async function realizarLogin(event) {
    event.preventDefault();

    const email = document
        .getElementById("login-email")
        .value
        .trim();

    const senha = document
        .getElementById("login-senha")
        .value;

    const botao = document.getElementById("btn-submit-login");
    const mensagem = document.getElementById("msg-erro-login");

    botao.disabled = true;
    botao.innerText = "Entrando...";
    mensagem.style.display = "none";

    try {
        await autenticar(email, senha);

        limparCachesAdminEmMemoria();

        tenantSlugLogado = sincronizarTenantAdminComToken();

        if (tenantSlugLogado) {
          localStorage.setItem("gesto_tenant", tenantSlugLogado);
          atualizarUrlTenantAdmin();
        }

        iniciarPainel();

    } catch (erro) {
        console.error(erro);

        mensagem.innerText = montarMensagemErroComDiagnostico(
          erro.message || "Erro ao fazer login.",
          erro,
        );
        mensagem.style.display = "block";

    } finally {
        botao.disabled = false;
        botao.innerText = "Entrar no Sistema";
    }
}

function alternarMenuAdmin(evento = null) {
    /*
     * O botao principal de menu usa a sidebar retratil.
     *
     * stopPropagation evita que o mesmo clique que abre
     * a sidebar chegue ao listener global e a feche
     * imediatamente.
     */

    if (evento) {
        evento.preventDefault();
        evento.stopPropagation();
    }

    document.body.classList.remove(
        "admin-menu-aberto"
    );

    const sidebar =
        document.querySelector(
            ".admin-sidebar"
        );

    if (!sidebar) {
        return;
    }

    const sidebarEstaFechada =
        document.body.classList.contains(
            "admin-sidebar-retraida"
        );

    if (sidebarEstaFechada) {
        if (
            typeof window.abrirSidebarAdmin
            === "function"
        ) {
            window.abrirSidebarAdmin();
            return;
        }

        const botaoAbrir =
            document.querySelector(
                ".btn-abrir-sidebar-admin"
            );

        if (botaoAbrir) {
            botaoAbrir.click();
            return;
        }

        document.body.classList.remove(
            "admin-sidebar-retraida"
        );

        return;
    }

    if (
        typeof window.fecharSidebarAdmin
        === "function"
    ) {
        window.fecharSidebarAdmin();
        return;
    }

    const botaoFechar =
        sidebar.querySelector(
            ".btn-fechar-sidebar-admin"
        );

    if (botaoFechar) {
        botaoFechar.click();
        return;
    }

    document.body.classList.add(
        "admin-sidebar-retraida"
    );
}








async function carregarContextoUsuarioAdmin() {
  const token = obterToken();

  if (!token) {
    contextoUsuarioAdmin = null;
    console.warn("Token ausente. Contexto do usuario admin nao foi carregado.");
    return null;
  }

  try {
    const resposta = await fetch(`${API_BASE_URL}/api/auth/me`, {
      method: "GET",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (!resposta.ok) {
      throw new Error(`Falha ao carregar contexto do usuario: ${resposta.status}`);
    }

    const contexto = await resposta.json();

    contextoUsuarioAdmin = contexto;

    const papel = obterPapelUsuarioAdmin();
    const permissoes = obterPermissoesUsuarioAdmin();

    console.info("Contexto do usuario admin carregado.", {
      papel,
      permissoes,
      tenant: contexto?.tenant?.slug || tenantSlugLogado
    });

    atualizarIndicadorPerfilAdmin();
    aplicarPermissoesInterfaceAdmin();
    atualizarRotuloAgendaPorPerfilAdmin();
    aplicarVisibilidadeFinanceiraOperacionalAdmin();
    aplicarDashboardLimpoPorPerfilAdmin();

    setTimeout(() => {
      if (usuarioAdminEhPrestador()) {
        renderizarResumoProducaoPrestadorAdmin(agendamentosAdminCache || []);
      }
    }, 700);

    return contexto;
  } catch (erro) {
    contextoUsuarioAdmin = null;
    console.warn("Nao foi possivel carregar contexto do usuario admin.", erro);
    return null;
  }
}

function obterPapelUsuarioAdmin() {
  return (
    contextoUsuarioAdmin?.usuario?.papel
    || "gestor"
  );
}

function obterPermissoesUsuarioAdmin() {
  const permissoes = contextoUsuarioAdmin?.usuario?.permissoes;

  if (Array.isArray(permissoes)) {
    return permissoes;
  }

  return [];
}

function usuarioAdminTemPermissao(permissao) {
  const permissoes = obterPermissoesUsuarioAdmin();

  return (
    permissoes.includes("*")
    || permissoes.includes(permissao)
  );
}


const PERMISSOES_SECAO_ADMIN = {
  "secao-dashboard": [
    "ver_dashboard",
    "ver_dashboard_operacional",
    "ver_resumo"
  ],
  "secao-agenda": [
    "gerenciar_agenda",
    "ver_agenda",
    "ver_agenda_geral",
    "ver_agenda_propria"
  ],
  "secao-bloqueios-agenda": [
    "gerenciar_bloqueios",
    "gerenciar_agenda"
  ],
  "secao-clientes-crm": [
    "gerenciar_clientes",
    "ver_clientes"
  ],
  "secao-configuracoes": [
    "gerenciar_configuracoes",
    "editar_configuracoes"
  ],
  "secao-admin-assinatura": [
    "gerenciar_assinatura",
    "ver_assinatura",
    "gerenciar_plano"
  ],
  "secao-servicos": [
    "gerenciar_servicos"
  ],
  "secao-profissionais": [
    "gerenciar_equipe",
    "gerenciar_profissionais"
  ],
  "secao-equipe": [
    "gerenciar_equipe",
    "gerenciar_profissionais"
  ]
};

function usuarioPodeAcessarSecaoAdmin(secaoId) {
  if (!secaoId) {
    return true;
  }

  if (!contextoUsuarioAdmin) {
    return true;
  }

  if (secaoId === "secao-estoque") {
    return usuarioAdminEhGestor() || usuarioAdminEhRecepcao();
  }

  const permissoes = obterPermissoesUsuarioAdmin();

  if (permissoes.includes("*")) {
    return true;
  }

  const permissoesDaSecao = PERMISSOES_SECAO_ADMIN[secaoId];

  if (!Array.isArray(permissoesDaSecao) || !permissoesDaSecao.length) {
    return true;
  }

  return permissoesDaSecao.some((permissao) =>
    usuarioAdminTemPermissao(permissao)
  );
}

function obterPrimeiraSecaoPermitidaAdmin() {
  const botoes = Array.from(document.querySelectorAll(".admin-tab"));

  const botaoPermitido = botoes.find((botao) =>
    usuarioPodeAcessarSecaoAdmin(botao.dataset.secao)
  );

  return botaoPermitido?.dataset?.secao || "secao-dashboard";
}

function aplicarPermissoesInterfaceAdmin() {
  const botoes = document.querySelectorAll(".admin-tab");

  botoes.forEach((botao) => {
    const secaoId = botao.dataset.secao;
    const permitido = usuarioPodeAcessarSecaoAdmin(secaoId);

    botao.hidden = !permitido;
    botao.setAttribute("aria-hidden", String(!permitido));
    botao.disabled = !permitido;
  });

  const secaoAtual = document.querySelector(".secao-admin.ativa")?.id;

  if (secaoAtual && !usuarioPodeAcessarSecaoAdmin(secaoAtual)) {
    mostrarSecaoAdmin(obterPrimeiraSecaoPermitidaAdmin());
  }

  const botaoEstoque = Array.from(
    document.querySelectorAll(".admin-tab")
  ).find(
    (botao) =>
      botao.dataset.secao === "secao-estoque"
  );

  if (botaoEstoque) {
    const estoquePermitido =
      usuarioPodeAcessarSecaoAdmin(
        "secao-estoque"
      );

    botaoEstoque.hidden = !estoquePermitido;
    botaoEstoque.disabled = !estoquePermitido;
    botaoEstoque.setAttribute(
      "aria-hidden",
      String(!estoquePermitido)
    );
  }

  aplicarVisibilidadeBlocosFinanceirosDinamicosAdmin();
}

function avisarPermissaoNegadaAdmin(secaoId) {
  const mensagem = "Seu perfil operacional nao tem permissao para acessar esta area.";

  console.warn("Acesso negado por permissao operacional.", {
    secao: secaoId,
    papel: obterPapelUsuarioAdmin(),
    permissoes: obterPermissoesUsuarioAdmin()
  });

  if (typeof mostrarToast === "function") {
    mostrarToast(mensagem, "erro");
    return;
  }

  if (typeof exibirToast === "function") {
    exibirToast(mensagem, "erro");
    return;
  }

  alert(mensagem);
}







function usuarioAdminEhPrestador() {
  return obterPapelUsuarioAdmin() === "prestador";
}

function normalizarNomeProfissionalAdmin(valor) {
  return String(valor || "")
    .trim()
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");
}

function obterProfissionalVinculadoUsuarioAdmin() {
  return (
    contextoUsuarioAdmin?.usuario?.profissional_nome
    || contextoUsuarioAdmin?.usuario?.nome_profissional
    || contextoUsuarioAdmin?.usuario?.profissional
    || contextoUsuarioAdmin?.usuario?.profissionalNome
    || window.__profissionalOperacionalTeste
    || ""
  );
}

function filtrarAgendamentosPorPerfilOperacionalAdmin(agendamentos) {
  const lista = Array.isArray(agendamentos) ? agendamentos : [];

  if (!usuarioAdminEhPrestador()) {
    return lista;
  }

  const profissionalVinculado = normalizarNomeProfissionalAdmin(
    obterProfissionalVinculadoUsuarioAdmin()
  );

  if (!profissionalVinculado) {
    console.warn(
      "Prestador sem profissional vinculado. Agenda propria retornara vazia.",
      {
        contexto: contextoUsuarioAdmin
      }
    );

    return [];
  }

  return lista.filter((agendamento) =>
    normalizarNomeProfissionalAdmin(agendamento?.profissional)
      === profissionalVinculado
  );
}

function atualizarRotuloAgendaPorPerfilAdmin() {
  const tituloAgenda = document.querySelector("#secao-agenda h3");

  if (!tituloAgenda) {
    return;
  }

  if (usuarioAdminEhPrestador()) {
    tituloAgenda.textContent = "Minha agenda";
    return;
  }

  tituloAgenda.textContent = "Agenda e faturamento";
}


async function carregarCatalogoPerfisOperacionaisAdmin() {
  const token = obterToken();

  if (!token) {
    catalogoPerfisOperacionaisAdmin = [];
    console.warn("Token ausente. Catalogo de perfis operacionais nao foi carregado.");
    return [];
  }

  try {
    const resposta = await fetch(`${API_BASE_URL}/api/auth/perfis-operacionais`, {
      method: "GET",
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (!resposta.ok) {
      throw new Error(`Falha ao carregar catalogo de perfis operacionais: ${resposta.status}`);
    }

    const dados = await resposta.json();
    const perfis = Array.isArray(dados?.perfis) ? dados.perfis : [];

    catalogoPerfisOperacionaisAdmin = perfis;

    console.info("Catalogo de perfis operacionais carregado.", {
      total: perfis.length,
      perfis: perfis.map((perfil) => perfil.codigo)
    });

    return perfis;
  } catch (erro) {
    catalogoPerfisOperacionaisAdmin = [];
    console.warn("Nao foi possivel carregar catalogo de perfis operacionais.", erro);
    return [];
  }
}

function obterCatalogoPerfisOperacionaisAdmin() {
  return Array.isArray(catalogoPerfisOperacionaisAdmin)
    ? catalogoPerfisOperacionaisAdmin
    : [];
}

function obterPerfilOperacionalPorCodigoAdmin(codigo) {
  const codigoNormalizado = String(codigo || "").trim().toLowerCase();

  return obterCatalogoPerfisOperacionaisAdmin().find(
    (perfil) => perfil.codigo === codigoNormalizado
  ) || null;
}

function traduzirPapelUsuarioAdmin(papel) {
  const papelNormalizado = String(papel || "gestor").trim().toLowerCase();

  const nomes = {
    gestor: "Gestor",
    recepcao: "Recep\u00e7\u00e3o",
    prestador: "Prestador"
  };

  return nomes[papelNormalizado] || "Gestor";
}

function obterResumoPermissoesUsuarioAdmin() {
  const permissoes = obterPermissoesUsuarioAdmin();

  if (permissoes.includes("*")) {
    return "Acesso total";
  }

  if (!permissoes.length) {
    return "Permiss\u00f5es padr\u00e3o";
  }

  return `${permissoes.length} permiss\u00f5es`;
}

function atualizarIndicadorPerfilAdmin() {
  const indicador = document.getElementById("admin-perfil-operacional");

  if (!indicador) {
    return;
  }

  const papel = traduzirPapelUsuarioAdmin(obterPapelUsuarioAdmin());
  const resumo = obterResumoPermissoesUsuarioAdmin();

  indicador.textContent = `Perfil: ${papel} \u00b7 ${resumo}`;
}


function escaparHtmlSatisfacaoAdmin(valor) {
    return String(valor ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}


function renderizarDistribuicaoSatisfacaoAdmin(
    distribuicao,
    total
) {
    const container = document.getElementById(
        "satisfacao-admin-distribuicao"
    );

    if (!container) {
        return;
    }

    const linhas = [];

    for (let nota = 5; nota >= 1; nota -= 1) {
        const quantidade = Number(
            distribuicao?.[String(nota)] || 0
        );

        const percentual = total > 0
            ? Math.round(
                (quantidade / total) * 100
            )
            : 0;

        linhas.push(`
            <div class="satisfacao-admin-linha">
                <span class="satisfacao-admin-nota">
                    ${nota}
                </span>

                <div class="satisfacao-admin-barra">
                    <i style="width: ${percentual}%"></i>
                </div>

                <strong>
                    ${quantidade}
                </strong>
            </div>
        `);
    }

    container.innerHTML = linhas.join("");
}


function renderizarComentariosSatisfacaoAdmin(
    comentarios
) {
    const container = document.getElementById(
        "satisfacao-admin-comentarios"
    );

    if (!container) {
        return;
    }

    if (
        !Array.isArray(comentarios)
        || comentarios.length === 0
    ) {
        container.innerHTML = `
            <p class="satisfacao-admin-vazio">
                Nenhum coment\u00e1rio recebido ainda.
            </p>
        `;

        return;
    }

    container.innerHTML = comentarios
        .map((item) => {
            const nota = Number(
                item?.nota || 0
            );

            const comentario =
                escaparHtmlSatisfacaoAdmin(
                    item?.comentario || ""
                );

            return `
                <article class="satisfacao-admin-comentario">
                    <div>
                        <strong>${nota}/5</strong>

                        <span>
                            Atendimento #${Number(
                                item?.agendamento_id || 0
                            )}
                        </span>
                    </div>

                    <p>${comentario}</p>
                </article>
            `;
        })
        .join("");
}




let filtroRecuperacaoSatisfacaoAdmin = "pendentes";
let recuperacoesSatisfacaoAdminCache = [];


function obterCodigoFiltroRecuperacaoSatisfacaoAdmin(
    item
) {
    const status = String(
        item?.recuperacao?.status || ""
    ).trim().toLowerCase();

    if (status === "em_contato") {
        return "em-contato";
    }

    if (status === "recuperado") {
        return "recuperados";
    }

    if (status === "nao_recuperado") {
        return "nao-recuperados";
    }

    return "nao-iniciado";
}


function itemPassaFiltroRecuperacaoSatisfacaoAdmin(
    item,
    filtro
) {
    const codigo =
        obterCodigoFiltroRecuperacaoSatisfacaoAdmin(
            item
        );

    if (filtro === "todos") {
        return true;
    }

    if (filtro === "pendentes") {
        return (
            codigo === "nao-iniciado"
            || codigo === "em-contato"
        );
    }

    return codigo === filtro;
}



function obterContagensFiltrosRecuperacaoSatisfacaoAdmin(
    itens
) {
    const contagens = {
        pendentes: 0,
        "em-contato": 0,
        recuperados: 0,
        "nao-recuperados": 0,
        todos: 0,
    };

    const lista = Array.isArray(itens)
        ? itens
        : [];

    lista.forEach((item) => {
        const codigo =
            obterCodigoFiltroRecuperacaoSatisfacaoAdmin(
                item
            );

        contagens.todos += 1;

        if (
            codigo === "nao-iniciado"
            || codigo === "em-contato"
        ) {
            contagens.pendentes += 1;
        }

        if (codigo === "em-contato") {
            contagens["em-contato"] += 1;
        }

        if (codigo === "recuperados") {
            contagens.recuperados += 1;
        }

        if (codigo === "nao-recuperados") {
            contagens["nao-recuperados"] += 1;
        }
    });

    return contagens;
}


function atualizarContadoresFiltrosRecuperacaoSatisfacaoAdmin(
    itens
) {
    const contagens =
        obterContagensFiltrosRecuperacaoSatisfacaoAdmin(
            itens
        );

    const contadores = document.querySelectorAll(
        "[data-contador-recuperacao]"
    );

    contadores.forEach((contador) => {
        const filtro = String(
            contador.dataset.contadorRecuperacao || ""
        );

        contador.textContent = String(
            Number(
                contagens[filtro] || 0
            )
        );
    });
}


function atualizarEstadoFiltrosRecuperacaoSatisfacaoAdmin() {
    const botoes = document.querySelectorAll(
        "[data-filtro-recuperacao]"
    );

    botoes.forEach((botao) => {
        const filtro = String(
            botao.dataset.filtroRecuperacao || ""
        );

        const ativo = (
            filtro
            === filtroRecuperacaoSatisfacaoAdmin
        );

        botao.classList.toggle(
            "ativo",
            ativo
        );

        botao.setAttribute(
            "aria-pressed",
            ativo ? "true" : "false"
        );
    });
}


function selecionarFiltroRecuperacaoSatisfacaoAdmin(
    filtro
) {
    const filtrosValidos = new Set([
        "pendentes",
        "em-contato",
        "recuperados",
        "nao-recuperados",
        "todos",
    ]);

    const filtroNormalizado = String(
        filtro || ""
    ).trim();

    if (!filtrosValidos.has(filtroNormalizado)) {
        return;
    }

    filtroRecuperacaoSatisfacaoAdmin =
        filtroNormalizado;

    atualizarEstadoFiltrosRecuperacaoSatisfacaoAdmin();

    renderizarRecuperacoesSatisfacaoAdmin(
        recuperacoesSatisfacaoAdminCache,
        {
            preservarCache: true,
        }
    );
}


window.selecionarFiltroRecuperacaoSatisfacaoAdmin =
    selecionarFiltroRecuperacaoSatisfacaoAdmin;


function obterEstadoRecuperacaoSatisfacaoAdmin(
    item
) {
    const status = String(
        item?.recuperacao?.status || ""
    ).trim().toLowerCase();

    const estados = {
        em_contato: {
            codigo: "em-contato",
            rotulo: "Em contato",
        },
        recuperado: {
            codigo: "recuperado",
            rotulo: "Recuperado",
        },
        nao_recuperado: {
            codigo: "nao-recuperado",
            rotulo: "N\u00e3o recuperado",
        },
    };

    return (
        estados[status]
        || {
            codigo: "nao-iniciado",
            rotulo: "N\u00e3o iniciado",
        }
    );
}


function renderizarRecuperacoesSatisfacaoAdmin(
    recuperacoes,
    opcoes = {}
) {
    const container = document.getElementById(
        "satisfacao-admin-recuperacoes"
    );

    const total = document.getElementById(
        "satisfacao-admin-recuperacao-total"
    );

    if (!container) {
        return;
    }

    const itens = Array.isArray(recuperacoes)
        ? recuperacoes
        : [];

    if (!opcoes?.preservarCache) {
        recuperacoesSatisfacaoAdminCache = itens;
    }

    atualizarEstadoFiltrosRecuperacaoSatisfacaoAdmin();

    atualizarContadoresFiltrosRecuperacaoSatisfacaoAdmin(
        itens
    );

    const itensFiltrados = itens.filter(
        (item) =>
            itemPassaFiltroRecuperacaoSatisfacaoAdmin(
                item,
                filtroRecuperacaoSatisfacaoAdmin
            )
    );

    const pendentes = itens.filter((item) => {
        const status = String(
            item?.recuperacao?.status || ""
        ).trim().toLowerCase();

        return (
            status !== "recuperado"
            && status !== "nao_recuperado"
        );
    });

    if (total) {
        total.textContent = String(
            pendentes.length
        );

        total.title = (
            `${pendentes.length} recupera\u00e7\u00e3o`
            + (
                pendentes.length === 1
                    ? " pendente"
                    : " pendentes"
            )
        );
    }

    if (itensFiltrados.length === 0) {
        const mensagensVazias = {
            pendentes:
                "Nenhum cliente exige a\u00e7\u00e3o de recupera\u00e7\u00e3o agora.",
            "em-contato":
                "Nenhuma recupera\u00e7\u00e3o est\u00e1 em contato.",
            recuperados:
                "Nenhum caso foi marcado como recuperado.",
            "nao-recuperados":
                "Nenhum caso foi encerrado sem recupera\u00e7\u00e3o.",
            todos:
                "Nenhum caso de recupera\u00e7\u00e3o registrado.",
        };

        container.innerHTML = `
            <p class="satisfacao-admin-vazio">
                ${
                    mensagensVazias[
                        filtroRecuperacaoSatisfacaoAdmin
                    ]
                    || mensagensVazias.pendentes
                }
            </p>
        `;

        return;
    }

    container.innerHTML = itensFiltrados
        .map((item) => {
            const avaliacaoId = Number(
                item?.avaliacao_id || 0
            );

            const agendamentoId = Number(
                item?.agendamento_id || 0
            );

            const nota = Number(
                item?.nota || 0
            );

            const nome =
                escaparHtmlSatisfacaoAdmin(
                    item?.cliente_nome || "Cliente"
                );

            const comentario =
                escaparHtmlSatisfacaoAdmin(
                    item?.comentario
                    || "Sem coment\u00e1rio adicional."
                );

            const telefone = encodeURIComponent(
                String(
                    item?.telefone_cliente || ""
                )
            );

            const nomeCodificado = encodeURIComponent(
                String(
                    item?.cliente_nome || "Cliente"
                )
            );

            const estado =
                obterEstadoRecuperacaoSatisfacaoAdmin(
                    item
                );

            const retornoPosRecuperacao =
                item?.retorno_pos_recuperacao || null;

            let retornoHtml = "";

            if (retornoPosRecuperacao?.codigo) {
                const retornoCodigo = String(
                    retornoPosRecuperacao.codigo
                ).trim();

                const retornoRotulo =
                    escaparHtmlSatisfacaoAdmin(
                        retornoPosRecuperacao.rotulo
                        || "Aguardando retorno"
                    );

                retornoHtml = `
                    <span
                        class="satisfacao-recuperacao-retorno satisfacao-recuperacao-retorno-${retornoCodigo}"
                        title="Evento cronologico observado apos o inicio da recuperacao"
                    >
                        Pós-recuperação:
                        ${retornoRotulo}
                    </span>
                `;
            }

            let acoes = "";

            if (estado.codigo === "nao-iniciado") {
                acoes = `
                    <button
                        type="button"
                        id="btn-recuperacao-avaliacao-${avaliacaoId}"
                        class="satisfacao-admin-recuperacao-acao"
                        onclick="abrirRecuperacaoAvaliacaoAdmin(
                            '${telefone}',
                            '${nomeCodificado}',
                            ${avaliacaoId}
                        )"
                    >
                        Recuperar no WhatsApp
                    </button>
                `;
            }
            else if (estado.codigo === "em-contato") {
                acoes = `
                    <div
                        class="satisfacao-admin-recuperacao-acoes"
                        id="acoes-recuperacao-avaliacao-${avaliacaoId}"
                    >
                        <button
                            type="button"
                            class="satisfacao-admin-recuperacao-acao recuperacao-continuar"
                            onclick="abrirRecuperacaoAvaliacaoAdmin(
                                '${telefone}',
                                '${nomeCodificado}',
                                ${avaliacaoId}
                            )"
                        >
                            Continuar no WhatsApp
                        </button>

                        <button
                            type="button"
                            class="satisfacao-admin-recuperacao-resultado recuperacao-sucesso"
                            onclick="atualizarResultadoRecuperacaoAvaliacaoAdmin(
                                ${avaliacaoId},
                                'recuperado'
                            )"
                        >
                            Recuperado
                        </button>

                        <button
                            type="button"
                            class="satisfacao-admin-recuperacao-resultado recuperacao-sem-sucesso"
                            onclick="atualizarResultadoRecuperacaoAvaliacaoAdmin(
                                ${avaliacaoId},
                                'nao_recuperado'
                            )"
                        >
                            N\u00e3o recuperado
                        </button>
                    </div>
                `;
            }
            else {
                acoes = `
                    <span
                        class="satisfacao-admin-recuperacao-finalizada estado-${estado.codigo}"
                    >
                        ${estado.rotulo}
                    </span>
                `;
            }

            return `
                <article
                    class="satisfacao-admin-recuperacao-item estado-${estado.codigo}"
                >
                    <div
                        class="satisfacao-admin-recuperacao-conteudo"
                    >
                        <div
                            class="satisfacao-admin-recuperacao-identidade"
                        >
                            <strong>${nota}/5</strong>

                            <div>
                                <b>${nome}</b>

                                <small>
                                    Atendimento #${agendamentoId}
                                </small>
                            </div>

                            <span
                                class="satisfacao-admin-recuperacao-status estado-${estado.codigo}"
                            >
                                ${estado.rotulo}
                            </span>
                        </div>

                        <p>${comentario}</p>

                        ${retornoHtml}
                    </div>

                    ${acoes}
                </article>
            `;
        })
        .join("");
}


async function carregarResumoSatisfacaoAdmin() {
    const painel = document.getElementById(
        "painel-satisfacao-admin"
    );

    if (!painel) {
        return;
    }

    if (
        typeof usuarioAdminEhGestor === "function"
        && !usuarioAdminEhGestor()
    ) {
        painel.hidden = true;
        return;
    }

    painel.hidden = false;

    const status = document.getElementById(
        "satisfacao-admin-status"
    );

    const media = document.getElementById(
        "satisfacao-admin-media"
    );

    const total = document.getElementById(
        "satisfacao-admin-total"
    );

    if (status) {
        status.textContent =
            "Carregando avalia\u00e7\u00f5es...";
    }

    try {
        const resposta = await apiRequest(
            `/api/${tenantSlugLogado}/admin/avaliacoes/resumo`,
            {
                auth: true,
            }
        );

        const totalAvaliacoes = Number(
            resposta?.total_avaliacoes || 0
        );

        const notaMedia = Number(
            resposta?.nota_media || 0
        );

        if (media) {
            media.textContent = (
                totalAvaliacoes > 0
                    ? notaMedia.toLocaleString(
                        "pt-BR",
                        {
                            minimumFractionDigits: 1,
                            maximumFractionDigits: 2,
                        }
                    )
                    : "0,0"
            );
        }

        if (total) {
            total.textContent = String(
                totalAvaliacoes
            );
        }

        const metricasRecuperacao =
            resposta?.metricas_recuperacao || {};

        const metricasRetornoRecuperacao =
            resposta?.metricas_retorno_recuperacao || {};

        const recuperacaoEmContato =
            document.getElementById(
                "satisfacao-recuperacao-em-contato"
            );

        const recuperacaoRecuperados =
            document.getElementById(
                "satisfacao-recuperacao-recuperados"
            );

        const recuperacaoNaoRecuperados =
            document.getElementById(
                "satisfacao-recuperacao-nao-recuperados"
            );

        const recuperacaoTaxa =
            document.getElementById(
                "satisfacao-recuperacao-taxa"
            );

        if (recuperacaoEmContato) {
            recuperacaoEmContato.textContent = String(
                Number(
                    metricasRecuperacao.em_contato || 0
                )
            );
        }

        if (recuperacaoRecuperados) {
            recuperacaoRecuperados.textContent = String(
                Number(
                    metricasRecuperacao.recuperados || 0
                )
            );
        }

        if (recuperacaoNaoRecuperados) {
            recuperacaoNaoRecuperados.textContent = String(
                Number(
                    metricasRecuperacao.nao_recuperados || 0
                )
            );
        }

        if (recuperacaoTaxa) {
            const taxaRecuperacao = Number(
                metricasRecuperacao.taxa_recuperacao || 0
            );

            recuperacaoTaxa.textContent =
                `${taxaRecuperacao.toLocaleString(
                    "pt-BR",
                    {
                        minimumFractionDigits: 1,
                        maximumFractionDigits: 1,
                    }
                )}%`;
        }

        const retornoAguardando =
            document.getElementById(
                "satisfacao-retorno-aguardando"
            );

        const retornoAgendado =
            document.getElementById(
                "satisfacao-retorno-agendado"
            );

        const retornoConcluido =
            document.getElementById(
                "satisfacao-retorno-concluido"
            );

        const retornoTaxa =
            document.getElementById(
                "satisfacao-retorno-taxa"
            );

        if (retornoAguardando) {
            retornoAguardando.textContent = String(
                Number(
                    metricasRetornoRecuperacao.aguardando || 0
                )
            );
        }

        if (retornoAgendado) {
            retornoAgendado.textContent = String(
                Number(
                    metricasRetornoRecuperacao.novo_agendamento || 0
                )
            );
        }

        if (retornoConcluido) {
            retornoConcluido.textContent = String(
                Number(
                    metricasRetornoRecuperacao.conclusao_posterior || 0
                )
            );
        }

        if (retornoTaxa) {
            const taxaSinalRetorno = Number(
                metricasRetornoRecuperacao.taxa_sinal_retorno || 0
            );

            retornoTaxa.textContent =
                `${taxaSinalRetorno.toLocaleString(
                    "pt-BR",
                    {
                        minimumFractionDigits: 1,
                        maximumFractionDigits: 1,
                    }
                )}%`;
        }

        renderizarDistribuicaoSatisfacaoAdmin(
            resposta?.distribuicao || {},
            totalAvaliacoes
        );

        renderizarComentariosSatisfacaoAdmin(
            resposta?.comentarios_recentes || []
        );

        renderizarRecuperacoesSatisfacaoAdmin(
            resposta?.recuperacoes_prioritarias || []
        );

        if (status) {
            status.textContent = (
                totalAvaliacoes > 0
                    ? "Atualizado com avalia\u00e7\u00f5es reais."
                    : "Ainda sem avalia\u00e7\u00f5es."
            );
        }
    }
    catch (erro) {
        console.warn(
            "Nao foi possivel carregar satisfacao:",
            erro
        );

        if (status) {
            status.textContent =
                "N\u00e3o foi poss\u00edvel carregar agora.";
        }
    }
}


function atualizarInsightDashboardAdmin(totalHoje, receitaHoje, concluidosHoje, proximoHorario) {
    const titulo = document.getElementById("dashboard-insight-titulo");
    const texto = document.getElementById("dashboard-insight-texto");

    if (!titulo || !texto) {
        return;
    }

    if (!totalHoje) {
        titulo.textContent = "Agenda livre hoje.";
        texto.textContent = "Nenhum agendamento para hoje. Divulgue o link p\u00fablico ou use as a\u00e7\u00f5es r\u00e1pidas para movimentar a agenda.";
        return;
    }

    if (concluidosHoje >= totalHoje) {
        titulo.textContent = "Dia praticamente conclu\u00eddo.";
        texto.textContent = "Todos os agendamentos carregados para hoje j\u00e1 aparecem como conclu\u00eddos. Revise o financeiro realizado.";
        return;
    }

    if (receitaHoje > 0 && proximoHorario && proximoHorario !== "--:--") {
        titulo.textContent = "Movimento ativo hoje.";
        texto.textContent = `Pr\u00f3ximo hor\u00e1rio: ${proximoHorario}. Acompanhe os atendimentos e mantenha os status atualizados.`;
        return;
    }

    titulo.textContent = "Agenda com movimento.";
    texto.textContent = "Existem agendamentos para hoje. Revise confirma\u00e7\u00f5es, faltas e pr\u00f3ximos hor\u00e1rios.";
}

function atualizarSaudacaoDashboardAdmin() {
    const kicker = document.getElementById("dashboard-pro-kicker");
    const titulo = document.getElementById("dashboard-pro-titulo");
    const subtitulo = document.getElementById("dashboard-pro-subtitulo");

    if (!kicker || !titulo || !subtitulo) {
        return;
    }

    const horaAtual = new Date().getHours();

    let saudacao = "Boa noite";

    if (horaAtual >= 5 && horaAtual < 12) {
        saudacao = "Bom dia";
    } else if (horaAtual >= 12 && horaAtual < 18) {
        saudacao = "Boa tarde";
    }

    kicker.textContent = "Painel do neg\u00f3cio";
    titulo.textContent = `${saudacao}, acompanhe sua opera\u00e7\u00e3o.`;
    subtitulo.textContent = "Veja o que acontece hoje, acompanhe o financeiro e use atalhos para operar mais r\u00e1pido.";
}

document.addEventListener("DOMContentLoaded", atualizarSaudacaoDashboardAdmin);

function atualizarStatusAcoesRapidasAdmin(mensagem) {
    const status = document.getElementById("dashboard-acoes-status");

    if (!status || !mensagem) {
        return;
    }

    status.textContent = mensagem;
    status.classList.add("dashboard-acoes-status-ativo");

    window.clearTimeout(window.bitsAgendaDashboardAcoesStatusTimeout);

    window.bitsAgendaDashboardAcoesStatusTimeout = window.setTimeout(() => {
        status.classList.remove("dashboard-acoes-status-ativo");
        status.textContent = "Comece as principais tarefas sem procurar no menu.";
    }, 2600);
}

function copiarLinkPublicoDashboardAdmin() {
    copiarLinkPublicoAdmin({ silencioso: true });
    atualizarStatusAcoesRapidasAdmin("Link p\u00fablico copiado.");
}

function abrirAtalhoDashboardAdmin(secaoId, campoId = null, mensagem = null) {
    mostrarSecaoAdmin(secaoId);
    atualizarStatusAcoesRapidasAdmin(mensagem);

    if (!campoId) {
        return;
    }

    setTimeout(() => {
        const campo = document.getElementById(campoId);

        if (!campo) {
            return;
        }

        campo.scrollIntoView({
            behavior: "smooth",
            block: "center"
        });

        if (typeof campo.focus === "function") {
            campo.focus();
        }
    }, 180);
}

function atualizarSemanticaNavegacaoAdmin(secaoId) {
    const botoes = document.querySelectorAll(".admin-tab");

    botoes.forEach((botao) => {
        const ativa = botao.dataset.secao === secaoId;

        botao.classList.toggle("ativa", ativa);

        if (ativa) {
            botao.setAttribute("aria-current", "page");
        } else {
            botao.removeAttribute("aria-current");
        }

        const destinoId = botao.dataset.secao;

        if (destinoId) {
            botao.setAttribute(
                "aria-controls",
                destinoId
            );
        }
    });
}


function mostrarSecaoAdmin(secaoId) {
    const secoes = document.querySelectorAll(".secao-admin");

    secoes.forEach((secao) => {
        const ativa = secao.id === secaoId;

        secao.classList.toggle(
            "ativa",
            ativa
        );

        secao.setAttribute(
            "aria-hidden",
            String(!ativa)
        );
    });

    atualizarSemanticaNavegacaoAdmin(secaoId);

    if (window.innerWidth <= 1100) {
        document.body.classList.add(
            "admin-sidebar-retraida"
        );

        if (
            typeof window.fecharSidebarAdmin
            === "function"
        ) {
            window.fecharSidebarAdmin();
        }
    }

    localStorage.setItem(
        "gesto_admin_secao_ativa",
        secaoId
    );

    const menu = document.getElementById("admin-tabs");

    if (menu) {
        menu.classList.remove("aberto");
    }

    window.scrollTo({
        top: 0,
        behavior: "smooth",
    });

    carregarDadosDaSecaoAdmin(secaoId);
}


function obterBotoesNavegacaoAdminVisiveis() {
    return Array.from(
        document.querySelectorAll(".admin-tab")
    ).filter((botao) => (
        !botao.hidden
        && !botao.disabled
        && botao.offsetParent !== null
    ));
}


function tratarTecladoNavegacaoAdmin(evento) {
    const teclasPermitidas = [
        "ArrowDown",
        "ArrowUp",
        "Home",
        "End",
    ];

    if (!teclasPermitidas.includes(evento.key)) {
        return;
    }

    const botaoAtual = evento.target.closest(
        ".admin-tab"
    );

    if (!botaoAtual) {
        return;
    }

    const botoes = obterBotoesNavegacaoAdminVisiveis();

    if (!botoes.length) {
        return;
    }

    const indiceAtual = botoes.indexOf(botaoAtual);

    if (indiceAtual < 0) {
        return;
    }

    evento.preventDefault();

    let proximoIndice = indiceAtual;

    if (evento.key === "ArrowDown") {
        proximoIndice =
            (indiceAtual + 1) % botoes.length;
    }

    if (evento.key === "ArrowUp") {
        proximoIndice =
            (indiceAtual - 1 + botoes.length)
            % botoes.length;
    }

    if (evento.key === "Home") {
        proximoIndice = 0;
    }

    if (evento.key === "End") {
        proximoIndice = botoes.length - 1;
    }

    botoes[proximoIndice].focus();
}


function inicializarNavegacaoAdmin() {
    const botoes = document.querySelectorAll(".admin-tab");
    const menu = document.getElementById("admin-tabs");

    if (!listenersNavegacaoAdminRegistrados) {
        botoes.forEach((botao) => {
            botao.addEventListener("click", () => {
                mostrarSecaoAdmin(botao.dataset.secao);
            });
        });

        if (menu) {
            menu.addEventListener(
                "keydown",
                tratarTecladoNavegacaoAdmin
            );
        }

        listenersNavegacaoAdminRegistrados = true;
    }

    const parametrosUrl = new URLSearchParams(
        window.location.search
    );

    const secaoUrl = parametrosUrl.get(
        "secao"
    );

    const secoesPermitidasUrl = new Set([
        "secao-dashboard",
        "secao-agenda",
        "secao-bloqueios-agenda",
        "secao-clientes-crm",
        "secao-configuracoes",
        "secao-admin-assinatura",
    ]);

    const secaoSalva = localStorage.getItem(
        "gesto_admin_secao_ativa"
    );

    const secaoInicialUrl = (
        secaoUrl
        && secoesPermitidasUrl.has(secaoUrl)
        && document.getElementById(secaoUrl)
    )
        ? secaoUrl
        : null;

    const secaoInicial =
        secaoInicialUrl
        || (
            secaoSalva === "secao-estoque"
                ? "secao-dashboard"
                : (secaoSalva || "secao-dashboard")
        );

    mostrarSecaoAdmin(secaoInicial);

if (secaoInicialUrl) {
    parametrosUrl.delete("secao");

    const novaQuery =
        parametrosUrl.toString();

    const novaUrl =
        window.location.pathname
        + (novaQuery ? `?${novaQuery}` : "")
        + window.location.hash;

    window.history.replaceState(
        window.history.state,
        "",
        novaUrl
    );
}
}


window.alternarMenuAdmin = alternarMenuAdmin;

function alternarCaixaSuporteAdmin() {
    const caixa = document.getElementById("suporte-admin-caixa");

    if (!caixa) {
        return;
    }

    caixa.style.display =
        caixa.style.display === "none" || !caixa.style.display
            ? "block"
            : "none";
}


function obterTextoTipoSuporteAdmin(tipo) {
    const mapa = {
        erro: "Erro",
        bug: "Bug",
        sugestao: "Sugestão",
        elogio: "Elogio",
    };

    return mapa[tipo] || "Suporte";
}


function montarMensagemWhatsAppAgendamento(agendamento, tipo = "confirmacao") {
    const nomeCliente = agendamento?.cliente_nome || "cliente";
    const servico = agendamento?.servico || "seu atendimento";
    const profissional = agendamento?.profissional || "nossa equipe";
    const data = formatarDataMensagemWhatsApp(agendamento?.data);
    const horario = agendamento?.horario || "";
    const linkAgenda = obterUrlPublicaTenantAdmin();

    const nomeEmpresa =
        obterNomePublicoEmpresaWhatsAppAdmin()
        || "nossa empresa";


    if (tipo === "confirmacao_pendente") {
        return (
            `Ol\u00e1, ${nomeCliente}! Aqui \u00e9 da ${nomeEmpresa}.\n\n` +
            `Seu agendamento de ${servico} est\u00e1 marcado para ${data} ` +
            `\u00e0s ${horario} com ${profissional}.\n\n` +
            `Pode confirmar sua presen\u00e7a, por favor?\n\n` +
            `Voc\u00ea tamb\u00e9m pode consultar, confirmar, reagendar ` +
            `ou cancelar pelo link:\n${linkAgenda}`
        );
    }


    if (tipo === "remarcacao") {
        return (
            `Olá, ${nomeCliente}! Aqui é da ${nomeEmpresa}.\n\n` +
            `Precisamos falar sobre seu agendamento de ${servico}, marcado para ${data} às ${horario} com ${profissional}.\n\n` +
            `Podemos combinar um novo horário?\n\n` +
            `Você também pode acessar nossa agenda online:\n${linkAgenda}`
        );
    }

    if (tipo === "agradecimento") {
        return (
            `Olá, ${nomeCliente}! Aqui é da ${nomeEmpresa}.\n\n` +
            `Passando para agradecer pela sua visita. Foi um prazer atender você!\n\n` +
            `Quando quiser agendar novamente, acesse nossa agenda online:\n${linkAgenda}`
        );
    }

    return (
        `Olá, ${nomeCliente}! Aqui é da ${nomeEmpresa}.\n\n` +
        `Confirmando seu agendamento de ${servico} para ${data} às ${horario} com ${profissional}.\n\n` +
        `Qualquer dúvida, estamos à disposição.\n\n` +
        `Para consultar ou fazer novos agendamentos, acesse:\n${linkAgenda}`
    );
}


function montarMensagemSuporteAdmin(tipo = "erro") {
  const tipoTexto = {
    erro: "erro",
    bug: "bug",
    sugestao: "sugestão",
    elogio: "elogio",
    outro: "mensagem",
  };

  const tenant =
    tenantSlugLogado ||
    localStorage.getItem("gesto_tenant") ||
    "não identificado";
  const pagina = window.location.href;
  const tipoFormatado = tipoTexto[tipo] || tipoTexto.outro;

  return (
    `Olá, Engenharia de Bits!\n\n` +
    `Quero enviar um(a) ${tipoFormatado} sobre o BitsAgenda OS.\n\n` +
    `Tenant: ${tenant}\n` +
    `Página: ${pagina}\n\n` +
    `Descrição:\n`
  );
}


function abrirSuporteWhatsAppAdmin(tipo) {
  const mensagem = montarMensagemSuporteAdmin(tipo);

  const url =
    `https://wa.me/${WHATSAPP_SUPORTE_ADMIN}` +
    `?text=${encodeURIComponent(mensagem)}`;

  window.open(url, "_blank", "noopener,noreferrer");
}


window.alternarCaixaSuporteAdmin = alternarCaixaSuporteAdmin;
window.abrirSuporteWhatsAppAdmin = abrirSuporteWhatsAppAdmin;


function traduzirPrioridadeAvisoAdmin(prioridade) {
    const mapa = {
        normal: "Normal",
        alta: "Alta",
        critica: "Critica",
    };

    return mapa[prioridade] || "Normal";
}


function traduzirSegmentacaoAvisoAdmin(segmentacao) {
    const mapa = {
        sem_segmentacao: "Operacional",
        produto: "Produto e novidades",
    };

    return mapa[segmentacao] || "Operacional";
}


function formatarDataComunicacaoAdmin(valor) {
    if (!valor) {
        return "";
    }

    const data = new Date(valor);

    if (Number.isNaN(data.getTime())) {
        return "";
    }

    return data.toLocaleDateString(
        "pt-BR",
        {
            day: "2-digit",
            month: "short",
            year: "numeric",
        }
    );
}


function obterClassePrioridadeAvisoAdmin(prioridade) {
    const valor = String(
        prioridade || "normal"
    )
        .trim()
        .toLowerCase();

    if (
        valor === "alta"
        || valor === "critica"
    ) {
        return valor;
    }

    return "normal";
}


function renderizarCardAvisoAdmin(aviso) {
    const prioridade = obterClassePrioridadeAvisoAdmin(
        aviso.prioridade
    );

    const segmentacao = String(
        aviso.segmentacao_audiencia
        || "sem_segmentacao"
    )
        .trim()
        .toLowerCase();

    const dataComunicacao = formatarDataComunicacaoAdmin(
        aviso.criado_em
    );

    return `
        <article
            class="aviso-admin-card tipo-${aviso.tipo} prioridade-${prioridade}"
            data-aviso-id="${aviso.id}"
            data-prioridade="${prioridade}"
        >
            <div class="aviso-admin-card-topo">
                <div class="aviso-admin-card-conteudo">
                    <div class="aviso-admin-card-meta">
                        <span
                            class="aviso-admin-status-leitura ${
                                aviso.lido
                                    ? "lido"
                                    : "nao-lido"
                            }"
                        >
                            ${
                                aviso.lido
                                    ? "Lido"
                                    : "Novo"
                            }
                        </span>
                        <span
                            class="aviso-admin-prioridade prioridade-${prioridade}"
                        >
                            ${traduzirPrioridadeAvisoAdmin(prioridade)}
                        </span>

                        <span
                            class="aviso-admin-segmentacao segmentacao-${segmentacao}"
                        >
                            ${traduzirSegmentacaoAvisoAdmin(segmentacao)}
                        </span>

                        ${
                            aviso.fixado
                                ? `
                                    <span class="aviso-admin-fixado">
                                        Fixado
                                    </span>
                                `
                                : ""
                        }

                        ${
                            dataComunicacao
                                ? `
                                    <time
                                        class="aviso-admin-data"
                                        datetime="${aviso.criado_em}"
                                    >
                                        ${dataComunicacao}
                                    </time>
                                `
                                : ""
                        }
                    </div>

                    <strong class="aviso-admin-titulo">
                        ${aviso.titulo}
                    </strong>

                    <p class="aviso-admin-mensagem">
                        ${aviso.mensagem}
                    </p>
                </div>

                ${
                    aviso.dispensavel
                        ? `
                            <button
                                type="button"
                                class="btn-dispensar-aviso"
                                onclick="dispensarAvisoAdmin(${aviso.id})"
                                title="Dispensar comunicado"
                                aria-label="Dispensar comunicado ${aviso.titulo}"
                            >
                                <svg
                                    class="icone-dispensar-aviso"
                                    viewBox="0 0 24 24"
                                    aria-hidden="true"
                                    focusable="false"
                                >
                                    <path d="M6 6l12 12"></path>
                                    <path d="M18 6L6 18"></path>
                                </svg>
                            </button>
                        `
                        : ""
                }
            </div>
        </article>
    `;
}



async function marcarAvisosAdminComoLidos() {
    const naoLidos = avisosAdminCache.filter(
        (aviso) => aviso.lido !== true
    );

    if (!naoLidos.length) {
        return;
    }

    const resultados = await Promise.allSettled(
        naoLidos.map(
            async (aviso) => {
                const resposta = await apiRequest(
                    `/api/${tenantSlugLogado}/admin/avisos/${aviso.id}/ler`,
                    {
                        method: "POST",
                        auth: true,
                    }
                );

                return {
                    avisoId: aviso.id,
                    lidoEm: resposta.lido_em || null,
                };
            }
        )
    );

    const leiturasConfirmadas = new Map();

    for (const resultado of resultados) {
        if (resultado.status !== "fulfilled") {
            console.error(
                "Falha ao marcar comunicado como lido:",
                resultado.reason
            );

            continue;
        }

        leiturasConfirmadas.set(
            resultado.value.avisoId,
            resultado.value.lidoEm
        );
    }

    if (!leiturasConfirmadas.size) {
        return;
    }

    avisosAdminCache = avisosAdminCache.map(
        (aviso) => {
            if (
                !leiturasConfirmadas.has(
                    aviso.id
                )
            ) {
                return aviso;
            }

            return {
                ...aviso,
                lido: true,
                lido_em:
                    leiturasConfirmadas.get(
                        aviso.id
                    ),
            };
        }
    );

    renderizarAvisosAdmin(
        avisosAdminCache
    );
}


async function alternarCaixaAvisosAdmin() {
    const caixa = document.getElementById(
        "avisos-admin-caixa"
    );

    if (!caixa) {
        return;
    }

    const abrindo = (
        caixa.style.display === "none"
        || !caixa.style.display
    );

    caixa.style.display = abrindo
        ? "block"
        : "none";

    if (!abrindo) {
        return;
    }

    try {
        await marcarAvisosAdminComoLidos();

    } catch (erro) {
        console.error(
            "Erro ao registrar leitura dos comunicados:",
            erro
        );
    }
}


function renderizarAvisosAdmin(avisos) {
    avisosAdminCache = avisos;

    const flutuante = document.getElementById("avisos-admin-flutuante");
    const contador = document.getElementById("avisos-admin-contador");
    const lista = document.getElementById("avisos-admin-lista");
    const banner = document.getElementById("avisos-admin-banner");

    if (
        !flutuante
        || !contador
        || !lista
        || !banner
    ) {
        return;
    }

    if (!avisos.length) {
        flutuante.style.display = "none";
        caixa.style.display = "none";

        contador.textContent = "0";
        contador.style.display = "none";

        banner.style.display = "none";
        banner.innerHTML = "";
        lista.innerHTML = "";

        return;
    }

    const avisosFixados = avisos.filter(
        (aviso) => Boolean(aviso.fixado)
    );

    const avisosComuns = avisos.filter(
        (aviso) => !aviso.fixado
    );

    const quantidadeNaoLidos = avisos.filter(
        (aviso) => aviso.lido !== true
    ).length;

    contador.textContent = String(
        quantidadeNaoLidos
    );

    contador.setAttribute(
        "aria-label",
        `${quantidadeNaoLidos} comunicados n?o lidos`
    );

    contador.style.display =
        quantidadeNaoLidos > 0
            ? "inline-flex"
            : "none";

    flutuante.style.display = "block";

    lista.innerHTML = avisos
        .map(renderizarCardAvisoAdmin)
        .join("");

    if (avisosFixados.length) {
        banner.style.display = "grid";
        banner.innerHTML = avisosFixados
            .map(renderizarCardAvisoAdmin)
            .join("");
    } else {
        banner.style.display = "none";
        banner.innerHTML = "";
    }
}


async function carregarAvisosAdmin() {
  if (!adminProntoParaRequisicao()) {
    return;
  }

  const forcar = arguments[0]?.forcar === true;

  if (
    !forcar &&
    cacheAdminAindaValido(
      ultimoCarregamentoAvisosAdmin,
      TEMPO_CACHE_CURTO_ADMIN_MS,
    )
  ) {
    return;
  }

  if (carregandoAvisosAdmin) {
    return;
  }

  carregandoAvisosAdmin = true;

  try {
    const avisos = await apiRequest(`/api/${tenantSlugLogado}/admin/avisos`, {
      auth: true,
    });

    renderizarAvisosAdmin(avisos);

    ultimoCarregamentoAvisosAdmin = Date.now();
  } catch (erro) {
    console.error("Erro ao carregar avisos da plataforma:", erro);
  } finally {
    carregandoAvisosAdmin = false;
  }
}


window.alternarCaixaAvisosAdmin = alternarCaixaAvisosAdmin;


async function dispensarAvisoAdmin(avisoId) {
    if (!adminProntoParaRequisicao()) {
        return;
    }

    try {
        await apiRequest(
            `/api/${tenantSlugLogado}/admin/avisos/${avisoId}/dispensar`,
            {
                method: "POST",
                auth: true,
            }
        );

        await carregarAvisosAdmin();

    } catch (erro) {
        console.error(
            "Erro ao dispensar aviso:",
            erro
        );
    }
}


window.dispensarAvisoAdmin = dispensarAvisoAdmin;

function traduzirTipoChamadoAdmin(tipo) {
    const mapa = {
        erro: "Erro",
        bug: "Bug",
        sugestao: "Sugestão",
        elogio: "Elogio",
        outro: "Outro",
    };

    return mapa[tipo] || "Erro";
}


function traduzirStatusChamadoAdmin(status) {
    const mapa = {
        aberto: "Aberto",
        em_analise: "Em análise",
        resolvido: "Resolvido",
        fechado: "Fechado",
    };

    return mapa[status] || "Aberto";
}

function abrirModalChamadoAdmin(tipo = "erro") {
    const modal = document.getElementById("modal-chamado-admin");

    if (!modal) {
        exibirMensagemAdmin("Modal de chamado não encontrado no HTML.");
        return;
    }

    const campoTipo = document.getElementById("chamado-tipo");
    const campoTitulo = document.getElementById("chamado-titulo");
    const campoDescricao = document.getElementById("chamado-descricao");
    const campoContatoNome = document.getElementById("chamado-contato-nome");
    const campoContatoEmail = document.getElementById("chamado-contato-email");

    if (campoTipo) {
        campoTipo.value = tipo;
    }

    if (campoTitulo) {
        campoTitulo.value = "";
    }

    if (campoDescricao) {
        campoDescricao.value = "";
    }

    if (campoContatoNome) {
        campoContatoNome.value = "";
    }

    if (campoContatoEmail) {
        campoContatoEmail.value = "";
    }

    modal.style.display = "flex";
}


function fecharModalChamadoAdmin() {
    const modal = document.getElementById("modal-chamado-admin");

    if (modal) {
        modal.style.display = "none";
    }
}


async function criarChamadoAdmin(event) {
    event.preventDefault();

    if (!adminProntoParaRequisicao()) {
        return;
    }

    const tipo = document.getElementById("chamado-tipo").value;

    const titulo = document
        .getElementById("chamado-titulo")
        .value
        .trim();

    const descricao = document
        .getElementById("chamado-descricao")
        .value
        .trim();

    const contatoNome = document
        .getElementById("chamado-contato-nome")
        .value
        .trim();

    const contatoEmail = document
        .getElementById("chamado-contato-email")
        .value
        .trim();

    if (
        !titulo
        || titulo.length < 3
        || !descricao
        || descricao.length < 5
    ) {
        exibirMensagemAdmin("Informe título e descrição do chamado.");
        return;
    }

    const botao = document.getElementById("btn-criar-chamado-admin");

    botao.disabled = true;
    botao.textContent = "Enviando...";

    try {
        await apiRequest(
            `/api/${tenantSlugLogado}/admin/suporte/chamados`,
            {
                method: "POST",
                auth: true,
                body: {
                    tipo,
                    titulo,
                    descricao,
                    pagina_origem: window.location.href,
                    contato_nome: contatoNome || null,
                    contato_email: contatoEmail || null,
                },
            }
        );

        fecharModalChamadoAdmin();

        await carregarChamadosAdmin();

        exibirMensagemAdmin(
            "Operação realizada com sucesso.",
            "sucesso"
        );

    } catch (erro) {
        console.error(erro);

        exibirMensagemAdmin(
          montarMensagemErroComDiagnostico(
            erro.message || "Erro ao carregar dados.",
            erro,
          ),
        );

    } finally {
        botao.disabled = false;
        botao.textContent = "Enviar chamado";
    }
}


function formatarDataHoraChamadoAdmin(valor) {
    if (!valor) {
        return "-";
    }

    const data = new Date(valor);

    if (Number.isNaN(data.getTime())) {
        return String(valor);
    }

    return data.toLocaleString("pt-BR");
}


function escaparHtmlAdmin(valor) {
    return String(valor ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}


function renderizarChamadosAdmin(chamados) {
    const container = document.getElementById("lista-chamados-admin");

    if (!container) {
        return;
    }

    chamadosAdminCache = Array.isArray(chamados)
        ? chamados
        : [];

    if (!chamadosAdminCache.length) {

        container.innerHTML = criarEstadoVazioAdmin({
          icone: "◇",
          titulo: "Nenhum chamado aberto ainda",
          descricao:
            "Quando você abrir um chamado de suporte, ele aparecerá aqui.",
          textoBotao: "",
          secaoDestino: "",
        });

        return;
    }

    container.innerHTML = chamadosAdminCache
        .map((chamado) => {
            const resposta = chamado.resposta_suporte
                ? `
                    <div class="resposta-suporte-admin">
                        <strong>Resposta do suporte:</strong><br>
                        ${escaparHtmlAdmin(chamado.resposta_suporte)}
                    </div>
                `
                : `
                    <div class="resposta-suporte-admin">
                        <strong>Resposta do suporte:</strong><br>
                        Ainda sem resposta da Engenharia de Bits.
                    </div>
                `;

            return `
                <article class="chamado-admin-card">
                    <div class="chamado-admin-card-topo">
                        <div>
                            <h3>
                                #${chamado.id} — ${escaparHtmlAdmin(chamado.titulo)}
                            </h3>

                            <span class="badge-chamado status-${chamado.status}">
                                ${traduzirStatusChamadoAdmin(chamado.status)}
                            </span>
                        </div>

                        <span class="badge-chamado">
                            ${traduzirTipoChamadoAdmin(chamado.tipo)}
                        </span>
                    </div>

                    <p>${escaparHtmlAdmin(chamado.descricao)}</p>

                    ${resposta}

                    <div class="chamado-meta">
                        <span>Tenant: ${escaparHtmlAdmin(chamado.tenant_slug)}</span>
                        <span>Status: ${traduzirStatusChamadoAdmin(chamado.status)}</span>
                        <span>Criado em: ${formatarDataHoraChamadoAdmin(chamado.criado_em)}</span>
                        <span>Atualizado em: ${formatarDataHoraChamadoAdmin(chamado.atualizado_em)}</span>
                    </div>
                </article>
            `;
        })
        .join("");
}


function definirLoadingAgendamentosAdmin(ativo) {
    const tabela = document.getElementById("lista-agendamentos-admin");

    if (!tabela) {
        return;
    }

    if (ativo) {
        tabela.innerHTML = `
            <tr>
                <td colspan="8" class="estado-vazio-admin carregando">
                    Carregando agendamentos
                </td>
            </tr>
        `;
    }
}


async function carregarChamadosAdmin() {
    if (!adminProntoParaRequisicao()) {
        return;
    }

    const container = document.getElementById("lista-chamados-admin");

    if (container) {
        container.innerHTML = `
            <p class="horarios-vazios">
                Carregando chamados...
            </p>
        `;
    }

    try {
        const chamados = await apiRequest(
            `/api/${tenantSlugLogado}/admin/suporte/chamados`,
            {
                auth: true,
            }
        );

        renderizarChamadosAdmin(chamados);

    } catch (erro) {
        console.error(
            "Erro ao carregar chamados:",
            erro
        );

        if (container) {
            container.innerHTML = criarEstadoVazioAdmin({
              icone: "!",
              titulo: "Não foi possível carregar os chamados",
              descricao: "Tente novamente em alguns instantes.",
              textoBotao: "",
              secaoDestino: "",
            });
        }
    }
}


async function abrirModalHistoricoChamadosAdmin() {
    const modal = document.getElementById("modal-historico-chamados-admin");

    if (!modal) {
        return;
    }

    modal.style.display = "flex";

    await carregarChamadosAdmin();
}


function fecharModalHistoricoChamadosAdmin() {
    const modal = document.getElementById("modal-historico-chamados-admin");

    if (modal) {
        modal.style.display = "none";
    }
}


window.abrirModalChamadoAdmin = abrirModalChamadoAdmin;
window.fecharModalChamadoAdmin = fecharModalChamadoAdmin;
window.criarChamadoAdmin = criarChamadoAdmin;
window.carregarChamadosAdmin = carregarChamadosAdmin;
window.abrirModalHistoricoChamadosAdmin = abrirModalHistoricoChamadosAdmin;
window.fecharModalHistoricoChamadosAdmin = fecharModalHistoricoChamadosAdmin;


function obterBasePublicaFrontendAdmin() {
    const urlAtual = new URL(
        window.location.href
    );

    urlAtual.search = "";
    urlAtual.hash = "";

    if (
        urlAtual.pathname.endsWith(
            "/admin.html"
        )
    ) {
        urlAtual.pathname =
            urlAtual.pathname.replace(
                /\/admin\.html$/,
                "/"
            );
    }
    else if (
        !urlAtual.pathname.endsWith("/")
    ) {
        urlAtual.pathname =
            urlAtual.pathname.replace(
                /[^/]*$/,
                ""
            );
    }

    return urlAtual.href.replace(/\/$/, "");
}


function obterUrlPublicaTenantAdmin() {
    if (!tenantSlugLogado) {
        return "";
    }

    const url = new URL(
        "agendamento.html",
        `${obterBasePublicaFrontendAdmin()}/`
    );

    url.searchParams.set(
        "tenant",
        tenantSlugLogado
    );

    return url.href;
}

function renderizarLinkPublicoAdmin() {
  const elemento = document.getElementById("link-publico-admin-url");

  if (!elemento) {
    return;
  }

  const urlPublica = obterUrlPublicaTenantAdmin();

  elemento.textContent = urlPublica || "Link indisponível no momento.";
}

async function copiarLinkPublicoAdmin(opcoes = {}) {
  const urlPublica = obterUrlPublicaTenantAdmin();

  if (!urlPublica) {
    alert("Não foi possível gerar o link público agora.");
    return;
  }

  try {
    await navigator.clipboard.writeText(urlPublica);
    alert("Link público copiado com sucesso.");
  } catch (erro) {
    console.warn("Erro ao copiar link público.", erro);
    prompt("Copie o link público:", urlPublica);
  }
}

function abrirLinkPublicoAdmin() {
  const urlPublica = obterUrlPublicaTenantAdmin();

  if (!urlPublica) {
    alert("Não foi possível abrir o link público agora.");
    return;
  }

  window.open(urlPublica, "_blank", "noopener,noreferrer");
}

window.copiarLinkPublicoAdmin = copiarLinkPublicoAdmin;
window.abrirLinkPublicoAdmin = abrirLinkPublicoAdmin;


function irParaSecaoAdminOnboarding(secaoId) {
  if (typeof mostrarSecaoAdmin === "function") {
    mostrarSecaoAdmin(secaoId);

    setTimeout(function () {
      ultimoCarregamentoOnboardingAdmin = 0;
      carregarOnboardingAdmin();
    }, 700);

    return;
  }

  const elemento = document.getElementById(secaoId);

  if (elemento) {
    elemento.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  }

  setTimeout(function () {
    ultimoCarregamentoOnboardingAdmin = 0;
    carregarOnboardingAdmin();
  }, 700);
}



async function carregarResumoOnboardingAdmin() {
  if (!tenantSlugLogado) {
    return null;
  }

  const [
    resultadoConfig,
    resultadoServicos,
    resultadoProfissionais,
    resultadoAgendamentos,
  ] = await Promise.allSettled([
    apiRequest(`/api/${tenantSlugLogado}/configuracoes`, {
      method: "GET",
      auth: true,
    }),
    apiRequest(`/api/${tenantSlugLogado}/servicos`, {
      method: "GET",
      auth: true,
    }),
    apiRequest(`/api/${tenantSlugLogado}/profissionais`, {
      method: "GET",
      auth: true,
    }),
    apiRequest(`/api/${tenantSlugLogado}/admin/agendamentos`, {
      method: "GET",
      auth: true,
    }),
  ]);

  const config =
    resultadoConfig.status === "fulfilled" ? resultadoConfig.value : null;

  const servicosResposta =
    resultadoServicos.status === "fulfilled" ? resultadoServicos.value : [];

  const profissionaisResposta =
    resultadoProfissionais.status === "fulfilled"
      ? resultadoProfissionais.value
      : [];

  const agendamentosResposta =
    resultadoAgendamentos.status === "fulfilled"
      ? resultadoAgendamentos.value
      : [];

  const servicos = Array.isArray(servicosResposta)
    ? servicosResposta
    : servicosResposta?.servicos || [];

  const profissionais = Array.isArray(profissionaisResposta)
    ? profissionaisResposta
    : profissionaisResposta?.profissionais || [];

  const agendamentos = Array.isArray(agendamentosResposta)
    ? agendamentosResposta
    : agendamentosResposta?.agendamentos || [];

  return {
    config,
    totalServicos: servicos.length,
    totalProfissionais: profissionais.length,
    totalAgendamentos: agendamentos.length,
  };
}


function definirProximoPassoOnboardingAdmin(resumo = {}) {
  const config = resumo?.config || {};

  const possuiPerfil = Boolean(
    String(
      config?.nome_publico ||
        config?.nome_empresa ||
        config?.nome ||
        config?.nome_estabelecimento ||
        "",
    ).trim(),
  );

  const possuiServico = Number(resumo?.totalServicos || 0) > 0;
  const possuiProfissional = Number(resumo?.totalProfissionais || 0) > 0;
  const possuiAgendamento = Number(resumo?.totalAgendamentos || 0) > 0;


  if (!possuiPerfil) {
    return {
      chave: "perfil",
      titulo: "Configure o perfil da sua empresa",
      descricao:
        "Adicione nome público, telefone, WhatsApp, cores e informações principais para sua agenda ficar pronta para os clientes.",
      textoBotao: "Configurar perfil",
      secao: "secao-admin-configuracoes",
    };
  }

  if (!possuiServico) {
    return {
      chave: "servico",
      titulo: "Crie seu primeiro serviço",
      descricao:
        "Cadastre o serviço que seus clientes poderão escolher na página pública de agendamento.",
      textoBotao: "Criar serviço",
      secao: "secao-servicos",
    };
  }

  if (!possuiProfissional) {
    return {
      chave: "profissional",
      titulo: "Cadastre um profissional",
      descricao:
        "Adicione quem irá atender os clientes. Depois disso, sua agenda pública já fica pronta para receber horários.",
      textoBotao: "Criar profissional",
      secao: "secao-profissionais",
    };
  }

  if (!possuiAgendamento) {
    return {
      chave: "divulgar",
      titulo: "Divulgue sua agenda pública",
      descricao:
        "Sua configuração inicial está pronta. Compartilhe o link público com seus clientes para receber o primeiro agendamento.",
      textoBotao: "Copiar link público",
      acao: "copiar-link",
    };
  }

  return {
    chave: "concluido",
    titulo: "Sua agenda já está funcionando",
    descricao:
      "Você já configurou a empresa, cadastrou serviço, profissional e recebeu agendamento. Agora acompanhe sua agenda pelo painel.",
    textoBotao: "Ver agenda",
    secao: "secao-agenda",
  };
}

function renderizarProximoPassoOnboardingAdmin(resumo = {}) {
  const card = document.getElementById("onboarding-proximo-passo");
  const titulo = document.getElementById("onboarding-proximo-titulo");
  const descricao = document.getElementById("onboarding-proximo-descricao");
  const botao = document.getElementById("onboarding-proximo-botao");

  if (!card || !titulo || !descricao || !botao) {
    return;
  }

  const proximoPasso = definirProximoPassoOnboardingAdmin(resumo);

  proximoPassoOnboardingAdmin = proximoPasso;

  titulo.textContent = proximoPasso.titulo;
  descricao.textContent = proximoPasso.descricao;
  botao.textContent = proximoPasso.textoBotao;

  card.classList.remove("onboarding-proximo-concluido");

  if (proximoPasso.chave === "concluido") {
    card.classList.add("onboarding-proximo-concluido");
  }
}

function executarProximoPassoOnboardingAdmin() {
  if (!proximoPassoOnboardingAdmin) {
    return;
  }

  if (proximoPassoOnboardingAdmin.acao === "copiar-link") {
    copiarLinkPublicoAdmin();
    return;
  }

  if (proximoPassoOnboardingAdmin.secao) {
    mostrarSecaoAdmin(proximoPassoOnboardingAdmin.secao);
  }
}

window.executarProximoPassoOnboardingAdmin =
  executarProximoPassoOnboardingAdmin;


function montarChecklistOnboardingAdmin(resumo) {
  const config = resumo?.config || {};

  const possuiDadosBasicos = Boolean(
    String(
      config?.nome_publico ||
        config?.nome_empresa ||
        config?.nome ||
        config?.nome_estabelecimento ||
        "",
    ).trim(),
  );

  const possuiServicos = Number(resumo?.totalServicos || 0) > 0;
  const possuiProfissionais = Number(resumo?.totalProfissionais || 0) > 0;
  const possuiAgendamentos = Number(resumo?.totalAgendamentos || 0) > 0;

  const possuiConfiguracoes = Boolean(
        config &&
        Number(config?.abertura || 0) >= 0 &&
        Number(config?.fechamento || 0) > 0,
    );

  return [
    {
      id: "horarios",
      titulo: "Conferir horários de atendimento",
      descricao:
        "Garanta que os horários estão corretos antes de divulgar o link.",
      concluido: possuiDadosBasicos && possuiConfiguracoes,
      acaoTexto: "Conferir horários",
      acao: function () {
        irParaSecaoAdminOnboarding("secao-configuracoes");
      },
    },
    {
      id: "servicos",
      titulo: "Cadastrar serviços",
      descricao:
        "Adicione serviços com duração e preço para liberar a agenda pública.",
      concluido: possuiServicos,
      acaoTexto: "Cadastrar serviços",
      acao: function () {
        irParaSecaoAdminOnboarding("secao-servicos");
      },
    },
    {
      id: "profissionais",
      titulo: "Cadastrar profissionais",
      descricao: "Inclua os profissionais que atenderão os clientes.",
      concluido: possuiProfissionais,
      acaoTexto: "Cadastrar profissionais",
      acao: function () {
        irParaSecaoAdminOnboarding("secao-profissionais");
      },
    },
    {
      id: "link",
      titulo: "Copiar link público de agendamento",
      descricao: "Envie o link para clientes pelo WhatsApp, Instagram ou site.",
      concluido: Boolean(tenantSlugLogado && tenantSlugLogado.trim()),
      acaoTexto: "Copiar link",
      acao: copiarLinkPublicoAdmin,
    },
    {
      id: "primeiro-agendamento",
      titulo: "Receber o primeiro agendamento",
      descricao:
        "Quando o primeiro cliente agendar, este passo será concluído automaticamente.",
      concluido: possuiAgendamentos,
      acaoTexto: "Abrir agenda pública",
      acao: function () {
        window.open(obterUrlPublicaTenantAdmin(), "_blank");
      },
    },
  ];
}

function obterChaveOnboardingDispensadoAdmin() {
  return `bitsagenda_onboarding_dispensado_${tenantSlugLogado || "sem_tenant"}`;
}

function dispensarOnboardingAdmin() {
  localStorage.setItem(obterChaveOnboardingDispensadoAdmin(), "sim");

  const card = document.getElementById("card-onboarding-admin");

  if (card) {
    card.style.display = "none";
  }

  exibirMensagemAdmin("Checklist de primeiros passos dispensado.");
}



async function atualizarResumoAdminAposMudanca() {
  if (atualizandoResumoAdmin) {
    return;
  }

  atualizandoResumoAdmin = true;

  try {
    if (typeof ultimoCarregamentoOnboardingAdmin !== "undefined") {
      ultimoCarregamentoOnboardingAdmin = 0;
    }

    await carregarAssinaturaAdmin();
    await carregarOnboardingAdmin();
    renderizarLinkPublicoAdmin();
  } catch (erro) {
    console.warn("Não foi possível atualizar resumo do Admin.", erro);
  } finally {
    atualizandoResumoAdmin = false;
  }
}



function atualizarEstadoOnboardingDashboardAdmin(
    resumo = {}
) {
    const card = document.getElementById(
        "card-onboarding-admin"
    );

    if (!card || !usuarioAdminEhGestor()) {
        return;
    }

    const proximoPasso =
        definirProximoPassoOnboardingAdmin(resumo);

    const concluido = !proximoPasso;

    card.classList.toggle(
        "onboarding-dashboard-concluido",
        concluido
    );

    card.classList.toggle(
        "onboarding-dashboard-pendente",
        !concluido
    );

    card.dataset.estadoOnboarding = concluido
        ? "concluido"
        : "pendente";
}


function renderizarOnboardingAdminComResumo(resumo) {
    renderizarProximoPassoOnboardingAdmin(resumo);
    atualizarEstadoOnboardingDashboardAdmin(resumo);
  const card = document.getElementById("card-onboarding-admin");
  const lista = document.getElementById("onboarding-admin-lista");
  const progresso = document.getElementById("onboarding-admin-progresso");

  if (!card || !lista || !progresso || !tenantSlugLogado) {
    return;
  }

//   const dispensado = localStorage.getItem(
//     obterChaveOnboardingDispensadoAdmin(),
//   );

//   if (dispensado === "sim") {
//     card.style.display = "none";
//     return;
//   }

  const itens = montarChecklistOnboardingAdmin(resumo);

  const totalConcluido = itens.filter(function (item) {
    return item.concluido;
  }).length;

  const itensPendentes = itens.filter(function (item) {
    return !item.concluido;
  });

  if (!itensPendentes.length) {
    card.style.display = "none";
    card.hidden = true;
    card.setAttribute("aria-hidden", "true");

    progresso.textContent = `${totalConcluido}/${itens.length} concluídos`;

    lista.innerHTML = `
        <div class="onboarding-admin-compacto onboarding-admin-concluido">
            <div class="onboarding-admin-compacto-info">
                <span class="onboarding-admin-status">✓</span>

                <div>
                    <strong>Sua agenda já está funcionando</strong>
                    <p>
                        Perfil configurado, serviço cadastrado, profissional cadastrado
                        e primeiro agendamento recebido.
                    </p>
                </div>
            </div>

            <div class="onboarding-admin-compacto-acoes">
                <button
                    type="button"
                    class="btn-secondary btn-onboarding-admin"
                    onclick="mostrarSecaoAdmin('secao-agenda')"
                >
                    Ver agenda
                </button>
            </div>
        </div>
    `;

    return;
  }

  card.style.display = "block";

  progresso.textContent =
    totalConcluido === 1
      ? `${totalConcluido}/${itens.length} concluído`
      : `${totalConcluido}/${itens.length} concluídos`;

  const proximoItem = itensPendentes[0];

  lista.innerHTML = `
        <div class="onboarding-admin-compacto">
            <div class="onboarding-admin-compacto-info">
                <span class="onboarding-admin-status">${totalConcluido + 1}</span>

                <div>
                    <strong>Próximo passo: ${proximoItem.titulo}</strong>
                    <p>${proximoItem.descricao}</p>
                </div>
            </div>

            <div class="onboarding-admin-compacto-acoes">
                <button
                    type="button"
                    class="btn-secondary btn-onboarding-admin"
                    data-onboarding-id="${proximoItem.id}"
                >
                    ${proximoItem.acaoTexto}
                </button>


            </div>
        </div>
    `;

  document.querySelectorAll("[data-onboarding-id]").forEach(function (botao) {
    botao.addEventListener("click", function () {
      const id = botao.getAttribute("data-onboarding-id");

      const item = itens.find(function (checklistItem) {
        return checklistItem.id === id;
      });

      if (item && typeof item.acao === "function") {
        item.acao();
      }
    });
  });
}

async function carregarOnboardingAdmin() {
  if (onboardingAdminCarregando || !tenantSlugLogado) {
    return;
  }

//   if (
//     Date.now() - ultimoCarregamentoOnboardingAdmin <
//     TEMPO_CACHE_ONBOARDING_ADMIN_MS
//   ) {
//     return;
//   }

  onboardingAdminCarregando = true;

  const lista = document.getElementById("onboarding-admin-lista");

  if (lista) {
    lista.innerHTML = "Carregando checklist...";
  }

  try {
    const resumo = await carregarResumoOnboardingAdmin();

    renderizarOnboardingAdminComResumo(resumo);

    ultimoCarregamentoOnboardingAdmin = Date.now();
  } catch (erro) {
    console.error("Erro ao carregar onboarding admin:", erro);

    if (lista) {
      lista.innerHTML = `
                <div class="onboarding-admin-item">
                    <div class="onboarding-admin-item-info">
                        <span class="onboarding-admin-status">!</span>
                        <div>
                            <h4>Não foi possível carregar o checklist</h4>
                            <p>Atualize a página ou tente novamente em alguns instantes.</p>
                        </div>
                    </div>
                </div>
            `;
    }
  } finally {
    onboardingAdminCarregando = false;
  }
}

window.carregarOnboardingAdmin = carregarOnboardingAdmin;


async function iniciarPainel() {
  if (!existeSessaoLocal()) {
    document.getElementById("tela-login").style.display = "flex";

    document.getElementById("painel-principal").style.display = "none";

    return;
  }

    tenantSlugLogado = sincronizarTenantAdminComToken();


  if (!tenantSlugLogado) {
    tenantSlugLogado = obterTenantLogado();
  }

  if (tenantSlugLogado) {
    localStorage.setItem("gesto_tenant", tenantSlugLogado);
  }

  if (!tenantSlugLogado) {
    alert(
      "Não foi possível identificar a empresa logada. Faça login novamente.",
    );
    fazerLogout();
    return;
  }

  atualizarUrlTenantAdmin();

  if (!tenantSlugLogado) {
    exibirMensagemAdmin("Sessão inválida. Faça login novamente.");
    fazerLogout();
    return;
  }

  document.getElementById("tela-login").style.display = "none";

  document.getElementById("painel-principal").style.display = "block";

  document.getElementById("tag-tenant").innerText = `@${tenantSlugLogado}`;

  await carregarContextoUsuarioAdmin();
  await carregarCatalogoPerfisOperacionaisAdmin();

  criarEstruturaFilaEsperaAdmin();

  atualizarLinkPublico();
  registrarListenersDePreview();
  registrarListenersCRM();
  registrarListenersBloqueiosAgenda();
  registrarListenersAgendaVisual();
  registrarListenerPapelAcessoEquipeAdmin();
    inicializarNavegacaoAdmin();
    renderizarLinkPublicoAdmin();

  if (usuarioAdminEhGestor()) {
    carregarUsuariosOperacionaisAdmin();
  }

  carregarAvisosAdmin();
  tratarRetornoCadastroAdmin();
  tratarRetornoPagamentoAdmin();
  carregarAssinaturaAdmin();

  if (usuarioAdminEhGestor()) {
    carregarOnboardingAdmin();
  } else {
    ocultarElementoDashboardAdmin("card-onboarding-admin", true);
  }

  aplicarDashboardLimpoPorPerfilAdmin();

  if (usuarioAdminPodeVerFinanceiroGeral()) {
    await carregarResumoComissoesRepassesAdmin();
  }

  iniciarMonitorNovosAgendamentos();
}

    async function atualizarStatusAgendamento(id, status) {
        const confirmarAlteracao = confirm(
            `Deseja marcar este agendamento como "${traduzirStatusAgendamento(status)}"?`
        );

        if (!confirmarAlteracao) {
            return;
        }

        try {
            await apiRequest(
                `/api/${tenantSlugLogado}/admin/agendamentos/${id}/status`,
                {
                    method: "PUT",
                    auth: true,
                    body: {
                        status,
                    },
                }
            );

            exibirMensagemPainel(
                "Status do agendamento atualizado com sucesso."
            );

            await carregarAgendamentos();

            if (usuarioAdminPodeVerFinanceiroGeral()) {
                await carregarResumoComissoesRepassesAdmin();
            }

            await carregarAgendaVisualDia({
                forcar: true,
            });

            invalidarSecoesAdmin([
                "secao-dashboard",
                "secao-agenda",
                "secao-clientes-crm",
            ]);

        } catch (erro) {
            tratarErro(erro);
        }
    }


    window.atualizarStatusAgendamento = atualizarStatusAgendamento;



function registrarListenersDePreview() {
    if (listenersDePreviewRegistrados) {
        return;
    }

    listenersDePreviewRegistrados = true;

    [
        "nome-publico",
        "endereco",
        "logo-url",
        "logomarca-url",
    ].forEach((id) => {
        const elemento = document.getElementById(id);

        if (elemento) {
            elemento.addEventListener(
                "input",
                atualizarPreviewMarca
            );
        }
    });

    const inputLogoArquivo = document
        .getElementById("logo-arquivo");

    if (inputLogoArquivo) {
        inputLogoArquivo.addEventListener(
            "change",
            () => uploadImagemMarca(
                "logo-arquivo",
                "logo-url",
                "logo"
            )
        );
    }

    const inputLogomarcaArquivo = document
        .getElementById("logomarca-arquivo");

    if (inputLogomarcaArquivo) {
        inputLogomarcaArquivo.addEventListener(
            "change",
            () => uploadImagemMarca(
                "logomarca-arquivo",
                "logomarca-url",
                "logomarca"
            )
        );
    }
}


/* =========================================================
   CONFIGURAÇÕES
========================================================= */

async function carregarStatusAssinaturaAdmin() {
    await carregarConfiguracaoAtual();
}


function empresaAdminEstaBloqueadaManualmente(config) {
    if (!config) {
        return false;
    }

    const statusAssinatura = String(
        config.status_assinatura || ""
    ).trim().toLowerCase();

    return (
        config.empresa_desativada === true
        || statusAssinatura === "desativada"
    );
}


function obterMensagemBloqueioAdmin(config) {
    const statusAssinatura = String(
        config?.status_assinatura || ""
    ).trim().toLowerCase();

    if (
        config?.empresa_desativada === true
        || statusAssinatura === "desativada"
    ) {
        return (
            "Esta empresa foi desativada manualmente pela administração da plataforma. " +
            "A agenda pública está bloqueada e pagamentos não reativam a conta. " +
            "Somente o Painel Mestre SaaS pode reativar o acesso."
        );
    }

    if (config?.acesso_liberado === false) {
        return (
            "O acesso público desta empresa está temporariamente bloqueado. " +
            "Verifique o status do plano ou entre em contato com o suporte da plataforma."
        );
    }

    return "";
}


function atualizarAvisoBloqueioAdmin(config) {
    const aviso = document.getElementById("aviso-bloqueio-admin");
    const texto = document.getElementById("texto-aviso-bloqueio-admin");

    if (!aviso || !texto) {
        return;
    }

    const bloqueada = empresaAdminEstaBloqueadaManualmente(config);

    if (!bloqueada) {
        aviso.style.display = "none";
        texto.innerText = "";
        atualizarBotoesPagamentoAdminBloqueio(false);
        return;
    }

    texto.innerText = obterMensagemBloqueioAdmin(config);
    aviso.style.display = "block";

    atualizarBotoesPagamentoAdminBloqueio(true);
}


function atualizarBotoesPagamentoAdminBloqueio(bloquear) {
    const cards = document.querySelectorAll(".plano-admin-card");

    cards.forEach((card) => {
        card.classList.toggle(
            "bloqueado-pagamento-admin",
            bloquear
        );

        const botoes = card.querySelectorAll("button");

        botoes.forEach((botao) => {
            botao.disabled = bloquear;

            if (bloquear) {
                botao.title = (
                    "Conta bloqueada manualmente. " +
                    "Somente o Painel Mestre SaaS pode reativar."
                );
            } else {
                botao.removeAttribute("title");
            }
        });
    });
}

async function carregarConfiguracaoAtual() {
    if (!adminProntoParaRequisicao()) {
        return;
    }

    const forcar = arguments[0]?.forcar === true;

    if (
        !forcar
        && configuracoesAdminCache
        && Object.keys(configuracoesAdminCache).length > 0
        && cacheAdminAindaValido(
            ultimoCarregamentoConfiguracaoAdmin,
            TEMPO_CACHE_CURTO_ADMIN_MS
        )
    ) {
        atualizarAvisoBloqueioAdmin(configuracoesAdminCache);
        return configuracoesAdminCache;
    }

    if (carregandoConfiguracaoAdmin) {
        return configuracoesAdminCache;
    }

    carregandoConfiguracaoAdmin = true;



    try {
        const config = await apiRequest(
            `/api/${tenantSlugLogado}/configuracoes`,
            {
                auth: true
            }
        );

        configuracoesAdminCache = config || {};

        atualizarAvisoBloqueioAdmin(configuracoesAdminCache);

        const campoAbertura = document.getElementById("hora-abertura");
        const campoFechamento = document.getElementById("hora-fechamento");
        const campoCorTema = document.getElementById("cor-tema");
        const campoCorFundo = document.getElementById("cor-fundo");
        const campoTelefone = document.getElementById("telefone-barbearia");
        const campoNomePublico = document.getElementById("nome-publico");
        const campoLogoUrl = document.getElementById("logo-url");
        const campoLogomarcaUrl = document.getElementById("logomarca-url");
        const campoWhatsapp = document.getElementById("whatsapp-comercial");
        const campoEndereco = document.getElementById("endereco");
        const campoGoogleMaps = document.getElementById("google-maps-url");
        const campoMensagemPublica = document.getElementById("mensagem-publica");
        const campoInstrucoes = document.getElementById("instrucoes");
        const campoInstagram = document.getElementById("instagram-url");
        const campoFacebook = document.getElementById("facebook-url");
        const campoTiktok = document.getElementById("tiktok-url");
        const campoSite = document.getElementById("site-url");
        const campoLimiteCancelamento = document.getElementById(
            "limite-cancelamento-horas"
        );

        if (campoAbertura) campoAbertura.value = config.abertura ?? 9;
        if (campoFechamento) campoFechamento.value = config.fechamento ?? 18;
        if (campoCorTema) campoCorTema.value = config.cor_tema || "#f59e0b";
        if (campoCorFundo) campoCorFundo.value = config.cor_fundo || "#0f172a";
        if (campoTelefone) campoTelefone.value = config.telefone || "";

        if (campoNomePublico) campoNomePublico.value = config.nome_publico || "";
        if (campoLogoUrl) campoLogoUrl.value = config.logo_url || "";
        if (campoLogomarcaUrl) campoLogomarcaUrl.value = config.logomarca_url || "";

        if (campoWhatsapp) {
            campoWhatsapp.value = config.whatsapp_comercial || config.telefone || "";
        }

        if (campoEndereco) campoEndereco.value = config.endereco || "";
        if (campoGoogleMaps) campoGoogleMaps.value = config.google_maps_url || "";
        if (campoMensagemPublica) campoMensagemPublica.value = config.mensagem_publica || "";
        if (campoInstrucoes) campoInstrucoes.value = config.instrucoes || "";
        if (campoInstagram) campoInstagram.value = config.instagram_url || "";
        if (campoFacebook) campoFacebook.value = config.facebook_url || "";
        if (campoTiktok) campoTiktok.value = config.tiktok_url || "";
        if (campoSite) campoSite.value = config.site_url || "";
        if (campoLimiteCancelamento) {
            campoLimiteCancelamento.value =
                config.limite_cancelamento_horas ?? 3;
        }

        marcarCheckbox(
            "captar-whatsapp-lembretes",
            config.captar_whatsapp_lembretes ?? true
        );

        marcarCheckbox(
            "captar-whatsapp-promocoes",
            config.captar_whatsapp_promocoes ?? false
        );

        atualizarPreviewMarca();

        ultimoCarregamentoConfiguracaoAdmin = Date.now();

        return configuracoesAdminCache;

    } catch (erro) {
        console.warn(
            "Configurações ainda não cadastradas:",
            erro
        );

        tratarErroAdmin(erro);

    } finally {
        carregandoConfiguracaoAdmin = false;
    }
}


async function recarregarConfiguracaoAdminAposSalvar() {
  const config = await apiRequest(`/api/${tenantSlugLogado}/configuracoes`, {
    auth: true,
  });

  configuracaoAtual = {
    ...configuracaoAtual,
    ...config,
  };

  configuracoesAdminCache = {
    ...configuracoesAdminCache,
    ...config,
  };

  if (typeof preencherFormularioConfiguracao === "function") {
    preencherFormularioConfiguracao(config);
  }

  if (typeof preencherFormularioConfiguracoes === "function") {
    preencherFormularioConfiguracoes(config);
  }

  atualizarPreviewMarca();

  return config;
}


async function salvarConfiguracao(opcoes = {}) {
  const abertura = Number(document.getElementById("hora-abertura").value || 9);

  const fechamento = Number(
    document.getElementById("hora-fechamento").value || 18,
  );

  const whatsappComercial = valorCampo("whatsapp-comercial", "");
  const telefone = valorCampo("telefone-barbearia", whatsappComercial);

  try {
    const payload = {
      abertura,
      fechamento,
      limite_cancelamento_horas: Number(
        valorCampo("limite-cancelamento-horas", 3),
      ),
      cor_tema: valorCampo("cor-tema", "#f59e0b"),
      cor_fundo: valorCampo("cor-fundo", "#0f172a"),
      endereco: valorCampo("endereco", configuracaoAtual.endereco || ""),
      logo_url: valorCampo("logo-url", configuracaoAtual.logo_url || ""),
      instrucoes: valorCampo("instrucoes", configuracaoAtual.instrucoes || ""),
      telefone,

      nome_publico: valorCampo(
        "nome-publico",
        configuracaoAtual.nome_publico || "",
      ),
      logomarca_url: valorCampo(
        "logomarca-url",
        configuracaoAtual.logomarca_url || "",
      ),

      whatsapp_comercial: whatsappComercial,
      instagram_url: valorCampo(
        "instagram-url",
        configuracaoAtual.instagram_url || "",
      ),
      facebook_url: valorCampo(
        "facebook-url",
        configuracaoAtual.facebook_url || "",
      ),
      tiktok_url: valorCampo("tiktok-url", configuracaoAtual.tiktok_url || ""),
      site_url: valorCampo("site-url", configuracaoAtual.site_url || ""),
      google_maps_url: valorCampo(
        "google-maps-url",
        configuracaoAtual.google_maps_url || "",
      ),

      mensagem_publica: valorCampo(
        "mensagem-publica",
        configuracaoAtual.mensagem_publica || "",
      ),
      captar_whatsapp_lembretes: checkboxMarcado("captar-whatsapp-lembretes"),
      captar_whatsapp_promocoes: checkboxMarcado("captar-whatsapp-promocoes"),
    };

    await apiRequest(`/api/${tenantSlugLogado}/configuracoes`, {
      method: "POST",
      auth: true,
      body: payload,
    });

    await recarregarConfiguracaoAdminAposSalvar();

    configuracaoAtual = {
      ...configuracaoAtual,
      ...payload,
    };

    atualizarPreviewMarca();

    await atualizarResumoAdminAposMudanca();

    if (!opcoes.silencioso) {
      exibirMensagemPainel("Configurações salvas com sucesso.");
    }
  } catch (erro) {
    tratarErro(erro);
  }
}


  /* =========================================================
   PROFISSIONAIS
========================================================= */

async function carregarEquipe() {
    if (!adminProntoParaRequisicao()) {
        return;
    }

    const area = document.getElementById("lista-equipe");

    try {
        const equipe = await apiRequest(
            `/api/${tenantSlugLogado}/profissionais`
        );

        area.innerHTML = "";

        if (!equipe.length) {
            area.innerHTML = criarEstadoVazioAdmin({
              icone: "◎",
              titulo: "Nenhum profissional cadastrado ainda",
              descricao:
                "Adicione pelo menos um profissional para que os clientes possam escolher quem irá atender.",
              textoBotao: "Cadastrar profissional",
              secaoDestino: "secao-profissionais",
            });

            return;
        }

        for (const profissional of equipe) {
            const div = document.createElement("div");

            div.className = "item-lista";

            const comissaoTipo = profissional.comissao_tipo || "nenhuma";
            const comissaoValor = Number(profissional.comissao_valor || 0);

            div.innerHTML = `
                <div class="profissional-info-admin">
                    <strong>${profissional.nome}</strong>
                    <small>
                        Comissao atual: ${formatarResumoComissaoProfissionalAdmin(
                          comissaoTipo,
                          comissaoValor
                        )}
                    </small>
                </div>

                <div class="profissional-comissao-admin">
                    <select id="comissao-tipo-${profissional.id}">
                        <option value="nenhuma" ${comissaoTipo === "nenhuma" ? "selected" : ""}>
                            Sem comissao
                        </option>
                        <option value="percentual" ${comissaoTipo === "percentual" ? "selected" : ""}>
                            Percentual
                        </option>
                        <option value="valor_fixo" ${comissaoTipo === "valor_fixo" ? "selected" : ""}>
                            Valor fixo
                        </option>
                    </select>

                    <input
                        type="number"
                        min="0"
                        step="0.01"
                        id="comissao-valor-${profissional.id}"
                        value="${comissaoValor}"
                        placeholder="Valor"
                    >

                    <button
                        type="button"
                        class="btn-secundario-mini"
                        onclick="salvarComissaoProfissionalAdmin(${profissional.id})"
                    >
                        Salvar comissao
                    </button>

                    <button
                        type="button"
                        class="btn-del-mini"
                        onclick="deletarProfissional(${profissional.id})"
                    >
                        Remover
                    </button>
                </div>
            `;

            area.appendChild(div);
        }

    } catch (erro) {
        tratarErro(erro);
    }
}




function resumirPermissoesUsuarioOperacionalAdmin(permissoes) {
  const lista = Array.isArray(permissoes) ? permissoes : [];

  if (!lista.length) {
    return "Sem permissoes informadas";
  }

  if (lista.includes("*")) {
    return "Acesso total";
  }

  const mapa = {
    ver_dashboard: "Ver painel",
    ver_dashboard_operacional: "Painel operacional",
    ver_agenda_geral: "Agenda geral",
    ver_agenda_propria: "Agenda propria",
    gerenciar_agenda: "Gerenciar agenda",
    criar_agendamento: "Criar agendamento",
    editar_agendamento: "Editar agendamento",
    cancelar_agendamento: "Cancelar agendamento",
    marcar_falta: "Marcar falta",
    ver_clientes: "Ver clientes",
    gerenciar_clientes: "Gerenciar clientes",
    criar_cliente: "Criar cliente",
    editar_cliente: "Editar cliente",
    ver_servicos: "Ver servicos",
    ver_profissionais: "Ver profissionais",
    gerenciar_bloqueios: "Gerenciar bloqueios",
    concluir_agendamento: "Concluir agendamento",
    ver_financeiro_proprio: "Financeiro proprio",
    ver_comissao_propria: "Comissao propria",
  };

  return lista
    .slice(0, 8)
    .map((permissao) => mapa[permissao] || permissao)
    .join(", ");
}



function atualizarCampoProfissionalPorPapelAcessoAdmin() {
  const selectPapel = document.getElementById("acesso-equipe-papel");
  const selectProfissional = document.getElementById("acesso-equipe-profissional");

  if (!selectPapel || !selectProfissional) {
    return;
  }

  const campo = selectProfissional.closest(".campo");
  const papel = String(selectPapel.value || "prestador").trim().toLowerCase();
  const ehPrestador = papel === "prestador";

  if (campo) {
    campo.hidden = !ehPrestador;
    campo.setAttribute("aria-hidden", String(!ehPrestador));
    campo.style.display = ehPrestador ? "" : "none";
  }

  selectProfissional.required = ehPrestador;

  if (!ehPrestador) {
    selectProfissional.value = "";
  }
}

function registrarListenerPapelAcessoEquipeAdmin() {
  const selectPapel = document.getElementById("acesso-equipe-papel");

  if (!selectPapel || selectPapel.dataset.listenerPapelAcesso === "true") {
    return;
  }

  selectPapel.dataset.listenerPapelAcesso = "true";
  selectPapel.addEventListener("change", atualizarCampoProfissionalPorPapelAcessoAdmin);

  atualizarCampoProfissionalPorPapelAcessoAdmin();
}


function obterLabelPapelOperacionalAdmin(papel) {
  const mapa = {
    gestor: "Gestor",
    recepcao: "Recepcao",
    prestador: "Prestador",
  };

  return mapa[String(papel || "").trim().toLowerCase()] || "Operacional";
}

async function preencherProfissionaisUsuarioOperacionalAdmin() {
  const select = document.getElementById("acesso-equipe-profissional");

  if (!select || !adminProntoParaRequisicao()) {
    return;
  }

  const valorAtual = select.value;

  select.innerHTML = '<option value="">Selecione um profissional</option>';

  try {
    const profissionais = await apiRequest(
      `/api/${tenantSlugLogado}/profissionais`,
      {
        auth: true,
      }
    );

    for (const profissional of profissionais || []) {
      const option = document.createElement("option");
      option.value = profissional.nome;
      option.textContent = profissional.nome;
      select.appendChild(option);
    }

    if (valorAtual) {
      select.value = valorAtual;
    }
  } catch (erro) {
    console.error("Erro ao carregar profissionais para acessos:", erro);
  }
}

function renderizarUsuariosOperacionaisAdmin(usuarios) {
  const area = document.getElementById("lista-usuarios-operacionais");

  if (!area) {
    return;
  }

  const lista = Array.isArray(usuarios) ? usuarios : [];

  if (!lista.length) {
    area.innerHTML = criarEstadoVazioAdmin({
      icone: "?",
      titulo: "Nenhum acesso cadastrado ainda",
      descricao:
        "Crie acessos para recepcao ou prestadores entrarem com login pr?prio.",
      textoBotao: "Criar primeiro acesso",
      secaoDestino: "secao-profissionais",
    });

    return;
  }

  area.innerHTML = "";

  for (const usuario of lista) {
    const item = document.createElement("div");
    item.className = "item-lista";

    const papel = obterLabelPapelOperacionalAdmin(usuario.papel);
    const status = usuario.ativo ? "Ativo" : "Inativo";
    const profissional = usuario.profissional_nome || "Sem vinculo";

    const textoBotaoStatus = usuario.ativo ? "Desativar" : "Reativar";
    const proximoStatus = usuario.ativo ? "false" : "true";

    const botaoExcluir = usuario.ativo
      ? ""
      : `
        <button
          type="button"
          class="btn-del-mini"
          onclick="excluirUsuarioOperacionalAdmin(${usuario.id})"
          title="Excluir definitivamente este acesso"
        >
          Excluir acesso
        </button>
      `;

    item.innerHTML = `
      <div>
        <strong>${usuario.nome || "-"}</strong>
        <small>
          ${usuario.email || "-"} - ${papel} - ${profissional} - ${status}
        </small>
      </div>

      <div
        style="
          display: flex;
          gap: 8px;
          flex-wrap: wrap;
          justify-content: flex-end;
        "
      >
        <button
          type="button"
          class="btn-del-mini"
          onclick="alternarStatusUsuarioOperacionalAdmin(${usuario.id}, ${proximoStatus})"
        >
          ${textoBotaoStatus}
        </button>

        ${botaoExcluir}
      </div>
    `;

    area.appendChild(item);
  }
}

async function carregarUsuariosOperacionaisAdmin() {
  if (!adminProntoParaRequisicao()) {
    return;
  }

  if (carregandoAcessosEquipeAdmin) {
    return;
  }

  carregandoAcessosEquipeAdmin = true;

  const area = document.getElementById("lista-usuarios-operacionais");

  if (!area) {
    return;
  }

  area.innerHTML = criarEstadoVazioAdmin({
    icone: "?",
    titulo: "Carregando acessos",
    descricao: "Buscando usu?rios operacionais da equipe.",
  });

  try {
    await preencherProfissionaisUsuarioOperacionalAdmin();

    const resposta = await apiRequest(
      `/api/${tenantSlugLogado}/admin/usuarios-operacionais`,
      {
        auth: true,
      }
    );

    renderizarUsuariosOperacionaisAdmin(resposta.usuarios || []);
  } catch (erro) {
    tratarErro(erro);
  } finally {
    carregandoAcessosEquipeAdmin = false;
  }
}

async function salvarUsuarioOperacionalAdmin() {
  if (!adminProntoParaRequisicao()) {
    return;
  }

  const nome = obterValorCampo("acesso-equipe-nome", "");
  const email = obterValorCampo("acesso-equipe-email", "");
  const senha = obterValorCampo("acesso-equipe-senha", "");
  const papel = obterValorCampo("acesso-equipe-papel", "prestador");
  const profissionalNome = papel === "prestador"
    ? obterValorCampo("acesso-equipe-profissional", "")
    : "";
  const ativo = obterValorCampo("acesso-equipe-ativo", "true") === "true";

  if (!nome || !email || !senha) {
    exibirMensagemAdmin("Informe nome, e-mail e senha do acesso.");
    return;
  }

  if (papel === "prestador" && !profissionalNome) {
    exibirMensagemAdmin("Prestador precisa estar vinculado a um profissional.");
    return;
  }

  try {
    await apiRequest(
      `/api/${tenantSlugLogado}/admin/usuarios-operacionais`,
      {
        method: "POST",
        auth: true,
        body: {
          nome,
          email,
          senha,
          papel,
          profissional_nome: profissionalNome || null,
          ativo,
        },
      }
    );

    document.getElementById("acesso-equipe-nome").value = "";
    document.getElementById("acesso-equipe-email").value = "";
    document.getElementById("acesso-equipe-senha").value = "";
    document.getElementById("acesso-equipe-papel").value = "prestador";
    document.getElementById("acesso-equipe-profissional").value = "";
    document.getElementById("acesso-equipe-ativo").value = "true";
    atualizarCampoProfissionalPorPapelAcessoAdmin();

    await carregarUsuariosOperacionaisAdmin();

    exibirMensagemPainel("Acesso operacional criado com sucesso.");
  } catch (erro) {
    tratarErro(erro);
  }
}


async function alternarStatusUsuarioOperacionalAdmin(usuarioId, ativo) {
  if (!adminProntoParaRequisicao()) {
    return;
  }

  const acao = ativo ? "reativar" : "desativar";

  if (!confirm(`Deseja ${acao} este acesso da equipe?`)) {
    return;
  }

  try {
    await apiRequest(
      `/api/${tenantSlugLogado}/admin/usuarios-operacionais/${usuarioId}`,
      {
        method: "PUT",
        auth: true,
        body: {
          ativo,
        },
      }
    );

    await carregarUsuariosOperacionaisAdmin();

    exibirMensagemPainel(
      ativo
        ? "Acesso reativado com sucesso."
        : "Acesso desativado com sucesso."
    );
  } catch (erro) {
    tratarErro(erro);
  }
}


/* ==========================================================
   EXCLUSAO_ACESSO_OPERACIONAL_V1
   ========================================================== */

async function excluirUsuarioOperacionalAdmin(
  usuarioId
) {
  if (!adminProntoParaRequisicao()) {
    return;
  }

  const confirmou = confirm(
    "Excluir definitivamente este acesso?\n\n"
    + "O login sera removido e nao podera mais "
    + "ser reativado.\n\n"
    + "O profissional, agendamentos, comissoes "
    + "e historico nao serao excluidos."
  );

  if (!confirmou) {
    return;
  }

  try {

    await apiRequest(
      `/api/${tenantSlugLogado}/admin/usuarios-operacionais/${usuarioId}`,
      {
        method: "DELETE",
        auth: true,
      }
    );

    await carregarUsuariosOperacionaisAdmin();

    exibirMensagemPainel(
      "Acesso operacional excluido com sucesso."
    );

  } catch (erro) {
    tratarErro(erro);
  }
}


window.excluirUsuarioOperacionalAdmin =
  excluirUsuarioOperacionalAdmin;

window.alternarStatusUsuarioOperacionalAdmin =
  alternarStatusUsuarioOperacionalAdmin;


window.carregarUsuariosOperacionaisAdmin = carregarUsuariosOperacionaisAdmin;
window.salvarUsuarioOperacionalAdmin = salvarUsuarioOperacionalAdmin;


function agendarCarregamentoAcessosEquipeAdmin() {
    window.setTimeout(() => {
        const secaoEquipe = document.getElementById("secao-profissionais");
        const listaAcessos = document.getElementById("lista-usuarios-operacionais");

        if (!secaoEquipe || !listaAcessos) {
            return;
        }

        const secaoVisivel =
            secaoEquipe.classList.contains("ativa")
            || secaoEquipe.style.display !== "none";

        if (!secaoVisivel) {
            return;
        }

        carregarUsuariosOperacionaisAdmin();
    }, 250);
}

document.addEventListener("click", (evento) => {
    const alvo = evento.target?.closest?.(
        '[data-secao="secao-profissionais"], [onclick*="secao-profissionais"]'
    );

    if (!alvo) {
        return;
    }

    agendarCarregamentoAcessosEquipeAdmin();
});




function formatarResumoComissaoProfissionalAdmin(tipo, valor) {
    const tipoNormalizado = String(tipo || "nenhuma").trim().toLowerCase();
    const valorNumerico = Number(valor || 0);

    if (tipoNormalizado === "percentual") {
        return `${valorNumerico}% sobre atendimentos concluidos`;
    }

    if (tipoNormalizado === "valor_fixo") {
        return `${formatarMoeda(valorNumerico)} por atendimento concluido`;
    }

    return "sem comissao configurada";
}

async function salvarComissaoProfissionalAdmin(profissionalId) {
    if (!adminProntoParaRequisicao()) {
        return;
    }

    const campoTipo = document.getElementById(`comissao-tipo-${profissionalId}`);
    const campoValor = document.getElementById(`comissao-valor-${profissionalId}`);

    if (!campoTipo || !campoValor) {
        exibirMensagemAdmin("Campos de comissao nao encontrados.");
        return;
    }

    const comissaoTipo = campoTipo.value || "nenhuma";
    const comissaoValor = Number(campoValor.value || 0);

    try {
        await apiRequest(
            `/api/${tenantSlugLogado}/profissionais/${profissionalId}/comissao`,
            {
                method: "PUT",
                auth: true,
                body: {
                    comissao_tipo: comissaoTipo,
                    comissao_valor: comissaoValor,
                },
            }
        );

        await carregarEquipe();

        exibirMensagemPainel("Comissao do profissional atualizada com sucesso.");
    } catch (erro) {
        tratarErro(erro);
    }
}

window.salvarComissaoProfissionalAdmin = salvarComissaoProfissionalAdmin;
window.salvarProfissionaisServicoAdmin = salvarProfissionaisServicoAdmin;


async function salvarProfissional() {
  const input = document.getElementById("novo-prof-nome");
  const nome = input.value.trim();

  if (!nome) {
    exibirMensagemAdmin("Informe o nome do profissional.");
    return;
  }

  try {
    await apiRequest(`/api/${tenantSlugLogado}/profissionais`, {
      method: "POST",
      auth: true,
      body: { nome },
    });

    input.value = "";

    await carregarEquipe();
    await atualizarResumoAdminAposMudanca();

    invalidarSecoesAdmin([
      "secao-dashboard",
      "secao-configuracoes",
      "secao-agenda",
      "secao-bloqueios-agenda",
    ]);

      exibirMensagemPainel("Profissional adicionado com sucesso.");

  } catch (erro) {
    tratarErro(erro);
  }
}


async function deletarProfissional(id) {
    if (!confirm("Deseja remover este profissional?")) {
        return;
    }

    try {
        await apiRequest(
            `/api/${tenantSlugLogado}/profissionais/${id}`,
            {
                method: "DELETE",
                auth: true
            }
        );

        await carregarEquipe();
        await atualizarResumoAdminAposMudanca();

        exibirMensagemPainel("Profissional removido com sucesso.");

    } catch (erro) {
        tratarErro(erro);
    }
}


/* =========================================================
   SERVIÇOS
========================================================= */


async function obterProfissionaisAptosServicoAdmin(servicoId) {
    try {
        const resposta = await apiRequest(
            `/api/${tenantSlugLogado}/servicos/${servicoId}/profissionais`,
            {
                auth: true,
            }
        );

        return resposta?.profissionais || [];
    } catch (erro) {
        console.warn("Nao foi possivel carregar profissionais aptos do servico.", erro);
        return [];
    }
}

function obterIdsProfissionaisSelecionadosServicoAdmin(servicoId) {
    return Array.from(
        document.querySelectorAll(
            `[data-servico-profissional="${servicoId}"]:checked`
        )
    ).map((checkbox) => Number(checkbox.value)).filter(Boolean);
}

async function salvarProfissionaisServicoAdmin(servicoId) {
    if (!adminProntoParaRequisicao()) {
        return;
    }

    const idServico = Number(servicoId);
    const profissionalIds = obterIdsProfissionaisSelecionadosServicoAdmin(idServico);

    console.log("Salvando profissionais aptos do servico.", {
        servicoId: idServico,
        profissionalIds,
    });

    try {
        const resposta = await apiRequest(
            `/api/${tenantSlugLogado}/servicos/${idServico}/profissionais`,
            {
                method: "PUT",
                auth: true,
                body: {
                    profissional_ids: profissionalIds,
                },
            }
        );

        console.log("Profissionais aptos atualizados.", resposta);

        ultimoCarregamentoServicosAdmin = 0;

        await carregarServicos({
            forcar: true,
        });

        exibirMensagemPainel("Profissionais aptos do servico atualizados com sucesso.");
    } catch (erro) {
        console.error("Erro ao salvar profissionais aptos do servico.", erro);
        tratarErro(erro);
    }
}

function formatarComissaoServicoAdmin(profissional) {
    const tipo = String(
        profissional?.comissao_tipo || "nenhuma"
    ).trim().toLowerCase();

    const valor = Number(
        profissional?.comissao_valor || 0
    );

    if (tipo === "percentual") {
        return `${valor}%`;
    }

    if (tipo === "valor_fixo") {
        return `${formatarMoeda(valor)} / atendimento`;
    }

    return "Sem comiss\u00e3o";
}


function renderizarProfissionaisServicoAdmin(
    servico,
    profissionais,
    profissionaisAptos
) {
    const aptosIds = new Set(
        (profissionaisAptos || []).map(
            (profissional) => Number(profissional.id)
        )
    );

    if (!profissionais.length) {
        return `
            <div class="servico-profissionais-admin">
                <small>
                    Nenhum profissional cadastrado ainda.
                </small>
            </div>
        `;
    }

    const nomesAptos = (profissionaisAptos || [])
        .map((profissional) => profissional.nome)
        .filter(Boolean);

    const servicoRestrito = nomesAptos.length > 0;

    const resumoAptos = servicoRestrito
        ? nomesAptos.join(", ")
        : "Todos os profissionais cadastrados podem executar este servi\u00e7o.";

    const selo = servicoRestrito
        ? '<span class="selo-vinculo-servico-admin restrito">Restrito</span>'
        : '<span class="selo-vinculo-servico-admin livre">Todos executam</span>';

    const ajuda = servicoRestrito
        ? "Somente os profissionais marcados aparecem na agenda p\u00fablica para este servi\u00e7o."
        : "Sem restri\u00e7\u00e3o espec\u00edfica: todos os profissionais aparecem para este servi\u00e7o.";

    const opcoes = profissionais.map(
        (profissional) => {
            const checked = aptosIds.has(
                Number(profissional.id)
            )
                ? "checked"
                : "";

            return `
                <article class="profissional-servico-linha-admin">
                    <label class="cabecalho-profissional-servico-admin">
                        <input
                            type="checkbox"
                            value="${profissional.id}"
                            data-servico-profissional="${servico.id}"
                            ${checked}
                        >

                        <span class="nome-profissional-servico-admin">
                            ${escaparHtmlAdmin(
                                profissional.nome
                            )}
                        </span>
                    </label>

                    <div class="comissao-profissional-servico-admin">
                        <span>
                            Comiss\u00e3o do profissional
                        </span>

                        <strong>
                            ${formatarComissaoServicoAdmin(
                                profissional
                            )}
                        </strong>

                        <button
                            type="button"
                            class="btn-link-servico-admin"
                            onclick="abrirComissaoProfissionalServicoAdmin(${profissional.id})"
                        >
                            Editar comiss\u00e3o
                        </button>
                    </div>
                </article>
            `;
        }
    ).join("");

    return `
        <div class="servico-profissionais-admin">
            <div class="cabecalho-vinculo-servico-admin">
                ${selo}

                <small>
                    <strong>Aptos:</strong>
                    ${resumoAptos}
                </small>
            </div>

            <small class="ajuda-vinculo-servico-admin">
                ${ajuda}
            </small>

            <div class="grid-vinculos-servico-admin">
                ${opcoes}
            </div>

            <button
                type="button"
                class="btn-secundario"
                onclick="salvarProfissionaisServicoAdmin(${servico.id})"
            >
                Salvar profissionais aptos
            </button>
        </div>
    `;
}


function abrirComissaoProfissionalServicoAdmin(
    profissionalId
) {
    const profissional = profissionaisAdminGestaoCache.find(
        (item) => Number(item.id) === Number(profissionalId)
    );

    if (!profissional) {
        exibirMensagemAdmin(
            "Profissional n\u00e3o encontrado."
        );
        return;
    }

    const tipoAtual = String(
        profissional.comissao_tipo || "nenhuma"
    );

    const tipoInformado = prompt(
        [
            `Comiss\u00e3o global de ${profissional.nome}.`,
            "",
            "Informe:",
            "- nenhuma",
            "- percentual",
            "- valor_fixo",
        ].join("\n"),
        tipoAtual
    );

    if (tipoInformado === null) {
        return;
    }

    const tipo = String(tipoInformado)
        .trim()
        .toLowerCase();

    if (
        ![
            "nenhuma",
            "percentual",
            "valor_fixo",
        ].includes(tipo)
    ) {
        exibirMensagemAdmin(
            "Use nenhuma, percentual ou valor_fixo."
        );
        return;
    }

    let valor = 0;

    if (tipo !== "nenhuma") {
        const valorInformado = prompt(
            tipo === "percentual"
                ? "Informe o percentual da comiss\u00e3o:"
                : "Informe o valor fixo por atendimento:",
            String(profissional.comissao_valor || 0)
        );

        if (valorInformado === null) {
            return;
        }

        valor = Number(
            String(valorInformado)
                .replace(",", ".")
        );

        if (!Number.isFinite(valor) || valor < 0) {
            exibirMensagemAdmin(
                "Informe um valor de comiss\u00e3o v\u00e1lido."
            );
            return;
        }
    }

    salvarComissaoProfissionalServicoAdmin(
        profissional.id,
        tipo,
        valor
    );
}


async function salvarComissaoProfissionalServicoAdmin(
    profissionalId,
    tipo,
    valor
) {
    try {
        await apiRequest(
            `/api/${tenantSlugLogado}/profissionais/${profissionalId}/comissao`,
            {
                method: "PUT",
                auth: true,
                body: {
                    comissao_tipo: tipo,
                    comissao_valor: valor,
                },
            }
        );

        ultimoCarregamentoServicosAdmin = 0;

        await carregarServicos({
            forcar: true,
        });

        exibirMensagemPainel(
            "Comiss\u00e3o do profissional atualizada."
        );
    } catch (erro) {
        tratarErro(erro);
    }
}


async function carregarServicos(opcoes = {}) {
    if (!adminProntoParaRequisicao()) {
        return;
    }

    const forcar = opcoes?.forcar === true;
    const area = document.getElementById("lista-cardapio");

    if (!area) {
        return;
    }

    if (
        !forcar
        && cacheAdminAindaValido(
            ultimoCarregamentoServicosAdmin,
            TEMPO_CACHE_CURTO_ADMIN_MS
        )
    ) {
        return;
    }

    if (carregandoServicosAdmin) {
        return;
    }

    carregandoServicosAdmin = true;

    area.innerHTML = criarEstadoVazioAdmin({
        icone: "\u23F3",
        titulo: "Carregando servicos",
        descricao: "Buscando servicos e profissionais aptos.",
    });

    try {
        const [servicosResposta, profissionaisResposta] = await Promise.all([
            apiRequest(`/api/${tenantSlugLogado}/servicos`, {
                auth: true,
            }),
            apiRequest(`/api/${tenantSlugLogado}/profissionais`, {
                auth: true,
            }),
        ]);

        const servicos = Array.isArray(servicosResposta)
            ? servicosResposta
            : servicosResposta?.servicos || [];

        const profissionais = Array.isArray(profissionaisResposta)
            ? profissionaisResposta
            : profissionaisResposta?.profissionais || [];

        servicosAdminGestaoCache = servicos;
        profissionaisAdminGestaoCache = profissionais;

        if (!servicos.length) {
            area.innerHTML = criarEstadoVazioAdmin({
                icone: "\u23F3",
                titulo: "Nenhum servico cadastrado ainda",
                descricao: "Cadastre os servicos para que os clientes possam agendar.",
                textoBotao: "Cadastrar servico",
                secaoDestino: "secao-servicos",
            });

            ultimoCarregamentoServicosAdmin = Date.now();
            return;
        }

        const vinculosPorServico = await Promise.all(
            servicos.map(async (servico) => ({
                servicoId: servico.id,
                profissionaisAptos: await obterProfissionaisAptosServicoAdmin(servico.id),
            }))
        );

        const mapaAptos = new Map(
            vinculosPorServico.map((item) => [
                Number(item.servicoId),
                item.profissionaisAptos,
            ])
        );

        area.innerHTML = "";

        for (const servico of servicos) {
            const profissionaisAptos = mapaAptos.get(Number(servico.id)) || [];

            const nomeServicoSeguro = escaparHtmlAdmin(
                servico.nome
            );

            const item = document.createElement("div");
            item.className = "card-servico-admin";
            item.innerHTML = `
                <div class="topo-card-servico-admin">
                    <div>
                        <span class="rotulo-card-servico-admin">
                            Servi\u00e7o
                        </span>

                        <strong class="nome-card-servico-admin">
                            ${nomeServicoSeguro}
                        </strong>
                    </div>

                    <div class="acoes-card-servico-admin">
                        <button
                            type="button"
                            class="btn-secundario"
                            onclick="abrirEdicaoServicoAdmin(${servico.id})"
                        >
                            Editar servi\u00e7o
                        </button>

                        <button
                            type="button"
                            class="btn-perigo-servico-admin"
                            onclick="deletarServico(${servico.id})"
                        >
                            Excluir
                        </button>
                    </div>
                </div>

                <div class="metricas-card-servico-admin">
                    <div>
                        <span>Pre\u00e7o</span>
                        <strong>
                            ${formatarMoeda(servico.preco)}
                        </strong>
                    </div>

                    <div>
                        <span>Dura\u00e7\u00e3o</span>
                        <strong>
                            ${formatarDuracaoServicoAdmin(
                                servico.duracao
                            )}
                        </strong>
                    </div>
                </div>

                <div
                    class="editor-servico-admin"
                    id="editor-servico-${servico.id}"
                    hidden
                >
                    <div class="editor-servico-grid-admin">
                        <label>
                            <span>Nome</span>
                            <input
                                id="editar-servico-nome-${servico.id}"
                                type="text"
                            >
                        </label>

                        <label>
                            <span>Pre\u00e7o</span>
                            <input
                                id="editar-servico-preco-${servico.id}"
                                type="number"
                                min="0.01"
                                step="0.01"
                            >
                        </label>

                        <label>
                            <span>Dura\u00e7\u00e3o</span>
                            <div class="duracao-com-unidade-admin">
                                <input
                                    id="editar-servico-duracao-${servico.id}"
                                    type="number"
                                    min="1"
                                    step="1"
                                    inputmode="decimal"
                                >

                                <select
                                    id="editar-servico-unidade-${servico.id}"
                                    onchange="atualizarUnidadeEdicaoServicoAdmin(${servico.id})"
                                >
                                    <option value="minutos">Minutos</option>
                                    <option value="horas">Horas</option>
                                </select>
                            </div>
                        </label>
                    </div>

                    <small>
                        Nome e dura\u00e7\u00e3o ficam protegidos enquanto
                        existirem agendamentos confirmados.
                        O pre\u00e7o pode ser atualizado normalmente.
                    </small>

                    <div class="acoes-editor-servico-admin">
                        <button
                            type="button"
                            class="btn-secundario"
                            onclick="fecharEdicaoServicoAdmin(${servico.id})"
                        >
                            Cancelar
                        </button>

                        <button
                            type="button"
                            onclick="salvarEdicaoServicoAdmin(${servico.id})"
                        >
                            Salvar altera\u00e7\u00f5es
                        </button>
                    </div>
                </div>

                ${renderizarProfissionaisServicoAdmin(
                    servico,
                    profissionais,
                    profissionaisAptos
                )}
            `;

            area.appendChild(item);
        }

        ultimoCarregamentoServicosAdmin = Date.now();
    } catch (erro) {
        tratarErro(erro);
    } finally {
        carregandoServicosAdmin = false;
    }
}



function formatarDuracaoServicoAdmin(duracaoMinutos) {
    const total = Number(duracaoMinutos);

    if (!Number.isFinite(total) || total <= 0) {
        return "-";
    }

    const minutosTotais = Math.round(total);

    if (minutosTotais < 60) {
        return `${minutosTotais} min`;
    }

    const horas = Math.floor(
        minutosTotais / 60
    );

    const minutos = minutosTotais % 60;

    if (minutos === 0) {
        return `${horas}h`;
    }

    return `${horas}h ${minutos}min`;
}


function converterDuracaoServicoParaMinutosAdmin(
    valorInformado,
    unidade
) {
    const valor = Number(
        String(valorInformado ?? "")
            .trim()
            .replace(",", ".")
    );

    if (!Number.isFinite(valor) || valor <= 0) {
        return null;
    }

    const minutos = unidade === "horas"
        ? valor * 60
        : valor;

    const minutosInteiros = Math.round(minutos);

    if (
        !Number.isFinite(minutosInteiros)
        || minutosInteiros <= 0
    ) {
        return null;
    }

    return minutosInteiros;
}


function configurarCampoDuracaoServicoAdmin(
    input,
    unidade
) {
    if (!input || !unidade) {
        return;
    }

    if (unidade.value === "horas") {
        input.min = "0.01";
        input.step = "0.01";
        input.placeholder = "Ex: 1.5";
        return;
    }

    input.min = "1";
    input.step = "1";
    input.placeholder = "Ex: 30";
}


function atualizarUnidadeNovoServicoAdmin() {
    configurarCampoDuracaoServicoAdmin(
        document.getElementById(
            "novo-servico-duracao"
        ),
        document.getElementById(
            "novo-servico-unidade"
        )
    );
}


function atualizarUnidadeEdicaoServicoAdmin(servicoId) {
    configurarCampoDuracaoServicoAdmin(
        document.getElementById(
            `editar-servico-duracao-${servicoId}`
        ),
        document.getElementById(
            `editar-servico-unidade-${servicoId}`
        )
    );
}


function abrirEdicaoServicoAdmin(servicoId) {
    const servico = servicosAdminGestaoCache.find(
        (item) => Number(item.id) === Number(servicoId)
    );

    if (!servico) {
        exibirMensagemAdmin(
            "Servi\u00e7o n\u00e3o encontrado."
        );
        return;
    }

    const editor = document.getElementById(
        `editor-servico-${servico.id}`
    );

    const nome = document.getElementById(
        `editar-servico-nome-${servico.id}`
    );

    const preco = document.getElementById(
        `editar-servico-preco-${servico.id}`
    );

    const duracao = document.getElementById(
        `editar-servico-duracao-${servico.id}`
    );

    const unidadeDuracao = document.getElementById(
        `editar-servico-unidade-${servico.id}`
    );

    if (
        !editor
        || !nome
        || !preco
        || !duracao
        || !unidadeDuracao
    ) {
        return;
    }

    nome.value = servico.nome || "";
    preco.value = Number(servico.preco || 0);

    const duracaoMinutos = Number(
        servico.duracao || 0
    );

    if (
        duracaoMinutos >= 60
        && duracaoMinutos % 15 === 0
    ) {
        unidadeDuracao.value = "horas";
        duracao.value = Number(
            (duracaoMinutos / 60).toFixed(2)
        );
    } else {
        unidadeDuracao.value = "minutos";
        duracao.value = duracaoMinutos;
    }

    configurarCampoDuracaoServicoAdmin(
        duracao,
        unidadeDuracao
    );

    editor.hidden = false;
    nome.focus();
}


function fecharEdicaoServicoAdmin(servicoId) {
    const editor = document.getElementById(
        `editor-servico-${servicoId}`
    );

    if (editor) {
        editor.hidden = true;
    }
}


async function salvarEdicaoServicoAdmin(servicoId) {
    const nome = String(
        document.getElementById(
            `editar-servico-nome-${servicoId}`
        )?.value || ""
    ).trim();

    const preco = Number(
        document.getElementById(
            `editar-servico-preco-${servicoId}`
        )?.value || 0
    );

    const inputDuracao = document.getElementById(
        `editar-servico-duracao-${servicoId}`
    );

    const unidadeDuracao = document.getElementById(
        `editar-servico-unidade-${servicoId}`
    );

    const duracao = converterDuracaoServicoParaMinutosAdmin(
        inputDuracao?.value,
        unidadeDuracao?.value
    );

    if (
        !nome
        || !Number.isFinite(preco)
        || preco <= 0
        || !Number.isInteger(duracao)
        || duracao <= 0
    ) {
        exibirMensagemAdmin(
            "Informe nome, pre\u00e7o positivo e dura\u00e7\u00e3o v\u00e1lida."
        );
        return;
    }

    try {
        await apiRequest(
            `/api/${tenantSlugLogado}/servicos/${servicoId}`,
            {
                method: "PUT",
                auth: true,
                body: {
                    nome,
                    preco,
                    duracao,
                },
            }
        );

        ultimoCarregamentoServicosAdmin = 0;

        await carregarServicos({
            forcar: true,
        });

        invalidarSecoesAdmin([
            "secao-dashboard",
            "secao-configuracoes",
            "secao-agenda",
            "secao-bloqueios-agenda",
        ]);

        exibirMensagemPainel(
            "Servi\u00e7o atualizado com sucesso."
        );
    } catch (erro) {
        tratarErro(erro);
    }
}


async function salvarServico() {
    const inputNome = document.getElementById("novo-servico-nome");
    const inputPreco = document.getElementById("novo-servico-preco");
    const inputDuracao = document.getElementById("novo-servico-duracao");
    const inputUnidadeDuracao = document.getElementById(
        "novo-servico-unidade"
    );

    const nome = inputNome.value.trim();

    const preco = Number(
        inputPreco.value.replace(",", ".")
    );

    const duracao = converterDuracaoServicoParaMinutosAdmin(
        inputDuracao.value,
        inputUnidadeDuracao?.value
    );

    if (
        !nome
        || !Number.isFinite(preco)
        || preco <= 0
        || !Number.isInteger(duracao)
        || duracao <= 0
    ) {
        exibirMensagemAdmin(
            "Informe um serviço, um preço positivo e uma duração válida."
        );

        return;
    }

    try {
        await apiRequest(
            `/api/${tenantSlugLogado}/servicos`,
            {
                method: "POST",
                auth: true,
                body: {
                    nome,
                    preco,
                    duracao
                }
            }
        );

        inputNome.value = "";
        inputPreco.value = "";
        inputDuracao.value = "";

        if (inputUnidadeDuracao) {
            inputUnidadeDuracao.value = "minutos";

            configurarCampoDuracaoServicoAdmin(
                inputDuracao,
                inputUnidadeDuracao
            );
        }

        await carregarServicos();
        await atualizarResumoAdminAposMudanca();

        invalidarSecoesAdmin([
            "secao-dashboard",
            "secao-configuracoes",
            "secao-agenda",
            "secao-bloqueios-agenda",
        ]);

        exibirMensagemPainel(
            "Serviço adicionado com sucesso."
        );

    } catch (erro) {
        tratarErro(erro);
    }
}


async function deletarServico(id) {
    const servico = servicosAdminGestaoCache.find(
        (item) => Number(item.id) === Number(id)
    );

    const nome = servico?.nome || "este servi\u00e7o";

    const confirmado = confirm(
        [
            `Excluir "${nome}" do card\u00e1pio?`,
            "",
            "Os atendimentos hist\u00f3ricos ser\u00e3o preservados.",
            "A exclus\u00e3o ser\u00e1 bloqueada se houver",
            "agendamentos confirmados para este servi\u00e7o.",
        ].join("\n")
    );

    if (!confirmado) {
        return;
    }

    try {
        await apiRequest(
            `/api/${tenantSlugLogado}/servicos/${id}`,
            {
                method: "DELETE",
                auth: true,
            }
        );

        ultimoCarregamentoServicosAdmin = 0;

        await carregarServicos({
            forcar: true,
        });

        await atualizarResumoAdminAposMudanca();

        invalidarSecoesAdmin([
            "secao-dashboard",
            "secao-configuracoes",
            "secao-agenda",
            "secao-bloqueios-agenda",
        ]);

        exibirMensagemPainel(
            "Servi\u00e7o exclu\u00eddo do card\u00e1pio."
        );
    } catch (erro) {
        tratarErro(erro);
    }
}


/* =========================================================
   AGENDA E FATURAMENTO
========================================================= */


function usuarioAdminEhGestor() {
  return obterPapelUsuarioAdmin() === "gestor"
    || obterPermissoesUsuarioAdmin().includes("*");
}

function usuarioAdminEhRecepcao() {
  return obterPapelUsuarioAdmin() === "recepcao";
}

function usuarioAdminPodeVerFinanceiroGeral() {
  return usuarioAdminEhGestor();
}

function aplicarVisibilidadeBlocosFinanceirosDinamicosAdmin() {
  const podeVerFinanceiroGeral =
    usuarioAdminPodeVerFinanceiroGeral();

  const relatorio =
    document.getElementById(
      "relatorio-financeiro-periodo-admin"
    );

  if (relatorio) {
    relatorio.hidden = !podeVerFinanceiroGeral;
    relatorio.setAttribute(
      "aria-hidden",
      String(!podeVerFinanceiroGeral)
    );
  }

  const comparativo =
    document.getElementById(
      "dashboard-comparativo-financeiro-admin"
    );

  if (comparativo) {
    comparativo.hidden = !podeVerFinanceiroGeral;
    comparativo.setAttribute(
      "aria-hidden",
      String(!podeVerFinanceiroGeral)
    );
  }
}


function usuarioAdminPodeVerFinanceiroProprio() {
  return (
    usuarioAdminEhPrestador()
    && (
      usuarioAdminTemPermissao("ver_financeiro_proprio")
      || usuarioAdminTemPermissao("ver_comissao_propria")
    )
  );
}

function usuarioAdminPodeVerAlgumFinanceiro() {
  return (
    usuarioAdminPodeVerFinanceiroGeral()
    || usuarioAdminPodeVerFinanceiroProprio()
  );
}

function obterContainerFinanceiroAdmin(elemento) {
  if (!elemento) {
    return null;
  }

  return (
    elemento.closest(".metric-card")
    || elemento.closest(".financeiro-resumo-card")
    || elemento.closest(".agenda-resumo-card")
    || elemento.closest("section")
    || elemento.parentElement
  );
}

function alternarElementoFinanceiroAdmin(id, visivel) {
  const elemento = document.getElementById(id);

  if (!elemento) {
    return;
  }

  const container = obterContainerFinanceiroAdmin(elemento);

  if (container) {
    container.hidden = !visivel;
    container.setAttribute("aria-hidden", String(!visivel));
  }
}

function ajustarColunasFinanceirasTabelaAdmin(containerSelector, termos, visivel) {
  const container = document.querySelector(containerSelector);

  if (!container) {
    return;
  }

  const termosNormalizados = (termos || []).map((termo) =>
    String(termo || "").trim().toLowerCase()
  );

  const tabelas = container.querySelectorAll("table");

  tabelas.forEach((tabela) => {
    const cabecalhos = Array.from(tabela.querySelectorAll("thead th"));

    cabecalhos.forEach((th, indice) => {
      const texto = String(th.textContent || "").trim().toLowerCase();
      const ehFinanceiro = termosNormalizados.some((termo) =>
        texto.includes(termo)
      );

      if (!ehFinanceiro) {
        return;
      }

      th.hidden = !visivel;
      th.setAttribute("aria-hidden", String(!visivel));

      tabela.querySelectorAll("tbody tr").forEach((linha) => {
        const celula = linha.children[indice];

        if (celula) {
          celula.hidden = !visivel;
          celula.setAttribute("aria-hidden", String(!visivel));
        }
      });
    });
  });
}


function ocultarElementoDashboardAdmin(id, ocultar) {
    const elemento = document.getElementById(id);

    if (!elemento) {
        return;
    }

    elemento.hidden = Boolean(ocultar);
    elemento.setAttribute("aria-hidden", String(Boolean(ocultar)));
    elemento.style.display = ocultar ? "none" : "";
}

function aplicarDashboardLimpoPorPerfilAdmin() {
    const ehGestor = usuarioAdminEhGestor();
    const ehRecepcao = usuarioAdminEhRecepcao();
    const ehPrestador = usuarioAdminEhPrestador();

    const ocultarCardsGestao = ehRecepcao || ehPrestador;

    ocultarElementoDashboardAdmin("card-link-publico-admin", ocultarCardsGestao);
    ocultarElementoDashboardAdmin("card-onboarding-admin", ocultarCardsGestao);
    ocultarElementoDashboardAdmin("dashboard-acoes-rapidas", ocultarCardsGestao);
    ocultarElementoDashboardAdmin("dashboard-insight-dia", ehPrestador);

    const kicker = document.getElementById("dashboard-pro-kicker");
    const titulo = document.getElementById("dashboard-pro-titulo");
    const subtitulo = document.getElementById("dashboard-pro-subtitulo");

    if (ehPrestador) {
        if (kicker) kicker.textContent = "Painel do prestador";
        if (titulo) titulo.textContent = "Minha agenda e producao";
        if (subtitulo) {
            subtitulo.textContent =
                "Acompanhe seus atendimentos, conclusoes e comissao estimada.";
        }
    } else if (ehRecepcao) {
        if (kicker) kicker.textContent = "Painel da recepcao";
        if (titulo) titulo.textContent = "Agenda e atendimento";
        if (subtitulo) {
            subtitulo.textContent =
                "Acompanhe a agenda, clientes e operacao do atendimento.";
        }
    } else if (ehGestor) {
        if (kicker) kicker.textContent = "Painel do negocio";
        if (titulo) titulo.textContent = "Resumo inteligente da sua operacao";
    }
}


function aplicarVisibilidadeFinanceiraOperacionalAdmin() {
  const podeVerAlgumFinanceiro = usuarioAdminPodeVerAlgumFinanceiro();
  const podeVerFinanceiroGeral = usuarioAdminPodeVerFinanceiroGeral();

  const idsFinanceiroDashboard = [
    "visor-hoje-receita",
    "visor-faturamento",
    "visor-faturamento-concluido",
    "visor-agendamentos-faturaveis",
    "visor-ticket-medio",
    "visor-cancelamentos-financeiro",
    "visor-financeiro-receita-prevista",
    "visor-financeiro-receita-realizada",
  ];

  idsFinanceiroDashboard.forEach((id) =>
    alternarElementoFinanceiroAdmin(id, podeVerAlgumFinanceiro)
  );

  const painelRevenueRecovery =
    document.getElementById(
      "revenue-recovery-dashboard"
    );

  if (painelRevenueRecovery) {
    painelRevenueRecovery.hidden =
      !podeVerFinanceiroGeral;

    painelRevenueRecovery.setAttribute(
      "aria-hidden",
      String(!podeVerFinanceiroGeral)
    );
  }

  const resumoFinanceiro = document.getElementById("resumo-financeiro-dashboard");

  if (resumoFinanceiro) {
    resumoFinanceiro.hidden = !podeVerAlgumFinanceiro;
    resumoFinanceiro.setAttribute(
      "aria-hidden",
      String(!podeVerAlgumFinanceiro)
    );
  }

  alternarElementoFinanceiroAdmin(
    "visor-faturamento-crm",
    podeVerFinanceiroGeral
  );

  alternarElementoFinanceiroAdmin(
    "visor-ticket-medio-crm",
    podeVerFinanceiroGeral
  );

  ajustarColunasFinanceirasTabelaAdmin(
    "#secao-agenda",
    ["valor"],
    podeVerAlgumFinanceiro
  );

  ajustarColunasFinanceirasTabelaAdmin(
    "#secao-clientes-crm",
    ["faturamento", "ticket"],
    podeVerFinanceiroGeral
  );

  const subtituloDashboard = document.getElementById("dashboard-pro-subtitulo");

  if (subtituloDashboard) {
    if (usuarioAdminEhRecepcao()) {
      subtituloDashboard.textContent =
        "Acompanhe agenda, clientes e operacao do atendimento.";
    } else if (usuarioAdminEhPrestador()) {
      subtituloDashboard.textContent =
        "Acompanhe sua agenda, seus atendimentos e sua producao.";
    }
  }

  const tituloAgenda = document.querySelector("#secao-agenda h3");
  const descricaoAgenda = document.querySelector("#secao-agenda .descricao-bloco");

  if (tituloAgenda) {
    if (usuarioAdminEhRecepcao()) {
      tituloAgenda.textContent = "Agenda";
    } else if (usuarioAdminEhPrestador()) {
      tituloAgenda.textContent = "Minha agenda e producao";
    } else {
      tituloAgenda.textContent = "Agenda e faturamento";
    }
  }

  if (descricaoAgenda) {
    if (usuarioAdminEhRecepcao()) {
      descricaoAgenda.textContent =
        "Consulte e acompanhe os agendamentos recebidos.";
    } else if (usuarioAdminEhPrestador()) {
      descricaoAgenda.textContent =
        "Consulte seus atendimentos e sua producao individual.";
    } else {
      descricaoAgenda.textContent =
        "Consulte os agendamentos recebidos e o faturamento previsto.";
    }
  }
}



function obterAgendamentosConcluidosPrestadorAdmin(agendamentos) {
    const profissionalVinculado = obterProfissionalVinculadoUsuarioAdmin();
    const profissionalNormalizado = normalizarNomeProfissionalAdmin(
        profissionalVinculado
    );

    return (agendamentos || []).filter((agendamento) => {
        const status = String(agendamento?.status || "")
            .trim()
            .toLowerCase();

        const profissionalAgendamento = normalizarNomeProfissionalAdmin(
            agendamento?.profissional
        );

        return (
            status === "concluido"
            && profissionalAgendamento === profissionalNormalizado
        );
    });
}

async function obterComissaoProfissionalLogadoAdmin() {
    const profissionalVinculado = obterProfissionalVinculadoUsuarioAdmin();
    const profissionalNormalizado = normalizarNomeProfissionalAdmin(
        profissionalVinculado
    );

    if (!profissionalNormalizado) {
        return {
            comissao_tipo: "nenhuma",
            comissao_valor: 0,
            profissional_nome: "",
        };
    }

    const profissionais = await apiRequest(
        `/api/${tenantSlugLogado}/profissionais`,
        {
            auth: true,
        }
    );

    const profissional = (profissionais || []).find((item) =>
        normalizarNomeProfissionalAdmin(item?.nome) === profissionalNormalizado
    );

    return {
        comissao_tipo: profissional?.comissao_tipo || "nenhuma",
        comissao_valor: Number(profissional?.comissao_valor || 0),
        profissional_nome: profissional?.nome || profissionalVinculado,
    };
}

function calcularResumoProducaoPrestadorAdmin(agendamentos, comissao) {
    const concluidos = obterAgendamentosConcluidosPrestadorAdmin(agendamentos);

    const valorProduzido = concluidos.reduce(
        (total, agendamento) => total + Number(agendamento?.valor || 0),
        0
    );

    const tipo = String(comissao?.comissao_tipo || "nenhuma")
        .trim()
        .toLowerCase();

    const valorComissao = Number(comissao?.comissao_valor || 0);

    let valorReceber = 0;

    if (tipo === "percentual") {
        valorReceber = valorProduzido * valorComissao / 100;
    }

    if (tipo === "valor_fixo") {
        valorReceber = concluidos.length * valorComissao;
    }

    const servicos = {};

    for (const agendamento of concluidos) {
        const nomeServico = agendamento?.servico || "Servico nao informado";

        if (!servicos[nomeServico]) {
            servicos[nomeServico] = {
                quantidade: 0,
                valor: 0,
            };
        }

        servicos[nomeServico].quantidade += 1;
        servicos[nomeServico].valor += Number(agendamento?.valor || 0);
    }

    return {
        atendimentos: concluidos.length,
        valorProduzido,
        valorReceber,
        tipo,
        valorComissao,
        servicos,
        ultimosAtendimentos: concluidos.slice(0, 5),
    };
}

function formatarTipoComissaoPrestadorAdmin(tipo, valor) {
    if (tipo === "percentual") {
        return `${Number(valor || 0)}% sobre atendimentos concluidos`;
    }

    if (tipo === "valor_fixo") {
        return `${formatarMoeda(valor)} por atendimento concluido`;
    }

    return "Sem comissao configurada";
}


async function obterAgendamentosParaResumoPrestadorAdmin(agendamentos) {
    if (Array.isArray(agendamentos) && agendamentos.length > 0) {
        return agendamentos;
    }

    if (Array.isArray(agendamentosAdminCache) && agendamentosAdminCache.length > 0) {
        return agendamentosAdminCache;
    }

    try {
        const resposta = await apiRequest(
            `/api/${tenantSlugLogado}/admin/agendamentos`,
            {
                auth: true,
            }
        );

        const lista = resposta?.agendamentos || [];

        if (Array.isArray(lista)) {
            agendamentosAdminCache = lista;
            return lista;
        }
    } catch (erro) {
        console.warn("Nao foi possivel buscar agendamentos para resumo do prestador.", erro);
    }

    return [];
}


async function renderizarResumoProducaoPrestadorAdmin(agendamentos) {
    const cardId = "resumo-producao-prestador-admin";
    const cardExistente = document.getElementById(cardId);

    const agendamentosBase = await obterAgendamentosParaResumoPrestadorAdmin(
        agendamentos
    );

    if (!usuarioAdminEhPrestador()) {
        if (cardExistente) {
            cardExistente.remove();
        }

        return;
    }

    const secaoDashboard = document.getElementById("secao-dashboard");

    if (!secaoDashboard) {
        return;
    }

    const comissao = await obterComissaoProfissionalLogadoAdmin();
    const resumo = calcularResumoProducaoPrestadorAdmin(
        agendamentosBase,
        comissao
    );

    let card = cardExistente;

    if (!card) {
        card = document.createElement("section");
        card.id = cardId;
        card.className = "financeiro-resumo-card";

        const referencia = document.getElementById("dashboard-hoje-negocio");

        if (referencia && referencia.parentElement) {
            referencia.insertAdjacentElement("afterend", card);
        } else {
            secaoDashboard.prepend(card);
        }
    }

    const servicosHtml = Object.entries(resumo.servicos)
        .map(([nome, dados]) => `
            <li>
                <strong>${nome}</strong>
                <span>
                    ${dados.quantidade} atendimento(s) -
                    ${formatarMoeda(dados.valor)}
                </span>
            </li>
        `)
        .join("");

    const ultimosHtml = resumo.ultimosAtendimentos
        .map((agendamento) => `
            <li>
                <strong>${agendamento.data || "-"} ${agendamento.horario || ""}</strong>
                <span>
                    ${agendamento.cliente_nome || "-"} -
                    ${agendamento.servico || "-"} -
                    ${formatarMoeda(agendamento.valor || 0)}
                </span>
            </li>
        `)
        .join("");

    card.innerHTML = `
        <div class="financeiro-resumo-topo">
            <div>
                <span>Minha producao</span>
                <h3>Resumo do prestador</h3>
                <p>
                    Acompanhe seus atendimentos concluidos, valor produzido
                    e comissao estimada.
                </p>
            </div>
        </div>

        <div class="financeiro-resumo-grid">
            <div>
                <span>Atendimentos concluidos</span>
                <strong>${resumo.atendimentos}</strong>
            </div>

            <div>
                <span>Valor produzido</span>
                <strong>${formatarMoeda(resumo.valorProduzido)}</strong>
            </div>

            <div>
                <span>A receber estimado</span>
                <strong>${formatarMoeda(resumo.valorReceber)}</strong>
            </div>

            <div>
                <span>Regra de comissao</span>
                <strong>
                    ${formatarTipoComissaoPrestadorAdmin(
                        resumo.tipo,
                        resumo.valorComissao
                    )}
                </strong>
            </div>
        </div>

        <div class="financeiro-resumo-detalhes">
            <h4>Servicos realizados</h4>
            <ul>
                ${servicosHtml || "<li>Nenhum atendimento concluido ainda.</li>"}
            </ul>

            <h4>Ultimos atendimentos concluidos</h4>
            <ul>
                ${ultimosHtml || "<li>Nenhum atendimento concluido ainda.</li>"}
            </ul>
        </div>
    `;
}


window.renderizarResumoProducaoPrestadorAdmin = renderizarResumoProducaoPrestadorAdmin;




let comissoesPendentesRepasseAdminCache = [];


function renderizarComissoesPendentesRepasseAdmin(comissoes) {
    const container = document.getElementById(
        "lista-comissoes-pendentes-admin"
    );

    if (!container) {
        return;
    }

    comissoesPendentesRepasseAdminCache = Array.isArray(comissoes)
        ? comissoes
        : [];

    if (!comissoesPendentesRepasseAdminCache.length) {
        container.innerHTML = `
            <div class="financeiro-repasse-vazio-admin">
                Nenhuma comissão pendente de repasse.
            </div>
        `;

        atualizarSelecaoRepasseAdmin();
        return;
    }

    const grupos = {};

    comissoesPendentesRepasseAdminCache.forEach((comissao) => {
        const profissional =
            comissao?.profissional_nome
            || "Profissional não informado";

        if (!grupos[profissional]) {
            grupos[profissional] = [];
        }

        grupos[profissional].push(comissao);
    });

    container.innerHTML = Object.entries(grupos)
        .map(([profissional, itens]) => {
            const totalProfissional = itens.reduce(
                (total, item) =>
                    total + Number(item?.valor_comissao || 0),
                0
            );

            const itensHtml = itens
                .map((comissao) => {
                    const id = Number(comissao?.id || 0);

                    const servico = escaparHtmlAdmin(
                        comissao?.servico || "Serviço não informado"
                    );

                    const profissionalSeguro = escaparHtmlAdmin(
                        profissional
                    );

                    const valorComissao = Number(
                        comissao?.valor_comissao || 0
                    );

                    const valorAtendimento = Number(
                        comissao?.valor_atendimento || 0
                    );

                    return `
                        <label class="comissao-pendente-item-admin">
                            <input
                                type="checkbox"
                                class="checkbox-comissao-repasse-admin"
                                value="${id}"
                                data-profissional="${profissionalSeguro}"
                                data-valor="${valorComissao}"
                                onchange="atualizarSelecaoRepasseAdmin()"
                            >

                            <div>
                                <strong>
                                    ${servico}
                                </strong>

                                <span>
                                    Atendimento #${Number(
                                        comissao?.agendamento_id || 0
                                    )}
                                    ? ${formatarMoeda(
                                        valorAtendimento
                                    )}
                                </span>
                            </div>

                            <strong class="comissao-pendente-valor-admin">
                                ${formatarMoeda(valorComissao)}
                            </strong>
                        </label>
                    `;
                })
                .join("");

            return `
                <section class="grupo-comissoes-profissional-admin">
                    <div class="grupo-comissoes-profissional-topo-admin">
                        <div>
                            <span>Profissional</span>
                            <strong>
                                ${escaparHtmlAdmin(profissional)}
                            </strong>
                        </div>

                        <div>
                            <span>Total pendente</span>
                            <strong>
                                ${formatarMoeda(totalProfissional)}
                            </strong>
                        </div>
                    </div>

                    <div class="grupo-comissoes-itens-admin">
                        ${itensHtml}
                    </div>
                </section>
            `;
        })
        .join("");

    atualizarSelecaoRepasseAdmin();
}


function obterCheckboxesComissaoRepasseAdmin() {
    return Array.from(
        document.querySelectorAll(
            ".checkbox-comissao-repasse-admin"
        )
    );
}


function atualizarSelecaoRepasseAdmin() {
    const checkboxes =
        obterCheckboxesComissaoRepasseAdmin();

    const selecionados = checkboxes.filter(
        (checkbox) => checkbox.checked
    );

    const profissionalSelecionado =
        selecionados[0]?.dataset.profissional || "";

    checkboxes.forEach((checkbox) => {
        const outroProfissional = (
            profissionalSelecionado
            && checkbox.dataset.profissional
                !== profissionalSelecionado
        );

        checkbox.disabled = (
            outroProfissional
            && !checkbox.checked
        );
    });

    const totalSelecionado = selecionados.reduce(
        (total, checkbox) =>
            total + Number(checkbox.dataset.valor || 0),
        0
    );

    const visorQuantidade = document.getElementById(
        "repasse-selecionadas-quantidade"
    );

    const visorTotal = document.getElementById(
        "repasse-selecionadas-total"
    );

    const botao = document.getElementById(
        "btn-registrar-repasse-admin"
    );

    if (visorQuantidade) {
        visorQuantidade.textContent = String(
            selecionados.length
        );
    }

    if (visorTotal) {
        visorTotal.textContent = formatarMoeda(
            totalSelecionado
        );
    }

    if (botao) {
        botao.disabled = selecionados.length === 0;
    }
}


async function registrarRepasseSelecionadoAdmin() {
    if (!usuarioAdminPodeVerFinanceiroGeral()) {
        exibirMensagemAdmin(
            "Apenas o gestor pode registrar repasses.",
            "erro"
        );
        return;
    }

    const selecionados =
        obterCheckboxesComissaoRepasseAdmin()
            .filter((checkbox) => checkbox.checked);

    if (!selecionados.length) {
        exibirMensagemAdmin(
            "Selecione ao menos uma comissão.",
            "aviso"
        );
        return;
    }

    const profissionais = new Set(
        selecionados.map(
            (checkbox) => checkbox.dataset.profissional
        )
    );

    if (profissionais.size !== 1) {
        exibirMensagemAdmin(
            "Selecione comissões de apenas um profissional.",
            "aviso"
        );
        return;
    }

    const profissional =
        selecionados[0].dataset.profissional;

    const ids = selecionados.map(
        (checkbox) => Number(checkbox.value)
    );

    const total = selecionados.reduce(
        (soma, checkbox) =>
            soma + Number(checkbox.dataset.valor || 0),
        0
    );

    const observacao = (
        document.getElementById(
            "repasse-observacao-admin"
        )?.value || ""
    ).trim();

    const confirmado = confirm(
        `Registrar repasse de ${formatarMoeda(total)} `
        + `para ${profissional}?`
    );

    if (!confirmado) {
        return;
    }

    const botao = document.getElementById(
        "btn-registrar-repasse-admin"
    );

    const textoOriginal = botao?.textContent
        || "Registrar repasse";

    if (botao) {
        botao.disabled = true;
        botao.textContent = "Registrando...";
    }

    try {
        const resposta = await apiRequest(
            `/api/${tenantSlugLogado}/repasses`,
            {
                method: "POST",
                auth: true,
                body: {
                    comissoes_ids: ids,
                    observacao: observacao || null,
                },
            }
        );

        const campoObservacao = document.getElementById(
            "repasse-observacao-admin"
        );

        if (campoObservacao) {
            campoObservacao.value = "";
        }

        exibirMensagemAdmin(
            `Repasse de ${formatarMoeda(
                resposta?.valor || total
            )} registrado para ${profissional}.`
        );

        await carregarResumoComissoesRepassesAdmin();

    } catch (erro) {
        tratarErro(erro);

    } finally {
        if (botao) {
            botao.textContent = textoOriginal;
        }

        atualizarSelecaoRepasseAdmin();
    }
}


window.renderizarComissoesPendentesRepasseAdmin =
    renderizarComissoesPendentesRepasseAdmin;

window.atualizarSelecaoRepasseAdmin =
    atualizarSelecaoRepasseAdmin;

window.registrarRepasseSelecionadoAdmin =
    registrarRepasseSelecionadoAdmin;



function formatarDataRepasseAdmin(valor) {
    if (!valor) {
        return "-";
    }

    const texto = String(valor);

    const match = texto.match(
        /^(\d{4})-(\d{2})-(\d{2})$/
    );

    if (match) {
        return `${match[3]}/${match[2]}/${match[1]}`;
    }

    return texto;
}


function formatarRegraComissaoRepasseAdmin(
    tipo,
    valor
) {
    const tipoNormalizado = String(
        tipo || ""
    ).toLowerCase();

    const numero = Number(valor || 0);

    if (tipoNormalizado === "percentual") {
        return `${numero}%`;
    }

    if (tipoNormalizado === "fixo") {
        return formatarMoeda(numero);
    }

    return "-";
}


function garantirModalDetalheRepasseAdmin() {
    let modal = document.getElementById(
        "modal-detalhe-repasse-admin"
    );

    if (modal) {
        return modal;
    }

    modal = document.createElement("div");

    modal.id = "modal-detalhe-repasse-admin";
    modal.className =
        "modal-historico-cliente modal-detalhe-repasse-admin";

    modal.style.display = "none";

    modal.innerHTML = `
        <div
            class="modal-historico-overlay"
            onclick="fecharDetalheRepasseAdmin()"
        ></div>

        <div class="modal-historico-card modal-repasse-card-admin">

            <div class="modal-historico-header">
                <div>
                    <span class="admin-kicker">
                        Financeiro da equipe
                    </span>

                    <h2 id="detalhe-repasse-titulo-admin">
                        Detalhes do repasse
                    </h2>

                    <p id="detalhe-repasse-resumo-admin">
                        Carregando informa\u00e7\u00f5es...
                    </p>
                </div>

                <button
                    type="button"
                    class="btn-fechar-modal"
                    onclick="fecharDetalheRepasseAdmin()"
                    aria-label="Fechar"
                >
                    \u00d7
                </button>
            </div>

            <div
                id="detalhe-repasse-conteudo-admin"
                class="detalhe-repasse-conteudo-admin"
            >
            </div>
        </div>
    `;

    document.body.appendChild(modal);

    return modal;
}


function fecharDetalheRepasseAdmin() {
    const modal = document.getElementById(
        "modal-detalhe-repasse-admin"
    );

    if (modal) {
        modal.style.display = "none";
    }
}


async function abrirDetalheRepasseAdmin(repasseId) {
    if (!usuarioAdminPodeVerFinanceiroGeral()) {
        exibirMensagemAdmin(
            "Apenas o gestor pode acessar os detalhes financeiros.",
            "erro"
        );
        return;
    }

    const id = Number(repasseId);

    if (!Number.isInteger(id) || id <= 0) {
        exibirMensagemAdmin(
            "Repasse inv\u00e1lido.",
            "erro"
        );
        return;
    }

    const modal = garantirModalDetalheRepasseAdmin();

    const titulo = document.getElementById(
        "detalhe-repasse-titulo-admin"
    );

    const resumo = document.getElementById(
        "detalhe-repasse-resumo-admin"
    );

    const conteudo = document.getElementById(
        "detalhe-repasse-conteudo-admin"
    );

    modal.style.display = "flex";

    titulo.textContent = `Repasse #${id}`;

    resumo.textContent =
        "Carregando informa\u00e7\u00f5es...";

    conteudo.innerHTML = `
        <div class="financeiro-repasse-vazio-admin">
            Carregando detalhes do repasse...
        </div>
    `;

    try {
        const dados = await apiRequest(
            `/api/${tenantSlugLogado}/repasses/${id}`,
            {
                auth: true,
            }
        );

        const profissional = escaparHtmlAdmin(
            dados?.profissional_nome
            || "Profissional n\u00e3o informado"
        );

        const registradoPor = escaparHtmlAdmin(
            dados?.registrado_por
            || "N\u00e3o informado"
        );

        const observacao = escaparHtmlAdmin(
            dados?.observacao
            || "Nenhuma observa\u00e7\u00e3o"
        );

        const valorTotal = formatarMoeda(
            dados?.valor || 0
        );

        const periodoInicio =
            formatarDataRepasseAdmin(
                dados?.periodo_inicio
            );

        const periodoFim =
            formatarDataRepasseAdmin(
                dados?.periodo_fim
            );

        const periodo = (
            periodoInicio === periodoFim
                ? periodoInicio
                : `${periodoInicio} a ${periodoFim}`
        );

        const pagoEm = dados?.pago_em
            ? formatarDataHoraBR(dados.pago_em)
            : "-";

        const comissoes = Array.isArray(
            dados?.comissoes
        )
            ? dados.comissoes
            : [];

        const quantidade = Number(
            dados?.quantidade_comissoes
            || comissoes.length
            || 0
        );

        const textoQuantidade = (
            quantidade === 1
                ? "1 comiss\u00e3o"
                : `${quantidade} comiss\u00f5es`
        );

        resumo.textContent =
            `${profissional} \u00b7 ${valorTotal} `
            + `\u00b7 ${textoQuantidade}`;

        const itensHtml = comissoes.length
            ? comissoes.map((comissao) => {

                const servico = escaparHtmlAdmin(
                    comissao?.servico
                    || "Servi\u00e7o n\u00e3o informado"
                );

                const status = String(
                    comissao?.status || ""
                ).toLowerCase();

                const statusTexto = (
                    status === "pago"
                        ? "Pago"
                        : escaparHtmlAdmin(
                            comissao?.status || "-"
                        )
                );

                const regra =
                    formatarRegraComissaoRepasseAdmin(
                        comissao?.comissao_tipo,
                        comissao?.comissao_regra_valor
                    );

                return `
                    <article class="detalhe-repasse-item-admin">

                        <div class="detalhe-repasse-item-topo-admin">
                            <div>
                                <span>
                                    Atendimento
                                    #${Number(
                                        comissao?.agendamento_id
                                        || 0
                                    )}
                                </span>

                                <strong>
                                    ${servico}
                                </strong>
                            </div>

                            <span
                                class="detalhe-repasse-status-admin status-${status}"
                            >
                                ${statusTexto}
                            </span>
                        </div>

                        <div class="detalhe-repasse-item-grid-admin">

                            <div>
                                <small>
                                    Valor do atendimento
                                </small>

                                <strong>
                                    ${formatarMoeda(
                                        comissao?.valor_atendimento
                                        || 0
                                    )}
                                </strong>
                            </div>

                            <div>
                                <small>
                                    Regra
                                </small>

                                <strong>
                                    ${regra}
                                </strong>
                            </div>

                            <div>
                                <small>
                                    Comiss\u00e3o
                                </small>

                                <strong>
                                    ${formatarMoeda(
                                        comissao?.valor_comissao
                                        || 0
                                    )}
                                </strong>
                            </div>
                        </div>
                    </article>
                `;
            }).join("")
            : `
                <div class="financeiro-repasse-vazio-admin">
                    Nenhuma comiss\u00e3o vinculada
                    a este repasse.
                </div>
            `;

        conteudo.innerHTML = `
            <div class="detalhe-repasse-resumo-grid-admin">

                <div>
                    <small>Profissional</small>
                    <strong>${profissional}</strong>
                </div>

                <div>
                    <small>Total pago</small>
                    <strong>${valorTotal}</strong>
                </div>

                <div>
                    <small>Per\u00edodo</small>
                    <strong>${periodo}</strong>
                </div>

                <div>
                    <small>Pago em</small>
                    <strong>${pagoEm}</strong>
                </div>

                <div>
                    <small>Registrado por</small>
                    <strong>${registradoPor}</strong>
                </div>

                <div>
                    <small>Comiss\u00f5es</small>
                    <strong>${textoQuantidade}</strong>
                </div>
            </div>

            <div class="detalhe-repasse-observacao-admin">
                <small>Observa\u00e7\u00e3o</small>
                <p>${observacao}</p>
            </div>

            <div class="detalhe-repasse-lista-admin">
                <div class="detalhe-repasse-lista-topo-admin">
                    <div>
                        <span class="admin-kicker">
                            Rastreabilidade
                        </span>

                        <h3>
                            Comiss\u00f5es inclu\u00eddas
                        </h3>
                    </div>

                    <strong>
                        ${textoQuantidade}
                    </strong>
                </div>

                ${itensHtml}
            </div>
        `;

    } catch (erro) {
        tratarErro(erro);
        fecharDetalheRepasseAdmin();
    }
}


window.abrirDetalheRepasseAdmin =
    abrirDetalheRepasseAdmin;

window.fecharDetalheRepasseAdmin =
    fecharDetalheRepasseAdmin;



function atualizarEstadoComissoesDashboardAdmin(
    quantidadePendentes,
    totalPendente
) {
    const card = document.getElementById(
        "comissoes-repasses-dashboard"
    );

    if (!card) {
        return;
    }

    const quantidade = Number(
        quantidadePendentes || 0
    );

    const total = Number(
        totalPendente || 0
    );

    card.classList.remove(
        "financeiro-equipe-com-pendencias",
        "financeiro-equipe-sem-pendencias"
    );

    if (quantidade > 0 || total > 0) {
        card.classList.add(
            "financeiro-equipe-com-pendencias"
        );

        card.dataset.estadoFinanceiroEquipe =
            "pendente";

        return;
    }

    card.classList.add(
        "financeiro-equipe-sem-pendencias"
    );

    card.dataset.estadoFinanceiroEquipe =
        "regular";
}


async function carregarResumoComissoesRepassesAdmin() {
    const card = document.getElementById(
        "comissoes-repasses-dashboard"
    );

    if (!card) {
        return;
    }

    if (!usuarioAdminPodeVerFinanceiroGeral()) {
        card.hidden = true;
        card.setAttribute("aria-hidden", "true");
        return;
    }

    card.hidden = false;
    card.setAttribute("aria-hidden", "false");

    const visorQuantidadePendentes = document.getElementById(
        "visor-comissoes-pendentes-quantidade"
    );

    const visorTotalPendente = document.getElementById(
        "visor-comissoes-pendentes-total"
    );

    const visorQuantidadeRepasses = document.getElementById(
        "visor-repasses-quantidade"
    );

    const visorTotalRepasses = document.getElementById(
        "visor-repasses-total"
    );

    const listaRepasses = document.getElementById(
        "lista-repasses-recentes-admin"
    );

    try {
        const [
            pendentes,
            historico,
        ] = await Promise.all([
            apiRequest(
                `/api/${tenantSlugLogado}/comissoes/pendentes`,
                {
                    auth: true,
                }
            ),
            apiRequest(
                `/api/${tenantSlugLogado}/repasses`,
                {
                    auth: true,
                }
            ),
        ]);

        renderizarComissoesPendentesRepasseAdmin(
            pendentes?.comissoes || []
        );

        atualizarEstadoComissoesDashboardAdmin(
            Number(pendentes?.quantidade || 0),
            Number(pendentes?.total_pendente || 0)
        );

        if (visorQuantidadePendentes) {
            visorQuantidadePendentes.textContent = String(
                Number(pendentes?.quantidade || 0)
            );
        }

        if (visorTotalPendente) {
            visorTotalPendente.textContent = formatarMoeda(
                pendentes?.total_pendente || 0
            );
        }

        if (visorQuantidadeRepasses) {
            visorQuantidadeRepasses.textContent = String(
                Number(historico?.quantidade || 0)
            );
        }

        if (visorTotalRepasses) {
            visorTotalRepasses.textContent = formatarMoeda(
                historico?.total_pago || 0
            );
        }

        if (!listaRepasses) {
            return;
        }

        const repasses = Array.isArray(historico?.repasses)
            ? historico.repasses
            : [];

        if (!repasses.length) {
            listaRepasses.innerHTML = `
                <li>
                    Nenhum repasse registrado ainda.
                </li>
            `;

            return;
        }

        listaRepasses.innerHTML = repasses
            .slice(0, 5)
            .map((repasse) => {
                const profissional = escaparHtmlAdmin(
                    repasse?.profissional_nome
                    || "Profissional não informado"
                );

                const quantidadeComissoes = Number(
                    repasse?.quantidade_comissoes || 0
                );

                const valor = formatarMoeda(
                    repasse?.valor || 0
                );

                const pagoEm = repasse?.pago_em
                    ? formatarDataHoraBR(repasse.pago_em)
                    : "-";

                const textoComissoes = (
                    quantidadeComissoes === 1
                        ? "1 comiss\u00e3o"
                        : `${quantidadeComissoes} comiss\u00f5es`
                );

                return `
                    <li>
                        <strong>${profissional}</strong>

                        <span>
                            ${valor}
                            \u00b7 ${textoComissoes}
                            \u00b7 ${pagoEm}
                        </span>

                        <button
                            type="button"
                            class="btn-detalhe-repasse-admin"
                            onclick="abrirDetalheRepasseAdmin(
                                ${Number(repasse?.id || 0)}
                            )"
                        >
                            Ver detalhes
                        </button>
                    </li>
                `;
            })
            .join("");

    } catch (erro) {
        console.error(
            "Erro ao carregar comissoes e repasses:",
            erro
        );

        if (listaRepasses) {
            listaRepasses.innerHTML = `
                <li>
                    Não foi poss\u00edvel carregar os dados financeiros.
                </li>
            `;
        }

        tratarErro(erro);
    }
}


window.carregarResumoComissoesRepassesAdmin =
    carregarResumoComissoesRepassesAdmin;


function usuarioPodeConcluirAgendamentoAdmin(agendamento) {
    const status = String(agendamento?.status || "confirmado")
        .trim()
        .toLowerCase();

    if (["concluido", "cancelado", "faltou", "falta"].includes(status)) {
        return false;
    }

    if (usuarioAdminEhGestor()) {
        return true;
    }

    if (!usuarioAdminEhPrestador()) {
        return false;
    }

    const profissionalAgendamento = normalizarNomeProfissionalAdmin(
        agendamento?.profissional
    );

    const profissionalVinculado = normalizarNomeProfissionalAdmin(
        obterProfissionalVinculadoUsuarioAdmin()
    );

    return (
        profissionalAgendamento
        && profissionalVinculado
        && profissionalAgendamento === profissionalVinculado
    );
}

function renderizarBotaoConcluirAgendamentoAdmin(agendamento) {
    if (!usuarioPodeConcluirAgendamentoAdmin(agendamento)) {
        return "";
    }

    return `
        <button
            type="button"
            onclick="atualizarStatusAgendamento(${agendamento.id}, 'concluido')"
        >
            Concluir
        </button>
    `;
}



let oportunidadesRevenueRecoveryAdmin = [];

let oportunidadeRevenueRecoverySelecionadaAdmin = null;


let resumoRevenueRecoveryAdmin = {
    totalCancelamentos: 0,
    totalFaltas: 0,
    valorCancelamentos: 0,
    valorFaltas: 0,
};


function normalizarStatusRevenueRecoveryAdmin(
    valor
) {
    const status =
        String(valor || "confirmado")
            .trim()
            .toLowerCase();

    if (
        status === "falta"
        || status === "faltou"
    ) {
        return "faltou";
    }

    return status;
}


function atualizarTextoRevenueRecoveryAdmin(
    id,
    valor
) {
    const elemento =
        document.getElementById(id);

    if (!elemento) {
        return;
    }

    elemento.textContent = valor;
}



function escaparHtmlRevenueRecoveryAdmin(
    valor
) {
    return String(valor ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}


function formatarDataRevenueRecoveryAdmin(
    valor
) {
    const texto =
        String(valor || "")
            .slice(0, 10);

    if (!texto) {
        return "-";
    }

    const partes =
        texto.split("-");

    if (partes.length !== 3) {
        return texto;
    }

    return (
        `${partes[2]}/`
        + `${partes[1]}/`
        + `${partes[0]}`
    );
}


function renderizarListaRevenueRecoveryAdmin() {
    const tbody =
        document.getElementById(
            "recovery-lista-oportunidades"
        );

    const resumo =
        document.getElementById(
            "recovery-lista-resumo"
        );

    if (!tbody) {
        return;
    }

    const podeVer =
        typeof usuarioAdminPodeVerFinanceiroGeral
            === "function"
        && usuarioAdminPodeVerFinanceiroGeral();

    if (!podeVer) {
        tbody.innerHTML = "";

        if (resumo) {
            resumo.textContent = "";
        }

        return;
    }

    const oportunidades =
        Array.isArray(
            oportunidadesRevenueRecoveryAdmin
        )
            ? oportunidadesRevenueRecoveryAdmin
            : [];

    if (resumo) {
        resumo.textContent =
            oportunidades.length === 1
                ? "1 oportunidade no per?odo."
                : (
                    `${oportunidades.length} `
                    + "oportunidades no per?odo."
                );
    }

    if (!oportunidades.length) {
        tbody.innerHTML = `
            <tr>
                <td
                    colspan="9"
                    class="mensagem-tabela"
                >
                    Nenhum cancelamento ou falta
                    encontrado no per?odo carregado.
                </td>
            </tr>
        `;

        return;
    }

    tbody.innerHTML =
        oportunidades
            .map((agendamento) => {
                const status =
                    normalizarStatusRevenueRecoveryAdmin(
                        agendamento?.status
                    );

                const tipo =
                    status === "faltou"
                        ? "Falta"
                        : "Cancelamento";

                const telefone =
                    String(
                        agendamento
                            ?.telefone_cliente
                        || ""
                    );

                const telefoneSeguro =
                    escaparHtmlRevenueRecoveryAdmin(
                        telefone
                    );

                const telefoneJs =
                    telefone
                        .replace(/\\/g, "\\\\")
                        .replace(/'/g, "\\'");

                const cliente =
                    escaparHtmlRevenueRecoveryAdmin(
                        agendamento?.cliente_nome
                        || "Cliente"
                    );

                const servico =
                    escaparHtmlRevenueRecoveryAdmin(
                        agendamento?.servico
                        || "-"
                    );

                const profissional =
                    escaparHtmlRevenueRecoveryAdmin(
                        agendamento?.profissional
                        || "-"
                    );

                const data =
                    formatarDataRevenueRecoveryAdmin(
                        agendamento?.data
                    );

                const horario =
                    escaparHtmlRevenueRecoveryAdmin(
                        agendamento?.horario
                        || "-"
                    );

                const valor =
                    formatarMoeda(
                        Number(
                            agendamento?.valor || 0
                        )
                    );

                const classeTipo =
                    status === "faltou"
                        ? "status-faltou"
                        : "status-cancelado";

                return `
                    <tr
                        data-recovery-agendamento-id="${
                            Number(
                                agendamento?.id || 0
                            )
                        }"
                    >
                        <td>
                            <span
                                class="badge-status ${classeTipo}"
                            >
                                ${tipo}
                            </span>
                        </td>

                        <td>${cliente}</td>

                        <td>${telefoneSeguro || "-"}</td>

                        <td>${servico}</td>

                        <td>${profissional}</td>

                        <td>${data}</td>

                        <td>${horario}</td>

                        <td>${valor}</td>

                        <td>
                            ${
                                telefone
                                    ? `
                            <button
                                type="button"
                                onclick="abrirHistoricoCliente('${telefoneJs}')"
                            >
                                Hist&oacute;rico
                            </button>

                            <button
                                type="button"
                                onclick="abrirModalRevenueRecoveryAdmin(${
                                    Number(
                                        agendamento?.id || 0
                                    )
                                })"
                            >
                                Recuperar
                            </button>
                            `
                                    : "-"
                            }
                        </td>
                    </tr>
                `;
            })
            .join("");
}



function obterOportunidadeRevenueRecoveryAdmin(
    agendamentoId
) {
    return (
        Array.isArray(
            oportunidadesRevenueRecoveryAdmin
        )
            ? oportunidadesRevenueRecoveryAdmin
            : []
    ).find(
        (item) =>
            Number(item?.id)
            === Number(agendamentoId)
    ) || null;
}


function preencherStatusRevenueRecoveryAdmin(
    mensagem = ""
) {
    const elemento =
        document.getElementById(
            "recovery-modal-status"
        );

    if (elemento) {
        elemento.textContent =
            String(mensagem || "");
    }
}


function fecharModalRevenueRecoveryAdmin() {
    const modal =
        document.getElementById(
            "modal-revenue-recovery"
        );

    if (modal) {
        modal.style.display = "none";
    }

    oportunidadeRevenueRecoverySelecionadaAdmin =
        null;
}


async function carregarHorariosRevenueRecoveryAdmin() {
    const oportunidade =
        oportunidadeRevenueRecoverySelecionadaAdmin;

    const inputData =
        document.getElementById(
            "recovery-nova-data"
        );

    const selectHorario =
        document.getElementById(
            "recovery-novo-horario"
        );

    const botaoConfirmar =
        document.getElementById(
            "recovery-confirmar"
        );

    if (
        !oportunidade
        || !inputData
        || !selectHorario
    ) {
        return;
    }

    const data =
        String(
            inputData.value || ""
        ).trim();

    selectHorario.disabled = true;

    if (botaoConfirmar) {
        botaoConfirmar.disabled = true;
    }

    if (!data) {
        selectHorario.innerHTML = `
            <option value="">
                Escolha primeiro a data
            </option>
        `;

        preencherStatusRevenueRecoveryAdmin(
            ""
        );

        return;
    }

    selectHorario.innerHTML = `
        <option value="">
            Carregando...
        </option>
    `;

    preencherStatusRevenueRecoveryAdmin(
        "Consultando horarios disponiveis..."
    );

    try {
        const resposta =
            await apiRequest(
                `/api/${tenantSlugLogado}`
                + `/admin/revenue-recovery/`
                + `${Number(
                    oportunidade.id
                )}/horarios`
                + `?data=${encodeURIComponent(
                    data
                )}`,
                {
                    auth: true,
                }
            );

        const horarios =
            Array.isArray(
                resposta?.horarios_disponiveis
            )
                ? resposta.horarios_disponiveis
                : [];

        if (!horarios.length) {
            selectHorario.innerHTML = `
                <option value="">
                    Nenhum horario disponivel
                </option>
            `;

            preencherStatusRevenueRecoveryAdmin(
                "Nao ha horarios disponiveis para esta data."
            );

            return;
        }

        selectHorario.innerHTML = `
            <option value="">
                Selecione um horario
            </option>
            ${
                horarios
                    .map(
                        (horario) => `
                            <option value="${
                                escaparHtmlRevenueRecoveryAdmin(
                                    horario
                                )
                            }">
                                ${
                                    escaparHtmlRevenueRecoveryAdmin(
                                        horario
                                    )
                                }
                            </option>
                        `
                    )
                    .join("")
            }
        `;

        selectHorario.disabled = false;

        preencherStatusRevenueRecoveryAdmin(
            `${horarios.length} horario(s) disponivel(is).`
        );

    } catch (erro) {
        console.error(
            "Erro ao carregar horarios do recovery:",
            erro
        );

        selectHorario.innerHTML = `
            <option value="">
                Falha ao carregar horarios
            </option>
        `;

        preencherStatusRevenueRecoveryAdmin(
            erro?.message
            || "Nao foi possivel carregar os horarios."
        );
    }
}


function abrirModalRevenueRecoveryAdmin(
    agendamentoId
) {
    const oportunidade =
        obterOportunidadeRevenueRecoveryAdmin(
            agendamentoId
        );

    if (!oportunidade) {
        alert(
            "Oportunidade nao encontrada."
        );
        return;
    }

    oportunidadeRevenueRecoverySelecionadaAdmin =
        oportunidade;

    const modal =
        document.getElementById(
            "modal-revenue-recovery"
        );

    const resumo =
        document.getElementById(
            "recovery-modal-resumo"
        );

    const inputData =
        document.getElementById(
            "recovery-nova-data"
        );

    const selectHorario =
        document.getElementById(
            "recovery-novo-horario"
        );

    const botaoConfirmar =
        document.getElementById(
            "recovery-confirmar"
        );

    if (!modal) {
        return;
    }

    if (resumo) {
        resumo.textContent =
            `${
                oportunidade.cliente_nome
                || "Cliente"
            } ? ${
                oportunidade.servico
                || "Servico"
            } ? ${
                oportunidade.profissional
                || "Profissional"
            }`;
    }

    if (inputData) {
        const hoje =
            new Date()
                .toISOString()
                .slice(0, 10);

        inputData.min = hoje;
        inputData.value = "";
    }

    if (selectHorario) {
        selectHorario.innerHTML = `
            <option value="">
                Escolha primeiro a data
            </option>
        `;

        selectHorario.disabled = true;
    }

    if (botaoConfirmar) {
        botaoConfirmar.disabled = true;
    }

    preencherStatusRevenueRecoveryAdmin(
        ""
    );

    prepararEventosRevenueRecoveryAdmin();

    modal.style.display = "flex";

    window.setTimeout(
        () => inputData?.focus(),
        0
    );
}


async function confirmarRevenueRecoveryAdmin() {
    const oportunidade =
        oportunidadeRevenueRecoverySelecionadaAdmin;

    const inputData =
        document.getElementById(
            "recovery-nova-data"
        );

    const selectHorario =
        document.getElementById(
            "recovery-novo-horario"
        );

    const botaoConfirmar =
        document.getElementById(
            "recovery-confirmar"
        );

    if (
        !oportunidade
        || !inputData
        || !selectHorario
    ) {
        return;
    }

    const data =
        String(
            inputData.value || ""
        ).trim();

    const horario =
        String(
            selectHorario.value || ""
        ).trim();

    if (!data || !horario) {
        preencherStatusRevenueRecoveryAdmin(
            "Selecione data e horario."
        );
        return;
    }

    if (botaoConfirmar) {
        botaoConfirmar.disabled = true;
        botaoConfirmar.textContent =
            "Criando...";
    }

    preencherStatusRevenueRecoveryAdmin(
        "Criando novo agendamento..."
    );

    try {
        const resposta =
            await apiRequest(
                `/api/${tenantSlugLogado}`
                + `/admin/revenue-recovery/`
                + `${Number(
                    oportunidade.id
                )}/agendar`,
                {
                    method: "POST",
                    auth: true,
                    body: {
                        data,
                        horario,
                    },
                }
            );

        fecharModalRevenueRecoveryAdmin();

        await carregarAgendamentos();

        alert(
            resposta?.mensagem
            || "Oportunidade recuperada com sucesso."
        );

    } catch (erro) {
        console.error(
            "Erro ao recuperar oportunidade:",
            erro
        );

        preencherStatusRevenueRecoveryAdmin(
            erro?.message
            || "Nao foi possivel criar o agendamento."
        );

    } finally {
        if (botaoConfirmar) {
            botaoConfirmar.textContent =
                "Criar novo agendamento";

            botaoConfirmar.disabled =
                !String(
                    selectHorario?.value
                    || ""
                ).trim();
        }
    }
}


function prepararEventosRevenueRecoveryAdmin() {
    const inputData =
        document.getElementById(
            "recovery-nova-data"
        );

    const selectHorario =
        document.getElementById(
            "recovery-novo-horario"
        );

    const botaoConfirmar =
        document.getElementById(
            "recovery-confirmar"
        );

    if (
        inputData
        && inputData.dataset
            .recoveryListener !== "1"
    ) {
        inputData.addEventListener(
            "change",
            carregarHorariosRevenueRecoveryAdmin
        );

        inputData.dataset
            .recoveryListener = "1";
    }

    if (
        selectHorario
        && selectHorario.dataset
            .recoveryListener !== "1"
    ) {
        selectHorario.addEventListener(
            "change",
            () => {
                if (botaoConfirmar) {
                    botaoConfirmar.disabled =
                        !String(
                            selectHorario.value
                            || ""
                        ).trim();
                }
            }
        );

        selectHorario.dataset
            .recoveryListener = "1";
    }
}


function atualizarOportunidadesRevenueRecoveryAdmin(
    agendamentos = []
) {
    oportunidadesRevenueRecoveryAdmin =
        Array.isArray(agendamentos)
            ? [...agendamentos]
            : [];

    oportunidadesRevenueRecoveryAdmin.sort(
        (a, b) => {
            const dataA =
                `${String(a?.data || "")} `
                + `${String(a?.horario || "")}`;

            const dataB =
                `${String(b?.data || "")} `
                + `${String(b?.horario || "")}`;

            return dataB.localeCompare(dataA);
        }
    );

    renderizarListaRevenueRecoveryAdmin();
}


function atualizarPainelRevenueRecoveryAdmin() {
    const painel =
        document.getElementById(
            "revenue-recovery-dashboard"
        );

    if (!painel) {
        return;
    }

    const podeVer =
        typeof usuarioAdminPodeVerFinanceiroGeral
            === "function"
        && usuarioAdminPodeVerFinanceiroGeral();

    painel.hidden = !podeVer;
    painel.setAttribute(
        "aria-hidden",
        String(!podeVer)
    );

    if (!podeVer) {
        return;
    }

    const resumo =
        resumoRevenueRecoveryAdmin || {};

    const valorCancelamentos =
        Number(
            resumo.valorCancelamentos || 0
        );

    const valorFaltas =
        Number(
            resumo.valorFaltas || 0
        );

    const valorTotal =
        valorCancelamentos
        + valorFaltas;

    atualizarTextoRevenueRecoveryAdmin(
        "recovery-total-cancelamentos",
        String(
            Number(
                resumo.totalCancelamentos || 0
            )
        )
    );

    atualizarTextoRevenueRecoveryAdmin(
        "recovery-total-faltas",
        String(
            Number(
                resumo.totalFaltas || 0
            )
        )
    );

    atualizarTextoRevenueRecoveryAdmin(
        "recovery-valor-cancelamentos",
        formatarMoeda(valorCancelamentos)
    );

    atualizarTextoRevenueRecoveryAdmin(
        "recovery-valor-faltas",
        formatarMoeda(valorFaltas)
    );

    atualizarTextoRevenueRecoveryAdmin(
        "recovery-valor-total",
        formatarMoeda(valorTotal)
    );

    const podeVerFila =
        typeof usuarioAdminPodeVerFilaEspera
            === "function"
        && usuarioAdminPodeVerFilaEspera();

    if (!podeVerFila) {
        atualizarTextoRevenueRecoveryAdmin(
            "recovery-fila-aguardando",
            "-"
        );

        atualizarTextoRevenueRecoveryAdmin(
            "recovery-fila-chamada",
            "-"
        );

        return;
    }

    const fila =
        typeof filaEsperaAdminCache !== "undefined"
        && Array.isArray(
            filaEsperaAdminCache
        )
            ? filaEsperaAdminCache
            : [];

    const aguardando =
        fila.filter(
            (item) =>
                String(
                    item?.status || ""
                ).toLowerCase()
                === "aguardando"
        ).length;

    const chamados =
        fila.filter(
            (item) =>
                String(
                    item?.status || ""
                ).toLowerCase()
                === "chamado"
        ).length;

    atualizarTextoRevenueRecoveryAdmin(
        "recovery-fila-aguardando",
        String(aguardando)
    );

    atualizarTextoRevenueRecoveryAdmin(
        "recovery-fila-chamada",
        String(chamados)
    );

    renderizarListaRevenueRecoveryAdmin();
}


function atualizarResumoRevenueRecoveryAdmin(
    dados = {}
) {
    resumoRevenueRecoveryAdmin = {
        totalCancelamentos:
            Number(
                dados.totalCancelamentos || 0
            ),
        totalFaltas:
            Number(
                dados.totalFaltas || 0
            ),
        valorCancelamentos:
            Number(
                dados.valorCancelamentos || 0
            ),
        valorFaltas:
            Number(
                dados.valorFaltas || 0
            ),
    };

    atualizarPainelRevenueRecoveryAdmin();
        Promise.resolve(
            carregarResumoSatisfacaoAdmin()
        ).catch((erro) => {
            console.warn(
                "Nao foi possivel atualizar satisfacao:",
                erro
            );
        });
}


async function carregarAgendamentos() {
    if (!adminProntoParaRequisicao()) {
        return;
    }

    const forcar = arguments[0]?.forcar === true;

    if (
        !forcar
        && cacheAdminAindaValido(
            ultimoCarregamentoAgendamentosAdmin,
            TEMPO_CACHE_AGENDAMENTOS_ADMIN_MS
        )
    ) {
        return;
    }

    if (carregandoAgendamentosAdmin) {
        return;
    }

    carregandoAgendamentosAdmin = true;

    definirLoadingAgendamentosAdmin(true);

    const tbody = document.getElementById("lista-agendamentos");

    const dataInicio = valorCampo("filtro-data-inicio", "");
    const dataFim = valorCampo("filtro-data-fim", "");

    const parametros = new URLSearchParams();

    if (dataInicio) {
        parametros.set("data_inicio", dataInicio);
    }

    if (dataFim) {
        parametros.set("data_fim", dataFim);
    }

    const query = parametros.toString();

    const endpoint = query
        ? `/api/${tenantSlugLogado}/admin/agendamentos?${query}`
        : `/api/${tenantSlugLogado}/admin/agendamentos`;

    try {
        const dados = await apiRequest(
            endpoint,
            {
                auth: true
            }
        );

        const agendamentosOriginais = Array.isArray(dados.agendamentos)
            ? dados.agendamentos
            : [];

        const agendamentos = filtrarAgendamentosPorPerfilOperacionalAdmin(
            agendamentosOriginais
        );

        const total = agendamentos.length;

        const normalizarStatusFinanceiro = (valor) =>
            String(valor || "confirmado").trim().toLowerCase();

        const obterValorAgendamento = (agendamento) =>
            Number(agendamento?.valor || 0);

        const agendamentosFaturaveis = agendamentos.filter((agendamento) => {
            const status = normalizarStatusFinanceiro(agendamento.status);
            return ["confirmado", "concluido"].includes(status);
        });

        const agendamentosConcluidos = agendamentos.filter((agendamento) => {
            const status = normalizarStatusFinanceiro(agendamento.status);
            return status === "concluido";
        });

        const agendamentosPerdidos = agendamentos.filter((agendamento) => {
            const status =
                normalizarStatusRevenueRecoveryAdmin(
                    agendamento.status
                );

            return [
                "cancelado",
                "faltou",
            ].includes(status);
        });

        const agendamentosCancelados =
            agendamentos.filter(
                (agendamento) =>
                    normalizarStatusRevenueRecoveryAdmin(
                        agendamento.status
                    )
                    === "cancelado"
            );

        const agendamentosFaltas =
            agendamentos.filter(
                (agendamento) =>
                    normalizarStatusRevenueRecoveryAdmin(
                        agendamento.status
                    )
                    === "faltou"
            );

        atualizarOportunidadesRevenueRecoveryAdmin(
            agendamentosPerdidos
        );

        const faturamento = agendamentosFaturaveis.reduce(
            (totalFinanceiro, agendamento) =>
                totalFinanceiro + obterValorAgendamento(agendamento),
            0
        );

        const faturamentoConcluido = agendamentosConcluidos.reduce(
            (totalFinanceiro, agendamento) =>
                totalFinanceiro + obterValorAgendamento(agendamento),
            0
        );

        const ticketMedio = agendamentosFaturaveis.length > 0
            ? faturamento / agendamentosFaturaveis.length
            : 0;

        const atualizarMetricaAdmin = (id, valor) => {
            const elemento = document.getElementById(id);

            if (elemento) {
                elemento.textContent = valor;
            }
        };

        atualizarMetricaAdmin(
            "visor-total-agendamentos",
            total
        );

        atualizarMetricaAdmin(
            "visor-faturamento",
            formatarMoeda(faturamento)
        );

        atualizarMetricaAdmin(
            "visor-faturamento-concluido",
            formatarMoeda(faturamentoConcluido)
        );

        atualizarMetricaAdmin(
            "visor-agendamentos-faturaveis",
            agendamentosFaturaveis.length
        );

        atualizarMetricaAdmin(
            "visor-ticket-medio",
            formatarMoeda(ticketMedio)
        );

        atualizarMetricaAdmin(
            "visor-cancelamentos-financeiro",
            agendamentosPerdidos.length
        );

        const totalConfirmados = agendamentos.filter((agendamento) => {
            const status = normalizarStatusFinanceiro(agendamento.status);
            return status === "confirmado";
        }).length;

        const totalConcluidos = agendamentosConcluidos.length;

        const totalCancelados =
            agendamentosCancelados.length;

        const totalFaltas =
            agendamentosFaltas.length;

        const valorCancelamentos =
            agendamentosCancelados.reduce(
                (
                    totalFinanceiro,
                    agendamento
                ) =>
                    totalFinanceiro
                    + obterValorAgendamento(
                        agendamento
                    ),
                0
            );

        const valorFaltas =
            agendamentosFaltas.reduce(
                (
                    totalFinanceiro,
                    agendamento
                ) =>
                    totalFinanceiro
                    + obterValorAgendamento(
                        agendamento
                    ),
                0
            );

        atualizarResumoRevenueRecoveryAdmin({
            totalCancelamentos: totalCancelados,
            totalFaltas,
            valorCancelamentos,
            valorFaltas,
        });

        atualizarMetricaAdmin(
            "visor-financeiro-confirmados",
            totalConfirmados
        );

        atualizarMetricaAdmin(
            "visor-financeiro-concluidos",
            totalConcluidos
        );

        atualizarMetricaAdmin(
            "visor-financeiro-cancelados",
            totalCancelados
        );

        atualizarMetricaAdmin(
            "visor-financeiro-faltas",
            totalFaltas
        );

        atualizarMetricaAdmin(
            "visor-financeiro-receita-prevista",
            formatarMoeda(faturamento)
        );

        atualizarMetricaAdmin(
            "visor-financeiro-receita-realizada",
            formatarMoeda(faturamentoConcluido)
        );

        const agoraDashboard = new Date();
        const dataHojeDashboard = [
            agoraDashboard.getFullYear(),
            String(agoraDashboard.getMonth() + 1).padStart(2, "0"),
            String(agoraDashboard.getDate()).padStart(2, "0")
        ].join("-");

        const agendamentosHoje = agendamentos.filter((agendamento) =>
            String(agendamento?.data || "").slice(0, 10) === dataHojeDashboard
        );

        const agendamentosHojeFaturaveis = agendamentosHoje.filter((agendamento) => {
            const status = normalizarStatusFinanceiro(agendamento.status);
            return ["confirmado", "concluido"].includes(status);
        });

        const receitaHoje = agendamentosHojeFaturaveis.reduce(
            (totalFinanceiro, agendamento) =>
                totalFinanceiro + obterValorAgendamento(agendamento),
            0
        );

        const concluidosHoje = agendamentosHoje.filter((agendamento) => {
            const status = normalizarStatusFinanceiro(agendamento.status);
            return status === "concluido";
        }).length;

        const minutosAgoraDashboard =
            agoraDashboard.getHours() * 60 + agoraDashboard.getMinutes();

        const obterMinutosHorarioDashboard = (horario) => {
            const partes = String(horario || "").trim().split(":");

            if (partes.length < 2) {
                return null;
            }

            const horas = Number(partes[0]);
            const minutos = Number(partes[1]);

            if (
                Number.isNaN(horas)
                || Number.isNaN(minutos)
            ) {
                return null;
            }

            return horas * 60 + minutos;
        };

        const horariosFuturosHoje = agendamentosHoje
            .filter((agendamento) => {
                const status = normalizarStatusFinanceiro(agendamento.status);
                return !["cancelado", "falta"].includes(status);
            })
            .map((agendamento) => {
                const horario = String(agendamento?.horario || "").trim();

                return {
                    horario,
                    minutos: obterMinutosHorarioDashboard(horario)
                };
            })
            .filter((item) =>
                item.horario
                && item.minutos !== null
                && item.minutos >= minutosAgoraDashboard
            )
            .sort((a, b) => a.minutos - b.minutos);

        atualizarMetricaAdmin(
            "visor-hoje-agendamentos",
            agendamentosHoje.length
        );

        atualizarMetricaAdmin(
            "visor-hoje-receita",
            formatarMoeda(receitaHoje)
        );

        atualizarMetricaAdmin(
            "visor-hoje-concluidos",
            concluidosHoje
        );

        const proximoHorarioHojeDashboard =
            horariosFuturosHoje[0]?.horario || "--:--";

        atualizarMetricaAdmin(
            "visor-hoje-proximo",
            proximoHorarioHojeDashboard
        );

        atualizarInsightDashboardAdmin(
            agendamentosHoje.length,
            receitaHoje,
            concluidosHoje,
            proximoHorarioHojeDashboard
        );

        tbody.innerHTML = "";

        if (!agendamentos.length) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="8">
                        ${criarEstadoVazioAdmin({
                        icone: "◴",
                        titulo: "Nenhum agendamento recebido ainda",
                        descricao:
                            "Copie o link público e envie para seus clientes começarem a agendar.",
                        textoBotao: "Copiar link público",
                        secaoDestino: "secao-dashboard",
                        })}
                    </td>
                </tr>
            `;

            // tbody.innerHTML = `
            //     <tr>
            //         <td colspan="7" class="mensagem-tabela">
            //             Nenhum agendamento encontrado.
            //         </td>
            //     </tr>
            // `;

            return;
        }

        for (const agendamento of agendamentos) {
            const tr = document.createElement("tr");

            const ultimoVisto = obterUltimoAgendamentoVisto();

            if (Number(agendamento.id) > ultimoVisto) {
                tr.classList.add("linha-agendamento-novo");
            }

            const colunas = [
                formatarDataBR(agendamento.data),
                agendamento.horario,
                agendamento.cliente_nome,
                agendamento.telefone_cliente || "-",
                agendamento.servico,
                agendamento.profissional,
                formatarMoeda(agendamento.valor),
            ];

            for (const valor of colunas) {
                const td = document.createElement("td");
                td.textContent = valor || "-";
                tr.appendChild(td);
            }

            const status = agendamento.status || "confirmado";

            const confirmacaoCliente = (
                status === "confirmado"
                    ? (
                        agendamento.confirmado_cliente_em
                            ? `
                                <span class="badge-confirmacao-cliente confirmado">
                                    &#10003; Cliente confirmou
                                </span>
                            `
                            : `
                                <span class="badge-confirmacao-cliente aguardando">
                                    Aguardando cliente
                                </span>
                            `
                    )
                    : ""
            );

            const tdStatus = document.createElement("td");
            tdStatus.innerHTML = `
                <div class="status-agendamento-admin">
                    <span class="badge-status ${classeStatusAgendamento(status)}">
                        ${traduzirStatusAgendamento(status)}
                    </span>

                    ${confirmacaoCliente}
                </div>
            `;
            tr.appendChild(tdStatus);

            const tdAcoes = document.createElement("td");
            const observacaoEscapada = String(
                agendamento.observacao_interna || ""
            ).replace(/'/g, "\\'");

            tdAcoes.innerHTML = `
                <div class="acoes-agendamento">
                    <button type="button" onclick="atualizarStatusAgendamento(${agendamento.id}, 'confirmado')">
                        Confirmar
                    </button>

                    ${renderizarBotaoConcluirAgendamentoAdmin(agendamento)}

                    <button type="button" onclick="cancelarAgendamentoComMotivo(${agendamento.id})">
                        Cancelar
                    </button>

                    <button type="button" onclick="atualizarStatusAgendamento(${agendamento.id}, 'faltou')">
                        Faltou
                    </button>

                    <button type="button" onclick="abrirHistoricoCliente('${agendamento.telefone_cliente || ""}')">
                        Histórico
                    </button>

                    <button type="button" onclick="atualizarObservacaoAgendamento(${agendamento.id}, '${observacaoEscapada}')">
                        Obs.
                    </button>

                    <div class="acoes-whatsapp-agendamento">
                        <button
                            type="button"
                            class="btn-whatsapp-agendamento"
                            onclick="abrirWhatsAppAgendamento(${agendamento.id}, 'confirmacao')"
                        >
                            Confirmar no WhatsApp
                        </button>

                        <button
                            type="button"
                            class="btn-whatsapp-secundario"
                            onclick="abrirWhatsAppAgendamento(${agendamento.id}, 'remarcacao')"
                        >
                            Remarcar
                        </button>

                        <button
                            type="button"
                            class="btn-whatsapp-secundario"
                            onclick="abrirWhatsAppAgendamento(${agendamento.id}, 'agradecimento')"
                        >
                            Agradecer
                        </button>
                    </div>
                </div>
            `;

            tr.appendChild(tdAcoes);

            tbody.appendChild(tr);

            if (agendamento.motivo_cancelamento || agendamento.observacao_interna) {
                const trDetalhes = document.createElement("tr");

                trDetalhes.innerHTML = `
                    <td colspan="9" class="linha-detalhes-agendamento">
                        ${
                            agendamento.motivo_cancelamento
                                ? `<strong>Cancelamento:</strong> ${agendamento.motivo_cancelamento}`
                                : ""
                        }

                        ${
                            agendamento.observacao_interna
                                ? `<br><strong>Observação interna:</strong> ${agendamento.observacao_interna}`
                                : ""
                        }
                    </td>
                `;

                tbody.appendChild(trDetalhes);
            }


            const ticketMedio = total > 0
            ? faturamento / total
            : 0;

            agendamentosAdminCache = agendamentos;


            atualizarIndicadorNovosAgendamentos(agendamentosAdminCache);

            document.getElementById("visor-total-agendamentos").textContent =
                total;
        }

        ultimoCarregamentoAgendamentosAdmin = Date.now();

        if (!atualizandoResumoAdmin) {
          await atualizarResumoAdminAposMudanca();
        }

    } catch (erro) {
        if (erro.status === 404) {
            console.warn(
                "Rota administrativa de agendamentos ainda não foi criada."
            );

            tbody.innerHTML = `
                <tr>
                    <td colspan="7" class="mensagem-tabela">
                        A rota de agenda administrativa ainda não está disponível.
                    </td>
                </tr>
            `;

            return;
        }

        tratarErroAdmin(erro);
    }

    finally {
        carregandoAgendamentosAdmin = false;
    }
}

async function atualizarStatusAgendamento(id, status) {
    const confirmarAlteracao = confirm(
        `Deseja marcar este agendamento como "${traduzirStatusAgendamento(status)}"?`
    );

    if (!confirmarAlteracao) {
        return;
    }

    try {
        await apiRequest(
            `/api/${tenantSlugLogado}/admin/agendamentos/${id}/status`,
            {
                method: "PUT",
                auth: true,
                body: {
                    status,
                },
            }
        );

        exibirMensagemPainel(
            "Status do agendamento atualizado com sucesso."
        );

        invalidarSecoesAdmin([
            "secao-dashboard",
            "secao-agenda",
            "secao-clientes-crm",
        ]);

        await carregarAgendamentos();
        await carregarAgendaVisualDia();

    } catch (erro) {
        tratarErro(erro);
    }
}


window.atualizarStatusAgendamento = atualizarStatusAgendamento;


/* =========================================================
   CARREGAMENTO INICIAL
========================================================= */

async function cancelarAgendamentoComMotivo(id) {
    const motivo = prompt(
        "Informe o motivo do cancelamento:"
    );

    if (motivo === null) {
        return;
    }

    const motivoTratado = motivo.trim();

    if (!motivoTratado) {
        exibirMensagemAdmin("O motivo do cancelamento é obrigatório.");
        return;
    }

    try {
        await apiRequest(
            `/api/${tenantSlugLogado}/admin/agendamentos/${id}/cancelar`,
            {
                method: "PUT",
                auth: true,
                body: {
                    motivo_cancelamento: motivoTratado,
                },
            }
        );

        exibirMensagemPainel(
            "Agendamento cancelado com sucesso."
        );

        await carregarAgendamentos();
        await carregarAgendaVisualDia({
            forcar: true,
        });

        invalidarSecoesAdmin([
            "secao-dashboard",
            "secao-agenda",
            "secao-clientes-crm",
        ]);

    } catch (erro) {
        tratarErro(erro);
    }
}


async function atualizarObservacaoAgendamento(id, observacaoAtual = "") {
    const observacao = prompt(
        "Observação interna deste agendamento:",
        observacaoAtual || ""
    );

    if (observacao === null) {
        return;
    }

    try {
        await apiRequest(
            `/api/${tenantSlugLogado}/admin/agendamentos/${id}/observacao`,
            {
                method: "PUT",
                auth: true,
                body: {
                    observacao_interna: observacao.trim(),
                },
            }
        );

        exibirMensagemPainel(
            "Observação interna atualizada com sucesso."
        );

        await carregarAgendamentos();

    } catch (erro) {
        tratarErro(erro);
    }
}


window.cancelarAgendamentoComMotivo = cancelarAgendamentoComMotivo;
window.atualizarObservacaoAgendamento = atualizarObservacaoAgendamento;


function garantirModalHistoricoCliente() {
    let modal = document.getElementById("modal-historico-cliente");

    if (modal) {
        return modal;
    }

    modal = document.createElement("div");
    modal.id = "modal-historico-cliente";
    modal.className = "modal-historico-cliente";
    modal.style.display = "none";

    modal.innerHTML = `
        <div class="modal-historico-overlay" onclick="fecharHistoricoCliente()"></div>

        <div class="modal-historico-card">
            <div class="modal-historico-header">
                <div>
                    <h2>Histórico do Cliente</h2>
                    <p id="historico-cliente-resumo">
                        Carregando informações...
                    </p>
                </div>

                <button
                    type="button"
                    class="btn-fechar-modal"
                    onclick="fecharHistoricoCliente()"
                >
                    ×
                </button>
            </div>

            <div id="historico-cliente-conteudo" class="historico-cliente-conteudo">
            </div>
        </div>
    `;

    document.body.appendChild(modal);

    return modal;
}


function fecharHistoricoCliente() {
    const modal = document.getElementById("modal-historico-cliente");

    if (modal) {
        modal.style.display = "none";
    }
}


function obterTimestampAgendamentoHistoricoCRM(
    agendamento
) {
    const data =
        String(
            agendamento?.data || ""
        ).trim();

    if (!data) {
        return 0;
    }

    const horario =
        String(
            agendamento?.horario || "00:00"
        ).trim();

    const dataHora = new Date(
        `${data}T${horario}:00`
    );

    if (Number.isNaN(dataHora.getTime())) {
        return 0;
    }

    return dataHora.getTime();
}


function obterTimestampInteracaoHistoricoCRM(
    interacao
) {
    const valor =
        normalizarDataHoraUTCClienteCRM(
            interacao?.criado_em
        );

    if (!valor) {
        return 0;
    }

    const dataHora = new Date(valor);

    if (Number.isNaN(dataHora.getTime())) {
        return 0;
    }

    return dataHora.getTime();
}


function formatarTipoInteracaoHistoricoCRM(
    tipo
) {
    const mapa = {
        reativacao_risco:
            "Reativa\u00e7\u00e3o de cliente em risco",

        reativacao_inativo:
            "Reativa\u00e7\u00e3o de cliente inativo",
    };

    return (
        mapa[String(tipo || "").trim()]
        || "Intera\u00e7\u00e3o CRM"
    );
}


function formatarDataHoraInteracaoHistoricoCRM(
    criadoEm
) {
    const valor =
        normalizarDataHoraUTCClienteCRM(
            criadoEm
        );

    if (!valor) {
        return "-";
    }

    const dataHora = new Date(valor);

    if (Number.isNaN(dataHora.getTime())) {
        return String(criadoEm || "-");
    }

    return dataHora.toLocaleString(
        "pt-BR",
        {
            day: "2-digit",
            month: "2-digit",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
        }
    );
}


function montarCardInteracaoHistoricoCRM(
    interacao
) {
    const titulo =
        formatarTipoInteracaoHistoricoCRM(
            interacao?.tipo
        );

    const quando =
        formatarDataHoraInteracaoHistoricoCRM(
            interacao?.criado_em
        );

    const usuario =
        String(
            interacao?.usuario_nome
            || interacao?.usuario_email
            || "Usu\u00e1rio do painel"
        ).trim();

    const canal =
        String(
            interacao?.canal || "whatsapp"
        ).trim();

    return `
        <div
            class="card-historico-cliente card-historico-interacao-crm"
        >
            <div class="card-historico-topo">
                <strong>
                    ${escaparHtmlAdmin(titulo)}
                </strong>

                <span
                    class="badge-historico-interacao-crm"
                >
                    CRM
                </span>
            </div>

            <p>
                <strong>Registrado em:</strong>
                ${escaparHtmlAdmin(quando)}
            </p>

            <p>
                <strong>Canal:</strong>
                ${escaparHtmlAdmin(canal)}
            </p>

            <p>
                <strong>Respons\u00e1vel:</strong>
                ${escaparHtmlAdmin(usuario)}
            </p>

            <p class="historico-interacao-observacao">
                Contato de reativa\u00e7\u00e3o iniciado pelo painel.
                Este registro n\u00e3o confirma entrega ou leitura
                da mensagem no WhatsApp.
            </p>
        </div>
    `;
}


function montarCardAgendamentoHistoricoCRM(
    agendamento
) {
    const status =
        agendamento?.status || "confirmado";

    return `
        <div class="card-historico-cliente">
            <div class="card-historico-topo">
                <strong>
                    ${agendamento?.servico || "-"}
                </strong>

                <span
                    class="badge-status ${classeStatusAgendamento(status)}"
                >
                    ${traduzirStatusAgendamento(status)}
                </span>
            </div>

            <p>
                <strong>Data:</strong>
                ${formatarDataBR(agendamento?.data)}
                \u00e0s ${agendamento?.horario || "-"}
            </p>

            <p>
                <strong>Profissional:</strong>
                ${agendamento?.profissional || "-"}
            </p>

            <p>
                <strong>Valor:</strong>
                ${formatarMoeda(agendamento?.valor)}
            </p>

            ${
                agendamento?.motivo_cancelamento
                    ? `
                        <p>
                            <strong>
                                Motivo do cancelamento:
                            </strong>
                            ${agendamento.motivo_cancelamento}
                        </p>
                    `
                    : ""
            }

            ${
                agendamento?.cancelado_em
                    ? `
                        <p>
                            <strong>Cancelado em:</strong>
                            ${formatarDataHoraBR(
                                agendamento.cancelado_em
                            )}
                        </p>
                    `
                    : ""
            }

            ${
                agendamento?.observacao_interna
                    ? `
                        <p>
                            <strong>
                                Observa\u00e7\u00e3o interna:
                            </strong>
                            ${agendamento.observacao_interna}
                        </p>
                    `
                    : ""
            }
        </div>
    `;
}


async function abrirHistoricoCliente(telefone) {
    const telefoneNormalizado =
        normalizarTelefoneCliente(
            telefone
        );

    if (!telefoneNormalizado) {
        exibirMensagemAdmin(
            "Este cliente n\u00e3o possui telefone v\u00e1lido."
        );

        return;
    }

    const modal =
        garantirModalHistoricoCliente();

    const resumo =
        document.getElementById(
            "historico-cliente-resumo"
        );

    const conteudo =
        document.getElementById(
            "historico-cliente-conteudo"
        );

    modal.style.display = "flex";

    resumo.textContent =
        "Carregando hist\u00f3rico...";

    conteudo.innerHTML = "";

    try {
        const [
            dados,
            dadosInteracoes,
        ] = await Promise.all([
            apiRequest(
                `/api/${tenantSlugLogado}/admin/clientes/historico?telefone=${encodeURIComponent(telefoneNormalizado)}`,
                {
                    auth: true,
                }
            ),

            apiRequest(
                `/api/${tenantSlugLogado}/admin/clientes/${encodeURIComponent(telefoneNormalizado)}/interacoes?limite=100`,
                {
                    auth: true,
                }
            ),
        ]);

        const agendamentos =
            Array.isArray(
                dados?.agendamentos
            )
                ? dados.agendamentos
                : [];

        const interacoes =
            Array.isArray(
                dadosInteracoes?.interacoes
            )
                ? dadosInteracoes.interacoes
                : [];

        resumo.textContent = `
            Telefone: ${dados.telefone}
            \u2022 ${dados.total_agendamentos} agendamento(s)
            \u2022 ${dados.total_cancelamentos} cancelamento(s)
            \u2022 ${interacoes.length} intera\u00e7\u00e3o(\u00f5es) CRM
            \u2022 ${formatarMoeda(
                dados.faturamento_total_concluido
            )} conclu\u00eddo(s)
        `;

        const eventosAgendamento =
            agendamentos.map(
                (agendamento) => ({
                    tipo: "agendamento",
                    timestamp:
                        obterTimestampAgendamentoHistoricoCRM(
                            agendamento
                        ),
                    dados: agendamento,
                })
            );

        const eventosInteracao =
            interacoes.map(
                (interacao) => ({
                    tipo: "interacao_crm",
                    timestamp:
                        obterTimestampInteracaoHistoricoCRM(
                            interacao
                        ),
                    dados: interacao,
                })
            );

        const eventos = [
            ...eventosAgendamento,
            ...eventosInteracao,
        ].sort(
            (a, b) =>
                b.timestamp - a.timestamp
        );

        if (!eventos.length) {
            conteudo.innerHTML = `
                <p class="mensagem-vazia">
                    Nenhum hist\u00f3rico encontrado
                    para este cliente.
                </p>
            `;

            return;
        }

        conteudo.innerHTML =
            eventos
                .map((evento) => {
                    if (
                        evento.tipo
                        === "interacao_crm"
                    ) {
                        return (
                            montarCardInteracaoHistoricoCRM(
                                evento.dados
                            )
                        );
                    }

                    return (
                        montarCardAgendamentoHistoricoCRM(
                            evento.dados
                        )
                    );
                })
                .join("");

    } catch (erro) {
        tratarErro(erro);
        fecharHistoricoCliente();
    }
}


window.abrirHistoricoCliente = abrirHistoricoCliente;
window.fecharHistoricoCliente = fecharHistoricoCliente;



function calcularDiasDesdeDataCRM(dataValor) {
    if (!dataValor) {
        return null;
    }

    const partes =
        String(dataValor)
            .slice(0, 10)
            .split("-")
            .map(Number);

    if (
        partes.length !== 3
        || partes.some(
            (parte) => !Number.isFinite(parte)
        )
    ) {
        return null;
    }

    const [ano, mes, dia] = partes;

    const dataUTC =
        Date.UTC(
            ano,
            mes - 1,
            dia
        );

    const agora = new Date();

    const hojeUTC =
        Date.UTC(
            agora.getFullYear(),
            agora.getMonth(),
            agora.getDate()
        );

    const diferenca =
        Math.floor(
            (hojeUTC - dataUTC)
            / 86400000
        );

    return Math.max(
        diferenca,
        0
    );
}



function obterPrioridadeRetencaoCRM(cliente) {
    const segmentacao =
        classificarClienteCRM(cliente);

    const elegivel =
        ["risco", "inativo"].includes(
            segmentacao.codigo
        );

    if (!elegivel) {
        return {
            codigo: "normal",
            rotulo: "Normal",
            ordem: 4,
        };
    }

    const cooldown =
        obterEstadoCooldownReativacaoCRM(
            cliente
        );

    if (
        cooldown.ativo
        || !usuarioAdminPodeRegistrarInteracaoCRM()
    ) {
        return {
            codigo: "aguardar",
            rotulo: "Aguardar",
            ordem: 3,
        };
    }

    if (segmentacao.codigo === "inativo") {
        return {
            codigo: "alta",
            rotulo: "Alta",
            ordem: 1,
        };
    }

    return {
        codigo: "media",
        rotulo: "M\u00e9dia",
        ordem: 2,
    };
}


function obterDiasSemVisitaCRM(cliente) {
    const dias =
        calcularDiasDesdeDataCRM(
            cliente?.ultima_visita
        );

    return Number.isFinite(dias)
        ? dias
        : -1;
}


function montarBadgePrioridadeRetencaoCRM(
    cliente
) {
    const prioridade =
        obterPrioridadeRetencaoCRM(
            cliente
        );

    return `
        <span
            class="crm-prioridade-badge crm-prioridade-${prioridade.codigo}"
            data-prioridade-crm="${prioridade.codigo}"
            title="Prioridade operacional de reten\u00e7\u00e3o"
        >
            ${prioridade.rotulo}
        </span>
    `;
}


function classificarClienteCRM(cliente) {
    const totalAgendamentos =
        Number(
            cliente?.total_agendamentos
            || 0
        );

    const possuiProximoAgendamento =
        Boolean(
            cliente?.proximo_agendamento
        );

    const diasDesdeUltimaVisita =
        calcularDiasDesdeDataCRM(
            cliente?.ultima_visita
        );

    if (
        !possuiProximoAgendamento
        && diasDesdeUltimaVisita !== null
        && diasDesdeUltimaVisita > 60
    ) {
        return {
            codigo: "inativo",
            rotulo: "Inativo",
            descricao:
                `Sem pr\u00f3ximo agendamento e `
                + `sem visita h\u00e1 `
                + `${diasDesdeUltimaVisita} dias.`,
        };
    }

    if (
        !possuiProximoAgendamento
        && diasDesdeUltimaVisita !== null
        && diasDesdeUltimaVisita > 30
    ) {
        return {
            codigo: "risco",
            rotulo: "Em risco",
            descricao:
                `Sem pr\u00f3ximo agendamento e `
                + `sem visita h\u00e1 `
                + `${diasDesdeUltimaVisita} dias.`,
        };
    }

    if (totalAgendamentos >= 2) {
        return {
            codigo: "recorrente",
            rotulo: "Recorrente",
            descricao:
                `${totalAgendamentos} agendamentos `
                + "registrados.",
        };
    }

    return {
        codigo: "novo",
        rotulo: "Novo",
        descricao:
            "Cliente em fase inicial de relacionamento.",
    };
}


function montarMensagemWhatsAppClienteCRM(
    nomeCliente,
    tipo = "conversa"
) {
    const nome =
        String(nomeCliente || "").trim()
        || "cliente";

    const nomeEmpresa =
        configuracoesAdminCache?.nome_publico
        || configuracoesAdminCache?.nome_empresa
        || tenantSlugLogado
        || "nossa empresa";

    if (tipo === "recuperacao_avaliacao") {
        return (
            `Ol\u00e1, ${nome}! Aqui \u00e9 da ${nomeEmpresa}.\n\n`
            + "Vimos seu feedback sobre seu \u00faltimo atendimento "
            + "e gostar\u00edamos de entender melhor o que aconteceu.\n\n"
            + "Sua experi\u00eancia \u00e9 importante para n\u00f3s "
            + "e queremos buscar a melhor forma de resolver a situa\u00e7\u00e3o.\n\n"
            + "Podemos conversar por aqui?"
        );
    }


    if (
        tipo === "reativacao_risco"
        || tipo === "reativacao_inativo"
    ) {
        const linkAgenda =
            obterUrlPublicaTenantAdmin();

        if (tipo === "reativacao_inativo") {
            return (
                `Ol\u00e1, ${nome}! Aqui \u00e9 da ${nomeEmpresa}.\n\n`
                + "Faz um tempinho que n\u00e3o vemos voc\u00ea "
                + "por aqui e gostar\u00edamos de receber voc\u00ea "
                + "novamente.\n\n"
                + "Quando quiser voltar, voc\u00ea pode consultar "
                + "os hor\u00e1rios dispon\u00edveis e escolher "
                + "o melhor pelo link:\n"
                + `${linkAgenda}\n\n`
                + "Se preferir, podemos ajudar com o "
                + "agendamento por aqui."
            );
        }

        return (
            `Ol\u00e1, ${nome}! Aqui \u00e9 da ${nomeEmpresa}.\n\n`
            + "Passando para saber se podemos ajudar com "
            + "seu pr\u00f3ximo agendamento.\n\n"
            + "Voc\u00ea pode consultar os hor\u00e1rios "
            + "dispon\u00edveis pelo link:\n"
            + `${linkAgenda}\n\n`
            + "Se preferir, podemos encontrar um "
            + "hor\u00e1rio para voc\u00ea por aqui."
        );
    }

    if (tipo === "agendamento") {
        const linkAgenda =
            obterUrlPublicaTenantAdmin();

        return (
            `Ol\u00e1, ${nome}! Aqui \u00e9 da ${nomeEmpresa}.\n\n`
            + "Queremos facilitar seu pr\u00f3ximo agendamento.\n\n"
            + "Voc\u00ea pode consultar os hor\u00e1rios "
            + "dispon\u00edveis e escolher o melhor pelo link:\n"
            + `${linkAgenda}\n\n`
            + "Se preferir, tamb\u00e9m podemos ajudar por aqui."
        );
    }

    return (
        `Ol\u00e1, ${nome}! Aqui \u00e9 da ${nomeEmpresa}.`
    );
}


function normalizarDataHoraUTCClienteCRM(
    dataHora
) {
    const valor =
        String(dataHora || "").trim();

    if (!valor) {
        return "";
    }

    if (
        valor.endsWith("Z")
        || /[+-]\d{2}:\d{2}$/.test(valor)
    ) {
        return valor;
    }

    return `${valor}Z`;
}


function formatarUltimaInteracaoCRM(
    dataHora
) {
    const valor =
        normalizarDataHoraUTCClienteCRM(
            dataHora
        );

    if (!valor) {
        return "-";
    }

    const data = new Date(valor);

    if (Number.isNaN(data.getTime())) {
        return String(dataHora || "-");
    }

    const agora = new Date();

    const inicioHoje = new Date(
        agora.getFullYear(),
        agora.getMonth(),
        agora.getDate()
    );

    const inicioData = new Date(
        data.getFullYear(),
        data.getMonth(),
        data.getDate()
    );

    const diferencaDias =
        Math.round(
            (
                inicioHoje.getTime()
                - inicioData.getTime()
            )
            / 86400000
        );

    const horario =
        data.toLocaleTimeString(
            "pt-BR",
            {
                hour: "2-digit",
                minute: "2-digit",
            }
        );

    if (diferencaDias === 0) {
        return `hoje \u00e0s ${horario}`;
    }

    if (diferencaDias === 1) {
        return `ontem \u00e0s ${horario}`;
    }

    return data.toLocaleString(
        "pt-BR",
        {
            day: "2-digit",
            month: "2-digit",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
        }
    );
}



function normalizarDataCRMParaComparacao(
    valor
) {
    const texto =
        String(valor || "").trim();

    if (!texto) {
        return null;
    }

    const parteData =
        texto.slice(0, 10);

    if (
        !/^\d{4}-\d{2}-\d{2}$/.test(
            parteData
        )
    ) {
        return null;
    }

    const data =
        new Date(
            `${parteData}T00:00:00`
        );

    if (Number.isNaN(data.getTime())) {
        return null;
    }

    return data;
}


function obterResultadoReativacaoCRM(
    cliente
) {
    const interacao =
        cliente?.ultima_interacao_reativacao_crm;

    if (!interacao?.criado_em) {
        return null;
    }

    const dataReativacao =
        normalizarDataCRMParaComparacao(
            interacao.criado_em
        );

    if (!dataReativacao) {
        return {
            codigo: "aguardando",
            rotulo: "Aguardando retorno",
            ordem: 3,
        };
    }

    const ultimaVisita =
        normalizarDataCRMParaComparacao(
            cliente?.ultima_visita
        );

    if (
        ultimaVisita
        && ultimaVisita.getTime()
            > dataReativacao.getTime()
    ) {
        return {
            codigo: "concluido",
            rotulo: "Conclus\u00e3o posterior observada",
            ordem: 1,
        };
    }

    const criadoEmAgendamentoFuturo =
        normalizarDataCRMParaComparacao(
            cliente?.ultimo_agendamento_futuro_criado_em
        );

    if (
        criadoEmAgendamentoFuturo
        && criadoEmAgendamentoFuturo.getTime()
            > dataReativacao.getTime()
    ) {
        return {
            codigo: "agendado",
            rotulo: "Agendamento criado ap\u00f3s reativa\u00e7\u00e3o",
            ordem: 2,
        };
    }

    return {
        codigo: "aguardando",
        rotulo: "Aguardando retorno",
        ordem: 3,
    };
}


function montarBadgeResultadoReativacaoCRM(
    cliente
) {
    const resultado =
        obterResultadoReativacaoCRM(
            cliente
        );

    if (!resultado) {
        return "";
    }

    return `
        <span
            class="cliente-detalhe-crm crm-resultado-reativacao crm-resultado-${resultado.codigo}"
            data-resultado-reativacao-crm="${resultado.codigo}"
            title="Resultado cronologico apos a ultima reativacao registrada"
        >
            P\u00f3s-reativa\u00e7\u00e3o:
            ${resultado.rotulo}
        </span>
    `;
}


function montarResumoUltimaInteracaoCRM(
    cliente
) {
    const interacao =
        cliente?.ultima_interacao_reativacao_crm;

    if (!interacao?.criado_em) {
        return "";
    }

    const quando =
        formatarUltimaInteracaoCRM(
            interacao.criado_em
        );

    const usuario =
        String(
            interacao.usuario_nome || ""
        ).trim();

    const titulo =
        usuario
            ? `Reativa\u00e7\u00e3o registrada por ${usuario}`
            : "Reativa\u00e7\u00e3o registrada no CRM";

    return `
        <span
            class="cliente-detalhe-crm crm-ultima-interacao"
            title="${escaparHtmlAdmin(titulo)}"
        >
            \u00daltima reativa\u00e7\u00e3o:
            ${escaparHtmlAdmin(quando)}
        </span>

        ${montarBadgeResultadoReativacaoCRM(
            cliente
        )}
    `;
}


async function registrarInteracaoReativacaoClienteCRM(
    telefone,
    nomeCliente,
    tipo
) {
    return apiRequest(
        `/api/${tenantSlugLogado}/admin/clientes/${encodeURIComponent(telefone)}/interacoes`,
        {
            method: "POST",
            auth: true,
            body: {
                tipo,
                cliente_nome:
                    nomeCliente || null,
            },
        }
    );
}


async function abrirWhatsAppClienteCRM(
    telefoneCodificado,
    nomeCodificado,
    tipo = "conversa"
) {
    const telefoneOriginal =
        decodeURIComponent(
            String(
                telefoneCodificado || ""
            )
        );

    const nomeCliente =
        decodeURIComponent(
            String(
                nomeCodificado || ""
            )
        );

    const telefone =
        normalizarTelefoneWhatsApp(
            telefoneOriginal
        );

    if (!telefone) {
        exibirMensagemAdmin(
            "Este cliente n\u00e3o possui telefone v\u00e1lido."
        );

        return;
    }

    const mensagem =
        montarMensagemWhatsAppClienteCRM(
            nomeCliente,
            tipo
        );

    const url =
        `https://wa.me/${telefone}`
        + `?text=${encodeURIComponent(mensagem)}`;

    window.open(
        url,
        "_blank",
        "noopener,noreferrer"
    );

    const ehReativacao =
        tipo === "reativacao_risco"
        || tipo === "reativacao_inativo";

    if (!ehReativacao) {
        return;
    }

    try {
        await registrarInteracaoReativacaoClienteCRM(
            telefoneOriginal,
            nomeCliente,
            tipo
        );

        exibirMensagemAdmin(
            "Reativa\u00e7\u00e3o registrada no CRM."
        );

        const buscaAtual =
            document.getElementById(
                "busca-clientes-crm"
            )?.value || "";

        await carregarClientesCRM(
            buscaAtual
        );

    } catch (erro) {
        console.error(
            "Falha ao registrar reativa\u00e7\u00e3o CRM:",
            erro
        );

        exibirMensagemAdmin(
            "O WhatsApp foi aberto, mas n\u00e3o foi poss\u00edvel registrar a reativa\u00e7\u00e3o no CRM.",
            "erro"
        );
    }
}



async function requisitarRecuperacaoAvaliacaoAdmin(
    avaliacaoId,
    {
        method = "GET",
        body = null,
    } = {}
) {
    const token = obterToken();

    const opcoes = {
        method,
        headers: {
            Authorization: `Bearer ${token}`,
        },
    };

    if (body !== null) {
        opcoes.headers["Content-Type"] =
            "application/json";

        opcoes.body = JSON.stringify(body);
    }

    const sufixo = (
        method === "PUT"
            ? "/recuperacao/status"
            : "/recuperacao"
    );

    const resposta = await fetch(
        (
            `${API_BASE_URL}/api/${tenantSlugLogado}`
            + `/admin/avaliacoes/${Number(avaliacaoId)}`
            + sufixo
        ),
        opcoes
    );

    let dados = {};

    try {
        dados = await resposta.json();
    }
    catch (_erro) {
        dados = {};
    }

    if (!resposta.ok) {
        throw new Error(
            dados?.detail
            || "N\u00e3o foi poss\u00edvel atualizar a recupera\u00e7\u00e3o."
        );
    }

    return dados;
}


async function atualizarResultadoRecuperacaoAvaliacaoAdmin(
    avaliacaoId,
    status
) {
    const statusNormalizado =
        String(status || "").trim();

    if (
        statusNormalizado !== "recuperado"
        && statusNormalizado !== "nao_recuperado"
    ) {
        return;
    }

    const acoes = document.getElementById(
        `acoes-recuperacao-avaliacao-${Number(
            avaliacaoId || 0
        )}`
    );

    const botoes = acoes
        ? Array.from(
            acoes.querySelectorAll("button")
        )
        : [];

    botoes.forEach((botao) => {
        botao.disabled = true;
    });

    try {
        await requisitarRecuperacaoAvaliacaoAdmin(
            avaliacaoId,
            {
                method: "PUT",
                body: {
                    status: statusNormalizado,
                },
            }
        );

        exibirMensagemAdmin(
            statusNormalizado === "recuperado"
                ? "Cliente marcado como recuperado."
                : "Recupera\u00e7\u00e3o encerrada sem sucesso."
        );

        await carregarResumoSatisfacaoAdmin();
    }
    catch (erro) {
        console.error(
            "Falha ao atualizar resultado da recuperacao:",
            erro
        );

        botoes.forEach((botao) => {
            botao.disabled = false;
        });

        exibirMensagemAdmin(
            erro?.message
            || "N\u00e3o foi poss\u00edvel atualizar a recupera\u00e7\u00e3o.",
            "erro"
        );
    }
}


async function abrirRecuperacaoAvaliacaoAdmin(
    telefoneCodificado,
    nomeCodificado,
    avaliacaoId
) {
    const telefoneOriginal =
        decodeURIComponent(
            String(
                telefoneCodificado || ""
            )
        );

    const nomeCliente =
        decodeURIComponent(
            String(
                nomeCodificado || ""
            )
        );

    const telefone =
        normalizarTelefoneWhatsApp(
            telefoneOriginal
        );

    if (!telefone) {
        exibirMensagemAdmin(
            "Este cliente n\u00e3o possui telefone v\u00e1lido."
        );

        return;
    }

    const mensagem =
        montarMensagemWhatsAppClienteCRM(
            nomeCliente,
            "recuperacao_avaliacao"
        );

    const url =
        `https://wa.me/${telefone}`
        + `?text=${encodeURIComponent(mensagem)}`;

    window.open(
        url,
        "_blank",
        "noopener,noreferrer"
    );

    const botao = document.getElementById(
        `btn-recuperacao-avaliacao-${Number(
            avaliacaoId || 0
        )}`
    );

    if (botao) {
        botao.disabled = true;
        botao.textContent =
            "Registrando recupera\u00e7\u00e3o...";
    }

    try {
        await requisitarRecuperacaoAvaliacaoAdmin(
            avaliacaoId,
            {
                method: "POST",
            }
        );

        let crmRegistrado = true;

        try {
            await registrarInteracaoReativacaoClienteCRM(
                telefoneOriginal,
                nomeCliente,
                "recuperacao_avaliacao"
            );
        }
        catch (erroCRM) {
            crmRegistrado = false;

            console.error(
                "Recuperacao iniciada, mas CRM falhou:",
                erroCRM
            );
        }

        exibirMensagemAdmin(
            crmRegistrado
                ? "Recupera\u00e7\u00e3o iniciada e registrada no CRM."
                : "Recupera\u00e7\u00e3o iniciada. O registro complementar no CRM falhou."
        );

        await carregarResumoSatisfacaoAdmin();

        const buscaAtual =
            document.getElementById(
                "busca-clientes-crm"
            )?.value || "";

        if (
            crmRegistrado
            && typeof carregarClientesCRM
            === "function"
        ) {
            await carregarClientesCRM(
                buscaAtual
            );
        }
    }
    catch (erro) {
        console.error(
            "Falha ao iniciar recuperacao:",
            erro
        );

        if (botao) {
            botao.disabled = false;
            botao.textContent =
                "Recuperar no WhatsApp";
        }

        exibirMensagemAdmin(
            (
                "O WhatsApp foi aberto, mas "
                + (
                    erro?.message
                    || "n\u00e3o foi poss\u00edvel persistir a recupera\u00e7\u00e3o."
                )
            ),
            "erro"
        );
    }
}


window.atualizarResultadoRecuperacaoAvaliacaoAdmin =
    atualizarResultadoRecuperacaoAvaliacaoAdmin;


window.abrirRecuperacaoAvaliacaoAdmin =
    abrirRecuperacaoAvaliacaoAdmin;


window.abrirWhatsAppClienteCRM =
    abrirWhatsAppClienteCRM;


const DIAS_COOLDOWN_REATIVACAO_CRM = 7;


function calcularDiasDesdeUltimaInteracaoCRM(
    cliente
) {
    const criadoEm =
        cliente?.ultima_interacao_reativacao_crm?.criado_em;

    if (!criadoEm) {
        return null;
    }

    const valor =
        normalizarDataHoraUTCClienteCRM(
            criadoEm
        );

    if (!valor) {
        return null;
    }

    const data = new Date(valor);

    if (Number.isNaN(data.getTime())) {
        return null;
    }

    const agora = new Date();

    const inicioHoje = new Date(
        agora.getFullYear(),
        agora.getMonth(),
        agora.getDate()
    );

    const inicioInteracao = new Date(
        data.getFullYear(),
        data.getMonth(),
        data.getDate()
    );

    return Math.max(
        0,
        Math.floor(
            (
                inicioHoje.getTime()
                - inicioInteracao.getTime()
            )
            / 86400000
        )
    );
}


function obterEstadoCooldownReativacaoCRM(
    cliente
) {
    const dias =
        calcularDiasDesdeUltimaInteracaoCRM(
            cliente
        );

    if (
        dias === null
        || dias >= DIAS_COOLDOWN_REATIVACAO_CRM
    ) {
        return {
            ativo: false,
            dias,
            texto: "",
            titulo: "",
        };
    }

    if (dias === 0) {
        return {
            ativo: true,
            dias,
            texto: "Reativado hoje",
            titulo:
                "Este cliente ja teve uma reativacao registrada hoje.",
        };
    }

    if (dias === 1) {
        return {
            ativo: true,
            dias,
            texto: "Reativado ontem",
            titulo:
                "Este cliente teve uma reativacao registrada ontem.",
        };
    }

    return {
        ativo: true,
        dias,
        texto: `Reativado ha ${dias} dias`,
        titulo:
            `Este cliente teve uma reativacao registrada ha ${dias} dias.`,
    };
}


function usuarioAdminPodeRegistrarInteracaoCRM() {
    return (
        usuarioAdminEhGestor()
        || (
            usuarioAdminTemPermissao
            && usuarioAdminTemPermissao(
                "editar_cliente"
            )
        )
    );
}


function montarAcaoReativacaoClienteCRM(
    cliente
) {
    if (!usuarioAdminPodeRegistrarInteracaoCRM()) {
        return "";
    }

    const segmentacao =
        classificarClienteCRM(cliente);

    if (
        !["risco", "inativo"].includes(
            segmentacao.codigo
        )
    ) {
        return "";
    }

    const cooldown =
        obterEstadoCooldownReativacaoCRM(
            cliente
        );

    if (cooldown.ativo) {
        return `
            <button
                type="button"
                class="btn-mini-crm crm-acao-reativar crm-acao-reativar-cooldown"
                title="${escaparHtmlAdmin(cooldown.titulo)}"
                disabled
                aria-disabled="true"
            >
                ${escaparHtmlAdmin(cooldown.texto)}
            </button>
        `;
    }

    const tipoMensagem =
        segmentacao.codigo === "inativo"
            ? "reativacao_inativo"
            : "reativacao_risco";

    const telefone =
        encodeURIComponent(
            cliente?.telefone || ""
        );

    const nome =
        encodeURIComponent(
            cliente?.nome || "Cliente"
        );

    const titulo =
        segmentacao.codigo === "inativo"
            ? "Reativar cliente inativo"
            : "Reativar cliente em risco";

    return `
        <button
            type="button"
            class="btn-mini-crm crm-acao-reativar"
            title="${titulo}"
            onclick="abrirWhatsAppClienteCRM(
                '${telefone}',
                '${nome}',
                '${tipoMensagem}'
            )"
        >
            Reativar
        </button>
    `;
}


let filtroSegmentoCRMAtivo = "todos";
let ordenarCRMPorPrioridade = false;


function atualizarEstadoBotoesFiltroSegmentoCRM() {
    const botoes =
        document.querySelectorAll(
            "[data-filtro-segmento-crm]"
        );

    botoes.forEach((botao) => {
        const filtro =
            String(
                botao.dataset.filtroSegmentoCrm
                || ""
            );

        const ativo =
            filtro === filtroSegmentoCRMAtivo;

        botao.classList.toggle(
            "ativo",
            ativo
        );

        botao.setAttribute(
            "aria-pressed",
            ativo
                ? "true"
                : "false"
        );
    });
}


function atualizarResumoFiltroSegmentoCRM(
    visiveis,
    total
) {
    const resumo =
        document.getElementById(
            "crm-filtro-segmento-status"
        );

    if (!resumo) {
        return;
    }

    if (
        filtroSegmentoCRMAtivo
        === "todos"
    ) {
        resumo.textContent =
            `${total} cliente`
            + `${total === 1 ? "" : "s"} exibido`
            + `${total === 1 ? "" : "s"}.`;

        return;
    }

    const rotulosFiltro = {
        novo: "novos",
        recorrente: "recorrentes",
        risco: "em risco",
        inativo: "inativos",
        cooldown: "em cooldown",
        acao_agora: "com acao disponivel agora",
    };

    const rotulo =
        rotulosFiltro[filtroSegmentoCRMAtivo]
        || "neste segmento";

    resumo.textContent =
        `${visiveis} de ${total} cliente`
        + `${total === 1 ? "" : "s"} `
        + `${rotulo}.`;
}



function ordenarLinhasCRMPorPrioridade() {
    const tbody =
        document.getElementById(
            "lista-clientes-crm"
        );

    if (!tbody) {
        return;
    }

    const linhas =
        Array.from(
            tbody.querySelectorAll(
                "tr[data-prioridade-ordem-crm]"
            )
        );

    linhas.sort((linhaA, linhaB) => {
        const ordemA =
            Number(
                linhaA.dataset.prioridadeOrdemCrm
                || 999
            );

        const ordemB =
            Number(
                linhaB.dataset.prioridadeOrdemCrm
                || 999
            );

        if (ordemA !== ordemB) {
            return ordemA - ordemB;
        }

        const diasA =
            Number(
                linhaA.dataset.diasSemVisitaCrm
                || -1
            );

        const diasB =
            Number(
                linhaB.dataset.diasSemVisitaCrm
                || -1
            );

        if (diasA !== diasB) {
            return diasB - diasA;
        }

        const concluidosA =
            Number(
                linhaA.dataset.concluidosCrm
                || 0
            );

        const concluidosB =
            Number(
                linhaB.dataset.concluidosCrm
                || 0
            );

        if (concluidosA !== concluidosB) {
            return concluidosB - concluidosA;
        }

        const faturamentoA =
            Number(
                linhaA.dataset.faturamentoCrm
                || 0
            );

        const faturamentoB =
            Number(
                linhaB.dataset.faturamentoCrm
                || 0
            );

        return faturamentoB - faturamentoA;
    });

    for (const linha of linhas) {
        tbody.appendChild(linha);
    }
}


function atualizarEstadoBotaoPrioridadeCRM() {
    const botao =
        document.getElementById(
            "btn-priorizar-retencao-crm"
        );

    if (!botao) {
        return;
    }

    botao.classList.toggle(
        "ativo",
        ordenarCRMPorPrioridade
    );

    botao.setAttribute(
        "aria-pressed",
        ordenarCRMPorPrioridade
            ? "true"
            : "false"
    );
}


function alternarPrioridadeRetencaoCRM() {
    ordenarCRMPorPrioridade =
        !ordenarCRMPorPrioridade;

    if (ordenarCRMPorPrioridade) {
        ordenarLinhasCRMPorPrioridade();
    }

    atualizarEstadoBotaoPrioridadeCRM();

    aplicarFiltroSegmentoCRM();
}


function garantirBotaoPrioridadeCRM() {
    const area =
        document.querySelector(
            "#crm-filtros-segmento "
            + ".crm-filtros-segmento-botoes"
        );

    if (!area) {
        return;
    }

    const existente =
        document.getElementById(
            "btn-priorizar-retencao-crm"
        );

    if (existente) {
        atualizarEstadoBotaoPrioridadeCRM();
        return;
    }

    const botao =
        document.createElement(
            "button"
        );

    botao.type = "button";

    botao.id =
        "btn-priorizar-retencao-crm";

    botao.className =
        "crm-filtro-segmento";

    botao.textContent =
        "Priorizar reten\u00e7\u00e3o";

    botao.setAttribute(
        "aria-pressed",
        "false"
    );

    botao.addEventListener(
        "click",
        alternarPrioridadeRetencaoCRM
    );

    area.appendChild(botao);

    atualizarEstadoBotaoPrioridadeCRM();
}


function aplicarFiltroSegmentoCRM(
    filtro = filtroSegmentoCRMAtivo
) {
    const tbody =
        document.getElementById(
            "lista-clientes-crm"
        );

    if (!tbody) {
        return;
    }

    const filtroNormalizado =
        String(
            filtro || "todos"
        )
            .trim()
            .toLowerCase();

    const filtrosPermitidos =
        new Set([
            "todos",
            "novo",
            "recorrente",
            "risco",
            "inativo",
            "cooldown",
            "acao_agora",
        ]);

    filtroSegmentoCRMAtivo =
        filtrosPermitidos.has(
            filtroNormalizado
        )
            ? filtroNormalizado
            : "todos";

    const linhas =
        Array.from(
            tbody.querySelectorAll(
                "tr[data-segmento-crm]"
            )
        );

    let visiveis = 0;

    linhas.forEach((linha) => {
        const segmento =
            String(
                linha.dataset.segmentoCrm
                || ""
            )
                .trim()
                .toLowerCase();

        const emCooldown =
            linha.dataset.cooldownCrm === "true";

        const acaoAgora =
            linha.dataset.acaoAgoraCrm === "true";

        let mostrar =
            filtroSegmentoCRMAtivo === "todos"
            || segmento === filtroSegmentoCRMAtivo;

        if (
            filtroSegmentoCRMAtivo
            === "cooldown"
        ) {
            mostrar = emCooldown;
        }

        if (
            filtroSegmentoCRMAtivo
            === "acao_agora"
        ) {
            mostrar = acaoAgora;
        }

        linha.hidden =
            !mostrar;

        if (mostrar) {
            visiveis += 1;
        }
    });

    atualizarEstadoBotoesFiltroSegmentoCRM();
    atualizarEstadoCardsRetencaoCRM();

    atualizarResumoFiltroSegmentoCRM(
        visiveis,
        linhas.length
    );
}


function selecionarFiltroSegmentoCRM(
    filtro
) {
    aplicarFiltroSegmentoCRM(
        filtro
    );
}


function garantirFiltrosSegmentoCRM() {
    const linhaBusca =
        document.querySelector(
            "#secao-clientes-crm "
            + ".linha-filtros-crm"
        );

    if (!linhaBusca) {
        return;
    }

    if (
        document.getElementById(
            "crm-filtros-segmento"
        )
    ) {
        aplicarFiltroSegmentoCRM();

        return;
    }

    const area =
        document.createElement(
            "div"
        );

    area.id =
        "crm-filtros-segmento";

    area.className =
        "crm-filtros-segmento";

    area.innerHTML = `
        <div class="crm-filtros-segmento-botoes">
            <button
                type="button"
                class="crm-filtro-segmento"
                data-filtro-segmento-crm="todos"
                onclick="selecionarFiltroSegmentoCRM('todos')"
                aria-pressed="true"
            >
                Todos
            </button>

            <button
                type="button"
                class="crm-filtro-segmento"
                data-filtro-segmento-crm="novo"
                onclick="selecionarFiltroSegmentoCRM('novo')"
                aria-pressed="false"
            >
                Novos
            </button>

            <button
                type="button"
                class="crm-filtro-segmento"
                data-filtro-segmento-crm="recorrente"
                onclick="selecionarFiltroSegmentoCRM('recorrente')"
                aria-pressed="false"
            >
                Recorrentes
            </button>

            <button
                type="button"
                class="crm-filtro-segmento"
                data-filtro-segmento-crm="risco"
                onclick="selecionarFiltroSegmentoCRM('risco')"
                aria-pressed="false"
            >
                Em risco
            </button>

            <button
                type="button"
                class="crm-filtro-segmento"
                data-filtro-segmento-crm="inativo"
                onclick="selecionarFiltroSegmentoCRM('inativo')"
                aria-pressed="false"
            >
                Inativos
            </button>
        </div>

        <small
            id="crm-filtro-segmento-status"
            class="crm-filtro-segmento-status"
        >
            Carregando clientes...
        </small>
    `;

    linhaBusca.insertAdjacentElement(
        "afterend",
        area
    );

    aplicarFiltroSegmentoCRM();

    console.info(
        "Filtros operacionais do CRM inicializados."
    );
}


function observarAtualizacoesSegmentoCRM() {
    const tbody =
        document.getElementById(
            "lista-clientes-crm"
        );

    if (!tbody) {
        return;
    }

    if (
        tbody.dataset
            .observerFiltroSegmentoCrm
        === "ativo"
    ) {
        return;
    }

    tbody.dataset
        .observerFiltroSegmentoCrm =
        "ativo";

    const observer =
        new MutationObserver(
            () => {
                aplicarFiltroSegmentoCRM();
            }
        );

    observer.observe(
        tbody,
        {
            childList: true,
        }
    );
}


window.selecionarFiltroSegmentoCRM =
    selecionarFiltroSegmentoCRM;



function atualizarEstadoCardsRetencaoCRM() {
    const configuracoes = [
        {
            seletor: ".crm-retencao-risco",
            filtro: "risco",
        },
        {
            seletor: ".crm-retencao-inativo",
            filtro: "inativo",
        },
        {
            seletor: ".crm-retencao-cooldown",
            filtro: "cooldown",
        },
        {
            seletor: ".crm-retencao-acao",
            filtro: "acao_agora",
        },
    ];

    for (const configuracao of configuracoes) {
        const card = document.querySelector(
            `#crm-painel-retencao ${configuracao.seletor}`
        );

        if (!card) {
            continue;
        }

        const ativo =
            filtroSegmentoCRMAtivo
            === configuracao.filtro;

        card.classList.toggle(
            "ativo",
            ativo
        );

        card.setAttribute(
            "aria-pressed",
            ativo ? "true" : "false"
        );

        card.style.outline =
            ativo
                ? "2px solid currentColor"
                : "";

        card.style.outlineOffset =
            ativo
                ? "2px"
                : "";
    }
}


function selecionarFiltroPainelRetencaoCRM(
    filtro
) {
    const normalizado =
        String(filtro || "todos")
            .trim()
            .toLowerCase();

    const proximoFiltro =
        filtroSegmentoCRMAtivo
        === normalizado
            ? "todos"
            : normalizado;

    aplicarFiltroSegmentoCRM(
        proximoFiltro
    );

    const tabela =
        document.querySelector(
            "#secao-clientes-crm .tabela-container"
        );

    if (tabela) {
        tabela.scrollIntoView({
            behavior: "smooth",
            block: "start",
        });
    }
}


function registrarListenersPainelRetencaoCRM() {
    const configuracoes = [
        {
            seletor: ".crm-retencao-risco",
            filtro: "risco",
            rotulo:
                "Filtrar clientes em risco",
        },
        {
            seletor: ".crm-retencao-inativo",
            filtro: "inativo",
            rotulo:
                "Filtrar clientes inativos",
        },
        {
            seletor: ".crm-retencao-cooldown",
            filtro: "cooldown",
            rotulo:
                "Filtrar clientes em cooldown",
        },
        {
            seletor: ".crm-retencao-acao",
            filtro: "acao_agora",
            rotulo:
                "Filtrar clientes com acao disponivel agora",
        },
    ];

    for (const configuracao of configuracoes) {
        const card = document.querySelector(
            `#crm-painel-retencao ${configuracao.seletor}`
        );

        if (!card) {
            continue;
        }

        if (
            card.dataset.listenerRetencaoCrm
            === "ativo"
        ) {
            continue;
        }

        card.dataset.listenerRetencaoCrm =
            "ativo";

        card.dataset.filtroRetencaoCrm =
            configuracao.filtro;

        card.setAttribute(
            "role",
            "button"
        );

        card.setAttribute(
            "tabindex",
            "0"
        );

        card.setAttribute(
            "aria-label",
            configuracao.rotulo
        );

        card.setAttribute(
            "aria-pressed",
            "false"
        );

        card.style.cursor = "pointer";

        const executar = () => {
            selecionarFiltroPainelRetencaoCRM(
                configuracao.filtro
            );
        };

        card.addEventListener(
            "click",
            executar
        );

        card.addEventListener(
            "keydown",
            (evento) => {
                if (
                    evento.key !== "Enter"
                    && evento.key !== " "
                ) {
                    return;
                }

                evento.preventDefault();
                executar();
            }
        );
    }

    atualizarEstadoCardsRetencaoCRM();
}


function registrarListenersCRM() {
    if (listenersCRMRegistrados) {
        return;
    }

    listenersCRMRegistrados = true;

    garantirFiltrosSegmentoCRM();
    garantirBotaoPrioridadeCRM();
    observarAtualizacoesSegmentoCRM();
    registrarListenersPainelRetencaoCRM();

    const inputBusca = document.getElementById("busca-clientes-crm");
    const botaoBuscar = document.getElementById("btn-buscar-clientes-crm");
    const botaoLimpar = document.getElementById("btn-limpar-busca-clientes-crm");

    if (botaoBuscar) {
        botaoBuscar.addEventListener("click", () => {
            carregarClientesCRM(
                inputBusca?.value || ""
            );
        });
    }

    if (botaoLimpar) {
        botaoLimpar.addEventListener("click", () => {
            if (inputBusca) {
                inputBusca.value = "";
            }

            carregarClientesCRM();
        });
    }

    if (inputBusca) {
        inputBusca.addEventListener("keydown", (evento) => {
            if (evento.key === "Enter") {
                evento.preventDefault();

                carregarClientesCRM(
                    inputBusca.value || ""
                );
            }
        });
    }
}



function formatarTaxaRetencaoCRM(
    numerador,
    denominador
) {
    const total =
        Number(denominador || 0);

    if (
        !Number.isFinite(total)
        || total <= 0
    ) {
        return "0,0%";
    }

    const parte =
        Number(numerador || 0);

    const percentual =
        Math.max(
            0,
            Math.min(
                100,
                (parte / total) * 100
            )
        );

    return (
        percentual.toLocaleString(
            "pt-BR",
            {
                minimumFractionDigits: 1,
                maximumFractionDigits: 1,
            }
        )
        + "%"
    );
}


function atualizarPainelRetencaoCRM(
    clientes
) {
    const lista =
        Array.isArray(clientes)
            ? clientes
            : [];

    let emRisco = 0;
    let inativos = 0;
    let emCooldown = 0;
    let acaoAgora = 0;

    let historicoEmRisco = 0;
    let historicoAcionavel = 0;
    let historicoEmCooldown = 0;

    let resultadoAguardando = 0;
    let resultadoAgendado = 0;
    let resultadoConcluido = 0;

    const podeRegistrarReativacao =
        usuarioAdminPodeRegistrarInteracaoCRM();

    for (const cliente of lista) {
        const segmentacao =
            classificarClienteCRM(cliente);

        const resultadoReativacao =
            obterResultadoReativacaoCRM(
                cliente
            );

        if (
            resultadoReativacao?.codigo
            === "aguardando"
        ) {
            resultadoAguardando += 1;
        }

        if (
            resultadoReativacao?.codigo
            === "agendado"
        ) {
            resultadoAgendado += 1;
        }

        if (
            resultadoReativacao?.codigo
            === "concluido"
        ) {
            resultadoConcluido += 1;
        }

        const elegivelReativacao =
            ["risco", "inativo"].includes(
                segmentacao.codigo
            );

        const faturamentoHistorico =
            Number(
                cliente?.faturamento_total_concluido
                || 0
            );

        if (elegivelReativacao) {
            historicoEmRisco +=
                faturamentoHistorico;
        }

        if (segmentacao.codigo === "risco") {
            emRisco += 1;
        }

        if (segmentacao.codigo === "inativo") {
            inativos += 1;
        }

        if (!elegivelReativacao) {
            continue;
        }

        const cooldown =
            obterEstadoCooldownReativacaoCRM(
                cliente
            );

        if (cooldown.ativo) {
            emCooldown += 1;

            historicoEmCooldown +=
                faturamentoHistorico;

        } else if (
            podeRegistrarReativacao
        ) {
            acaoAgora += 1;

            historicoAcionavel +=
                faturamentoHistorico;
        }
    }

    const valores = {
        "crm-retencao-risco": emRisco,
        "crm-retencao-inativos": inativos,
        "crm-retencao-cooldown": emCooldown,
        "crm-retencao-acao-agora": acaoAgora,
    };

    for (
        const [id, valor]
        of Object.entries(valores)
    ) {
        const elemento =
            document.getElementById(id);

        if (elemento) {
            elemento.textContent =
                String(valor);
        }
    }

    const totalReativacoesAcompanhadas =
        resultadoAguardando
        + resultadoAgendado
        + resultadoConcluido;

    const totalRetornoObservado =
        resultadoAgendado
        + resultadoConcluido;

    const taxaRetornoObservado =
        formatarTaxaRetencaoCRM(
            totalRetornoObservado,
            totalReativacoesAcompanhadas
        );

    const taxaConclusaoObservada =
        formatarTaxaRetencaoCRM(
            resultadoConcluido,
            totalReativacoesAcompanhadas
        );


    const resultadosReativacao = {
        "crm-resultado-aguardando":
            resultadoAguardando,
        "crm-resultado-agendado":
            resultadoAgendado,
        "crm-resultado-concluido":
            resultadoConcluido,
    };

    for (
        const [id, valor]
        of Object.entries(
            resultadosReativacao
        )
    ) {
        const elemento =
            document.getElementById(id);

        if (elemento) {
            elemento.textContent =
                String(valor);
        }
    }


    const metricasEficacia = {
        "crm-eficacia-acompanhadas":
            String(
                totalReativacoesAcompanhadas
            ),
        "crm-eficacia-taxa-retorno":
            taxaRetornoObservado,
        "crm-eficacia-taxa-conclusao":
            taxaConclusaoObservada,
    };

    for (
        const [id, valor]
        of Object.entries(
            metricasEficacia
        )
    ) {
        const elemento =
            document.getElementById(id);

        if (elemento) {
            elemento.textContent =
                valor;
        }
    }


    const valoresFinanceiros = {
        "crm-retencao-historico-risco":
            historicoEmRisco,
        "crm-retencao-historico-acionavel":
            historicoAcionavel,
        "crm-retencao-historico-cooldown":
            historicoEmCooldown,
    };

    for (
        const [id, valor]
        of Object.entries(
            valoresFinanceiros
        )
    ) {
        const elemento =
            document.getElementById(id);

        if (elemento) {
            elemento.textContent =
                formatarMoeda(valor);
        }
    }


    const painel =
        document.getElementById(
            "crm-painel-retencao"
        );

    if (painel) {
        painel.dataset.possuiAcao =
            acaoAgora > 0
                ? "true"
                : "false";
    }
}


async function carregarClientesCRM(busca = "") {
    if (!adminProntoParaRequisicao()) {
        return;
    }

    const tbody = document.getElementById("lista-clientes-crm");

    if (!tbody) {
        return;
    }

    const parametros = new URLSearchParams();

    if (busca.trim()) {
        parametros.set("busca", busca.trim());
    }

    const query = parametros.toString();

    const endpoint = query
        ? `/api/${tenantSlugLogado}/admin/clientes?${query}`
        : `/api/${tenantSlugLogado}/admin/clientes`;

    try {
        const dados = await apiRequest(
            endpoint,
            {
                auth: true,
            }
        );

        document.getElementById("visor-total-clientes").textContent =
            dados.total_clientes || 0;

        document.getElementById("visor-clientes-recorrentes").textContent =
            dados.clientes_recorrentes || 0;

        document.getElementById("visor-faturamento-crm").textContent =
            formatarMoeda(dados.faturamento_total_concluido || 0);

        document.getElementById("visor-ticket-medio-crm").textContent =
            formatarMoeda(dados.ticket_medio_geral || 0);

        atualizarPainelRetencaoCRM(
            dados.clientes || []
        );

        tbody.innerHTML = "";

        if (!dados.clientes || !dados.clientes.length) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="12" class="mensagem-tabela">
                        Nenhum cliente encontrado.
                    </td>
                </tr>
            `;

            return;
        }

        for (const cliente of dados.clientes) {
            const tr = document.createElement("tr");

            const segmentacao =
                classificarClienteCRM(
                    cliente
                );

            tr.dataset.segmentoCrm =
                segmentacao.codigo;

            const elegivelReativacao =
                ["risco", "inativo"].includes(
                    segmentacao.codigo
                );

            const cooldownReativacao =
                elegivelReativacao
                    ? obterEstadoCooldownReativacaoCRM(
                        cliente
                    )
                    : {
                        ativo: false,
                    };

            const podeRegistrarReativacao =
                usuarioAdminPodeRegistrarInteracaoCRM();

            tr.dataset.cooldownCrm =
                elegivelReativacao
                && cooldownReativacao.ativo
                    ? "true"
                    : "false";

            tr.dataset.acaoAgoraCrm =
                elegivelReativacao
                && !cooldownReativacao.ativo
                && podeRegistrarReativacao
                    ? "true"
                    : "false";

            const prioridadeRetencao =
                obterPrioridadeRetencaoCRM(
                    cliente
                );

            tr.dataset.prioridadeOrdemCrm =
                String(
                    prioridadeRetencao.ordem
                );

            tr.dataset.diasSemVisitaCrm =
                String(
                    obterDiasSemVisitaCRM(
                        cliente
                    )
                );

            tr.dataset.concluidosCrm =
                String(
                    Number(
                        cliente.total_concluidos
                        || 0
                    )
                );

            tr.dataset.faturamentoCrm =
                String(
                    Number(
                        cliente
                            .faturamento_total_concluido
                        || 0
                    )
                );

            tr.innerHTML = `
                <td>
                    <span class="cliente-nome-crm">
                        ${cliente.nome || "Cliente"}
                    </span>

                    <span
                        class="crm-segmento-badge segmento-${segmentacao.codigo}"
                        title="${segmentacao.descricao}"
                    >
                        ${segmentacao.rotulo}
                    </span>

                    <span class="cliente-detalhe-crm">
                        Último serviço:
                        ${cliente.ultimo_servico || "-"}
                    </span>

                    ${montarResumoUltimaInteracaoCRM(
                        cliente
                    )}
                </td>

                <td>${cliente.telefone || "-"}</td>
                <td>${cliente.total_agendamentos || 0}</td>
                <td>${cliente.total_concluidos || 0}</td>
                <td>${cliente.total_cancelados || 0}</td>
                <td>${cliente.total_faltas || 0}</td>
                <td>${formatarMoeda(cliente.faturamento_total_concluido || 0)}</td>
                <td>${formatarMoeda(cliente.ticket_medio || 0)}</td>
                <td>${formatarDataBR(cliente.ultima_visita)}</td>
                <td>${formatarDataBR(cliente.proximo_agendamento)}</td>
                <td>
                    ${montarBadgePrioridadeRetencaoCRM(
                        cliente
                    )}
                </td>
                <td>
                    <div class="crm-acoes-cliente">
                        <button
                            type="button"
                            class="btn-mini-crm"
                            onclick="abrirWhatsAppClienteCRM('${encodeURIComponent(cliente.telefone || "")}', '${encodeURIComponent(cliente.nome || "Cliente")}', 'conversa')"
                        >
                            WhatsApp
                        </button>

                        <button
                            type="button"
                            class="btn-mini-crm crm-acao-link"
                            onclick="abrirWhatsAppClienteCRM('${encodeURIComponent(cliente.telefone || "")}', '${encodeURIComponent(cliente.nome || "Cliente")}', 'agendamento')"
                        >
                            Enviar link
                        </button>

                        ${montarAcaoReativacaoClienteCRM(
                            cliente
                        )}

                        <button
                            type="button"
                            class="btn-mini-crm"
                            onclick="abrirHistoricoCliente('${cliente.telefone}')"
                        >
                            Hist\u00f3rico
                        </button>
                    </div>
                </td>
            `;

            tbody.appendChild(tr);
        }

        if (ordenarCRMPorPrioridade) {
            ordenarLinhasCRMPorPrioridade();
        }

        aplicarFiltroSegmentoCRM();


    } catch (erro) {
        tratarErro(erro);
    }
}

function obterValorCampo(id, padrao = "") {
    const campo = document.getElementById(id);

    if (!campo) {
        return padrao;
    }

    return campo.value || padrao;
}


function configurarDiaInteiroBloqueio() {
    const campoDiaInteiro = document.getElementById("bloqueio-dia-inteiro");
    const campoInicio = document.getElementById("bloqueio-horario-inicio");
    const campoFim = document.getElementById("bloqueio-horario-fim");

    if (!campoDiaInteiro || !campoInicio || !campoFim) {
        return;
    }

    const diaInteiro = campoDiaInteiro.value === "true";

    campoInicio.disabled = diaInteiro;
    campoFim.disabled = diaInteiro;

    if (diaInteiro) {
        campoInicio.value = "";
        campoFim.value = "";
    }
}


function registrarListenersBloqueiosAgenda() {
    if (listenersBloqueiosRegistrados) {
        return;
    }

    listenersBloqueiosRegistrados = true;

    const form = document.getElementById("form-bloqueio-agenda");
    const campoDiaInteiro = document.getElementById("bloqueio-dia-inteiro");

    if (form) {
        form.addEventListener("submit", criarBloqueioAgenda);
    }

    if (campoDiaInteiro) {
        campoDiaInteiro.addEventListener(
            "change",
            configurarDiaInteiroBloqueio
        );
    }

    configurarDiaInteiroBloqueio();
}


async function carregarProfissionaisBloqueio() {
    if (!adminProntoParaRequisicao()) {
        return;
    }
    const select = document.getElementById("bloqueio-profissional");

    if (!select) {
        return;
    }

    select.innerHTML = `
        <option value="">Todos os profissionais</option>
    `;

    try {
        const profissionais = await apiRequest(
            `/api/${tenantSlugLogado}/profissionais`
        );

        for (const profissional of profissionais) {
            const option = document.createElement("option");

            option.value = profissional.nome;
            option.textContent = profissional.nome;

            select.appendChild(option);
        }

    } catch (erro) {
        console.error("Erro ao carregar profissionais para bloqueio:", erro);
    }
}


async function carregarBloqueiosAgenda() {
    if (!adminProntoParaRequisicao()) {
        return;
    }

    const tbody = document.getElementById("lista-bloqueios-agenda");

    if (!tbody) {
        return;
    }

    const dataFiltro = obterValorCampo("filtro-data-bloqueios", "");
    const params = new URLSearchParams();

    if (dataFiltro) {
        params.set("data", dataFiltro);
    }

    const query = params.toString();

    const endpoint = query
        ? `/api/${tenantSlugLogado}/admin/bloqueios?${query}`
        : `/api/${tenantSlugLogado}/admin/bloqueios`;

    tbody.innerHTML = `
        <tr>
            <td colspan="6" class="mensagem-tabela">
                Carregando bloqueios...
            </td>
        </tr>
    `;

    try {
        const bloqueios = await apiRequest(
            endpoint,
            {
                auth: true,
            }
        );

        tbody.innerHTML = "";

        if (!bloqueios.length) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="6" class="mensagem-tabela">
                        Nenhum bloqueio encontrado.
                    </td>
                </tr>
            `;

            return;
        }

        for (const bloqueio of bloqueios) {
            const tr = document.createElement("tr");

            const profissional = bloqueio.profissional || "Todos";
            const tipo = bloqueio.dia_inteiro ? "Dia inteiro" : "Intervalo";
            const intervalo = bloqueio.dia_inteiro
                ? "Dia todo"
                : `${bloqueio.horario_inicio || "-"} até ${bloqueio.horario_fim || "-"}`;

            tr.innerHTML = `
                <td>${formatarDataBR(bloqueio.data)}</td>
                <td>${profissional}</td>
                <td>${tipo}</td>
                <td>${intervalo}</td>
                <td>${bloqueio.motivo || "-"}</td>
                <td>
                    <button
                        type="button"
                        class="btn-del-mini"
                        onclick="removerBloqueioAgenda(${bloqueio.id})"
                    >
                        Remover
                    </button>
                </td>
            `;

            tbody.appendChild(tr);
        }

    } catch (erro) {
        tratarErro(erro);
    }
}


async function criarBloqueioAgenda(event) {
    event.preventDefault();

    const profissional = obterValorCampo("bloqueio-profissional", "");
    const data = obterValorCampo("bloqueio-data", "");
    const diaInteiro = obterValorCampo("bloqueio-dia-inteiro", "false") === "true";
    const horarioInicio = obterValorCampo("bloqueio-horario-inicio", "");
    const horarioFim = obterValorCampo("bloqueio-horario-fim", "");
    const motivo = obterValorCampo("bloqueio-motivo", "");

    if (!data) {
        exibirMensagemAdmin("Informe a data do bloqueio.");
        return;
    }

    if (!diaInteiro && (!horarioInicio || !horarioFim)) {
        exibirMensagemAdmin("Informe horário inicial e final para bloqueio parcial.");
        return;
    }

    try {
        await apiRequest(
            `/api/${tenantSlugLogado}/admin/bloqueios`,
            {
                method: "POST",
                auth: true,
                body: {
                    profissional: profissional || null,
                    data,
                    horario_inicio: diaInteiro ? null : horarioInicio,
                    horario_fim: diaInteiro ? null : horarioFim,
                    dia_inteiro: diaInteiro,
                    motivo: motivo || null,
                },
            }
        );

        document.getElementById("form-bloqueio-agenda").reset();

        configurarDiaInteiroBloqueio();

        await carregarBloqueiosAgenda();
        await carregarAgendamentos();
        await carregarAgendaVisualDia({
            forcar: true,
        });

        invalidarSecoesAdmin([
            "secao-agenda",
            "secao-bloqueios-agenda",
        ]);

        exibirMensagemAdmin(
            "Operação realizada com sucesso.",
            "sucesso"
        );

    } catch (erro) {
        tratarErro(erro);
    }
}


async function removerBloqueioAgenda(bloqueioId) {
    const confirmar = window.confirm(
        "Deseja remover este bloqueio de agenda?"
    );

    if (!confirmar) {
        return;
    }

    try {
        await apiRequest(
            `/api/${tenantSlugLogado}/admin/bloqueios/${bloqueioId}`,
            {
                method: "DELETE",
                auth: true,
            }
        );

        await carregarBloqueiosAgenda();
        await carregarAgendaVisualDia({
            forcar: true,
        });

        invalidarSecoesAdmin([
            "secao-agenda",
            "secao-bloqueios-agenda",
        ]);

        exibirMensagemAdmin(
            "Operação realizada com sucesso.",
            "sucesso"
        );

    } catch (erro) {
        tratarErro(erro);
    }
}


function limparFiltroBloqueiosAgenda() {
    const filtro = document.getElementById("filtro-data-bloqueios");

    if (filtro) {
        filtro.value = "";
    }

    carregarBloqueiosAgenda();
}


window.carregarBloqueiosAgenda = carregarBloqueiosAgenda;
window.removerBloqueioAgenda = removerBloqueioAgenda;
window.limparFiltroBloqueiosAgenda = limparFiltroBloqueiosAgenda;


function obterDataLocalAdmin() {
    const hoje = new Date();

    const ano = hoje.getFullYear();
    const mes = String(hoje.getMonth() + 1).padStart(2, "0");
    const dia = String(hoje.getDate()).padStart(2, "0");

    return `${ano}-${mes}-${dia}`;
}


function formatarHorarioAtualizacao() {
    return new Date().toLocaleTimeString(
        "pt-BR",
        {
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
        }
    );
}


function atualizarTextoUltimaAtualizacaoAgenda() {
    const elemento = document.getElementById("agenda-dia-atualizacao");

    if (!elemento) {
        return;
    }

    elemento.textContent = `Última atualização: ${formatarHorarioAtualizacao()}`;
}


function horarioParaMinutos(horario) {
    const partes = String(horario || "").split(":");

    if (partes.length < 2) {
        return null;
    }

    const horas = Number(partes[0]);
    const minutos = Number(partes[1]);

    if (
        Number.isNaN(horas)
        || Number.isNaN(minutos)
    ) {
        return null;
    }

    return horas * 60 + minutos;
}


function slotEstaNoPeriodoAtual(horario, dataAgenda) {
    if (dataAgenda !== obterDataLocalAdmin()) {
        return false;
    }

    const inicioSlot = horarioParaMinutos(horario);

    if (inicioSlot === null) {
        return false;
    }

    const agora = new Date();
    const minutosAgora = agora.getHours() * 60 + agora.getMinutes();

    return (
        minutosAgora >= inicioSlot
        && minutosAgora < inicioSlot + 30
    );
}


function agendarAtualizacaoAgendaVisual() {
    clearTimeout(timeoutAtualizacaoAgendaVisual);

    timeoutAtualizacaoAgendaVisual = setTimeout(() => {
        carregarAgendaVisualDia({
            forcar: true,
        });
    }, 350);
}


function registrarListenersAgendaVisual() {
    if (listenersAgendaVisualRegistrados) {
        return;
    }

    listenersAgendaVisualRegistrados = true;

    const campoData = document.getElementById("agenda-visual-data");
    const campoProfissional = document.getElementById("agenda-visual-profissional");

    if (campoData && !campoData.value) {
        campoData.value = obterDataLocalAdmin();
    }

    if (campoData) {
        campoData.addEventListener("change", agendarAtualizacaoAgendaVisual);
    }

    if (campoProfissional) {
        campoProfissional.addEventListener("change", agendarAtualizacaoAgendaVisual);
    }
}


function preencherProfissionaisAgendaVisual(profissionais) {
    const select = document.getElementById("agenda-visual-profissional");

    if (!select) {
        return;
    }

    const valorAtual = select.value;

    select.innerHTML = `
        <option value="">Todos os profissionais</option>
    `;

    for (const profissional of profissionais || []) {
        const option = document.createElement("option");

        option.value = profissional.nome;
        option.textContent = profissional.nome;

        select.appendChild(option);
    }

    if (valorAtual) {
        select.value = valorAtual;
    }
}


function eventoPertenceAoHorario(evento, horario) {
    const inicio = String(
        evento.horario
        || evento.horario_inicio
        || ""
    );

    return inicio === horario;
}


function renderizarAcoesAgendaVisual(evento) {
    const estadoReenvioConfirmacao =
        obterEstadoReenvioConfirmacaoAdmin(
            evento
        );


    if (evento.tipo === "bloqueio") {
        return `
            <div class="agenda-evento-acoes">
                <button
                    type="button"
                    onclick="removerBloqueioAgenda(${evento.id})"
                >
                    Remover bloqueio
                </button>
            </div>
        `;
    }

    const status = evento.status || "confirmado";

    const riscoConfirmacao =
        obterRiscoConfirmacaoAgendaAdmin(
            evento
        );

    if (status === "cancelado") {
        return "";
    }

    return `
        <div class="agenda-evento-acoes">
            <button
                type="button"
                onclick="atualizarStatusAgendamento(${evento.id}, 'confirmado')"
            >
                Confirmar
            </button>

            ${renderizarBotaoConcluirAgendamentoAdmin(evento)}

            ${
                riscoConfirmacao
                    ? `
                        <button
                            type="button"
                            class="acao-risco-confirmacao${
                                estadoReenvioConfirmacao.bloqueado
                                    ? " em-cooldown"
                                    : ""
                            }"
                            ${
                                estadoReenvioConfirmacao.bloqueado
                                    ? "disabled"
                                    : ""
                            }
                            onclick="abrirWhatsAppAgendamento(
                                ${evento.id},
                                'confirmacao_pendente'
                            )"
                        >
                            ${
                                estadoReenvioConfirmacao.bloqueado
                                    ? (
                                        "Aguarde "
                                        + estadoReenvioConfirmacao
                                            .minutosRestantes
                                        + " min"
                                    )
                                    : (
                                        evento.confirmacao_solicitada_em
                                            ? "Pedir novamente"
                                            : "Pedir confirma\u00e7\u00e3o"
                                    )
                            }
                        </button>
                    `
                    : ""
            }

            <button
                type="button"
                onclick="cancelarAgendamentoComMotivo(${evento.id})"
            >
                Cancelar
            </button>

            <button
                type="button"
                onclick="atualizarStatusAgendamento(${evento.id}, 'faltou')"
            >
                Faltou
            </button>

            <button
                type="button"
                onclick="abrirHistoricoCliente('${evento.telefone_cliente || ""}')"
            >
                Histórico
            </button>
        </div>
    `;
}


const JANELA_ATENCAO_CONFIRMACAO_MINUTOS = 180;

const COOLDOWN_SOLICITACAO_CONFIRMACAO_MINUTOS = 15;


function normalizarDataHoraUTCConfirmacaoAdmin(valor) {
    const texto = String(valor || "").trim();

    if (!texto) {
        return "";
    }

    if (
        texto.endsWith("Z")
        || /[+-]\d{2}:\d{2}$/.test(texto)
    ) {
        return texto;
    }

    return `${texto}Z`;
}


function obterEstadoReenvioConfirmacaoAdmin(
    evento,
    agora = new Date()
) {
    const solicitadoEm =
        evento?.confirmacao_solicitada_em;

    if (!solicitadoEm) {
        return {
            solicitado: false,
            bloqueado: false,
            minutosDecorridos: null,
            minutosRestantes: 0,
        };
    }

    const valorUTC =
        normalizarDataHoraUTCConfirmacaoAdmin(
            solicitadoEm
        );

    const dataSolicitacao = new Date(valorUTC);

    if (Number.isNaN(dataSolicitacao.getTime())) {
        return {
            solicitado: true,
            bloqueado: false,
            minutosDecorridos: null,
            minutosRestantes: 0,
        };
    }

    const diferencaMs = Math.max(
        0,
        agora.getTime() - dataSolicitacao.getTime()
    );

    const minutosDecorridos = Math.floor(
        diferencaMs / 60000
    );

    const minutosRestantes = Math.max(
        0,
        COOLDOWN_SOLICITACAO_CONFIRMACAO_MINUTOS
        - minutosDecorridos
    );

    return {
        solicitado: true,
        bloqueado: minutosRestantes > 0,
        minutosDecorridos,
        minutosRestantes,
    };
}


function formatarTempoSolicitacaoConfirmacaoAdmin(
    evento,
    agora = new Date()
) {
    const estado =
        obterEstadoReenvioConfirmacaoAdmin(
            evento,
            agora
        );

    if (!estado.solicitado) {
        return "";
    }

    const minutos = estado.minutosDecorridos;

    if (minutos === null) {
        return "Contato de confirma\u00e7\u00e3o iniciado";
    }

    if (minutos <= 0) {
        return "Contato de confirma\u00e7\u00e3o iniciado agora";
    }

    if (minutos === 1) {
        return "Contato de confirma\u00e7\u00e3o iniciado h\u00e1 1 min";
    }

    if (minutos < 60) {
        return (
            "Contato de confirma\u00e7\u00e3o iniciado h\u00e1 "
            + `${minutos} min`
        );
    }

    const horas = Math.floor(
        minutos / 60
    );

    if (horas === 1) {
        return "Contato de confirma\u00e7\u00e3o iniciado h\u00e1 1h";
    }

    return (
        "Contato de confirma\u00e7\u00e3o iniciado h\u00e1 "
        + `${horas}h`
    );
}



function obterMinutosHorarioAgendaAdmin(horario) {
    const partes = String(horario || "")
        .trim()
        .split(":");

    if (partes.length < 2) {
        return null;
    }

    const horas = Number(partes[0]);
    const minutos = Number(partes[1]);

    if (
        !Number.isInteger(horas)
        || !Number.isInteger(minutos)
        || horas < 0
        || horas > 23
        || minutos < 0
        || minutos > 59
    ) {
        return null;
    }

    return horas * 60 + minutos;
}


function obterRiscoConfirmacaoAgendaAdmin(
    evento,
    agora = new Date()
) {
    const status = String(
        evento?.status || "confirmado"
    ).toLowerCase();

    if (status !== "confirmado") {
        return null;
    }

    if (evento?.confirmado_cliente_em) {
        return null;
    }

    const dataEvento = String(
        evento?.data || ""
    ).slice(0, 10);

    const hoje = [
        agora.getFullYear(),
        String(
            agora.getMonth() + 1
        ).padStart(2, "0"),
        String(
            agora.getDate()
        ).padStart(2, "0"),
    ].join("-");

    if (dataEvento !== hoje) {
        return null;
    }

    const minutosEvento =
        obterMinutosHorarioAgendaAdmin(
            evento?.horario
        );

    if (minutosEvento === null) {
        return null;
    }

    const minutosAgora =
        agora.getHours() * 60
        + agora.getMinutes();

    const faltamMinutos =
        minutosEvento - minutosAgora;

    if (
        faltamMinutos < 0
        || faltamMinutos
            > JANELA_ATENCAO_CONFIRMACAO_MINUTOS
    ) {
        return null;
    }

    return {
        nivel: "atencao",
        faltamMinutos,
    };
}


function renderizarEventoAgendaVisual(evento) {
    if (evento.tipo === "bloqueio") {
        return `
            <article class="agenda-evento-card bloqueio">
                <div class="agenda-evento-topo">
                    <div>
                        <strong>Bloqueio de agenda</strong>
                        <br>
                        <small>
                            ${evento.horario_inicio || "-"}
                            até
                            ${evento.horario_fim || "-"}
                        </small>
                    </div>

                    <span class="badge-status status-cancelado">
                        Bloqueado
                    </span>
                </div>

                <div class="agenda-evento-info">
                    <span>
                        Profissional:
                        ${evento.profissional_label || evento.profissional || "Todos"}
                    </span>

                    <span>
                        Tipo:
                        ${evento.dia_inteiro ? "Dia inteiro" : "Intervalo"}
                    </span>

                    <span>
                        Motivo:
                        ${evento.motivo || "-"}
                    </span>
                </div>

                ${renderizarAcoesAgendaVisual(evento)}
            </article>
        `;
    }

    const status = evento.status || "confirmado";

    const riscoConfirmacao =
        obterRiscoConfirmacaoAgendaAdmin(
            evento
        );

    const alertaConfirmacao = (
        riscoConfirmacao
            ? `
                <span class="badge-risco-confirmacao-agenda">
                    Aten\u00e7\u00e3o: pr\u00f3ximo sem confirma\u00e7\u00e3o
                </span>
            `
            : ""
    );

    const solicitacaoConfirmacao = (
        status === "confirmado"
        && !evento.confirmado_cliente_em
        && evento.confirmacao_solicitada_em
            ? `
                <span class="badge-solicitacao-confirmacao-agenda">
                    ${formatarTempoSolicitacaoConfirmacaoAdmin(
                        evento
                    )}
                </span>
            `
            : ""
    );

    const confirmacaoCliente = (
        status === "confirmado"
            ? (
                evento.confirmado_cliente_em
                    ? `
                        <span class="badge-confirmacao-cliente confirmado">
                            &#10003; Cliente confirmou
                        </span>
                    `
                    : `
                        <span class="badge-confirmacao-cliente aguardando">
                            Aguardando cliente
                        </span>
                    `
            )
            : ""
    );


    return `
        <article class="agenda-evento-card agendamento${riscoConfirmacao ? " risco-confirmacao" : ""}">
            <div class="agenda-evento-topo">
                <div>
                    <strong>
                        ${evento.horario || "-"} — ${evento.cliente_nome || "Cliente"}
                    </strong>
                    <br>
                    <small>
                        ${evento.servico || "-"}
                        •
                        ${evento.profissional || "-"}
                    </small>
                </div>

                <div class="agenda-evento-status-cliente">
                    <span class="badge-status ${classeStatusAgendamento(status)}">
                        ${traduzirStatusAgendamento(status)}
                    </span>

                    ${confirmacaoCliente}
                    ${solicitacaoConfirmacao}
                    ${alertaConfirmacao}
                </div>
            </div>

            <div class="agenda-evento-info">
                <span>
                    Telefone:
                    ${evento.telefone_cliente || "-"}
                </span>

                ${
                    usuarioAdminPodeVerAlgumFinanceiro()
                        ? `
                            <span>
                                Valor:
                                ${formatarMoeda(
                                    evento.valor || 0
                                )}
                            </span>
                        `
                        : ""
                }

                <span>
                    Duração:
                    ${evento.duracao_minutos || 30} min
                </span>

                ${
                    evento.observacao_interna
                        ? `<span>Obs.: ${evento.observacao_interna}</span>`
                        : ""
                }
            </div>

            ${renderizarAcoesAgendaVisual(evento)}
        </article>
    `;
}


let agendaVisualUltimosDados = null;
let intervaloAtualizacaoCooldownAgenda = null;


function secaoAgendaEstaVisivelAdmin() {
    const secao =
        document.getElementById("secao-agenda");

    return Boolean(
        secao
        && secao.classList.contains("ativa")
    );
}


function atualizarCooldownConfirmacaoAgendaAutomaticamente() {
    if (!secaoAgendaEstaVisivelAdmin()) {
        return;
    }

    if (!agendaVisualUltimosDados) {
        return;
    }

    renderizarAgendaVisualDia(
        agendaVisualUltimosDados
    );
}


function iniciarAtualizacaoCooldownAgendaAdmin() {
    if (intervaloAtualizacaoCooldownAgenda) {
        return;
    }

    intervaloAtualizacaoCooldownAgenda =
        window.setInterval(
            atualizarCooldownConfirmacaoAgendaAutomaticamente,
            60000
        );
}


function renderizarAgendaVisualDia(dados) {

    agendaVisualUltimosDados = dados || null;

    const container = document.getElementById("agenda-visual-lista");

    if (!container) {
        return;
    }

    preencherProfissionaisAgendaVisual(dados.profissionais || []);

    const resumo = dados.resumo || {};

    const podeVerFinanceiro =
        usuarioAdminPodeVerAlgumFinanceiro();

    const cardPrevisto =
        document
            .getElementById("agenda-dia-previsto")
            ?.closest(".agenda-resumo-card");

    const cardFaturado =
        document
            .getElementById("agenda-dia-faturado")
            ?.closest(".agenda-resumo-card");

    if (cardPrevisto) {
        cardPrevisto.hidden =
            !podeVerFinanceiro;
    }

    if (cardFaturado) {
        cardFaturado.hidden =
            !podeVerFinanceiro;
    }

    document.getElementById("agenda-dia-total").textContent =
        resumo.total_agendamentos || 0;

    document.getElementById("agenda-dia-confirmados").textContent =
        resumo.confirmados || 0;

    document.getElementById("agenda-dia-confirmados-cliente").textContent =
        resumo.confirmados_cliente || 0;

    document.getElementById("agenda-dia-aguardando-confirmacao").textContent =
        resumo.aguardando_confirmacao_cliente || 0;

    document.getElementById("agenda-efetividade-contatados").textContent =
        resumo.solicitacoes_confirmacao || 0;

    document.getElementById("agenda-efetividade-confirmaram").textContent =
        resumo.confirmacoes_apos_solicitacao || 0;

    document.getElementById("agenda-efetividade-aguardando").textContent =
        resumo.aguardando_apos_solicitacao || 0;

    const taxaEfetividadeConfirmacao =
        Number(resumo.taxa_confirmacao_apos_solicitacao || 0);

    document.getElementById("agenda-efetividade-taxa").textContent =
        `${taxaEfetividadeConfirmacao.toFixed(1).replace(".", ",")}%`;

    document.getElementById("agenda-dia-concluidos").textContent =
        resumo.concluidos || 0;

    document.getElementById("agenda-dia-cancelados").textContent =
        resumo.cancelados || 0;

    document.getElementById("agenda-dia-faltas").textContent =
        resumo.faltas || 0;

    document.getElementById("agenda-dia-previsto").textContent =
        formatarMoeda(resumo.faturamento_previsto || 0);

    document.getElementById("agenda-dia-faturado").textContent =
        formatarMoeda(resumo.faturamento_concluido || 0);

    const linhaDoTempo = dados.linha_do_tempo || [];
    const eventos = dados.eventos || [];

    container.innerHTML = `
        <div class="mensagem-vazia">
            Carregando agenda visual...
        </div>
    `;

    if (!linhaDoTempo.length) {
        container.innerHTML = `
            <tr>
                <td colspan="8">
                    ${criarEstadoVazioAdmin({
                        icone: "◴",
                        titulo: "Nenhum agendamento recebido ainda",
                        descricao:
                            "Copie o link público e envie para seus clientes começarem a agendar.",
                        textoBotao: "Copiar link público",
                        secaoDestino: "secao-dashboard",
                        })}
                    </td>
                </tr>
            `;

        return;
    }

    const horariosDaGrade = new Set(
        linhaDoTempo.map((slot) => slot.horario)
    );

    for (const slot of linhaDoTempo) {
        const eventosDoHorario = eventos.filter((evento) => {
            return eventoPertenceAoHorario(
                evento,
                slot.horario
            );
        });

        const horarioAtual = slotEstaNoPeriodoAtual(
            slot.horario,
            dados.data
        );

        const linha = document.createElement("div");

        linha.className = horarioAtual
            ? "agenda-linha-horario horario-atual"
            : "agenda-linha-horario";

        linha.innerHTML = `
            <div class="agenda-horario-label ${horarioAtual ? "agora" : ""}">
                ${slot.horario}
            </div>

            <div class="agenda-eventos-slot">
                ${
                    eventosDoHorario.length
                        ? eventosDoHorario
                            .map(renderizarEventoAgendaVisual)
                            .join("")
                        : `<div class="agenda-slot-vazio">Livre</div>`
                }
            </div>
        `;

        container.appendChild(linha);
    }

    const eventosForaDaGrade = eventos.filter((evento) => {
        const horarioEvento = String(
            evento.horario
            || evento.horario_inicio
            || ""
        );

        return (
            horarioEvento
            && !horariosDaGrade.has(horarioEvento)
        );
    });

    if (eventosForaDaGrade.length) {
        const blocoForaDaGrade = document.createElement("div");

        blocoForaDaGrade.className = "agenda-eventos-fora-grade";

        blocoForaDaGrade.innerHTML = `
            <h4>Eventos fora da grade de horários</h4>

            ${
                eventosForaDaGrade
                    .map(renderizarEventoAgendaVisual)
                    .join("")
            }
        `;

        container.appendChild(blocoForaDaGrade);
    }

    atualizarTextoUltimaAtualizacaoAgenda();
}


async function carregarAgendaVisualDia(opcoes = {}) {
    if (!adminProntoParaRequisicao()) {
        return;
    }

    if (agendaVisualEmCarregamento) {
        agendaVisualRecarregarDepois = true;
        return;
    }

    agendaVisualEmCarregamento = true;

    const container = document.getElementById("agenda-visual-lista");

    if (!container) {
        return;
    }

    const data = obterValorCampo(
        "agenda-visual-data",
        obterDataLocalAdmin()
    );

    const profissional = obterValorCampo(
        "agenda-visual-profissional",
        ""
    );

    const params = new URLSearchParams();

    params.set("data", data);

    if (profissional) {
        params.set("profissional", profissional);
    }

    const containerAgendaVisual = document.getElementById(
      "agenda-visual-lista",
    );

    if (containerAgendaVisual) {
      containerAgendaVisual.innerHTML = criarEstadoVazioAdmin({
        icone: "◴",
        titulo: "Nenhum horário encontrado",
        descricao:
          "Não existem horários configurados para esta data ou profissional.",
        textoBotao: "Conferir horários",
        secaoDestino: "secao-configuracoes",
      });
    }

    try {
        const dados = await apiRequest(
            `/api/${tenantSlugLogado}/admin/agenda-dia?${params.toString()}`,
            {
                auth: true,
            }
        );

        renderizarAgendaVisualDia(dados);

    } catch (erro) {
        tratarErro(erro);

    } finally {
        agendaVisualEmCarregamento = false;

        if (agendaVisualRecarregarDepois) {
            agendaVisualRecarregarDepois = false;

            carregarAgendaVisualDia({
                forcar: true,
            });
        }
    }
}


window.carregarAgendaVisualDia = carregarAgendaVisualDia;


/* =========================================================
   ESTOQUE_ADMIN_UI_V1
   Lazy-load de produtos e alertas.
========================================================= */

let estoqueProdutosAdminCache = [];
let estoqueAlertasAdminCache = [];


function formatarQuantidadeEstoqueAdmin(valor) {
    const numero = Number(valor);

    if (!Number.isFinite(numero)) {
        return "0";
    }

    return numero.toLocaleString("pt-BR", {
        maximumFractionDigits: 2,
    });
}


function criarElementoEstoqueAdmin(tag, texto = "", className = "") {
    const elemento = document.createElement(tag);

    if (texto !== "") {
        elemento.textContent = texto;
    }

    if (className) {
        elemento.className = className;
    }

    return elemento;
}


function renderizarProdutosEstoqueAdmin(produtos = []) {
    const lista = document.getElementById(
        "estoque-lista-admin"
    );

    if (!lista) {
        return;
    }

    lista.innerHTML = "";

    lista.className =
        "estoque-admin-lista estoque-admin-produtos-grid";

    if (
        !Array.isArray(produtos)
        || !produtos.length
    ) {
        lista.classList.add(
            "estoque-admin-lista-vazia"
        );

        const vazio = criarElementoEstoqueAdmin(
            "div"
        );

        vazio.className =
            "estoque-admin-estado-vazio";

        vazio.innerHTML = `
            <span
                class="estoque-admin-estado-vazio-icone"
                aria-hidden="true"
            >
                &#9638;
            </span>

            <div>
                <strong>
                    Nenhum produto cadastrado
                </strong>

                <p>
                    Cadastre seu primeiro produto para
                    acompanhar saldos, estoque m\u00ednimo
                    e movimenta\u00e7\u00f5es.
                </p>

                <button
                    type="button"
                    class="btn-add estoque-admin-vazio-acao"
                    onclick="abrirModalNovoProdutoEstoqueAdmin()"
                >
                    + Novo produto
                </button>
            </div>
        `;

        lista.appendChild(vazio);

        return;
    }

    produtos.forEach((produto) => {
        const quantidadeAtual = Number(
            produto?.quantidade_atual || 0
        );

        const estoqueMinimo = Number(
            produto?.estoque_minimo || 0
        );

        const semEstoque =
            quantidadeAtual <= 0;

        const estoqueBaixo =
            Boolean(produto?.estoque_baixo);

        const card = criarElementoEstoqueAdmin(
            "article"
        );

        card.className =
            "estoque-admin-produto-card";

        if (semEstoque) {
            card.classList.add(
                "estoque-admin-produto-card-critico"
            );
        } else if (estoqueBaixo) {
            card.classList.add(
                "estoque-admin-produto-card-alerta"
            );
        }


        const topo = criarElementoEstoqueAdmin(
            "div"
        );

        topo.className =
            "estoque-admin-produto-topo";


        const info = criarElementoEstoqueAdmin(
            "div"
        );

        info.className =
            "estoque-admin-produto-info";


        const nome = criarElementoEstoqueAdmin(
            "strong",
            produto?.nome || "Produto sem nome"
        );

        nome.className =
            "estoque-admin-produto-nome";


        const sku = criarElementoEstoqueAdmin(
            "small",
            produto?.sku
                ? `SKU ${produto.sku}`
                : "Sem SKU cadastrado"
        );

        sku.className =
            "estoque-admin-produto-sku";


        info.append(
            nome,
            sku
        );


        const status = criarElementoEstoqueAdmin(
            "span"
        );

        status.className =
            "estoque-admin-produto-status";

        if (semEstoque) {
            status.classList.add(
                "estoque-admin-produto-status-critico"
            );

            status.textContent =
                "Sem estoque";

        } else if (estoqueBaixo) {
            status.classList.add(
                "estoque-admin-produto-status-alerta"
            );

            status.textContent =
                "Estoque baixo";

        } else {
            status.classList.add(
                "estoque-admin-produto-status-normal"
            );

            status.textContent =
                "Estoque normal";
        }


        topo.append(
            info,
            status
        );


        const metricas = criarElementoEstoqueAdmin(
            "div"
        );

        metricas.className =
            "estoque-admin-produto-metricas";


        const atual = criarElementoEstoqueAdmin(
            "div"
        );

        atual.className =
            "estoque-admin-produto-metrica";

        atual.innerHTML = `
            <span>Saldo atual</span>

            <strong>
                ${formatarQuantidadeEstoqueAdmin(
                    quantidadeAtual
                )}
                ${produto?.unidade || "un"}
            </strong>
        `;


        const minimo = criarElementoEstoqueAdmin(
            "div"
        );

        minimo.className =
            "estoque-admin-produto-metrica";

        minimo.innerHTML = `
            <span>Estoque m\u00ednimo</span>

            <strong>
                ${formatarQuantidadeEstoqueAdmin(
                    estoqueMinimo
                )}
                ${produto?.unidade || "un"}
            </strong>
        `;


        const disponibilidade =
            criarElementoEstoqueAdmin(
                "div"
            );

        disponibilidade.className =
            "estoque-admin-produto-metrica "
            + "estoque-admin-produto-metrica-contexto";

        let contexto = "Opera\u00e7\u00e3o saud\u00e1vel";

        if (semEstoque) {
            contexto = "Reposi\u00e7\u00e3o necess\u00e1ria";
        } else if (estoqueBaixo) {
            contexto = "Aten\u00e7\u00e3o necess\u00e1ria";
        }

        disponibilidade.innerHTML = `
            <span>Situa\u00e7\u00e3o</span>

            <strong>
                ${contexto}
            </strong>
        `;


        metricas.append(
            atual,
            minimo,
            disponibilidade
        );


        const acoes = criarElementoEstoqueAdmin(
            "div"
        );

        acoes.className =
            "estoque-admin-produto-acoes";


        const botaoHistorico =
            criarElementoEstoqueAdmin(
                "button",
                "Hist\u00f3rico"
            );

        botaoHistorico.type =
            "button";

        botaoHistorico.className =
            "btn-sair "
            + "estoque-admin-produto-btn-secundario";

        botaoHistorico.addEventListener(
            "click",
            () => abrirHistoricoEstoqueAdmin(
                produto
            )
        );


        const botaoMovimentar =
            criarElementoEstoqueAdmin(
                "button",
                "Movimentar"
            );

        botaoMovimentar.type =
            "button";

        botaoMovimentar.className =
            "btn-add "
            + "estoque-admin-produto-btn-principal";

        botaoMovimentar.addEventListener(
            "click",
            () => abrirModalMovimentacaoEstoqueAdmin(
                produto
            )
        );


        acoes.append(
            botaoHistorico,
            botaoMovimentar
        );


        card.append(
            topo,
            metricas,
            acoes
        );

        lista.appendChild(
            card
        );
    });
}


function atualizarResumoEstoqueAdmin(
    produtosResposta,
    alertasResposta
) {
    const totalProdutos = document.getElementById(
        "estoque-total-produtos-admin"
    );

    const totalAlertas = document.getElementById(
        "estoque-total-alertas-admin"
    );

    if (totalProdutos) {
        totalProdutos.textContent = String(
            Number(produtosResposta?.quantidade) || 0
        );
    }

    if (totalAlertas) {
        totalAlertas.textContent = String(
            Number(alertasResposta?.quantidade) || 0
        );
    }
}



function abrirModalNovoProdutoEstoqueAdmin() {
    const modal = document.getElementById(
        "modal-novo-produto-estoque-admin"
    );

    if (!modal) {
        return;
    }

    modal.style.display = "flex";

    const nome = document.getElementById(
        "estoque-produto-nome-admin"
    );

    if (nome) {
        setTimeout(() => nome.focus(), 0);
    }
}


function fecharModalNovoProdutoEstoqueAdmin() {
    const modal = document.getElementById(
        "modal-novo-produto-estoque-admin"
    );

    if (!modal) {
        return;
    }

    modal.style.display = "none";
}


function resetarFormularioProdutoEstoqueAdmin() {
    const formulario = document.getElementById(
        "form-novo-produto-estoque-admin"
    );

    if (!formulario) {
        return;
    }

    formulario.reset();

    const unidade = document.getElementById(
        "estoque-produto-unidade-admin"
    );

    const quantidade = document.getElementById(
        "estoque-produto-quantidade-admin"
    );

    const minimo = document.getElementById(
        "estoque-produto-minimo-admin"
    );

    if (unidade) {
        unidade.value = "un";
    }

    if (quantidade) {
        quantidade.value = "0";
    }

    if (minimo) {
        minimo.value = "0";
    }
}


async function salvarNovoProdutoEstoqueAdmin(event) {
    event.preventDefault();

    const nome = document
        .getElementById("estoque-produto-nome-admin")
        ?.value
        ?.trim();

    const sku = document
        .getElementById("estoque-produto-sku-admin")
        ?.value
        ?.trim();

    const unidade = document
        .getElementById("estoque-produto-unidade-admin")
        ?.value
        ?.trim();

    const quantidadeInicial = Number(
        document.getElementById(
            "estoque-produto-quantidade-admin"
        )?.value
    );

    const estoqueMinimo = Number(
        document.getElementById(
            "estoque-produto-minimo-admin"
        )?.value
    );

    if (!nome) {
        exibirMensagemAdmin(
            "Informe o nome do produto.",
            "erro"
        );
        return;
    }

    if (!unidade) {
        exibirMensagemAdmin(
            "Informe a unidade do produto.",
            "erro"
        );
        return;
    }

    if (
        !Number.isFinite(quantidadeInicial)
        || quantidadeInicial < 0
    ) {
        exibirMensagemAdmin(
            "Quantidade inicial invalida.",
            "erro"
        );
        return;
    }

    if (
        !Number.isFinite(estoqueMinimo)
        || estoqueMinimo < 0
    ) {
        exibirMensagemAdmin(
            "Estoque minimo invalido.",
            "erro"
        );
        return;
    }

    const botao = document.getElementById(
        "btn-salvar-produto-estoque-admin"
    );

    if (botao) {
        botao.disabled = true;
        botao.textContent = "Salvando...";
    }

    try {
        await apiRequest(
            `/api/${tenantSlugLogado}/estoque/produtos`,
            {
                method: "POST",
                auth: true,
                body: {
                    nome,
                    sku: sku || null,
                    unidade,
                    quantidade_inicial: quantidadeInicial,
                    estoque_minimo: estoqueMinimo,
                },
            }
        );

        resetarFormularioProdutoEstoqueAdmin();
        fecharModalNovoProdutoEstoqueAdmin();

        await carregarEstoqueAdmin();

        exibirMensagemAdmin(
            "Produto cadastrado com sucesso.",
            "sucesso"
        );

    } catch (erro) {
        console.error(
            "Erro ao cadastrar produto no estoque:",
            erro
        );

        tratarErro(erro);

    } finally {
        if (botao) {
            botao.disabled = false;
            botao.textContent = "Salvar produto";
        }
    }
}




function formatarDataHoraEstoqueAdmin(valor) {
    if (!valor) {
        return "-";
    }

    const data = new Date(valor);

    if (Number.isNaN(data.getTime())) {
        return valor;
    }

    return data.toLocaleString("pt-BR", {
        dateStyle: "short",
        timeStyle: "short",
    });
}


function fecharModalHistoricoEstoqueAdmin() {
    const modal = document.getElementById(
        "modal-historico-estoque-admin"
    );

    if (modal) {
        modal.style.display = "none";
    }
}


function renderizarHistoricoEstoqueAdmin(
    produto,
    movimentacoes
) {
    const lista = document.getElementById(
        "estoque-historico-lista-admin"
    );

    const tituloProduto = document.getElementById(
        "estoque-historico-produto-admin"
    );

    if (tituloProduto) {
        tituloProduto.textContent =
            produto?.nome || "Produto selecionado";
    }

    if (!lista) {
        return;
    }

    lista.innerHTML = "";

    if (
        !Array.isArray(movimentacoes)
        || !movimentacoes.length
    ) {
        const vazio = criarElementoEstoqueAdmin(
            "div",
            "Nenhuma movimentacao registrada para este produto."
        );

        vazio.style.padding = "24px";
        vazio.style.textAlign = "center";
        vazio.style.opacity = "0.72";

        lista.appendChild(vazio);
        return;
    }

    movimentacoes.forEach((movimentacao) => {
        const item = criarElementoEstoqueAdmin("article");

        item.style.padding = "14px";
        item.style.border =
            "1px solid rgba(136, 146, 176, 0.20)";
        item.style.borderRadius = "14px";

        const topo = criarElementoEstoqueAdmin("div");

        topo.style.display = "flex";
        topo.style.justifyContent = "space-between";
        topo.style.alignItems = "flex-start";
        topo.style.gap = "12px";
        topo.style.flexWrap = "wrap";

        const tipo = criarElementoEstoqueAdmin(
            "strong",
            movimentacao?.tipo === "saida"
                ? "Saida"
                : "Entrada"
        );

        const data = criarElementoEstoqueAdmin(
            "small",
            formatarDataHoraEstoqueAdmin(
                movimentacao?.criado_em
            )
        );

        data.style.opacity = "0.65";

        topo.append(tipo, data);

        const dados = criarElementoEstoqueAdmin("div");

        dados.style.display = "grid";
        dados.style.gridTemplateColumns =
            "repeat(auto-fit, minmax(150px, 1fr))";
        dados.style.gap = "10px";
        dados.style.marginTop = "12px";

        const criarMetrica = (rotulo, valor) => {
            const bloco = criarElementoEstoqueAdmin("div");

            const label = criarElementoEstoqueAdmin(
                "small",
                rotulo
            );

            const valorElemento = criarElementoEstoqueAdmin(
                "strong",
                valor
            );

            label.style.display = "block";
            label.style.opacity = "0.65";

            valorElemento.style.display = "block";
            valorElemento.style.marginTop = "3px";

            bloco.append(
                label,
                valorElemento
            );

            return bloco;
        };

        dados.append(
            criarMetrica(
                "Quantidade",
                formatarQuantidadeEstoqueAdmin(
                    movimentacao?.quantidade
                )
            ),
            criarMetrica(
                "Saldo anterior",
                formatarQuantidadeEstoqueAdmin(
                    movimentacao?.saldo_anterior
                )
            ),
            criarMetrica(
                "Saldo atual",
                formatarQuantidadeEstoqueAdmin(
                    movimentacao?.saldo_atual
                )
            )
        );

        const detalhes = criarElementoEstoqueAdmin("div");

        detalhes.style.marginTop = "12px";
        detalhes.style.display = "grid";
        detalhes.style.gap = "4px";

        const motivo = criarElementoEstoqueAdmin(
            "small",
            `Motivo: ${
                movimentacao?.motivo
                    || "Nao informado"
            }`
        );

        const responsavel = criarElementoEstoqueAdmin(
            "small",
            `Responsavel: ${
                movimentacao?.registrado_por
                    || "Nao informado"
            }`
        );

        motivo.style.opacity = "0.75";
        responsavel.style.opacity = "0.75";

        detalhes.append(
            motivo,
            responsavel
        );

        item.append(
            topo,
            dados,
            detalhes
        );

        lista.appendChild(item);
    });
}


async function abrirHistoricoEstoqueAdmin(produto) {
    if (!produto?.id) {
        exibirMensagemAdmin(
            "Produto invalido para historico.",
            "erro"
        );
        return;
    }

    const modal = document.getElementById(
        "modal-historico-estoque-admin"
    );

    const lista = document.getElementById(
        "estoque-historico-lista-admin"
    );

    const tituloProduto = document.getElementById(
        "estoque-historico-produto-admin"
    );

    if (tituloProduto) {
        tituloProduto.textContent =
            produto.nome || "Produto selecionado";
    }

    if (lista) {
        lista.innerHTML = "";

        const carregando = criarElementoEstoqueAdmin(
            "div",
            "Carregando historico..."
        );

        carregando.style.padding = "24px";
        carregando.style.textAlign = "center";
        carregando.style.opacity = "0.72";

        lista.appendChild(carregando);
    }

    if (modal) {
        modal.style.display = "flex";
    }

    try {
        const resposta = await apiRequest(
            `/api/${tenantSlugLogado}/estoque/movimentacoes?produto_id=${encodeURIComponent(
                produto.id
            )}`,
            {
                auth: true,
            }
        );

        const movimentacoes = Array.isArray(
            resposta?.movimentacoes
        )
            ? resposta.movimentacoes
            : [];

        renderizarHistoricoEstoqueAdmin(
            produto,
            movimentacoes
        );

    } catch (erro) {
        console.error(
            "Erro ao carregar historico de estoque:",
            erro
        );

        fecharModalHistoricoEstoqueAdmin();
        tratarErro(erro);
    }
}


let produtoMovimentacaoEstoqueAdmin = null;


function abrirModalMovimentacaoEstoqueAdmin(produto) {
    if (!produto?.id) {
        exibirMensagemAdmin(
            "Produto invalido para movimentacao.",
            "erro"
        );
        return;
    }

    produtoMovimentacaoEstoqueAdmin = produto;

    const modal = document.getElementById(
        "modal-movimentacao-estoque-admin"
    );

    const nome = document.getElementById(
        "estoque-movimentacao-produto-admin"
    );

    const saldo = document.getElementById(
        "estoque-movimentacao-saldo-admin"
    );

    const tipo = document.getElementById(
        "estoque-movimentacao-tipo-admin"
    );

    const quantidade = document.getElementById(
        "estoque-movimentacao-quantidade-admin"
    );

    const motivo = document.getElementById(
        "estoque-movimentacao-motivo-admin"
    );

    if (nome) {
        nome.textContent =
            produto.nome || "Produto selecionado";
    }

    if (saldo) {
        saldo.textContent =
            `Saldo atual: ${formatarQuantidadeEstoqueAdmin(
                produto.quantidade_atual
            )} ${produto.unidade || "un"}`;
    }

    if (tipo) {
        tipo.value = "entrada";
    }

    if (quantidade) {
        quantidade.value = "";
    }

    if (motivo) {
        motivo.value = "";
    }

    if (modal) {
        modal.style.display = "flex";
    }

    if (quantidade) {
        setTimeout(
            () => quantidade.focus(),
            0
        );
    }
}


function fecharModalMovimentacaoEstoqueAdmin() {
    const modal = document.getElementById(
        "modal-movimentacao-estoque-admin"
    );

    if (modal) {
        modal.style.display = "none";
    }

    produtoMovimentacaoEstoqueAdmin = null;
}


async function salvarMovimentacaoEstoqueAdmin(event) {
    event.preventDefault();

    const produto = produtoMovimentacaoEstoqueAdmin;

    if (!produto?.id) {
        exibirMensagemAdmin(
            "Produto nao selecionado.",
            "erro"
        );
        return;
    }

    const tipo = document.getElementById(
        "estoque-movimentacao-tipo-admin"
    )?.value;

    const quantidade = Number(
        document.getElementById(
            "estoque-movimentacao-quantidade-admin"
        )?.value
    );

    const motivo = document.getElementById(
        "estoque-movimentacao-motivo-admin"
    )?.value?.trim();

    if (
        tipo !== "entrada"
        && tipo !== "saida"
    ) {
        exibirMensagemAdmin(
            "Tipo de movimentacao invalido.",
            "erro"
        );
        return;
    }

    if (
        !Number.isFinite(quantidade)
        || quantidade <= 0
    ) {
        exibirMensagemAdmin(
            "Informe uma quantidade maior que zero.",
            "erro"
        );
        return;
    }

    const botao = document.getElementById(
        "btn-salvar-movimentacao-estoque-admin"
    );

    if (botao) {
        botao.disabled = true;
        botao.textContent = "Salvando...";
    }

    try {
        await apiRequest(
            `/api/${tenantSlugLogado}/estoque/produtos/${produto.id}/movimentacoes`,
            {
                method: "POST",
                auth: true,
                body: {
                    tipo,
                    quantidade,
                    motivo: motivo || null,
                },
            }
        );

        fecharModalMovimentacaoEstoqueAdmin();

        await carregarEstoqueAdmin();

        exibirMensagemAdmin(
            tipo === "entrada"
                ? "Entrada registrada com sucesso."
                : "Saida registrada com sucesso.",
            "sucesso"
        );

    } catch (erro) {
        console.error(
            "Erro ao movimentar estoque:",
            erro
        );

        tratarErro(erro);

    } finally {
        if (botao) {
            botao.disabled = false;
            botao.textContent =
                "Confirmar movimentacao";
        }
    }
}


async function carregarEstoqueAdmin() {
    if (!tenantSlugLogado) {
        return;
    }

    const lista = document.getElementById(
        "estoque-lista-admin"
    );

    if (lista) {
        lista.className =
            "estoque-admin-lista "
            + "estoque-admin-lista-carregando";

        lista.innerHTML = `
            <div class="estoque-admin-loading">
                <span
                    class="estoque-admin-loading-indicador"
                    aria-hidden="true"
                ></span>

                <div>
                    <strong>
                        Atualizando estoque
                    </strong>

                    <small>
                        Buscando produtos e alertas...
                    </small>
                </div>
            </div>
        `;
    }

    const [
        produtosResposta,
        alertasResposta,
    ] = await Promise.all([
        apiRequest(
            `/api/${tenantSlugLogado}/estoque/produtos`,
            {
                auth: true,
            }
        ),
        apiRequest(
            `/api/${tenantSlugLogado}/estoque/alertas`,
            {
                auth: true,
            }
        ),
    ]);

    estoqueProdutosAdminCache = Array.isArray(
        produtosResposta?.produtos
    )
        ? produtosResposta.produtos
        : [];

    estoqueAlertasAdminCache = Array.isArray(
        alertasResposta?.produtos
    )
        ? alertasResposta.produtos
        : [];

    atualizarResumoEstoqueAdmin(
        produtosResposta,
        alertasResposta
    );

    renderizarProdutosEstoqueAdmin(
        estoqueProdutosAdminCache
    );
}


async function carregarDadosDaSecaoAdmin(secaoId, opcoes = {}) {
    const forcar = Boolean(opcoes.forcar);

    if (!secaoId) {
        return;
    }

    if (!tenantSlugLogado) {
        return;
    }

    if (
        secoesAdminCarregando.has(secaoId)
    ) {
        return;
    }

    if (
        secoesAdminCarregadas.has(secaoId)
        && !forcar
    ) {
        return;
    }

    secoesAdminCarregando.add(secaoId);

    try {
        if (secaoId === "secao-dashboard") {
            await Promise.all([
                carregarConfiguracaoAtual(),
                carregarEquipe(),
                carregarServicos(),
                carregarAgendamentos(),
            ]);
        }

        if (secaoId === "secao-configuracoes") {
            await Promise.all([
                carregarConfiguracaoAtual(),
                carregarEquipe(),
                carregarServicos(),
            ]);
        }

        if (secaoId === "secao-servicos") {
          await carregarServicos({
            forcar,
          });
        }

        if (secaoId === "secao-profissionais") {
          await Promise.all([
            carregarEquipe({
              forcar,
            }),
            carregarUsuariosOperacionaisAdmin(),
          ]);
        }

        if (secaoId === "secao-admin-assinatura") {
            await carregarAssinaturaAdmin();
        }

        if (secaoId === "secao-agenda") {
            await Promise.all([
                carregarAgendamentos(),
                carregarAgendaVisualDia(),
            ]);
        }

        if (secaoId === "secao-bloqueios-agenda") {
            await Promise.all([
                carregarProfissionaisBloqueio(),
                carregarBloqueiosAgenda(),
            ]);
        }

        if (secaoId === "secao-clientes-crm") {
            await carregarClientesCRM();
        }

        if (secaoId === "secao-estoque") {
            await carregarEstoqueAdmin();
        }

        secoesAdminCarregadas.add(secaoId);

    } catch (erro) {
        console.error(
            "Erro ao carregar seção do admin:",
            secaoId,
            erro
        );

        tratarErro(erro);

    } finally {
        secoesAdminCarregando.delete(secaoId);
    }
}


function invalidarSecaoAdmin(secaoId) {
    secoesAdminCarregadas.delete(secaoId);
}


function invalidarSecoesAdmin(secaoIds = []) {
    secaoIds.forEach((secaoId) => {
        invalidarSecaoAdmin(secaoId);
    });
}


async function carregarTudo(opcoes = {}) {
    const secaoSalva = localStorage.getItem(
        "gesto_admin_secao_ativa"
    );

    const secaoInicial = secaoSalva || "secao-dashboard";

    await carregarDadosDaSecaoAdmin(
        secaoInicial,
        {
            forcar: Boolean(opcoes.forcar),
        }
    );
}




async function atualizarPainelAdmin() {
    if (!adminProntoParaRequisicao()) {
        return;
    }

    if (painelAdminAtualizando) {
        return;
    }

    painelAdminAtualizando = true;

    try {
        const secaoAtual =
            document.querySelector(".secao-admin.ativa")?.id
            || localStorage.getItem("gesto_admin_secao_ativa")
            || "secao-admin-dashboard";

        await carregarDadosDaSecaoAdmin(
            secaoAtual,
            {
                forcar: true,
            }
        );

        await carregarAvisosAdmin({
            forcar: true,
        });

        await carregarConfiguracaoAtual({
            forcar: true,
        });

        exibirMensagemAdmin(
            "Painel atualizado com sucesso.",
            "sucesso"
        );

    } catch (erro) {
        tratarErroAdmin(erro);

    } finally {
        painelAdminAtualizando = false;
    }
}



function atualizarPrioridadeInsightDashboardAdmin() {
    const card = document.getElementById(
        "dashboard-insight-dia"
    );

    const titulo = document.getElementById(
        "dashboard-insight-titulo"
    );

    const texto = document.getElementById(
        "dashboard-insight-texto"
    );

    if (!card || !titulo || !texto) {
        return;
    }

    const conteudo = (
        `${titulo.textContent || ""} ${texto.textContent || ""}`
    )
        .trim()
        .toLowerCase();

    const termosCriticos = [
        "cancelamento pendente",
        "cancelamentos pendentes",
        "cliente faltou",
        "clientes faltaram",
        "atrasado",
        "atrasados",
        "pagamento pendente",
        "pagamentos pendentes",
        "comiss\u00e3o pendente",
        "comiss\u00f5es pendentes",
        "agenda lotada",
        "sem hor\u00e1rio dispon\u00edvel",
        "erro",
        "risco",
    ];

    const termosPositivos = [
        "tudo certo",
        "sem pend",
        "agenda tranquila",
        "opera\u00e7\u00e3o normal",
        "sem alerta",
    ];

    const temCritico = termosCriticos.some(
        (termo) => conteudo.includes(termo)
    );

    const temPositivo = termosPositivos.some(
        (termo) => conteudo.includes(termo)
    );

    card.classList.remove(
        "dashboard-insight-prioridade-alta",
        "dashboard-insight-prioridade-baixa"
    );

    if (temCritico) {
        card.classList.add(
            "dashboard-insight-prioridade-alta"
        );
        return;
    }

    if (temPositivo) {
        card.classList.add(
            "dashboard-insight-prioridade-baixa"
        );
    }
}


function iniciarObservacaoInsightDashboardAdmin() {
    const titulo = document.getElementById(
        "dashboard-insight-titulo"
    );

    const texto = document.getElementById(
        "dashboard-insight-texto"
    );

    if (!titulo || !texto) {
        return;
    }

    atualizarPrioridadeInsightDashboardAdmin();

    const observer = new MutationObserver(() => {
        atualizarPrioridadeInsightDashboardAdmin();
    });

    observer.observe(titulo, {
        childList: true,
        characterData: true,
        subtree: true,
    });

    observer.observe(texto, {
        childList: true,
        characterData: true,
        subtree: true,
    });
}


window.atualizarPrioridadeInsightDashboardAdmin =
    atualizarPrioridadeInsightDashboardAdmin;


window.onload = iniciarPainel;
window.dispensarAvisoAdmin = dispensarAvisoAdmin;
window.abrirModalChamadoAdmin = abrirModalChamadoAdmin;
window.fecharModalChamadoAdmin = fecharModalChamadoAdmin;
window.criarChamadoAdmin = criarChamadoAdmin;
window.carregarChamadosAdmin = carregarChamadosAdmin;
window.abrirModalHistoricoChamadosAdmin = abrirModalHistoricoChamadosAdmin;
window.fecharModalHistoricoChamadosAdmin = fecharModalHistoricoChamadosAdmin;
window.carregarTudo = carregarTudo;
window.atualizarPainelAdmin = atualizarPainelAdmin;
window.abrirWhatsAppAgendamento = abrirWhatsAppAgendamento;
window.marcarAgendamentosComoVistos = marcarAgendamentosComoVistos;
window.assinarPlanoMercadoPagoAdmin = assinarPlanoMercadoPagoAdmin;
window.atualizarAvisoBloqueioAdmin = atualizarAvisoBloqueioAdmin;



function iniciarNavegacaoConfiguracoesAdmin() {
    const navegacao = document.querySelector(
        ".configuracoes-nav-admin"
    );

    if (!navegacao) {
        return;
    }

    navegacao.addEventListener("click", (event) => {
        const botao = event.target.closest(
            "[data-config-destino]"
        );

        if (!botao) {
            return;
        }

        const destinoId =
            botao.dataset.configDestino;

        const destino =
            document.getElementById(destinoId);

        if (!destino) {
            return;
        }

        destino.scrollIntoView({
            behavior: "smooth",
            block: "start",
        });

        navegacao
            .querySelectorAll("[data-config-destino]")
            .forEach((item) => {
                item.classList.toggle(
                    "ativo",
                    item === botao
                );
            });
    });
}



function configurarMenuLateralRetratilAdmin() {
    const sidebar = document.querySelector(
        ".admin-sidebar"
    );

    if (!sidebar) {
        return;
    }

    if (
        document.getElementById(
            "btn-fechar-sidebar-admin"
        )
    ) {
        return;
    }

    const btnFechar =
        document.createElement("button");

    btnFechar.type = "button";
    btnFechar.id =
        "btn-fechar-sidebar-admin";
    btnFechar.className =
        "btn-fechar-sidebar-admin";
    btnFechar.setAttribute(
        "aria-label",
        "Fechar menu lateral"
    );
    btnFechar.innerHTML = "&times;";


    const btnAbrir =
        document.createElement("button");

    btnAbrir.type = "button";
    btnAbrir.id =
        "btn-abrir-sidebar-admin";
    btnAbrir.className =
        "btn-abrir-sidebar-admin";
    btnAbrir.setAttribute(
        "aria-label",
        "Abrir menu lateral"
    );
    btnAbrir.innerHTML = "&#9776;";


    const overlay =
        document.createElement("div");

    overlay.id =
        "overlay-sidebar-admin";
    overlay.className =
        "overlay-sidebar-admin";


    sidebar.prepend(btnFechar);
    document.body.appendChild(btnAbrir);
    document.body.appendChild(overlay);


    function fecharSidebarAdmin() {
        document.body.classList.add(
            "admin-sidebar-retraida"
        );

        btnAbrir.setAttribute(
            "aria-expanded",
            "false"
        );
    }


    function abrirSidebarAdmin() {
        document.body.classList.remove(
            "admin-sidebar-retraida"
        );

        btnAbrir.setAttribute(
            "aria-expanded",
            "true"
        );
    }


    btnFechar.addEventListener(
        "click",
        fecharSidebarAdmin
    );

    btnAbrir.addEventListener(
        "click",
        abrirSidebarAdmin
    );

    overlay.addEventListener(
        "click",
        fecharSidebarAdmin
    );


    document.addEventListener(
        "keydown",
        (event) => {
            if (event.key === "Escape") {
                fecharSidebarAdmin();
            }
        }
    );


    sidebar.addEventListener(
        "click",
        (event) => {
            const item = event.target.closest(
                ".admin-nav-item"
            );

            if (
                item
                && window.innerWidth <= 1100
            ) {
                fecharSidebarAdmin();
            }
        }
    );


    document.addEventListener(
        "click",
        (event) => {
            if (
                window.innerWidth > 1100
                || document.body.classList.contains(
                    "admin-sidebar-retraida"
                )
            ) {
                return;
            }

            const clicouSidebar =
                sidebar.contains(event.target);

            const clicouAbrir =
                btnAbrir.contains(event.target);

            const clicouMenuPainel =
                Boolean(
                    event.target.closest(
                        ".btn-menu-mobile"
                    )
                );

            if (
                !clicouSidebar
                && !clicouAbrir
                && !clicouMenuPainel
            ) {
                fecharSidebarAdmin();
            }
        }
    );


    window.fecharSidebarAdmin =
        fecharSidebarAdmin;

    window.abrirSidebarAdmin =
        abrirSidebarAdmin;


    /*
     * Estado inicial responsivo:
     *
     * - desktop largo: sidebar aberta
     * - tablet/mobile: sidebar fechada
     *
     * Depois da inicializacao, o usuario controla
     * normalmente pelo botao "Menu do painel".
     */

    if (window.innerWidth <= 1100) {
        fecharSidebarAdmin();
    } else {
        abrirSidebarAdmin();
    }
}



function normalizarTextoAcaoAgendaAdmin(valor) {
    return String(valor || "")
        .replace(/\s+/g, " ")
        .trim()
        .toLowerCase();
}


function criarMenuMaisAcoesAgendaAdmin() {
    const detalhes = document.createElement(
        "details"
    );

    detalhes.className =
        "agenda-mais-acoes-admin";

    const resumo = document.createElement(
        "summary"
    );

    resumo.textContent = "Mais a\u00e7\u00f5es";

    const conteudo = document.createElement(
        "div"
    );

    conteudo.className =
        "agenda-mais-acoes-conteudo";

    detalhes.appendChild(resumo);
    detalhes.appendChild(conteudo);

    return {
        detalhes,
        conteudo,
    };
}


function fecharMenusAcoesAgendaAdmin(
    excecao = null
) {
    document
        .querySelectorAll(
            ".agenda-mais-acoes-admin[open]"
        )
        .forEach((menu) => {
            if (menu !== excecao) {
                menu.removeAttribute("open");
            }
        });
}


function alternarDetalhesLinhaAgendaAdmin(
    botao
) {
    const linha =
        botao?.closest("tr");

    if (!linha) {
        return;
    }

    const linhaDetalhes =
        linha.nextElementSibling;

    if (
        !linhaDetalhes
        || !linhaDetalhes.querySelector(
            ".linha-detalhes-agendamento"
        )
    ) {
        return;
    }

    const vaiAbrir =
        linhaDetalhes.hidden;

    linhaDetalhes.hidden = !vaiAbrir;

    botao.textContent = vaiAbrir
        ? "Ocultar detalhes"
        : "Detalhes";
}


function organizarAcoesTabelaAgendaAdmin() {
    const tbody = document.getElementById(
        "lista-agendamentos"
    );

    if (!tbody) {
        return;
    }

    const linhas = Array.from(
        tbody.querySelectorAll("tr")
    );

    for (const linha of linhas) {

        if (
            linha.dataset.acoesCompactadas === "1"
        ) {
            continue;
        }

        const container =
            linha.querySelector(
                ".acoes-agendamento"
            );

        if (!container) {
            continue;
        }

        const botoes = Array.from(
            container.querySelectorAll(
                ":scope > button"
            )
        );

        const wrappersWhatsapp =
            Array.from(
                container.querySelectorAll(
                    ":scope > .acoes-whatsapp-agendamento"
                )
            );

        if (
            !botoes.length
            && !wrappersWhatsapp.length
        ) {
            continue;
        }

        const principais = [];
        const secundarias = [];

        botoes.forEach((botao) => {
            const texto =
                normalizarTextoAcaoAgendaAdmin(
                    botao.textContent
                );

            if (
                texto === "confirmar"
                || texto === "concluir"
            ) {
                principais.push(botao);
            } else {
                secundarias.push(botao);
            }
        });


        const proximaLinha =
            linha.nextElementSibling;

        const possuiDetalhes =
            Boolean(
                proximaLinha
                && proximaLinha.querySelector(
                    ".linha-detalhes-agendamento"
                )
            );


        if (possuiDetalhes) {
            proximaLinha.hidden = true;
        }


        container.innerHTML = "";

        principais.forEach((botao) => {
            botao.classList.add(
                "acao-agenda-principal"
            );

            container.appendChild(botao);
        });


        const {
            detalhes,
            conteudo,
        } = criarMenuMaisAcoesAgendaAdmin();


        secundarias.forEach((botao) => {
            botao.classList.add(
                "acao-agenda-secundaria"
            );

            conteudo.appendChild(botao);
        });


        wrappersWhatsapp.forEach(
            (wrapper) => {

                const botoesWhatsapp =
                    Array.from(
                        wrapper.querySelectorAll(
                            "button"
                        )
                    );

                botoesWhatsapp.forEach(
                    (botao) => {

                        botao.classList.add(
                            "acao-agenda-secundaria"
                        );

                        conteudo.appendChild(
                            botao
                        );
                    }
                );
            }
        );


        if (possuiDetalhes) {
            const btnDetalhes =
                document.createElement(
                    "button"
                );

            btnDetalhes.type = "button";
            btnDetalhes.className =
                "acao-agenda-secundaria";

            btnDetalhes.textContent =
                "Detalhes";

            btnDetalhes.addEventListener(
                "click",
                () => {
                    alternarDetalhesLinhaAgendaAdmin(
                        btnDetalhes
                    );

                    detalhes.removeAttribute(
                        "open"
                    );
                }
            );

            conteudo.appendChild(
                btnDetalhes
            );
        }


        if (conteudo.children.length) {

            detalhes.addEventListener(
                "toggle",
                () => {
                    if (detalhes.open) {
                        fecharMenusAcoesAgendaAdmin(
                            detalhes
                        );
                    }
                }
            );

            container.appendChild(
                detalhes
            );
        }


        linha.dataset.acoesCompactadas =
            "1";
    }
}


function organizarAcoesAgendaVisualAdmin() {
    const container = document.getElementById(
        "agenda-visual-lista"
    );

    if (!container) {
        return;
    }

    const cards = container.querySelectorAll(
        ".agenda-evento-card.agendamento"
    );

    cards.forEach((card) => {

        if (
            card.dataset.acoesCompactadas === "1"
        ) {
            return;
        }

        const botoes = Array.from(
            card.querySelectorAll("button")
        );

        if (botoes.length <= 2) {
            card.dataset.acoesCompactadas = "1";
            return;
        }

        const principais = [];
        const secundarias = [];

        botoes.forEach((botao) => {
            const texto =
                normalizarTextoAcaoAgendaAdmin(
                    botao.textContent
                );

            if (
                texto === "confirmar"
                || texto === "concluir"
                || botao.classList.contains(
                    "acao-risco-confirmacao"
                )
            ) {
                principais.push(botao);
            } else {
                secundarias.push(botao);
            }
        });


        if (!secundarias.length) {
            card.dataset.acoesCompactadas = "1";
            return;
        }


        let containerOriginal =
            botoes[0]?.parentElement;

        if (
            !containerOriginal
            || containerOriginal === card
        ) {
            containerOriginal =
                document.createElement("div");

            containerOriginal.className =
                "agenda-evento-acoes";

            card.appendChild(
                containerOriginal
            );
        }


        containerOriginal.innerHTML = "";


        principais.forEach((botao) => {
            botao.classList.add(
                "acao-agenda-principal"
            );

            containerOriginal.appendChild(
                botao
            );
        });


        const {
            detalhes,
            conteudo,
        } = criarMenuMaisAcoesAgendaAdmin();


        secundarias.forEach((botao) => {
            botao.classList.add(
                "acao-agenda-secundaria"
            );

            conteudo.appendChild(botao);
        });


        detalhes.addEventListener(
            "toggle",
            () => {
                if (detalhes.open) {
                    fecharMenusAcoesAgendaAdmin(
                        detalhes
                    );
                }
            }
        );


        containerOriginal.appendChild(
            detalhes
        );


        card.dataset.acoesCompactadas =
            "1";
    });
}


function iniciarOrganizacaoAcoesAgendaAdmin() {
    const tabela = document.getElementById(
        "lista-agendamentos"
    );

    const visual = document.getElementById(
        "agenda-visual-lista"
    );


    if (tabela) {
        const observerTabela =
            new MutationObserver(() => {
                organizarAcoesTabelaAgendaAdmin();
            });

        observerTabela.observe(
            tabela,
            {
                childList: true,
                subtree: true,
            }
        );
    }


    if (visual) {
        const observerVisual =
            new MutationObserver(() => {
                organizarAcoesAgendaVisualAdmin();
            });

        observerVisual.observe(
            visual,
            {
                childList: true,
                subtree: true,
            }
        );
    }


    organizarAcoesTabelaAgendaAdmin();
    organizarAcoesAgendaVisualAdmin();


    document.addEventListener(
        "click",
        (event) => {

            if (
                !event.target.closest(
                    ".agenda-mais-acoes-admin"
                )
            ) {
                fecharMenusAcoesAgendaAdmin();
            }
        }
    );
}


window.organizarAcoesTabelaAgendaAdmin =
    organizarAcoesTabelaAgendaAdmin;

window.organizarAcoesAgendaVisualAdmin =
    organizarAcoesAgendaVisualAdmin;



let filtroFilaEsperaAdminAtual = "pendentes";


function cardFilaEsperaEhFinalizadoAdmin(card) {
    return (
        card.classList.contains("status-agendado")
        || card.classList.contains("status-cancelado")
        || card.classList.contains("status-expirado")
    );
}



function cardFilaEsperaEhArquivadoAdmin(card) {
    return card.classList.contains(
        "status-arquivado"
    );
}


function aplicarFiltroFilaEsperaAdmin(
    filtro = filtroFilaEsperaAdminAtual
) {
    filtroFilaEsperaAdminAtual = filtro;

    const container = document.getElementById(
        "lista-fila-espera-admin"
    );

    if (!container) {
        return;
    }

    const cards = container.querySelectorAll(
        ".fila-espera-card-admin"
    );

    cards.forEach((card) => {
        const finalizado =
            cardFilaEsperaEhFinalizadoAdmin(card);

        let mostrar = true;

        if (filtro === "pendentes") {
            mostrar = !finalizado;
        }

        const arquivado =
            cardFilaEsperaEhArquivadoAdmin(card);

        if (filtro === "pendentes") {
            mostrar =
                !finalizado
                && !arquivado;
        }

        if (filtro === "finalizados") {
            mostrar =
                finalizado
                && !arquivado;
        }

        if (filtro === "arquivados") {
            mostrar = arquivado;
        }

        if (filtro === "todos") {
            mostrar = true;
        }

        card.hidden = !mostrar;
    });


    document
        .querySelectorAll(
            "[data-fila-filtro-admin]"
        )
        .forEach((botao) => {
            const ativo =
                botao.dataset.filaFiltroAdmin
                === filtro;

            botao.classList.toggle(
                "ativo",
                ativo
            );

            botao.setAttribute(
                "aria-pressed",
                String(ativo)
            );
        });
}




function garantirBotaoExcluirFilaEsperaAdmin(card) {
    if (!card) {
        return;
    }


    if (!usuarioAdminPodeGerenciarFilaEspera()) {
        return;
    }

    if (
        !card.classList.contains(
            "status-arquivado"
        )
    ) {
        return;
    }

    if (
        card.querySelector(
            ".btn-excluir-fila-admin"
        )
    ) {
        return;
    }

    const acoes = card.querySelector(
        ".fila-espera-card-acoes"
    );

    if (!acoes) {
        return;
    }

    const itemId = Number(
        card.dataset.filaItemId || 0
    );

    if (!itemId) {
        return;
    }

    const botao =
        document.createElement(
            "button"
        );

    botao.type = "button";

    botao.className =
        "btn-excluir-fila-admin";

    botao.textContent =
        "Excluir definitivamente";

    botao.addEventListener(
        "click",
        () => {
            excluirItemFilaEsperaAdmin(
                itemId
            );
        }
    );

    acoes.appendChild(botao);
}


function garantirBotaoArquivarFilaEsperaAdmin(card) {
    if (!card) {
        return;
    }


    if (!usuarioAdminPodeGerenciarFilaEspera()) {
        return;
    }

    if (
        card.classList.contains(
            "status-arquivado"
        )
    ) {
        return;
    }

    if (
        card.querySelector(
            ".btn-arquivar-fila-admin"
        )
    ) {
        return;
    }

    const acoes = card.querySelector(
        ".fila-espera-card-acoes"
    );

    if (!acoes) {
        return;
    }

    const itemId = Number(
        card.dataset.filaItemId || 0
    );

    if (!itemId) {
        return;
    }

    const botao =
        document.createElement("button");

    botao.type = "button";

    botao.className =
        "btn-secundario btn-arquivar-fila-admin";

    botao.textContent =
        "Arquivar";

    botao.addEventListener(
        "click",
        () => {
            arquivarItemFilaEsperaAdmin(
                itemId
            );
        }
    );

    acoes.appendChild(botao);
}


function organizarDetalhesFilaEsperaAdmin() {
    const container = document.getElementById(
        "lista-fila-espera-admin"
    );

    if (!container) {
        return;
    }

    container
        .querySelectorAll(
            ".fila-espera-card-admin"
        )
        .forEach((card) => {

            garantirBotaoArquivarFilaEsperaAdmin(
                card
            );

            garantirBotaoExcluirFilaEsperaAdmin(
                card
            );

            if (
                card.dataset.detalhesOrganizados
                === "1"
            ) {
                return;
            }

            const blocoDetalhes =
                card.querySelector(
                    ".fila-espera-card-detalhes"
                );

            const observacao =
                card.querySelector(
                    ".fila-espera-observacao-admin"
                );

            const acoes =
                card.querySelector(
                    ".fila-espera-card-acoes"
                );


            if (!blocoDetalhes) {
                card.dataset.detalhesOrganizados =
                    "1";

                return;
            }


            const detalhes =
                document.createElement(
                    "details"
                );

            detalhes.className =
                "fila-espera-detalhes-retraiveis-admin";


            const resumo =
                document.createElement(
                    "summary"
                );

            resumo.textContent =
                "Ver detalhes";


            const conteudo =
                document.createElement(
                    "div"
                );

            conteudo.className =
                "fila-espera-detalhes-conteudo-admin";


            conteudo.appendChild(
                blocoDetalhes
            );


            if (observacao) {
                conteudo.appendChild(
                    observacao
                );
            }


            detalhes.appendChild(
                resumo
            );

            detalhes.appendChild(
                conteudo
            );


            if (acoes) {
                card.insertBefore(
                    detalhes,
                    acoes
                );
            } else {
                card.appendChild(
                    detalhes
                );
            }


            card.dataset.detalhesOrganizados =
                "1";
        });
}


function garantirFiltrosFilaEsperaAdmin() {
    const secao = document.getElementById(
        "secao-fila-espera"
    );

    if (!secao) {
        return false;
    }


    const resumo = secao.querySelector(
        ".fila-espera-admin-resumo"
    );

    if (
        resumo
        && !document.getElementById(
            "fila-espera-filtros-admin"
        )
    ) {
        const filtros =
            document.createElement("div");

        filtros.id =
            "fila-espera-filtros-admin";

        filtros.className =
            "fila-espera-filtros-admin";

        filtros.innerHTML = `
            <div>
                <span>Visualizar</span>
                <strong>
                    Priorize quem ainda precisa de atendimento
                </strong>
            </div>

            <div class="fila-espera-filtros-acoes-admin">
                <button
                    type="button"
                    data-fila-filtro-admin="pendentes"
                    class="ativo"
                    aria-pressed="true"
                >
                    Pendentes
                </button>

                <button
                    type="button"
                    data-fila-filtro-admin="finalizados"
                    aria-pressed="false"
                >
                    Finalizados
                </button>

                <button
                    type="button"
                    data-fila-filtro-admin="arquivados"
                    aria-pressed="false"
                >
                    Arquivados
                </button>

                <button
                    type="button"
                    data-fila-filtro-admin="todos"
                    aria-pressed="false"
                >
                    Todos
                </button>
            </div>
        `;


        resumo.insertAdjacentElement(
            "afterend",
            filtros
        );


        filtros.addEventListener(
            "click",
            (event) => {
                const botao =
                    event.target.closest(
                        "[data-fila-filtro-admin]"
                    );

                if (!botao) {
                    return;
                }

                aplicarFiltroFilaEsperaAdmin(
                    botao.dataset.filaFiltroAdmin
                );
            }
        );
    }


    const lista = document.getElementById(
        "lista-fila-espera-admin"
    );


    if (
        lista
        && lista.dataset.refinoObservado !== "1"
    ) {
        const observer =
            new MutationObserver(() => {
                organizarDetalhesFilaEsperaAdmin();

                aplicarFiltroFilaEsperaAdmin();
            });


        observer.observe(
            lista,
            {
                childList: true,
                subtree: true,
            }
        );


        lista.dataset.refinoObservado =
            "1";
    }


    organizarDetalhesFilaEsperaAdmin();

    aplicarFiltroFilaEsperaAdmin();

    return true;
}


function iniciarRefinoFilaEsperaAdmin() {
    let tentativas = 0;

    const timer = window.setInterval(
        () => {
            tentativas += 1;

            const pronto =
                garantirFiltrosFilaEsperaAdmin();

            if (
                pronto
                || tentativas >= 40
            ) {
                window.clearInterval(
                    timer
                );
            }
        },
        250
    );
}


window.aplicarFiltroFilaEsperaAdmin =
    aplicarFiltroFilaEsperaAdmin;


document.addEventListener("DOMContentLoaded", () => {
    iniciarRefinoFilaEsperaAdmin();
    iniciarAtualizacaoCooldownAgendaAdmin();
    iniciarOrganizacaoAcoesAgendaAdmin();
    configurarMenuLateralRetratilAdmin();
    iniciarNavegacaoConfiguracoesAdmin();
    iniciarObservacaoInsightDashboardAdmin();

    setTimeout(() => {
        exibirBannerFuncionalidadesAdmin();
    }, 700);
});



function garantirAlertaFilaEsperaDashboardAdmin() {
    let card = document.getElementById(
        "dashboard-fila-espera-alerta"
    );

    if (card) {
        return card;
    }

    const referencia = document.getElementById(
        "dashboard-insight-dia"
    );

    if (!referencia || !referencia.parentElement) {
        return null;
    }

    card = document.createElement("section");

    card.id = "dashboard-fila-espera-alerta";
    card.className =
        "dashboard-fila-espera-alerta";
    card.hidden = true;
    card.setAttribute("aria-hidden", "true");

    card.innerHTML = `
        <div class="dashboard-fila-espera-alerta-conteudo">
            <div>
                <span>Fila de espera</span>

                <strong id="dashboard-fila-espera-titulo">
                    Existem clientes aguardando
                </strong>

                <p id="dashboard-fila-espera-texto">
                    Verifique oportunidades para preencher horarios vagos.
                </p>
            </div>

            <div class="dashboard-fila-espera-alerta-acoes">
                <strong id="dashboard-fila-espera-quantidade">
                    0
                </strong>

                <button
                    type="button"
                    onclick="mostrarSecaoAdmin('secao-fila-espera')"
                >
                    Ver fila
                </button>
            </div>
        </div>
    `;

    referencia.insertAdjacentElement(
        "afterend",
        card
    );

    return card;
}


function atualizarAlertaFilaEsperaDashboardAdmin(
    itens = []
) {
    const card =
        garantirAlertaFilaEsperaDashboardAdmin();

    if (!card) {
        return;
    }

    if (
        typeof usuarioAdminPodeVerFilaEspera === "function"
        && !usuarioAdminPodeVerFilaEspera()
    ) {
        card.hidden = true;
        card.setAttribute("aria-hidden", "true");
        return;
    }

    const lista = Array.isArray(itens)
        ? itens
        : [];

    const aguardando = lista.filter(
        (item) =>
            String(item?.status || "")
                .trim()
                .toLowerCase() === "aguardando"
    ).length;

    const quantidade = document.getElementById(
        "dashboard-fila-espera-quantidade"
    );

    const titulo = document.getElementById(
        "dashboard-fila-espera-titulo"
    );

    const texto = document.getElementById(
        "dashboard-fila-espera-texto"
    );

    if (quantidade) {
        quantidade.textContent = String(aguardando);
    }

    if (aguardando <= 0) {
        card.hidden = true;
        card.setAttribute("aria-hidden", "true");
        return;
    }

    card.hidden = false;
    card.setAttribute("aria-hidden", "false");

    if (titulo) {
        titulo.textContent = (
            aguardando === 1
                ? "1 cliente aguardando oportunidade"
                : `${aguardando} clientes aguardando oportunidade`
        );
    }

    if (texto) {
        texto.textContent =
            "Confira a fila e aproveite horarios vagos para converter espera em agendamento.";
    }
}


window.atualizarAlertaFilaEsperaDashboardAdmin =
    atualizarAlertaFilaEsperaDashboardAdmin;


/* Fila de espera - Sprint 4.7B */
let filaEsperaAdminCache = [];

function usuarioAdminPodeVerFilaEspera() {
    if (usuarioAdminEhGestor && usuarioAdminEhGestor()) {
        return true;
    }

    if (usuarioAdminEhRecepcao && usuarioAdminEhRecepcao()) {
        return true;
    }

    return usuarioAdminTemPermissao
        && (
            usuarioAdminTemPermissao("ver_fila_espera")
            || usuarioAdminTemPermissao("gerenciar_fila_espera")
        );
}


function usuarioAdminPodeGerenciarFilaEspera() {
    if (
        usuarioAdminEhGestor
        && usuarioAdminEhGestor()
    ) {
        return true;
    }

    return Boolean(
        usuarioAdminTemPermissao
        && usuarioAdminTemPermissao(
            "gerenciar_fila_espera"
        )
    );
}


function traduzirStatusFilaEsperaAdmin(status) {
    const mapa = {
        aguardando: "Aguardando",
        chamado: "Chamado",
        agendado: "Agendado",
        cancelado: "Cancelado",
        expirado: "Expirado",
        arquivado: "Arquivado",
    };

    return mapa[String(status || "").toLowerCase()] || status || "Aguardando";
}


function formatarDataFilaEsperaAdmin(data) {
    if (!data) {
        return "-";
    }

    const partes = String(data).split("-");

    if (partes.length === 3) {
        return `${partes[2]}/${partes[1]}/${partes[0]}`;
    }

    return String(data);
}

function formatarPeriodoFilaEsperaAdmin(periodo) {
    const mapa = {
        manha: "Manha",
        tarde: "Tarde",
        noite: "Noite",
        qualquer: "Qualquer",
    };

    return mapa[String(periodo || "").toLowerCase()] || periodo || "Qualquer";
}

function criarEstruturaFilaEsperaAdmin() {
    if (document.getElementById("secao-fila-espera")) {
        return;
    }

    const podeVer = usuarioAdminPodeVerFilaEspera();

    const referenciaTab = document.querySelector(".admin-tab");
    const containerTabs = referenciaTab ? referenciaTab.parentElement : null;

    if (containerTabs) {
        const botao = document.createElement("button");
        botao.type = "button";
        botao.className = "admin-tab admin-nav-item";
        botao.dataset.secao = "secao-fila-espera";
        botao.setAttribute(
            "aria-controls",
            "secao-fila-espera"
        );
        botao.innerHTML = `
            <span class="admin-nav-icon">⏳</span>
            <span>Fila de espera</span>
        `;
        botao.onclick = () => {
            mostrarSecaoAdmin("secao-fila-espera");
            carregarFilaEsperaAdmin();
        };

        if (!podeVer) {
            botao.hidden = true;
            botao.style.display = "none";
        }

        containerTabs.appendChild(botao);
    }

    const referenciaSecao = document.querySelector(".admin-section, .secao-admin, section[id^='secao-']");
    const containerPrincipal = referenciaSecao ? referenciaSecao.parentElement : document.querySelector("main") || document.body;

    const secao = document.createElement("section");
    secao.id = "secao-fila-espera";
    secao.className = "secao-admin";

    if (!podeVer) {
        secao.hidden = true;
        secao.style.display = "none";
    }

    secao.innerHTML = `
        <div class="fila-espera-admin-header">
            <div>
                <span class="admin-kicker">Operacao</span>
                <h2>Fila de espera</h2>
                <p>
                    Acompanhe clientes interessados em horarios indisponiveis e organize retornos pelo atendimento.
                </p>
            </div>

            <button
                type="button"
                class="btn-secundario"
                onclick="carregarFilaEsperaAdmin()"
            >
                Atualizar fila
            </button>
        </div>

        <div class="fila-espera-admin-resumo">
            <article>
                <small>Aguardando</small>
                <strong id="fila-espera-total-aguardando">0</strong>
            </article>
            <article>
                <small>Chamados</small>
                <strong id="fila-espera-total-chamado">0</strong>
            </article>
            <article>
                <small>Finalizados</small>
                <strong id="fila-espera-total-finalizados">0</strong>
            </article>
        </div>

        <div id="lista-fila-espera-admin" class="lista-fila-espera-admin">
            Carregando fila de espera...
        </div>
    `;

    containerPrincipal.appendChild(secao);
}


function atualizarTextoFilaEsperaAdmin(id, valor) {
    const elemento = document.getElementById(id);

    if (elemento) {
        elemento.textContent = valor;
    }
}

function atualizarResumoFilaEsperaAdmin(itens) {
    const aguardando = itens.filter((item) => item.status === "aguardando").length;
    const chamado = itens.filter((item) => item.status === "chamado").length;
    const finalizados = itens.filter((item) => {
        return ["agendado", "cancelado", "expirado"].includes(item.status);
    }).length;

    atualizarTextoFilaEsperaAdmin("fila-espera-total-aguardando", aguardando);
    atualizarTextoFilaEsperaAdmin("fila-espera-total-chamado", chamado);
    atualizarTextoFilaEsperaAdmin("fila-espera-total-finalizados", finalizados);
}

function renderizarFilaEsperaAdmin(itens) {
    const container = document.getElementById("lista-fila-espera-admin");

    if (!container) {
        return;
    }

    const lista = Array.isArray(itens) ? itens : [];

    atualizarResumoFilaEsperaAdmin(lista);
    atualizarAlertaFilaEsperaDashboardAdmin(lista);

    if (!lista.length) {
        container.innerHTML = `
            <div class="estado-vazio-admin">
                Nenhum cliente na fila de espera.
            </div>
        `;
        return;
    }

    const podeGerenciar =
        usuarioAdminPodeGerenciarFilaEspera();

    container.innerHTML = lista.map((item) => {
        const status = String(item.status || "aguardando").toLowerCase();
        const acoesDesabilitadas = [
            "agendado",
            "cancelado",
            "expirado",
            "arquivado",
        ].includes(status);

        return `
            <article
                class="fila-espera-card-admin status-${status}"
                data-fila-item-id="${item.id}"
            >
                <div class="fila-espera-card-topo">
                    <div>
                        <h3>${item.cliente_nome || "Cliente sem nome"}</h3>
                        <p>${item.telefone_cliente || "Telefone nao informado"}</p>
                    </div>

                    <span class="badge-fila-espera-admin">${traduzirStatusFilaEsperaAdmin(status)}</span>
                </div>

                <div class="fila-espera-card-detalhes">
                    <span><strong>Servico:</strong> ${item.servico || "Nao informado"}</span>
                    <span><strong>Profissional:</strong> ${item.profissional_preferido || "Sem preferencia"}</span>
                    <span><strong>Data:</strong> ${formatarDataFilaEsperaAdmin(item.data_desejada)}</span>
                    <span><strong>Periodo:</strong> ${formatarPeriodoFilaEsperaAdmin(item.periodo_preferido)}</span>
                </div>

                ${item.observacao ? `<p class="fila-espera-observacao-admin">${item.observacao}</p>` : ""}

                ${podeGerenciar ? `
                <div class="fila-espera-card-acoes">
                    ${
                        !acoesDesabilitadas
                            ? `
                    <button
                        type="button"
                        class="btn-primario"
                        onclick="abrirConversaoFilaEsperaAdmin(${item.id})"
                    >
                        Criar agendamento
                    </button>
                    `
                            : ""
                    }

                    <button
                        type="button"
                        class="btn-secundario"
                        onclick="atualizarStatusFilaEsperaAdmin(${item.id}, 'chamado')"
                        ${acoesDesabilitadas ? "disabled" : ""}
                    >
                        Chamar
                    </button>

                    <button
                        type="button"
                        class="btn-secundario"
                        onclick="atualizarStatusFilaEsperaAdmin(${item.id}, 'cancelado')"
                        ${acoesDesabilitadas ? "disabled" : ""}
                    >
                        Cancelar
                    </button>

                    <button
                        type="button"
                        class="btn-secundario"
                        onclick="atualizarStatusFilaEsperaAdmin(${item.id}, 'expirado')"
                        ${acoesDesabilitadas ? "disabled" : ""}
                    >
                        Expirar
                    </button>
                </div>
                ` : ""}

            </article>
        `;
    }).join("");
}

async function carregarFilaEsperaAdmin() {
    if (!usuarioAdminPodeVerFilaEspera()) {
        return;
    }

    const container = document.getElementById("lista-fila-espera-admin");

    if (container) {
        container.innerHTML = "Carregando fila de espera...";
    }

    try {
        const resposta = await apiRequest(`/api/${tenantSlugLogado}/admin/fila-espera`, {
            auth: true,
        });

        filaEsperaAdminCache = resposta?.fila_espera || [];
        renderizarFilaEsperaAdmin(filaEsperaAdminCache);

        if (
            typeof atualizarPainelRevenueRecoveryAdmin
            === "function"
        ) {
            atualizarPainelRevenueRecoveryAdmin();
        }
    } catch (erro) {
        console.error("Erro ao carregar fila de espera:", erro);

        if (container) {
            container.innerHTML = `
                <div class="estado-vazio-admin">
                    Nao foi possivel carregar a fila de espera.
                </div>
            `;
        }
    }
}



async function excluirItemFilaEsperaAdmin(itemId) {
    if (!usuarioAdminPodeGerenciarFilaEspera()) {
        alert(
            "Seu perfil nao tem permissao para gerenciar a fila de espera."
        );

        return;
    }

    const confirmacao = window.prompt(
        "Esta exclusao e permanente.\n\n"
        + "Digite EXCLUIR para confirmar."
    );

    if (
        String(confirmacao || "")
            .trim()
            .toUpperCase()
        !== "EXCLUIR"
    ) {
        return;
    }

    try {
        await apiRequest(
            `/api/${tenantSlugLogado}/admin/fila-espera/${itemId}`,
            {
                method: "DELETE",
                auth: true,
            }
        );

        await carregarFilaEsperaAdmin();

    } catch (erro) {
        console.error(
            "Erro ao excluir item da fila de espera:",
            erro
        );

        alert(
            erro.message
            || "Nao foi possivel excluir o item da fila de espera."
        );
    }
}


window.excluirItemFilaEsperaAdmin =
    excluirItemFilaEsperaAdmin;


async function arquivarItemFilaEsperaAdmin(itemId) {
    if (!usuarioAdminPodeGerenciarFilaEspera()) {
        alert(
            "Seu perfil nao tem permissao para gerenciar a fila de espera."
        );
        return;
    }

    const confirmou = window.confirm(
        "Arquivar este item da fila de espera?"
    );

    if (!confirmou) {
        return;
    }

    await atualizarStatusFilaEsperaAdmin(
        itemId,
        "arquivado"
    );
}


window.arquivarItemFilaEsperaAdmin =
    arquivarItemFilaEsperaAdmin;


async function atualizarStatusFilaEsperaAdmin(itemId, status) {
    if (!usuarioAdminPodeGerenciarFilaEspera()) {
        alert("Seu perfil nao tem permissao para gerenciar a fila de espera.");
        return;
    }

    try {
        await apiRequest(`/api/${tenantSlugLogado}/admin/fila-espera/${itemId}/status`, {
            method: "PUT",
            auth: true,
            body: { status },
        });

        await carregarFilaEsperaAdmin();
    } catch (erro) {
        console.error("Erro ao atualizar status da fila de espera:", erro);
        alert(erro.message || "Nao foi possivel atualizar o status da fila de espera.");
    }
}

function iniciarFilaEsperaAdminQuandoDisponivel() {
    let tentativas = 0;

    const timer = setInterval(() => {
        tentativas += 1;

        if (typeof tenantSlugLogado !== "undefined" && tenantSlugLogado) {
            criarEstruturaFilaEsperaAdmin();

            if (usuarioAdminPodeVerFilaEspera()) {
                carregarFilaEsperaAdmin();
            }

            clearInterval(timer);
            return;
        }

        if (tentativas >= 20) {
            clearInterval(timer);
        }
    }, 300);
}


let itemFilaConversaoAdmin = null;


function fecharConversaoFilaEsperaAdmin() {
    const modal = document.getElementById("modal-conversao-fila-admin");

    if (modal) {
        modal.remove();
    }

    itemFilaConversaoAdmin = null;
}


async function carregarHorariosConversaoFilaAdmin() {
    const selectHorario = document.getElementById("fila-conversao-horario");
    const campoData = document.getElementById("fila-conversao-data");
    const selectProfissional = document.getElementById("fila-conversao-profissional");

    if (!selectHorario || !campoData || !selectProfissional || !itemFilaConversaoAdmin) {
        return;
    }

    const data = campoData.value;
    const profissional = selectProfissional.value;

    selectHorario.innerHTML = `
        <option value="">Carregando horarios...</option>
    `;

    if (!data || !profissional) {
        selectHorario.innerHTML = `
            <option value="">Selecione data e profissional</option>
        `;
        return;
    }

    try {
        const servicosResposta = await apiRequest(
            `/api/${tenantSlugLogado}/servicos`,
            {
                method: "GET",
                auth: true,
            }
        );

        const servicos = Array.isArray(servicosResposta)
            ? servicosResposta
            : servicosResposta?.servicos || [];

        const servico = servicos.find(
            (item) =>
                String(item.nome || "").trim().toLowerCase()
                === String(itemFilaConversaoAdmin.servico || "").trim().toLowerCase()
        );

        if (!servico) {
            throw new Error("Servico da fila nao encontrado no catalogo.");
        }

        const duracao = Number(servico.duracao || 0);

        if (!duracao) {
            throw new Error("Duracao do servico nao informada.");
        }

        const resposta = await apiRequest(
            `/api/${tenantSlugLogado}/horarios/${encodeURIComponent(data)}/${duracao}/${encodeURIComponent(profissional)}`
        );

        const horarios = resposta?.horarios_disponiveis || [];

        if (!horarios.length) {
            selectHorario.innerHTML = `
                <option value="">Nenhum horario disponivel</option>
            `;
            return;
        }

        selectHorario.innerHTML = `
            <option value="">Selecione um horario</option>
            ${horarios
                .map(
                    (horario) =>
                        `<option value="${horario}">${horario}</option>`
                )
                .join("")}
        `;
    } catch (erro) {
        selectHorario.innerHTML = `
            <option value="">Erro ao carregar horarios</option>
        `;

        exibirMensagemAdmin(
            erro?.message || "Nao foi possivel carregar os horarios."
        );
    }
}


async function abrirConversaoFilaEsperaAdmin(itemId) {
    try {
        const resposta = await apiRequest(
            `/api/${tenantSlugLogado}/admin/fila-espera`,
            {
                auth: true,
            }
        );

        const lista = Array.isArray(resposta?.fila_espera)
            ? resposta.fila_espera
            : [];

        const item = lista.find(
            (registro) => Number(registro.id) === Number(itemId)
        );

        if (!item) {
            exibirMensagemAdmin("Item da fila nao encontrado.");
            return;
        }

        itemFilaConversaoAdmin = item;

        fecharConversaoFilaEsperaAdmin();
        itemFilaConversaoAdmin = item;

        const modal = document.createElement("div");

        modal.id = "modal-conversao-fila-admin";
        modal.className = "modal-conversao-fila-admin";

        modal.innerHTML = `
            <div class="modal-conversao-fila-conteudo">
                <div class="modal-conversao-fila-topo">
                    <div>
                        <span class="admin-kicker">Fila de espera</span>
                        <h3>Criar agendamento</h3>
                    </div>

                    <button
                        type="button"
                        class="btn-secundario"
                        onclick="fecharConversaoFilaEsperaAdmin()"
                    >
                        Fechar
                    </button>
                </div>

                <div class="modal-conversao-fila-resumo">
                    <p><strong>Cliente:</strong> ${item.cliente_nome || "-"}</p>
                    <p><strong>Telefone:</strong> ${item.telefone_cliente || "-"}</p>
                    <p><strong>Servico:</strong> ${item.servico || "-"}</p>
                </div>

                <form
                    id="form-conversao-fila-admin"
                    onsubmit="confirmarConversaoFilaEsperaAdmin(event)"
                >
                    <label>
                        Data
                        <input
                            id="fila-conversao-data"
                            type="date"
                            value="${item.data_desejada || ""}"
                            required
                        >
                    </label>

                    <label>
                        Profissional
                        <select
                            id="fila-conversao-profissional"
                            required
                        >
                            <option value="">Carregando...</option>
                        </select>
                    </label>

                    <label>
                        Horario
                        <select
                            id="fila-conversao-horario"
                            required
                        >
                            <option value="">Selecione data e profissional</option>
                        </select>
                    </label>

                    <div class="modal-conversao-fila-acoes">
                        <button
                            type="button"
                            class="btn-secundario"
                            onclick="fecharConversaoFilaEsperaAdmin()"
                        >
                            Cancelar
                        </button>

                        <button
                            type="submit"
                            class="btn-primario"
                        >
                            Confirmar agendamento
                        </button>
                    </div>
                </form>
            </div>
        `;

        document.body.appendChild(modal);

        const respostaProfissionais = await apiRequest(
            `/api/${tenantSlugLogado}/profissionais`,
            {
                auth: true,
            }
        );

        const profissionais = Array.isArray(respostaProfissionais)
            ? respostaProfissionais
            : respostaProfissionais?.profissionais || [];

        const selectProfissional = document.getElementById(
            "fila-conversao-profissional"
        );

        selectProfissional.innerHTML = `
            <option value="">Selecione um profissional</option>
            ${profissionais
                .map((profissional) => {
                    const nome =
                        profissional.nome
                        || profissional.nome_profissional
                        || "";

                    return `<option value="${nome}">${nome}</option>`;
                })
                .join("")}
        `;

        if (item.profissional_preferido) {
            selectProfissional.value = item.profissional_preferido;
        }

        document
            .getElementById("fila-conversao-data")
            ?.addEventListener(
                "change",
                carregarHorariosConversaoFilaAdmin
            );

        selectProfissional.addEventListener(
            "change",
            carregarHorariosConversaoFilaAdmin
        );

        await carregarHorariosConversaoFilaAdmin();
    } catch (erro) {
        tratarErro(erro);
    }
}


async function confirmarConversaoFilaEsperaAdmin(event) {
    event.preventDefault();

    if (!itemFilaConversaoAdmin) {
        exibirMensagemAdmin("Item da fila nao selecionado.");
        return;
    }

    const data =
        document.getElementById("fila-conversao-data")?.value || "";

    const profissional =
        document.getElementById("fila-conversao-profissional")?.value || "";

    const horario =
        document.getElementById("fila-conversao-horario")?.value || "";

    if (!data || !profissional || !horario) {
        exibirMensagemAdmin(
            "Selecione data, profissional e horario."
        );
        return;
    }

    try {
        const resposta = await apiRequest(
            `/api/${tenantSlugLogado}/admin/fila-espera/${itemFilaConversaoAdmin.id}/agendar`,
            {
                method: "POST",
                auth: true,
                body: {
                    data,
                    profissional,
                    horario,
                },
            }
        );

        fecharConversaoFilaEsperaAdmin();

        exibirMensagemAdmin(
            resposta?.mensagem
            || "Agendamento criado com sucesso."
        );

        await carregarFilaEsperaAdmin();

        if (typeof carregarAgendamentos === "function") {
            await carregarAgendamentos();
        }

        if (typeof carregarAgendaVisualDia === "function") {
            await carregarAgendaVisualDia({
                forcar: true,
            });
        }
    } catch (erro) {
        tratarErro(erro);
    }
}


window.abrirConversaoFilaEsperaAdmin =
    abrirConversaoFilaEsperaAdmin;

window.fecharConversaoFilaEsperaAdmin =
    fecharConversaoFilaEsperaAdmin;

window.confirmarConversaoFilaEsperaAdmin =
    confirmarConversaoFilaEsperaAdmin;

window.carregarHorariosConversaoFilaAdmin =
    carregarHorariosConversaoFilaAdmin;


window.carregarFilaEsperaAdmin = carregarFilaEsperaAdmin;
window.atualizarStatusFilaEsperaAdmin = atualizarStatusFilaEsperaAdmin;
window.criarEstruturaFilaEsperaAdmin = criarEstruturaFilaEsperaAdmin;

iniciarFilaEsperaAdminQuandoDisponivel();

window.alternarVisibilidadeSenhaLogin = alternarVisibilidadeSenhaLogin;


/* ==========================================================
   MEU_FINANCEIRO_PRESTADOR_V1
   Extrato financeiro real do profissional autenticado
   ========================================================== */

function escaparHtmlMeuFinanceiroAdmin(valor) {
    return String(valor ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}


function formatarDataMeuFinanceiroAdmin(valor) {
    if (!valor) {
        return "-";
    }

    const data = new Date(valor);

    if (Number.isNaN(data.getTime())) {
        return String(valor);
    }

    return data.toLocaleDateString("pt-BR");
}


async function buscarMeuFinanceiroPrestadorAdmin() {
    return apiRequest(
        `/api/${tenantSlugLogado}/meu-financeiro`,
        {
            auth: true,
        }
    );
}


function removerMeuFinanceiroPrestadorAdmin() {
    const card = document.getElementById(
        "meu-financeiro-prestador-admin"
    );

    if (card) {
        card.remove();
    }
}


async function renderizarMeuFinanceiroPrestadorAdmin() {
    if (
        !usuarioAdminEhPrestador()
        || !usuarioAdminPodeVerFinanceiroProprio()
    ) {
        removerMeuFinanceiroPrestadorAdmin();
        return;
    }

    const resumoPrestador = document.getElementById(
        "resumo-producao-prestador-admin"
    );

    const secaoDashboard = document.getElementById(
        "secao-dashboard"
    );

    if (!secaoDashboard) {
        return;
    }

    let card = document.getElementById(
        "meu-financeiro-prestador-admin"
    );

    if (!card) {
        card = document.createElement("section");
        card.id = "meu-financeiro-prestador-admin";
        card.className = "financeiro-resumo-card";

        if (
            resumoPrestador
            && resumoPrestador.parentElement
        ) {
            resumoPrestador.insertAdjacentElement(
                "afterend",
                card
            );
        } else {
            secaoDashboard.prepend(card);
        }
    }

    card.innerHTML = `
        <div class="financeiro-resumo-topo">
            <div>
                <span>Meu financeiro</span>
                <h3>Carregando extrato...</h3>
                <p>
                    Consultando suas comissões e repasses.
                </p>
            </div>
        </div>
    `;

    try {
        const dados =
            await buscarMeuFinanceiroPrestadorAdmin();

        const pendentes = Array.isArray(
            dados?.comissoes_pendentes
        )
            ? dados.comissoes_pendentes
            : [];

        const repasses = Array.isArray(
            dados?.repasses
        )
            ? dados.repasses
            : [];

        const ultimoRepasse =
            dados?.ultimo_repasse || null;

        const pendentesHtml = pendentes
            .slice(0, 5)
            .map((item) => `
                <li>
                    <strong>
                        ${escaparHtmlMeuFinanceiroAdmin(
                            item?.servico
                            || "Serviço"
                        )}
                    </strong>

                    <span>
                        Comissão:
                        ${formatarMoeda(
                            Number(
                                item?.valor_comissao
                                || 0
                            )
                        )}
                        · Atendimento:
                        ${formatarMoeda(
                            Number(
                                item?.valor_atendimento
                                || 0
                            )
                        )}
                    </span>
                </li>
            `)
            .join("");

        const repassesHtml = repasses
            .slice(0, 5)
            .map((repasse) => {
                const inicio =
                    repasse?.periodo_inicio || "";

                const fim =
                    repasse?.periodo_fim || "";

                let periodo = "-";

                if (inicio && fim) {
                    periodo =
                        `${inicio} a ${fim}`;
                } else if (inicio) {
                    periodo = inicio;
                }

                return `
                    <li>
                        <strong>
                            ${formatarMoeda(
                                Number(
                                    repasse?.valor || 0
                                )
                            )}
                        </strong>

                        <span>
                            Pago em
                            ${formatarDataMeuFinanceiroAdmin(
                                repasse?.pago_em
                            )}
                            ·
                            ${Number(
                                repasse
                                    ?.quantidade_comissoes
                                || 0
                            )}
                            atendimento(s)
                            · Período ${escaparHtmlMeuFinanceiroAdmin(
                                periodo
                            )}
                        </span>
                    </li>
                `;
            })
            .join("");

        let ultimoRepasseHtml = `
            <span>Nenhum repasse registrado.</span>
        `;

        if (ultimoRepasse) {
            ultimoRepasseHtml = `
                <strong>
                    ${formatarMoeda(
                        Number(
                            ultimoRepasse?.valor || 0
                        )
                    )}
                </strong>

                <span>
                    ${formatarDataMeuFinanceiroAdmin(
                        ultimoRepasse?.pago_em
                    )}
                </span>
            `;
        }

        card.innerHTML = `
            <div class="financeiro-resumo-topo">
                <div>
                    <span>Meu financeiro</span>
                    <h3>
                        Extrato de
                        ${escaparHtmlMeuFinanceiroAdmin(
                            dados?.profissional
                            || "profissional"
                        )}
                    </h3>
                    <p>
                        Valores calculados a partir das
                        comissões registradas nos
                        atendimentos concluídos.
                    </p>
                </div>
            </div>

            <div class="financeiro-resumo-grid">
                <div>
                    <span>Produção registrada</span>
                    <strong>
                        ${formatarMoeda(
                            Number(
                                dados?.producao_total
                                || 0
                            )
                        )}
                    </strong>
                </div>

                <div>
                    <span>Comissão acumulada</span>
                    <strong>
                        ${formatarMoeda(
                            Number(
                                dados?.comissao_total
                                || 0
                            )
                        )}
                    </strong>
                </div>

                <div>
                    <span>A receber</span>
                    <strong>
                        ${formatarMoeda(
                            Number(
                                dados?.comissao_pendente
                                || 0
                            )
                        )}
                    </strong>
                </div>

                <div>
                    <span>Já recebido</span>
                    <strong>
                        ${formatarMoeda(
                            Number(
                                dados?.total_recebido
                                || 0
                            )
                        )}
                    </strong>
                </div>

                <div>
                    <span>Atendimentos financeiros</span>
                    <strong>
                        ${Number(
                            dados?.quantidade_atendimentos
                            || 0
                        )}
                    </strong>
                </div>

                <div>
                    <span>Último repasse</span>
                    ${ultimoRepasseHtml}
                </div>
            </div>

            <div class="financeiro-resumo-detalhes">
                <h4>Comissões a receber</h4>

                <ul>
                    ${
                        pendentesHtml
                        || "<li>Nenhuma comissão pendente.</li>"
                    }
                </ul>
            </div>

            <div class="financeiro-resumo-detalhes">
                <h4>Histórico de repasses</h4>

                <ul>
                    ${
                        repassesHtml
                        || "<li>Nenhum repasse registrado ainda.</li>"
                    }
                </ul>
            </div>
        `;
    }
    catch (erro) {
        console.error(
            "Erro ao carregar Meu Financeiro:",
            erro
        );

        card.innerHTML = `
            <div class="financeiro-resumo-topo">
                <div>
                    <span>Meu financeiro</span>
                    <h3>Extrato indisponível</h3>
                    <p>
                        Não foi possível carregar seus
                        dados financeiros agora.
                    </p>
                </div>
            </div>
        `;
    }
}


/*
  Mantém o resumo atual do prestador e acrescenta,
  logo abaixo, o extrato financeiro real.
*/
const renderizarResumoProducaoPrestadorAdminOriginal =
    renderizarResumoProducaoPrestadorAdmin;

renderizarResumoProducaoPrestadorAdmin =
    async function (...args) {
        await (
            renderizarResumoProducaoPrestadorAdminOriginal(
                ...args
            )
        );

        await renderizarMeuFinanceiroPrestadorAdmin();
    };

/* ==========================================================
   PAINEL_OPERACIONAL_PERSONALIZADO_V1
   Personaliza textos e indicadores conforme o perfil logado.
   ========================================================== */

function obterNomeUsuarioPainelAdmin() {
    return String(
        contextoUsuarioAdmin?.usuario?.nome
        || contextoUsuarioAdmin?.usuario?.profissional_nome
        || ""
    ).trim();
}


function obterElementosPorTextoAdmin(
    seletor,
    texto
) {
    const esperado = String(texto || "")
        .trim()
        .toLowerCase();

    return Array.from(
        document.querySelectorAll(seletor)
    ).filter((elemento) =>
        String(elemento.textContent || "")
            .trim()
            .toLowerCase()
            === esperado
    );
}


function substituirTextoExatoAdmin(
    seletor,
    atual,
    novo
) {
    obterElementosPorTextoAdmin(
        seletor,
        atual
    ).forEach((elemento) => {
        elemento.textContent = novo;
    });
}


function removerAReceberEstimadoPrestadorAdmin() {
    if (!usuarioAdminEhPrestador()) {
        return;
    }

    const card = document.getElementById(
        "resumo-producao-prestador-admin"
    );

    if (!card) {
        return;
    }

    const spans = Array.from(
        card.querySelectorAll("span")
    );

    const rotulo = spans.find((span) =>
        String(span.textContent || "")
            .trim()
            .toLowerCase()
            === "a receber estimado"
    );

    if (!rotulo) {
        return;
    }

    const bloco = rotulo.closest(
        ".financeiro-resumo-grid > div"
    );

    if (bloco) {
        bloco.remove();
    }
}


function personalizarCabecalhoPainelAdmin() {
    const nome = obterNomeUsuarioPainelAdmin();

    const h1s = Array.from(
        document.querySelectorAll("h1")
    );

    const tituloPrincipal = h1s.find((h1) =>
        String(h1.textContent || "")
            .trim()
            .toLowerCase()
            === "painel da empresa"
    );

    if (usuarioAdminEhPrestador()) {

        if (tituloPrincipal) {
            tituloPrincipal.textContent = nome
                ? `Meu Painel — ${nome}`
                : "Meu Painel";
        }

        substituirTextoExatoAdmin(
            "h2, h3, h4, span",
            "Operação do dia",
            "Meu dia"
        );

        substituirTextoExatoAdmin(
            "span",
            "Receita prevista hoje",
            "Produção prevista hoje"
        );

        substituirTextoExatoAdmin(
            "h2, h3, h4",
            "Resumo do prestador",
            "Minha produção"
        );

        substituirTextoExatoAdmin(
            "h2, h3, h4",
            "Resumo do período",
            "Meu desempenho no período"
        );

        removerAReceberEstimadoPrestadorAdmin();

        document.title =
            "Meu Painel | BitsAgenda OS";

        return;
    }


    if (
        typeof usuarioAdminEhRecepcao === "function"
        && usuarioAdminEhRecepcao()
    ) {

        if (tituloPrincipal) {
            tituloPrincipal.textContent =
                "Painel de Atendimento";
        }

        substituirTextoExatoAdmin(
            "h2, h3, h4, span",
            "Operação do dia",
            "Operação do dia"
        );

        document.title =
            "Painel de Atendimento | BitsAgenda OS";

        return;
    }


    if (tituloPrincipal) {
        tituloPrincipal.textContent =
            "Painel da Empresa";
    }

    document.title =
        "Painel da Empresa | BitsAgenda OS";
}


function personalizarTextosFinanceirosPrestadorAdmin() {
    if (!usuarioAdminEhPrestador()) {
        return;
    }

    substituirTextoExatoAdmin(
        "span",
        "Receita prevista",
        "Produção prevista"
    );

    substituirTextoExatoAdmin(
        "span",
        "Receita realizada",
        "Produção realizada"
    );

    substituirTextoExatoAdmin(
        "span",
        "Receita prevista hoje",
        "Produção prevista hoje"
    );
}


function aplicarPersonalizacaoPainelOperacionalAdmin() {
    personalizarCabecalhoPainelAdmin();
    personalizarTextosFinanceirosPrestadorAdmin();
    removerAReceberEstimadoPrestadorAdmin();
}


/*
  Atualiza a personalização sempre que o sistema já tiver
  carregado/atualizado o indicador de perfil.
*/
if (
    typeof atualizarIndicadorPerfilAdmin === "function"
) {
    const atualizarIndicadorPerfilAdminOriginal =
        atualizarIndicadorPerfilAdmin;

    atualizarIndicadorPerfilAdmin =
        function (...args) {

            const resultado =
                atualizarIndicadorPerfilAdminOriginal(
                    ...args
                );

            aplicarPersonalizacaoPainelOperacionalAdmin();

            return resultado;
        };
}


/*
  O resumo do prestador é renderizado dinamicamente.
  Após cada render, removemos a estimativa antiga e
  reaplicamos os rótulos pessoais.
*/
if (
    typeof renderizarResumoProducaoPrestadorAdmin
    === "function"
) {
    const renderizarResumoProducaoPerfilOriginal =
        renderizarResumoProducaoPrestadorAdmin;

    renderizarResumoProducaoPrestadorAdmin =
        async function (...args) {

            const resultado =
                await renderizarResumoProducaoPerfilOriginal(
                    ...args
                );

            aplicarPersonalizacaoPainelOperacionalAdmin();

            return resultado;
        };
}


document.addEventListener(
    "DOMContentLoaded",
    () => {
        window.setTimeout(
            aplicarPersonalizacaoPainelOperacionalAdmin,
            150
        );
    }
);

/* ==========================================================
   CABECALHO_PRESTADOR_FINAL_V1
   Ajuste final do titulo e subtitulo do painel operacional.
   ========================================================== */

function encontrarElementoPorTextoAdmin(texto) {
    const esperado = String(texto || "")
        .trim()
        .toLowerCase();

    return Array.from(
        document.querySelectorAll(
            "h1, h2, h3, strong, span, div, p"
        )
    ).find((elemento) =>
        String(elemento.textContent || "")
            .trim()
            .toLowerCase()
            === esperado
    );
}


function aplicarCabecalhoPrestadorFinalAdmin() {
    if (!usuarioAdminEhPrestador()) {
        return;
    }

    const nome = obterNomeUsuarioPainelAdmin();

    const titulo =
        encontrarElementoPorTextoAdmin(
            "Painel da Empresa"
        );

    if (titulo) {
        titulo.textContent = nome
            ? `Meu Painel — ${nome}`
            : "Meu Painel";
    }

    const subtitulo =
        encontrarElementoPorTextoAdmin(
            "Gerencie marca, agenda, serviços, profissionais e comunicação."
        );

    if (subtitulo) {
        subtitulo.textContent =
            "Acompanhe sua agenda, produção e financeiro.";
    }
}


/*
  Aplicamos depois do carregamento do contexto do usuário
  e também em pequeno atraso para cobrir renderizações tardias.
*/
document.addEventListener(
    "DOMContentLoaded",
    () => {
        window.setTimeout(
            aplicarCabecalhoPrestadorFinalAdmin,
            250
        );
    }
);


const aplicarPersonalizacaoPainelOperacionalAdminOriginalFinal =
    aplicarPersonalizacaoPainelOperacionalAdmin;

aplicarPersonalizacaoPainelOperacionalAdmin =
    function (...args) {

        const resultado =
            aplicarPersonalizacaoPainelOperacionalAdminOriginalFinal(
                ...args
            );

        aplicarCabecalhoPrestadorFinalAdmin();

        return resultado;
    };

/* ==========================================================
   CABECALHO_OPERACIONAL_ESTRUTURAL_V1

   O H1 possui spans internos de tenant e perfil.
   Por isso alteramos somente o primeiro TextNode,
   preservando os elementos filhos.
   ========================================================== */

function definirTextoPrincipalTopbarAdmin(texto) {
    const titulo = document.querySelector(
        ".topbar h1"
    );

    if (!titulo) {
        return;
    }

    const noTexto = Array.from(
        titulo.childNodes
    ).find((node) =>
        node.nodeType === Node.TEXT_NODE
        && String(node.textContent || "").trim()
    );

    if (noTexto) {
        noTexto.textContent =
            `\n                    ${texto}\n                    `;
        return;
    }

    titulo.insertBefore(
        document.createTextNode(
            `\n                    ${texto}\n                    `
        ),
        titulo.firstChild
    );
}


function definirSubtituloTopbarAdmin(texto) {
    const subtitulo = document.querySelector(
        ".topbar .subtitulo"
    );

    if (subtitulo) {
        subtitulo.textContent = texto;
    }
}


function definirTextoSidebarPerfilAdmin(texto) {
    const elemento = document.querySelector(
        ".admin-sidebar-brand div span"
    );

    if (elemento) {
        elemento.textContent = texto;
    }
}


function aplicarCabecalhoOperacionalEstruturalAdmin() {
    const nome = String(
        contextoUsuarioAdmin?.usuario?.nome
        || contextoUsuarioAdmin?.usuario?.profissional_nome
        || ""
    ).trim();

    if (usuarioAdminEhPrestador()) {

        definirTextoPrincipalTopbarAdmin(
            nome
                ? `Meu Painel — ${nome}`
                : "Meu Painel"
        );

        definirSubtituloTopbarAdmin(
            "Acompanhe sua agenda, produção e financeiro."
        );

        definirTextoSidebarPerfilAdmin(
            "Meu painel"
        );

        document.title =
            "Meu Painel | BitsAgenda OS";

        return;
    }


    if (
        typeof usuarioAdminEhRecepcao === "function"
        && usuarioAdminEhRecepcao()
    ) {

        definirTextoPrincipalTopbarAdmin(
            "Painel de Atendimento"
        );

        definirSubtituloTopbarAdmin(
            "Organize agenda, clientes e operação do dia."
        );

        definirTextoSidebarPerfilAdmin(
            "Painel de atendimento"
        );

        document.title =
            "Painel de Atendimento | BitsAgenda OS";

        return;
    }


    definirTextoPrincipalTopbarAdmin(
        "Painel da Empresa"
    );

    definirSubtituloTopbarAdmin(
        "Gerencie marca, agenda, serviços, profissionais e comunicação."
    );

    definirTextoSidebarPerfilAdmin(
        "Painel da empresa"
    );

    document.title =
        "Painel da Empresa | BitsAgenda OS";
}


/*
   Aplica depois que o contexto operacional já existe.
*/
const aplicarPersonalizacaoPainelOperacionalAdminAntesCabecalho =
    aplicarPersonalizacaoPainelOperacionalAdmin;

aplicarPersonalizacaoPainelOperacionalAdmin =
    function (...args) {

        const resultado =
            aplicarPersonalizacaoPainelOperacionalAdminAntesCabecalho(
                ...args
            );

        aplicarCabecalhoOperacionalEstruturalAdmin();

        return resultado;
    };


/*
   Segurança adicional para renderizações tardias.
*/
document.addEventListener(
    "DOMContentLoaded",
    () => {

        window.setTimeout(
            aplicarCabecalhoOperacionalEstruturalAdmin,
            300
        );

        window.setTimeout(
            aplicarCabecalhoOperacionalEstruturalAdmin,
            800
        );
    }
);

/* ==========================================================
   FECHAMENTO_REPASSE_PERIODO_V1

   Facilita o fechamento de todas as comissoes pendentes
   de um profissional dentro de um periodo.

   Usa o endpoint de repasse ja existente.
   ========================================================== */

function obterDataComissaoRepassePeriodoAdmin(
    comissao
) {
    const valor = String(
        comissao?.gerado_em || ""
    ).trim();

    if (!valor) {
        return "";
    }

    /*
      gerado_em e criado quando a comissao nasce,
      normalmente no fechamento do atendimento.
    */
    return valor.slice(0, 10);
}


function obterProfissionaisComissaoPeriodoAdmin() {
    return Array.from(
        new Set(
            comissoesPendentesRepasseAdminCache
                .map((item) =>
                    String(
                        item?.profissional_nome || ""
                    ).trim()
                )
                .filter(Boolean)
        )
    ).sort((a, b) =>
        a.localeCompare(
            b,
            "pt-BR",
            { sensitivity: "base" }
        )
    );
}


function obterComissoesPeriodoAdmin() {
    const profissional =
        document.getElementById(
            "repasse-periodo-profissional-admin"
        )?.value || "";

    const inicio =
        document.getElementById(
            "repasse-periodo-inicio-admin"
        )?.value || "";

    const fim =
        document.getElementById(
            "repasse-periodo-fim-admin"
        )?.value || "";

    if (
        !profissional
        || !inicio
        || !fim
        || inicio > fim
    ) {
        return [];
    }

    return comissoesPendentesRepasseAdminCache
        .filter((comissao) => {

            const profissionalItem =
                String(
                    comissao?.profissional_nome
                    || ""
                ).trim();

            const data =
                obterDataComissaoRepassePeriodoAdmin(
                    comissao
                );

            return (
                profissionalItem === profissional
                && data
                && data >= inicio
                && data <= fim
            );
        });
}


function atualizarResumoRepassePeriodoAdmin() {
    const visorQuantidade =
        document.getElementById(
            "repasse-periodo-quantidade-admin"
        );

    const visorTotal =
        document.getElementById(
            "repasse-periodo-total-admin"
        );

    const botao =
        document.getElementById(
            "btn-fechar-repasse-periodo-admin"
        );

    if (
        !visorQuantidade
        || !visorTotal
        || !botao
    ) {
        return;
    }

    const inicio =
        document.getElementById(
            "repasse-periodo-inicio-admin"
        )?.value || "";

    const fim =
        document.getElementById(
            "repasse-periodo-fim-admin"
        )?.value || "";

    if (
        inicio
        && fim
        && inicio > fim
    ) {
        visorQuantidade.textContent = "0";
        visorTotal.textContent = formatarMoeda(0);
        botao.disabled = true;

        botao.title =
            "A data inicial nao pode ser maior que a data final.";

        return;
    }

    const comissoes =
        obterComissoesPeriodoAdmin();

    const total = comissoes.reduce(
        (soma, item) =>
            soma
            + Number(
                item?.valor_comissao || 0
            ),
        0
    );

    visorQuantidade.textContent =
        String(comissoes.length);

    visorTotal.textContent =
        formatarMoeda(total);

    botao.disabled =
        comissoes.length === 0;

    if (comissoes.length === 0) {
        botao.title =
            "Nenhuma comissao pendente encontrada neste periodo.";
    } else {
        botao.removeAttribute("title");
    }
}


function definirPeriodoPadraoRepasseAdmin() {
    const inicio =
        document.getElementById(
            "repasse-periodo-inicio-admin"
        );

    const fim =
        document.getElementById(
            "repasse-periodo-fim-admin"
        );

    if (!inicio || !fim) {
        return;
    }

    const hoje = new Date();

    const ano = hoje.getFullYear();

    const mes = String(
        hoje.getMonth() + 1
    ).padStart(2, "0");

    const dia = String(
        hoje.getDate()
    ).padStart(2, "0");

    if (!inicio.value) {
        inicio.value =
            `${ano}-${mes}-01`;
    }

    if (!fim.value) {
        fim.value =
            `${ano}-${mes}-${dia}`;
    }
}


function preencherProfissionaisRepassePeriodoAdmin() {
    const select =
        document.getElementById(
            "repasse-periodo-profissional-admin"
        );

    if (!select) {
        return;
    }

    const atual = select.value;

    const profissionais =
        obterProfissionaisComissaoPeriodoAdmin();

    select.innerHTML = `
        <option value="">
            Selecione um profissional
        </option>
    `;

    profissionais.forEach(
        (profissional) => {

            const option =
                document.createElement(
                    "option"
                );

            option.value = profissional;
            option.textContent =
                profissional;

            select.appendChild(option);
        }
    );

    if (
        atual
        && profissionais.includes(atual)
    ) {
        select.value = atual;
    }
}


function garantirFechamentoRepassePeriodoAdmin() {
    if (
        !usuarioAdminPodeVerFinanceiroGeral()
    ) {
        return;
    }

    const cardFinanceiro =
        document.getElementById(
            "comissoes-repasses-dashboard"
        );

    if (!cardFinanceiro) {
        return;
    }

    let bloco =
        document.getElementById(
            "fechamento-repasse-periodo-admin"
        );

    if (!bloco) {

        bloco = document.createElement(
            "div"
        );

        bloco.id =
            "fechamento-repasse-periodo-admin";

        bloco.className =
            "financeiro-resumo-detalhes";

        bloco.style.marginBottom = "18px";

        bloco.innerHTML = `
            <div
                style="
                    display:flex;
                    justify-content:space-between;
                    gap:12px;
                    align-items:flex-start;
                    flex-wrap:wrap;
                    margin-bottom:12px;
                "
            >
                <div>
                    <h4
                        style="
                            margin:0 0 5px;
                        "
                    >
                        Fechamento por período
                    </h4>

                    <p
                        style="
                            margin:0;
                            opacity:.78;
                        "
                    >
                        Selecione o profissional e o período
                        para pagar todas as comissões pendentes
                        encontradas.
                    </p>
                </div>

                <span
                    style="
                        font-size:12px;
                        opacity:.7;
                    "
                >
                    Atalho de fechamento
                </span>
            </div>

            <div
                style="
                    display:grid;
                    grid-template-columns:
                        minmax(180px, 1.4fr)
                        minmax(140px, 1fr)
                        minmax(140px, 1fr);
                    gap:10px;
                    margin-bottom:12px;
                "
            >
                <label>
                    <span>Profissional</span>

                    <select
                        id="repasse-periodo-profissional-admin"
                        onchange="atualizarResumoRepassePeriodoAdmin()"
                    >
                        <option value="">
                            Selecione um profissional
                        </option>
                    </select>
                </label>

                <label>
                    <span>Data inicial</span>

                    <input
                        type="date"
                        id="repasse-periodo-inicio-admin"
                        onchange="atualizarResumoRepassePeriodoAdmin()"
                    >
                </label>

                <label>
                    <span>Data final</span>

                    <input
                        type="date"
                        id="repasse-periodo-fim-admin"
                        onchange="atualizarResumoRepassePeriodoAdmin()"
                    >
                </label>
            </div>

            <div
                style="
                    display:flex;
                    gap:14px;
                    align-items:center;
                    justify-content:space-between;
                    flex-wrap:wrap;
                "
            >
                <div
                    style="
                        display:flex;
                        gap:20px;
                        flex-wrap:wrap;
                    "
                >
                    <div>
                        <span
                            style="
                                display:block;
                                font-size:12px;
                                opacity:.72;
                            "
                        >
                            Comissões no período
                        </span>

                        <strong
                            id="repasse-periodo-quantidade-admin"
                        >
                            0
                        </strong>
                    </div>

                    <div>
                        <span
                            style="
                                display:block;
                                font-size:12px;
                                opacity:.72;
                            "
                        >
                            Total do repasse
                        </span>

                        <strong
                            id="repasse-periodo-total-admin"
                        >
                            R$ 0,00
                        </strong>
                    </div>
                </div>

                <button
                    type="button"
                    id="btn-fechar-repasse-periodo-admin"
                    class="btn-recarregar"
                    onclick="registrarRepassePeriodoAdmin()"
                    disabled
                >
                    Fechar período
                </button>
            </div>
        `;

        const historico =
            cardFinanceiro.querySelector(
                ".financeiro-resumo-detalhes"
            );

        if (historico) {
            cardFinanceiro.insertBefore(
                bloco,
                historico
            );
        } else {
            cardFinanceiro.appendChild(
                bloco
            );
        }
    }

    preencherProfissionaisRepassePeriodoAdmin();
    definirPeriodoPadraoRepasseAdmin();
    atualizarResumoRepassePeriodoAdmin();
}


async function registrarRepassePeriodoAdmin() {
    if (
        !usuarioAdminPodeVerFinanceiroGeral()
    ) {
        exibirMensagemAdmin(
            "Apenas o gestor pode registrar repasses.",
            "erro"
        );

        return;
    }

    const profissional =
        document.getElementById(
            "repasse-periodo-profissional-admin"
        )?.value || "";

    const inicio =
        document.getElementById(
            "repasse-periodo-inicio-admin"
        )?.value || "";

    const fim =
        document.getElementById(
            "repasse-periodo-fim-admin"
        )?.value || "";

    if (!profissional) {
        exibirMensagemAdmin(
            "Selecione um profissional.",
            "erro"
        );

        return;
    }

    if (!inicio || !fim) {
        exibirMensagemAdmin(
            "Informe a data inicial e a data final.",
            "erro"
        );

        return;
    }

    if (inicio > fim) {
        exibirMensagemAdmin(
            "A data inicial nao pode ser maior que a data final.",
            "erro"
        );

        return;
    }

    const comissoes =
        obterComissoesPeriodoAdmin();

    if (!comissoes.length) {
        exibirMensagemAdmin(
            "Nenhuma comissao pendente encontrada neste periodo.",
            "erro"
        );

        return;
    }

    const ids = comissoes.map(
        (item) => Number(item.id)
    );

    const total = comissoes.reduce(
        (soma, item) =>
            soma
            + Number(
                item?.valor_comissao || 0
            ),
        0
    );

    const confirmar = confirm(
        `Fechar repasse de ${profissional}?\n\n`
        + `Periodo: ${inicio} a ${fim}\n`
        + `Comissoes: ${ids.length}\n`
        + `Total: ${formatarMoeda(total)}\n\n`
        + "As comissoes serao marcadas como pagas."
    );

    if (!confirmar) {
        return;
    }

    const botao =
        document.getElementById(
            "btn-fechar-repasse-periodo-admin"
        );

    const textoOriginal =
        botao?.textContent
        || "Fechar período";

    if (botao) {
        botao.disabled = true;
        botao.textContent =
            "Registrando...";
    }

    try {

        const observacaoManual =
            document.getElementById(
                "repasse-observacao-admin"
            )?.value?.trim()
            || "";

        const observacaoPeriodo =
            `Fechamento ${inicio} a ${fim}`;

        const observacao =
            observacaoManual
                ? `${observacaoPeriodo} - ${observacaoManual}`
                : observacaoPeriodo;

        const repasse = await apiRequest(
            `/api/${tenantSlugLogado}/repasses`,
            {
                method: "POST",
                auth: true,
                body: {
                    comissoes_ids: ids,
                    observacao,
                },
            }
        );

        exibirMensagemPainel(
            `Repasse de ${formatarMoeda(
                Number(
                    repasse?.valor || total
                )
            )} registrado para ${profissional}.`
        );

        const campoObservacao =
            document.getElementById(
                "repasse-observacao-admin"
            );

        if (campoObservacao) {
            campoObservacao.value = "";
        }

        await carregarResumoComissoesRepassesAdmin();

    } catch (erro) {
        tratarErro(erro);

    } finally {

        if (botao) {
            botao.textContent =
                textoOriginal;
        }

        atualizarResumoRepassePeriodoAdmin();
    }
}


/*
  Toda vez que as comissoes pendentes forem renderizadas,
  atualizamos o fechamento rapido por periodo.
*/
const renderizarComissoesPendentesRepassePeriodoOriginal =
    renderizarComissoesPendentesRepasseAdmin;

renderizarComissoesPendentesRepasseAdmin =
    function (...args) {

        const resultado =
            renderizarComissoesPendentesRepassePeriodoOriginal(
                ...args
            );

        garantirFechamentoRepassePeriodoAdmin();

        return resultado;
    };


window.renderizarComissoesPendentesRepasseAdmin =
    renderizarComissoesPendentesRepasseAdmin;

window.atualizarResumoRepassePeriodoAdmin =
    atualizarResumoRepassePeriodoAdmin;

window.registrarRepassePeriodoAdmin =
    registrarRepassePeriodoAdmin;

window.garantirFechamentoRepassePeriodoAdmin =
    garantirFechamentoRepassePeriodoAdmin;

/* ==========================================================
   PRIVACIDADE_VALORES_FINANCEIROS_V2

   Oculta/exibe apenas valores monetarios do dashboard
   usando placeholders limpos: "R$ •••••".

   O botao fica no topo da tela.
   ========================================================== */

const CHAVE_PRIVACIDADE_FINANCEIRO_ADMIN =
    "bitsagenda_financeiro_valores_ocultos";


function valoresFinanceirosEstaoOcultosAdmin() {
    return (
        localStorage.getItem(
            CHAVE_PRIVACIDADE_FINANCEIRO_ADMIN
        ) === "true"
    );
}


function obterDashboardFinanceiroAdmin() {
    return document.getElementById(
        "secao-dashboard"
    );
}


function textoPareceValorFinanceiroAdmin(texto) {
    const valor = String(texto || "").trim();

    return (
        valor.startsWith("R$")
        || valor.includes(" R$")
    );
}


function obterElementosValoresFinanceirosAdmin() {
    const dashboard =
        obterDashboardFinanceiroAdmin();

    if (!dashboard) {
        return [];
    }

    const elementos = Array.from(
        dashboard.querySelectorAll(
            "strong, span, small, li, p, div"
        )
    );

    return elementos.filter((elemento) => {
        const texto = String(
            elemento.textContent || ""
        ).trim();

        if (!textoPareceValorFinanceiroAdmin(texto)) {
            return false;
        }

        if (elemento.children.length > 0) {
            return false;
        }

        return true;
    });
}


function prepararValoresFinanceirosAdmin() {
    const elementos =
        obterElementosValoresFinanceirosAdmin();

    elementos.forEach((elemento) => {
        const textoAtual = String(
            elemento.textContent || ""
        ).trim();

        if (
            !elemento.dataset.valorOriginalAdmin
            && textoPareceValorFinanceiroAdmin(textoAtual)
            && !textoAtual.includes("•••••")
        ) {
            elemento.dataset.valorOriginalAdmin =
                textoAtual;
        }
    });
}


function ocultarValoresFinanceirosAdmin() {
    prepararValoresFinanceirosAdmin();

    const elementos =
        obterElementosValoresFinanceirosAdmin();

    elementos.forEach((elemento) => {
        const original = String(
            elemento.dataset.valorOriginalAdmin || ""
        ).trim();

        if (!original) {
            return;
        }

        elemento.textContent = "R$ •••••";
        elemento.classList.add(
            "valor-financeiro-oculto-admin"
        );
    });
}


function exibirValoresFinanceirosAdmin() {
    const dashboard =
        obterDashboardFinanceiroAdmin();

    if (!dashboard) {
        return;
    }

    const elementos = Array.from(
        dashboard.querySelectorAll(
            "[data-valor-original-admin]"
        )
    );

    elementos.forEach((elemento) => {
        const original = String(
            elemento.dataset.valorOriginalAdmin || ""
        ).trim();

        if (!original) {
            return;
        }

        elemento.textContent = original;
        elemento.classList.remove(
            "valor-financeiro-oculto-admin"
        );
    });
}


function atualizarBotaoPrivacidadeFinanceiroAdmin() {
    const botao =
        document.getElementById(
            "btn-privacidade-financeiro-admin"
        );

    if (!botao) {
        return;
    }

    const oculto =
        valoresFinanceirosEstaoOcultosAdmin();

    botao.innerHTML = oculto
        ? `<span>👁</span><span>Exibir valores</span>`
        : `<span>👁</span><span>Ocultar valores</span>`;

    botao.title = oculto
        ? "Exibir valores financeiros"
        : "Ocultar valores financeiros";

    botao.setAttribute(
        "aria-label",
        botao.title
    );

    botao.dataset.oculto = oculto
        ? "true"
        : "false";
}


function aplicarPrivacidadeFinanceiroAdmin() {
  aplicarVisibilidadeBlocosFinanceirosDinamicosAdmin();

    if (valoresFinanceirosEstaoOcultosAdmin()) {
        ocultarValoresFinanceirosAdmin();
    } else {
        exibirValoresFinanceirosAdmin();
    }

    atualizarBotaoPrivacidadeFinanceiroAdmin();
}


function alternarPrivacidadeFinanceiroAdmin() {
    const novoEstado =
        !valoresFinanceirosEstaoOcultosAdmin();

    localStorage.setItem(
        CHAVE_PRIVACIDADE_FINANCEIRO_ADMIN,
        String(novoEstado)
    );

    aplicarPrivacidadeFinanceiroAdmin();
}


function garantirBotaoPrivacidadeFinanceiroAdmin() {
    const topoBotoes = document.querySelector(
        ".header-botoes"
    );

    if (!topoBotoes) {
        return;
    }

    let botao =
        document.getElementById(
            "btn-privacidade-financeiro-admin"
        );

    if (!botao) {
        botao = document.createElement(
            "button"
        );

        botao.type = "button";
        botao.id =
            "btn-privacidade-financeiro-admin";
        botao.className =
            "btn-secundario btn-privacidade-topo-admin";
        botao.onclick =
            alternarPrivacidadeFinanceiroAdmin;
    }

    if (botao.parentElement !== topoBotoes) {
        topoBotoes.insertBefore(
            botao,
            topoBotoes.firstChild
        );
    }

    atualizarBotaoPrivacidadeFinanceiroAdmin();
}


function atualizarPrivacidadeFinanceiroCompletaAdmin() {
    garantirBotaoPrivacidadeFinanceiroAdmin();
    prepararValoresFinanceirosAdmin();
    aplicarPrivacidadeFinanceiroAdmin();
}


/*
  Reaplica depois das cargas do painel.
*/
const carregarResumoComissoesRepassesPrivacidadeOriginal =
    carregarResumoComissoesRepassesAdmin;

carregarResumoComissoesRepassesAdmin =
    async function (...args) {

        const resultado =
            await carregarResumoComissoesRepassesPrivacidadeOriginal(
                ...args
            );

        atualizarPrivacidadeFinanceiroCompletaAdmin();

        return resultado;
    };

window.carregarResumoComissoesRepassesAdmin =
    carregarResumoComissoesRepassesAdmin;

window.alternarPrivacidadeFinanceiroAdmin =
    alternarPrivacidadeFinanceiroAdmin;

window.aplicarPrivacidadeFinanceiroAdmin =
    aplicarPrivacidadeFinanceiroAdmin;


document.addEventListener(
    "DOMContentLoaded",
    () => {
        window.setTimeout(
            atualizarPrivacidadeFinanceiroCompletaAdmin,
            300
        );

        window.setTimeout(
            atualizarPrivacidadeFinanceiroCompletaAdmin,
            900
        );
    }
);

/* ==========================================================
   PERIODOS_RAPIDOS_REPASSE_V1
   Atalhos para fechamento financeiro.
   ========================================================== */

function formatarDataInputRepasseAdmin(data) {
    const ano = data.getFullYear();

    const mes = String(
        data.getMonth() + 1
    ).padStart(2, "0");

    const dia = String(
        data.getDate()
    ).padStart(2, "0");

    return `${ano}-${mes}-${dia}`;
}


function obterPeriodoRapidoRepasseAdmin(tipo) {
    const hoje = new Date();

    /*
      Normalizamos para evitar qualquer interferencia
      de hora durante os calculos.
    */
    hoje.setHours(12, 0, 0, 0);

    let inicio = new Date(hoje);
    let fim = new Date(hoje);

    if (tipo === "hoje") {
        return {
            inicio: formatarDataInputRepasseAdmin(inicio),
            fim: formatarDataInputRepasseAdmin(fim),
        };
    }


    if (tipo === "semana") {

        /*
          Semana operacional brasileira:
          segunda-feira ate domingo.
        */
        const diaSemana = hoje.getDay();

        const deslocamentoSegunda =
            diaSemana === 0
                ? -6
                : 1 - diaSemana;

        inicio.setDate(
            hoje.getDate()
            + deslocamentoSegunda
        );

        fim = new Date(inicio);

        fim.setDate(
            inicio.getDate() + 6
        );

        return {
            inicio: formatarDataInputRepasseAdmin(inicio),
            fim: formatarDataInputRepasseAdmin(fim),
        };
    }


    if (tipo === "quinzena") {

        const ano = hoje.getFullYear();
        const mes = hoje.getMonth();
        const dia = hoje.getDate();

        if (dia <= 15) {
            inicio = new Date(
                ano,
                mes,
                1,
                12
            );

            fim = new Date(
                ano,
                mes,
                15,
                12
            );
        }
        else {
            inicio = new Date(
                ano,
                mes,
                16,
                12
            );

            fim = new Date(
                ano,
                mes + 1,
                0,
                12
            );
        }

        return {
            inicio: formatarDataInputRepasseAdmin(inicio),
            fim: formatarDataInputRepasseAdmin(fim),
        };
    }


    /*
      Mes atual.
    */
    inicio = new Date(
        hoje.getFullYear(),
        hoje.getMonth(),
        1,
        12
    );

    fim = new Date(
        hoje.getFullYear(),
        hoje.getMonth() + 1,
        0,
        12
    );

    return {
        inicio: formatarDataInputRepasseAdmin(inicio),
        fim: formatarDataInputRepasseAdmin(fim),
    };
}


function atualizarAtalhoPeriodoAtivoAdmin(tipo) {
    document
        .querySelectorAll(
            ".btn-periodo-rapido-repasse-admin"
        )
        .forEach((botao) => {

            botao.classList.toggle(
                "ativo",
                botao.dataset.periodo === tipo
            );
        });
}


function aplicarPeriodoRapidoRepasseAdmin(tipo) {
    const inicioCampo =
        document.getElementById(
            "repasse-periodo-inicio-admin"
        );

    const fimCampo =
        document.getElementById(
            "repasse-periodo-fim-admin"
        );

    if (!inicioCampo || !fimCampo) {
        return;
    }

    const periodo =
        obterPeriodoRapidoRepasseAdmin(tipo);

    inicioCampo.value =
        periodo.inicio;

    fimCampo.value =
        periodo.fim;

    atualizarAtalhoPeriodoAtivoAdmin(
        tipo
    );

    atualizarResumoRepassePeriodoAdmin();
}


function garantirAtalhosPeriodoRepasseAdmin() {
    const bloco =
        document.getElementById(
            "fechamento-repasse-periodo-admin"
        );

    if (!bloco) {
        return;
    }

    if (
        document.getElementById(
            "atalhos-periodo-repasse-admin"
        )
    ) {
        return;
    }

    const atalhos =
        document.createElement(
            "div"
        );

    atalhos.id =
        "atalhos-periodo-repasse-admin";

    atalhos.className =
        "atalhos-periodo-repasse-admin";

    atalhos.innerHTML = `
        <span class="atalhos-periodo-label-admin">
            Período rápido
        </span>

        <div class="atalhos-periodo-botoes-admin">
            <button
                type="button"
                class="btn-periodo-rapido-repasse-admin"
                data-periodo="hoje"
                onclick="aplicarPeriodoRapidoRepasseAdmin('hoje')"
            >
                Hoje
            </button>

            <button
                type="button"
                class="btn-periodo-rapido-repasse-admin"
                data-periodo="semana"
                onclick="aplicarPeriodoRapidoRepasseAdmin('semana')"
            >
                Esta semana
            </button>

            <button
                type="button"
                class="btn-periodo-rapido-repasse-admin"
                data-periodo="quinzena"
                onclick="aplicarPeriodoRapidoRepasseAdmin('quinzena')"
            >
                Quinzena
            </button>

            <button
                type="button"
                class="btn-periodo-rapido-repasse-admin"
                data-periodo="mes"
                onclick="aplicarPeriodoRapidoRepasseAdmin('mes')"
            >
                Este mês
            </button>
        </div>
    `;

    /*
      Insere antes da grade profissional/data inicial/data final.
    */
    const grade =
        bloco.querySelector(
            "div[style*='grid-template-columns']"
        );

    if (grade) {
        bloco.insertBefore(
            atalhos,
            grade
        );
    }
    else {
        bloco.appendChild(
            atalhos
        );
    }
}


/*
   Integracao com o fechamento por periodo ja existente.
*/
const garantirFechamentoRepassePeriodoComAtalhosOriginal =
    garantirFechamentoRepassePeriodoAdmin;

garantirFechamentoRepassePeriodoAdmin =
    function (...args) {

        const resultado =
            garantirFechamentoRepassePeriodoComAtalhosOriginal(
                ...args
            );

        garantirAtalhosPeriodoRepasseAdmin();

        return resultado;
    };


window.garantirFechamentoRepassePeriodoAdmin =
    garantirFechamentoRepassePeriodoAdmin;

window.aplicarPeriodoRapidoRepasseAdmin =
    aplicarPeriodoRapidoRepasseAdmin;

window.garantirAtalhosPeriodoRepasseAdmin =
    garantirAtalhosPeriodoRepasseAdmin;


document.addEventListener(
    "DOMContentLoaded",
    () => {
        window.setTimeout(
            garantirAtalhosPeriodoRepasseAdmin,
            500
        );

        window.setTimeout(
            garantirAtalhosPeriodoRepasseAdmin,
            1000
        );
    }
);

/* ==========================================================
   REPASSE_PROFISSIONAIS_E_PERIODO_MANUAL_V1
   - lista todos os profissionais cadastrados
   - periodo manual funciona independentemente dos atalhos
   ========================================================== */

let profissionaisRepassePeriodoAdminCache = [];


async function carregarProfissionaisRepassePeriodoAdmin() {
    try {
        const profissionais = await apiRequest(
            `/api/${tenantSlugLogado}/profissionais`,
            {
                auth: true,
            }
        );

        profissionaisRepassePeriodoAdminCache =
            Array.isArray(profissionais)
                ? profissionais
                : [];

        return profissionaisRepassePeriodoAdminCache;

    } catch (erro) {
        console.error(
            "Erro ao carregar profissionais para repasse:",
            erro
        );

        profissionaisRepassePeriodoAdminCache = [];

        return [];
    }
}


function obterProfissionaisComissaoPeriodoAdmin() {
    const nomesCadastrados =
        profissionaisRepassePeriodoAdminCache
            .map((item) =>
                String(
                    item?.nome || ""
                ).trim()
            )
            .filter(Boolean);

    const nomesComPendencia =
        comissoesPendentesRepasseAdminCache
            .map((item) =>
                String(
                    item?.profissional_nome || ""
                ).trim()
            )
            .filter(Boolean);

    return Array.from(
        new Set([
            ...nomesCadastrados,
            ...nomesComPendencia,
        ])
    ).sort((a, b) =>
        a.localeCompare(
            b,
            "pt-BR",
            {
                sensitivity: "base",
            }
        )
    );
}


async function preencherProfissionaisRepassePeriodoAdmin() {
    const select =
        document.getElementById(
            "repasse-periodo-profissional-admin"
        );

    if (!select) {
        return;
    }

    const valorAtual = select.value;

    if (
        !profissionaisRepassePeriodoAdminCache.length
    ) {
        await carregarProfissionaisRepassePeriodoAdmin();
    }

    const profissionais =
        obterProfissionaisComissaoPeriodoAdmin();

    select.innerHTML = `
        <option value="">
            Selecione um profissional
        </option>
    `;

    profissionais.forEach((profissional) => {
        const option =
            document.createElement("option");

        option.value = profissional;
        option.textContent = profissional;

        select.appendChild(option);
    });

    if (
        valorAtual
        && profissionais.includes(valorAtual)
    ) {
        select.value = valorAtual;
    }
}


function limparAtalhoPeriodoRapidoAdmin() {
    document
        .querySelectorAll(
            ".btn-periodo-rapido-repasse-admin"
        )
        .forEach((botao) => {
            botao.classList.remove("ativo");
        });
}


function tratarPeriodoManualRepasseAdmin() {
    limparAtalhoPeriodoRapidoAdmin();
    atualizarResumoRepassePeriodoAdmin();
}


/*
   Reforca os eventos manuais nos dois campos.
*/
function prepararPeriodoManualRepasseAdmin() {
    const inicio =
        document.getElementById(
            "repasse-periodo-inicio-admin"
        );

    const fim =
        document.getElementById(
            "repasse-periodo-fim-admin"
        );

    [inicio, fim].forEach((campo) => {
        if (!campo) {
            return;
        }

        campo.onchange =
            tratarPeriodoManualRepasseAdmin;

        campo.oninput =
            tratarPeriodoManualRepasseAdmin;
    });
}


/*
   Envolve o fechamento atual para garantir que
   profissionais e eventos manuais estejam prontos.
*/
const garantirFechamentoRepassePeriodoProfissionaisOriginal =
    garantirFechamentoRepassePeriodoAdmin;

garantirFechamentoRepassePeriodoAdmin =
    async function (...args) {

        const resultado =
            await garantirFechamentoRepassePeriodoProfissionaisOriginal(
                ...args
            );

        await preencherProfissionaisRepassePeriodoAdmin();

        prepararPeriodoManualRepasseAdmin();

        atualizarResumoRepassePeriodoAdmin();

        return resultado;
    };


window.garantirFechamentoRepassePeriodoAdmin =
    garantirFechamentoRepassePeriodoAdmin;

window.preencherProfissionaisRepassePeriodoAdmin =
    preencherProfissionaisRepassePeriodoAdmin;

window.tratarPeriodoManualRepasseAdmin =
    tratarPeriodoManualRepasseAdmin;


document.addEventListener(
    "DOMContentLoaded",
    () => {
        window.setTimeout(
            async () => {
                await carregarProfissionaisRepassePeriodoAdmin();
                await preencherProfissionaisRepassePeriodoAdmin();
                prepararPeriodoManualRepasseAdmin();
                atualizarResumoRepassePeriodoAdmin();
            },
            600
        );
    }
);

/* ==========================================================
   COMPROVANTE_REPASSE_V1

   Gera:
   - comprovante imprimivel / PDF via navegador
   - CSV detalhado do repasse

   Usa o endpoint de detalhe ja existente.
   ========================================================== */

let repasseDetalheAtualAdminId = null;


function escaparHtmlComprovanteRepasseAdmin(valor) {
    return String(
        valor ?? ""
    )
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}


function formatarDataComprovanteRepasseAdmin(valor) {
    if (!valor) {
        return "-";
    }

    const texto = String(valor);

    const parteData =
        texto.slice(0, 10);

    const partes =
        parteData.split("-");

    if (partes.length !== 3) {
        return formatarDataRepasseAdmin(valor);
    }

    return `${partes[2]}/${partes[1]}/${partes[0]}`;
}


function formatarDataHoraComprovanteRepasseAdmin(valor) {
    if (!valor) {
        return "-";
    }

    try {
        return new Intl.DateTimeFormat(
            "pt-BR",
            {
                dateStyle: "short",
                timeStyle: "short",
            }
        ).format(
            new Date(valor)
        );
    }
    catch {
        return String(valor);
    }
}


async function buscarDetalheRepasseComprovanteAdmin(
    repasseId
) {
    const id = Number(repasseId);

    if (!Number.isFinite(id) || id <= 0) {
        throw new Error(
            "Repasse invalido."
        );
    }

    return apiRequest(
        `/api/${tenantSlugLogado}/repasses/${id}`,
        {
            auth: true,
        }
    );
}


function obterPeriodoComprovanteRepasseAdmin(
    dados
) {
    const inicio =
        formatarDataComprovanteRepasseAdmin(
            dados?.periodo_inicio
        );

    const fim =
        formatarDataComprovanteRepasseAdmin(
            dados?.periodo_fim
        );

    if (
        inicio === "-"
        && fim === "-"
    ) {
        return "-";
    }

    if (inicio === fim) {
        return inicio;
    }

    return `${inicio} a ${fim}`;
}


function gerarHtmlComprovanteRepasseAdmin(
    dados
) {
    const profissional =
        escaparHtmlComprovanteRepasseAdmin(
            dados?.profissional_nome
            || "-"
        );

    const tenant =
        escaparHtmlComprovanteRepasseAdmin(
            dados?.tenant_slug
            || tenantSlugLogado
            || "-"
        );

    const periodo =
        escaparHtmlComprovanteRepasseAdmin(
            obterPeriodoComprovanteRepasseAdmin(
                dados
            )
        );

    const observacao =
        escaparHtmlComprovanteRepasseAdmin(
            dados?.observacao
            || "Sem observacao."
        );

    const registradoPor =
        escaparHtmlComprovanteRepasseAdmin(
            dados?.registrado_por
            || "-"
        );

    const pagoEm =
        escaparHtmlComprovanteRepasseAdmin(
            formatarDataHoraComprovanteRepasseAdmin(
                dados?.pago_em
            )
        );

    const valor =
        formatarMoeda(
            Number(
                dados?.valor || 0
            )
        );

    const comissoes =
        Array.isArray(dados?.comissoes)
            ? dados.comissoes
            : [];

    const linhas =
        comissoes.length
            ? comissoes
                .map((comissao) => {

                    const servico =
                        escaparHtmlComprovanteRepasseAdmin(
                            comissao?.servico
                            || "-"
                        );

                    const regra =
                        escaparHtmlComprovanteRepasseAdmin(
                            formatarRegraComissaoRepasseAdmin(
                                comissao?.comissao_tipo,
                                comissao?.comissao_regra_valor
                            )
                        );

                    const status =
                        escaparHtmlComprovanteRepasseAdmin(
                            comissao?.status
                            || "-"
                        );

                    return `
                        <tr>
                            <td>
                                #${Number(
                                    comissao?.agendamento_id
                                    || 0
                                )}
                            </td>

                            <td>${servico}</td>

                            <td class="numero">
                                ${formatarMoeda(
                                    Number(
                                        comissao?.valor_atendimento
                                        || 0
                                    )
                                )}
                            </td>

                            <td>${regra}</td>

                            <td class="numero">
                                ${formatarMoeda(
                                    Number(
                                        comissao?.valor_comissao
                                        || 0
                                    )
                                )}
                            </td>

                            <td>${status}</td>
                        </tr>
                    `;
                })
                .join("")
            : `
                <tr>
                    <td
                        colspan="6"
                        class="vazio"
                    >
                        Nenhuma comissao vinculada.
                    </td>
                </tr>
            `;

    return `
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">

    <meta
        name="viewport"
        content="width=device-width, initial-scale=1.0"
    >

    <title>
        Comprovante de Repasse #${Number(
            dados?.id || 0
        )}
    </title>

    <style>
        * {
            box-sizing: border-box;
        }

        body {
            margin: 0;
            padding: 32px;
            background: #ffffff;
            color: #172033;
            font-family:
                Arial,
                Helvetica,
                sans-serif;
            font-size: 13px;
        }

        .documento {
            max-width: 900px;
            margin: 0 auto;
        }

        .cabecalho {
            display: flex;
            justify-content: space-between;
            gap: 24px;
            align-items: flex-start;
            padding-bottom: 20px;
            border-bottom: 2px solid #0a192f;
        }

        .marca {
            font-size: 20px;
            font-weight: 800;
            color: #0a192f;
        }

        .marca span {
            display: block;
            margin-top: 5px;
            color: #526078;
            font-size: 11px;
            font-weight: 500;
        }

        .numero {
            text-align: right;
        }

        .titulo {
            margin: 30px 0 18px;
        }

        .titulo span {
            display: block;
            margin-bottom: 5px;
            color: #66758e;
            text-transform: uppercase;
            font-size: 10px;
            letter-spacing: .08em;
        }

        .titulo h1 {
            margin: 0;
            font-size: 25px;
            color: #0a192f;
        }

        .resumo {
            display: grid;
            grid-template-columns:
                repeat(3, minmax(0, 1fr));
            gap: 12px;
            margin-bottom: 26px;
        }

        .resumo > div {
            padding: 14px;
            border: 1px solid #dce2ea;
            border-radius: 8px;
        }

        .resumo small {
            display: block;
            margin-bottom: 5px;
            color: #66758e;
        }

        .resumo strong {
            font-size: 14px;
        }

        .valor-total strong {
            color: #087f6a;
            font-size: 19px;
        }

        .secao {
            margin-top: 25px;
        }

        .secao h2 {
            margin: 0 0 12px;
            font-size: 15px;
            color: #0a192f;
        }

        table {
            width: 100%;
            border-collapse: collapse;
        }

        th,
        td {
            padding: 10px 8px;
            border-bottom: 1px solid #e3e8ef;
            text-align: left;
            vertical-align: top;
        }

        th {
            background: #f5f7fa;
            color: #45536a;
            font-size: 10px;
            text-transform: uppercase;
        }

        .observacao {
            padding: 14px;
            background: #f7f9fb;
            border-radius: 8px;
            line-height: 1.5;
        }

        .rodape {
            margin-top: 36px;
            padding-top: 18px;
            border-top: 1px solid #dce2ea;
            color: #66758e;
            font-size: 10px;
            line-height: 1.5;
        }

        .vazio {
            text-align: center;
            color: #66758e;
        }

        @media print {
            body {
                padding: 0;
            }

            .documento {
                max-width: none;
            }

            @page {
                margin: 16mm;
            }
        }

        @media (max-width: 700px) {
            body {
                padding: 16px;
            }

            .resumo {
                grid-template-columns: 1fr;
            }

            .cabecalho {
                flex-direction: column;
            }
        }
    </style>
</head>

<body>
    <main class="documento">

        <header class="cabecalho">
            <div class="marca">
                BitsAgenda OS

                <span>
                    Produto Engenharia de Bits
                </span>
            </div>

            <div>
                <strong>
                    Repasse #${Number(
                        dados?.id || 0
                    )}
                </strong>

                <br>

                <small>
                    ${tenant}
                </small>
            </div>
        </header>

        <section class="titulo">
            <span>Comprovante financeiro</span>

            <h1>
                Comprovante de repasse
            </h1>
        </section>

        <section class="resumo">

            <div>
                <small>Profissional</small>
                <strong>${profissional}</strong>
            </div>

            <div>
                <small>Período</small>
                <strong>${periodo}</strong>
            </div>

            <div class="valor-total">
                <small>Total pago</small>
                <strong>${valor}</strong>
            </div>

            <div>
                <small>Comissões</small>
                <strong>${comissoes.length}</strong>
            </div>

            <div>
                <small>Pago em</small>
                <strong>${pagoEm}</strong>
            </div>

            <div>
                <small>Registrado por</small>
                <strong>${registradoPor}</strong>
            </div>

        </section>

        <section class="secao">
            <h2>
                Itens do repasse
            </h2>

            <table>
                <thead>
                    <tr>
                        <th>Agendamento</th>
                        <th>Serviço</th>
                        <th class="numero">
                            Atendimento
                        </th>
                        <th>Regra</th>
                        <th class="numero">
                            Comissão
                        </th>
                        <th>Status</th>
                    </tr>
                </thead>

                <tbody>
                    ${linhas}
                </tbody>
            </table>
        </section>

        <section class="secao">
            <h2>Observação</h2>

            <div class="observacao">
                ${observacao}
            </div>
        </section>

        <footer class="rodape">
            Documento gerado pelo BitsAgenda OS.<br>
            Engenharia de Bits —
            engenhariadebits.com.br
        </footer>

    </main>
</body>
</html>
    `;
}


async function imprimirComprovanteRepasseAdmin(
    repasseId = repasseDetalheAtualAdminId
) {
    if (!usuarioAdminPodeVerFinanceiroGeral()) {
        exibirMensagemAdmin(
            "Apenas o gestor pode emitir comprovantes financeiros.",
            "erro"
        );

        return;
    }

    const id = Number(repasseId);

    if (!Number.isFinite(id) || id <= 0) {
        exibirMensagemAdmin(
            "Abra um repasse valido antes de imprimir.",
            "erro"
        );

        return;
    }

    /*
      Abre imediatamente para evitar bloqueio de popup
      depois do await.
    */
    const janela = window.open(
        "",
        "_blank"
    );

    if (!janela) {
        exibirMensagemAdmin(
            "O navegador bloqueou a janela de impressao. Libere pop-ups e tente novamente.",
            "erro"
        );

        return;
    }

    janela.document.write(`
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>Carregando comprovante...</title>
        </head>
        <body
            style="
                font-family:Arial,sans-serif;
                padding:30px;
            "
        >
            Carregando comprovante...
        </body>
        </html>
    `);

    janela.document.close();

    try {
        const dados =
            await buscarDetalheRepasseComprovanteAdmin(
                id
            );

        const html =
            gerarHtmlComprovanteRepasseAdmin(
                dados
            );

        janela.document.open();
        janela.document.write(html);
        janela.document.close();

        janela.focus();

        window.setTimeout(
            () => {
                janela.print();
            },
            350
        );

    }
    catch (erro) {
        janela.close();
        tratarErro(erro);
    }
}


function escaparCelulaCsvRepasseAdmin(valor) {
    let texto = String(
        valor ?? ""
    );

    /*
      Protecao contra formula injection ao abrir
      o CSV em Excel/LibreOffice.
    */
    if (/^[=+\-@]/.test(texto)) {
        texto = "'" + texto;
    }

    texto = texto.replaceAll(
        '"',
        '""'
    );

    return `"${texto}"`;
}


async function exportarCsvRepasseAdmin(
    repasseId = repasseDetalheAtualAdminId
) {
    if (!usuarioAdminPodeVerFinanceiroGeral()) {
        exibirMensagemAdmin(
            "Apenas o gestor pode exportar dados financeiros.",
            "erro"
        );

        return;
    }

    const id = Number(repasseId);

    if (!Number.isFinite(id) || id <= 0) {
        exibirMensagemAdmin(
            "Abra um repasse valido antes de exportar.",
            "erro"
        );

        return;
    }

    try {
        const dados =
            await buscarDetalheRepasseComprovanteAdmin(
                id
            );

        const comissoes =
            Array.isArray(dados?.comissoes)
                ? dados.comissoes
                : [];

        const linhas = [];

        linhas.push([
            "Repasse",
            "Profissional",
            "Periodo inicial",
            "Periodo final",
            "Pago em",
            "Agendamento",
            "Servico",
            "Valor atendimento",
            "Tipo comissao",
            "Regra comissao",
            "Valor comissao",
            "Status",
            "Observacao",
            "Registrado por",
        ]);

        if (!comissoes.length) {
            linhas.push([
                dados?.id || "",
                dados?.profissional_nome || "",
                dados?.periodo_inicio || "",
                dados?.periodo_fim || "",
                dados?.pago_em || "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                dados?.observacao || "",
                dados?.registrado_por || "",
            ]);
        }
        else {
            comissoes.forEach(
                (comissao) => {

                    linhas.push([
                        dados?.id || "",
                        dados?.profissional_nome || "",
                        dados?.periodo_inicio || "",
                        dados?.periodo_fim || "",
                        dados?.pago_em || "",
                        comissao?.agendamento_id || "",
                        comissao?.servico || "",
                        Number(
                            comissao?.valor_atendimento
                            || 0
                        ).toFixed(2),
                        comissao?.comissao_tipo || "",
                        Number(
                            comissao?.comissao_regra_valor
                            || 0
                        ).toFixed(2),
                        Number(
                            comissao?.valor_comissao
                            || 0
                        ).toFixed(2),
                        comissao?.status || "",
                        dados?.observacao || "",
                        dados?.registrado_por || "",
                    ]);
                }
            );
        }

        const csv =
            linhas
                .map((linha) =>
                    linha
                        .map(
                            escaparCelulaCsvRepasseAdmin
                        )
                        .join(";")
                )
                .join("\r\n");

        const blob =
            new Blob(
                [
                    "\uFEFF",
                    csv,
                ],
                {
                    type:
                        "text/csv;charset=utf-8;",
                }
            );

        const url =
            URL.createObjectURL(blob);

        const link =
            document.createElement("a");

        link.href = url;

        link.download =
            `repasse-${id}-${String(
                dados?.profissional_nome
                || "profissional"
            )
                .trim()
                .toLowerCase()
                .normalize("NFD")
                .replace(
                    /[\u0300-\u036f]/g,
                    ""
                )
                .replace(
                    /[^a-z0-9]+/g,
                    "-"
                )
                .replace(
                    /^-+|-+$/g,
                    ""
                )
            || "profissional"}.csv`;

        document.body.appendChild(link);

        link.click();
        link.remove();

        URL.revokeObjectURL(url);

        exibirMensagemPainel(
            `CSV do repasse #${id} exportado.`
        );

    }
    catch (erro) {
        tratarErro(erro);
    }
}


function garantirAcoesComprovanteRepasseAdmin() {
    const modal =
        garantirModalDetalheRepasseAdmin();

    if (!modal) {
        return;
    }

    const card =
        modal.querySelector(
            ".modal-repasse-card-admin"
        );

    if (!card) {
        return;
    }

    if (
        document.getElementById(
            "acoes-comprovante-repasse-admin"
        )
    ) {
        return;
    }

    const conteudo =
        document.getElementById(
            "detalhe-repasse-conteudo-admin"
        );

    if (!conteudo) {
        return;
    }

    const acoes =
        document.createElement("div");

    acoes.id =
        "acoes-comprovante-repasse-admin";

    acoes.className =
        "acoes-comprovante-repasse-admin";

    acoes.innerHTML = `
        <button
            type="button"
            class="btn-comprovante-repasse-admin"
            onclick="imprimirComprovanteRepasseAdmin()"
        >
            🖨 Imprimir / Salvar PDF
        </button>

        <button
            type="button"
            class="btn-comprovante-repasse-admin btn-comprovante-secundario-admin"
            onclick="exportarCsvRepasseAdmin()"
        >
            ⇩ Exportar CSV
        </button>
    `;

    card.insertBefore(
        acoes,
        conteudo
    );
}


/*
   Guardamos o ID sempre que o detalhe de um repasse
   for aberto.
*/
const abrirDetalheRepasseComprovanteOriginal =
    abrirDetalheRepasseAdmin;

abrirDetalheRepasseAdmin =
    async function (
        repasseId
    ) {
        repasseDetalheAtualAdminId =
            Number(repasseId) || null;

        garantirAcoesComprovanteRepasseAdmin();

        return abrirDetalheRepasseComprovanteOriginal(
            repasseId
        );
    };


window.abrirDetalheRepasseAdmin =
    abrirDetalheRepasseAdmin;

window.imprimirComprovanteRepasseAdmin =
    imprimirComprovanteRepasseAdmin;

window.exportarCsvRepasseAdmin =
    exportarCsvRepasseAdmin;

window.garantirAcoesComprovanteRepasseAdmin =
    garantirAcoesComprovanteRepasseAdmin;

/* ==========================================================
   RELATORIO_FINANCEIRO_PERIODO_ADMIN_V1
   ========================================================== */

function formatarDataInputRelatorioFinanceiroAdmin(
    data
) {
    const ano = data.getFullYear();

    const mes = String(
        data.getMonth() + 1
    ).padStart(2, "0");

    const dia = String(
        data.getDate()
    ).padStart(2, "0");

    return `${ano}-${mes}-${dia}`;
}


function definirPeriodoPadraoRelatorioFinanceiroAdmin() {
    const inicio =
        document.getElementById(
            "relatorio-financeiro-data-inicio-admin"
        );

    const fim =
        document.getElementById(
            "relatorio-financeiro-data-fim-admin"
        );

    if (!inicio || !fim) {
        return;
    }

    const hoje = new Date();

    hoje.setHours(
        12,
        0,
        0,
        0
    );

    const primeiroDia =
        new Date(
            hoje.getFullYear(),
            hoje.getMonth(),
            1,
            12
        );

    if (!inicio.value) {
        inicio.value =
            formatarDataInputRelatorioFinanceiroAdmin(
                primeiroDia
            );
    }

    if (!fim.value) {
        fim.value =
            formatarDataInputRelatorioFinanceiroAdmin(
                hoje
            );
    }
}


async function preencherProfissionaisRelatorioFinanceiroAdmin() {
    const select =
        document.getElementById(
            "relatorio-financeiro-profissional-admin"
        );

    if (!select) {
        return;
    }

    const valorAtual =
        select.value;

    try {
        const profissionais =
            await apiRequest(
                `/api/${tenantSlugLogado}/profissionais`,
                {
                    auth: true,
                }
            );

        select.innerHTML = `
            <option value="">
                Todos os profissionais
            </option>
        `;

        (
            Array.isArray(profissionais)
                ? profissionais
                : []
        )
            .map((item) =>
                String(
                    item?.nome || ""
                ).trim()
            )
            .filter(Boolean)
            .sort((a, b) =>
                a.localeCompare(
                    b,
                    "pt-BR",
                    {
                        sensitivity: "base",
                    }
                )
            )
            .forEach((nome) => {
                const option =
                    document.createElement(
                        "option"
                    );

                option.value = nome;
                option.textContent = nome;

                select.appendChild(
                    option
                );
            });

        if (
            valorAtual
            && Array.from(
                select.options
            ).some(
                (option) =>
                    option.value
                    === valorAtual
            )
        ) {
            select.value =
                valorAtual;
        }

    }
    catch (erro) {
        console.error(
            "Erro ao carregar profissionais do relatorio:",
            erro
        );
    }
}


function renderizarMetricasRelatorioFinanceiroAdmin(
    dados
) {
    const valores = {
        "relatorio-financeiro-atendimentos-admin":
            String(
                Number(
                    dados?.quantidade_atendimentos
                    || 0
                )
            ),

        "relatorio-financeiro-receita-admin":
            formatarMoeda(
                Number(
                    dados?.receita_realizada
                    || 0
                )
            ),

        "relatorio-financeiro-comissao-gerada-admin":
            formatarMoeda(
                Number(
                    dados?.comissao_gerada
                    || 0
                )
            ),

        "relatorio-financeiro-comissao-paga-admin":
            formatarMoeda(
                Number(
                    dados?.comissao_paga
                    || 0
                )
            ),

        "relatorio-financeiro-comissao-pendente-admin":
            formatarMoeda(
                Number(
                    dados?.comissao_pendente
                    || 0
                )
            ),

        "relatorio-financeiro-repasses-admin":
            formatarMoeda(
                Number(
                    dados?.total_repasses
                    || 0
                )
            ),
    };

    Object.entries(
        valores
    ).forEach(
        ([id, valor]) => {
            const elemento =
                document.getElementById(
                    id
                );

            if (elemento) {
                elemento.textContent =
                    valor;
            }
        }
    );

    const quantidadeRepasses =
        document.getElementById(
            "relatorio-financeiro-repasses-quantidade-admin"
        );

    if (quantidadeRepasses) {
        const quantidade =
            Number(
                dados?.quantidade_repasses
                || 0
            );

        quantidadeRepasses.textContent =
            `${quantidade} repasse`
            + `${quantidade === 1 ? "" : "s"} pago`
            + `${quantidade === 1 ? "" : "s"} no período`;
    }

    if (
        typeof aplicarPrivacidadeFinanceiroAdmin
        === "function"
    ) {
        aplicarPrivacidadeFinanceiroAdmin();
    }
}


async function carregarRelatorioFinanceiroPeriodoAdmin() {
    if (!usuarioAdminPodeVerFinanceiroGeral()) {
        return;
    }

    const inicio =
        document.getElementById(
            "relatorio-financeiro-data-inicio-admin"
        );

    const fim =
        document.getElementById(
            "relatorio-financeiro-data-fim-admin"
        );

    const profissional =
        document.getElementById(
            "relatorio-financeiro-profissional-admin"
        );

    const botao =
        document.getElementById(
            "btn-atualizar-relatorio-financeiro-admin"
        );

    if (
        !inicio
        || !fim
        || !profissional
    ) {
        return;
    }

    if (
        !inicio.value
        || !fim.value
    ) {
        exibirMensagemAdmin(
            "Informe a data inicial e a data final.",
            "erro"
        );

        return;
    }

    if (
        inicio.value
        > fim.value
    ) {
        exibirMensagemAdmin(
            "A data inicial nao pode ser posterior a data final.",
            "erro"
        );

        return;
    }

    const textoOriginal =
        botao?.textContent
        || "Atualizar relatório";

    if (botao) {
        botao.disabled = true;
        botao.textContent =
            "Atualizando...";
    }

    try {
        const parametros =
            new URLSearchParams({
                data_inicio:
                    inicio.value,

                data_fim:
                    fim.value,
            });

        if (
            profissional.value
        ) {
            parametros.set(
                "profissional_nome",
                profissional.value
            );
        }

        const dados =
            await apiRequest(
                `/api/${tenantSlugLogado}/relatorio-financeiro?${parametros.toString()}`,
                {
                    auth: true,
                }
            );

        renderizarMetricasRelatorioFinanceiroAdmin(
            dados
        );

    }
    catch (erro) {
        tratarErro(erro);
    }
    finally {
        if (botao) {
            botao.disabled = false;
            botao.textContent =
                textoOriginal;
        }
    }
}


function garantirRelatorioFinanceiroPeriodoAdmin() {
    if (!usuarioAdminPodeVerFinanceiroGeral()) {
        const blocoExistente =
            document.getElementById(
                "relatorio-financeiro-periodo-admin"
            );

        if (blocoExistente) {
            blocoExistente.hidden = true;
            blocoExistente.setAttribute(
                "aria-hidden",
                "true"
            );
        }

        const comparativoExistente =
            document.getElementById(
                "dashboard-comparativo-financeiro-admin"
            );

        if (comparativoExistente) {
            comparativoExistente.hidden = true;
            comparativoExistente.setAttribute(
                "aria-hidden",
                "true"
            );
        }

        return;
    }

    const dashboard =
        document.getElementById(
            "secao-dashboard"
        );

    const financeiroEquipe =
        document.getElementById(
            "comissoes-repasses-dashboard"
        );

    if (
        !dashboard
        || !financeiroEquipe
    ) {
        return;
    }

    let bloco =
        document.getElementById(
            "relatorio-financeiro-periodo-admin"
        );

    if (!bloco) {
        bloco =
            document.createElement(
                "section"
            );

        bloco.id =
            "relatorio-financeiro-periodo-admin";

        bloco.className =
            "financeiro-resumo-card relatorio-financeiro-periodo-admin";

        bloco.innerHTML = `
            <div class="financeiro-resumo-topo">
                <div>
                    <span>
                        Relatório financeiro
                    </span>

                    <h3>
                        Desempenho por período
                    </h3>

                    <small>
                        Analise receita, comissões e repasses
                        usando a data real dos atendimentos.
                    </small>
                </div>
            </div>

            <div class="relatorio-financeiro-filtros-admin">

                <label>
                    <span>Profissional</span>

                    <select
                        id="relatorio-financeiro-profissional-admin"
                    >
                        <option value="">
                            Todos os profissionais
                        </option>
                    </select>
                </label>

                <label>
                    <span>Data inicial</span>

                    <input
                        type="date"
                        id="relatorio-financeiro-data-inicio-admin"
                    >
                </label>

                <label>
                    <span>Data final</span>

                    <input
                        type="date"
                        id="relatorio-financeiro-data-fim-admin"
                    >
                </label>

                <button
                    type="button"
                    id="btn-atualizar-relatorio-financeiro-admin"
                    class="btn-relatorio-financeiro-admin"
                    onclick="carregarRelatorioFinanceiroPeriodoAdmin()"
                >
                    Atualizar relatório
                </button>

            </div>

            <div class="relatorio-financeiro-metricas-admin">

                <div>
                    <span>
                        Atendimentos concluídos
                    </span>

                    <strong
                        id="relatorio-financeiro-atendimentos-admin"
                    >
                        0
                    </strong>
                </div>

                <div>
                    <span>
                        Receita realizada
                    </span>

                    <strong
                        id="relatorio-financeiro-receita-admin"
                    >
                        R$ 0,00
                    </strong>
                </div>

                <div>
                    <span>
                        Comissão gerada
                    </span>

                    <strong
                        id="relatorio-financeiro-comissao-gerada-admin"
                    >
                        R$ 0,00
                    </strong>
                </div>

                <div>
                    <span>
                        Comissão paga
                    </span>

                    <strong
                        id="relatorio-financeiro-comissao-paga-admin"
                    >
                        R$ 0,00
                    </strong>
                </div>

                <div>
                    <span>
                        Comissão pendente
                    </span>

                    <strong
                        id="relatorio-financeiro-comissao-pendente-admin"
                    >
                        R$ 0,00
                    </strong>
                </div>

                <div>
                    <span>
                        Repasses pagos
                    </span>

                    <strong
                        id="relatorio-financeiro-repasses-admin"
                    >
                        R$ 0,00
                    </strong>

                    <small
                        id="relatorio-financeiro-repasses-quantidade-admin"
                    >
                        0 repasses pagos no período
                    </small>
                </div>

            </div>
        `;

        dashboard.insertBefore(
            bloco,
            financeiroEquipe
        );
    }

    definirPeriodoPadraoRelatorioFinanceiroAdmin();

    preencherProfissionaisRelatorioFinanceiroAdmin();

    aplicarVisibilidadeBlocosFinanceirosDinamicosAdmin();
}


window.carregarRelatorioFinanceiroPeriodoAdmin =
    carregarRelatorioFinanceiroPeriodoAdmin;

window.garantirRelatorioFinanceiroPeriodoAdmin =
    garantirRelatorioFinanceiroPeriodoAdmin;


document.addEventListener(
    "DOMContentLoaded",
    () => {
        window.setTimeout(
            async () => {
                garantirRelatorioFinanceiroPeriodoAdmin();

                await preencherProfissionaisRelatorioFinanceiroAdmin();

                await carregarRelatorioFinanceiroPeriodoAdmin();
            },
            700
        );
    }
);

/* ==========================================================
   EXPORTACAO_RELATORIO_FINANCEIRO_V1
   - imprimir / salvar PDF
   - exportar CSV
   - respeita filtros atuais do relatorio
   ========================================================== */


function escaparHtmlRelatorioFinanceiroAdmin(valor) {
    return String(
        valor ?? ""
    )
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}


function formatarDataRelatorioFinanceiroAdmin(valor) {
    if (!valor) {
        return "-";
    }

    const partes =
        String(valor)
            .slice(0, 10)
            .split("-");

    if (partes.length !== 3) {
        return String(valor);
    }

    return `${partes[2]}/${partes[1]}/${partes[0]}`;
}


function obterFiltrosRelatorioFinanceiroAdmin() {
    const inicio =
        document.getElementById(
            "relatorio-financeiro-data-inicio-admin"
        );

    const fim =
        document.getElementById(
            "relatorio-financeiro-data-fim-admin"
        );

    const profissional =
        document.getElementById(
            "relatorio-financeiro-profissional-admin"
        );

    if (
        !inicio
        || !fim
        || !profissional
    ) {
        throw new Error(
            "Os filtros do relatorio financeiro nao estao disponiveis."
        );
    }

    if (
        !inicio.value
        || !fim.value
    ) {
        throw new Error(
            "Informe a data inicial e a data final."
        );
    }

    if (
        inicio.value
        > fim.value
    ) {
        throw new Error(
            "A data inicial nao pode ser posterior a data final."
        );
    }

    return {
        data_inicio: inicio.value,
        data_fim: fim.value,
        profissional_nome:
            profissional.value || "",
    };
}


async function buscarRelatorioFinanceiroExportacaoAdmin() {
    const filtros =
        obterFiltrosRelatorioFinanceiroAdmin();

    const parametros =
        new URLSearchParams({
            data_inicio:
                filtros.data_inicio,

            data_fim:
                filtros.data_fim,
        });

    if (
        filtros.profissional_nome
    ) {
        parametros.set(
            "profissional_nome",
            filtros.profissional_nome
        );
    }

    const dados =
        await apiRequest(
            `/api/${tenantSlugLogado}/relatorio-financeiro?${parametros.toString()}`,
            {
                auth: true,
            }
        );

    return {
        filtros,
        dados,
    };
}


function gerarHtmlRelatorioFinanceiroAdmin(
    filtros,
    dados
) {
    const profissional =
        escaparHtmlRelatorioFinanceiroAdmin(
            filtros.profissional_nome
            || "Todos os profissionais"
        );

    const periodo =
        `${formatarDataRelatorioFinanceiroAdmin(
            filtros.data_inicio
        )} a ${formatarDataRelatorioFinanceiroAdmin(
            filtros.data_fim
        )}`;

    const receita =
        formatarMoeda(
            Number(
                dados?.receita_realizada
                || 0
            )
        );

    const comissaoGerada =
        formatarMoeda(
            Number(
                dados?.comissao_gerada
                || 0
            )
        );

    const comissaoPaga =
        formatarMoeda(
            Number(
                dados?.comissao_paga
                || 0
            )
        );

    const comissaoPendente =
        formatarMoeda(
            Number(
                dados?.comissao_pendente
                || 0
            )
        );

    const repasses =
        formatarMoeda(
            Number(
                dados?.total_repasses
                || 0
            )
        );

    const atendimentos =
        Number(
            dados?.quantidade_atendimentos
            || 0
        );

    const quantidadeRepasses =
        Number(
            dados?.quantidade_repasses
            || 0
        );

    return `
<!DOCTYPE html>
<html lang="pt-BR">

<head>
    <meta charset="UTF-8">

    <meta
        name="viewport"
        content="width=device-width, initial-scale=1.0"
    >

    <title>
        Relatório Financeiro - BitsAgenda OS
    </title>

    <style>
        * {
            box-sizing: border-box;
        }

        body {
            margin: 0;
            padding: 32px;
            background: #ffffff;
            color: #172033;
            font-family:
                Arial,
                Helvetica,
                sans-serif;
            font-size: 13px;
        }

        .documento {
            max-width: 900px;
            margin: 0 auto;
        }

        .cabecalho {
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            gap: 24px;

            padding-bottom: 20px;

            border-bottom:
                2px solid #0a192f;
        }

        .marca {
            color: #0a192f;
            font-size: 21px;
            font-weight: 800;
        }

        .marca span {
            display: block;
            margin-top: 5px;

            color: #66758e;

            font-size: 11px;
            font-weight: 500;
        }

        .cabecalho-info {
            text-align: right;
            color: #526078;
        }

        .titulo {
            margin: 30px 0 20px;
        }

        .titulo > span {
            display: block;

            margin-bottom: 6px;

            color: #66758e;

            font-size: 10px;
            font-weight: 700;

            letter-spacing: .08em;

            text-transform: uppercase;
        }

        .titulo h1 {
            margin: 0;

            color: #0a192f;

            font-size: 26px;
        }

        .filtros {
            display: grid;

            grid-template-columns:
                repeat(2, minmax(0, 1fr));

            gap: 12px;

            margin-bottom: 22px;
        }

        .filtros > div,
        .metricas > div {
            padding: 14px;

            border:
                1px solid #dce2ea;

            border-radius: 9px;
        }

        .filtros small,
        .metricas small {
            display: block;

            margin-bottom: 6px;

            color: #66758e;
        }

        .filtros strong {
            color: #172033;
        }

        .metricas {
            display: grid;

            grid-template-columns:
                repeat(3, minmax(0, 1fr));

            gap: 12px;
        }

        .metricas strong {
            display: block;

            color: #0a192f;

            font-size: 20px;
        }

        .metricas .destaque strong {
            color: #087f6a;
        }

        .observacao {
            margin-top: 26px;

            padding: 14px 16px;

            border-radius: 9px;

            background: #f5f7fa;

            color: #526078;

            line-height: 1.5;
        }

        .rodape {
            margin-top: 36px;

            padding-top: 18px;

            border-top:
                1px solid #dce2ea;

            color: #66758e;

            font-size: 10px;

            line-height: 1.5;
        }

        @media print {
            body {
                padding: 0;
            }

            .documento {
                max-width: none;
            }

            @page {
                margin: 16mm;
            }
        }

        @media (max-width: 700px) {
            body {
                padding: 16px;
            }

            .cabecalho {
                flex-direction: column;
            }

            .cabecalho-info {
                text-align: left;
            }

            .filtros,
            .metricas {
                grid-template-columns: 1fr;
            }
        }
    </style>
</head>

<body>

    <main class="documento">

        <header class="cabecalho">

            <div class="marca">
                BitsAgenda OS

                <span>
                    Produto Engenharia de Bits
                </span>
            </div>

            <div class="cabecalho-info">
                <strong>
                    Relatório financeiro
                </strong>

                <br>

                <span>
                    ${escaparHtmlRelatorioFinanceiroAdmin(
                        tenantSlugLogado
                        || "-"
                    )}
                </span>
            </div>

        </header>


        <section class="titulo">

            <span>
                Gestão financeira
            </span>

            <h1>
                Desempenho por período
            </h1>

        </section>


        <section class="filtros">

            <div>
                <small>
                    Período analisado
                </small>

                <strong>
                    ${periodo}
                </strong>
            </div>

            <div>
                <small>
                    Profissional
                </small>

                <strong>
                    ${profissional}
                </strong>
            </div>

        </section>


        <section class="metricas">

            <div>
                <small>
                    Atendimentos concluídos
                </small>

                <strong>
                    ${atendimentos}
                </strong>
            </div>


            <div class="destaque">
                <small>
                    Receita realizada
                </small>

                <strong>
                    ${receita}
                </strong>
            </div>


            <div>
                <small>
                    Comissão gerada
                </small>

                <strong>
                    ${comissaoGerada}
                </strong>
            </div>


            <div>
                <small>
                    Comissão paga
                </small>

                <strong>
                    ${comissaoPaga}
                </strong>
            </div>


            <div>
                <small>
                    Comissão pendente
                </small>

                <strong>
                    ${comissaoPendente}
                </strong>
            </div>


            <div>
                <small>
                    Repasses pagos
                </small>

                <strong>
                    ${repasses}
                </strong>

                <small>
                    ${quantidadeRepasses}
                    repasse${quantidadeRepasses === 1 ? "" : "s"}
                    no período
                </small>
            </div>

        </section>


        <div class="observacao">
            Receita e comissões consideram a data
            dos atendimentos concluídos no período.
            O total de repasses considera a data
            em que o pagamento foi registrado.
        </div>


        <footer class="rodape">
            Documento gerado pelo BitsAgenda OS.<br>
            Engenharia de Bits —
            engenhariadebits.com.br
        </footer>

    </main>

</body>
</html>
    `;
}


async function imprimirRelatorioFinanceiroAdmin() {
    if (!usuarioAdminPodeVerFinanceiroGeral()) {
        exibirMensagemAdmin(
            "Apenas o gestor pode exportar o relatorio financeiro.",
            "erro"
        );

        return;
    }

    /*
       A janela precisa ser aberta antes do await
       para reduzir bloqueios de popup.
    */
    const janela =
        window.open(
            "",
            "_blank"
        );

    if (!janela) {
        exibirMensagemAdmin(
            "O navegador bloqueou a janela de impressao. Libere pop-ups e tente novamente.",
            "erro"
        );

        return;
    }

    janela.document.write(`
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>Carregando relatório...</title>
        </head>
        <body
            style="
                font-family:Arial,sans-serif;
                padding:30px;
            "
        >
            Carregando relatório financeiro...
        </body>
        </html>
    `);

    janela.document.close();

    try {
        const {
            filtros,
            dados,
        } =
            await buscarRelatorioFinanceiroExportacaoAdmin();

        const html =
            gerarHtmlRelatorioFinanceiroAdmin(
                filtros,
                dados
            );

        janela.document.open();
        janela.document.write(html);
        janela.document.close();

        janela.focus();

        window.setTimeout(
            () => {
                janela.print();
            },
            350
        );

    }
    catch (erro) {
        janela.close();

        exibirMensagemAdmin(
            erro?.message
            || "Nao foi possivel gerar o relatorio.",
            "erro"
        );
    }
}


function escaparCelulaCsvRelatorioFinanceiroAdmin(
    valor
) {
    let texto =
        String(
            valor ?? ""
        );

    /*
       Protecao contra CSV/Formula Injection.
    */
    if (/^[=+\-@]/.test(texto)) {
        texto =
            "'" + texto;
    }

    texto =
        texto.replaceAll(
            '"',
            '""'
        );

    return `"${texto}"`;
}


async function exportarCsvRelatorioFinanceiroAdmin() {
    if (!usuarioAdminPodeVerFinanceiroGeral()) {
        exibirMensagemAdmin(
            "Apenas o gestor pode exportar o relatorio financeiro.",
            "erro"
        );

        return;
    }

    try {
        const {
            filtros,
            dados,
        } =
            await buscarRelatorioFinanceiroExportacaoAdmin();

        const linhas = [
            [
                "Periodo inicial",
                "Periodo final",
                "Profissional",
                "Atendimentos concluidos",
                "Receita realizada",
                "Comissao gerada",
                "Comissao paga",
                "Comissao pendente",
                "Quantidade de repasses",
                "Total de repasses",
            ],
            [
                filtros.data_inicio,
                filtros.data_fim,
                filtros.profissional_nome
                    || "Todos os profissionais",
                Number(
                    dados?.quantidade_atendimentos
                    || 0
                ),
                Number(
                    dados?.receita_realizada
                    || 0
                ).toFixed(2),
                Number(
                    dados?.comissao_gerada
                    || 0
                ).toFixed(2),
                Number(
                    dados?.comissao_paga
                    || 0
                ).toFixed(2),
                Number(
                    dados?.comissao_pendente
                    || 0
                ).toFixed(2),
                Number(
                    dados?.quantidade_repasses
                    || 0
                ),
                Number(
                    dados?.total_repasses
                    || 0
                ).toFixed(2),
            ],
        ];

        const csv =
            linhas
                .map(
                    (linha) =>
                        linha
                            .map(
                                escaparCelulaCsvRelatorioFinanceiroAdmin
                            )
                            .join(";")
                )
                .join("\r\n");

        const blob =
            new Blob(
                [
                    "\uFEFF",
                    csv,
                ],
                {
                    type:
                        "text/csv;charset=utf-8;",
                }
            );

        const url =
            URL.createObjectURL(
                blob
            );

        const profissionalArquivo =
            (
                filtros.profissional_nome
                || "todos"
            )
                .trim()
                .toLowerCase()
                .normalize("NFD")
                .replace(
                    /[\u0300-\u036f]/g,
                    ""
                )
                .replace(
                    /[^a-z0-9]+/g,
                    "-"
                )
                .replace(
                    /^-+|-+$/g,
                    ""
                )
            || "todos";

        const link =
            document.createElement(
                "a"
            );

        link.href = url;

        link.download =
            `relatorio-financeiro-${filtros.data_inicio}-a-${filtros.data_fim}-${profissionalArquivo}.csv`;

        document.body.appendChild(
            link
        );

        link.click();

        link.remove();

        URL.revokeObjectURL(
            url
        );

        exibirMensagemPainel(
            "Relatorio financeiro exportado em CSV."
        );

    }
    catch (erro) {
        exibirMensagemAdmin(
            erro?.message
            || "Nao foi possivel exportar o relatorio.",
            "erro"
        );
    }
}


function garantirAcoesExportacaoRelatorioFinanceiroAdmin() {
    const bloco =
        document.getElementById(
            "relatorio-financeiro-periodo-admin"
        );

    if (!bloco) {
        return;
    }

    if (
        document.getElementById(
            "acoes-exportacao-relatorio-financeiro-admin"
        )
    ) {
        return;
    }

    const metricas =
        bloco.querySelector(
            ".relatorio-financeiro-metricas-admin"
        );

    if (!metricas) {
        return;
    }

    const acoes =
        document.createElement(
            "div"
        );

    acoes.id =
        "acoes-exportacao-relatorio-financeiro-admin";

    acoes.className =
        "acoes-exportacao-relatorio-financeiro-admin";

    acoes.innerHTML = `
        <div>
            <span>
                Exportar relatório
            </span>

            <small>
                Use os filtros acima antes de gerar o arquivo.
            </small>
        </div>

        <div class="acoes-exportacao-relatorio-botoes-admin">

            <button
                type="button"
                class="btn-exportacao-relatorio-admin"
                onclick="imprimirRelatorioFinanceiroAdmin()"
            >
                🖨 Imprimir / Salvar PDF
            </button>

            <button
                type="button"
                class="btn-exportacao-relatorio-admin secundario"
                onclick="exportarCsvRelatorioFinanceiroAdmin()"
            >
                ⇩ Exportar CSV
            </button>

        </div>
    `;

    bloco.insertBefore(
        acoes,
        metricas
    );
}


/*
   Sempre que o bloco principal for garantido,
   garantimos tambem os controles de exportacao.
*/
const garantirRelatorioFinanceiroExportacaoOriginal =
    garantirRelatorioFinanceiroPeriodoAdmin;

garantirRelatorioFinanceiroPeriodoAdmin =
    function (...args) {

        const resultado =
            garantirRelatorioFinanceiroExportacaoOriginal(
                ...args
            );

        garantirAcoesExportacaoRelatorioFinanceiroAdmin();

        return resultado;
    };


window.garantirRelatorioFinanceiroPeriodoAdmin =
    garantirRelatorioFinanceiroPeriodoAdmin;

window.imprimirRelatorioFinanceiroAdmin =
    imprimirRelatorioFinanceiroAdmin;

window.exportarCsvRelatorioFinanceiroAdmin =
    exportarCsvRelatorioFinanceiroAdmin;

window.garantirAcoesExportacaoRelatorioFinanceiroAdmin =
    garantirAcoesExportacaoRelatorioFinanceiroAdmin;


document.addEventListener(
    "DOMContentLoaded",
    () => {

        window.setTimeout(
            () => {
                garantirAcoesExportacaoRelatorioFinanceiroAdmin();
            },
            1000
        );

        window.setTimeout(
            () => {
                garantirAcoesExportacaoRelatorioFinanceiroAdmin();
            },
            1600
        );
    }
);

/* ==========================================================
   DASHBOARD_FINANCEIRO_COMPARATIVO_V1

   Compara o periodo escolhido no relatorio financeiro
   com o periodo imediatamente anterior de mesma duracao.

   Exemplos:
   01/10 a 15/10 -> 16/09 a 30/09
   01/10 a 31/10 -> 31/08 a 30/09
   ========================================================== */


function criarDataLocalComparativoFinanceiroAdmin(
    valor
) {
    if (!valor) {
        return null;
    }

    const partes =
        String(valor)
            .slice(0, 10)
            .split("-")
            .map(Number);

    if (
        partes.length !== 3
        || partes.some(
            (parte) =>
                !Number.isFinite(parte)
        )
    ) {
        return null;
    }

    const [ano, mes, dia] =
        partes;

    const data =
        new Date(
            ano,
            mes - 1,
            dia,
            12,
            0,
            0,
            0
        );

    if (
        data.getFullYear() !== ano
        || data.getMonth() !== mes - 1
        || data.getDate() !== dia
    ) {
        return null;
    }

    return data;
}


function formatarDataInputComparativoFinanceiroAdmin(
    data
) {
    const ano =
        data.getFullYear();

    const mes =
        String(
            data.getMonth() + 1
        ).padStart(
            2,
            "0"
        );

    const dia =
        String(
            data.getDate()
        ).padStart(
            2,
            "0"
        );

    return `${ano}-${mes}-${dia}`;
}


function formatarDataCurtaComparativoFinanceiroAdmin(
    valor
) {
    const data =
        criarDataLocalComparativoFinanceiroAdmin(
            valor
        );

    if (!data) {
        return "-";
    }

    return new Intl.DateTimeFormat(
        "pt-BR",
        {
            day: "2-digit",
            month: "2-digit",
            year: "numeric",
        }
    ).format(data);
}


function obterPeriodoAnteriorComparativoFinanceiroAdmin(
    dataInicio,
    dataFim
) {
    const inicio =
        criarDataLocalComparativoFinanceiroAdmin(
            dataInicio
        );

    const fim =
        criarDataLocalComparativoFinanceiroAdmin(
            dataFim
        );

    if (
        !inicio
        || !fim
        || inicio > fim
    ) {
        throw new Error(
            "Periodo atual invalido para comparacao."
        );
    }

    const milissegundosDia =
        24 * 60 * 60 * 1000;

    const quantidadeDias =
        Math.round(
            (
                fim.getTime()
                - inicio.getTime()
            )
            / milissegundosDia
        )
        + 1;

    const fimAnterior =
        new Date(
            inicio.getFullYear(),
            inicio.getMonth(),
            inicio.getDate() - 1,
            12,
            0,
            0,
            0
        );

    const inicioAnterior =
        new Date(
            fimAnterior.getFullYear(),
            fimAnterior.getMonth(),
            fimAnterior.getDate()
                - quantidadeDias
                + 1,
            12,
            0,
            0,
            0
        );

    return {
        data_inicio:
            formatarDataInputComparativoFinanceiroAdmin(
                inicioAnterior
            ),

        data_fim:
            formatarDataInputComparativoFinanceiroAdmin(
                fimAnterior
            ),

        quantidade_dias:
            quantidadeDias,
    };
}


function calcularVariacaoComparativoFinanceiroAdmin(
    atual,
    anterior
) {
    const valorAtual =
        Number(
            atual || 0
        );

    const valorAnterior =
        Number(
            anterior || 0
        );

    if (
        valorAnterior === 0
        && valorAtual === 0
    ) {
        return {
            percentual: 0,
            tipo: "neutro",
            simbolo: "—",
            texto: "0,0%",
        };
    }

    if (
        valorAnterior === 0
        && valorAtual > 0
    ) {
        return {
            percentual: null,
            tipo: "subida",
            simbolo: "↑",
            texto: "novo resultado",
        };
    }

    const percentual =
        (
            (
                valorAtual
                - valorAnterior
            )
            / Math.abs(
                valorAnterior
            )
        )
        * 100;

    if (
        Math.abs(
            percentual
        ) < 0.05
    ) {
        return {
            percentual: 0,
            tipo: "neutro",
            simbolo: "—",
            texto: "0,0%",
        };
    }

    return {
        percentual,
        tipo:
            percentual > 0
                ? "subida"
                : "queda",

        simbolo:
            percentual > 0
                ? "↑"
                : "↓",

        texto:
            `${Math.abs(
                percentual
            ).toLocaleString(
                "pt-BR",
                {
                    minimumFractionDigits: 1,
                    maximumFractionDigits: 1,
                }
            )}%`,
    };
}


function calcularTicketMedioComparativoFinanceiroAdmin(
    dados
) {
    const receita =
        Number(
            dados?.receita_realizada
            || 0
        );

    const atendimentos =
        Number(
            dados?.quantidade_atendimentos
            || 0
        );

    if (
        atendimentos <= 0
    ) {
        return 0;
    }

    return (
        receita
        / atendimentos
    );
}


async function buscarPeriodoComparativoFinanceiroAdmin(
    dataInicio,
    dataFim,
    profissionalNome = ""
) {
    const parametros =
        new URLSearchParams({
            data_inicio:
                dataInicio,

            data_fim:
                dataFim,
        });

    if (
        profissionalNome
    ) {
        parametros.set(
            "profissional_nome",
            profissionalNome
        );
    }

    return apiRequest(
        `/api/${tenantSlugLogado}/relatorio-financeiro?${parametros.toString()}`,
        {
            auth: true,
        }
    );
}


function criarHtmlVariacaoComparativoFinanceiroAdmin(
    variacao
) {
    return `
        <span
            class="
                comparativo-financeiro-variacao-admin
                ${variacao.tipo}
            "
        >
            <b>
                ${variacao.simbolo}
            </b>

            ${variacao.texto}
            vs período anterior
        </span>
    `;
}


function atualizarCardComparativoFinanceiroAdmin(
    nome,
    atual,
    anterior,
    formatador
) {
    const valorAtual =
        document.getElementById(
            `comparativo-${nome}-atual-admin`
        );

    const valorAnterior =
        document.getElementById(
            `comparativo-${nome}-anterior-admin`
        );

    const variacaoContainer =
        document.getElementById(
            `comparativo-${nome}-variacao-admin`
        );

    if (
        !valorAtual
        || !valorAnterior
        || !variacaoContainer
    ) {
        return;
    }

    valorAtual.textContent =
        formatador(
            atual
        );

    valorAnterior.textContent =
        `Anterior: ${formatador(
            anterior
        )}`;

    const variacao =
        calcularVariacaoComparativoFinanceiroAdmin(
            atual,
            anterior
        );

    variacaoContainer.innerHTML =
        criarHtmlVariacaoComparativoFinanceiroAdmin(
            variacao
        );
}


function renderizarDashboardComparativoFinanceiroAdmin(
    atual,
    anterior,
    periodoAnterior
) {
    const subtitulo =
        document.getElementById(
            "comparativo-financeiro-periodo-anterior-admin"
        );

    if (subtitulo) {
        subtitulo.textContent =
            `Comparando com ${formatarDataCurtaComparativoFinanceiroAdmin(
                periodoAnterior.data_inicio
            )} a ${formatarDataCurtaComparativoFinanceiroAdmin(
                periodoAnterior.data_fim
            )}.`;
    }

    atualizarCardComparativoFinanceiroAdmin(
        "receita",
        Number(
            atual?.receita_realizada
            || 0
        ),
        Number(
            anterior?.receita_realizada
            || 0
        ),
        (valor) =>
            formatarMoeda(
                Number(
                    valor || 0
                )
            )
    );

    atualizarCardComparativoFinanceiroAdmin(
        "atendimentos",
        Number(
            atual?.quantidade_atendimentos
            || 0
        ),
        Number(
            anterior?.quantidade_atendimentos
            || 0
        ),
        (valor) =>
            String(
                Number(
                    valor || 0
                )
            )
    );

    const ticketAtual =
        calcularTicketMedioComparativoFinanceiroAdmin(
            atual
        );

    const ticketAnterior =
        calcularTicketMedioComparativoFinanceiroAdmin(
            anterior
        );

    atualizarCardComparativoFinanceiroAdmin(
        "ticket",
        ticketAtual,
        ticketAnterior,
        (valor) =>
            formatarMoeda(
                Number(
                    valor || 0
                )
            )
    );

    atualizarCardComparativoFinanceiroAdmin(
        "comissao",
        Number(
            atual?.comissao_gerada
            || 0
        ),
        Number(
            anterior?.comissao_gerada
            || 0
        ),
        (valor) =>
            formatarMoeda(
                Number(
                    valor || 0
                )
            )
    );

    /*
       Reaplica a privacidade depois que os valores
       comparativos foram atualizados.
    */
    if (
        typeof atualizarPrivacidadeFinanceiroCompletaAdmin
        === "function"
    ) {
        atualizarPrivacidadeFinanceiroCompletaAdmin();
    }
    else if (
        typeof aplicarPrivacidadeFinanceiroAdmin
        === "function"
    ) {
        aplicarPrivacidadeFinanceiroAdmin();
    }
}


function renderizarErroDashboardComparativoFinanceiroAdmin(
    mensagem
) {
    const status =
        document.getElementById(
            "comparativo-financeiro-status-admin"
        );

    if (!status) {
        return;
    }

    status.textContent =
        mensagem
        || "Não foi possível carregar a comparação.";

    status.hidden = false;
}


function limparErroDashboardComparativoFinanceiroAdmin() {
    const status =
        document.getElementById(
            "comparativo-financeiro-status-admin"
        );

    if (!status) {
        return;
    }

    status.hidden = true;
    status.textContent = "";
}


async function carregarDashboardComparativoFinanceiroAdmin() {
    if (
        !usuarioAdminPodeVerFinanceiroGeral()
    ) {
        return;
    }

    const inicio =
        document.getElementById(
            "relatorio-financeiro-data-inicio-admin"
        );

    const fim =
        document.getElementById(
            "relatorio-financeiro-data-fim-admin"
        );

    const profissional =
        document.getElementById(
            "relatorio-financeiro-profissional-admin"
        );

    if (
        !inicio
        || !fim
        || !profissional
        || !inicio.value
        || !fim.value
    ) {
        return;
    }

    if (
        inicio.value
        > fim.value
    ) {
        return;
    }

    limparErroDashboardComparativoFinanceiroAdmin();

    const carregando =
        document.getElementById(
            "comparativo-financeiro-carregando-admin"
        );

    if (carregando) {
        carregando.hidden =
            false;
    }

    try {
        const periodoAnterior =
            obterPeriodoAnteriorComparativoFinanceiroAdmin(
                inicio.value,
                fim.value
            );

        /*
           Buscamos os dois períodos diretamente na mesma API
           para garantir consistência com o relatório principal.
        */
        const [
            dadosAtual,
            dadosAnterior,
        ] =
            await Promise.all([
                buscarPeriodoComparativoFinanceiroAdmin(
                    inicio.value,
                    fim.value,
                    profissional.value
                ),

                buscarPeriodoComparativoFinanceiroAdmin(
                    periodoAnterior.data_inicio,
                    periodoAnterior.data_fim,
                    profissional.value
                ),
            ]);

        renderizarDashboardComparativoFinanceiroAdmin(
            dadosAtual,
            dadosAnterior,
            periodoAnterior
        );

    }
    catch (erro) {
        console.error(
            "Erro ao carregar comparativo financeiro:",
            erro
        );

        renderizarErroDashboardComparativoFinanceiroAdmin(
            erro?.message
            || "Não foi possível carregar a comparação financeira."
        );
    }
    finally {
        if (carregando) {
            carregando.hidden =
                true;
        }
    }
}


function garantirDashboardComparativoFinanceiroAdmin() {
    if (
        !usuarioAdminPodeVerFinanceiroGeral()
    ) {
        const comparativoExistente =
            document.getElementById(
                "dashboard-comparativo-financeiro-admin"
            );

        if (comparativoExistente) {
            comparativoExistente.hidden = true;
            comparativoExistente.setAttribute(
                "aria-hidden",
                "true"
            );
        }

        return;
    }

    const relatorio =
        document.getElementById(
            "relatorio-financeiro-periodo-admin"
        );

    if (!relatorio) {
        return;
    }

    if (
        document.getElementById(
            "dashboard-comparativo-financeiro-admin"
        )
    ) {
        return;
    }

    const metricas =
        relatorio.querySelector(
            ".relatorio-financeiro-metricas-admin"
        );

    if (!metricas) {
        return;
    }

    const comparativo =
        document.createElement(
            "section"
        );

    comparativo.id =
        "dashboard-comparativo-financeiro-admin";

    comparativo.className =
        "dashboard-comparativo-financeiro-admin";

    comparativo.innerHTML = `
        <div class="comparativo-financeiro-topo-admin">

            <div>
                <span>
                    Desempenho comparativo
                </span>

                <h4>
                    Atual x período anterior
                </h4>

                <small
                    id="comparativo-financeiro-periodo-anterior-admin"
                >
                    Calculando período anterior...
                </small>
            </div>

            <div
                id="comparativo-financeiro-carregando-admin"
                class="comparativo-financeiro-carregando-admin"
                hidden
            >
                Atualizando...
            </div>

        </div>


        <div
            id="comparativo-financeiro-status-admin"
            class="comparativo-financeiro-status-admin"
            hidden
        ></div>


        <div class="comparativo-financeiro-grid-admin">

            <article
                class="comparativo-financeiro-card-admin"
            >
                <span>
                    Receita realizada
                </span>

                <strong
                    id="comparativo-receita-atual-admin"
                >
                    R$ 0,00
                </strong>

                <small
                    id="comparativo-receita-anterior-admin"
                >
                    Anterior: R$ 0,00
                </small>

                <div
                    id="comparativo-receita-variacao-admin"
                ></div>
            </article>


            <article
                class="comparativo-financeiro-card-admin"
            >
                <span>
                    Atendimentos concluídos
                </span>

                <strong
                    id="comparativo-atendimentos-atual-admin"
                >
                    0
                </strong>

                <small
                    id="comparativo-atendimentos-anterior-admin"
                >
                    Anterior: 0
                </small>

                <div
                    id="comparativo-atendimentos-variacao-admin"
                ></div>
            </article>


            <article
                class="comparativo-financeiro-card-admin"
            >
                <span>
                    Ticket médio
                </span>

                <strong
                    id="comparativo-ticket-atual-admin"
                >
                    R$ 0,00
                </strong>

                <small
                    id="comparativo-ticket-anterior-admin"
                >
                    Anterior: R$ 0,00
                </small>

                <div
                    id="comparativo-ticket-variacao-admin"
                ></div>
            </article>


            <article
                class="comparativo-financeiro-card-admin"
            >
                <span>
                    Comissão gerada
                </span>

                <strong
                    id="comparativo-comissao-atual-admin"
                >
                    R$ 0,00
                </strong>

                <small
                    id="comparativo-comissao-anterior-admin"
                >
                    Anterior: R$ 0,00
                </small>

                <div
                    id="comparativo-comissao-variacao-admin"
                ></div>
            </article>

        </div>
    `;

    metricas.after(
        comparativo
    );
}


/*
   Ao garantir o relatório principal,
   garantimos também o comparativo.
*/
const garantirRelatorioFinanceiroComparativoOriginal =
    garantirRelatorioFinanceiroPeriodoAdmin;

garantirRelatorioFinanceiroPeriodoAdmin =
    function (...args) {
        const resultado =
            garantirRelatorioFinanceiroComparativoOriginal(
                ...args
            );

        garantirDashboardComparativoFinanceiroAdmin();

        return resultado;
    };


/*
   Quando o usuário atualiza o relatório,
   atualizamos também a comparação.
*/
const carregarRelatorioFinanceiroComparativoOriginal =
    carregarRelatorioFinanceiroPeriodoAdmin;

carregarRelatorioFinanceiroPeriodoAdmin =
    async function (...args) {
        const resultado =
            await carregarRelatorioFinanceiroComparativoOriginal(
                ...args
            );

        garantirDashboardComparativoFinanceiroAdmin();

        await carregarDashboardComparativoFinanceiroAdmin();

        return resultado;
    };


window.garantirRelatorioFinanceiroPeriodoAdmin =
    garantirRelatorioFinanceiroPeriodoAdmin;

window.carregarRelatorioFinanceiroPeriodoAdmin =
    carregarRelatorioFinanceiroPeriodoAdmin;

window.garantirDashboardComparativoFinanceiroAdmin =
    garantirDashboardComparativoFinanceiroAdmin;

window.carregarDashboardComparativoFinanceiroAdmin =
    carregarDashboardComparativoFinanceiroAdmin;


document.addEventListener(
    "DOMContentLoaded",
    () => {
        window.setTimeout(
            async () => {
                garantirDashboardComparativoFinanceiroAdmin();

                await carregarDashboardComparativoFinanceiroAdmin();
            },
            1800
        );
    }
);

/* ==========================================================
   COMPARATIVO_FINANCEIRO_PERIODO_V2

   Adiciona filtros de periodo diretamente no comparativo
   e mantem sincronizacao com o relatorio financeiro principal.
   ========================================================== */


function sincronizarPeriodoComparativoFinanceiroAdmin() {
    const inicioPrincipal =
        document.getElementById(
            "relatorio-financeiro-data-inicio-admin"
        );

    const fimPrincipal =
        document.getElementById(
            "relatorio-financeiro-data-fim-admin"
        );

    const inicioComparativo =
        document.getElementById(
            "comparativo-financeiro-data-inicio-admin"
        );

    const fimComparativo =
        document.getElementById(
            "comparativo-financeiro-data-fim-admin"
        );

    if (
        !inicioPrincipal
        || !fimPrincipal
        || !inicioComparativo
        || !fimComparativo
    ) {
        return;
    }

    inicioComparativo.value =
        inicioPrincipal.value || "";

    fimComparativo.value =
        fimPrincipal.value || "";
}


async function aplicarPeriodoComparativoFinanceiroAdmin() {
    const inicioPrincipal =
        document.getElementById(
            "relatorio-financeiro-data-inicio-admin"
        );

    const fimPrincipal =
        document.getElementById(
            "relatorio-financeiro-data-fim-admin"
        );

    const inicioComparativo =
        document.getElementById(
            "comparativo-financeiro-data-inicio-admin"
        );

    const fimComparativo =
        document.getElementById(
            "comparativo-financeiro-data-fim-admin"
        );

    if (
        !inicioPrincipal
        || !fimPrincipal
        || !inicioComparativo
        || !fimComparativo
    ) {
        return;
    }

    if (
        !inicioComparativo.value
        || !fimComparativo.value
    ) {
        exibirMensagemAdmin(
            "Informe a data inicial e a data final.",
            "erro"
        );

        return;
    }

    if (
        inicioComparativo.value
        > fimComparativo.value
    ) {
        exibirMensagemAdmin(
            "A data inicial nao pode ser posterior a data final.",
            "erro"
        );

        return;
    }

    inicioPrincipal.value =
        inicioComparativo.value;

    fimPrincipal.value =
        fimComparativo.value;

    /*
       O relatorio principal já atualiza também
       o dashboard comparativo por meio do wrapper V1.
    */
    await carregarRelatorioFinanceiroPeriodoAdmin();
}


function garantirPeriodoComparativoFinanceiroAdmin() {
    const comparativo =
        document.getElementById(
            "dashboard-comparativo-financeiro-admin"
        );

    if (!comparativo) {
        return;
    }

    if (
        document.getElementById(
            "comparativo-financeiro-periodo-controles-admin"
        )
    ) {
        sincronizarPeriodoComparativoFinanceiroAdmin();
        return;
    }

    const topo =
        comparativo.querySelector(
            ".comparativo-financeiro-topo-admin"
        );

    if (!topo) {
        return;
    }

    const controles =
        document.createElement(
            "div"
        );

    controles.id =
        "comparativo-financeiro-periodo-controles-admin";

    controles.className =
        "comparativo-financeiro-periodo-controles-admin";

    controles.innerHTML = `
        <div class="comparativo-financeiro-periodo-titulo-admin">
            <span>
                Período atual
            </span>

            <small>
                Escolha o intervalo que deseja comparar.
            </small>
        </div>

        <div class="comparativo-financeiro-periodo-campos-admin">

            <label>
                <span>
                    Data inicial
                </span>

                <input
                    type="date"
                    id="comparativo-financeiro-data-inicio-admin"
                >
            </label>

            <label>
                <span>
                    Data final
                </span>

                <input
                    type="date"
                    id="comparativo-financeiro-data-fim-admin"
                >
            </label>

            <button
                type="button"
                id="btn-aplicar-periodo-comparativo-financeiro-admin"
                onclick="aplicarPeriodoComparativoFinanceiroAdmin()"
            >
                Aplicar período
            </button>

        </div>
    `;

    topo.after(
        controles
    );

    sincronizarPeriodoComparativoFinanceiroAdmin();
}


/*
   Quando o periodo do relatorio principal mudar,
   refletimos no comparativo.
*/
function prepararSincronizacaoPeriodoComparativoFinanceiroAdmin() {
    const inicio =
        document.getElementById(
            "relatorio-financeiro-data-inicio-admin"
        );

    const fim =
        document.getElementById(
            "relatorio-financeiro-data-fim-admin"
        );

    [inicio, fim].forEach(
        (campo) => {
            if (!campo) {
                return;
            }

            campo.addEventListener(
                "change",
                sincronizarPeriodoComparativoFinanceiroAdmin
            );

            campo.addEventListener(
                "input",
                sincronizarPeriodoComparativoFinanceiroAdmin
            );
        }
    );
}


/*
   Acrescentamos os controles sempre que o comparativo existir.
*/
const garantirDashboardComparativoPeriodoOriginal =
    garantirDashboardComparativoFinanceiroAdmin;

garantirDashboardComparativoFinanceiroAdmin =
    function (...args) {
        const resultado =
            garantirDashboardComparativoPeriodoOriginal(
                ...args
            );

        garantirPeriodoComparativoFinanceiroAdmin();

        return resultado;
    };


window.garantirDashboardComparativoFinanceiroAdmin =
    garantirDashboardComparativoFinanceiroAdmin;

window.garantirPeriodoComparativoFinanceiroAdmin =
    garantirPeriodoComparativoFinanceiroAdmin;

window.sincronizarPeriodoComparativoFinanceiroAdmin =
    sincronizarPeriodoComparativoFinanceiroAdmin;

window.aplicarPeriodoComparativoFinanceiroAdmin =
    aplicarPeriodoComparativoFinanceiroAdmin;


document.addEventListener(
    "DOMContentLoaded",
    () => {

        window.setTimeout(
            () => {
                garantirPeriodoComparativoFinanceiroAdmin();
                prepararSincronizacaoPeriodoComparativoFinanceiroAdmin();
                sincronizarPeriodoComparativoFinanceiroAdmin();
            },
            2000
        );

    }
);

/* ==========================================================
   FECHAMENTO_DATA_ATENDIMENTO_V4

   Regra oficial para fechamento:
   utiliza a data real do atendimento.
   ========================================================== */

obterDataComissaoRepassePeriodoAdmin =
    function (
        comissao
    ) {
        const valor =
            String(
                comissao?.data_atendimento
                || ""
            ).trim();

        if (!valor) {
            return "";
        }

        return valor.slice(
            0,
            10
        );
    };


window.obterDataComissaoRepassePeriodoAdmin =
    obterDataComissaoRepassePeriodoAdmin;
