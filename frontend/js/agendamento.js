let tenantSlug = "";

let reserva = {
    servico: null,
    profissional: null,
    data: "",
    horario: ""
};

let identificadorUltimaBusca = 0;
let assinaturaTenantInativa = false;
let profissionaisPublicosCache = [];


/* =========================================================
   UTILITÁRIOS
========================================================= */

function obterDataLocalFormatada() {
    const hoje = new Date();

    const ano = hoje.getFullYear();
    const mes = String(hoje.getMonth() + 1).padStart(2, "0");
    const dia = String(hoje.getDate()).padStart(2, "0");

    return `${ano}-${mes}-${dia}`;
}

function obterDetalheErroApi(erro) {
    if (!erro) {
        return null;
    }

    if (erro.detail) {
        return erro.detail;
    }

    if (erro.data && erro.data.detail) {
        return erro.data.detail;
    }

    if (erro.response && erro.response.detail) {
        return erro.response.detail;
    }

    if (erro.message) {
        return erro.message;
    }

    return null;
}


function formatarMoeda(valor) {
    return Number(valor).toLocaleString(
        "pt-BR",
        {
            style: "currency",
            currency: "BRL"
        }
    );
}


function exibirMensagem(texto, tipo = "informacao") {
    const elemento = document.getElementById("mensagem-status");

    elemento.innerText = texto;
    elemento.className = `mensagem-status ${tipo}`;
}


function limparMensagem() {
    exibirMensagem("");
}


function formatarDataResumoPublico(dataIso) {
    const valor = String(
        dataIso || ""
    ).trim();

    const partes = valor.split("-");

    if (partes.length !== 3) {
        return "";
    }

    const [
        ano,
        mes,
        dia
    ] = partes;

    return `${dia}/${mes}/${ano}`;
}


function definirTextoResumo(
    id,
    valor,
    fallback
) {
    const elemento = document.getElementById(
        id
    );

    if (!elemento) {
        return;
    }

    elemento.innerText = (
        valor
        || fallback
    );
}


function atualizarRevisaoFinalAgendamento() {
    definirTextoResumo(
        "revisao-servico",
        reserva.servico?.nome,
        "-"
    );

    definirTextoResumo(
        "revisao-profissional",
        reserva.profissional?.nome,
        "-"
    );

    definirTextoResumo(
        "revisao-data",
        formatarDataResumoPublico(
            reserva.data
        ),
        "-"
    );

    definirTextoResumo(
        "revisao-horario",
        reserva.horario,
        "-"
    );

    definirTextoResumo(
        "revisao-total",
        reserva.servico
            ? formatarMoeda(
                reserva.servico.preco
            )
            : "R$ 0,00",
        "R$ 0,00"
    );
}


// BITSAGENDA RESUMO EXPANSIVEL 22F18
function inicializarResumoExpansivel() {
    const painel = document.getElementById(
        "resumo-agendamento-publico"
    );
    const botao = document.getElementById(
        "btn-resumo-mobile"
    );

    if (!painel || !botao) {
        return;
    }

    botao.hidden = false;

    botao.addEventListener("click", () => {
        const expandido = painel.classList.toggle(
            "resumo-expandido"
        );

        botao.setAttribute(
            "aria-expanded",
            String(expandido)
        );

        botao.textContent = expandido
            ? "Ocultar detalhes do agendamento"
            : "Ver detalhes do agendamento";
    });
}

document.addEventListener(
    "DOMContentLoaded",
    inicializarResumoExpansivel
);

function atualizarResumoAgendamentoPublico() {
    definirTextoResumo(
        "resumo-servico",
        reserva.servico?.nome,
        "Ainda n\u00e3o selecionado"
    );

    definirTextoResumo(
        "resumo-profissional",
        reserva.profissional?.nome,
        "Ainda n\u00e3o selecionado"
    );

    definirTextoResumo(
        "resumo-data",
        formatarDataResumoPublico(
            reserva.data
        ),
        "Ainda n\u00e3o selecionada"
    );

    definirTextoResumo(
        "resumo-horario",
        reserva.horario,
        "Ainda n\u00e3o selecionado"
    );

    const total = (
        reserva.servico
        ? formatarMoeda(
            reserva.servico.preco
        )
        : "R$ 0,00"
    );

    definirTextoResumo(
        "resumo-total",
        total,
        "R$ 0,00"
    );

    const status = document.getElementById(
        "resumo-status"
    );

    if (!status) {
        return;
    }

    const completo = Boolean(
        reserva.servico
        && reserva.profissional
        && reserva.data
        && reserva.horario
    );

    status.innerText = completo
        ? "Pronto para confirmar"
        : "Em andamento";

    status.classList.toggle(
        "completo",
        completo
    );

    atualizarRevisaoFinalAgendamento();
}


function atualizarBotaoFinalizar() {
    const botao = document.getElementById("btn-agendar");

    const reservaCompleta = Boolean(
        reserva.servico
        && reserva.profissional
        && reserva.data
        && reserva.horario
    );

    botao.disabled = (
        !reservaCompleta
        || confirmacaoAgendamentoEmAndamento
    );

    atualizarEstadoEtapasPublicas();
    atualizarResumoAgendamentoPublico();
}


/* =========================================================
   TENANT
========================================================= */

