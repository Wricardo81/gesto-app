(function () {
  const form = document.getElementById("form-cadastro-publico");
  const mensagem = document.getElementById("mensagem-cadastro-publico");
    const botao = document.getElementById("btn-cadastro-publico");
    const campoPlano = document.getElementById("cadastro-plano-codigo");
    const textoPlano = document.getElementById("cadastro-plano-selecionado");

  if (!form) {
    return;
    }

    function normalizarPlano(plano) {
      const mapaCompatibilidade = {
        mensal: "essencial",
        trimestral: "profissional",
        anual: "empresa",
      };

      const codigo = String(plano || "teste")
        .trim()
        .toLowerCase();

      return mapaCompatibilidade[codigo] || codigo;
    }

    function obterPlanoDaUrl() {
      const parametros = new URLSearchParams(window.location.search);
      const plano = normalizarPlano(parametros.get("plano") || "teste");

      const planosPermitidos = [
        "teste",
        "essencial",
        "profissional",
        "empresa",
      ];

      if (!planosPermitidos.includes(plano)) {
        return "teste";
      }

      return plano;
    }

    function nomePlano(plano) {
      const nomes = {
        teste: "Teste grátis",
        essencial: "Plano Essencial",
        profissional: "Plano Profissional",
        empresa: "Plano Empresa",
      };

      return nomes[normalizarPlano(plano)] || "Teste grátis";
    }

    function atualizarPlanoSelecionado(plano) {
      const codigo = normalizarPlano(plano);
      const permitidos = ["teste", "essencial", "profissional", "empresa"];

      if (!permitidos.includes(codigo)) {
        return;
      }

      if (campoPlano) {
        campoPlano.value = codigo;
      }

      document.querySelectorAll(
        'input[name="plano-cadastro"]'
      ).forEach(function (opcao) {
        opcao.checked = opcao.value === codigo;
      });

      if (textoPlano) {
        textoPlano.textContent =
          `Plano selecionado: ${nomePlano(codigo)}`;
      }

      if (botao) {
        botao.textContent =
          `Criar conta e experimentar ${nomePlano(codigo)}`;
      }
    }

    atualizarPlanoSelecionado(obterPlanoDaUrl());

    document.querySelectorAll(
      'input[name="plano-cadastro"]'
    ).forEach(function (opcao) {
      opcao.addEventListener("change", function () {
        if (opcao.checked) {
          atualizarPlanoSelecionado(opcao.value);
        }
      });
    });


    function valorCampo(id) {
    return document.getElementById(id)?.value?.trim() || "";
  }

  function exibirMensagemCadastro(texto, tipo = "erro") {
    if (!mensagem) {
      return;
    }

    mensagem.textContent = texto;
    mensagem.className = `cadastro-publico-mensagem ${tipo}`;
    mensagem.style.display = "block";
    }

    function continuarParaPainelAposCadastro(respostaCadastro) {
      const tenantSlug = respostaCadastro?.tenant_slug;

      if (!tenantSlug) {
        throw new Error("Cadastro sem identificador do estabelecimento.");
      }

      window.location.href =
        `./admin.html?tenant=${encodeURIComponent(tenantSlug)}&cadastro=sucesso`;
    }

  form.addEventListener("submit", async function (evento) {
    evento.preventDefault();

    const payload = {
      nome: valorCampo("cadastro-nome"),
      responsavel: valorCampo("cadastro-responsavel"),
      email: valorCampo("cadastro-email"),
      telefone: valorCampo("cadastro-telefone"),
      senha: valorCampo("cadastro-senha"),
      tipo_negocio: valorCampo("cadastro-tipo-negocio") || null,
      plano_codigo: normalizarPlano(
        valorCampo("cadastro-plano-codigo") || "teste",
      ),
    };

    if (
      !payload.nome ||
      !payload.responsavel ||
      !payload.email ||
      !payload.telefone ||
      !payload.senha
    ) {
      exibirMensagemCadastro("Preencha todos os campos obrigatórios.");
      return;
    }

    if (payload.senha.length < 6) {
      exibirMensagemCadastro("A senha precisa ter pelo menos 6 caracteres.");
      return;
    }

    if (botao) {
      botao.disabled = true;
      botao.textContent = "Criando sua conta...";
    }

    let cadastroConcluido = false;
    try {
      const resposta = await apiRequest("/api/saas/public/cadastro", {
        method: "POST",
        body: payload,
      });

      localStorage.setItem("gesto_token", resposta.access_token);
      localStorage.setItem("gesto_tenant", resposta.tenant_slug);

      exibirMensagemCadastro(
        "Conta criada com sucesso. Seu teste gratis comecou! Redirecionando para o painel.",
        "sucesso",
      );
      cadastroConcluido = true;

        setTimeout(function () {
          continuarParaPainelAposCadastro(resposta);
        }, 900);
    } catch (erro) {
      console.error("Erro no cadastro público:", erro);

      exibirMensagemCadastro(
        montarMensagemErroComDiagnostico(
          erro.message || "Não foi possível criar sua conta.",
          erro,
        ),
        "erro",
      );
    } finally {
      if (!cadastroConcluido && botao) {
        const plano = valorCampo("cadastro-plano-codigo") || "teste";

        botao.disabled = false;
        botao.textContent =
          plano === "teste"
            ? "Criar minha conta grátis"
            : `Criar conta e continuar com ${nomePlano(plano)}`;
      }
    }
  });
})();
