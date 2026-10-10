const SAAS_TOKEN_STORAGE_KEY =
    "gesto_saas_token";

const BANNER_COMERCIAL_SAAS_KEY =
    "gesto_banner_comercial_saas_dispensado";

let clientesSaasCache = [];
let empresaConfiguracaoAtual = null;
let avisosSaasCache = [];
let chamadosSaasCache = [];
const secoesSaasCarregadas = new Set();
const secoesSaasCarregando = new Set();
let planosAssinaturaSaasCache = [];
let empresasAssinaturasSaasCache = [];
let metricasDashboardSaasCache = null;
let riscoRetencaoEmpresasSaasCache = [];
let listenersNavegacaoSaasRegistrados = false;


function obterTokenSaas() {
    return localStorage.getItem(
        SAAS_TOKEN_STORAGE_KEY
    );
}


function salvarTokenSaas(token) {
    localStorage.setItem(
        SAAS_TOKEN_STORAGE_KEY,
        token
    );
}


function limparTokenSaas() {
    localStorage.removeItem(
        SAAS_TOKEN_STORAGE_KEY
    );
}

function exibirMensagemSaas(mensagem, tipo = "sucesso") {
    const toast = document.getElementById("toast-saas");
    const texto = document.getElementById("toast-saas-texto");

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

    window.clearTimeout(window.toastSaasTimeout);

    window.toastSaasTimeout = window.setTimeout(() => {
        toast.style.display = "none";
    }, 4200);
}


async function saasRequest(
    endpoint,
    options = {}
) {
    return apiRequest(
        endpoint,
        {
            ...options,
            auth: true,
            tokenStorageKey:
                SAAS_TOKEN_STORAGE_KEY
        }
    );
}


function exibirLoginSaas() {
    document
        .getElementById("tela-login-saas")
        .style
        .display = "flex";

    document
        .getElementById("painel-saas")
        .style
        .display = "none";
}


function exibirPainelSaas() {
    document
        .getElementById("tela-login-saas")
        .style
        .display = "none";

    document
        .getElementById("painel-saas")
        .style
        .display = "block";
}


function tratarErroSaas(erro) {
    console.error(erro);

    const mensagem =
        erro?.message
        || erro?.detail
        || "Não foi possível concluir a operação.";

    const mensagemNormalizada = String(
        mensagem
    ).toLowerCase();

    const sessaoExpirada =
        mensagemNormalizada.includes("acesso expirou")
        || mensagemNormalizada.includes("not authenticated")
        || mensagemNormalizada.includes("unauthorized")
        || mensagemNormalizada.includes("401");

    if (sessaoExpirada) {
        localStorage.removeItem("gesto_saas_token");

        exibirMensagemSaas(
            "Sua sessão expirou. Faça login novamente.",
            "aviso"
        );

        setTimeout(() => {
            exibirLoginSaas();
        }, 800);

        return;
    }

    exibirMensagemSaas(
        mensagem,
        "erro"
    );
}


// function tratarErroSaas(erro) {
//     console.error(erro);

//     if (
//         erro.status === 401
//         || erro.status === 403
//     ) {
//         limparTokenSaas();
//         exibirLoginSaas();

//         alert(
//             "Sua sessão administrativa expirou. Faça login novamente."
//         );

//         return;
//     }

//     alert(
//         erro.message
//         || "Não foi possível concluir a operação."
//     );
// }


async function realizarLoginSaas(event) {
    event.preventDefault();

    const email = document
        .getElementById("login-saas-email")
        .value
        .trim();

    const senha = document
        .getElementById("login-saas-senha")
        .value;

    const mensagem = document
        .getElementById("msg-erro-login-saas");

    const botao = document
        .getElementById("btn-login-saas");

    mensagem.style.display = "none";
    botao.disabled = true;
    botao.innerText = "Entrando...";

    try {
        const dados = await apiRequest(
            "/api/saas/login",
            {
                method: "POST",
                body: {
                    email,
                    senha
                }
            }
        );

        salvarTokenSaas(
            dados.access_token
        );

        exibirPainelSaas();

        secoesSaasCarregadas.clear();
        secoesSaasCarregando.clear();

        inicializarNavegacaoSaas();

    } catch (erro) {
        console.error(erro);

        mensagem.innerText =
            erro.message;

        mensagem.style.display =
            "block";

    } finally {
        botao.disabled = false;
        botao.innerText =
            "Entrar no Painel Mestre";
    }
}


function fazerLogoutSaas() {
    limparTokenSaas();
    window.location.reload();
}


function normalizarSlug(texto) {
    return texto
        .normalize("NFD")
        .replace(
            /[\u0300-\u036f]/g,
            ""
        )
        .toLowerCase()
        .trim()
        .replace(
            /[^a-z0-9]+/g,
            "-"
        )
        .replace(
            /^-+|-+$/g,
            ""
        );
}


function criarCelula(texto) {
    const td = document.createElement("td");

    td.textContent = texto;

    return td;
}

function formatarDataSaas(dataISO) {
    if (!dataISO) {
        return "-";
    }

    const partes = String(dataISO).split("-");

    if (partes.length !== 3) {
        return dataISO;
    }

    return `${partes[2]}/${partes[1]}/${partes[0]}`;
}


function traduzirStatusPagamento(status) {
    const mapa = {
        em_dia: "Em dia",
        pendente: "Pendente",
        vencido: "Vencido",
        cancelado: "Cancelado",
        teste: "Teste",
    };

    return mapa[status] || "Em dia";
}


function classeStatusPagamento(status) {
    const mapa = {
        em_dia: "status-em-dia",
        pendente: "status-pendente",
        vencido: "status-vencido",
        cancelado: "status-vencido",
        teste: "status-teste",
    };

    return mapa[status] || "status-em-dia";
}


function calcularResumoFinanceiroSaas(clientes) {
    const total = clientes.length;

    const ativos = clientes.filter(
        cliente => Boolean(cliente.acesso_ativo)
    ).length;

    const bloqueados = total - ativos;

    const emTeste = clientes.filter(
        cliente => cliente.status_pagamento === "teste"
    ).length;

    const vencidos = clientes.filter(
        cliente => Boolean(cliente.pagamento_vencido)
            || cliente.status_pagamento === "vencido"
    ).length;

    const mrrReal = clientes
        .filter(cliente => Boolean(cliente.acesso_ativo))
        .reduce((totalAtual, cliente) => {
            return totalAtual + Number(cliente.valor_mensal || 0);
        }, 0);

    return {
        total,
        ativos,
        bloqueados,
        emTeste,
        vencidos,
        mrrReal,
    };
}

function formatarMoedaSaas(valor) {
    return Number(valor || 0).toLocaleString(
        "pt-BR",
        {
            style: "currency",
            currency: "BRL",
        }
    );
}


function atualizarResumoSaas(clientes) {
    const resumo = calcularResumoFinanceiroSaas(clientes);

    document.getElementById("visor-saas-total").textContent =
        resumo.total;

    document.getElementById("visor-saas-ativas").textContent =
        resumo.ativos;

    document.getElementById("visor-saas-bloqueadas").textContent =
        resumo.bloqueados;

    document.getElementById("visor-saas-mrr").textContent =
        formatarMoedaSaas(resumo.mrrReal);
}


async function carregarClientes() {
    const tbody = document
        .getElementById("lista-clientes");

    tbody.innerHTML = "";

    try {
        const clientes = await saasRequest(
            "/api/saas/barbearias"
        );

        clientesSaasCache = clientes;

        atualizarResumoSaas(clientes);

        if (!clientes.length) {
            const tr =
                document.createElement("tr");

            const td =
                document.createElement("td");

            td.colSpan = 5;
            td.className = "mensagem-tabela";
            td.textContent =
                "Nenhuma empresa encontrada com os filtros atuais.";

            tr.appendChild(td);
            tbody.appendChild(tr);

            return;
        }

        for (const cliente of clientes) {
            const tr = document.createElement("tr");

            tr.appendChild(
                criarCelula(`#${cliente.id}`)
            );

            const tdEmpresa = document.createElement("td");

            const nome = document.createElement("strong");
            nome.textContent = cliente.nome;

            const email = document.createElement("small");
            email.textContent = cliente.email || "";

            const link = document.createElement("small");
            link.textContent =
                `agendamento.html?tenant=${cliente.slug}`;

            tdEmpresa.append(
                nome,
                document.createElement("br"),
                email,
                document.createElement("br"),
                link
            );

            tr.appendChild(tdEmpresa);

            const tdPlano = document.createElement("td");
            tdPlano.innerHTML = `
                <div class="financeiro-info">
                    <strong>${cliente.plano_nome || "Profissional"}</strong>
                    <small>Slug: ${cliente.slug}</small>
                </div>
            `;
            tr.appendChild(tdPlano);

            tr.appendChild(
                criarCelula(
                    formatarMoedaSaas(cliente.valor_mensal || 0)
                )
            );

            const tdVencimento = document.createElement("td");
            tdVencimento.innerHTML = `
                <div class="financeiro-info">
                    <strong>${formatarDataSaas(cliente.vencimento_plano)}</strong>
                    <small>
                        ${
                            cliente.dias_em_atraso > 0
                                ? `${cliente.dias_em_atraso} dia(s) em atraso`
                                : `Tolerância: ${cliente.dias_tolerancia || 0} dia(s)`
                        }
                    </small>
                </div>
            `;
            tr.appendChild(tdVencimento);

            const tdStatusFinanceiro = document.createElement("td");

            const badgeFinanceiro = document.createElement("span");

            badgeFinanceiro.className =
                `status-badge ${classeStatusPagamento(cliente.status_pagamento)}`;

            badgeFinanceiro.textContent =
                traduzirStatusPagamento(cliente.status_pagamento);

            tdStatusFinanceiro.appendChild(badgeFinanceiro);
            tr.appendChild(tdStatusFinanceiro);

            const tdAcesso = document.createElement("td");

            const badgeAcesso = document.createElement("span");

            badgeAcesso.className =
                `status-badge ${
                    cliente.acesso_ativo
                        ? "status-ativo"
                        : "status-bloqueado"
                }`;

            badgeAcesso.textContent =
                cliente.acesso_ativo
                    ? "Liberado"
                    : "Bloqueado";

            tdAcesso.appendChild(badgeAcesso);
            tr.appendChild(tdAcesso);

            const tdAcao = document.createElement("td");

            tdAcao.innerHTML = `
                <div class="acoes-financeiras">
                    <button
                        type="button"
                        class="btn-pagamento"
                        onclick="marcarEmpresaComoPaga(${cliente.id})"
                    >
                        Marcar pago
                    </button>

                    <button
                        type="button"
                        class="btn-financeiro"
                        onclick="abrirModalFinanceiroSaas(${cliente.id})"
                    >
                        Financeiro
                    </button>

                    <button
                        type="button"
                        class="btn-configurar"
                        onclick="abrirModalConfiguracaoEmpresa(${cliente.id})"
                    >
                        Configurar
                    </button>

                    <button
                        type="button"
                        onclick="alterarStatus(${cliente.id})"
                    >
                        ${
                            cliente.plano_ativo
                                ? "Bloquear manual"
                                : "Desbloquear"
                        }
                    </button>
                </div>
            `;

            tr.appendChild(tdAcao);

            tbody.appendChild(tr);
        }

    } catch (erro) {
        tratarErroSaas(erro);
    }
}


async function criarNovoCliente(event) {
    event.preventDefault();

    const nome = document
        .getElementById("novo-nome")
        .value
        .trim();

    const slug = normalizarSlug(
        document
            .getElementById("novo-slug")
            .value
    );

    const email = document
        .getElementById("novo-email")
        .value
        .trim();

    const senha = document
        .getElementById("nova-senha")
        .value;

    if (
        !nome
        || !slug
        || !email
        || senha.length < 8
    ) {
        alert(
            "Preencha nome, slug, e-mail e uma senha com pelo menos 8 caracteres."
        );

        return;
    }

    try {
        await saasRequest(
            "/api/saas/barbearias",
            {
                method: "POST",
                body: {
                    nome,
                    slug,
                    email,
                    senha
                }
            }
        );

        invalidarSecoesSaas([
            "secao-saas-dashboard",
            "secao-saas-empresas",
        ]);

        await carregarDadosDaSecaoSaas(
            "secao-saas-empresas",
            {
                forcar: true,
            }
        );

        document
            .getElementById(
                "form-nova-barbearia"
            )
            .reset();

            exibirMensagemSaas("Empresa criada com sucesso.");

        exibirMensagemSaas("Pagamento registrado com sucesso.");

    } catch (erro) {
        tratarErroSaas(erro);
    }
}


async function alterarStatus(id) {
    try {
        await saasRequest(
            `/api/saas/barbearias/${id}/status`,
            {
                method: "PUT"
            }
        );

        invalidarSecoesSaas([
            "secao-saas-dashboard",
            "secao-saas-empresas",
        ]);

        await carregarDadosDaSecaoSaas(
            "secao-saas-empresas",
            {
                forcar: true,
            }
        );


        exibirMensagemSaas("Status manual atualizado com sucesso.");

    } catch (erro) {
        tratarErroSaas(erro);
    }
}

function alternarMenuSaas() {
    const menu = document.getElementById("saas-tabs");

    if (!menu) {
        return;
    }

    menu.classList.toggle("aberto");
}


function mostrarSecaoSaas(secaoId) {
    const secoes = document.querySelectorAll(".secao-saas");
    const botoes = document.querySelectorAll(".saas-tab");

    secoes.forEach((secao) => {
        secao.classList.toggle(
            "ativa",
            secao.id === secaoId
        );
    });

    botoes.forEach((botao) => {
        botao.classList.toggle(
            "ativa",
            botao.dataset.secao === secaoId
        );
    });

    localStorage.setItem(
        "gesto_saas_secao_ativa",
        secaoId
    );

    const menu = document.getElementById("saas-tabs");

    if (menu) {
        menu.classList.remove("aberto");
    }

    window.scrollTo({
        top: 0,
        behavior: "smooth",
    });

    carregarDadosDaSecaoSaas(secaoId);
}


function inicializarNavegacaoSaas() {
    const botoes = document.querySelectorAll(".saas-tab");

    if (!listenersNavegacaoSaasRegistrados) {
        botoes.forEach((botao) => {
            botao.addEventListener("click", () => {
                mostrarSecaoSaas(botao.dataset.secao);
            });
        });

        listenersNavegacaoSaasRegistrados = true;
    }

    const secaoSalva = localStorage.getItem(
        "gesto_saas_secao_ativa"
    );

    mostrarSecaoSaas(
        secaoSalva || "secao-saas-dashboard"
    );
}


window.alternarMenuSaas = alternarMenuSaas;


