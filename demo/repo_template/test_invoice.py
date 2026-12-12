from invoice import apply_discount, subtotal, total_with_vat

ITEMS = [{"price": 50.0, "qty": 2}, {"price": 25.0, "qty": 4}]


def test_subtotal():
    assert subtotal(ITEMS) == 200.0


def test_no_discount():
    assert apply_discount(200.0, 0) == 200.0


def test_ten_percent_discount():
    assert apply_discount(200.0, 10) == 180.0


def test_total_with_vat_and_discount():
    assert total_with_vat(ITEMS, discount_percent=10) == 221.4
