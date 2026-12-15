// Layout puro do diagrama espaço-tempo (sem DOM): posições, setas e janela.
// Usado no navegador (global `Layout`) e nos testes (`node --test`).
(function (raiz) {
  const PROCESSOS = ["transferencias", "antifraude", "contas"];

  const tempo = e => Date.parse(e.ts_fisico);

  // Janela deslizante: acompanha o "agora" ou fica fixa em `fimFixo` (modo pausado / rolagem).
  function janela({ agora, segundos, fimFixo }) {
    const fim = fimFixo ?? agora;
    return { ini: fim - segundos * 1000, fim };
  }

  // Devolve nós {evento, x, linha}. Modo "fisico": x pelo ts_fisico dentro da janela
  // (eventos fora dela são omitidos). Modo "lamport": x pelo valor de L, sem janela.
  function posicionar(eventos, { modo, janela: j, largura, margem, passo }) {
    const nos = [];
    if (modo === "lamport") {
      if (!eventos.length) return nos;
      const minL = Math.min(...eventos.map(e => e.lamport_depois));
      for (const e of eventos) {
        nos.push({ evento: e, x: margem + (e.lamport_depois - minL) * passo, linha: PROCESSOS.indexOf(e.processo) });
      }
      return nos;
    }
    for (const e of eventos) {
      const t = tempo(e);
      if (t < j.ini || t > j.fim) continue;
      nos.push({ evento: e, x: margem + ((t - j.ini) / (j.fim - j.ini)) * largura, linha: PROCESSOS.indexOf(e.processo) });
    }
    return nos;
  }

  // Seta do envio a cada recebimento com o mesmo msg_id (multicast = uma seta por destinatário).
  // Só desenha quando as duas pontas estão visíveis.
  function setas(nos) {
    const envios = new Map();
    for (const n of nos) if (n.evento.tipo === "envio" && n.evento.msg_id) envios.set(n.evento.msg_id, n);
    const resultado = [];
    for (const n of nos) {
      if (n.evento.tipo !== "recebimento") continue;
      const de = envios.get(n.evento.msg_id);
      if (de) resultado.push({ de, para: n });
    }
    return resultado;
  }

  const api = { PROCESSOS, janela, posicionar, setas };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else raiz.Layout = api;
})(typeof window !== "undefined" ? window : globalThis);
