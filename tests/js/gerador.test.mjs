import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const Gerador = createRequire(import.meta.url)("../../observer/static/gerador.js");

const ligado = { ligado: true, intervalo: "1-3", duracao: 60, restante: 42, disparos: 7 };
const desligado = { ligado: false, intervalo: null, duracao: null, restante: 0, disparos: 0 };

test("restante desconta o tempo desde a última sincronização com GET /gerador", () => {
  assert.equal(Gerador.restante(ligado, 1000, 1000), 42);
  assert.equal(Gerador.restante(ligado, 1000, 11000), 32);
});

test("restante nunca fica negativo e é zero quando desligado ou indisponível", () => {
  assert.equal(Gerador.restante(ligado, 0, 60000), 0);
  assert.equal(Gerador.restante(desligado, 0, 0), 0);
  assert.equal(Gerador.restante(null, 0, 0), 0);
});

test("descrever mostra intervalo, contagem regressiva arredondada para cima e disparos", () => {
  assert.equal(Gerador.descrever(ligado, 41.2), "ligado · intervalo 1-3 s · 42 s restantes · 7 disparos");
  assert.equal(Gerador.descrever({ ...ligado, disparos: 1 }, 5), "ligado · intervalo 1-3 s · 5 s restantes · 1 disparo");
});

test("descrever desligado e indisponível", () => {
  assert.equal(Gerador.descrever(desligado, 0), "desligado");
  assert.equal(Gerador.descrever({ ...desligado, disparos: 3 }, 0), "desligado · 3 disparos na última rodada");
  assert.equal(Gerador.descrever(null, 0), "gerador indisponível");
});

test("pedido para ligar envia intervalo e duração numérica; vazio vira null para o servidor recusar", () => {
  assert.deepEqual(Gerador.pedido(true, { intervalo: " 1-3 ", duracao: "60" }), { ligado: true, intervalo: "1-3", duracao: 60 });
  assert.deepEqual(Gerador.pedido(true, { intervalo: "1-3", duracao: " " }), { ligado: true, intervalo: "1-3", duracao: null });
});

test("pedido para desligar não leva parâmetros", () => {
  assert.deepEqual(Gerador.pedido(false, { intervalo: "x", duracao: "" }), { ligado: false });
});

test("mensagemErro tira o prefixo do pydantic de cada item", () => {
  assert.equal(Gerador.mensagemErro("Value error, 'duracao' é obrigatória"), "'duracao' é obrigatória");
  assert.equal(Gerador.mensagemErro("Value error, a; Value error, b"), "a; b");
  assert.equal(Gerador.mensagemErro("HTTP 502"), "HTTP 502");
});