function obterTenantPelaUrl() {
    const parametros = new URLSearchParams(
        window.location.search
    );

    /*
      "tenant" e o padrao oficial.
      "b" continua funcionando temporariamente para preservar
      compatibilidade com links antigos.
    */
    const tenantUrl = (
        parametros.get("tenant")
        || parametros.get("b")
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


/* =========================================================
   CARREGAMENTO INICIAL
========================================================= */

function alternarMenuPublico() {
    const menu = document.getElementById("etapas-agendamento");

    if (!menu) {
        return;
    }

    menu.classList.toggle("aberto");
}


function etapaPublicaPodeAbrir(etapaId) {
    if (etapaId === "etapa-servico") {
        return true;
    }

    if (etapaId === "etapa-profissional") {
        return Boolean(
            reserva.servico
        );
    }

    if (etapaId === "etapa-data") {
        return Boolean(
            reserva.servico
            && reserva.profissional
        );
    }

    if (etapaId === "etapa-horario") {
        return Boolean(
            reserva.servico
            && reserva.profissional
            && reserva.data
        );
    }

    if (etapaId === "etapa-dados") {
        return Boolean(
            reserva.servico
            && reserva.profissional
            && reserva.data
            && reserva.horario
        );
    }

    return false;
}


function etapaPublicaConcluida(etapaId) {
    if (etapaId === "etapa-servico") {
        return Boolean(
            reserva.servico
        );
    }

    if (etapaId === "etapa-profissional") {
        return Boolean(
            reserva.profissional
        );
    }

    if (etapaId === "etapa-data") {
        return Boolean(
            reserva.data
        );
    }

    if (etapaId === "etapa-horario") {
        return Boolean(
            reserva.horario
        );
    }

    if (etapaId === "etapa-dados") {
        return false;
    }

    return false;
}


function atualizarEstadoEtapasPublicas() {
    const botoes = document.querySelectorAll(
        ".etapa-agendamento"
    );

    botoes.forEach((botao) => {
        const etapaId = botao.dataset.etapa;

        const disponivel = etapaPublicaPodeAbrir(
            etapaId
        );

        const concluida = etapaPublicaConcluida(
            etapaId
        );

        botao.classList.toggle(
            "concluida",
            concluida
        );

        botao.classList.toggle(
            "disponivel",
            disponivel
        );

        botao.classList.toggle(
            "bloqueada",
            !disponivel
        );

        botao.setAttribute(
            "aria-disabled",
            String(
                !disponivel
            )
        );
    });
}


function mostrarEtapaPublica(etapaId) {
    if (!etapaPublicaPodeAbrir(etapaId)) {
        exibirMensagem(
            "Complete a etapa atual antes de continuar.",
            "informacao"
        );

        return;
    }

    limparMensagem();

    const secoes = document.querySelectorAll(".secao-agendamento");
    const botoes = document.querySelectorAll(".etapa-agendamento");

    secoes.forEach((secao) => {
        secao.classList.toggle(
            "ativa",
            secao.id === etapaId
        );
    });

    botoes.forEach((botao) => {
        botao.classList.toggle(
            "ativa",
            botao.dataset.etapa === etapaId
        );
    });

    const menu = document.getElementById("etapas-agendamento");

    if (menu) {
        menu.classList.remove("aberto");
    }

    // BITSAGENDA ROLAGEM ESTAVEL 22F16
    // Rola somente quando o inicio da etapa nao esta visivel.
    const etapaAtiva = document.getElementById(etapaId);

    if (etapaAtiva) {
        const topo = etapaAtiva.getBoundingClientRect().top;
        const margem = 16;
        const alturaVisivel = window.innerHeight;

        if (topo < margem || topo > alturaVisivel - 100) {
            const destino = Math.max(
                0,
                window.scrollY + topo - margem
            );

            window.scrollTo({
                top: destino,
                behavior: "auto"
            });
        }
    }
}


function inicializarNavegacaoPublica() {
    const botoes = document.querySelectorAll(".etapa-agendamento");

    botoes.forEach((botao) => {
        botao.addEventListener("click", () => {
            mostrarEtapaPublica(botao.dataset.etapa);
        });
    });

    mostrarEtapaPublica("etapa-servico");
}


window.alternarMenuPublico = alternarMenuPublico;
window.mostrarEtapaPublica = mostrarEtapaPublica;


async function iniciarAplicativo() {
    tenantSlug = obterTenantPelaUrl();

    function configurarLinkMeusAgendamentos() {
        const link = document.getElementById("link-meus-agendamentos");
    
        if (!link || !tenantSlug) {
            return;
        }
    
        link.href = `./meus-agendamentos.html?tenant=${tenantSlug}`;
    }

    if (!tenantSlug) {
        exibirMensagem(
            "Link de agendamento inválido. Solicite um novo link ao estabelecimento.",
            "erro"
        );

        document.getElementById("btn-agendar").disabled = true;

        return;
    }

    const inputData = document.getElementById("input-data");

    inputData.min = obterDataLocalFormatada();

    inputData.addEventListener(
        "change",
        buscarHorariosLivres
    );

    document
        .getElementById("btn-agendar")
        .addEventListener(
            "click",
            confirmarAgendamento
        );

    try {
        await Promise.all([
            carregarConfiguracoes(),
            carregarServicos(),
            carregarProfissionais()
        ]);

    } catch (erro) {
        console.error(erro);

        exibirMensagem(
            erro.message
            || "Não foi possível carregar a agenda. Tente novamente mais tarde.",
            "erro"
        );
    }

    configurarLinkMeusAgendamentos();
    inicializarNavegacaoPublica();
    atualizarBotaoFinalizar();
}


/* =========================================================
   CONFIGURAÇÕES VISUAIS
========================================================= */



function aplicarIdentidadePublica(config) {
    const nomePublico = (
        config.nome_publico
        || config.nome
        || tenantSlug.replaceAll("-", " ")
    );

    const nomeLoja = document.getElementById("nome-loja");
    if (nomeLoja) {
        nomeLoja.innerText = nomePublico;
    }

    document.title = `Agendamento - ${nomePublico}`;

    const telefone = (
        config.whatsapp_comercial
        || config.telefone
        || ""
    );

    const telefoneLoja = document.getElementById("telefone-loja");
    if (telefoneLoja && telefone) {
        telefoneLoja.innerText = `WhatsApp: ${telefone}`;
    }

    const enderecoEl = document.getElementById("endereco-loja");
    if (enderecoEl) {
        enderecoEl.innerText = config.endereco || "";
    }

    if (config.cor_tema) {
        document.documentElement.style.setProperty(
            "--destaque",
            config.cor_tema
        );
    }

    // BITSAGENDA CONTRASTE PUBLICO 22E5
    const motorContraste = globalThis.BitsAgendaContraste;

    if (motorContraste) {
        const corDestaqueAtual = getComputedStyle(
            document.documentElement
        ).getPropertyValue("--destaque").trim();

        const textoSobreDestaque =
            motorContraste.corTextoLegivel(corDestaqueAtual);

        if (textoSobreDestaque) {
            document.documentElement.style.setProperty(
                "--bits-texto-sobre-destaque",
                textoSobreDestaque
            );
        }
    }

    if (config.cor_fundo) {
        document.documentElement.style.setProperty(
            "--bg-principal",
            config.cor_fundo
        );
    }

    // BITSAGENDA CONTRASTE FUNDO 22E7
    if (motorContraste) {
        const fundoAtual = getComputedStyle(
            document.documentElement
        ).getPropertyValue("--bg-principal").trim();

        const textoSobreFundo =
            motorContraste.corTextoLegivel(fundoAtual);

        if (textoSobreFundo) {
            document.documentElement.style.setProperty(
                "--bits-texto-sobre-fundo",
                textoSobreFundo
            );
        }
    }

    const tituloPublicoEmpresa = document.getElementById(
        "titulo-publico-empresa"
    );

    if (tituloPublicoEmpresa) {
        tituloPublicoEmpresa.innerText =
            `Agende seu hor\u00e1rio na ${nomePublico}`;
    }

    const subtituloPublicoEmpresa = document.getElementById(
        "subtitulo-publico-empresa"
    );

    if (subtituloPublicoEmpresa) {
        subtituloPublicoEmpresa.innerText =
            config.descricao
            || "Escolha o servi\u00e7o, profissional, data e hor\u00e1rio dispon\u00edvel. A confirma\u00e7\u00e3o \u00e9 r\u00e1pida e simples.";
    }

    const logoBox = document.getElementById("logo-loja");
    const logoUrl = String(config.logo_url || "").trim();

    if (logoBox) {
        if (logoUrl) {
            logoBox.innerHTML =
                `<img src="${logoUrl}" alt="Logo de ${nomePublico}" loading="eager">`;
        } else {
            logoBox.textContent = "Logo";
        }
    }

    const banner = document.getElementById("banner-loja");
    const logomarcaUrl = String(config.logomarca_url || "").trim();

    if (banner) {
        banner.classList.toggle(
            "sem-banner",
            !logomarcaUrl
        );

        if (logomarcaUrl) {
            banner.style.backgroundImage = `
                linear-gradient(
                    135deg,
                    rgba(2, 12, 18, 0.32),
                    rgba(2, 12, 18, 0.82)
                ),
                url("${logomarcaUrl}")
            `;
        } else {
            banner.style.backgroundImage = "";
        }
    }

    const mensagemPublica = document.getElementById("mensagem-publica");

    if (mensagemPublica) {
        if (config.mensagem_publica) {
            mensagemPublica.innerText = config.mensagem_publica;
            mensagemPublica.style.display = "block";
        } else if (config.instrucoes) {
            mensagemPublica.innerText = config.instrucoes;
            mensagemPublica.style.display = "block";
        } else {
            mensagemPublica.style.display = "none";
        }
    }

    renderizarLinksMarca(config, telefone);
    configurarConsentimentos(config);
}

async function carregarConfiguracoes() {
    const config = await apiRequest(
        `/api/${encodeURIComponent(tenantSlug)}/configuracoes`
    );

    aplicarIdentidadePublica(config);

    if (
        config.empresa_desativada === true
        || config.status_assinatura === "desativada"
        || config.acesso_liberado === false
        || config.acesso_ativo === false
    ) {
        mostrarAvisoAssinaturaInativa(
            "O acesso deste estabelecimento est\u00e1 bloqueado manualmente pela administra\u00e7\u00e3o da plataforma."
        );

        const formulario = document.getElementById("form-agendamento");

        if (formulario) {
            formulario.style.display = "none";
        }

        return;
    }
}


function normalizarUrl(url) {
    const valor = String(url || "").trim();

    if (!valor) {
        return "";
    }

    if (
        valor.startsWith("http://")
        || valor.startsWith("https://")
    ) {
        return valor;
    }

    return `https://${valor}`;
}


function normalizarInstagram(valor) {
    const texto = String(valor || "").trim();

    if (!texto) {
        return "";
    }

    if (texto.startsWith("@")) {
        return `https://instagram.com/${texto.slice(1)}`;
    }

    if (!texto.includes(".")) {
        return `https://instagram.com/${texto}`;
    }

    return normalizarUrl(texto);
}


function normalizarFacebook(valor) {
    const texto = String(valor || "").trim();

    if (!texto) {
        return "";
    }

    if (!texto.includes(".") && !texto.startsWith("http")) {
        return `https://facebook.com/${texto}`;
    }

    return normalizarUrl(texto);
}


function normalizarTikTok(valor) {
    const texto = String(valor || "").trim();

    if (!texto) {
        return "";
    }

    if (texto.startsWith("@")) {
        return `https://www.tiktok.com/${texto}`;
    }

    if (!texto.includes(".") && !texto.startsWith("http")) {
        return `https://www.tiktok.com/@${texto}`;
    }

    return normalizarUrl(texto);
}


function montarUrlWhatsApp(telefone) {
    const numeroLimpo = String(telefone || "").replace(/\D/g, "");

    if (!numeroLimpo) {
        return "";
    }

    if (numeroLimpo.startsWith("55")) {
        return `https://wa.me/${numeroLimpo}`;
    }

    return `https://wa.me/55${numeroLimpo}`;
}


function renderizarLinksMarca(config, telefone) {
    const container = document.getElementById(
        "links-marca"
    );

    if (!container) {
        return;
    }

    container.innerHTML = "";

    const links = [];

    const whatsappUrl = montarUrlWhatsApp(
        telefone
    );

    if (whatsappUrl) {
        links.push({
            tipo: "whatsapp",
            titulo: "Agendar pelo WhatsApp",
            legenda: "Atendimento e agendamento",
            icone: "\u260E",
            url: whatsappUrl,
        });
    }

    if (config.site_url) {
        links.push({
            tipo: "site",
            titulo: "Visitar site",
            legenda: "Conhe\u00e7a mais",
            icone: "\u25CE",
            url: normalizarUrl(
                config.site_url
            ),
        });
    }

    if (config.instagram_url) {
        links.push({
            tipo: "instagram",
            titulo: "Instagram",
            icone: "IG",
            url: normalizarInstagram(
                config.instagram_url
            ),
        });
    }

    if (config.facebook_url) {
        links.push({
            tipo: "facebook",
            titulo: "Facebook",
            icone: "f",
            url: normalizarFacebook(
                config.facebook_url
            ),
        });
    }

    if (config.tiktok_url) {
        links.push({
            tipo: "tiktok",
            titulo: "TikTok",
            icone: "TT",
            url: normalizarTikTok(
                config.tiktok_url
            ),
        });
    }

    if (config.google_maps_url) {
        links.push({
            tipo: "maps",
            titulo: "Como chegar",
            icone: "\u2316",
            url: normalizarUrl(
                config.google_maps_url
            ),
        });
    }

    for (const link of links) {
        const a = document.createElement("a");

        a.href = link.url;
        a.target = "_blank";
        a.rel = "noopener noreferrer";

        a.className = (
            "link-marca-card "
            + `link-marca-${link.tipo}`
        );

        const legenda = link.legenda
            ? `<small>${link.legenda}</small>`
            : "";

        a.innerHTML = `
            <span class="link-marca-icone">
                ${link.icone}
            </span>

            <span class="link-marca-texto">
                ${legenda}
                <strong>${link.titulo}</strong>
            </span>

            <span class="link-marca-seta">
                &rsaquo;
            </span>
        `;

        container.appendChild(a);
    }
}


function configurarConsentimentos(config) {
    const boxLembrete = document.getElementById(
        "box-lembrete-whatsapp"
    );

    const boxPromocoes = document.getElementById(
        "box-promocoes-whatsapp"
    );

    const inputLembrete = document.getElementById(
        "aceita-lembrete-whatsapp"
    );

    const inputPromocoes = document.getElementById(
        "aceita-promocoes-whatsapp"
    );

    if (config.captar_whatsapp_lembretes) {
        boxLembrete.style.display = "flex";
        inputLembrete.checked = true;
    } else {
        boxLembrete.style.display = "none";
        inputLembrete.checked = false;
    }

    if (config.captar_whatsapp_promocoes) {
        boxPromocoes.style.display = "flex";
    } else {
        boxPromocoes.style.display = "none";
        inputPromocoes.checked = false;
    }
}


function checkboxMarcado(id) {
    const elemento = document.getElementById(id);

    return Boolean(elemento && elemento.checked);
}


/* =========================================================
   SERVIÇOS
========================================================= */

async function carregarServicos() {
    const servicos = await apiRequest(
        `/api/${encodeURIComponent(tenantSlug)}/servicos`
    );

    const container = document.getElementById("lista-servicos");

    container.innerHTML = "";

    if (!servicos.length) {
        container.innerText = "Nenhum serviço disponível.";
        return;
    }

    for (const servico of servicos) {
        const botao = document.createElement("button");

        botao.type = "button";
        botao.className = "btn-opcao";

        const nome = document.createElement("span");
        nome.innerText = servico.nome;

        const preco = document.createElement("strong");
        preco.innerText = formatarMoeda(servico.preco);

        botao.append(nome, preco);

        botao.addEventListener(
            "click",
            () => selecionarServico(
                botao,
                servico
            )
        );

        container.appendChild(botao);
    }
}


async function selecionarServico(botaoSelecionado, servico) {
    document
        .querySelectorAll("#lista-servicos .btn-opcao")
        .forEach((botao) => {
            botao.classList.remove("selecionado");
        });

    botaoSelecionado.classList.add("selecionado");

    reserva.servico = servico;
    reserva.profissional = null;
    reserva.data = "";
    reserva.horario = "";

    document
        .querySelectorAll("#lista-profissionais .btn-opcao")
        .forEach((botao) => {
            botao.classList.remove("selecionado");
        });

    document.getElementById("input-data").value = "";
    atualizarBotaoFinalizar();

    await carregarProfissionaisDoServicoPublico(servico);

    mostrarEtapaPublica("etapa-profissional");
}



/* =========================================================
   PROFISSIONAIS
========================================================= */


async function carregarProfissionaisDoServicoPublico(servico) {
    if (!servico || !servico.id) {
        return carregarProfissionais();
    }

    const container = document.getElementById("lista-profissionais");

    if (container) {
        container.innerText = "Carregando profissionais aptos...";
    }

    try {
        const resposta = await apiRequest(
            `/api/${encodeURIComponent(tenantSlug)}/servicos/${encodeURIComponent(servico.id)}/profissionais`
        );

        const profissionaisAptos = resposta?.profissionais || [];

        if (profissionaisAptos.length > 0) {
            renderizarProfissionaisPublicos(profissionaisAptos);
            return profissionaisAptos;
        }

        renderizarProfissionaisPublicos(profissionaisPublicosCache);
        return profissionaisPublicosCache;
    } catch (erro) {
        console.warn("Nao foi possivel carregar profissionais aptos do servico.", erro);
        renderizarProfissionaisPublicos(profissionaisPublicosCache);
        return profissionaisPublicosCache;
    }
}

function renderizarProfissionaisPublicos(profissionais) {
    const container = document.getElementById("lista-profissionais");

    if (!container) {
        return;
    }

    container.innerHTML = "";

    if (!profissionais.length) {
        container.innerText = "Nenhum profissional dispon\u00edvel.";
        return;
    }

    for (const profissional of profissionais) {
        const botao = document.createElement("button");

        botao.type = "button";
        botao.className = "btn-opcao";
        botao.innerText = profissional.nome;

        botao.addEventListener(
            "click",
            () => selecionarProfissional(
                botao,
                profissional
            )
        );

        container.appendChild(botao);
    }
}


async function carregarProfissionais() {
    const profissionais = await apiRequest(
        `/api/${encodeURIComponent(tenantSlug)}/profissionais`
    );

    profissionaisPublicosCache = profissionais || [];
    renderizarProfissionaisPublicos(profissionaisPublicosCache);

    return profissionaisPublicosCache;
}



function selecionarProfissional(
    botaoSelecionado,
    profissional
) {
    document
        .querySelectorAll(
            "#lista-profissionais .btn-opcao"
        )
        .forEach(
            botao => botao.classList.remove("selecionado")
        );

    botaoSelecionado.classList.add("selecionado");

    reserva.profissional = profissional;
    reserva.data = "";
    reserva.horario = "";

    const inputData = document.getElementById(
        "input-data"
    );

    if (inputData) {
        inputData.value = "";
    }

    const listaHorarios = document.getElementById(
        "lista-horarios"
    );

    if (listaHorarios) {
        listaHorarios.innerHTML = "";
    }

    const mensagemHorarios = document.getElementById(
        "msg-horarios"
    );

    if (mensagemHorarios) {
        mensagemHorarios.innerText =
            "Escolha uma data para consultar os hor\u00e1rios.";

        mensagemHorarios.style.display = "block";
    }

    atualizarBotaoFinalizar();
    mostrarEtapaPublica("etapa-data");
}


/* =========================================================
   HORÁRIOS
========================================================= */


function erroEhAssinaturaInativa(erro) {
    const detalhe = obterDetalheErroApi(erro);

    if (erro && Number(erro.status) === 402) {
        return true;
    }

    if (
        detalhe
        && typeof detalhe === "object"
        && detalhe.codigo === "ASSINATURA_INATIVA"
    ) {
        return true;
    }

    const mensagem = String(
        erro?.message
        || erro?.detail
        || ""
    ).toLowerCase();

    return (
        mensagem.includes("assinatura")
        || mensagem.includes("payment required")
    );
}


function mostrarAvisoAssinaturaInativa(mensagemPersonalizada = null) {
    assinaturaTenantInativa = true;

    const aviso = document.getElementById("aviso-assinatura-inativa");

    if (aviso) {
        const paragrafo = aviso.querySelector("p");

        if (paragrafo && mensagemPersonalizada) {
            paragrafo.textContent = mensagemPersonalizada;
        }

        aviso.style.display = "block";
    }

    const etapaHorario = document.getElementById("etapa-horario");
    const etapaDados = document.getElementById("etapa-dados");

    if (etapaHorario) {
        etapaHorario.classList.add("formulario-bloqueado");
    }

    if (etapaDados) {
        etapaDados.classList.add("formulario-bloqueado");
    }

    const listaHorarios = document.getElementById("lista-horarios");

    if (listaHorarios) {
        listaHorarios.innerHTML = `
        <p class="horarios-vazios">
            Agenda temporariamente indisponível para novos agendamentos.
        </p>
    `;
    }
}


function ocultarAvisoAssinaturaInativa() {
    assinaturaTenantInativa = false;

    const aviso = document.getElementById("aviso-assinatura-inativa");

    if (aviso) {
        aviso.style.display = "none";
    }

    const etapaHorario = document.getElementById("etapa-horario");
    const etapaDados = document.getElementById("etapa-dados");

    if (etapaHorario) {
        etapaHorario.classList.remove("formulario-bloqueado");
    }

    if (etapaDados) {
        etapaDados.classList.remove("formulario-bloqueado");
    }
}

async function buscarHorariosLivres() {
    reserva.data = document
        .getElementById("input-data")
        .value;

        if (
            reserva.data
            && !/^\d{4}-\d{2}-\d{2}$/.test(reserva.data)
        ) {
            exibirMensagem(
                "Informe uma data válida.",
                "erro"
            );
        
            return;
        }
        
        if (
            reserva.data
            && reserva.data < obterDataLocalFormatada()
        ) {
            exibirMensagem(
                "Não é possível agendar para uma data passada.",
                "erro"
            );
        
            return;
        }

    reserva.horario = "";

    atualizarBotaoFinalizar();

    const container = document.getElementById(
        "lista-horarios"
    );



    container.innerHTML = "";

    if (
        !reserva.servico
        || !reserva.profissional
        || !reserva.data
    ) {
        return;
    }

    mostrarEtapaPublica(
        "etapa-horario"
    );

    const identificadorBuscaAtual =
        ++identificadorUltimaBusca;

    const mensagemHorarios = document.getElementById(
        "msg-horarios"
    );

    if (mensagemHorarios) {
        mensagemHorarios.innerText =
            "Buscando hor\u00e1rios dispon\u00edveis...";

        mensagemHorarios.style.display = "block";
    }

        try {
            ocultarAvisoAssinaturaInativa();
    
            const url =
                `/api/${encodeURIComponent(tenantSlug)}`
                + `/horarios/${encodeURIComponent(reserva.data)}`
                + `/servicos/${encodeURIComponent(reserva.servico.id)}`
                + `/profissionais/${encodeURIComponent(reserva.profissional.id)}`;
    
            const dados = await apiRequest(url);

        /*
          Se o usuário alterar rapidamente serviço ou profissional,
          ignoramos respostas antigas que chegarem atrasadas.
        */
        if (
            identificadorBuscaAtual
            !== identificadorUltimaBusca
        ) {
            return;
        }

        if (!dados.horarios_disponiveis.length) {
            container.innerHTML = `
                <p class="horarios-vazios">
                    Nenhum horário livre para esta seleção.
                </p>
            `;

            return;
        }

        for (
            const horario
            of dados.horarios_disponiveis
        ) {
            const botao = document.createElement("button");

            botao.type = "button";
            botao.className = "btn-horario";
            botao.innerText = horario;

            botao.addEventListener(
                "click",
                () => selecionarHorario(
                    botao,
                    horario
                )
            );

            container.appendChild(botao);
        }

    }      catch (erro) {
        if (erroEhAssinaturaInativa(erro)) {
            const detalhe = obterDetalheErroApi(erro);

            mostrarAvisoAssinaturaInativa(
                typeof detalhe === "string"
                    ? detalhe
                    : detalhe?.mensagem
                        || "No momento, este estabelecimento não está recebendo novos agendamentos online."
            );

            return;
        }

        exibirMensagem(
            erro.message
            || "Não foi possível carregar os horários disponíveis.",
            "erro"
            );
            
    } finally {
        if (
            identificadorBuscaAtual
            === identificadorUltimaBusca
        ) {
            document
                .getElementById("msg-horarios")
                .style
                .display = "none";
        }
    }
}


        function selecionarHorario(
            botaoSelecionado,
            horario
        ) {
            document
                .querySelectorAll(".btn-horario")
                .forEach(
                    botao => botao.classList.remove("selecionado")
                );

            botaoSelecionado.classList.add("selecionado");

            reserva.horario = horario;

            atualizarBotaoFinalizar();
            mostrarEtapaPublica("etapa-dados");
        }


/* =========================================================
   CONFIRMAÇÃO
========================================================= */

// BITSAGENDA DADOS COMPROVANTE 22F19
function criarDadosComprovantePublico(dadosApi) {
    const acessoIndividual = dadosApi?.acesso_individual;

    const credencialIndividual = (
        typeof acessoIndividual?.credencial === "string"
        && acessoIndividual.credencial.length > 0
    )
        ? acessoIndividual.credencial
        : null;

    return {
        codigo_publico: String(
            dadosApi?.codigo_publico || ""
        ),
        credencial_individual: credencialIndividual,
        servico: String(reserva.servico?.nome || ""),
        profissional: String(reserva.profissional?.nome || ""),
        data: formatarDataResumoPublico(
            dadosApi?.data || reserva.data
        ),
        horario: String(
            dadosApi?.horario || reserva.horario || ""
        ),
        valor: reserva.servico
            ? formatarMoeda(reserva.servico.preco)
            : "R$ 0,00"
    };
}


// BITSAGENDA EXIBIR COMPROVANTE 22F19
function exibirComprovanteAgendamentoPublico(comprovante) {
    const painel = document.getElementById(
        "comprovante-agendamento"
    );

    if (!painel || !comprovante) {
        return;
    }

    const campos = {
        "comprovante-servico": comprovante.servico,
        "comprovante-profissional": comprovante.profissional,
        "comprovante-data": comprovante.data,
        "comprovante-horario": comprovante.horario,
        "comprovante-valor": comprovante.valor
    };

    for (const [id, valor] of Object.entries(campos)) {
        const elemento = document.getElementById(id);

        if (elemento) {
            elemento.textContent = String(valor || "-");
        }
    }

    const linkHistorico = document.getElementById(
        "comprovante-link-historico"
    );

    const linkExistente = document.getElementById(
        "link-meus-agendamentos"
    );

    if (linkHistorico && linkExistente) {
        linkHistorico.href = linkExistente.href;

        // A credencial permanece apenas no fechamento
        // desta funcao, sem URL ou armazenamento persistente.
        const credencial = comprovante.credencial_individual;
        const codigo = comprovante.codigo_publico;

        if (credencial && codigo) {
            linkHistorico.textContent = (
                "Consultar esta reserva"
            );

            linkHistorico.onclick = async function(event) {
                event.preventDefault();

                linkHistorico.setAttribute(
                    "aria-busy",
                    "true"
                );

                try {
                    const resposta = await apiRequest(
                        `/api/${encodeURIComponent(tenantSlug)}`
                        + `/agendamentos/publico/`
                        + `${encodeURIComponent(codigo)}`,
                        {
                            method: "GET",
                            headers: {
                                Authorization: `Bearer ${credencial}`
                            }
                        }
                    );

                    const agendamento = resposta?.agendamento;

                    if (!agendamento) {
                        throw new Error(
                            "Agendamento nao encontrado."
                        );
                    }

                    exibirMensagem(
                        "Reserva localizada. "
                        + `Status: ${agendamento.status || "confirmado"}. `
                        + `Data: ${agendamento.data || "-"}. `
                        + `Horario: ${agendamento.horario || "-"}.`,
                        "sucesso"
                    );

                } catch (erro) {
                    exibirMensagem(
                        "Nao foi possivel consultar esta reserva. "
                        + "O acesso pode ter expirado.",
                        "erro"
                    );

                } finally {
                    linkHistorico.removeAttribute(
                        "aria-busy"
                    );
                }
            };
        } else {
            linkHistorico.textContent = (
                "Consultar meus agendamentos"
            );
            linkHistorico.onclick = null;
        }
    }

    painel.hidden = false;

    // BITSAGENDA POSICIONAR COMPROVANTE 22F19
    // Reposiciona somente depois de uma reserva confirmada.
    const margem = 16;
    const posicao = painel.getBoundingClientRect();

    if (
        posicao.top < margem
        || posicao.top > window.innerHeight - 100
    ) {
        const destino = Math.max(
            0,
            window.scrollY + posicao.top - margem
        );

        window.scrollTo({
            top: destino,
            behavior: "auto"
        });
    }

    painel.focus({
        preventScroll: true
    });
}


// BITSAGENDA REINICIAR RESERVA 22F20
function iniciarNovoAgendamentoPublico() {
    const painel = document.getElementById(
        "comprovante-agendamento"
    );

    if (!painel || painel.hidden) {
        return;
    }

    // O reset tambem limpa qualquer selecao antiga.
    resetarFluxoAgendamento();

    painel.hidden = true;
    limparMensagem();

    mostrarEtapaPublica("etapa-servico");
}

function inicializarNovaReservaPublica() {
    const botao = document.getElementById(
        "btn-novo-agendamento"
    );

    if (!botao || botao.dataset.novaReservaInicializada === "true") {
        return;
    }

    botao.dataset.novaReservaInicializada = "true";

    botao.addEventListener(
        "click",
        iniciarNovoAgendamentoPublico
    );
}

document.addEventListener(
    "DOMContentLoaded",
    inicializarNovaReservaPublica
);


function resetarFluxoAgendamento() {
    reserva.servico = null;
    reserva.profissional = null;
    reserva.data = "";
    reserva.horario = "";

    document
        .querySelectorAll(
            ".selecionado, .ativo"
        )
        .forEach((elemento) => {
            elemento.classList.remove("selecionado");
            elemento.classList.remove("ativo");
        });

    const campoNome = document
        .getElementById("cliente-nome");

    const campoTelefone = document
        .getElementById("cliente-telefone");

    const campoData = document
        .getElementById("input-data");

    if (campoNome) {
        campoNome.value = "";
    }

    if (campoTelefone) {
        campoTelefone.value = "";
    }

    if (campoData) {
        campoData.value = "";
    }

    const listaHorarios = document
        .getElementById("lista-horarios");

    if (listaHorarios) {
        listaHorarios.innerHTML = `
            <p class="horarios-vazios">
                Selecione um serviço, um profissional e uma data para ver os horários disponíveis.
            </p>
        `;
    }

    atualizarBotaoFinalizar();
}


// BITSAGENDA BLOQUEIO ENVIO DUPLICADO 22F21
let confirmacaoAgendamentoEmAndamento = false;

async function confirmarAgendamento() {
    if (confirmacaoAgendamentoEmAndamento) {
        return;
    }

    limparMensagem();

    if (assinaturaTenantInativa) {
        mostrarAvisoAssinaturaInativa(
            "A agenda deste estabelecimento está temporariamente indisponível para novos agendamentos."
        );

        return;
    }

    const clienteNome = document
        .getElementById("cliente-nome")
        .value
        .trim();

    const telefoneCliente = document
        .getElementById("cliente-telefone")
        .value
        .trim();

    if (
        !reserva.servico
        || !reserva.profissional
        || !reserva.data
        || !reserva.horario
    ) {
        exibirMensagem(
            "Selecione serviço, profissional, data e horário.",
            "erro"
        );

        return;
    }

    if (
        !clienteNome
        || telefoneCliente.length < 8
    ) {
        exibirMensagem(
            "Informe seu nome e um telefone válido.",
            "erro"
        );

        return;
    }

    const botao = document.getElementById("btn-agendar");

    confirmacaoAgendamentoEmAndamento = true;
    botao.disabled = true;
    botao.setAttribute("aria-busy", "true");
    botao.innerText = "Confirmando...";

    try {
        const dados = await apiRequest(
            `/api/${encodeURIComponent(tenantSlug)}/agendar`,
            {
                method: "POST",
                body: {
                    cliente_nome: clienteNome,
                    servico_id: reserva.servico.id,
                    profissional_id: reserva.profissional.id,
                    data: reserva.data,
                    horario: reserva.horario,
                    telefone_cliente: telefoneCliente,
                    aceita_lembrete_whatsapp: checkboxMarcado(
                        "aceita-lembrete-whatsapp"
                    ),
                    aceita_promocoes_whatsapp: checkboxMarcado(
                        "aceita-promocoes-whatsapp"
                    )
                }
            }
        );


        // BITSAGENDA CAPTURA COMPROVANTE 22F19
        // Preserva os dados antes de limpar o formulario.
        const comprovante = criarDadosComprovantePublico(dados);

        resetarFluxoAgendamento();

        mostrarEtapaPublica(
            "etapa-servico"
        );

        // Exibe o comprovante somente apos sucesso da API.
        exibirComprovanteAgendamentoPublico(comprovante);

        exibirMensagem(
            `Agendamento confirmado para ${dados.data} \u00e0s ${dados.horario}. Voc\u00ea pode acompanhar este e outros agendamentos em "Meus agendamentos".`,
            "sucesso"
        );


        // FATIA 22F14.2 - CONFIRMACAO PERSISTENTE
        // O resultado permanece visivel ate a proxima interacao.

    } catch (erro) {
        console.error(erro);

        if (erroEhAssinaturaInativa(erro)) {
            const detalhe = obterDetalheErroApi(erro);

            mostrarAvisoAssinaturaInativa(
                typeof detalhe === "string"
                    ? detalhe
                    : detalhe?.mensagem
                        || "A agenda deste estabelecimento está temporariamente indisponível para novos agendamentos."
            );

            return;
        }

        if (erro.status === 402) {
            alert(
                erro.message
                || "A agenda desta empresa está temporariamente indisponível."
            );
        
            return;
        }

        if (erro.status === 409) {
            exibirMensagem(
                "Este horário acabou de ficar indisponível. Escolha outro horário.",
                "erro"
            );

            return;
        }

        exibirMensagem(
            erro.message
            || "Não foi possível confirmar o agendamento.",
            "erro"
        );

    } finally {
        confirmacaoAgendamentoEmAndamento = false;
        botao.removeAttribute("aria-busy");
        botao.innerText = "Confirmar Agendamento";

        atualizarBotaoFinalizar();
    }
}


window.addEventListener(
    "DOMContentLoaded",
    iniciarAplicativo
);


/* Fila de espera publica - Sprint 4.7C */
function obterValorFilaEsperaPublica(id) {
    const campo = document.getElementById(id);
    return campo ? String(campo.value || "").trim() : "";
}

function obterServicoFilaEsperaPublica() {
    if (typeof reserva !== "undefined" && reserva?.servico) {
        if (typeof reserva.servico === "string") {
            return reserva.servico;
        }

        return reserva.servico.nome || "";
    }

    return obterValorFilaEsperaPublica("fila-publica-servico");
}

function obterProfissionalFilaEsperaPublica() {
    if (typeof reserva !== "undefined" && reserva?.profissional) {
        if (typeof reserva.profissional === "string") {
            return reserva.profissional;
        }

        return reserva.profissional.nome || "";
    }

    return obterValorFilaEsperaPublica("fila-publica-profissional");
}

function preencherFilaEsperaComReservaPublica() {
    const servico = obterServicoFilaEsperaPublica();
    const profissional = obterProfissionalFilaEsperaPublica();

    const campoServico = document.getElementById("fila-publica-servico");
    const campoProfissional = document.getElementById("fila-publica-profissional");
    const campoData = document.getElementById("fila-publica-data");

    if (campoServico && servico) {
        campoServico.value = servico;
    }

    if (campoProfissional && profissional) {
        campoProfissional.value = profissional;
    }

    if (campoData && typeof reserva !== "undefined" && reserva?.data) {
        campoData.value = reserva.data;
    }
}

function criarEstilosFilaEsperaPublica() {
    if (document.getElementById("estilos-fila-espera-publica")) {
        return;
    }

    const style = document.createElement("style");
    style.id = "estilos-fila-espera-publica";
    style.textContent = `
        .fila-espera-publica {
            margin: 28px auto;
            max-width: 920px;
            padding: 20px;
            border: 1px solid rgba(148, 163, 184, 0.26);
            border-radius: 22px;
            background: rgba(15, 23, 42, 0.48);
        }

        .fila-espera-publica h2 {
            margin: 0 0 8px;
            font-size: 1.35rem;
        }

        .fila-espera-publica-convite {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 18px;
        }

        .fila-espera-publica-convite > div {
            flex: 1;
        }

        .fila-espera-publica-destaque {
            border-color: rgba(100, 255, 218, 0.48);
            box-shadow: 0 0 0 1px rgba(100, 255, 218, 0.08);
        }

        #conteudo-fila-espera-publica {
            margin-top: 18px;
            padding-top: 18px;
            border-top: 1px solid rgba(148, 163, 184, 0.18);
        }

        #conteudo-fila-espera-publica[hidden] {
            display: none !important;
        }

        @media (max-width: 640px) {
            .fila-espera-publica {
                margin: 20px 12px;
                padding: 16px;
            }

            .fila-espera-publica-convite {
                align-items: stretch;
                flex-direction: column;
            }

            .fila-espera-publica-convite button {
                width: 100%;
            }

            .fila-espera-publica-acoes {
                flex-direction: column;
            }

            .fila-espera-publica-acoes button {
                width: 100%;
            }
        }

        .fila-espera-publica p {
            margin: 0 0 16px;
            opacity: 0.82;
        }

        .fila-espera-publica-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
            gap: 12px;
        }

        .fila-espera-publica label {
            display: grid;
            gap: 6px;
            font-size: 0.9rem;
        }

        .fila-espera-publica input,
        .fila-espera-publica select,
        .fila-espera-publica textarea {
            width: 100%;
            border: 1px solid rgba(148, 163, 184, 0.3);
            border-radius: 12px;
            padding: 10px 12px;
            background: rgba(2, 6, 23, 0.42);
            color: inherit;
        }

        .fila-espera-publica textarea {
            min-height: 82px;
            resize: vertical;
        }

        .fila-espera-publica-acoes {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            align-items: center;
            margin-top: 14px;
        }

        .fila-espera-publica-feedback {
            min-height: 20px;
            font-size: 0.9rem;
            opacity: 0.88;
        }
    `;

    document.head.appendChild(style);
}


function abrirFilaEsperaPublica() {
    const formulario = document.getElementById("conteudo-fila-espera-publica");
    const botao = document.getElementById("btn-abrir-fila-espera-publica");

    if (formulario) {
        formulario.hidden = false;
        formulario.scrollIntoView({
            behavior: "smooth",
            block: "nearest",
        });
    }

    if (botao) {
        botao.hidden = true;
    }
    const feedback = document.getElementById("fila-publica-feedback");

    if (feedback) {
        feedback.textContent = "";
        feedback.classList.remove("sucesso");
    }

    if (formulario) {
        delete formulario.dataset.enviado;
    }

    preencherFilaEsperaComReservaPublica();

    const nome = document.getElementById("fila-publica-nome");

    if (nome) {
        setTimeout(() => nome.focus(), 250);
    }
}

function fecharFilaEsperaPublica() {
    const formulario = document.getElementById("conteudo-fila-espera-publica");
    const botao = document.getElementById("btn-abrir-fila-espera-publica");

    if (formulario) {
        formulario.hidden = true;
    }

    if (botao) {
        botao.hidden = false;
    }
}

function paginaPublicaIndicaSemHorarios() {
    const texto = String(document.body?.innerText || "")
        .toLowerCase()
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "");

    const sinais = [
        "nenhum horario disponivel",
        "nao ha horarios disponiveis",
        "sem horarios disponiveis",
        "nenhum horario encontrado",
    ];

    return sinais.some((sinal) => texto.includes(sinal));
}

function atualizarDestaqueFilaEsperaPublica() {
    const secao = document.getElementById("fila-espera-publica");

    if (!secao) {
        return;
    }

    const semHorarios = paginaPublicaIndicaSemHorarios();

    secao.classList.toggle(
        "fila-espera-publica-destaque",
        semHorarios
    );

    const titulo = document.getElementById("titulo-fila-espera-publica");
    const texto = document.getElementById("texto-fila-espera-publica");

    if (titulo) {
        titulo.textContent = semHorarios
            ? "Nao encontrou horario disponivel?"
            : "Precisa de outro horario?";
    }

    if (texto) {
        texto.textContent = semHorarios
            ? "Entre na fila de espera e deixe seus dados. Se surgir uma vaga, a equipe podera entrar em contato com voce."
            : "Entre na fila de espera e avisaremos quando surgir um horario disponivel.";
    }
}

function observarDisponibilidadeParaFilaEsperaPublica() {
    if (window.observadorFilaEsperaPublica) {
        return;
    }

    let timer = null;

    const observer = new MutationObserver(() => {
        clearTimeout(timer);

        timer = setTimeout(() => {
            atualizarDestaqueFilaEsperaPublica();
            preencherFilaEsperaComReservaPublica();
        }, 150);
    });

    observer.observe(document.body, {
        childList: true,
        subtree: true,
        characterData: true,
    });

    window.observadorFilaEsperaPublica = observer;

    atualizarDestaqueFilaEsperaPublica();
}


function criarFormularioFilaEsperaPublica() {
    if (document.getElementById("fila-espera-publica")) {
        preencherFilaEsperaComReservaPublica();
        return;
    }

    criarEstilosFilaEsperaPublica();

    const referencia = document.querySelector("main") || document.body;

    const secao = document.createElement("section");
    secao.id = "fila-espera-publica";
    secao.className = "fila-espera-publica fila-espera-publica-premium";

    secao.innerHTML = `
        <div class="fila-espera-publica-convite">
            <div>
                <h2 id="titulo-fila-espera-publica">Nao encontrou um horario?</h2>
                <p id="texto-fila-espera-publica">
                    Se os horarios atuais nao servirem para voce, entre na fila de espera.
                </p>
            </div>

            <button
                id="btn-abrir-fila-espera-publica"
                type="button"
                class="btn-primario"
                onclick="abrirFilaEsperaPublica()"
            >
                Entrar na fila
            </button>
        </div>

        <div id="conteudo-fila-espera-publica" hidden>
        <form id="form-fila-espera-publica">
            <div class="fila-espera-publica-grid">
                <label>
                    Nome
                    <input id="fila-publica-nome" type="text" minlength="2" required>
                </label>

                <label>
                    WhatsApp
                    <input id="fila-publica-telefone" type="tel" minlength="8" required>
                </label>

                <label>
                    Servico desejado
                    <input id="fila-publica-servico" type="text" minlength="2" required>
                </label>

                <label>
                    Profissional preferido
                    <input id="fila-publica-profissional" type="text" placeholder="Opcional">
                </label>

                <label>
                    Data desejada
                    <input id="fila-publica-data" type="date">
                </label>

                <label>
                    Periodo preferido
                    <select id="fila-publica-periodo">
                        <option value="qualquer">Qualquer</option>
                        <option value="manha">Manha</option>
                        <option value="tarde">Tarde</option>
                        <option value="noite">Noite</option>
                    </select>
                </label>
            </div>

            <label style="margin-top: 12px;">
                Observacao
                <textarea id="fila-publica-observacao" placeholder="Ex.: tenho preferencia por horario depois das 15h."></textarea>
            </label>

            <div class="fila-espera-publica-acoes">
                <button type="submit" class="btn-primario">
                    Entrar na fila de espera
                </button>

                <button
                    type="button"
                    class="btn-secundario"
                    onclick="fecharFilaEsperaPublica()"
                >
                    Agora nao
                </button>

                <span id="fila-publica-feedback" class="fila-espera-publica-feedback"></span>
            </div>
        </form>
        </div>
    `;

    const rodape = document.querySelector(".bits-footer");

    if (rodape) {
        rodape.before(secao);
    } else {
        referencia.appendChild(secao);
    }

    const form = document.getElementById("form-fila-espera-publica");

    if (form) {
        form.addEventListener("submit", enviarFilaEsperaPublica);
    }

    preencherFilaEsperaComReservaPublica();
}

async function enviarFilaEsperaPublica(event) {
    event.preventDefault();

    const feedback = document.getElementById("fila-publica-feedback");
    const botao = event.target.querySelector("button[type='submit']");

    const payload = {
        cliente_nome: obterValorFilaEsperaPublica("fila-publica-nome"),
        telefone_cliente: obterValorFilaEsperaPublica("fila-publica-telefone"),
        servico: obterValorFilaEsperaPublica("fila-publica-servico"),
        profissional_preferido: obterValorFilaEsperaPublica("fila-publica-profissional") || null,
        data_desejada: obterValorFilaEsperaPublica("fila-publica-data") || null,
        periodo_preferido: obterValorFilaEsperaPublica("fila-publica-periodo") || "qualquer",
        observacao: obterValorFilaEsperaPublica("fila-publica-observacao") || null,
    };

    if (!payload.cliente_nome || !payload.telefone_cliente || !payload.servico) {
        if (feedback) {
            feedback.textContent = "Preencha nome, WhatsApp e servico.";
        }
        return;
    }

    try {
        if (botao) {
            botao.disabled = true;
            botao.textContent = "Enviando...";
        }

        if (feedback) {
            feedback.textContent = "Enviando solicitacao...";
        }

        await apiRequest(`/api/${encodeURIComponent(tenantSlug)}/fila-espera`, {
            method: "POST",
            body: payload,
        });

        event.target.reset();

        if (feedback) {
            feedback.textContent =
                "Solicitacao recebida. Voce entrou na fila de espera. " +
                "Se surgir uma vaga compativel, o estabelecimento podera entrar em contato.";
            feedback.classList.add("sucesso");
        }

        preencherFilaEsperaComReservaPublica();

        const formulario = document.getElementById(
            "conteudo-fila-espera-publica"
        );

        if (formulario) {
            formulario.dataset.enviado = "true";
        }
    } catch (erro) {
        console.error("Erro ao entrar na fila de espera:", erro);

        if (feedback) {
            feedback.textContent = erro.message || "Nao foi possivel entrar na fila agora.";
        }
    } finally {
        if (botao) {
            botao.disabled = false;
            botao.textContent = "Entrar na fila de espera";
        }
    }
}

function iniciarFilaEsperaPublicaQuandoDisponivel() {
    let tentativas = 0;

    const timer = setInterval(() => {
        tentativas += 1;

        if (typeof tenantSlug !== "undefined" && tenantSlug) {
            criarFormularioFilaEsperaPublica();
            observarDisponibilidadeParaFilaEsperaPublica();
            clearInterval(timer);
            return;
        }

        if (tentativas >= 20) {
            clearInterval(timer);
        }
    }, 300);
}

window.criarFormularioFilaEsperaPublica = criarFormularioFilaEsperaPublica;
window.enviarFilaEsperaPublica = enviarFilaEsperaPublica;
window.abrirFilaEsperaPublica = abrirFilaEsperaPublica;
window.fecharFilaEsperaPublica = fecharFilaEsperaPublica;
window.atualizarDestaqueFilaEsperaPublica = atualizarDestaqueFilaEsperaPublica;

iniciarFilaEsperaPublicaQuandoDisponivel();

