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
    const numero = Number(texto);
    const valor = texto === "" ? null : Number.isFinite(numero) ? numero : texto;
    return { ligado: true, intervalo: String(intervalo).trim(), duracao: valor };
  }

  function mensagemErro(texto) {
    return String(texto).replace(/Value error, /g, "");
  }

  function controle(limiteFalhas = 3) {
    let envios = 0;
    let enviando = false;
    let consultas = 0;
    let aplicada = 0;
    let falhas = 0;
    return {
      iniciarEnvio() { envios += 1; enviando = true; },
      concluirEnvio() { enviando = false; },
      iniciarConsulta() { consultas += 1; return { envios, numero: consultas, duranteEnvio: enviando }; },
      aceitar(consulta) {
        if (enviando || consulta.duranteEnvio || consulta.envios !== envios || consulta.numero <= aplicada) return false;
        aplicada = consulta.numero;
        return true;
      },
      registrarFalha() { falhas += 1; return falhas >= limiteFalhas; },
      registrarSucesso() { falhas = 0; },
      podeAlternar(estado) { return Boolean(estado) && !enviando; },
    };
  }

  const api = { restante, situacao, contagem, pedido, mensagemErro, controle };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else raiz.Gerador = api;
})(typeof window !== "undefined" ? window : globalThis);