async function marcarEmpresaComoPaga(id) {
    const confirmar = window.confirm(
        "Deseja marcar esta empresa como paga e avançar o vencimento em 30 dias?"
    );

    if (!confirmar) {
        return;
    }

    try {
        await saasRequest(
            `/api/saas/barbearias/${id}/financeiro`,
            {
                method: "PUT",
                body: {
                    marcar_como_pago: true,
                },
            }
        );
        invalidarSecoesSaas([
            "secao-saas-dashboard",
            "secao-saas-empresas",
        ]);

        await carregarDadosDaSecaoSaas(
            "secao-saas-empresas",
            {
                forcar: true,
            }
        );


        exibirMensagemSaas("Pagamento registrado com sucesso.");

    } catch (erro) {
        tratarErroSaas(erro);
    }
}


function obterEmpresaSaasPorId(id) {
    return clientesSaasCache.find((cliente) => {
        return Number(cliente.id) === Number(id);
    });
}


function abrirModalFinanceiroSaas(id) {
    const cliente = obterEmpresaSaasPorId(id);

    if (!cliente) {
        alert("Empresa não encontrada na lista atual.");
        return;
    }

    document.getElementById("financeiro-empresa-id").value =
        cliente.id;

    document.getElementById("financeiro-plano-nome").value =
        cliente.plano_nome || "Profissional";

    document.getElementById("financeiro-valor-mensal").value =
        Number(cliente.valor_mensal || 0).toFixed(2);

    document.getElementById("financeiro-vencimento").value =
        cliente.vencimento_plano || "";

    document.getElementById("financeiro-status").value =
        cliente.status_pagamento || "pendente";

    document.getElementById("financeiro-dias-tolerancia").value =
        cliente.dias_tolerancia ?? 3;

    document.getElementById("modal-financeiro-empresa").textContent =
        `${cliente.nome} • ${cliente.email || "sem e-mail"}`;

    document.getElementById("modal-financeiro-saas").style.display =
        "flex";
}


function fecharModalFinanceiroSaas() {
    const modal = document.getElementById("modal-financeiro-saas");

    if (modal) {
        modal.style.display = "none";
    }
}


async function salvarFinanceiroEmpresa(event) {
    event.preventDefault();

    const id = document.getElementById("financeiro-empresa-id").value;

    const planoNome = document
        .getElementById("financeiro-plano-nome")
        .value
        .trim();

    const valorMensal = Number(
        document.getElementById("financeiro-valor-mensal").value
    );

    const vencimentoPlano = document
        .getElementById("financeiro-vencimento")
        .value;

    const statusPagamento = document
        .getElementById("financeiro-status")
        .value;

    const diasTolerancia = Number(
        document.getElementById("financeiro-dias-tolerancia").value
    );

    if (
        !id
        || !planoNome
        || Number.isNaN(valorMensal)
        || valorMensal < 0
        || Number.isNaN(diasTolerancia)
        || diasTolerancia < 0
    ) {
        alert("Preencha os dados financeiros corretamente.");
        return;
    }

    const botao = document.getElementById("btn-salvar-financeiro-saas");

    botao.disabled = true;
    botao.textContent = "Salvando...";

    try {
        await saasRequest(
            `/api/saas/barbearias/${id}/financeiro`,
            {
                method: "PUT",
                body: {
                    plano_nome: planoNome,
                    valor_mensal: valorMensal,
                    vencimento_plano: vencimentoPlano || null,
                    status_pagamento: statusPagamento,
                    dias_tolerancia: diasTolerancia,
                    marcar_como_pago: false,
                },
            }
        );

        fecharModalFinanceiroSaas();

            invalidarSecoesSaas([
                "secao-saas-dashboard",
                "secao-saas-empresas",
            ]);

            await carregarDadosDaSecaoSaas(
                "secao-saas-empresas",
                {
                    forcar: true,
                }
            );

            exibirMensagemSaas(
                "Dados financeiros atualizados com sucesso."
            );

    } catch (erro) {
        tratarErroSaas(erro);

    } finally {
        botao.disabled = false;
        botao.textContent = "Salvar financeiro";
    }
}

window.abrirModalFinanceiroSaas = abrirModalFinanceiroSaas;
window.fecharModalFinanceiroSaas = fecharModalFinanceiroSaas;


function obterClienteSaasPorId(id) {
    return clientesSaasCache.find((cliente) => {
        return Number(cliente.id) === Number(id);
    });
}


function abrirModalConfiguracaoEmpresa(id) {
    const cliente = obterClienteSaasPorId(id);

    if (!cliente) {
        exibirMensagemSaas(
            "Empresa não encontrada na lista atual.",
            "erro"
        );

        return;
    }

    empresaConfiguracaoAtual = cliente;

    document.getElementById("config-empresa-id").value =
        cliente.id;

    document.getElementById("config-empresa-nome").value =
        cliente.nome || "";

    document.getElementById("config-empresa-email").value =
        cliente.email || "";

    document.getElementById("config-empresa-slug").value =
        cliente.slug || "";

    document.getElementById("config-empresa-plano-ativo").value =
        String(Boolean(cliente.plano_ativo));

    document.getElementById("config-empresa-nova-senha").value =
        "";

    document.getElementById("modal-configuracao-empresa-subtitulo").textContent =
        `${cliente.nome} • ${cliente.email || "sem e-mail"}`;

    const diagnostico = document.getElementById("diagnostico-empresa");

    if (diagnostico) {
        diagnostico.style.display = "none";
        diagnostico.innerHTML = "";
    }

    document.getElementById("modal-configuracao-empresa").style.display =
        "flex";
}


function fecharModalConfiguracaoEmpresa() {
    const modal = document.getElementById("modal-configuracao-empresa");

    if (modal) {
        modal.style.display = "none";
    }
}


async function copiarTextoSaas(texto, mensagemSucesso) {
    try {
        await navigator.clipboard.writeText(texto);

        exibirMensagemSaas(mensagemSucesso);

    } catch (erro) {
        console.error(erro);

        window.prompt(
            "Copie o texto abaixo:",
            texto
        );
    }
}


function montarLinkPublicoEmpresa(cliente) {
    const origem = window.location.origin;
    const caminho = window.location.pathname.replace(
        "saas.html",
        "agendamento.html"
    );

    return `${origem}${caminho}?tenant=${cliente.slug}`;
}


function montarLinkAdminEmpresa(cliente) {
    const origem = window.location.origin;
    const caminho = window.location.pathname.replace(
        "saas.html",
        "admin.html"
    );

    return `${origem}${caminho}?tenant=${cliente.slug}`;
}


function copiarLinkPublicoEmpresa() {
    if (!empresaConfiguracaoAtual) {
        return;
    }

    copiarTextoSaas(
        montarLinkPublicoEmpresa(empresaConfiguracaoAtual),
        "Link público copiado."
    );
}


function copiarLinkAdminEmpresa() {
    if (!empresaConfiguracaoAtual) {
        return;
    }

    copiarTextoSaas(
        montarLinkAdminEmpresa(empresaConfiguracaoAtual),
        "Link admin copiado."
    );
}


async function salvarConfiguracaoEmpresa(event) {
    if (event) {
        event.preventDefault();
    }

    const id = document.getElementById("config-empresa-id").value;

    const nome = document
        .getElementById("config-empresa-nome")
        .value
        .trim();

    const email = document
        .getElementById("config-empresa-email")
        .value
        .trim()
        .toLowerCase();

    const slug = document
        .getElementById("config-empresa-slug")
        .value
        .trim()
        .toLowerCase();

    const planoAtivo =
        document.getElementById("config-empresa-plano-ativo").value === "true";

    if (
        !id
        || nome.length < 2
        || !email
        || !slug
    ) {
        exibirMensagemSaas(
            "Preencha nome, e-mail e slug corretamente.",
            "erro"
        );

        return;
    }

    const clienteAtual = empresaConfiguracaoAtual;

    if (
        clienteAtual
        && clienteAtual.slug
        && clienteAtual.slug !== slug
    ) {
        const confirmou = window.confirm(
            "Você está alterando o slug/tenant da empresa. Links antigos podem parar de funcionar. Deseja continuar?"
        );

        if (!confirmou) {
            return;
        }
    }

    const botao = document.getElementById("btn-salvar-config-empresa");

    botao.disabled = true;
    botao.textContent = "Salvando...";

    try {
        const resposta = await saasRequest(
            `/api/saas/barbearias/${id}/dados`,
            {
                method: "PUT",
                body: {
                    nome,
                    email,
                    slug,
                    plano_ativo: planoAtivo,
                },
            }
        );

        empresaConfiguracaoAtual = resposta.barbearia;

            invalidarSecoesSaas([
                "secao-saas-dashboard",
                "secao-saas-empresas",
            ]);

            await carregarDadosDaSecaoSaas(
                "secao-saas-empresas",
                {
                    forcar: true,
                }
            );

            fecharModalConfiguracaoEmpresa();

        exibirMensagemSaas(
            resposta.mensagem || "Dados da empresa atualizados com sucesso."
        );

    } catch (erro) {
        tratarErroSaas(erro);

    } finally {
        botao.disabled = false;
        botao.textContent = "Salvar dados";
    }
}


async function redefinirSenhaEmpresa() {
    const id = document.getElementById("config-empresa-id").value;

    const novaSenha = document
        .getElementById("config-empresa-nova-senha")
        .value;

    if (
        !id
        || !novaSenha
        || novaSenha.length < 8
    ) {
        exibirMensagemSaas(
            "Informe uma nova senha com pelo menos 8 caracteres.",
            "erro"
        );

        return;
    }

    const confirmou = window.confirm(
        "Deseja realmente redefinir a senha desta empresa?"
    );

    if (!confirmou) {
        return;
    }

    try {
        await saasRequest(
            `/api/saas/barbearias/${id}/senha`,
            {
                method: "PUT",
                body: {
                    nova_senha: novaSenha,
                },
            }
        );

        document.getElementById("config-empresa-nova-senha").value =
            "";

        exibirMensagemSaas(
            "Senha redefinida com sucesso."
        );

    } catch (erro) {
        tratarErroSaas(erro);
    }
}


function renderizarDiagnosticoEmpresa(dados) {
    const container = document.getElementById("diagnostico-empresa");

    if (!container) {
        return;
    }

    const diagnostico = dados.diagnostico;

    container.style.display = "block";

    const problemasHtml = diagnostico.problemas.length
        ? `
            <ul class="lista-problemas-diagnostico">
                ${
                    diagnostico.problemas
                        .map((problema) => `<li>${problema}</li>`)
                        .join("")
                }
            </ul>
        `
        : `<p class="diagnostico-ok">Nenhum problema básico encontrado.</p>`;

    container.innerHTML = `
        <h3>Diagnóstico operacional</h3>

        <div class="diagnostico-grid">
            <div class="diagnostico-item">
                <span>Configuração</span>
                <strong>${diagnostico.configuracao_existe ? "OK" : "Ausente"}</strong>
            </div>

            <div class="diagnostico-item">
                <span>Serviços</span>
                <strong>${diagnostico.total_servicos}</strong>
            </div>

            <div class="diagnostico-item">
                <span>Profissionais</span>
                <strong>${diagnostico.total_profissionais}</strong>
            </div>

            <div class="diagnostico-item">
                <span>Agendamentos</span>
                <strong>${diagnostico.total_agendamentos}</strong>
            </div>
        </div>

        ${problemasHtml}
    `;
}


async function carregarDiagnosticoEmpresa() {
    const id = document.getElementById("config-empresa-id").value;

    if (!id) {
        return;
    }

    const container = document.getElementById("diagnostico-empresa");

    if (container) {
        container.style.display = "block";
        container.innerHTML = "Carregando diagnóstico...";
    }

    try {
        const dados = await saasRequest(
            `/api/saas/barbearias/${id}/diagnostico`
        );

        renderizarDiagnosticoEmpresa(dados);

    } catch (erro) {
        tratarErroSaas(erro);
    }
}


function traduzirTipoAvisoSaas(tipo) {
    const mapa = {
        info: "Info",
        atualizacao: "Atualização",
        promocao: "Promoção",
        manutencao: "Manutenção",
        instabilidade: "Instabilidade",
        financeiro: "Financeiro",
        urgente: "Urgente",
    };

    return mapa[tipo] || "Info";
}



function renderizarMetricasComunicacaoSaas(dados) {
    const total = document.getElementById(
        "comunicacao-total-saas"
    );

    const ativos = document.getElementById(
        "comunicacao-ativos-saas"
    );

    const leituras = document.getElementById(
        "comunicacao-leituras-saas"
    );

    const dispensas = document.getElementById(
        "comunicacao-dispensas-saas"
    );

    const comLeitura = document.getElementById(
        "comunicacao-com-leitura-saas"
    );

    const comDispensa = document.getElementById(
        "comunicacao-com-dispensa-saas"
    );

    const produto = document.getElementById(
        "comunicacao-produto-saas"
    );

    const criticos = document.getElementById(
        "comunicacao-criticos-saas"
    );

    const notaTaxa = document.getElementById(
        "comunicacao-taxa-leitura-nota-saas"
    );

    if (total) {
        total.textContent = String(
            dados.total_comunicados || 0
        );
    }

    if (ativos) {
        ativos.textContent = String(
            dados.ativos || 0
        );
    }

    if (leituras) {
        leituras.textContent = String(
            dados.leituras_registradas || 0
        );
    }

    if (dispensas) {
        dispensas.textContent = String(
            dados.dispensas_registradas || 0
        );
    }

    if (comLeitura) {
        comLeitura.textContent = String(
            dados.comunicados_com_leitura || 0
        );
    }

    if (comDispensa) {
        comDispensa.textContent = String(
            dados.comunicados_com_dispensa || 0
        );
    }

    if (produto) {
        produto.textContent = String(
            dados.por_segmentacao?.produto || 0
        );
    }

    if (criticos) {
        criticos.textContent = String(
            dados.por_prioridade?.critica || 0
        );
    }

    if (
        notaTaxa
        && dados.taxa_leitura_disponivel === false
        && dados.taxa_leitura_motivo
    ) {
        notaTaxa.textContent =
            "A plataforma ainda n\u00e3o registra "
            + "entrega ou exposi\u00e7\u00e3o por tenant.";
    }
}


async function carregarMetricasComunicacaoSaas() {
    try {
        const dados = await saasRequest(
            "/api/saas/avisos/metricas"
        );

        renderizarMetricasComunicacaoSaas(
            dados
        );

    } catch (erro) {
        console.error(
            "Erro ao carregar metricas da comunicacao:",
            erro
        );
    }
}


function traduzirPrioridadeAvisoSaas(prioridade) {
    const mapa = {
        normal: "Prioridade normal",
        alta: "Prioridade alta",
        critica: "Prioridade critica",
    };

    return mapa[prioridade] || "Prioridade normal";
}


