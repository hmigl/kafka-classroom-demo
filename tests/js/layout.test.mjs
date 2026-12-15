import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const Layout = createRequire(import.meta.url)("../../observer/static/layout.js");

const t0 = Date.parse("2026-12-15T14:00:00.000Z");
const ev = (processo, n, tipo, seg, L, extra = {}) => ({
  evento_id: `${processo}:${n}`, processo, tipo, ts_fisico: new Date(t0 + seg * 1000).toISOString(),
  lamport_depois: L, vetor_depois: [0, 0, 0], msg_id: null, ...extra,
});

test("modo físico: x proporcional ao tempo dentro da janela e uma linha por processo", () => {
  const eventos = [ev("transferencias", 1, "interno", 0, 1), ev("antifraude", 1, "recebimento", 5, 3), ev("contas", 1, "recebimento", 10, 3)];
  const nos = Layout.posicionar(eventos, { modo: "fisico", janela: { ini: t0, fim: t0 + 10000 }, largura: 1000, margem: 100 });
  assert.deepEqual(nos.map(n => n.x), [100, 600, 1100]);
  assert.deepEqual(nos.map(n => n.linha), [0, 1, 2]);
});

test("modo físico: eventos fora da janela não aparecem", () => {
  const eventos = [ev("contas", 1, "interno", -3, 1), ev("contas", 2, "interno", 4, 2), ev("contas", 3, "interno", 20, 3)];
  const nos = Layout.posicionar(eventos, { modo: "fisico", janela: { ini: t0, fim: t0 + 10000 }, largura: 1000, margem: 0 });
  assert.deepEqual(nos.map(n => n.evento.evento_id), ["contas:2"]);
});

test("modo Lamport: x pelo valor de L, mesmo L alinha, e mostra tudo (sem janela)", () => {
  const eventos = [ev("transferencias", 2, "envio", 0, 2), ev("antifraude", 1, "recebimento", 50, 3), ev("contas", 1, "recebimento", 99, 3), ev("contas", 2, "interno", 120, 4)];
  const nos = Layout.posicionar(eventos, { modo: "lamport", janela: { ini: t0, fim: t0 + 1000 }, passo: 60, margem: 40 });
  assert.deepEqual(nos.map(n => n.x), [40, 100, 100, 160]);
});

test("setas: multicast gera uma seta para cada recebimento, ligadas por msg_id", () => {
  const eventos = [
    ev("transferencias", 2, "envio", 0, 2, { msg_id: "m1" }),
    ev("antifraude", 1, "recebimento", 1, 3, { msg_id: "m1" }),
    ev("contas", 1, "recebimento", 2, 3, { msg_id: "m1" }),
    ev("contas", 2, "interno", 3, 4),
  ];
  const nos = Layout.posicionar(eventos, { modo: "fisico", janela: { ini: t0, fim: t0 + 10000 }, largura: 1000, margem: 0 });
  const setas = Layout.setas(nos);
  assert.deepEqual(setas.map(s => [s.de.evento.evento_id, s.para.evento.evento_id]),
    [["transferencias:2", "antifraude:1"], ["transferencias:2", "contas:1"]]);
});

test("setas: sem seta quando uma das pontas está fora da janela ou ainda não chegou", () => {
  const eventos = [
    ev("transferencias", 2, "envio", -5, 2, { msg_id: "m1" }),     // fora da janela
    ev("antifraude", 1, "recebimento", 1, 3, { msg_id: "m1" }),
    ev("contas", 3, "envio", 2, 5, { msg_id: "m2" }),               // ainda sem recebimento
  ];
  const nos = Layout.posicionar(eventos, { modo: "fisico", janela: { ini: t0, fim: t0 + 10000 }, largura: 1000, margem: 0 });
  assert.deepEqual(Layout.setas(nos), []);
});

test("janela: seguindo acompanha o agora; fixa congela o fim; N define o início", () => {
  assert.deepEqual(Layout.janela({ agora: 100000, segundos: 30, fimFixo: null }), { ini: 70000, fim: 100000 });
  assert.deepEqual(Layout.janela({ agora: 100000, segundos: 30, fimFixo: 60000 }), { ini: 30000, fim: 60000 });
});
