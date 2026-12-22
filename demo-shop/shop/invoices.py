def render_lines(items):
    lines = []
    for index, item in enumerate(items, start=1):
        name = item["name"].strip().title()
        qty = int(item["qty"])
        price = float(item["price"])
        total = qty * price
        lines.append(f"{index:>3}. {name:<30} {qty:>3} x {price:>8.2f} = {total:>9.2f}")
    return "\n".join(lines)


def invoice_text(items, customer):
    try:
        header = "Invoice for " + customer["name"]
    except:
        header = "Invoice"
    return header + "\n" + render_lines(items)