function traduzirSegmentacaoAvisoSaas(segmentacao) {
    const mapa = {
        sem_segmentacao: "Operacional",
        produto: "Produto e novidades",
    };

    return mapa[segmentacao] || "Operacional";
}


function formatarPeriodoAvisoSaas(aviso) {
    const inicio = formatarDataSaas(aviso.data_inicio);
    const fim = formatarDataSaas(aviso.data_fim);

    if (aviso.data_inicio && aviso.data_fim) {
        return `${inicio} até ${fim}`;
    }

    if (aviso.data_inicio) {
        return `A partir de ${inicio}`;
    }

    if (aviso.data_fim) {
        return `Até ${fim}`;
    }

    return "Sem período definido";
}


function renderizarAvisosSaas(avisos) {
    const container = document.getElementById("lista-avisos-saas");

    if (!container) {
        return;
    }

    if (!avisos.length) {
        container.innerHTML = `
            <p class="texto-vazio-saas">
                Nenhum aviso cadastrado ainda.
            </p>
        `;

        return;
    }

    container.innerHTML = avisos
        .map((aviso) => {
            return `
                <article class="aviso-saas-card ${aviso.ativo ? "" : "inativo"}">
                    <div class="aviso-saas-card-topo">
                        <div>
                            <h4>${aviso.titulo}</h4>
                            <span class="badge-aviso tipo-${aviso.tipo}">
                                ${traduzirTipoAvisoSaas(aviso.tipo)}
                            </span>
                        </div>

                        <span class="badge-aviso">
                            ${aviso.ativo ? "Ativo" : "Inativo"}
                        </span>
                    </div>

                    <p>${aviso.mensagem}</p>

                    <div class="aviso-saas-meta">
                        <span
                            class="aviso-saas-meta-item prioridade-${aviso.prioridade || "normal"}"
                        >
                            ${traduzirPrioridadeAvisoSaas(
                                aviso.prioridade || "normal"
                            )}
                        </span>

                        <span
                            class="aviso-saas-meta-item segmentacao-${aviso.segmentacao_audiencia || "sem_segmentacao"}"
                        >
                            ${traduzirSegmentacaoAvisoSaas(
                                aviso.segmentacao_audiencia
                                || "sem_segmentacao"
                            )}
                        </span>

                        <span>
                            ${aviso.global_para_todos ? "Global" : `Tenant: ${aviso.tenant_slug}`}
                        </span>

                        <span>
                            ${aviso.fixado ? "Fixado" : "Comum"}
                        </span>

                        <span>
                            ${aviso.dispensavel ? "Dispensável" : "Obrigatório"}
                        </span>

                        <span>
                            ${formatarPeriodoAvisoSaas(aviso)}
                        </span>
                    </div>

                    <div class="aviso-saas-acoes">
                        <button
                            type="button"
                            onclick="alternarStatusAvisoSaas(${aviso.id}, ${!aviso.ativo})"
                        >
                            ${aviso.ativo ? "Desativar" : "Ativar"}
                        </button>
                    </div>
                </article>
            `;
        })
        .join("");
}


async function carregarAvisosSaas() {
    await carregarMetricasComunicacaoSaas();

    const container = document.getElementById("lista-avisos-saas");

    if (container) {
        container.innerHTML = "Carregando avisos...";
    }

    try {
        const avisos = await saasRequest(
            "/api/saas/avisos"
        );

        avisosSaasCache = avisos;

        renderizarAvisosSaas(avisos);

    } catch (erro) {
        tratarErroSaas(erro);
    }
}


async function criarAvisoSaas(event) {
    event.preventDefault();

    const titulo = document
        .getElementById("aviso-titulo")
        .value
        .trim();

    const mensagem = document
        .getElementById("aviso-mensagem")
        .value
        .trim();

    const tipo = document.getElementById("aviso-tipo").value;

    const prioridade = document
        .getElementById("aviso-prioridade")
        .value;

    const segmentacaoAudiencia = document
        .getElementById("aviso-segmentacao-audiencia")
        .value;

    const escopo = document.getElementById("aviso-escopo").value;

    const tenantSlug = document
        .getElementById("aviso-tenant-slug")
        .value
        .trim()
        .toLowerCase();

    const fixado =
        document.getElementById("aviso-fixado").value === "true";

    const dataInicio = document.getElementById("aviso-data-inicio").value;
    const dataFim = document.getElementById("aviso-data-fim").value;

    const dispensavel = document.getElementById("aviso-dispensavel").checked;

    const globalParaTodos = escopo === "global";

    if (
        !titulo
        || !mensagem
    ) {
        exibirMensagemSaas(
            "Informe título e mensagem do aviso.",
            "erro"
        );

        return;
    }

    if (
        !globalParaTodos
        && !tenantSlug
    ) {
        exibirMensagemSaas(
            "Informe o tenant para aviso específico.",
            "erro"
        );

        return;
    }

    const botao = document.getElementById("btn-criar-aviso-saas");

    botao.disabled = true;
    botao.textContent = "Criando...";

    try {
        await saasRequest(
            "/api/saas/avisos",
            {
                method: "POST",
                body: {
                    titulo,
                    mensagem,
                    tipo,
                    prioridade,
                    segmentacao_audiencia: segmentacaoAudiencia,
                    tenant_slug: globalParaTodos ? null : tenantSlug,
                    global_para_todos: globalParaTodos,
                    fixado,
                    dispensavel,
                    ativo: true,
                    data_inicio: dataInicio || null,
                    data_fim: dataFim || null,
                },
            }
        );

        document.getElementById("form-aviso-saas").reset();

        invalidarSecaoSaas("secao-saas-avisos");

        await carregarDadosDaSecaoSaas(
            "secao-saas-avisos",
            {
                forcar: true,
            }
        );

        exibirMensagemSaas(
            "Aviso criado com sucesso."
        );

    } catch (erro) {
        tratarErroSaas(erro);

    } finally {
        botao.disabled = false;
        botao.textContent = "Criar aviso";
    }
}


async function alternarStatusAvisoSaas(id, ativo) {
    try {
        await saasRequest(
            `/api/saas/avisos/${id}/status`,
            {
                method: "PUT",
                body: {
                    ativo,
                },
            }
        );

        invalidarSecaoSaas("secao-saas-avisos");

        await carregarDadosDaSecaoSaas(
            "secao-saas-avisos",
            {
                forcar: true,
            }
        );

        exibirMensagemSaas(
                ativo
                    ? "Aviso ativado com sucesso."
                    : "Aviso desativado com sucesso."
            );

    } catch (erro) {
        tratarErroSaas(erro);
    }
}


function traduzirTipoChamadoSaas(tipo) {
    const mapa = {
        erro: "Erro",
        bug: "Bug",
        sugestao: "Sugestão",
        elogio: "Elogio",
        outro: "Outro",
    };

    return mapa[tipo] || "Erro";
}


function traduzirStatusChamadoSaas(status) {
    const mapa = {
        aberto: "Aberto",
        em_analise: "Em análise",
        resolvido: "Resolvido",
        fechado: "Fechado",
    };

    return mapa[status] || "Aberto";
}


function renderizarChamadosSaas(chamados) {
    const container = document.getElementById("lista-chamados-saas");

    if (!container) {
        return;
    }

    if (!chamados.length) {
        container.innerHTML = `
            <p class="texto-vazio-saas">
                Nenhum chamado recebido ainda.
            </p>
        `;

        return;
    }

    container.innerHTML = chamados
        .map((chamado) => {
            const resposta = chamado.resposta_suporte
                ? `
                    <div class="resposta-suporte-saas">
                        <strong>Resposta enviada:</strong><br>
                        ${chamado.resposta_suporte}
                    </div>
                `
                : "";

            return `
                <article class="chamado-saas-card">
                    <div class="chamado-saas-topo">
                        <div>
                            <h3>#${chamado.id} — ${chamado.titulo}</h3>

                            <span class="badge-chamado-saas status-${chamado.status}">
                                ${traduzirStatusChamadoSaas(chamado.status)}
                            </span>

                            <span class="badge-chamado-saas">
                                ${traduzirTipoChamadoSaas(chamado.tipo)}
                            </span>
                        </div>

                        <span class="badge-chamado-saas">
                            Tenant: ${chamado.tenant_slug}
                        </span>
                    </div>

                    <p>${chamado.descricao}</p>

                    ${resposta}

                    <div class="chamado-saas-meta">
                        <span>Origem: ${chamado.pagina_origem || "-"}</span>
                        <span>Contato: ${chamado.contato_nome || "-"}</span>
                        <span>E-mail: ${chamado.contato_email || "-"}</span>
                        <span>Criado em: ${formatarDataSaas(chamado.criado_em?.slice(0, 10))}</span>
                    </div>

                    <div class="chamado-saas-acoes">
                        <button type="button" onclick="atualizarStatusChamadoSaas(${chamado.id}, 'em_analise')">
                            Em análise
                        </button>

                        <button type="button" onclick="atualizarStatusChamadoSaas(${chamado.id}, 'resolvido')">
                            Resolver
                        </button>

                        <button type="button" onclick="atualizarStatusChamadoSaas(${chamado.id}, 'fechado')">
                            Fechar
                        </button>

                        <button type="button" onclick="atualizarStatusChamadoSaas(${chamado.id}, 'aberto')">
                            Reabrir
                        </button>
                    </div>
                </article>
            `;
        })
        .join("");
}


async function carregarChamadosSaas() {
    const container = document.getElementById("lista-chamados-saas");

    if (container) {
        container.innerHTML = "Carregando chamados...";
    }

    try {
        const chamados = await saasRequest(
            "/api/saas/suporte/chamados"
        );

        chamadosSaasCache = chamados;

        renderizarChamadosSaas(chamados);

    } catch (erro) {
        tratarErroSaas(erro);
    }
}


async function atualizarStatusChamadoSaas(id, status) {
    const resposta = prompt(
        "Resposta do suporte para este chamado:",
        ""
    );

    if (resposta === null) {
        return;
    }

    try {
        await saasRequest(
            `/api/saas/suporte/chamados/${id}/status`,
            {
                method: "PUT",
                body: {
                    status,
                    resposta_suporte: resposta.trim() || null,
                },
            }
        );

        invalidarSecaoSaas("secao-saas-suporte");

        await carregarDadosDaSecaoSaas(
            "secao-saas-suporte",
            {
                forcar: true,
            }
        );

exibirMensagemSaas(
    "Chamado atualizado com sucesso."
);

    } catch (erro) {
        tratarErroSaas(erro);
    }
}


window.carregarChamadosSaas = carregarChamadosSaas;
window.atualizarStatusChamadoSaas = atualizarStatusChamadoSaas;


async function carregarEmpresasSaasCompat() {
    if (typeof carregarClientesSaas === "function") {
        return carregarClientesSaas();
    }

    if (typeof carregarBarbeariasSaas === "function") {
        return carregarBarbeariasSaas();
    }

    if (typeof carregarClientes === "function") {
        return carregarClientes();
    }

    if (typeof carregarBarbearias === "function") {
        return carregarBarbearias();
    }

    throw new Error(
        "Função de carregamento de empresas não encontrada no saas.js."
    );
}


let audienciaSaasCache = [];


