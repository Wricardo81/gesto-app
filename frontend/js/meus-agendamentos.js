let tenantSlug = "";
let telefoneAtual = "";
let tokenVerificacaoCliente = null;
let desafioVerificacaoCliente = null;
let telefoneVerificacaoCliente = "";
let solicitacaoOtpEmAndamento = false;
let versaoAutenticacaoCliente = 0;
let codigoSelecionadoParaCancelar = "";
let codigoSelecionadoParaReagendar = "";
let horarioSelecionadoParaReagendar = "";
let codigoSelecionadoParaAvaliar = "";
let notaSelecionadaAvaliacao = 0;
let agendamentosPorCodigo = new Map();
let reagendamentoEmAndamento = false;
let elementoFocoAntesReagendamento = null;


function obterTenantDaUrl() {
    const params = new URLSearchParams(
        window.location.search
    );

    const tenantUrl = (
        params.get("tenant")
        || ""
    ).trim();

    if (tenantUrl) {
        localStorage.setItem(
            "bitsagenda_cliente_tenant",
            tenantUrl
        );

        return tenantUrl;
    }

    return (
        localStorage.getItem("bitsagenda_cliente_tenant")
        || ""
    ).trim();
}


function normalizarTelefone(telefone) {
    return String(telefone || "").replace(/\D/g, "");
}


