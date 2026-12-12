"""Faktury sklepu MeowShop (dane zmyślone, repo demo AgentGate)."""

VAT_RATE = 0.23


def subtotal(items):
    """Suma netto pozycji: lista słowników z polami price i qty."""
    return round(sum(item["price"] * item["qty"] for item in items), 2)


def apply_discount(amount, percent):
    """Odejmuje rabat procentowy, np. percent=10 oznacza 10%."""
    return round(amount - amount * percent, 2)


def total_with_vat(items, discount_percent=0):
    """Kwota brutto po rabacie."""
    net = apply_discount(subtotal(items), discount_percent)
    return round(net * (1 + VAT_RATE), 2)