function escaparHtmlAudienciaSaas(valor) {
    return String(valor ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}


function traduzirStatusAudienciaSaas(status) {
    const mapa = {
        ativo: "Ativo",
        pendente: "Pendente",
        revogado: "Revogado",
    };

    return mapa[String(status || "").toLowerCase()]
        || "Pendente";
}


function renderizarCanalAudienciaSaas(
    rotulo,
    autorizado
) {
    const classe = autorizado
        ? "autorizado"
        : "nao-autorizado";

    const texto = autorizado
        ? "Autorizado"
        : "Nao autorizado";

    return `
        <div class="audiencia-v2-canal ${classe}">
            <span>${rotulo}</span>
            <strong>${texto}</strong>
        </div>
    `;
}


function atualizarResumoAudienciaSaas(registros) {
    const total = registros.length;

    const ativos = registros.filter(
        (item) => item.status === "ativo"
    ).length;

    const pendentes = registros.filter(
        (item) => item.status === "pendente"
    ).length;

    const revogados = registros.filter(
        (item) => item.status === "revogado"
    ).length;

    const mapa = {
        "audiencia-total-saas": total,
        "audiencia-ativos-saas": ativos,
        "audiencia-pendentes-saas": pendentes,
        "audiencia-revogados-saas": revogados,
    };

    Object.entries(mapa).forEach(
        ([id, valor]) => {
            const elemento = document.getElementById(id);

            if (elemento) {
                elemento.textContent = String(valor);
            }
        }
    );
}


function obterAudienciaFiltradaSaas() {
    const busca = String(
        document.getElementById(
            "audiencia-busca-saas"
        )?.value || ""
    )
        .trim()
        .toLowerCase();

    const status = String(
        document.getElementById(
            "audiencia-status-saas"
        )?.value || ""
    )
        .trim()
        .toLowerCase();

    return audienciaSaasCache.filter((item) => {
        const texto = [
            item.nome,
            item.tenant_slug,
            item.email,
            item.whatsapp,
        ]
            .filter(Boolean)
            .join(" ")
            .toLowerCase();

        const correspondeBusca =
            !busca || texto.includes(busca);

        const correspondeStatus =
            !status
            || String(item.status || "pendente")
                .toLowerCase() === status;

        return correspondeBusca && correspondeStatus;
    });
}


function renderizarAudienciaSaas() {
    const container = document.getElementById(
        "lista-audiencia-saas"
    );

    if (!container) {
        return;
    }

    const registros = obterAudienciaFiltradaSaas();

    if (!registros.length) {
        container.innerHTML = `
            <div class="audiencia-v2-vazio">
                <strong>Nenhum contato encontrado</strong>
                <p>
                    Ajuste os filtros ou atualize a base
                    de audiencia.
                </p>
            </div>
        `;

        return;
    }

    container.innerHTML = registros.map((item) => {
        const nome = escaparHtmlAudienciaSaas(
            item.nome || "Empresa sem nome"
        );

        const tenant = escaparHtmlAudienciaSaas(
            item.tenant_slug || "-"
        );

        const email = escaparHtmlAudienciaSaas(
            item.email || "Nao informado"
        );

        const whatsapp = escaparHtmlAudienciaSaas(
            item.whatsapp || "Nao informado"
        );

        const status = String(
            item.status || "pendente"
        ).toLowerCase();

        const statusTexto = traduzirStatusAudienciaSaas(
            status
        );

        return `
            <article class="audiencia-v2-card">
                <div class="audiencia-v2-card-topo">
                    <div class="audiencia-v2-identidade">
                        <span class="audiencia-v2-tenant">
                            ${tenant}
                        </span>

                        <h3>${nome}</h3>
                    </div>

                    <span
                        class="audiencia-v2-badge status-${status}"
                    >
                        ${statusTexto}
                    </span>
                </div>

                <div class="audiencia-v2-contatos">
                    <div>
                        <span>E-mail</span>
                        <strong>${email}</strong>
                    </div>

                    <div>
                        <span>WhatsApp</span>
                        <strong>${whatsapp}</strong>
                    </div>
                </div>

                <div class="audiencia-v2-canais">
                    ${renderizarCanalAudienciaSaas(
                        "E-mail",
                        item.aceita_email
                    )}

                    ${renderizarCanalAudienciaSaas(
                        "WhatsApp",
                        item.aceita_whatsapp
                    )}

                    ${renderizarCanalAudienciaSaas(
                        "Produto",
                        item.aceita_comunicacoes_produto
                    )}
                </div>

                <div class="audiencia-v2-card-rodape">
                    <span>
                        Origem:
                        <strong>
                            ${escaparHtmlAudienciaSaas(
                                item.consentimento_origem
                                || "nao registrada"
                            )}
                        </strong>
                    </span>

                    <button
                        type="button"
                        class="audiencia-v2-gerenciar"
                        onclick="abrirModalAudienciaConsentimentoSaas(
                            ${Number(item.barbearia_id)}
                        )"
                    >
                        Gerenciar consentimento
                    </button>
                </div>
            </article>
        `;
    }).join("");
}


function filtrarAudienciaSaas() {
    renderizarAudienciaSaas();
}


function limparFiltrosAudienciaSaas() {
    const busca = document.getElementById(
        "audiencia-busca-saas"
    );

    const status = document.getElementById(
        "audiencia-status-saas"
    );

    if (busca) {
        busca.value = "";
    }

    if (status) {
        status.value = "";
    }

    renderizarAudienciaSaas();
}


function obterAudienciaSaasPorEmpresaId(
    barbeariaId
) {
    return audienciaSaasCache.find((item) => {
        return Number(item.barbearia_id)
            === Number(barbeariaId);
    });
}


function descreverEstadoAudienciaSaas(item) {
    const canais = [];

    if (item.aceita_email) {
        canais.push("E-mail");
    }

    if (item.aceita_whatsapp) {
        canais.push("WhatsApp");
    }

    if (item.aceita_comunicacoes_produto) {
        canais.push("Produto");
    }

    if (!canais.length) {
        return "Nenhum canal autorizado no momento.";
    }

    return `Autorizados: ${canais.join(", ")}.`;
}


function abrirModalAudienciaConsentimentoSaas(
    barbeariaId
) {
    const item = obterAudienciaSaasPorEmpresaId(
        barbeariaId
    );

    if (!item) {
        exibirMensagemSaas(
            "Contato da audiencia nao encontrado.",
            "erro"
        );

        return;
    }

    const campoId = document.getElementById(
        "audiencia-modal-empresa-id"
    );

    const campoEmail = document.getElementById(
        "audiencia-modal-email"
    );

    const campoWhatsapp = document.getElementById(
        "audiencia-modal-whatsapp"
    );

    const campoProduto = document.getElementById(
        "audiencia-modal-produto"
    );

    const campoOrigem = document.getElementById(
        "audiencia-modal-origem"
    );

    const subtitulo = document.getElementById(
        "audiencia-modal-subtitulo"
    );

    const estado = document.getElementById(
        "audiencia-modal-estado-atual"
    );

    const modal = document.getElementById(
        "modal-audiencia-consentimento-saas"
    );

    if (
        !campoId
        || !campoEmail
        || !campoWhatsapp
        || !campoProduto
        || !campoOrigem
        || !subtitulo
        || !estado
        || !modal
    ) {
        exibirMensagemSaas(
            "Modal de consentimento indisponivel.",
            "erro"
        );

        return;
    }

    campoId.value = String(item.barbearia_id);

    campoEmail.checked = Boolean(
        item.aceita_email
    );

    campoWhatsapp.checked = Boolean(
        item.aceita_whatsapp
    );

    campoProduto.checked = Boolean(
        item.aceita_comunicacoes_produto
    );

    const origemAtual = String(
        item.consentimento_origem || ""
    );

    const origemExisteNoSelect = Array.from(
        campoOrigem.options
    ).some((opcao) => {
        return opcao.value === origemAtual;
    });

    campoOrigem.value = origemExisteNoSelect
        ? origemAtual
        : "";

    subtitulo.textContent =
        `${item.nome || "Empresa"} ? `
        + `${item.email || "sem e-mail"}`;

    estado.textContent =
        descreverEstadoAudienciaSaas(item);

    modal.style.display = "flex";
}


function fecharModalAudienciaConsentimentoSaas() {
    const modal = document.getElementById(
        "modal-audiencia-consentimento-saas"
    );

    if (modal) {
        modal.style.display = "none";
    }
}


async function salvarAudienciaConsentimentoSaas(
    event
) {
    event.preventDefault();

    const campoId = document.getElementById(
        "audiencia-modal-empresa-id"
    );

    const campoEmail = document.getElementById(
        "audiencia-modal-email"
    );

    const campoWhatsapp = document.getElementById(
        "audiencia-modal-whatsapp"
    );

    const campoProduto = document.getElementById(
        "audiencia-modal-produto"
    );

    const campoOrigem = document.getElementById(
        "audiencia-modal-origem"
    );

    const botao = document.getElementById(
        "btn-salvar-audiencia-consentimento"
    );

    const barbeariaId = Number(
        campoId?.value || 0
    );

    const origem = String(
        campoOrigem?.value || ""
    ).trim();

    if (!barbeariaId) {
        exibirMensagemSaas(
            "Empresa invalida para atualizacao.",
            "erro"
        );

        return;
    }

    if (!origem) {
        exibirMensagemSaas(
            "Informe a origem da decisao do cliente.",
            "erro"
        );

        campoOrigem?.focus();

        return;
    }

    const aceitaEmail = Boolean(
        campoEmail?.checked
    );

    const aceitaWhatsapp = Boolean(
        campoWhatsapp?.checked
    );

    const aceitaProduto = Boolean(
        campoProduto?.checked
    );

    const revogacaoTotal = (
        !aceitaEmail
        && !aceitaWhatsapp
        && !aceitaProduto
    );

    if (revogacaoTotal) {
        const confirmar = window.confirm(
            "Todos os canais ficarao desautorizados. "
            + "Deseja registrar a revogacao?"
        );

        if (!confirmar) {
            return;
        }
    }

    if (botao) {
        botao.disabled = true;
        botao.textContent = "Salvando...";
    }

    try {
        const resposta = await saasRequest(
            `/api/saas/audiencia/${barbeariaId}`,
            {
                method: "PUT",
                body: {
                    aceita_email: aceitaEmail,
                    aceita_whatsapp: aceitaWhatsapp,
                    aceita_comunicacoes_produto:
                        aceitaProduto,
                    consentimento_origem: origem,
                },
            }
        );

        const atualizado = resposta?.audiencia;

        if (!atualizado) {
            throw new Error(
                "Resposta da audiencia sem dados atualizados."
            );
        }

        const indice = audienciaSaasCache.findIndex(
            (item) => {
                return Number(item.barbearia_id)
                    === Number(barbeariaId);
            }
        );

        if (indice >= 0) {
            audienciaSaasCache[indice] = atualizado;
        } else {
            audienciaSaasCache.push(atualizado);
        }

        atualizarResumoAudienciaSaas(
            audienciaSaasCache
        );

        renderizarAudienciaSaas();

        fecharModalAudienciaConsentimentoSaas();

        exibirMensagemSaas(
            resposta.mensagem
            || "Preferencias de comunicacao atualizadas."
        );

    } catch (erro) {
        tratarErroSaas(erro);

    } finally {
        if (botao) {
            botao.disabled = false;
            botao.textContent =
                "Salvar preferencias";
        }
    }
}


window.abrirModalAudienciaConsentimentoSaas =
    abrirModalAudienciaConsentimentoSaas;

window.fecharModalAudienciaConsentimentoSaas =
    fecharModalAudienciaConsentimentoSaas;

window.salvarAudienciaConsentimentoSaas =
    salvarAudienciaConsentimentoSaas;


async function carregarAudienciaSaas() {
    const container = document.getElementById(
        "lista-audiencia-saas"
    );

    if (container) {
        container.classList.add("carregando-saas");
    }

    try {
        const registros = await saasRequest(
            "/api/saas/audiencia"
        );

        audienciaSaasCache = Array.isArray(registros)
            ? registros
            : [];

        atualizarResumoAudienciaSaas(
            audienciaSaasCache
        );

        renderizarAudienciaSaas();

    } finally {
        if (container) {
            container.classList.remove(
                "carregando-saas"
            );
        }
    }
}


async function atualizarAudienciaSaas() {
    invalidarSecaoSaas(
        "secao-saas-audiencia"
    );

    await carregarDadosDaSecaoSaas(
        "secao-saas-audiencia",
        {
            forcar: true,
        }
    );

    exibirMensagemSaas(
        "Audiencia atualizada com sucesso."
    );
}


window.filtrarAudienciaSaas =
    filtrarAudienciaSaas;

window.limparFiltrosAudienciaSaas =
    limparFiltrosAudienciaSaas;

window.atualizarAudienciaSaas =
    atualizarAudienciaSaas;


async function carregarDadosDaSecaoSaas(secaoId, opcoes = {}) {
    const forcar = Boolean(opcoes.forcar);

    if (!secaoId) {
        return;
    }

    if (secoesSaasCarregando.has(secaoId)) {
        return;
    }

    if (
        secoesSaasCarregadas.has(secaoId)
        && !forcar
    ) {
        return;
    }

    secoesSaasCarregando.add(secaoId);

    try {
        if (secaoId === "secao-saas-dashboard") {
            await carregarEmpresasSaasCompat();
            await carregarMetricasDashboardSaas();
            await carregarRiscoRetencaoSaas();
        }

        if (secaoId === "secao-saas-empresas") {
            await carregarEmpresasSaasCompat();
        }

        if (secaoId === "secao-saas-audiencia") {
            await carregarAudienciaSaas();
        }

        if (secaoId === "secao-saas-criar") {
            // Não precisa carregar dados externos.
        }

        if (secaoId === "secao-saas-avisos") {
            await carregarAvisosSaas();
        }

        if (secaoId === "secao-saas-suporte") {
            await carregarChamadosSaas();
        }

        if (secaoId === "secao-saas-assinaturas") {
            await carregarAssinaturasSaas();
        }

        secoesSaasCarregadas.add(secaoId);

    } catch (erro) {
        console.error(
            "Erro ao carregar seção SaaS:",
            secaoId,
            erro
        );

        tratarErroSaas(erro);

    } finally {
        secoesSaasCarregando.delete(secaoId);
    }
}


function invalidarSecaoSaas(secaoId) {
    secoesSaasCarregadas.delete(secaoId);
}


function invalidarSecoesSaas(secaoIds = []) {
    secaoIds.forEach((secaoId) => {
        invalidarSecaoSaas(secaoId);
    });
}


async function atualizarPainelSaas() {
    const secaoAtual =
        document.querySelector(".secao-saas.ativa")?.id
        || localStorage.getItem("gesto_saas_secao_ativa")
        || "secao-saas-dashboard";

    await carregarDadosDaSecaoSaas(
        secaoAtual,
        {
            forcar: true,
        }
    );

    exibirMensagemSaas(
        "Painel SaaS atualizado com sucesso."
    );
}

window.atualizarPainelSaas = atualizarPainelSaas;


function traduzirStatusAssinaturaSaas(status) {
    const mapa = {
        trial: "Teste",
        checkout_criado: "Checkout criado",
        checkout_concluido: "Checkout concluído",
        active: "Ativa",
        trialing: "Teste ativo",
        past_due: "Pagamento atrasado",
        unpaid: "Não pago",
        canceled: "Cancelada",
        incomplete: "Incompleta",
        incomplete_expired: "Expirada",
        desconhecido: "Desconhecido",
        desativada: "Desativada",
    };

    return mapa[status] || status || "Sem assinatura";
}


function obterPlanoPorCodigoSaas(codigo) {
    return planosAssinaturaSaasCache.find((plano) => {
        return plano.codigo === codigo;
    });
}


function renderizarPlanosAssinaturaSaas(planos) {
    const container = document.getElementById("planos-saas-grid");

    if (!container) {
        return;
    }

    if (!planos.length) {
        container.innerHTML = `
            <p class="texto-vazio-saas">
                Nenhum plano configurado.
            </p>
        `;

        return;
    }

    container.innerHTML = planos
        .map((plano) => {
            const destaque = plano.codigo === "anual"
                ? "destaque"
                : "";

            return `
                <article class="plano-saas-card ${destaque}">
                    <h3>${plano.nome}</h3>

                    <p>
                        Ideal para empresas que querem manter o sistema ativo
                        com previsibilidade.
                    </p>

                    <strong class="plano-saas-preco">
                        ${formatarMoedaSaas(plano.valor_mensal_equivalente)}/mês
                    </strong>

                    <span class="plano-saas-total">
                        Total do período: ${formatarMoedaSaas(plano.valor_total)}
                    </span>

                    ${
                        plano.desconto_percentual > 0
                            ? `
                                <span class="plano-saas-desconto">
                                    ${plano.desconto_percentual}% de desconto
                                </span>
                            `
                            : `
                                <span class="plano-saas-desconto">
                                    Sem fidelidade
                                </span>
                            `
                    }
                </article>
            `;
        })
        .join("");
}


function obterValorFiltroSaas(id) {
    const elemento = document.getElementById(id);

    if (!elemento) {
        return "";
    }

    return String(elemento.value || "").trim().toLowerCase();
}


function empresaCombinaComBuscaSaas(empresa, busca) {
    if (!busca) {
        return true;
    }

    const textoEmpresa = [
        empresa.nome,
        empresa.slug,
        empresa.email,
        empresa.telefone,
    ]
        .map((valor) => String(valor || "").toLowerCase())
        .join(" ");

    return textoEmpresa.includes(busca);
}


function empresaCombinaComStatusSaas(empresa, statusFiltro) {
    if (!statusFiltro) {
        return true;
    }

    const statusAssinatura = String(
        empresa.status_assinatura || ""
    ).trim().toLowerCase();

    const statusPagamento = String(
        empresa.status_pagamento || ""
    ).trim().toLowerCase();

    const empresaDesativada =
        statusAssinatura === "desativada";

    if (statusFiltro === "ativa") {
        return !empresaDesativada;
    }

    if (statusFiltro === "desativada") {
        return empresaDesativada;
    }

    if (statusFiltro === "em_dia") {
        return statusPagamento === "em_dia";
    }

    if (statusFiltro === "pendente") {
        return statusPagamento === "pendente";
    }

    if (statusFiltro === "cancelado") {
        return statusPagamento === "cancelado";
    }

    if (statusFiltro === "trial") {
        return (
            statusAssinatura === "trial"
            || statusAssinatura === "trialing"
        );
    }

    return true;
}


function empresaCombinaComPlanoSaas(empresa, planoFiltro) {
    if (!planoFiltro) {
        return true;
    }

    const planoEmpresa = String(
        empresa.plano_codigo || "sem_plano"
    ).trim().toLowerCase();

    return planoEmpresa === planoFiltro;
}


function obterEmpresasFiltradasSaas() {
    const busca = obterValorFiltroSaas(
        "filtro-busca-empresa-saas"
    );

    const statusFiltro = obterValorFiltroSaas(
        "filtro-status-empresa-saas"
    );

    const planoFiltro = obterValorFiltroSaas(
        "filtro-plano-empresa-saas"
    );

    return empresasAssinaturasSaasCache.filter((empresa) => {
        return (
            empresaCombinaComBuscaSaas(empresa, busca)
            && empresaCombinaComStatusSaas(empresa, statusFiltro)
            && empresaCombinaComPlanoSaas(empresa, planoFiltro)
        );
    });
}


function aplicarFiltrosEmpresasSaas() {
    const empresasFiltradas = obterEmpresasFiltradasSaas();

    renderizarAssinaturasEmpresasSaasSemAtualizarCache(
        empresasFiltradas
    );
}


function limparFiltrosEmpresasSaas() {
    const campoBusca = document.getElementById(
        "filtro-busca-empresa-saas"
    );

    const campoStatus = document.getElementById(
        "filtro-status-empresa-saas"
    );

    const campoPlano = document.getElementById(
        "filtro-plano-empresa-saas"
    );

    if (campoBusca) {
        campoBusca.value = "";
    }

    if (campoStatus) {
        campoStatus.value = "";
    }

    if (campoPlano) {
        campoPlano.value = "";
    }

    aplicarFiltrosEmpresasSaas();
}


function configurarFiltrosEmpresasSaas() {
    const campoBusca = document.getElementById(
        "filtro-busca-empresa-saas"
    );

    const campoStatus = document.getElementById(
        "filtro-status-empresa-saas"
    );

    const campoPlano = document.getElementById(
        "filtro-plano-empresa-saas"
    );

    if (campoBusca) {
        campoBusca.addEventListener(
            "input",
            aplicarFiltrosEmpresasSaas
        );
    }

    if (campoStatus) {
        campoStatus.addEventListener(
            "change",
            aplicarFiltrosEmpresasSaas
        );
    }

    if (campoPlano) {
        campoPlano.addEventListener(
            "change",
            aplicarFiltrosEmpresasSaas
        );
    }
}


function renderizarAssinaturasEmpresasSaas(empresas) {
    empresasAssinaturasSaasCache = empresas || [];

    renderizarAssinaturasEmpresasSaasSemAtualizarCache(
        empresasAssinaturasSaasCache
    );
}


function renderizarAssinaturasEmpresasSaasSemAtualizarCache(empresas) {
    const container = document.getElementById(
        "lista-assinaturas-empresas-saas"
    );

    if (!container) {
        return;
    }

    if (!empresas.length) {
        container.innerHTML = `
            <p class="texto-vazio-saas">
                Nenhuma empresa encontrada com os filtros atuais.
            </p>
        `;

        return;
    }

    container.innerHTML = empresas
    .map((empresa) => {
        const planoAtual = obterPlanoPorCodigoSaas(
            empresa.plano_codigo
        );

        const statusAssinatura = String(
            empresa.status_assinatura || ""
        ).toLowerCase();

        const empresaDesativada =
            statusAssinatura === "desativada";

        const pagamentoPendente =
            String(empresa.status_pagamento || "").toLowerCase() === "pendente";

        const pagamentoCancelado =
            String(empresa.status_pagamento || "").toLowerCase() === "cancelado";

        const empresaEmDia =
            String(empresa.status_pagamento || "").toLowerCase() === "em_dia";

        return `
            <article class="assinatura-empresa-card">
                    <div class="assinatura-empresa-info">
                    <h4>
                        ${empresa.nome}
                        ${empresaDesativada ? `<span class="badge-empresa-desativada">Desativada</span>` : ""}
                        ${empresaEmDia ? `<span class="badge-empresa-ativa">Em dia</span>` : ""}
                        ${pagamentoPendente ? `<span class="badge-empresa-pendente">Pendente</span>` : ""}
                        ${pagamentoCancelado && !empresaDesativada ? `<span class="badge-empresa-cancelada">Pagamento cancelado</span>` : ""}
                    </h4>

                        <p>
                            ${empresa.email || "Sem e-mail"}<br>
                            Tenant: ${empresa.slug}
                        </p>

                        <div class="assinatura-empresa-meta">
                            <span>
                                Assinatura: ${traduzirStatusAssinaturaSaas(empresa.status_assinatura)}
                            </span>

                            <span>
                                Plano: ${planoAtual ? planoAtual.nome : empresa.plano_nome || "Não definido"}
                            </span>

                            <span>
                                Pagamento: ${traduzirStatusPagamento(empresa.status_pagamento)}
                            </span>

                            <span>
                                Vencimento: ${formatarDataSaas(empresa.vencimento_plano)}
                            </span>
                        </div>
                    </div>

                    <div class="assinatura-empresa-acoes">
                        <div class="grupo-gateway-assinatura">
                            <strong>PAGAMENTO SEGURO</strong>

                            <label>
                                Plano
                                <select id="checkout-plano-saas-${empresa.id}">
                                    <option value="essencial">Essencial</option>
                                    <option value="profissional">Profissional</option>
                                    <option value="empresa">Empresa</option>
                                </select>
                            </label>

                            <label>
                                Ciclo
                                <select id="checkout-periodicidade-saas-${empresa.id}">
                                    <option value="mensal">Mensal</option>
                                    <option value="trimestral">Trimestral</option>
                                    <option value="semestral">Semestral</option>
                                    <option value="anual">Anual</option>
                                </select>
                            </label>

                            <button
                                type="button"
                                class="destaque"
                                onclick="criarCheckoutAssinaturaSaas(${empresa.id})"
                            >
                                Gerar checkout
                            </button>
                        </div>


                        <div class="grupo-gateway-assinatura">
                            <strong>Status da empresa</strong>

                            <button
                                type="button"
                                class="${empresaDesativada ? "btn-reativar-empresa-saas" : "btn-desativar-empresa-saas"}"
                                onclick="alterarStatusEmpresaSaas(${empresa.id}, ${empresaDesativada ? "true" : "false"})"
                            >
                                ${empresaDesativada ? "Reativar empresa" : "Desativar empresa"}
                            </button>

                            ${empresaDesativada ? `
                                <button
                                    type="button"
                                    class="btn-excluir-empresa-saas"
                                    onclick="excluirEmpresaTesteSaas(${empresa.id})"
                                >
                                    Excluir empresa de teste
                                </button>
                            ` : ""}
                        </div>
                    </div>
                </article>
            `;
        })
        .join("");
}


function formatarMoedaSaas(valor) {
    const numero = Number(valor || 0);

    return numero.toLocaleString("pt-BR", {
        style: "currency",
        currency: "BRL",
    });
}


function atualizarTextoElementoSaas(id, valor) {
    const elemento = document.getElementById(id);

    if (!elemento) {
        return;
    }

    elemento.innerText = valor;
}


function traduzirPlanoCodigoSaas(codigo) {
    const mapa = {
        mensal: "Mensal",
        trimestral: "Trimestral",
        anual: "Anual",
        sem_plano: "Sem plano",
    };

    return mapa[codigo] || codigo || "Não definido";
}


function renderizarMetricasDashboardSaas(metricas) {
    metricasDashboardSaasCache = metricas || null;

    if (!metricas) {
        return;
    }

    atualizarTextoElementoSaas(
        "metrica-total-empresas",
        metricas.total_empresas ?? 0
    );

    atualizarTextoElementoSaas(
        "metrica-total-ativas",
        metricas.total_ativas ?? 0
    );

    atualizarTextoElementoSaas(
        "metrica-total-desativadas",
        metricas.total_desativadas ?? 0
    );

    atualizarTextoElementoSaas(
        "metrica-receita-mensal",
        formatarMoedaSaas(metricas.receita_mensal_estimada)
    );

    atualizarTextoElementoSaas(
        "metrica-total-em-dia",
        metricas.total_em_dia ?? 0
    );

    atualizarTextoElementoSaas(
        "metrica-total-pendentes",
        metricas.total_pendentes ?? 0
    );

    atualizarTextoElementoSaas(
        "metrica-total-agendamentos",
        metricas.total_agendamentos ?? 0
    );

    const planoMaisUsado = metricas.plano_mais_usado;

    atualizarTextoElementoSaas(
        "metrica-plano-mais-usado",
        planoMaisUsado
            ? `${traduzirPlanoCodigoSaas(planoMaisUsado.codigo)} (${planoMaisUsado.total_empresas})`
            : "Não definido"
    );

    renderizarTabelaResumoEmpresasDashboardSaas(
        metricas.empresas || []
    );

    renderizarAlertasOperacionaisSaas(
        metricas.empresas || []
    );

    renderizarRankingAgendamentosSaas(
        metricas.empresas || []
    );
}


function renderizarTabelaResumoEmpresasDashboardSaas(empresas) {
    const container = document.getElementById(
        "tabela-resumo-empresas-dashboard-saas"
    );

    if (!container) {
        return;
    }

    if (!empresas.length) {
        container.innerHTML = `
            <p class="texto-vazio-saas">
            Nenhuma empresa encontrada com os filtros atuais.
            </p>
        `;

        return;
    }

    container.innerHTML = `
        <div class="tabela-scroll-saas">
            <table class="tabela-dashboard-saas">
                <thead>
                    <tr>
                        <th>Empresa</th>
                        <th>Plano</th>
                        <th>Status</th>
                        <th>Pagamento</th>
                        <th>Receita</th>
                        <th>Agendamentos</th>
                    </tr>
                </thead>

                <tbody>
                    ${empresas
                        .map((empresa) => {
                            const empresaDesativada =
                                empresa.empresa_desativada === true;

                            const pagamentoEmDia =
                                empresa.pagamento_em_dia === true;

                            return `
                                <tr>
                                    <td>
                                        <strong>${empresa.nome || "Sem nome"}</strong>
                                        <small>${empresa.slug || ""}</small>
                                    </td>

                                    <td>
                                        ${traduzirPlanoCodigoSaas(empresa.plano_codigo)}
                                    </td>

                                    <td>
                                        ${
                                            empresaDesativada
                                                ? `<span class="badge-empresa-desativada">Desativada</span>`
                                                : `<span class="badge-empresa-ativa">Ativa</span>`
                                        }
                                    </td>

                                    <td>
                                        ${
                                            pagamentoEmDia
                                                ? `<span class="badge-empresa-ativa">Em dia</span>`
                                                : `<span class="badge-empresa-pendente">${traduzirStatusPagamento(empresa.status_pagamento)}</span>`
                                        }
                                    </td>

                                    <td>
                                        ${formatarMoedaSaas(empresa.valor_mensal)}
                                    </td>

                                    <td>
                                        ${empresa.agendamentos_total ?? 0}
                                    </td>
                                </tr>
                            `;
                        })
                        .join("")}
                </tbody>
            </table>
        </div>
    `;
}


function definirLoadingDashboardSaas(ativo) {
    const dashboard = document.getElementById(
        "metricas-dashboard-saas"
    );

    const tabela = document.getElementById(
        "tabela-resumo-empresas-dashboard-saas"
    );

    const alertas = document.getElementById(
        "alertas-operacionais-saas"
    );

    const ranking = document.getElementById(
        "ranking-agendamentos-saas"
    );

    if (dashboard) {
        dashboard.classList.toggle(
            "carregando-saas",
            ativo
        );
    }

    const mensagem = `
        <p class="texto-vazio-saas loading-texto-saas">
            Carregando informações...
        </p>
    `;

    if (ativo) {
        if (tabela) tabela.innerHTML = mensagem;
        if (alertas) alertas.innerHTML = mensagem;
        if (ranking) ranking.innerHTML = mensagem;
    }
}


function atualizarMetricaRetencaoSaas(
    elementoId,
    valor
) {
    const elemento = document.getElementById(
        elementoId
    );

    if (!elemento) {
        return;
    }

    elemento.textContent = String(
        valor ?? 0
    );
}


function traduzirClassificacaoRetencaoSaas(
    classificacao
) {
    const mapa = {
        alto: "Alto risco",
        medio: "Risco m\u00e9dio",
        baixo: "Baixo risco",
        onboarding: "Onboarding",
        dados_insuficientes: "Dados insuficientes",
        interrompido: "Interrompido",
    };

    return (
        mapa[classificacao]
        || classificacao
        || "N\u00e3o classificado"
    );
}


function renderizarRiscoRetencaoSaas(dados) {
    const resumo = dados?.resumo || {};

    atualizarMetricaRetencaoSaas(
        "retencao-risco-alto-saas",
        resumo.alto
    );

    atualizarMetricaRetencaoSaas(
        "retencao-risco-medio-saas",
        resumo.medio
    );

    atualizarMetricaRetencaoSaas(
        "retencao-onboarding-saas",
        resumo.onboarding
    );

    atualizarMetricaRetencaoSaas(
        "retencao-dados-saas",
        resumo.dados_insuficientes
    );

    const lista = document.getElementById(
        "retencao-risco-lista-saas"
    );

    if (!lista) {
        return;
    }

    const empresas = Array.isArray(
        dados?.empresas
    )
        ? dados.empresas
        : [];

    riscoRetencaoEmpresasSaasCache = empresas;

    const prioridades = empresas.filter(
        (empresa) => {
            return [
                "alto",
                "medio",
            ].includes(
                empresa.classificacao_geral
            );
        }
    );

    if (!prioridades.length) {
        lista.innerHTML = `
            <div class="retencao-risco-vazio-saas">
                <strong>
                    Nenhuma empresa em risco alto ou m\u00e9dio.
                </strong>
                <span>
                    Onboarding e dados insuficientes continuam
                    acompanhados separadamente nos indicadores.
                </span>
            </div>
        `;

        return;
    }

    lista.innerHTML = prioridades
        .map((empresa) => {
            const classificacao = String(
                empresa.classificacao_geral || ""
            );

            const motivos = Array.isArray(
                empresa.motivos
            )
                ? empresa.motivos
                : [];

            const descricao = motivos.length
                ? motivos.join(" \u2022 ")
                : "Sinal de risco identificado pelo motor.";

            return `
                <article
                    class="retencao-risco-item-saas risco-${classificacao}"
                >
                    <div class="retencao-risco-item-principal-saas">
                        <div>
                            <strong>
                                ${empresa.nome || "Empresa sem nome"}
                            </strong>

                            <span>
                                ${empresa.slug || ""}
                            </span>
                        </div>

                        <span
                            class="retencao-risco-badge-saas risco-${classificacao}"
                        >
                            ${traduzirClassificacaoRetencaoSaas(
                                classificacao
                            )}
                        </span>
                    </div>

                    <p>${descricao}</p>

                    <div class="retencao-risco-item-meta-saas">
                        <span>
                            Financeiro:
                            ${empresa.risco_financeiro || "--"}
                        </span>

                        <span>
                            Uso:
                            ${empresa.risco_uso || "--"}
                        </span>

                        <span>
                            30d:
                            ${empresa.sinais?.criados_30d ?? 0}
                        </span>
                    </div>

                    <div class="retencao-risco-acoes-saas">
                        <button
                            type="button"
                            class="btn-retencao-recuperacao-saas"
                            onclick="abrirModalRecuperacaoSaas(
                                ${Number(empresa.barbearia_id)}
                            )"
                        >
                            Registrar ação
                        </button>
                    </div>
                </article>
            `;
        })
        .join("");
}


function escaparHtmlRecuperacaoSaas(valor) {
    return String(
        valor ?? ""
    )
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}


function traduzirStatusRecuperacaoSaas(status) {
    const mapa = {
        pendente: "Pendente",
        em_andamento: "Em andamento",
        concluida: "Conclu\u00edda",
        sem_sucesso: "Sem sucesso",
    };

    return (
        mapa[status]
        || status
        || "--"
    );
}


function formatarDataHoraRecuperacaoSaas(valor) {
    if (!valor) {
        return "--";
    }

    const data = new Date(
        valor
    );

    if (Number.isNaN(data.getTime())) {
        return "--";
    }

    return data.toLocaleString(
        "pt-BR"
    );
}


function obterEmpresaRiscoRetencaoSaas(barbeariaId) {
    return riscoRetencaoEmpresasSaasCache.find(
        (empresa) => (
            Number(empresa.barbearia_id)
            === Number(barbeariaId)
        )
    ) || null;
}


function renderizarHistoricoRecuperacaoSaas(acoes) {
    const lista = document.getElementById(
        "recuperacao-historico-saas"
    );

    if (!lista) {
        return;
    }

    const itens = Array.isArray(
        acoes
    )
        ? acoes
        : [];

    if (!itens.length) {
        lista.innerHTML = `
            <p class="texto-vazio-saas">
                Nenhuma a\u00e7\u00e3o de recupera\u00e7\u00e3o registrada.
            </p>
        `;

        return;
    }

    lista.innerHTML = itens
        .map((acao) => {
            const id = Number(
                acao.id
            );

            const status = String(
                acao.status || "pendente"
            );

            const motivo = escaparHtmlRecuperacaoSaas(
                acao.motivo || "--"
            );

            const observacao = escaparHtmlRecuperacaoSaas(
                acao.observacao || ""
            );

            const canal = escaparHtmlRecuperacaoSaas(
                acao.canal || "interno"
            );

            const criadoEm = escaparHtmlRecuperacaoSaas(
                formatarDataHoraRecuperacaoSaas(
                    acao.criado_em
                )
            );

            return `
                <article class="recuperacao-historico-item-saas">
                    <div class="recuperacao-historico-item-topo-saas">
                        <div>
                            <strong>${motivo}</strong>
                            <span>
                                ${canal} \u2022 ${criadoEm}
                            </span>
                        </div>

                        <select
                            aria-label="Status da a\u00e7\u00e3o"
                            onchange="atualizarStatusRecuperacaoSaas(
                                ${id},
                                this.value
                            )"
                        >
                            <option
                                value="pendente"
                                ${status === "pendente" ? "selected" : ""}
                            >
                                Pendente
                            </option>

                            <option
                                value="em_andamento"
                                ${status === "em_andamento" ? "selected" : ""}
                            >
                                Em andamento
                            </option>

                            <option
                                value="concluida"
                                ${status === "concluida" ? "selected" : ""}
                            >
                                Conclu\u00edda
                            </option>

                            <option
                                value="sem_sucesso"
                                ${status === "sem_sucesso" ? "selected" : ""}
                            >
                                Sem sucesso
                            </option>
                        </select>
                    </div>

                    ${
                        observacao
                            ? `<p>${observacao}</p>`
                            : ""
                    }

                    <small>
                        Status atual:
                        ${escaparHtmlRecuperacaoSaas(
                            traduzirStatusRecuperacaoSaas(
                                status
                            )
                        )}
                    </small>
                </article>
            `;
        })
        .join("");
}


async function carregarHistoricoRecuperacaoSaas(
    barbeariaId
) {
    const lista = document.getElementById(
        "recuperacao-historico-saas"
    );

    if (lista) {
        lista.innerHTML = `
            <p class="texto-vazio-saas">
                Carregando hist\u00f3rico...
            </p>
        `;
    }

    try {
        const resposta = await saasRequest(
            `/api/saas/retencao/recuperacao?barbearia_id=${Number(
                barbeariaId
            )}`
        );

        renderizarHistoricoRecuperacaoSaas(
            resposta?.acoes || []
        );

    } catch (erro) {
        tratarErroSaas(
            erro
        );

        if (lista) {
            lista.innerHTML = `
                <p class="texto-vazio-saas">
                    N\u00e3o foi poss\u00edvel carregar o hist\u00f3rico.
                </p>
            `;
        }
    }
}


async function abrirModalRecuperacaoSaas(
    barbeariaId
) {
    const empresa = obterEmpresaRiscoRetencaoSaas(
        barbeariaId
    );

    if (!empresa) {
        exibirMensagemSaas(
            "Empresa de risco n\u00e3o encontrada na lista atual.",
            "erro"
        );

        return;
    }

    const modal = document.getElementById(
        "modal-recuperacao-saas"
    );

    const campoId = document.getElementById(
        "recuperacao-empresa-id"
    );

    const subtitulo = document.getElementById(
        "recuperacao-modal-subtitulo"
    );

    const canal = document.getElementById(
        "recuperacao-canal"
    );

    const motivo = document.getElementById(
        "recuperacao-motivo"
    );

    const observacao = document.getElementById(
        "recuperacao-observacao"
    );

    if (
        !modal
        || !campoId
        || !canal
        || !motivo
        || !observacao
    ) {
        exibirMensagemSaas(
            "Modal de recupera\u00e7\u00e3o indispon\u00edvel.",
            "erro"
        );

        return;
    }

    campoId.value = String(
        Number(barbeariaId)
    );

    canal.value = "interno";
    motivo.value = "";
    observacao.value = "";

    if (subtitulo) {
        subtitulo.textContent =
            `${empresa.nome || "Empresa"} \u2022 `
            + `${empresa.slug || "tenant"}`;
    }

    modal.style.display = "flex";

    await carregarHistoricoRecuperacaoSaas(
        barbeariaId
    );
}


function fecharModalRecuperacaoSaas() {
    const modal = document.getElementById(
        "modal-recuperacao-saas"
    );

    if (modal) {
        modal.style.display = "none";
    }
}


async function salvarAcaoRecuperacaoSaas(event) {
    event.preventDefault();

    const campoId = document.getElementById(
        "recuperacao-empresa-id"
    );

    const canal = document.getElementById(
        "recuperacao-canal"
    );

    const motivo = document.getElementById(
        "recuperacao-motivo"
    );

    const observacao = document.getElementById(
        "recuperacao-observacao"
    );

    const botao = document.getElementById(
        "btn-salvar-recuperacao-saas"
    );

    const barbeariaId = Number(
        campoId?.value
    );

    const motivoValor = String(
        motivo?.value || ""
    ).trim();

    if (
        !barbeariaId
        || motivoValor.length < 3
    ) {
        exibirMensagemSaas(
            "Informe um motivo com pelo menos 3 caracteres.",
            "aviso"
        );

        return;
    }

    if (botao) {
        botao.disabled = true;
        botao.textContent =
            "Registrando...";
    }

    try {
        await saasRequest(
            `/api/saas/retencao/recuperacao/${barbeariaId}`,
            {
                method: "POST",
                body: {
                    canal: canal?.value || "interno",
                    motivo: motivoValor,
                    observacao:
                        String(
                            observacao?.value || ""
                        ).trim()
                        || null,
                },
            }
        );

        exibirMensagemSaas(
            "A\u00e7\u00e3o de recupera\u00e7\u00e3o registrada."
        );

        if (motivo) {
            motivo.value = "";
        }

        if (observacao) {
            observacao.value = "";
        }

        await carregarHistoricoRecuperacaoSaas(
            barbeariaId
        );

    } catch (erro) {
        tratarErroSaas(
            erro
        );

    } finally {
        if (botao) {
            botao.disabled = false;
            botao.textContent =
                "Registrar a\u00e7\u00e3o";
        }
    }
}


async function atualizarStatusRecuperacaoSaas(
    acaoId,
    status
) {
    const campoId = document.getElementById(
        "recuperacao-empresa-id"
    );

    const barbeariaId = Number(
        campoId?.value
    );

    try {
        await saasRequest(
            `/api/saas/retencao/recuperacao/${Number(
                acaoId
            )}`,
            {
                method: "PATCH",
                body: {
                    status,
                },
            }
        );

        exibirMensagemSaas(
            "Status da a\u00e7\u00e3o atualizado."
        );

        if (barbeariaId) {
            await carregarHistoricoRecuperacaoSaas(
                barbeariaId
            );
        }

    } catch (erro) {
        tratarErroSaas(
            erro
        );

        if (barbeariaId) {
            await carregarHistoricoRecuperacaoSaas(
                barbeariaId
            );
        }
    }
}


function formatarPercentualRetencaoSaas(valor) {
    if (
        valor === null
        || valor === undefined
    ) {
        return "--";
    }

    const numero = Number(
        valor
    );

    if (!Number.isFinite(numero)) {
        return "--";
    }

    return `${numero.toFixed(2)}%`;
}


function traduzirEstadoRetencaoHistoricaSaas(estado) {
    const mapa = {
        sem_baseline: "Sem baseline",
        janela_em_formacao: "Janela em forma\u00e7\u00e3o",
        sem_coorte_elegivel: "Sem coorte eleg\u00edvel",
        observavel: "Hist\u00f3rico observ\u00e1vel",
    };

    return (
        mapa[estado]
        || estado
        || "Estado desconhecido"
    );
}


function renderizarRetencaoHistoricaSaas(dados) {
    const status = document.getElementById(
        "retencao-historico-status-saas"
    );

    const taxaRetencao = document.getElementById(
        "retencao-historico-taxa-saas"
    );

    const taxaChurn = document.getElementById(
        "retencao-historico-churn-saas"
    );

    const coorte = document.getElementById(
        "retencao-historico-coorte-saas"
    );

    const formacao = document.getElementById(
        "retencao-historico-formacao-saas"
    );

    const explicacao = document.getElementById(
        "retencao-historico-explicacao-saas"
    );

    const estado = String(
        dados?.estado || ""
    );

    if (status) {
        status.textContent =
            traduzirEstadoRetencaoHistoricaSaas(
                estado
            );

        status.dataset.estado =
            estado;
    }

    if (taxaRetencao) {
        taxaRetencao.textContent =
            formatarPercentualRetencaoSaas(
                dados?.taxa_retencao_pct
            );
    }

    if (taxaChurn) {
        taxaChurn.textContent =
            formatarPercentualRetencaoSaas(
                dados?.taxa_churn_pct
            );
    }

    if (coorte) {
        coorte.textContent = String(
            dados?.clientes_coorte_madura
            ?? 0
        );
    }

    if (formacao) {
        formacao.textContent = String(
            dados?.baselines_em_formacao
            ?? 0
        );
    }

    if (!explicacao) {
        return;
    }

    if (estado === "janela_em_formacao") {
        const dias = Number(
            dados?.janela_minima_dias
            ?? 30
        );

        explicacao.textContent =
            `Janela em forma\u00e7\u00e3o: `
            + `as taxas ser\u00e3o exibidas somente `
            + `ap\u00f3s ${dias} dias completos de observa\u00e7\u00e3o.`;

        return;
    }

    if (estado === "sem_baseline") {
        explicacao.textContent =
            "Ainda n\u00e3o existe baseline observacional "
            + "para calcular reten\u00e7\u00e3o e churn.";

        return;
    }

    if (estado === "sem_coorte_elegivel") {
        explicacao.textContent =
            "A janela m\u00ednima foi atingida, mas ainda "
            + "n\u00e3o existe coorte paga eleg\u00edvel para a taxa.";

        return;
    }

    if (estado === "observavel") {
        const cancelamentos = Number(
            dados?.cancelamentos_observados
            ?? 0
        );

        const reativacoes = Number(
            dados?.reativacoes_observadas
            ?? 0
        );

        explicacao.textContent =
            `Hist\u00f3rico real desde a baseline: `
            + `${cancelamentos} cancelamento(s) e `
            + `${reativacoes} reativa\u00e7\u00e3o(\u00f5es) observados.`;

        return;
    }

    explicacao.textContent =
        "Estado hist\u00f3rico indispon\u00edvel.";
}


function definirLoadingRetencaoHistoricaSaas() {
    const status = document.getElementById(
        "retencao-historico-status-saas"
    );

    const explicacao = document.getElementById(
        "retencao-historico-explicacao-saas"
    );

    if (status) {
        status.textContent =
            "Carregando...";
    }

    if (explicacao) {
        explicacao.textContent =
            "Carregando hist\u00f3rico observ\u00e1vel...";
    }
}


async function carregarRetencaoHistoricaSaas() {
    definirLoadingRetencaoHistoricaSaas();

    try {
        const dados = await saasRequest(
            "/api/saas/retencao/metricas-historicas"
        );

        renderizarRetencaoHistoricaSaas(
            dados
        );

    } catch (erro) {
        console.error(
            "Erro ao carregar retencao historica:",
            erro
        );

        const status = document.getElementById(
            "retencao-historico-status-saas"
        );

        const explicacao = document.getElementById(
            "retencao-historico-explicacao-saas"
        );

        if (status) {
            status.textContent =
                "Indispon\u00edvel";
        }

        if (explicacao) {
            explicacao.textContent =
                "N\u00e3o foi poss\u00edvel carregar "
                + "o hist\u00f3rico de reten\u00e7\u00e3o.";
        }
    }
}


function definirLoadingRiscoRetencaoSaas() {
    const lista = document.getElementById(
        "retencao-risco-lista-saas"
    );

    if (!lista) {
        return;
    }

    lista.innerHTML = `
        <p class="texto-vazio-saas loading-texto-saas">
            Carregando risco de reten\u00e7\u00e3o...
        </p>
    `;
}


async function carregarRiscoRetencaoSaas() {
    definirLoadingRiscoRetencaoSaas();

    try {
        const dados = await saasRequest(
            "/api/saas/retencao/risco"
        );

        renderizarRiscoRetencaoSaas(
            dados
        );

        await carregarRetencaoHistoricaSaas();

    } catch (erro) {
        console.error(
            "Erro ao carregar risco de retencao:",
            erro
        );

        const lista = document.getElementById(
            "retencao-risco-lista-saas"
        );

        if (lista) {
            lista.innerHTML = `
                <p class="texto-vazio-saas">
                    N\u00e3o foi poss\u00edvel carregar
                    os indicadores de reten\u00e7\u00e3o.
                </p>
            `;
        }
    }
}


async function carregarMetricasDashboardSaas() {
    definirLoadingDashboardSaas(true);

    try {
        const metricas = await saasRequest(
            "/api/saas/dashboard/metricas"
        );

        renderizarMetricasDashboardSaas(metricas);

    } catch (erro) {
        tratarErroSaas(erro);

    } finally {
        definirLoadingDashboardSaas(false);
    }
}


function escaparCampoCsvSaas(valor) {
    const texto = String(valor ?? "");

    if (
        texto.includes(";")
        || texto.includes('"')
        || texto.includes("\n")
        || texto.includes("\r")
    ) {
        return `"${texto.replaceAll('"', '""')}"`;
    }

    return texto;
}


function gerarCsvSaas(cabecalhos, linhas) {
    const conteudoCabecalho = cabecalhos
        .map(escaparCampoCsvSaas)
        .join(";");

    const conteudoLinhas = linhas.map((linha) => {
        return linha
            .map(escaparCampoCsvSaas)
            .join(";");
    });

    return [
        conteudoCabecalho,
        ...conteudoLinhas,
    ].join("\n");
}


function baixarArquivoCsvSaas(nomeArquivo, conteudoCsv) {
    const blob = new Blob(
        [`\uFEFF${conteudoCsv}`],
        {
            type: "text/csv;charset=utf-8;",
        }
    );

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = nomeArquivo;

    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);

    URL.revokeObjectURL(url);
}