function formatarMoeda(valor) {
    return Number(valor || 0).toLocaleString(
        "pt-BR",
        {
            style: "currency",
            currency: "BRL",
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


function traduzirStatus(status) {
    const mapa = {
        confirmado: "Confirmado",
        concluido: "Concluído",
        cancelado: "Cancelado",
        faltou: "Faltou",
    };

    return mapa[status] || "Confirmado";
}


function classeStatus(status) {
    const mapa = {
        confirmado: "status-confirmado",
        concluido: "status-concluido",
        cancelado: "status-cancelado",
        faltou: "status-faltou",
    };

    return mapa[status] || "status-confirmado";
}


function exibirMensagem(texto, tipo = "sucesso") {
    const mensagem = document.getElementById("mensagem");

    mensagem.textContent = texto;
    mensagem.className = `mensagem ${tipo}`;
}


function limparMensagem() {
    const mensagem = document.getElementById("mensagem");

    mensagem.textContent = "";
    mensagem.className = "mensagem";
}


async function carregarConfiguracaoVisual() {
    if (!tenantSlug) {
        return;
    }

    try {
        const config = await apiRequest(
            `/api/${tenantSlug}/configuracoes`
        );

        const nome = config.nome_publico || tenantSlug;
        const logoUrl = config.logo_url || "";

        document.title = `${nome} | Meus Agendamentos`;

        document.getElementById("nome-estabelecimento").textContent =
            nome;

        const linkVoltar = document.getElementById(
            "link-voltar-agendamento"
        );

        linkVoltar.href = `./agendamento.html?tenant=${tenantSlug}`;

        const logoBox = document.getElementById("marca-logo");

        if (logoUrl) {
            logoBox.innerHTML = `
                <img
                    src="${logoUrl}"
                    alt="${nome}"
                    onerror="this.parentElement.textContent='G';"
                >
            `;
        }

        if (config.cor_fundo) {
            document.documentElement.style.setProperty(
                "--cor-fundo",
                config.cor_fundo
            );
        }

        if (config.cor_tema) {
            document.documentElement.style.setProperty(
                "--cor-destaque",
                config.cor_tema
            );
        }

        // BITSAGENDA CONTRASTE MEUS AGENDAMENTOS 22E9
        const motorContraste = globalThis.BitsAgendaContraste;

        if (motorContraste) {
            const raiz = document.documentElement;
            const estilos = getComputedStyle(raiz);

            const destaque = estilos
                .getPropertyValue("--cor-destaque").trim();

            const fundo = estilos
                .getPropertyValue("--cor-fundo").trim();

            const textoBotao =
                motorContraste.corTextoLegivel(destaque);

            const textoFundo =
                motorContraste.corTextoLegivel(fundo);

            if (textoBotao) {
                raiz.style.setProperty(
                    "--bits-texto-sobre-destaque",
                    textoBotao
                );
            }

            if (textoFundo) {
                raiz.style.setProperty(
                    "--bits-texto-sobre-fundo",
                    textoFundo
                );

                const contrasteDestaque =
                    motorContraste.razaoContraste(destaque, fundo);

                const corLink =
                    contrasteDestaque !== null &&
                    contrasteDestaque >= 4.5
                        ? destaque
                        : textoFundo;

                raiz.style.setProperty(
                    "--bits-cor-link-fundo",
                    corLink
                );
            }
        }

    } catch (erro) {
        console.warn(
            "Não foi possível carregar identidade visual:",
            erro
        );
    }
}


function obterTimestampAgendamento(agendamento) {
    const data = String(
        agendamento?.data || ""
    ).trim();

    const horario = String(
        agendamento?.horario || "00:00"
    ).trim();

    if (!data) {
        return 0;
    }

    const horarioNormalizado = (
        horario.length === 5
            ? `${horario}:00`
            : horario
    );

    const timestamp = Date.parse(
        `${data}T${horarioNormalizado}`
    );

    return Number.isNaN(timestamp)
        ? 0
        : timestamp;
}


function agendamentoEhFuturoConfirmado(agendamento) {
    const status = String(
        agendamento?.status || "confirmado"
    ).toLowerCase();

    if (status !== "confirmado") {
        return false;
    }

    const timestamp = obterTimestampAgendamento(
        agendamento
    );

    return Boolean(
        timestamp
        && timestamp >= Date.now()
    );
}


function criarUrlNovoAgendamentoCliente() {
    return (
        `./agendamento.html?tenant=${encodeURIComponent(tenantSlug)}`
    );
}


function criarHtmlAcoesAgendamentoCliente(
    agendamento,
    status,
    podeCancelar,
    codigoPublico
) {
    const statusNormalizado = String(
        status || "confirmado"
    ).toLowerCase();

    const podeReagendar = Boolean(
        agendamento?.pode_reagendar
    );

    const acoes = [];

    const presencaConfirmada = Boolean(
        agendamento?.confirmado_cliente_em
    );

    const agendamentoFuturo = (
        agendamentoEhFuturoConfirmado(
            agendamento
        )
    );

    if (
        statusNormalizado === "confirmado"
        && agendamentoFuturo
        && codigoPublico
    ) {
        if (presencaConfirmada) {
            acoes.push(`
                <span class="presenca-confirmada-cliente">
                    &#10003; Presen&ccedil;a confirmada
                </span>
            `);
        }
        else {
            acoes.push(`
                <button
                    type="button"
                    class="btn-confirmar-presenca-cliente"
                    onclick="confirmarPresencaCliente('${codigoPublico}', this)"
                >
                    Confirmar presen&ccedil;a
                </button>
            `);
        }
    }

    if (
        statusNormalizado === "confirmado"
        && podeReagendar
        && codigoPublico
    ) {
        acoes.push(`
            <button
                type="button"
                class="btn-reagendar-cliente"
                onclick="abrirModalReagendamento('${codigoPublico}')"
            >
                Reagendar
            </button>
        `);
    }

    if (
        statusNormalizado === "confirmado"
        && podeCancelar
        && codigoPublico
    ) {
        acoes.push(`
            <button
                type="button"
                class="btn-cancelar-cliente"
                onclick="abrirModalCancelamento('${codigoPublico}')"
            >
                Cancelar agendamento
            </button>
        `);
    }

    if (
        statusNormalizado === "concluido"
        && agendamento?.pode_avaliar
        && codigoPublico
    ) {
        acoes.push(`
            <button
                type="button"
                class="btn-avaliar-atendimento"
                onclick="abrirModalAvaliacao('${codigoPublico}')"
            >
                Avaliar atendimento
            </button>
        `);
    }

    if (
        statusNormalizado === "concluido"
        && agendamento?.avaliacao
    ) {
        const notaAvaliacao = Number(
            agendamento.avaliacao.nota || 0
        );

        acoes.push(`
            <span class="avaliacao-realizada">
                Avaliado &middot; ${notaAvaliacao}/5
            </span>
        `);
    }

    if (statusNormalizado === "concluido") {
        acoes.push(`
            <a
                href="${criarUrlNovoAgendamentoCliente()}"
                class="btn-repetir-agendamento"
            >
                Agendar novamente
            </a>
        `);
    }

    if (
        statusNormalizado === "cancelado"
        || statusNormalizado === "faltou"
    ) {
        acoes.push(`
            <a
                href="${criarUrlNovoAgendamentoCliente()}"
                class="btn-repetir-agendamento"
            >
                Novo agendamento
            </a>
        `);
    }

    return acoes.join("");
}

function criarTextoPoliticaAgendamentoCliente(
    agendamento,
    status,
    podeCancelar
) {
    const statusNormalizado = String(
        status || "confirmado"
    ).toLowerCase();

    if (
        statusNormalizado === "confirmado"
        && podeCancelar
    ) {
        return `
            <span class="politica-icone" aria-hidden="true">
                &#10003;
            </span>

            <span>
                Cancelamento online ainda dispon&iacute;vel
                para este agendamento.
            </span>
        `;
    }

    if (statusNormalizado === "confirmado") {
        return `
            <span class="politica-icone" aria-hidden="true">
                &#8226;
            </span>

            <span>
                A janela de cancelamento online
                n&atilde;o est&aacute; mais dispon&iacute;vel.
            </span>
        `;
    }

    if (statusNormalizado === "concluido") {
        return `
            <span class="politica-icone" aria-hidden="true">
                &#10003;
            </span>

            <span>
                Atendimento conclu&iacute;do.
                Voc&ecirc; pode agendar novamente.
            </span>
        `;
    }

    if (statusNormalizado === "cancelado") {
        return `
            <span class="politica-icone" aria-hidden="true">
                &#215;
            </span>

            <span>
                Este agendamento foi cancelado.
            </span>
        `;
    }

    if (statusNormalizado === "faltou") {
        return `
            <span class="politica-icone" aria-hidden="true">
                !
            </span>

            <span>
                Este atendimento foi registrado como falta.
            </span>
        `;
    }

    return `
        <span class="politica-icone" aria-hidden="true">
            &#8226;
        </span>

        <span>
            ${
                agendamento.motivo
                || "Consulte o estabelecimento para mais informa&ccedil;&otilde;es."
            }
        </span>
    `;
}


function criarHtmlCardAgendamento(
    agendamento,
    destaque = false
) {
    const status = (
        agendamento.status
        || "confirmado"
    );

    const podeCancelar = Boolean(
        agendamento.pode_cancelar
    );

    const codigoPublico = (
        agendamento.codigo_publico
        || ""
    );

    const classeDestaque = destaque
        ? " agendamento-card-destaque"
        : "";

    const acoes = criarHtmlAcoesAgendamentoCliente(
        agendamento,
        status,
        podeCancelar,
        codigoPublico
    );

    const politica = criarTextoPoliticaAgendamentoCliente(
        agendamento,
        status,
        podeCancelar
    );

    return `
        <article class="agendamento-card${classeDestaque}">
            <div class="agendamento-topo">
                <div class="agendamento-identidade">
                    ${
                        destaque
                            ? '<span class="card-kicker">Seu pr&oacute;ximo hor&aacute;rio</span>'
                            : ""
                    }

                    <h3>
                        ${agendamento.servico || "-"}
                    </h3>

                    <div class="agendamento-data-destaque">
                        <span class="agendamento-data-principal">
                            ${formatarDataBR(agendamento.data)}
                        </span>

                        <span
                            class="agendamento-horario-principal"
                        >
                            ${agendamento.horario || "-"}
                        </span>
                    </div>
                </div>

                <span class="badge-status ${classeStatus(status)}">
                    ${traduzirStatus(status)}
                </span>
            </div>

            <div class="dados-grid">
                <div class="dado">
                    <small>Profissional</small>

                    <strong>
                        ${agendamento.profissional || "-"}
                    </strong>
                </div>

                <div class="dado">
                    <small>Valor</small>

                    <strong>
                        ${formatarMoeda(agendamento.valor)}
                    </strong>
                </div>

                <div class="dado">
                    <small>C&oacute;digo</small>

                    <strong>
                        ${codigoPublico || "Indispon&iacute;vel"}
                    </strong>
                </div>
            </div>

            <div class="politica-agendamento">
                ${politica}
            </div>

            ${
                agendamento.motivo_cancelamento
                    ? `
                        <div class="motivo-cancelamento-cliente">
                            <small>
                                Motivo do cancelamento
                            </small>

                            <strong>
                                ${agendamento.motivo_cancelamento}
                            </strong>
                        </div>
                    `
                    : ""
            }

            ${
                acoes
                    ? `
                        <div class="acoes-card">
                            ${acoes}
                        </div>
                    `
                    : ""
            }
        </article>
    `;
}

function classificarAgendamentoCliente(
    agendamento,
    proximoDestacado
) {
    if (agendamento === proximoDestacado) {
        return "destaque";
    }

    const status = String(
        agendamento?.status || "confirmado"
    ).toLowerCase();

    const timestamp = obterTimestampAgendamento(
        agendamento
    );

    if (
        status === "confirmado"
        && timestamp
        && timestamp >= Date.now()
    ) {
        return "proximos";
    }

    if (status === "concluido") {
        return "concluidos";
    }

    if (
        status === "cancelado"
        || status === "faltou"
    ) {
        return "cancelados";
    }

    return "outros";
}


function atualizarContadorCliente(
    id,
    quantidade
) {
    const elemento = document.getElementById(id);

    if (!elemento) {
        return;
    }

    elemento.textContent = String(
        quantidade
    );
}


function atualizarVisibilidadeSecaoCliente(
    secaoId,
    quantidade
) {
    const secao = document.getElementById(
        secaoId
    );

    if (!secao) {
        return;
    }

    secao.style.display = (
        quantidade > 0
            ? ""
            : "none"
    );
}


function preencherListaCliente(
    elementoId,
    agendamentos
) {
    const container = document.getElementById(
        elementoId
    );

    if (!container) {
        return;
    }

    container.innerHTML = "";

    for (const agendamento of agendamentos) {
        container.insertAdjacentHTML(
            "beforeend",
            criarHtmlCardAgendamento(
                agendamento,
                false
            )
        );
    }
}


function renderizarEstadoVazioCliente() {
    const lista = document.getElementById(
        "lista-agendamentos"
    );

    const painel = document.getElementById(
        "painel-resultados"
    );

    for (const secaoId of (
        "secao-proximo-agendamento",
        "secao-proximos",
        "secao-concluidos",
        "secao-cancelados"
    )) {
        const secao = document.getElementById(
            secaoId
        );

        if (secao) {
            secao.style.display = "none";
        }
    }

    const secaoOutros = document.getElementById(
        "secao-outros"
    );

    if (secaoOutros) {
        secaoOutros.style.display = "";
    }

    painel.classList.add(
        "visivel"
    );

    lista.innerHTML = `
        <div class="estado-vazio-cliente">
            <div
                class="estado-vazio-icone"
                aria-hidden="true"
            >
                +
            </div>

            <strong>
                Nenhum agendamento encontrado
            </strong>

            <p>
                N&atilde;o encontramos atendimentos
                vinculados a este telefone.
            </p>

            <a
                href="${criarUrlNovoAgendamentoCliente()}"
                class="btn-novo-agendamento"
            >
                Fazer um novo agendamento
            </a>
        </div>
    `;
}


function renderizarAgendamentos(dados) {
    const painelProtegido = document.getElementById(
        "painel-resultados"
    );

    if (painelProtegido) {
        painelProtegido.hidden = false;
        painelProtegido.style.display = "";
    }

    const resumo = document.getElementById(
        "resumo-agendamentos"
    );

    const painel = document.getElementById(
        "painel-resultados"
    );

    const secaoProximo = document.getElementById(
        "secao-proximo-agendamento"
    );

    const proximoContainer = document.getElementById(
        "proximo-agendamento"
    );

    const agendamentos = Array.isArray(
        dados?.agendamentos
    )
        ? [...dados.agendamentos]
        : [];


    agendamentosPorCodigo = new Map(
        agendamentos
            .filter(
                (agendamento) => (
                    agendamento?.codigo_publico
                )
            )
            .map(
                (agendamento) => [
                    agendamento.codigo_publico,
                    agendamento,
                ]
            )
    );

    agendamentos.sort(
        (a, b) => (
            obterTimestampAgendamento(a)
            - obterTimestampAgendamento(b)
        )
    );

    const proximo = agendamentos.find(
        agendamentoEhFuturoConfirmado
    );

    const grupos = {
        proximos: [],
        concluidos: [],
        cancelados: [],
        outros: [],
    };

    for (const agendamento of agendamentos) {
        const grupo = classificarAgendamentoCliente(
            agendamento,
            proximo
        );

        if (grupo === "destaque") {
            continue;
        }

        grupos[grupo].push(
            agendamento
        );
    }

    grupos.proximos.sort(
        (a, b) => (
            obterTimestampAgendamento(a)
            - obterTimestampAgendamento(b)
        )
    );

    grupos.concluidos.sort(
        (a, b) => (
            obterTimestampAgendamento(b)
            - obterTimestampAgendamento(a)
        )
    );

    grupos.cancelados.sort(
        (a, b) => (
            obterTimestampAgendamento(b)
            - obterTimestampAgendamento(a)
        )
    );

    grupos.outros.sort(
        (a, b) => (
            obterTimestampAgendamento(b)
            - obterTimestampAgendamento(a)
        )
    );

    const totalFuturos = (
        grupos.proximos.length
        + (proximo ? 1 : 0)
    );

    resumo.style.display = "block";

    resumo.innerHTML = `
        <div class="resumo-cliente-item">
            <small>Total</small>
            <strong>${agendamentos.length}</strong>
        </div>

        <div class="resumo-cliente-item">
            <small>Pr&oacute;ximos</small>
            <strong>${totalFuturos}</strong>
        </div>

        <div class="resumo-cliente-item">
            <small>Conclu&iacute;dos</small>
            <strong>${grupos.concluidos.length}</strong>
        </div>

        <div class="resumo-cliente-item">
            <small>Cancelamento online</small>
            <strong>
                at&eacute;
                ${Number(dados?.limite_cancelamento_horas || 0)}h
                antes
            </strong>
        </div>
    `;

    proximoContainer.innerHTML = "";

    if (!agendamentos.length) {
        renderizarEstadoVazioCliente();
        return;
    }

    if (proximo) {
        secaoProximo.style.display = "";

        proximoContainer.innerHTML =
            criarHtmlCardAgendamento(
                proximo,
                true
            );
    }
    else {
        secaoProximo.style.display = "none";
    }

    preencherListaCliente(
        "lista-proximos",
        grupos.proximos
    );

    preencherListaCliente(
        "lista-concluidos",
        grupos.concluidos
    );

    preencherListaCliente(
        "lista-cancelados",
        grupos.cancelados
    );

    preencherListaCliente(
        "lista-agendamentos",
        grupos.outros
    );

    atualizarContadorCliente(
        "contador-proximos",
        grupos.proximos.length
    );

    atualizarContadorCliente(
        "contador-concluidos",
        grupos.concluidos.length
    );

    atualizarContadorCliente(
        "contador-cancelados",
        grupos.cancelados.length
    );

    atualizarContadorCliente(
        "contador-outros",
        grupos.outros.length
    );

    atualizarVisibilidadeSecaoCliente(
        "secao-proximos",
        grupos.proximos.length
    );

    atualizarVisibilidadeSecaoCliente(
        "secao-concluidos",
        grupos.concluidos.length
    );

    atualizarVisibilidadeSecaoCliente(
        "secao-cancelados",
        grupos.cancelados.length
    );

    atualizarVisibilidadeSecaoCliente(
        "secao-outros",
        grupos.outros.length
    );

    const linkNovo = document.getElementById(
        "link-novo-agendamento"
    );

    if (linkNovo) {
        linkNovo.href =
            criarUrlNovoAgendamentoCliente();
    }

    painel.classList.add(
        "visivel"
    );
}


function limparEstadoAvaliacao() {
    notaSelecionadaAvaliacao = 0;

    const comentario = document.getElementById(
        "comentario-avaliacao"
    );

    const mensagem = document.getElementById(
        "mensagem-avaliacao"
    );

    const botaoEnviar = document.getElementById(
        "btn-enviar-avaliacao"
    );

    if (comentario) {
        comentario.value = "";
    }

    if (mensagem) {
        mensagem.textContent = "";
        mensagem.className = "mensagem-avaliacao";
    }

    if (botaoEnviar) {
        botaoEnviar.disabled = true;
        botaoEnviar.textContent = "Enviar avalia\u00e7\u00e3o";
    }

    document
        .querySelectorAll("#notas-avaliacao button")
        .forEach((botao) => {
            botao.classList.remove("selecionada");
            botao.setAttribute("aria-pressed", "false");
        });
}


function abrirModalAvaliacao(codigoPublico) {
    if (!codigoPublico) {
        return;
    }

    codigoSelecionadoParaAvaliar = codigoPublico;

    limparEstadoAvaliacao();

    const modal = document.getElementById(
        "modal-avaliacao"
    );

    if (!modal) {
        return;
    }

    modal.style.display = "flex";

    document.body.classList.add(
        "modal-avaliacao-aberto"
    );
}


function fecharModalAvaliacao() {
    const modal = document.getElementById(
        "modal-avaliacao"
    );

    if (modal) {
        modal.style.display = "none";
    }

    document.body.classList.remove(
        "modal-avaliacao-aberto"
    );

    codigoSelecionadoParaAvaliar = "";
    limparEstadoAvaliacao();
}



function registrarEventosModalAvaliacao() {
    const modal = document.getElementById(
        "modal-avaliacao"
    );

    if (!modal) {
        return;
    }

    modal.addEventListener(
        "click",
        (event) => {
            if (event.target === modal) {
                fecharModalAvaliacao();
            }
        }
    );

    document.addEventListener(
        "keydown",
        (event) => {
            if (event.key !== "Escape") {
                return;
            }

            if (modal.style.display === "none") {
                return;
            }

            fecharModalAvaliacao();
        }
    );
}


function selecionarNotaAvaliacao(nota, elemento) {
    const valor = Number(nota);

    if (
        !Number.isInteger(valor)
        || valor < 1
        || valor > 5
    ) {
        return;
    }

    notaSelecionadaAvaliacao = valor;

    document
        .querySelectorAll("#notas-avaliacao button")
        .forEach((botao) => {
            botao.classList.remove("selecionada");
            botao.setAttribute("aria-pressed", "false");
        });

    if (elemento) {
        elemento.classList.add("selecionada");
        elemento.setAttribute("aria-pressed", "true");
    }

    const botaoEnviar = document.getElementById(
        "btn-enviar-avaliacao"
    );

    if (botaoEnviar) {
        botaoEnviar.disabled = false;
    }
}


async function enviarAvaliacaoCliente() {
    if (
        !tenantSlug
        || !telefoneAtual
        || !codigoSelecionadoParaAvaliar
    ) {
        return;
    }

    if (
        notaSelecionadaAvaliacao < 1
        || notaSelecionadaAvaliacao > 5
    ) {
        return;
    }

    const comentario = document.getElementById(
        "comentario-avaliacao"
    );

    const mensagem = document.getElementById(
        "mensagem-avaliacao"
    );

    const botao = document.getElementById(
        "btn-enviar-avaliacao"
    );

    if (!botao) {
        return;
    }

    const textoOriginal = botao.textContent;

    botao.disabled = true;
    botao.textContent = "Enviando...";

    if (mensagem) {
        mensagem.textContent = "";
        mensagem.className = "mensagem-avaliacao";
    }

    try {
        await apiRequest(
            `/api/${encodeURIComponent(tenantSlug)}`
            + `/agendamentos/publico/`
            + `${encodeURIComponent(codigoSelecionadoParaAvaliar)}`
            + `/avaliacao`,
            {
                method: "POST",
                headers: {
                    Authorization: `Bearer ${tokenVerificacaoCliente}`,
                },
                body: {
                    telefone_cliente: telefoneAtual,
                    nota: notaSelecionadaAvaliacao,
                    comentario: (
                        comentario?.value || ""
                    ).trim() || null,
                },
            }
        );

        fecharModalAvaliacao();

        exibirMensagem(
            "Obrigado! Sua avalia??o foi registrada.",
            "sucesso"
        );

        const formulario = document.getElementById(
            "form-busca-agendamentos"
        );

        if (formulario) {
            formulario.requestSubmit();
        }
    }
    catch (erro) {
        if (mensagem) {
            mensagem.textContent = (
                erro.message
                || "N?o foi poss?vel enviar sua avalia??o."
            );

            mensagem.className =
                "mensagem-avaliacao erro";
        }
    }
    finally {
        if (
            codigoSelecionadoParaAvaliar
            && botao
        ) {
            botao.textContent = textoOriginal;

            botao.disabled = (
                notaSelecionadaAvaliacao < 1
            );
        }
    }
}


function limparResultadosProtegidosCliente() {
    agendamentosPorCodigo = new Map();

    for (const id of [
        "resumo-agendamentos",
        "lista-agendamentos",
        "proximo-agendamento",
        "lista-proximos",
        "lista-concluidos",
        "lista-cancelados",
    ]) {
        const elemento = document.getElementById(id);

        if (elemento) {
            elemento.replaceChildren();
        }
    }

    const painel = document.getElementById("painel-resultados");

    if (painel) {
        painel.classList.remove("visivel");
        painel.hidden = true;
        painel.style.display = "none";
    }

    const resumo = document.getElementById(
        "resumo-agendamentos"
    );

    if (resumo) {
        resumo.style.display = "none";
    }
}


function limparAutenticacaoCliente() {
    versaoAutenticacaoCliente += 1;
    limparResultadosProtegidosCliente();
    tokenVerificacaoCliente = null;
    desafioVerificacaoCliente = null;
    telefoneVerificacaoCliente = "";

    const formulario = document.getElementById(
        "form-confirmacao-otp"
    );

    const campo = document.getElementById(
        "codigo-otp-cliente"
    );

    const botao = document.getElementById(
        "btn-confirmar-otp"
    );

    if (formulario) {
        formulario.hidden = true;
    }

    if (campo) {
        campo.value = "";
        campo.disabled = true;
    }

    if (botao) {
        botao.disabled = true;
    }
}


async function consultarAgendamentosAutenticados() {
    if (
        !tenantSlug
        || !telefoneAtual
        || !tokenVerificacaoCliente
        || telefoneVerificacaoCliente !== telefoneAtual
    ) {
        throw new Error(
            "Confirme seu telefone para consultar seus agendamentos."
        );
    }

    const endpoint = (
        `/api/${encodeURIComponent(tenantSlug)}`
        + `/agendamentos/publico`
        + `?telefone=${encodeURIComponent(telefoneAtual)}`
    );

    return apiRequest(endpoint, {
        headers: {
            Authorization: `Bearer ${tokenVerificacaoCliente}`,
        },
    });
}


async function buscarAgendamentos(event) {
    event.preventDefault();

    if (solicitacaoOtpEmAndamento) {
        return;
    }

    limparMensagem();

    const campoTelefone = document.getElementById(
        "telefone-cliente"
    );

    const telefone = normalizarTelefone(campoTelefone.value);

    if (!telefone) {
        exibirMensagem(
            "Informe um telefone válido.",
            "erro"
        );
        return;
    }

    limparAutenticacaoCliente();

    const versaoSolicitacao = versaoAutenticacaoCliente;

    telefoneAtual = telefone;

    localStorage.setItem(
        `gesto_cliente_telefone_${tenantSlug}`,
        telefoneAtual
    );

    const botao = document.getElementById("btn-buscar");

    solicitacaoOtpEmAndamento = true;
    botao.disabled = true;
    botao.textContent = "Enviando código...";

    try {
        const resposta = await apiRequest(
            `/api/${encodeURIComponent(tenantSlug)}`
            + `/cliente/verificacao/solicitar`,
            {
                method: "POST",
                body: {
                    telefone: telefoneAtual,
                },
            }
        );

        if (
            !resposta
            || typeof resposta.desafio_id !== "string"
            || !resposta.desafio_id
        ) {
            throw new Error(
                "Não foi possível iniciar a verificação."
            );
        }

        if (
            versaoSolicitacao !== versaoAutenticacaoCliente
            || normalizarTelefone(campoTelefone.value) !== telefone
        ) {
            return;
        }

        desafioVerificacaoCliente = resposta.desafio_id;
        telefoneVerificacaoCliente = telefone;

        const formulario = document.getElementById(
            "form-confirmacao-otp"
        );

        const campoCodigo = document.getElementById(
            "codigo-otp-cliente"
        );

        const botaoConfirmar = document.getElementById(
            "btn-confirmar-otp"
        );

        formulario.hidden = false;
        campoCodigo.disabled = false;
        botaoConfirmar.disabled = false;

        campoCodigo.focus();

        exibirMensagem(
            "Código solicitado. Confira seu WhatsApp e informe os seis dígitos."
        );

    } catch (erro) {
        console.error(
            "Falha ao solicitar verificação:",
            erro?.status || "indisponível"
        );

        exibirMensagem(
            erro.status === 429
                ? "Aguarde antes de solicitar outro código."
                : "Não foi possível solicitar o código. Tente novamente.",
            "erro"
        );

    } finally {
        solicitacaoOtpEmAndamento = false;
        botao.disabled = false;
        botao.textContent = "Enviar código pelo WhatsApp";
    }
}


async function confirmarCodigoOtpCliente(event) {
    event.preventDefault();

    if (
        !desafioVerificacaoCliente
        || !telefoneVerificacaoCliente
    ) {
        exibirMensagem(
            "Solicite um novo código de verificação.",
            "erro"
        );
        return;
    }

    const telefoneInformado = normalizarTelefone(
        document.getElementById("telefone-cliente").value
    );

    if (telefoneInformado !== telefoneVerificacaoCliente) {
        limparAutenticacaoCliente();
        exibirMensagem(
            "O telefone foi alterado. Solicite outro código.",
            "erro"
        );
        return;
    }

    const campoCodigo = document.getElementById(
        "codigo-otp-cliente"
    );

    const codigo = campoCodigo.value.trim();

    if (!/^[0-9]{6}$/.test(codigo)) {
        exibirMensagem(
            "Informe os seis dígitos do código.",
            "erro"
        );
        return;
    }

    const botao = document.getElementById(
        "btn-confirmar-otp"
    );

    const versaoConfirmacao = versaoAutenticacaoCliente;
    const telefoneConfirmacao = telefoneVerificacaoCliente;
    const desafioConfirmacao = desafioVerificacaoCliente;

    botao.disabled = true;
    botao.textContent = "Verificando...";

    try {
        const resposta = await apiRequest(
            `/api/${encodeURIComponent(tenantSlug)}`
            + `/cliente/verificacao/confirmar`,
            {
                method: "POST",
                body: {
                    telefone: telefoneConfirmacao,
                    desafio_id: desafioConfirmacao,
                    codigo,
                },
            }
        );

        if (
            !resposta
            || typeof resposta.token !== "string"
            || !resposta.token
        ) {
            throw new Error("Sessão de verificação inválida.");
        }

        if (
            versaoConfirmacao !== versaoAutenticacaoCliente
            || normalizarTelefone(
                document.getElementById("telefone-cliente").value
            ) !== telefoneConfirmacao
        ) {
            return;
        }

        tokenVerificacaoCliente = resposta.token;
        telefoneAtual = telefoneConfirmacao;
        desafioVerificacaoCliente = null;

        campoCodigo.value = "";

        const dados = await consultarAgendamentosAutenticados();

        if (
            versaoConfirmacao !== versaoAutenticacaoCliente
            || normalizarTelefone(
                document.getElementById("telefone-cliente").value
            ) !== telefoneConfirmacao
        ) {
            return;
        }

        renderizarAgendamentos(dados);

        document.getElementById(
            "form-confirmacao-otp"
        ).hidden = true;

        exibirMensagem(
            "Telefone confirmado. Seus agendamentos estão disponíveis."
        );

    } catch (erro) {
        if (versaoConfirmacao !== versaoAutenticacaoCliente) {
            return;
        }

        console.error(
            "Falha na confirmação OTP:",
            erro?.status || "indisponível"
        );

        if (erro.status === 401 || erro.status === 403) {
            limparAutenticacaoCliente();
            exibirMensagem(
                "Sua verificação expirou. Solicite um novo código.",
                "erro"
            );
            return;
        }

        exibirMensagem(
            erro.status === 400
                ? "Código inválido ou expirado. Confira e tente novamente."
                : "Não foi possível confirmar e consultar os agendamentos.",
            "erro"
        );

    } finally {
        if (versaoConfirmacao === versaoAutenticacaoCliente) {
            botao.disabled = false;
            botao.textContent = "Confirmar e consultar agendamentos";
        }
    }
}


function obterAgendamentoSelecionadoParaReagendar() {
    if (!codigoSelecionadoParaReagendar) {
        return null;
    }

    return (
        agendamentosPorCodigo.get(
            codigoSelecionadoParaReagendar
        )
        || null
    );
}


function reagendamentoMantemHorarioAtual(
    data,
    horario
) {
    const agendamento = (
        obterAgendamentoSelecionadoParaReagendar()
    );

    if (!agendamento) {
        return false;
    }

    return (
        String(agendamento.data || "")
        === String(data || "")
        && String(agendamento.horario || "")
        === String(horario || "")
    );
}


function obterDataLocalCliente() {
    const agora = new Date();

    const ano = agora.getFullYear();

    const mes = String(
        agora.getMonth() + 1
    ).padStart(
        2,
        "0"
    );

    const dia = String(
        agora.getDate()
    ).padStart(
        2,
        "0"
    );

    return `${ano}-${mes}-${dia}`;
}


function exibirMensagemReagendamento(
    texto,
    tipo = ""
) {
    const elemento = document.getElementById(
        "mensagem-reagendamento"
    );

    if (!elemento) {
        return;
    }

    elemento.textContent = texto;

    elemento.className = (
        "mensagem-reagendamento"
        + (tipo ? ` ${tipo}` : "")
    );
}


function limparHorariosReagendamento() {
    horarioSelecionadoParaReagendar = "";

    const lista = document.getElementById(
        "lista-horarios-reagendamento"
    );

    const botao = document.getElementById(
        "btn-confirmar-reagendamento"
    );

    if (lista) {
        lista.innerHTML = "";
    }

    if (botao) {
        botao.disabled = true;
    }
}


function abrirModalReagendamento(
    codigoPublico
) {
    if (
        !codigoPublico
        || !telefoneAtual
    ) {
        exibirMensagem(
            "Busque seus agendamentos novamente antes de reagendar.",
            "erro"
        );

        return;
    }

    const agendamento = (
        agendamentosPorCodigo.get(
            codigoPublico
        )
    );

    if (!agendamento) {
        exibirMensagem(
            "Nao foi possivel localizar este agendamento.",
            "erro"
        );

        return;
    }

    if (!agendamento.pode_reagendar) {
        exibirMensagem(
            agendamento.motivo_reagendamento
            || "Este agendamento nao pode ser reagendado online.",
            "erro"
        );

        return;
    }

    elementoFocoAntesReagendamento = (
        document.activeElement
    );

    codigoSelecionadoParaReagendar =
        codigoPublico;

    horarioSelecionadoParaReagendar = "";
    reagendamentoEmAndamento = false;

    const resumo = document.getElementById(
        "resumo-reagendamento"
    );

    resumo.innerHTML = `
        <div>
            <small>Servico</small>
            <strong>
                ${agendamento.servico || "-"}
            </strong>
        </div>

        <div>
            <small>Profissional</small>
            <strong>
                ${agendamento.profissional || "-"}
            </strong>
        </div>

        <div>
            <small>Horario atual</small>
            <strong>
                ${formatarDataBR(agendamento.data)}
                - ${agendamento.horario || "-"}
            </strong>
        </div>
    `;

    const inputData = document.getElementById(
        "data-reagendamento"
    );

    inputData.min = obterDataLocalCliente();
    inputData.value = "";

    limparHorariosReagendamento();

    document.getElementById(
        "status-horarios-reagendamento"
    ).textContent = (
        "Escolha uma nova data."
    );

    exibirMensagemReagendamento("");

    const modal = document.getElementById(
        "modal-reagendamento"
    );

    modal.style.display = "flex";

    setTimeout(
        () => {
            inputData.focus();
        },
        0
    );
}


function fecharModalReagendamento() {
    if (reagendamentoEmAndamento) {
        return;
    }

    codigoSelecionadoParaReagendar = "";
    horarioSelecionadoParaReagendar = "";

    limparHorariosReagendamento();

    const modal = document.getElementById(
        "modal-reagendamento"
    );

    if (modal) {
        modal.style.display = "none";
    }

    exibirMensagemReagendamento("");

    const focoAnterior = (
        elementoFocoAntesReagendamento
    );

    elementoFocoAntesReagendamento = null;

    if (
        focoAnterior
        && typeof focoAnterior.focus === "function"
        && document.contains(focoAnterior)
    ) {
        setTimeout(
            () => {
                focoAnterior.focus();
            },
            0
        );
    }
}

function selecionarHorarioReagendamento(
    botao,
    horario
) {
    document
        .querySelectorAll(
            ".horario-reagendamento-opcao"
        )
        .forEach(
            (item) => {
                item.classList.remove(
                    "selecionado"
                );
            }
        );

    botao.classList.add(
        "selecionado"
    );

    horarioSelecionadoParaReagendar =
        horario;

    document.getElementById(
        "btn-confirmar-reagendamento"
    ).disabled = false;

    exibirMensagemReagendamento("");
}


function renderizarHorariosReagendamento(
    horarios
) {
    const lista = document.getElementById(
        "lista-horarios-reagendamento"
    );

    const status = document.getElementById(
        "status-horarios-reagendamento"
    );

    const dataSelecionada = document.getElementById(
        "data-reagendamento"
    ).value;

    limparHorariosReagendamento();

    if (
        !Array.isArray(horarios)
        || !horarios.length
    ) {
        lista.innerHTML = `
            <div class="reagendamento-sem-horarios">
                Nenhum horario disponivel nesta data.
                Escolha outro dia.
            </div>
        `;

        status.textContent =
            "Sem horarios nesta data.";

        return;
    }

    status.textContent = (
        `${horarios.length} horario(s) disponivel(is).`
    );

    for (const horario of horarios) {
        const botao = document.createElement(
            "button"
        );

        botao.type = "button";

        const horarioAtual = (
            reagendamentoMantemHorarioAtual(
                dataSelecionada,
                horario
            )
        );

        botao.className =
            "horario-reagendamento-opcao";

        if (horarioAtual) {
            botao.classList.add(
                "horario-atual"
            );

            botao.disabled = true;

            botao.innerHTML = `
                <span>${horario}</span>
                <small>Atual</small>
            `;
        }
        else {
            botao.textContent = horario;

            botao.addEventListener(
                "click",
                () => {
                    selecionarHorarioReagendamento(
                        botao,
                        horario
                    );
                }
            );
        }

        lista.appendChild(
            botao
        );
    }
}

async function buscarHorariosReagendamento() {
    if (
        !codigoSelecionadoParaReagendar
        || !telefoneAtual
    ) {
        return;
    }

    const inputData = document.getElementById(
        "data-reagendamento"
    );

    const data = inputData.value;

    limparHorariosReagendamento();
    exibirMensagemReagendamento("");

    if (!data) {
        document.getElementById(
            "status-horarios-reagendamento"
        ).textContent = (
            "Escolha uma nova data."
        );

        return;
    }

    const status = document.getElementById(
        "status-horarios-reagendamento"
    );

    status.textContent =
        "Buscando horarios...";

    try {
        const dados = await apiRequest(
            `/api/${encodeURIComponent(tenantSlug)}`
            + `/agendamentos/publico/`
            + `${encodeURIComponent(codigoSelecionadoParaReagendar)}`
            + `/horarios-reagendamento`
            + `?telefone=${encodeURIComponent(telefoneAtual)}`
            + `&data=${encodeURIComponent(data)}`, {
                headers: {
                    Authorization: `Bearer ${tokenVerificacaoCliente}`,
                },
            }
        );

        renderizarHorariosReagendamento(
            dados.horarios_disponiveis
            || []
        );

    } catch (erro) {
        console.error(
            erro
        );

        status.textContent =
            "Nao foi possivel carregar os horarios.";

        exibirMensagemReagendamento(
            erro.message
            || "Nao foi possivel consultar os horarios.",
            "erro"
        );
    }
}


async function confirmarReagendamentoCliente() {
    if (reagendamentoEmAndamento) {
        return;
    }

    if (
        !codigoSelecionadoParaReagendar
        || !telefoneAtual
    ) {
        exibirMensagemReagendamento(
            "Agendamento nao selecionado.",
            "erro"
        );

        return;
    }

    const data = document.getElementById(
        "data-reagendamento"
    ).value;

    if (!data) {
        exibirMensagemReagendamento(
            "Escolha a nova data.",
            "erro"
        );

        return;
    }

    if (!horarioSelecionadoParaReagendar) {
        exibirMensagemReagendamento(
            "Escolha o novo horario.",
            "erro"
        );

        return;
    }

    if (
        reagendamentoMantemHorarioAtual(
            data,
            horarioSelecionadoParaReagendar
        )
    ) {
        exibirMensagemReagendamento(
            "Escolha uma data ou horario diferente do agendamento atual.",
            "erro"
        );

        return;
    }

    const botao = document.getElementById(
        "btn-confirmar-reagendamento"
    );

    reagendamentoEmAndamento = true;

    botao.disabled = true;

    const textoOriginal = botao.textContent;

    botao.textContent =
        "Confirmando...";

    try {
        await apiRequest(
            `/api/${encodeURIComponent(tenantSlug)}`
            + `/agendamentos/publico/`
            + `${encodeURIComponent(codigoSelecionadoParaReagendar)}`
            + `/reagendar`,
            {
                method: "PUT",
                headers: {
                    Authorization: `Bearer ${tokenVerificacaoCliente}`,
                },
                body: {
                    telefone_cliente:
                        telefoneAtual,

                    data:
                        data,

                    horario:
                        horarioSelecionadoParaReagendar,
                },
            }
        );

        reagendamentoEmAndamento = false;

        fecharModalReagendamento();

        const dados = await consultarAgendamentosAutenticados();

        renderizarAgendamentos(
            dados
        );

        exibirMensagem(
            "Agendamento reagendado com sucesso.",
            "sucesso"
        );

    } catch (erro) {
        console.error(
            erro
        );

        reagendamentoEmAndamento = false;

        if (Number(erro?.status) === 409) {
            await buscarHorariosReagendamento();

            exibirMensagemReagendamento(
                "Esse horario acabou de ficar indisponivel. "
                + "Os horarios foram atualizados; escolha outro.",
                "erro"
            );

            return;
        }

        exibirMensagemReagendamento(
            erro.message
            || "Nao foi possivel reagendar.",
            "erro"
        );

    } finally {
        botao.textContent =
            textoOriginal;

        if (
            codigoSelecionadoParaReagendar
        ) {
            botao.disabled = (
                reagendamentoEmAndamento
                || !horarioSelecionadoParaReagendar
            );
        }
    }
}

async function confirmarPresencaCliente(
    codigoPublico,
    botao
) {
    if (
        !tenantSlug
        || !telefoneAtual
        || !codigoPublico
    ) {
        exibirMensagem(
            "Busque seus agendamentos novamente antes de confirmar a presen\u00e7a.",
            "erro"
        );

        return;
    }

    const textoOriginal = (
        botao?.textContent
        || "Confirmar presen\u00e7a"
    );

    if (botao) {
        botao.disabled = true;
        botao.textContent = "Confirmando...";
    }

    try {
        await apiRequest(
            `/api/${encodeURIComponent(tenantSlug)}`
            + `/agendamentos/publico/`
            + `${encodeURIComponent(codigoPublico)}`
            + `/confirmar-presenca`,
            {
                method: "PUT",
                headers: {
                    Authorization: `Bearer ${tokenVerificacaoCliente}`,
                },
                body: {
                    telefone_cliente:
                        telefoneAtual,
                },
            }
        );

        const dados = await consultarAgendamentosAutenticados();

        renderizarAgendamentos(
            dados
        );

        exibirMensagem(
            "Presen\u00e7a confirmada com sucesso.",
            "sucesso"
        );
    }
    catch (erro) {
        console.error(
            erro
        );

        exibirMensagem(
            erro.message
            || "N\u00e3o foi poss\u00edvel confirmar sua presen\u00e7a.",
            "erro"
        );

        if (
            botao
            && document.contains(botao)
        ) {
            botao.disabled = false;
            botao.textContent = textoOriginal;
        }
    }
}


function abrirModalCancelamento(codigoPublico) {
    if (!codigoPublico) {
        exibirMensagem(
            "Este agendamento não possui código público para cancelamento.",
            "erro"
        );
        return;
    }

    codigoSelecionadoParaCancelar = codigoPublico;

    document.getElementById("motivo-cancelamento").value = "";
    document.getElementById("modal-cancelamento").style.display = "flex";
}


function fecharModalCancelamento() {
    codigoSelecionadoParaCancelar = "";
    document.getElementById("modal-cancelamento").style.display = "none";
}


async function confirmarCancelamentoCliente() {
    const motivo = document
        .getElementById("motivo-cancelamento")
        .value
        .trim();

    if (!codigoSelecionadoParaCancelar) {
        exibirMensagem(
            "Nenhum agendamento selecionado.",
            "erro"
        );
        return;
    }

    if (!telefoneAtual) {
        exibirMensagem(
            "Informe o telefone novamente para cancelar.",
            "erro"
        );
        return;
    }

    try {
        await apiRequest(
            `/api/${tenantSlug}/agendamentos/publico/${codigoSelecionadoParaCancelar}/cancelar`,
            {
                method: "PUT",
                headers: {
                    Authorization: `Bearer ${tokenVerificacaoCliente}`,
                },
                body: {
                    telefone_cliente: telefoneAtual,
                    motivo_cancelamento: motivo || "Cancelado pelo cliente",
                },
            }
        );

        fecharModalCancelamento();

        exibirMensagem(
            "Agendamento cancelado com sucesso.",
            "sucesso"
        );

        const dados = await consultarAgendamentosAutenticados();

        renderizarAgendamentos(dados);

    } catch (erro) {
        console.error(erro);

        exibirMensagem(
            erro.message || "Não foi possível cancelar o agendamento.",
            "erro"
        );

        fecharModalCancelamento();
    }
}


function configurarAcessibilidadeReagendamento() {
    const modal = document.getElementById(
        "modal-reagendamento"
    );

    if (!modal) {
        return;
    }

    modal.addEventListener(
        "click",
        (event) => {
            if (
                event.target === modal
                && !reagendamentoEmAndamento
            ) {
                fecharModalReagendamento();
            }
        }
    );

    document.addEventListener(
        "keydown",
        (event) => {
            if (
                event.key !== "Escape"
                || modal.style.display === "none"
                || reagendamentoEmAndamento
            ) {
                return;
            }

            fecharModalReagendamento();
        }
    );
}


function inicializarPagina() {
    registrarEventosModalAvaliacao();
    tenantSlug = obterTenantDaUrl();

    if (!tenantSlug) {
        exibirMensagem(
            "Tenant não informado na URL. Acesse pelo link do estabelecimento.",
            "erro"
        );
        return;
    }

    const telefoneSalvo = localStorage.getItem(
        `gesto_cliente_telefone_${tenantSlug}`
    );

    if (telefoneSalvo) {
        document.getElementById("telefone-cliente").value = telefoneSalvo;
    }

    document
        .getElementById("form-busca-agendamentos")
        .addEventListener(
            "submit",
            buscarAgendamentos
        );

    document
        .getElementById("form-confirmacao-otp")
        .addEventListener(
            "submit",
            confirmarCodigoOtpCliente
        );


    const inputDataReagendamento = (
        document.getElementById(
            "data-reagendamento"
        )
    );

    if (inputDataReagendamento) {
        inputDataReagendamento.addEventListener(
            "change",
            buscarHorariosReagendamento
        );
    }

    document
        .getElementById("telefone-cliente")
        .addEventListener("input", () => {
            const telefoneInformado = normalizarTelefone(
                document.getElementById("telefone-cliente").value
            );

            if (
                telefoneVerificacaoCliente
                && telefoneInformado !== telefoneVerificacaoCliente
            ) {
                limparAutenticacaoCliente();
            } else if (
                tokenVerificacaoCliente
                && telefoneInformado !== telefoneAtual
            ) {
                limparAutenticacaoCliente();
            }
        });

    configurarAcessibilidadeReagendamento();

    carregarConfiguracaoVisual();
}


window.confirmarPresencaCliente = confirmarPresencaCliente;
window.abrirModalCancelamento = abrirModalCancelamento;
window.fecharModalCancelamento = fecharModalCancelamento;
window.confirmarCancelamentoCliente = confirmarCancelamentoCliente;
window.abrirModalReagendamento = abrirModalReagendamento;
window.fecharModalReagendamento = fecharModalReagendamento;
window.confirmarReagendamentoCliente = confirmarReagendamentoCliente;

window.onload = inicializarPagina;
