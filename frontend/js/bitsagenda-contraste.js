(function (global) {
  "use strict";

  function normalizarHex(cor) {
    if (typeof cor !== "string") return null;

    const valor = cor.trim();

    if (/^#[0-9a-f]{3}$/i.test(valor)) {
      return "#" + [...valor.slice(1)]
        .map((c) => c + c)
        .join("")
        .toUpperCase();
    }

    if (/^#[0-9a-f]{6}$/i.test(valor)) {
      return valor.toUpperCase();
    }

    return null;
  }

  function luminancia(cor) {
    const hex = normalizarHex(cor);

    if (!hex) return null;

    const canais = [1, 3, 5].map((posicao) => {
      const valor = parseInt(hex.slice(posicao, posicao + 2), 16) / 255;

      return valor <= 0.04045
        ? valor / 12.92
        : Math.pow((valor + 0.055) / 1.055, 2.4);
    });

    return (
      canais[0] * 0.2126 +
      canais[1] * 0.7152 +
      canais[2] * 0.0722
    );
  }

  function razaoContraste(corA, corB) {
    const a = luminancia(corA);
    const b = luminancia(corB);

    if (a === null || b === null) return null;

    const maior = Math.max(a, b);
    const menor = Math.min(a, b);

    return (maior + 0.05) / (menor + 0.05);
  }

  function corTextoLegivel(corFundo) {
    const hex = normalizarHex(corFundo);

    if (!hex) return null;

    const contrasteEscuro = razaoContraste(hex, "#0F172A");
    const contrasteClaro = razaoContraste(hex, "#FFFFFF");

    return contrasteEscuro >= contrasteClaro
      ? "#0F172A"
      : "#FFFFFF";
  }

  global.BitsAgendaContraste = Object.freeze({
    normalizarHex,
    luminancia,
    razaoContraste,
    corTextoLegivel
  });
})(typeof globalThis !== "undefined" ? globalThis : this);
