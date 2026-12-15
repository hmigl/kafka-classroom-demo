"""Cenário `sucesso` (§7c) simulado com 3 instâncias, sem Kafka."""
import pytest

from common.clocks import LogicalClocks, compare


def _depois(r):
    return r[1], r[3]


@pytest.mark.parametrize("antifraude_primeiro", [True, False])
def test_sucesso_confere_com_a_tabela_de_referencia(antifraude_primeiro):
    T, A, C = LogicalClocks(0, 3), LogicalClocks(1, 3), LogicalClocks(2, 3)

    assert _depois(T.internal()) == (1, [1, 0, 0])
    L, V = _depois(T.send())
    assert (L, V) == (2, [2, 0, 0])
    t2 = (L, V)

    assert _depois(A.receive(*t2)) == (3, [2, 1, 0])
    assert _depois(A.internal()) == (4, [2, 2, 0])
    resp_a = _depois(A.send())
    assert resp_a == (5, [2, 3, 0])

    assert _depois(C.receive(*t2)) == (3, [2, 0, 1])
    assert _depois(C.internal()) == (4, [2, 0, 2])
    resp_c = _depois(C.send())
    assert resp_c == (5, [2, 0, 3])

    primeira, segunda = (resp_a, resp_c) if antifraude_primeiro else (resp_c, resp_a)
    assert _depois(T.receive(*primeira)) == (6, [3, 3, 0] if antifraude_primeiro else [3, 0, 3])
    assert _depois(T.receive(*segunda)) == (7, [4, 3, 3])
    assert _depois(T.internal()) == (8, [5, 3, 3])
    efetivar = _depois(T.send())
    assert efetivar == (9, [6, 3, 3])

    assert _depois(C.receive(*efetivar)) == (10, [6, 3, 4])
    assert _depois(C.internal()) == (11, [6, 3, 5])


def test_exemplos_do_video():
    assert compare([2, 0, 0], [2, 1, 0]) == "→"  # T#2 → A#1
    assert compare([2, 2, 0], [2, 0, 2]) == "∥"  # A#2 ∥ C#2
