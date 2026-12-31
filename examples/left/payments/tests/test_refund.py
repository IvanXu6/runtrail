from src.refund import valid_refund


def test_full_refund():
    assert valid_refund(4200, 4200)


def test_zero_is_rejected():
    assert not valid_refund(4200, 0)