function obterDataArquivoSaas() {
    const agora = new Date();

    const ano = agora.getFullYear();
    const mes = String(agora.getMonth() + 1).padStart(2, "0");
    const dia = String(agora.getDate()).padStart(2, "0");

    return `${ano}-${mes}-${dia}`;
}


function exportarEmpresasSaasCsv() {
    const empresas = empresasAssinaturasSaasCache || [];

    if (!empresas.length) {
        exibirMensagemSaas(
            "Nenhuma empresa encontrada com os filtros atuais disponível para exportar."
        );
        return;
    }

    const cabecalhos = [
        "ID",
        "Nome",
        "Slug",
        "E-mail",
        "Plano",
        "Periodicidade",
        "Valor mensal",
        "Plano ativo",
        "Status assinatura",
        "Status pagamento",
        "Gateway",
        "Vencimento",
    ];

    const linhas = empresas.map((empresa) => [
        empresa.id,
        empresa.nome,
        empresa.slug,
        empresa.email,
        empresa.plano_codigo,
        empresa.plano_periodicidade,
        empresa.valor_mensal,
        empresa.plano_ativo ? "Sim" : "Não",
        empresa.status_assinatura,
        empresa.status_pagamento,
        empresa.gateway_pagamento,
        empresa.vencimento_plano,
    ]);

    const csv = gerarCsvSaas(
        cabecalhos,
        linhas
    );

    baixarArquivoCsvSaas(
        `gesto-empresas-${obterDataArquivoSaas()}.csv`,
        csv
    );
}


