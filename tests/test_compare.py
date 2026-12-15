from common.clocks import compare


def test_precede():
    assert compare([2, 0, 0], [2, 1, 0]) == "→"


def test_sucede():
    assert compare([2, 1, 0], [2, 0, 0]) == "←"


def test_concorrentes():
    assert compare([2, 2, 0], [2, 0, 2]) == "∥"


def test_iguais():
    assert compare([1, 2, 3], [1, 2, 3]) == "="
