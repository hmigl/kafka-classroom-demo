(function (raiz) {
  function restante(estado, sincronizadoEm, agora) {
    if (!estado || !estado.ligado) return 0;
    return Math.max(0, estado.restante - (agora - sincronizadoEm) / 1000);
  }

  function plural(disparos) {
    return `${disparos} ${disparos === 1 ? "disparo" : "disparos"}`;
  }

  function situacao(estado) {
    if (!estado) return "gerador indisponível";
    if (!estado.ligado) return estado.disparos ? `desligado · ${plural(estado.disparos)} na última rodada` : "desligado";
    return `ligado · intervalo ${estado.intervalo} s`;
  }

  function contagem(estado, segundos) {
    if (!estado || !estado.ligado) return "";
    return `${Math.ceil(segundos)} s restantes · ${plural(estado.disparos)}`;
  }

  function pedido(ligar, { intervalo, duracao }) {
    if (!ligar) return { ligado: false };
    const texto = String(duracao).trim();
    return { ligado: true, intervalo: String(intervalo).trim(), duracao: texto === "" ? null : Number(texto) };
  }

  function mensagemErro(texto) {
    return String(texto).replace(/Value error, /g, "");
  }

  function controle() {
    let envios = 0;
    let enviando = false;
    return {
      iniciarEnvio() { envios += 1; enviando = true; },
      concluirEnvio() { enviando = false; },
      marca() { return envios; },
      consultaValida(marca) { return !enviando && marca === envios; },
      podeAlternar(estado) { return Boolean(estado) && !enviando; },
    };
  }

  const api = { restante, situacao, contagem, pedido, mensagemErro, controle };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else raiz.Gerador = api;
})(typeof window !== "undefined" ? window : globalThis);
