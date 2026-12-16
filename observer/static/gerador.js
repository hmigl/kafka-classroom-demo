(function (raiz) {
  function restante(estado, sincronizadoEm, agora) {
    if (!estado || !estado.ligado) return 0;
    return Math.max(0, estado.restante - (agora - sincronizadoEm) / 1000);
  }

  function descrever(estado, segundos) {
    if (!estado) return "gerador indisponível";
    const disparos = `${estado.disparos} ${estado.disparos === 1 ? "disparo" : "disparos"}`;
    if (!estado.ligado) return estado.disparos ? `desligado · ${disparos} na última rodada` : "desligado";
    return `ligado · intervalo ${estado.intervalo} s · ${Math.ceil(segundos)} s restantes · ${disparos}`;
  }

  function pedido(ligar, { intervalo, duracao }) {
    if (!ligar) return { ligado: false };
    const texto = String(duracao).trim();
    return { ligado: true, intervalo: String(intervalo).trim(), duracao: texto === "" ? null : Number(texto) };
  }

  function mensagemErro(texto) {
    return String(texto).replace(/Value error, /g, "");
  }

  const api = { restante, descrever, pedido, mensagemErro };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else raiz.Gerador = api;
})(typeof window !== "undefined" ? window : globalThis);
