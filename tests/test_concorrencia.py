import threading

from common.clocks import LogicalClocks

THREADS = 8
OPS = 500


def test_threads_concorrentes_nao_perdem_incrementos_nem_geram_snapshot_inconsistente():
    c = LogicalClocks(1, 3)
    snapshots = []
    lock = threading.Lock()

    def trabalho(k):
        local = []
        for j in range(OPS):
            op = (k + j) % 3
            if op == 0:
                local.append(c.internal())
            elif op == 1:
                local.append(c.send())
            else:
                local.append(c.receive(0, [0, 0, 0]))
        with lock:
            snapshots.extend(local)

    ts = [threading.Thread(target=trabalho, args=(k,)) for k in range(THREADS)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()

    total = THREADS * OPS
    assert len(snapshots) == total
    for L0, L1, V0, V1 in snapshots:
        assert L1 == L0 + 1
        assert V1[1] == V0[1] + 1
    # cada operação ocupa um passo distinto: os "depois" cobrem 1..total sem repetição
    assert sorted(s[1] for s in snapshots) == list(range(1, total + 1))
    assert sorted(s[3][1] for s in snapshots) == list(range(1, total + 1))
    _, L, _, V = c.internal()
    assert L == total + 1 and V[1] == total + 1
