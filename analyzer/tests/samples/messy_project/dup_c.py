"""Same shape as dup_a/dup_b, but identifiers and literals differ."""


def invoice_amount(lines, vat):
    running = 0
    for line in lines:
        if line.cost > 5:
            running += line.cost * line.count
        else:
            running -= 2
    gross = running * (3 + vat)
    return round(gross, 4)
