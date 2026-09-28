let tenantSlug = "";
let telefoneAtual = "";
let codigoSelecionadoParaCancelar = "";


function obterTenantDaUrl() {
    const params = new URLSearchParams(window.location.search);
    return params.get("tenant") || "";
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

    return `
        <article class="agendamento-card${classeDestaque}">
            <div class="agendamento-topo">
                <div>
                    ${
                        destaque
                            ? '<span class="card-kicker">Seu pr&oacute;ximo hor&aacute;rio</span>'
                            : ""
                    }

                    <h3>
                        ${agendamento.servico || "-"}
                    </h3>

                    <p>
                        ${formatarDataBR(agendamento.data)}
                        &agrave;s ${agendamento.horario || "-"}
                    </p>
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

            <p class="aviso-cancelamento">
                ${
                    podeCancelar
                        ? "Este agendamento ainda pode ser cancelado online."
                        : (
                            agendamento.motivo
                            || "Este agendamento n&atilde;o pode ser cancelado online."
                        )
                }
            </p>

            ${
                agendamento.motivo_cancelamento
                    ? `
                        <p class="aviso-cancelamento">
                            <strong>
                                Motivo do cancelamento:
                            </strong>
                            ${agendamento.motivo_cancelamento}
                        </p>
                    `
                    : ""
            }

            <div class="acoes-card">
                <button
                    type="button"
                    class="btn-perigo"
                    ${
                        podeCancelar && codigoPublico
                            ? ""
                            : "disabled"
                    }
                    onclick="abrirModalCancelamento('${codigoPublico}')"
                >
                    Cancelar agendamento
                </button>
            </div>
        </article>
    `;
}


function renderizarEstadoVazioCliente() {
    const lista = document.getElementById(
        "lista-agendamentos"
    );

    const secaoProximo = document.getElementById(
        "secao-proximo-agendamento"
    );

    const painel = document.getElementById(
        "painel-resultados"
    );

    secaoProximo.style.display = "none";
    painel.classList.add("visivel");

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
                href="./agendamento.html?tenant=${encodeURIComponent(tenantSlug)}"
                class="btn-novo-agendamento"
            >
                Fazer um novo agendamento
            </a>
        </div>
    `;
}


function renderizarAgendamentos(dados) {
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

    const lista = document.getElementById(
        "lista-agendamentos"
    );

    const agendamentos = Array.isArray(
        dados?.agendamentos
    )
        ? [...dados.agendamentos]
        : [];

    resumo.style.display = "block";

    resumo.innerHTML = `
        <div class="resumo-cliente-item">
            <small>Total encontrado</small>
            <strong>
                ${Number(dados?.total || agendamentos.length)}
            </strong>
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

    lista.innerHTML = "";
    proximoContainer.innerHTML = "";

    if (!agendamentos.length) {
        renderizarEstadoVazioCliente();
        return;
    }

    agendamentos.sort(
        (a, b) => (
            obterTimestampAgendamento(a)
            - obterTimestampAgendamento(b)
        )
    );

    const proximo = agendamentos.find(
        agendamentoEhFuturoConfirmado
    );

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

    const restantes = agendamentos
        .filter(
            (agendamento) => (
                agendamento !== proximo
            )
        )
        .sort(
            (a, b) => (
                obterTimestampAgendamento(b)
                - obterTimestampAgendamento(a)
            )
        );

    if (!restantes.length) {
        lista.innerHTML = `
            <div class="estado-lista-secundaria">
                Este &eacute; seu &uacute;nico
                agendamento registrado.
            </div>
        `;
    }
    else {
        for (const agendamento of restantes) {
            lista.insertAdjacentHTML(
                "beforeend",
                criarHtmlCardAgendamento(
                    agendamento,
                    false
                )
            );
        }
    }

    painel.classList.add("visivel");
}

async function buscarAgendamentos(event) {
    event.preventDefault();

    limparMensagem();

    const inputTelefone = document.getElementById("telefone-cliente");
    const telefone = normalizarTelefone(inputTelefone.value);

    if (!telefone) {
        exibirMensagem(
            "Informe um telefone válido.",
            "erro"
        );
        return;
    }

    telefoneAtual = telefone;

    localStorage.setItem(
        `gesto_cliente_telefone_${tenantSlug}`,
        telefoneAtual
    );

    const botao = document.getElementById("btn-buscar");
    botao.disabled = true;
    botao.textContent = "Buscando...";

    try {
        const dados = await apiRequest(
            `/api/${tenantSlug}/agendamentos/publico?telefone=${telefoneAtual}`
        );

        renderizarAgendamentos(dados);

    } catch (erro) {
        console.error(erro);

        exibirMensagem(
            erro.message || "Não foi possível buscar seus agendamentos.",
            "erro"
        );

    } finally {
        botao.disabled = false;
        botao.textContent = "Buscar";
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

        const dados = await apiRequest(
            `/api/${tenantSlug}/agendamentos/publico?telefone=${telefoneAtual}`
        );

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


function inicializarPagina() {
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

    carregarConfiguracaoVisual();
}


window.abrirModalCancelamento = abrirModalCancelamento;
window.fecharModalCancelamento = fecharModalCancelamento;
window.confirmarCancelamentoCliente = confirmarCancelamentoCliente;

window.onload = inicializarPagina;