function exportarMetricasSaasCsv() {
    const metricas = metricasDashboardSaasCache;

    if (!metricas) {
        exibirMensagemSaas(
            "Métricas ainda não carregadas."
        );
        return;
    }

    const cabecalhos = [
        "Métrica",
        "Valor",
    ];

    const planoMaisUsado = metricas.plano_mais_usado
        ? `${traduzirPlanoCodigoSaas(metricas.plano_mais_usado.codigo)} (${metricas.plano_mais_usado.total_empresas})`
        : "Não definido";

    const linhas = [
        ["Total de empresas", metricas.total_empresas ?? 0],
        ["Empresas ativas", metricas.total_ativas ?? 0],
        ["Empresas desativadas", metricas.total_desativadas ?? 0],
        ["Pagamentos em dia", metricas.total_em_dia ?? 0],
        ["Pagamentos pendentes", metricas.total_pendentes ?? 0],
        ["Pagamentos cancelados", metricas.total_canceladas ?? 0],
        ["Empresas em trial", metricas.total_trial ?? 0],
        ["Receita mensal estimada", metricas.receita_mensal_estimada ?? 0],
        ["Total de agendamentos", metricas.total_agendamentos ?? 0],
        ["Plano mais usado", planoMaisUsado],
    ];

    const csv = gerarCsvSaas(
        cabecalhos,
        linhas
    );

    baixarArquivoCsvSaas(
        `gesto-metricas-saas-${obterDataArquivoSaas()}.csv`,
        csv
    );
}


