// Lógica pura de exploração causal (sem DOM): comparação de vetores, cone causal e filtro.
// Usado no navegador (global `Causal`) e nos testes (`node --test` e paridade com Python).
(function (raiz) {
  const PROCESSOS = ["transferencias", "antifraude", "contas"];

  const chave = e => (e.ts_fisico ? `${e.evento_id}|${e.ts_fisico}` : e.evento_id);

  // Mesma regra de common/clocks.py:compare(Va, Vb).
  function comparar(va, vb) {
    let le = true;
    let ge = true;
    for (let i = 0; i < va.length; i++) {
      if (va[i] > vb[i]) le = false;
      if (va[i] < vb[i]) ge = false;
    }
    if (le && ge) return "=";
    if (le) return "→";
    if (ge) return "←";
    return "∥";
  }

  function detalharComparacao(va, vb, processos = PROCESSOS) {
    const relacao = comparar(va, vb);
    const posicoes = va.map((a, i) => {
      const b = vb[i];
      const op = a < b ? "<" : a > b ? ">" : "=";
      const decisiva =
        (relacao === "→" && op === "<") ||
        (relacao === "←" && op === ">") ||
        (relacao === "∥" && op !== "=");
      return { processo: processos[i] ?? `P${i}`, a, b, op, decisiva };
    });
    return { relacao, posicoes };
  }

  // Cliques sequenciais: 1º seleciona A; 2º seleciona B; 3º inicia nova seleção em A;
  // clicar em evento já selecionado desmarca.
  function proximoEstadoSelecao(selecionados, chaveClicada) {
    if (!chaveClicada) return [];
    if (selecionados.includes(chaveClicada)) {
      return selecionados.filter(c => c !== chaveClicada);
    }
    if (selecionados.length === 0) return [chaveClicada];
    if (selecionados.length === 1) return [selecionados[0], chaveClicada];
    return [chaveClicada];
  }

  function classificarCausalidade(eventos, alvo) {
    const papeis = new Map();
    const kAlvo = chave(alvo);
    for (const e of eventos) {
      const k = chave(e);
      if (k === kAlvo) {
        papeis.set(k, "selecionado");
        continue;
      }
      const rel = comparar(e.vetor_depois, alvo.vetor_depois);
      if (rel === "→") papeis.set(k, "passado");
      else if (rel === "←") papeis.set(k, "futuro");
      else if (rel === "=") papeis.set(k, "igual");
      else papeis.set(k, "concorrente");
    }
    return papeis;
  }

  function estadoDestaque(eventos, { selecionados = [], transferenciaId = null } = {}) {
    const porChave = new Map(eventos.map(e => [chave(e), e]));
    const ativosSel = selecionados.filter(k => porChave.has(k));
    const filtroAtivo = Boolean(transferenciaId);
    const ativo = filtroAtivo || ativosSel.length > 0;
    const papeis = new Map();
    const esmaecidos = new Set();

    if (!ativo) {
      return { ativo: false, selecionados: [], papeis, esmaecidos, contagens: null, comparacao: null };
    }

    if (filtroAtivo) {
      for (const e of eventos) {
        if (e.transferencia_id !== transferenciaId) esmaecidos.add(chave(e));
      }
    }

    if (ativosSel.length === 1) {
      const alvo = porChave.get(ativosSel[0]);
      const mapa = classificarCausalidade(eventos, alvo);
      const contagens = { passado: 0, futuro: 0, concorrente: 0 };
      for (const [k, papel] of mapa.entries()) {
        papeis.set(k, papel);
        if (papel === "concorrente") esmaecidos.add(k);
        if (
          (papel === "passado" || papel === "futuro" || papel === "concorrente") &&
          (!filtroAtivo || porChave.get(k).transferencia_id === transferenciaId)
        ) {
          contagens[papel] += 1;
        }
      }
      esmaecidos.delete(ativosSel[0]);
      return { ativo: true, selecionados: ativosSel, alvo, papeis, esmaecidos, contagens, comparacao: null };
    }

    if (ativosSel.length >= 2) {
      const [kA, kB] = ativosSel;
      const a = porChave.get(kA);
      const b = porChave.get(kB);
      papeis.set(kA, "selecionado-a");
      papeis.set(kB, "selecionado-b");
      for (const e of eventos) {
        const k = chave(e);
        if (k !== kA && k !== kB) esmaecidos.add(k);
      }
      const detalhe = detalharComparacao(a.vetor_depois, b.vetor_depois);
      return {
        ativo: true,
        selecionados: [kA, kB],
        alvo: null,
        papeis,
        esmaecidos,
        contagens: null,
        comparacao: { a, b, ...detalhe },
      };
    }

    return { ativo: true, selecionados: [], alvo: null, papeis, esmaecidos, contagens: null, comparacao: null };
  }

  function setaEsmaecida(seta, destaque) {
    if (!destaque || !destaque.ativo) return false;
    return destaque.esmaecidos.has(chave(seta.de.evento)) || destaque.esmaecidos.has(chave(seta.para.evento));
  }

  function transferenciasUnicas(eventos) {
    const vistas = new Set();
    const lista = [];
    for (const e of eventos) {
      if (e.transferencia_id && !vistas.has(e.transferencia_id)) {
        vistas.add(e.transferencia_id);
        lista.push(e.transferencia_id);
      }
    }
    return lista;
  }

  const api = {
    PROCESSOS,
    chave,
    comparar,
    detalharComparacao,
    proximoEstadoSelecao,
    classificarCausalidade,
    estadoDestaque,
    setaEsmaecida,
    transferenciasUnicas,
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else raiz.Causal = api;
})(typeof window !== "undefined" ? window : globalThis);
