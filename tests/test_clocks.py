from common.clocks import LogicalClocks


def test_internal_incrementa_lamport_e_so_a_propria_posicao():
    c = LogicalClocks(1, 3)
    assert c.internal() == (0, 1, [0, 0, 0], [0, 1, 0])
    assert c.internal() == (1, 2, [0, 1, 0], [0, 2, 0])


def test_send_incrementa_uma_vez_e_devolve_carimbo():
    c = LogicalClocks(0, 3)
    c.internal()
    antes, depois, v0, v1 = c.send()
    assert (antes, depois, v0, v1) == (1, 2, [1, 0, 0], [2, 0, 0])


def test_multicast_e_um_unico_incremento():
    c = LogicalClocks(0, 3)
    _, L, _, V = c.send()
    assert (L, V) == (1, [1, 0, 0])  # o mesmo carimbo serve a todos os destinatários


def test_receive_com_lamport_da_mensagem_maior():
    c = LogicalClocks(1, 3)
    c.internal()  # L=1
    assert c.receive(5, [2, 0, 0]) == (1, 6, [0, 1, 0], [2, 2, 0])


def test_receive_com_lamport_da_mensagem_menor():
    c = LogicalClocks(1, 3)
    for _ in range(4):
        c.internal()  # L=4, V=[0,4,0]
    assert c.receive(2, [1, 0, 0]) == (4, 5, [0, 4, 0], [1, 5, 0])


def test_receive_vetor_misto_maior_em_algumas_posicoes_e_menor_em_outras():
    c = LogicalClocks(2, 3)
    c.receive(1, [0, 3, 0])  # V=[0,3,1]
    c.internal()  # V=[0,3,2]
    # mensagem: maior em V[0], menor em V[1], menor em V[2]
    _, _, antes, depois = c.receive(1, [4, 1, 1])
    assert antes == [0, 3, 2]
    assert depois == [4, 3, 3]
