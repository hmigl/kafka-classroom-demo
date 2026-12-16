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

test("situação traz só o que muda ao ligar, desligar ou ficar indisponível", () => {
  assert.equal(Gerador.situacao(ligado), "ligado · intervalo 1-3 s");
  assert.equal(Gerador.situacao(desligado), "desligado");
  assert.equal(Gerador.situacao({ ...desligado, disparos: 3 }), "desligado · 3 disparos na última rodada");
  assert.equal(Gerador.situacao({ ...desligado, disparos: 1 }), "desligado · 1 disparo na última rodada");
  assert.equal(Gerador.situacao(null), "gerador indisponível");
});

test("contagem arredonda o restante para cima e mostra os disparos só com o gerador ligado", () => {
  assert.equal(Gerador.contagem(ligado, 41.2), "42 s restantes · 7 disparos");
  assert.equal(Gerador.contagem({ ...ligado, disparos: 1 }, 5), "5 s restantes · 1 disparo");
  assert.equal(Gerador.contagem(desligado, 0), "");
  assert.equal(Gerador.contagem(null, 0), "");
});

test("consulta iniciada antes de um envio é descartada", () => {
  const c = Gerador.controle();
  const consulta = c.iniciarConsulta();
  c.iniciarEnvio();
  c.concluirEnvio();
  assert.equal(c.aceitar(consulta), false);
  assert.equal(c.aceitar(c.iniciarConsulta()), true);
});

test("consulta que começa ou termina durante um envio é descartada", () => {
  const c = Gerador.controle();
  const antes = c.iniciarConsulta();
  c.iniciarEnvio();
  const durante = c.iniciarConsulta();
  assert.equal(c.aceitar(antes), false);
  c.concluirEnvio();
  assert.equal(c.aceitar(durante), false);
});

test("resposta de uma consulta mais antiga não sobrescreve a de uma mais nova", () => {
  const c = Gerador.controle();
  const primeira = c.iniciarConsulta();
  const segunda = c.iniciarConsulta();
  assert.equal(c.aceitar(segunda), true);
  assert.equal(c.aceitar(primeira), false);
});

test("só declara indisponível depois de falhas seguidas", () => {
  const c = Gerador.controle(3);
  assert.equal(c.registrarFalha(), false);
  assert.equal(c.registrarFalha(), false);
  c.registrarSucesso();
  assert.equal(c.registrarFalha(), false);
  assert.equal(c.registrarFalha(), false);
  assert.equal(c.registrarFalha(), true);
});

test("só dá para alternar com o estado conhecido e sem envio em andamento", () => {
  const c = Gerador.controle();
  assert.equal(c.podeAlternar(null), false);
  assert.equal(c.podeAlternar(desligado), true);
  c.iniciarEnvio();
  assert.equal(c.podeAlternar(desligado), false);
  c.concluirEnvio();
  assert.equal(c.podeAlternar(ligado), true);
});

test("pedido para ligar envia duração numérica; vazio vira null e texto inválido segue cru para o servidor recusar", () => {
  assert.deepEqual(Gerador.pedido(true, { intervalo: " 1-3 ", duracao: "60" }), { ligado: true, intervalo: "1-3", duracao: 60 });
  assert.deepEqual(Gerador.pedido(true, { intervalo: "1-3", duracao: " " }), { ligado: true, intervalo: "1-3", duracao: null });
  assert.deepEqual(Gerador.pedido(true, { intervalo: "1-3", duracao: "1e999" }), { ligado: true, intervalo: "1-3", duracao: "1e999" });
  assert.deepEqual(Gerador.pedido(true, { intervalo: "1-3", duracao: "abc" }), { ligado: true, intervalo: "1-3", duracao: "abc" });
});

test("pedido para desligar não leva parâmetros", () => {
  assert.deepEqual(Gerador.pedido(false, { intervalo: "x", duracao: "" }), { ligado: false });
});

test("mensagemErro tira o prefixo do pydantic de cada item", () => {
  assert.equal(Gerador.mensagemErro("Value error, 'duracao' é obrigatória"), "'duracao' é obrigatória");
  assert.equal(Gerador.mensagemErro("Value error, a; Value error, b"), "a; b");
  assert.equal(Gerador.mensagemErro("HTTP 502"), "HTTP 502");
});