function exportarRankingSaasCsv() {
    const metricas = metricasDashboardSaasCache;
    const empresas = metricas?.empresas || [];

    if (!empresas.length) {
        exibirMensagemSaas(
            "Nenhuma empresa encontrada com os filtros atuais disponível para ranking."
        );
        return;
    }

    const ranking = [...empresas]
        .sort((a, b) => {
            return Number(b.agendamentos_total || 0)
                - Number(a.agendamentos_total || 0);
        });

    const cabecalhos = [
        "Posição",
        "Empresa",
        "Slug",
        "Plano",
        "Status assinatura",
        "Status pagamento",
        "Agendamentos",
    ];

    const linhas = ranking.map((empresa, indice) => [
        indice + 1,
        empresa.nome,
        empresa.slug,
        empresa.plano_codigo,
        empresa.status_assinatura,
        empresa.status_pagamento,
        empresa.agendamentos_total ?? 0,
    ]);

    const csv = gerarCsvSaas(
        cabecalhos,
        linhas
    );

    baixarArquivoCsvSaas(
        `gesto-ranking-agendamentos-${obterDataArquivoSaas()}.csv`,
        csv
    );
}


function exportarAlertasSaasCsv() {
    const metricas = metricasDashboardSaasCache;
    const empresas = metricas?.empresas || [];

    if (!empresas.length) {
        exibirMensagemSaas(
            "Nenhum alerta operacional no momento. Tudo certo por aqui."
        );
        return;
    }

    const alertas = obterAlertasOperacionaisSaas(
        empresas
    );

    if (!alertas.length) {
        exibirMensagemSaas(
            "Nenhuma empresa encontrada com os filtros atuais operacional para exportar."
        );
        return;
    }

    const cabecalhos = [
        "Tipo",
        "Empresa",
        "Descrição",
        "Prioridade",
    ];

    const linhas = alertas.map((alerta) => [
        alerta.tipo,
        alerta.titulo,
        alerta.descricao,
        alerta.prioridade,
    ]);

    const csv = gerarCsvSaas(
        cabecalhos,
        linhas
    );

    baixarArquivoCsvSaas(
        `gesto-alertas-operacionais-${obterDataArquivoSaas()}.csv`,
        csv
    );
}


async function carregarPlanosAssinaturaSaas() {
    const planos = await saasRequest(
        "/api/saas/assinaturas/planos"
    );

    planosAssinaturaSaasCache = planos;

    renderizarPlanosAssinaturaSaas(planos);

    return planos;
}


async function carregarAssinaturasSaas() {
    const containerPlanos = document.getElementById("planos-saas-grid");

    const containerEmpresas = document.getElementById(
        "lista-assinaturas-empresas-saas"
    );

    if (containerPlanos) {
        containerPlanos.innerHTML = "Carregando planos...";
    }

    if (containerEmpresas) {
        containerEmpresas.innerHTML = "Carregando empresas...";
    }

    try {
        const planos = await carregarPlanosAssinaturaSaas();

        const respostaEmpresas = await saasRequest(
            "/api/saas/barbearias"
        );

        const empresas = Array.isArray(respostaEmpresas)
            ? respostaEmpresas
            : (
                respostaEmpresas?.barbearias
                || respostaEmpresas?.clientes
                || respostaEmpresas?.empresas
                || respostaEmpresas?.items
                || []
            );

        clientesSaasCache = empresas;

        try {
            atualizarResumoSaas(empresas);

        } catch (erroResumo) {
            console.warn(
                "Resumo SaaS não atualizado nesta seção:",
                erroResumo
            );
        }

        renderizarAssinaturasEmpresasSaas(empresas);

        return {
            planos,
            empresas,
        };

    } catch (erro) {
        console.error(
            "Erro ao carregar assinaturas SaaS:",
            erro
        );

        if (containerEmpresas) {
            containerEmpresas.innerHTML = `
                <p class="texto-vazio-saas">
                    Não foi possível carregar as empresas.
                    ${erro.message || ""}
                </p>
            `;
        }

        tratarErroSaas(erro);
    }
}


async function criarCheckoutAssinaturaSaas(empresaId) {
    const seletorPlano = document.getElementById(
        `checkout-plano-saas-${empresaId}`
    );

    const seletorPeriodicidade = document.getElementById(
        `checkout-periodicidade-saas-${empresaId}`
    );

    const planoCodigo = String(
        seletorPlano?.value || ""
    ).trim().toLowerCase();

    const periodicidade = String(
        seletorPeriodicidade?.value || ""
    ).trim().toLowerCase();

    if (!planoCodigo || !periodicidade) {
        exibirMensagemSaas(
            "Selecione o plano e o ciclo de cobranca.",
            "erro"
        );
        return;
    }

    const confirmar = window.confirm(
        `Deseja gerar checkout do plano ${planoCodigo.toUpperCase()} com ciclo ${periodicidade.toUpperCase()} para esta empresa?`
    );

    if (!confirmar) {
        return;
    }

    try {
        const resposta = await saasRequest(
            "/api/saas/assinaturas/checkout",
            {
                method: "POST",
                body: {
                    barbearia_id: empresaId,
                    plano_codigo: planoCodigo,
                    periodicidade,
                },
            }
        );

        console.log(
            "Resposta pagamento seguro.",
            resposta
        );

        if (
            !resposta
            || !resposta.checkout_url
        ) {
            exibirMensagemSaas(
                "Pagamento iniciado, mas n?o foi poss?vel abrir a p?gina de pagamento.",
                "erro"
            );

            return;
        }

        invalidarSecoesSaas([
            "secao-saas-dashboard",
            "secao-saas-empresas",
            "secao-saas-assinaturas",
        ]);

        window.location.href = resposta.checkout_url;

    } catch (erro) {
        tratarErroSaas(erro);
    }
}

async function criarCheckoutMercadoPagoSaas(empresaId, planoCodigo) {
    const confirmar = window.confirm(
        `Deseja gerar pagamento online do plano ${planoCodigo.toUpperCase()} para esta empresa?`
    );

    if (!confirmar) {
        return;
    }

    try {
        const resposta = await saasRequest(
            "/api/saas/mercado-pago/checkout",
            {
                method: "POST",
                body: {
                    barbearia_id: empresaId,
                    plano_codigo: planoCodigo,
                },
            }
        );

        console.log(
            "Resposta pagamento online:",
            resposta
        );

        if (
            !resposta
            || !resposta.checkout_url
        ) {
            exibirMensagemSaas(
               "Pagamento iniciado, mas não foi possível abrir a página de pagamento.",
                "erro"
            );

            return;
        }

        invalidarSecoesSaas([
            "secao-saas-dashboard",
            "secao-saas-empresas",
            "secao-saas-assinaturas",
        ]);

        window.location.href = resposta.checkout_url;

    } catch (erro) {
        tratarErroSaas(erro);
    }
}


function tratarRetornoPagamentosSaas() {
    const parametros = new URLSearchParams(
        window.location.search
    );

    const statusStripe = parametros.get("stripe");
    const statusMercadoPago = parametros.get("mercado_pago");

    if (
        !statusStripe
        && !statusMercadoPago
    ) {
        return;
    }

    if (statusStripe === "sucesso") {
        exibirMensagemSaas(
            "Pagamento recebido. Atualizando assinatura..."
        );

        localStorage.setItem(
            "gesto_saas_secao_ativa",
            "secao-saas-assinaturas"
        );
    }

    if (statusStripe === "cancelado") {
        exibirMensagemSaas(
            "Checkout cancelado. Nenhuma alteração foi feita.",
            "erro"
        );
    }

    if (statusMercadoPago === "sucesso") {
        exibirMensagemSaas(
            "Pagamento recebido. Atualizando assinatura..."
        );

        localStorage.setItem(
            "gesto_saas_secao_ativa",
            "secao-saas-assinaturas"
        );
    }

    if (statusMercadoPago === "pendente") {
        exibirMensagemSaas(
            "Pagamento está pendente. Atualize mais tarde para conferir.",
            "erro"
        );

        localStorage.setItem(
            "gesto_saas_secao_ativa",
            "secao-saas-assinaturas"
        );
    }

    if (statusMercadoPago === "falha") {
        exibirMensagemSaas(
            "Pagamento não foi concluído.",
            "erro"
        );

        localStorage.setItem(
            "gesto_saas_secao_ativa",
            "secao-saas-assinaturas"
        );
    }

    invalidarSecoesSaas([
        "secao-saas-dashboard",
        "secao-saas-empresas",
        "secao-saas-assinaturas",
    ]);

    const urlLimpa = `${window.location.origin}${window.location.pathname}`;

    window.history.replaceState(
        {},
        document.title,
        urlLimpa
    );
}

async function alterarStatusEmpresaSaas(barbeariaId, ativar) {
    const acao = ativar ? "reativar" : "desativar";

    const confirmar = window.confirm(
        ativar
            ? "Deseja reativar esta empresa? A agenda pública e os pagamentos voltarão a funcionar conforme as regras do plano."
            : "Deseja desativar esta empresa? A agenda pública será bloqueada e pagamentos não poderão reativar a conta automaticamente."
    );

    if (!confirmar) {
        return;
    }

    try {
        await saasRequest(
            `/api/saas/barbearias/${barbeariaId}/ativacao`,
            {
                method: "PUT",
                body: {
                    ativa: ativar,
                },
            }
        );

        exibirMensagemSaas(
            ativar
                ? "Empresa reativada com sucesso."
                : "Empresa desativada com sucesso."
        );

        invalidarSecoesSaas([
            "secao-saas-dashboard",
            "secao-saas-empresas",
            "secao-saas-assinaturas",
        ]);

        await carregarDadosDaSecaoSaas(
            "secao-saas-assinaturas",
            {
                forcar: true,
            }
        );

        await carregarMetricasDashboardSaas();
            await carregarRiscoRetencaoSaas();


    } catch (erro) {
        tratarErroSaas(erro);
    }
}


