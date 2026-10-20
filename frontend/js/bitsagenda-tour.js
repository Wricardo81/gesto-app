(function (global) {
  "use strict";

  const VERSAO = "2";

  const ETAPAS = [
    {
      id: "dashboard",
      titulo: "Conheça seu painel",
      descricao: "Acompanhe os indicadores e encontre as informações mais importantes do seu dia.",
      secao: "secao-dashboard",
      perfis: ["gestor", "recepcao", "prestador"]
    },
    {
      id: "agenda",
      titulo: "Organize seus agendamentos",
      descricao: "Consulte os atendimentos e acompanhe os horários disponíveis para seu perfil.",
      secao: "secao-agenda",
      perfis: ["gestor", "recepcao", "prestador"]
    },
    {
      id: "clientes",
      titulo: "Conheça a área de clientes",
      descricao: "Gerencie o relacionamento e acompanhe informações dos clientes quando seu perfil permitir.",
      secao: "secao-clientes-crm",
      perfis: ["gestor", "recepcao"]
    },
    {
      id: "configuracoes",
      titulo: "Personalize seu estabelecimento",
      descricao: "Configure sua marca, serviços, profissionais e horários quando desejar.",
      secao: "secao-configuracoes",
      perfis: ["gestor"]
    },
    {
      id: "assinatura",
      titulo: "Acompanhe seu plano",
      descricao: "Consulte seu plano e os recursos disponíveis para seu estabelecimento.",
      secao: "secao-admin-assinatura",
      perfis: ["gestor"]
    },
    {
      id: "rotina",
      titulo: "Sua rotina de atendimento",
      descricao: "Utilize sua agenda para acompanhar atendimentos e manter sua rotina organizada.",
      secao: "secao-agenda",
      perfis: ["recepcao", "prestador"]
    }
  ];

  function criarChave(contexto) {
    const usuario = contexto?.usuario || {};
    const tenant = contexto?.tenant || {};

    const identificador =
      usuario.usuario_operacional_id ??
      usuario.sub;

    const estabelecimento = tenant.id ?? tenant.slug;

    if (
      identificador === undefined ||
      identificador === null ||
      !String(identificador).trim() ||
      estabelecimento === undefined ||
      estabelecimento === null ||
      !String(estabelecimento).trim()
    ) {
      return null;
    }

    return [
      "bitsagenda",
      "tour",
      VERSAO,
      encodeURIComponent(String(estabelecimento)),
      encodeURIComponent(String(identificador))
    ].join(":");
  }

  function obterEtapas(contexto, podeAcessar) {
    const perfil = contexto?.usuario?.papel;

    if (!["gestor", "recepcao", "prestador"].includes(perfil)) {
      return [];
    }

    return ETAPAS.filter(function (etapa) {
      return (
        etapa.perfis.includes(perfil) &&
        typeof podeAcessar === "function" &&
        podeAcessar(etapa.secao) === true
      );
    });
  }

  function limitarIndice(indice, total) {
    if (!Number.isInteger(indice) || total <= 0) {
      return 0;
    }

    return Math.min(Math.max(indice, 0), total - 1);
  }

  function obterEstado(contexto, armazenamento, podeAcessar) {
    const chave = criarChave(contexto);
    const etapas = obterEtapas(contexto, podeAcessar);

    if (!chave || !etapas.length) {
      return {
        disponivel: false,
        concluido: false,
        indice: 0,
        etapas: [],
        chave: null
      };
    }

    let salvo = null;

    try {
      salvo = JSON.parse(armazenamento?.getItem(chave) || "null");
    } catch (_) {
      salvo = null;
    }

    return {
      disponivel: true,
      concluido: salvo?.concluido === true,
      indice: limitarIndice(salvo?.indice, etapas.length),
      etapas,
      chave
    };
  }

  function salvarEstado(estado, armazenamento) {
    if (!estado?.chave) {
      return false;
    }

    try {
      armazenamento.setItem(
        estado.chave,
        JSON.stringify({
          indice: estado.indice,
          concluido: estado.concluido === true
        })
      );
      return true;
    } catch (_) {
      return false;
    }
  }

  global.BitsAgendaTour = Object.freeze({
    versao: VERSAO,
    criarChave,
    obterEtapas,
    obterEstado,
    salvarEstado,
    limitarIndice
  });
})(typeof window !== "undefined" ? window : globalThis);
