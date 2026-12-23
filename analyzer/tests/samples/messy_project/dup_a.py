"""First copy of a block."""


def total_price(items, tax_rate):
    subtotal = 0
    for item in items:
        if item.price > 0:
            subtotal += item.price * item.quantity
        else:
            subtotal -= 1
    taxed = subtotal * (1 + tax_rate)
    return round(taxed, 2)
