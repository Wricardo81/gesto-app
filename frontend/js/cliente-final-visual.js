"use strict";

document.addEventListener("DOMContentLoaded", () => {
  const senha = document.getElementById("cliente-senha");
  const botao = document.getElementById("cliente-alternar-senha");

  if (!senha || !botao) {
    return;
  }

  botao.addEventListener("click", () => {
    const mostrar = senha.type === "password";

    senha.type = mostrar ? "text" : "password";
    botao.textContent = mostrar ? "Ocultar" : "Mostrar";
    botao.setAttribute("aria-pressed", String(mostrar));
    botao.setAttribute(
      "aria-label",
      mostrar ? "Ocultar senha" : "Mostrar senha"
    );
  });
});
