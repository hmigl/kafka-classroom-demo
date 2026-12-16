import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const Causal = createRequire(import.meta.url)("../../observer/static/causal.js");

const ev = (processo, n, tipo, L, V, extra = {}) => ({
  evento_id: `${processo}:${n}`,
  processo,
  tipo,
  descricao: `${processo}#${n}`,
  lamport_antes: L - 1,
  lamport_depois: L,
  vetor_antes: V,
  vetor_depois: V,
  transferencia_id: "t-ref",
  ts_fisico: `2026-12-15T14:00:${String(n).padStart(2, "0")}.000Z`,
  ...extra,
});

// Execução de referência (§7c) com resposta de antifraude chegando antes em T#3.
const referencia = [
  ev("transferencias", 1, "interno", 1, [1, 0, 0]),
  ev("transferencias", 2, "envio", 2, [2, 0, 0], { msg_id: "m1" }),
  ev("antifraude", 1, "recebimento", 3, [2, 1, 0], { msg_id: "m1" }),
  ev("antifraude", 2, "interno", 4, [2, 2, 0]),
  ev("antifraude", 3, "envio", 5, [2, 3, 0], { msg_id: "m2" }),
  ev("contas", 1, "recebimento", 3, [2, 0, 1], { msg_id: "m1" }),
  ev("contas", 2, "interno", 4, [2, 0, 2]),
  ev("contas", 3, "envio", 5, [2, 0, 3], { msg_id: "m3" }),
  ev("transferencias", 3, "recebimento", 6, [3, 3, 0], { msg_id: "m2" }),
  ev("transferencias", 4, "recebimento", 7, [4, 3, 3], { msg_id: "m3" }),
  ev("transferencias", 5, "interno", 8, [5, 3, 3]),
  ev("transferencias", 6, "envio", 9, [6, 3, 3], { msg_id: "m4" }),
  ev("contas", 4, "recebimento", 10, [6, 3, 4], { msg_id: "m4" }),
  ev("contas", 5, "interno", 11, [6, 3, 5]),
];

test("comparar: casos básicos →, ←, ∥ e =", () => {
  assert.equal(Causal.comparar([2, 0, 0], [2, 1, 0]), "→");
  assert.equal(Causal.comparar([2, 1, 0], [2, 0, 0]), "←");
  assert.equal(Causal.comparar([2, 2, 0], [2, 0, 2]), "∥");
  assert.equal(Causal.comparar([1, 2, 3], [1, 2, 3]), "=");
});

test("execução de referência: T#2 → A#1 e A#2 ∥ C#2 com detalhe posição a posição", () => {
  const t2 = referencia.find(e => e.evento_id === "transferencias:2");
  const a1 = referencia.find(e => e.evento_id === "antifraude:1");
  const a2 = referencia.find(e => e.evento_id === "antifraude:2");
  const c2 = referencia.find(e => e.evento_id === "contas:2");

  const d1 = Causal.detalharComparacao(t2.vetor_depois, a1.vetor_depois);
  assert.equal(d1.relacao, "→");
  assert.deepEqual(d1.posicoes.map(p => [p.processo, p.op, p.decisiva]), [
    ["transferencias", "=", false],
    ["antifraude", "<", true],
    ["contas", "=", false],
  ]);

  const d2 = Causal.detalharComparacao(a2.vetor_depois, c2.vetor_depois);
  assert.equal(d2.relacao, "∥");
  assert.deepEqual(d2.posicoes.map(p => [p.processo, p.op, p.decisiva]), [
    ["transferencias", "=", false],
    ["antifraude", ">", true],
    ["contas", "<", true],
  ]);
});

test("1 clique em A#2 destaca passado e futuro causal e esmaece concorrentes", () => {
  const a2 = referencia.find(e => e.evento_id === "antifraude:2");
  const d = Causal.estadoDestaque(referencia, { selecionados: [Causal.chave(a2)] });

  const papel = id => d.papeis.get(Causal.chave(referencia.find(e => e.evento_id === id)));
  const esmaecido = id => d.esmaecidos.has(Causal.chave(referencia.find(e => e.evento_id === id)));

  assert.equal(papel("antifraude:2"), "selecionado");
  assert.equal(papel("transferencias:1"), "passado");
  assert.equal(papel("transferencias:2"), "passado");
  assert.equal(papel("antifraude:1"), "passado");
  assert.equal(papel("antifraude:3"), "futuro");
  assert.equal(papel("transferencias:3"), "futuro");
  assert.equal(papel("contas:5"), "futuro");

  for (const id of ["contas:1", "contas:2", "contas:3"]) {
    assert.equal(papel(id), "concorrente");
    assert.equal(esmaecido(id), true);
  }
  assert.equal(esmaecido("transferencias:2"), false);
  assert.equal(esmaecido("contas:5"), false);
  assert.deepEqual(d.contagens, { passado: 3, futuro: 7, concorrente: 3 });
});

test("máquina de cliques sequenciais: 1º seleciona A, 2º seleciona B, 3º recomeça em C, reclique desmarca", () => {
  let sel = [];
  sel = Causal.proximoEstadoSelecao(sel, "k1");
  assert.deepEqual(sel, ["k1"]);
  sel = Causal.proximoEstadoSelecao(sel, "k2");
  assert.deepEqual(sel, ["k1", "k2"]);
  sel = Causal.proximoEstadoSelecao(sel, "k3");
  assert.deepEqual(sel, ["k3"]);
  sel = Causal.proximoEstadoSelecao(sel, "k3");
  assert.deepEqual(sel, []);
});

test("filtro destacar transferência esmaece eventos de outras transferências e compõe com seleção", () => {
  const outra = ev("transferencias", 10, "interno", 12, [7, 3, 5], { transferencia_id: "t-outra" });
  const todos = [...referencia, outra];

  const dFiltro = Causal.estadoDestaque(todos, { transferenciaId: "t-ref" });
  assert.equal(dFiltro.esmaecidos.has(Causal.chave(outra)), true);
  assert.equal(dFiltro.esmaecidos.has(Causal.chave(referencia[0])), false);

  const t2 = referencia.find(e => e.evento_id === "transferencias:2");
  const a1 = referencia.find(e => e.evento_id === "antifraude:1");
  const dPar = Causal.estadoDestaque(todos, {
    selecionados: [Causal.chave(t2), Causal.chave(a1)],
    transferenciaId: "t-ref",
  });
  assert.equal(dPar.comparacao.relacao, "→");
  assert.equal(dPar.esmaecidos.has(Causal.chave(t2)), false);
  assert.equal(dPar.esmaecidos.has(Causal.chave(a1)), false);
  assert.equal(dPar.esmaecidos.has(Causal.chave(outra)), true);
  assert.deepEqual(Causal.transferenciasUnicas(todos), ["t-ref", "t-outra"]);
});

test("vetores iguais (ex.: entrega duplicada com outro ts_fisico) não caem em concorrente", () => {
  const a2 = referencia.find(e => e.evento_id === "antifraude:2");
  const duplicado = { ...a2, ts_fisico: "2026-12-15T14:00:59.000Z" };
  const todos = [...referencia, duplicado];

  const d = Causal.estadoDestaque(todos, { selecionados: [Causal.chave(a2)] });
  assert.equal(d.papeis.get(Causal.chave(duplicado)), "igual");
  assert.equal(d.esmaecidos.has(Causal.chave(duplicado)), false);
  assert.deepEqual(d.contagens, { passado: 3, futuro: 7, concorrente: 3 });
});
