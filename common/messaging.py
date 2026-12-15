"""Acoplamento dos relógios com as mensagens.

Nenhuma mensagem sai ou entra sem passar por aqui, e portanto sem passar pelo relógio.
O transporte (Kafka) é injetado como a função `publicar(topico, mensagem)`.
"""
import os
import random
import time
import uuid
from datetime import datetime, timezone

from common.clocks import LogicalClocks

PROCESSOS = ["transferencias", "antifraude", "contas"]
TOPICO_EVENTOS = "clock-events"

_COR = {"interno": "\x1b[90m", "envio": "\x1b[34m", "recebimento": "\x1b[32m"}
_RESET = "\x1b[0m"


def caixa(nome: str) -> str:
    return f"{nome}.inbox"


def parse_faixa(texto: str) -> tuple[float, float]:
    minimo, maximo = texto.split("-")
    return float(minimo), float(maximo)


def _vetor(v: list[int]) -> str:
    return "[" + ",".join(str(x) for x in v) + "]"


class Processo:
    def __init__(self, nome, publicar, esperar=time.sleep, delay_envio=(0.0, 1.0),
                 delay_processamento=(0.5, 3.0), saida=print, processos=PROCESSOS):
        self.nome = nome
        self.indice = processos.index(nome)
        self.clocks = LogicalClocks(self.indice, len(processos))
        self.delay_envio = delay_envio
        self.delay_processamento = delay_processamento
        self._publicar = publicar
        self._esperar = esperar
        self._saida = saida

    @classmethod
    def do_ambiente(cls, nome, publicar, **kwargs):
        return cls(
            nome,
            publicar,
            delay_envio=parse_faixa(os.getenv("DELAY_ENVIO", "0.0-1.0")),
            delay_processamento=parse_faixa(os.getenv("DELAY_PROCESSAMENTO", "0.5-3.0")),
            **kwargs,
        )

    # --- eventos ---------------------------------------------------------

    def enviar(self, tipo, para, transferencia_id, dados):
        """Evento de envio. Um multicast é um único send(), com o mesmo carimbo para todos."""
        self._esperar(random.uniform(*self.delay_envio))
        L0, L1, V0, V1 = self.clocks.send()
        env = {
            "msg_id": uuid.uuid4().hex[:6],
            "tipo": tipo,
            "de": self.nome,
            "para": list(para),
            "transferencia_id": transferencia_id,
            "dados": dados,
            "lamport": L1,
            "vetor": V1,
        }
        descricao = tipo + (f" ({dados['resultado']})" if "resultado" in dados else "")
        self._registrar("envio", descricao, env, (L0, L1, V0, V1))
        for destino in para:
            self._publicar(caixa(destino), env)
        return env

    def entregar(self, env, handler):
        """Evento de recebimento; só depois disso o envelope chega ao handler de negócio."""
        resultado = self.clocks.receive(env["lamport"], env["vetor"])
        descricao = env["tipo"]
        if "resultado" in env["dados"]:
            descricao += f" ({env['dados']['resultado']})"
        self._registrar("recebimento", descricao, env, resultado)
        handler(env)

    def interno(self, descricao, transferencia_id, processamento=True):
        """Evento interno; o delay de processamento fica fora do lock, antes do evento."""
        if processamento:
            self._esperar(random.uniform(*self.delay_processamento))
        resultado = self.clocks.internal()
        self._registrar("interno", descricao, {"transferencia_id": transferencia_id}, resultado)

    # --- observabilidade (instrumentação: não mexe nos relógios) ---------

    def _registrar(self, tipo, descricao, env, resultado):
        L0, L1, V0, V1 = resultado
        registro = {
            "evento_id": f"{self.nome}:{V1[self.indice]}",
            "processo": self.nome,
            "tipo": tipo,
            "descricao": descricao,
            "msg_id": env.get("msg_id"),
            "msg_tipo": env.get("tipo"),
            "de": env.get("de", self.nome),
            "para": env.get("para", []),
            "transferencia_id": env.get("transferencia_id"),
            "lamport_antes": L0, "lamport_depois": L1,
            "vetor_antes": V0, "vetor_depois": V1,
            "ts_fisico": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        }
        self._saida(self._linha(tipo, descricao, env, registro))
        try:
            self._publicar(TOPICO_EVENTOS, registro)
        except Exception as erro:  # a observabilidade nunca derruba o algoritmo
            self._saida(f"[{self.nome}] aviso: registro não publicado ({erro})")

    def _linha(self, tipo, descricao, env, r):
        rotulo = {"interno": "INTERNO", "envio": "ENVIO", "recebimento": "RECEBIMENTO"}[tipo]
        if tipo == "envio":
            detalhe = f"msg={env['msg_id']} {env['tipo']} → {', '.join(env['para'])}"
        elif tipo == "recebimento":
            detalhe = f"msg={env['msg_id']} {env['tipo']} ← {env['de']}"
        else:
            detalhe = f"{descricao}"
        return (f"{_COR[tipo]}[{self.nome}] {rotulo:<11} {detalhe}"
                f" | L: {r['lamport_antes']}→{r['lamport_depois']}"
                f" | V: {_vetor(r['vetor_antes'])}→{_vetor(r['vetor_depois'])}{_RESET}")
