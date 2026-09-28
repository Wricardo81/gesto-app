function exibirMensagemAuth(
    elemento,
    mensagem,
    tipo
) {
    if (!elemento) {
        return;
    }

    elemento.textContent =
        mensagem || "";

    elemento.classList.remove(
        "ativo",
        "sucesso",
        "erro"
    );

    if (!mensagem) {
        return;
    }

    elemento.classList.add(
        "ativo"
    );

    if (tipo) {
        elemento.classList.add(
            tipo
        );
    }
}


function obterTokenRecuperacao() {
    const parametros = new URLSearchParams(
        window.location.search
    );

    return (
        parametros.get("token")
        || ""
    ).trim();
}


function configurarToggleSenha(
    inputId,
    botaoId,
    labelMostrar,
    labelOcultar
) {
    const input = document.getElementById(
        inputId
    );

    const botao = document.getElementById(
        botaoId
    );

    if (!input || !botao) {
        return;
    }

    botao.addEventListener(
        "click",
        () => {
            const visivel = (
                input.type === "text"
            );

            input.type = (
                visivel
                    ? "password"
                    : "text"
            );

            botao.textContent = (
                visivel
                    ? "Mostrar"
                    : "Ocultar"
            );

            botao.setAttribute(
                "aria-label",
                visivel
                    ? labelMostrar
                    : labelOcultar
            );

            botao.setAttribute(
                "aria-pressed",
                String(
                    !visivel
                )
            );

            input.focus();
        }
    );
}


async function enviarRecuperacaoSenha(
    event
) {
    event.preventDefault();

    const inputEmail = document.getElementById(
        "recuperacao-email"
    );

    const mensagem = document.getElementById(
        "mensagem-recuperacao"
    );

    const botao = document.getElementById(
        "btn-recuperar-senha"
    );

    const email = (
        inputEmail?.value
        || ""
    ).trim();

    if (!email) {
        exibirMensagemAuth(
            mensagem,
            "Informe seu e-mail.",
            "erro"
        );

        return;
    }

    const textoOriginal =
        botao.textContent;

    botao.disabled = true;
    botao.textContent =
        "Enviando...";

    exibirMensagemAuth(
        mensagem,
        "",
        null
    );

    try {
        const resposta = await apiRequest(
            "/api/auth/recuperar-senha",
            {
                method: "POST",
                body: {
                    email,
                },
            }
        );

        exibirMensagemAuth(
            mensagem,
            resposta?.mensagem
            || (
                "Se o e-mail estiver cadastrado, "
                + "as instrucoes foram enviadas."
            ),
            "sucesso"
        );

        inputEmail.value = "";

    } catch (erro) {
        console.error(
            erro
        );

        exibirMensagemAuth(
            mensagem,
            "Nao foi possivel processar a solicitacao agora. Tente novamente.",
            "erro"
        );

    } finally {
        botao.disabled = false;
        botao.textContent =
            textoOriginal;
    }
}


async function redefinirSenha(
    event
) {
    event.preventDefault();

    const token = obterTokenRecuperacao();

    const novaSenha = (
        document.getElementById(
            "nova-senha"
        )?.value
        || ""
    );

    const confirmarSenha = (
        document.getElementById(
            "confirmar-nova-senha"
        )?.value
        || ""
    );

    const mensagem = document.getElementById(
        "mensagem-redefinicao"
    );

    const botao = document.getElementById(
        "btn-redefinir-senha"
    );

    if (!token) {
        exibirMensagemAuth(
            mensagem,
            "Link de recuperacao invalido.",
            "erro"
        );

        return;
    }

    if (novaSenha.length < 8) {
        exibirMensagemAuth(
            mensagem,
            "A nova senha deve possuir pelo menos 8 caracteres.",
            "erro"
        );

        return;
    }

    if (
        novaSenha !== confirmarSenha
    ) {
        exibirMensagemAuth(
            mensagem,
            "As senhas informadas nao coincidem.",
            "erro"
        );

        return;
    }

    const textoOriginal =
        botao.textContent;

    botao.disabled = true;
    botao.textContent =
        "Salvando...";

    exibirMensagemAuth(
        mensagem,
        "",
        null
    );

    try {
        await apiRequest(
            "/api/auth/redefinir-senha",
            {
                method: "POST",
                body: {
                    token,
                    nova_senha:
                        novaSenha,
                },
            }
        );

        exibirMensagemAuth(
            mensagem,
            "Senha redefinida com sucesso. Redirecionando para o login...",
            "sucesso"
        );

        document.getElementById(
            "nova-senha"
        ).value = "";

        document.getElementById(
            "confirmar-nova-senha"
        ).value = "";

        setTimeout(
            () => {
                window.location.href =
                    "./admin.html";
            },
            1800
        );

    } catch (erro) {
        console.error(
            erro
        );

        const status = Number(
            erro?.status
            || 0
        );

        if (status === 400) {
            exibirMensagemAuth(
                mensagem,
                "Este link e invalido, expirou ou ja foi utilizado. Solicite um novo link.",
                "erro"
            );

            return;
        }

        if (status === 422) {
            exibirMensagemAuth(
                mensagem,
                erro.message
                || "Confira a nova senha.",
                "erro"
            );

            return;
        }

        exibirMensagemAuth(
            mensagem,
            "Nao foi possivel redefinir a senha agora. Tente novamente.",
            "erro"
        );

    } finally {
        botao.disabled = false;
        botao.textContent =
            textoOriginal;
    }
}


function inicializarRecuperacaoSenha() {
    const formRecuperar = (
        document.getElementById(
            "form-recuperar-senha"
        )
    );

    if (formRecuperar) {
        formRecuperar.addEventListener(
            "submit",
            enviarRecuperacaoSenha
        );
    }


    const formRedefinir = (
        document.getElementById(
            "form-redefinir-senha"
        )
    );

    if (formRedefinir) {
        const token = obterTokenRecuperacao();

        const aviso = document.getElementById(
            "aviso-token-invalido"
        );

        const botao = document.getElementById(
            "btn-redefinir-senha"
        );

        if (!token) {
            aviso?.classList.add(
                "ativo"
            );

            if (botao) {
                botao.disabled = true;
            }
        }

        configurarToggleSenha(
            "nova-senha",
            "btn-toggle-nova-senha",
            "Mostrar nova senha",
            "Ocultar nova senha"
        );

        configurarToggleSenha(
            "confirmar-nova-senha",
            "btn-toggle-confirmar-senha",
            "Mostrar confirmacao da senha",
            "Ocultar confirmacao da senha"
        );

        formRedefinir.addEventListener(
            "submit",
            redefinirSenha
        );
    }
}


document.addEventListener(
    "DOMContentLoaded",
    inicializarRecuperacaoSenha
);
