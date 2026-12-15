import logging
import threading

from antifraude.logica import Antifraude
from common.kafka_io import consumir, criar_processo, encerrar_com_sinais

logging.basicConfig(level=logging.INFO)


def main():
    parar = threading.Event()
    encerrar_com_sinais(parar)
    servico = Antifraude(criar_processo("antifraude"))
    consumir(servico.processo, servico.tratar, parar)


if __name__ == "__main__":
    main()