function obterAlertasOperacionaisSaas(empresas) {
    const alertas = [];

    empresas.forEach((empresa) => {
        const statusPagamento = String(
            empresa.status_pagamento || ""
        ).trim().toLowerCase();

        const statusAssinatura = String(
            empresa.status_assinatura || ""
        ).trim().toLowerCase();

        const semPlano =
            !empresa.plano_codigo
            || empresa.plano_codigo === "sem_plano";

        if (empresa.empresa_desativada === true) {
            alertas.push({
                tipo: "desativada",
                titulo: empresa.nome || "Empresa sem nome",
                descricao: "Empresa desativada manualmente pelo SaaS Master.",
                prioridade: 1,
            });

            return;
        }

        if (statusPagamento === "pendente") {
            alertas.push({
                tipo: "pendente",
                titulo: empresa.nome || "Empresa sem nome",
                descricao: "Pagamento pendente. Acompanhe para evitar bloqueio.",
                prioridade: 2,
            });
        }

        if (statusPagamento === "cancelado") {
            alertas.push({
                tipo: "cancelada",
                titulo: empresa.nome || "Empresa sem nome",
                descricao: "Pagamento cancelado ou assinatura interrompida.",
                prioridade: 3,
            });
        }

        if (semPlano) {
            alertas.push({
                tipo: "sem-plano",
                titulo: empresa.nome || "Empresa sem nome",
                descricao: "Empresa sem plano definido.",
                prioridade: 4,
            });
        }

        if (
            statusAssinatura === "trial"
            || statusAssinatura === "trialing"
        ) {
            alertas.push({
                tipo: "trial",
                titulo: empresa.nome || "Empresa sem nome",
                descricao: "Empresa em período de teste.",
                prioridade: 5,
            });
        }
    });

    return alertas.sort((a, b) => a.prioridade - b.prioridade);
}


function renderizarAlertasOperacionaisSaas(empresas) {
    const container = document.getElementById(
        "alertas-operacionais-saas"
    );

    if (!container) {
        return;
    }

    const alertas = obterAlertasOperacionaisSaas(empresas);

    if (!alertas.length) {
        container.innerHTML = `
            <p class="texto-vazio-saas">
                Nenhum alerta operacional no momento.
            </p>
        `;

        return;
    }

    container.innerHTML = alertas
        .map((alerta) => {
            return `
                <article class="alerta-operacional-saas alerta-${alerta.tipo}">
                    <div>
                        <strong>${alerta.titulo}</strong>
                        <p>${alerta.descricao}</p>
                    </div>

                    <span>${alerta.tipo.replace("-", " ")}</span>
                </article>
            `;
        })
        .join("");
}


function renderizarRankingAgendamentosSaas(empresas) {
    const container = document.getElementById(
        "ranking-agendamentos-saas"
    );

    if (!container) {
        return;
    }

    const ranking = [...empresas]
        .sort((a, b) => {
            return Number(b.agendamentos_total || 0)
                - Number(a.agendamentos_total || 0);
        })
        .slice(0, 5);

    if (!ranking.length) {
        container.innerHTML = `
            <p class="texto-vazio-saas">
            Ainda não há agendamentos suficientes para montar um ranking.
            </p>
        `;

        return;
    }

    container.innerHTML = ranking
        .map((empresa, indice) => {
            const posicao = indice + 1;

            return `
                <article class="item-ranking-saas">
                    <div class="posicao-ranking-saas">
                        ${posicao}
                    </div>

                    <div class="info-ranking-saas">
                        <strong>${empresa.nome || "Empresa sem nome"}</strong>
                        <span>${empresa.slug || ""}</span>
                    </div>

                    <div class="total-ranking-saas">
                        <strong>${empresa.agendamentos_total ?? 0}</strong>
                        <span>agendamentos</span>
                    </div>
                </article>
            `;
        })
        .join("");
}


async function excluirEmpresaTesteSaas(barbeariaId) {
    const confirmacaoEsperada = `EXCLUIR-${barbeariaId}`;

    const primeiraConfirmacao = window.confirm(
        "Atenção: esta ação apagará permanentemente a empresa e dados relacionados. " +
        "Use somente para empresas de teste. Deseja continuar?"
    );

    if (!primeiraConfirmacao) {
        return;
    }

    const confirmacaoDigitada = window.prompt(
        `Para confirmar a exclusão, digite exatamente: ${confirmacaoEsperada}`
    );

    if (confirmacaoDigitada !== confirmacaoEsperada) {
        exibirMensagemSaas(
            "Exclusão cancelada. Confirmação inválida."
        );
        return;
    }

    try {
        const resposta = await saasRequest(
            `/api/saas/barbearias/${barbeariaId}`,
            {
                method: "DELETE",
                body: {
                    confirmacao: confirmacaoDigitada,
                },
            }
        );

        exibirMensagemSaas(
            resposta.mensagem || "Empresa excluída com sucesso."
        );

        invalidarSecoesSaas([
            "secao-saas-dashboard",
            "secao-saas-empresas",
            "secao-saas-assinaturas",
        ]);

        await carregarDadosDaSecaoSaas(
            "secao-saas-assinaturas",
            {
                forcar: true,
            }
        );

        await carregarMetricasDashboardSaas();
            await carregarRiscoRetencaoSaas();

    } catch (erro) {
        tratarErroSaas(erro);
    }
}


function exibirBannerComercialSaas() {
    const banner = document.getElementById(
        "banner-comercial-saas"
    );

    if (!banner) {
        return;
    }

    const dispensado = localStorage.getItem(
        BANNER_COMERCIAL_SAAS_KEY
    );

    if (dispensado === "true") {
        banner.classList.remove("visivel");
        return;
    }

    banner.classList.add("visivel");
}


function dispensarBannerComercialSaas() {
    localStorage.setItem(
        BANNER_COMERCIAL_SAAS_KEY,
        "true"
    );

    const banner = document.getElementById(
        "banner-comercial-saas"
    );

    if (banner) {
        banner.classList.remove("visivel");
    }
}


    window.dispensarBannerComercialSaas =
        dispensarBannerComercialSaas;


async function iniciarPainelSaas() {
    melhorarTelaLoginSaas();

    const formLoginSaas = document.getElementById("form-login-saas");

    if (formLoginSaas) {
        formLoginSaas.addEventListener(
            "submit",
            realizarLoginSaas
        );
    }

    const formNovaBarbearia = document.getElementById(
        "form-nova-barbearia"
    );

    if (formNovaBarbearia) {
        formNovaBarbearia.addEventListener(
            "submit",
            criarNovoCliente
        );
    }

    const formAvisoSaas = document.getElementById("form-aviso-saas");

    if (formAvisoSaas) {
        formAvisoSaas.addEventListener(
            "submit",
            criarAvisoSaas
        );
    }

    const formFinanceiro = document.getElementById(
        "form-financeiro-saas"
    );

    if (formFinanceiro) {
        formFinanceiro.addEventListener(
            "submit",
            salvarFinanceiroEmpresa
        );
    }

    const botaoSair = document.getElementById("btn-sair-saas");

    if (botaoSair) {
        botaoSair.addEventListener(
            "click",
            fazerLogoutSaas
        );
    }

    if (!obterTokenSaas()) {
        exibirLoginSaas();
        return;
    }

    exibirPainelSaas();

    configurarFiltrosEmpresasSaas();

    exibirBannerComercialSaas();

    tratarRetornoPagamentosSaas();

    inicializarNavegacaoSaas();
    }

window.addEventListener(
    "DOMContentLoaded",
    iniciarPainelSaas
);

window.abrirModalConfiguracaoEmpresa = abrirModalConfiguracaoEmpresa;
window.fecharModalConfiguracaoEmpresa = fecharModalConfiguracaoEmpresa;
window.copiarLinkPublicoEmpresa = copiarLinkPublicoEmpresa;
window.copiarLinkAdminEmpresa = copiarLinkAdminEmpresa;
window.redefinirSenhaEmpresa = redefinirSenhaEmpresa;
window.carregarDiagnosticoEmpresa = carregarDiagnosticoEmpresa;
window.salvarConfiguracaoEmpresa = salvarConfiguracaoEmpresa;
window.carregarAvisosSaas = carregarAvisosSaas;
window.alternarStatusAvisoSaas = alternarStatusAvisoSaas;
window.carregarAssinaturasSaas = carregarAssinaturasSaas;
window.criarCheckoutAssinaturaSaas = criarCheckoutAssinaturaSaas;
window.criarCheckoutMercadoPagoSaas = criarCheckoutMercadoPagoSaas;
window.alterarStatusEmpresaSaas = alterarStatusEmpresaSaas;
window.excluirEmpresaTesteSaas = excluirEmpresaTesteSaas;
window.limparFiltrosEmpresasSaas = limparFiltrosEmpresasSaas;
window.exportarEmpresasSaasCsv = exportarEmpresasSaasCsv;
window.exportarMetricasSaasCsv = exportarMetricasSaasCsv;
window.exportarRankingSaasCsv = exportarRankingSaasCsv;
window.exportarAlertasSaasCsv = exportarAlertasSaasCsv;

window.abrirModalRecuperacaoSaas =
    abrirModalRecuperacaoSaas;

window.fecharModalRecuperacaoSaas =
    fecharModalRecuperacaoSaas;

window.salvarAcaoRecuperacaoSaas =
    salvarAcaoRecuperacaoSaas;

window.atualizarStatusRecuperacaoSaas =
    atualizarStatusRecuperacaoSaas;

function criarCampoLoginSaas(input, labelText) {
    if (!input) {
        return null;
    }

    const campoExistente = input.closest(".saas-campo");

    if (campoExistente) {
        return campoExistente;
    }

    const campo = document.createElement("div");
    campo.className = "saas-campo";

    const label = document.createElement("label");
    label.className = "saas-campo-label";

    if (input.id) {
        label.setAttribute("for", input.id);
    }

    label.textContent = labelText;

    input.classList.add("saas-input-login");

    input.parentNode.insertBefore(campo, input);
    campo.appendChild(label);
    campo.appendChild(input);

    return campo;
}


function melhorarTelaLoginSaas() {
    const tela = document.getElementById(
        "tela-login-saas"
    );

    if (!tela) {
        return;
    }

    const box = tela.querySelector(".login-box");

    if (!box || box.dataset.loginSaasEnhancement === "true") {
        return;
    }

    box.dataset.loginSaasEnhancement = "true";
    box.classList.add("saas-login-card");

    const titulo = box.querySelector("h2");
    const descricao = box.querySelector(
        "p:not(#msg-erro-login-saas)"
    );
    const form = document.getElementById(
        "form-login-saas"
    );
    const emailInput = document.getElementById(
        "login-saas-email"
    );
    const senhaInput = document.getElementById(
        "login-saas-senha"
    );
    const mensagemErro = document.getElementById(
        "msg-erro-login-saas"
    );

    if (!box.querySelector(".saas-login-kicker")) {
        const kicker = document.createElement("span");
        kicker.className = "saas-login-kicker";
        kicker.textContent = "Engenharia de Bits";

        box.insertBefore(kicker, box.firstChild);
    }

    if (titulo) {
        titulo.textContent = "Painel Mestre";
    }

    if (descricao) {
        descricao.classList.add(
            "saas-login-subtitle"
        );
        descricao.textContent =
            "Acesso pessoal ao controle central da plataforma BitsAgenda OS.";
    }

    if (!box.querySelector(".saas-login-brand")) {
        const brand = document.createElement("p");
        brand.className = "saas-login-brand";
        brand.innerHTML =
            "<strong>Ambiente interno da Engenharia de Bits.</strong> " +
            "Gerencie clientes, planos, operacao e crescimento do SaaS em um unico lugar.";

        if (descricao) {
            descricao.insertAdjacentElement(
                "afterend",
                brand
            );
        } else if (form) {
            box.insertBefore(brand, form);
        }
    }

    if (!box.querySelector(".saas-login-highlights")) {
        const highlights = document.createElement("div");
        highlights.className = "saas-login-highlights";

        [
            "Clientes",
            "Assinaturas",
            "Metricas"
        ].forEach((texto) => {
            const item = document.createElement("div");
            item.className = "saas-login-chip";
            item.textContent = texto;
            highlights.appendChild(item);
        });

        if (form) {
            box.insertBefore(highlights, form);
        }
    }

    if (emailInput) {
        emailInput.setAttribute(
            "autocomplete",
            "username"
        );
        criarCampoLoginSaas(
            emailInput,
            "E-mail administrativo"
        );
    }

    if (senhaInput) {
        senhaInput.setAttribute(
            "autocomplete",
            "current-password"
        );

        const campoSenha = criarCampoLoginSaas(
            senhaInput,
            "Senha"
        );

        if (
            campoSenha
            && !campoSenha.querySelector(
                "[data-toggle-saas-password]"
            )
        ) {
            const wrap = document.createElement("div");
            wrap.className = "saas-password-wrap";

            campoSenha.appendChild(wrap);
            wrap.appendChild(senhaInput);

            const toggle = document.createElement(
                "button"
            );

            toggle.type = "button";
            toggle.className = "saas-toggle-password";
            toggle.setAttribute(
                "data-toggle-saas-password",
                "true"
            );
            toggle.setAttribute(
                "aria-label",
                "Mostrar senha"
            );
            toggle.textContent = "Mostrar";

            toggle.addEventListener(
                "click",
                function () {
                    const exibindo =
                        senhaInput.type === "text";

                    senhaInput.type = exibindo
                        ? "password"
                        : "text";

                    toggle.textContent = exibindo
                        ? "Mostrar"
                        : "Ocultar";

                    toggle.setAttribute(
                        "aria-label",
                        exibindo
                            ? "Mostrar senha"
                            : "Ocultar senha"
                    );
                }
            );

            wrap.appendChild(toggle);
        }
    }

    if (
        form
        && !box.querySelector(".saas-footer-note")
    ) {
        const footerNote = document.createElement("div");
        footerNote.className = "saas-footer-note";
        footerNote.innerHTML =
            "<strong>BitsAgenda OS</strong> &bull; Painel restrito da Engenharia de Bits para administracao da plataforma.";

        if (mensagemErro) {
            form.insertAdjacentElement(
                "afterend",
                footerNote
            );
        } else {
            box.appendChild(footerNote);
        }
    }
}
