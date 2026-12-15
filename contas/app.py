import logging
import threading

from contas.logica import Contas
from common.kafka_io import consumir, criar_processo, encerrar_com_sinais

logging.basicConfig(level=logging.INFO)


def main():
    parar = threading.Event()
    encerrar_com_sinais(parar)
    servico = Contas(criar_processo("contas"))
    consumir(servico.processo, servico.tratar, parar)


if __name__ == "__main__":
    main()
