# Sample repository

`demo-shop/` is a tiny project with **known, deliberate problems**. Use it to try CodeScope and to check that
your installation works. `demo-shop.zip` is the same folder, ready to upload (rebuild it with
`python samples/build_demo_zip.py`).

Expected results (the test suite asserts these; ESLint rows need ESLint installed):

| Where | Rule | What |
|---|---|---|
| `shop/pricing.py:6` | `CS-CX001` | `shipping_cost` cyclomatic complexity 11 (cognitive 11) |
| `shop/pricing.py:1-3` | `CS-IMP001` | unused `math`, `operating_system` (alias), `Optional`; `List` is used |
| `shop/invoices.py:1` | `CS-DUP001` | 9-line block identical to `shop/orders.py:5` (textual similarity only) |
| `shop/invoices.py:15` | `ruff:E722` | bare `except` |
| `web/cart.js:2,3` | `eslint:no-var` | `var` declarations |
| `web/cart.js:4` | `eslint:eqeqeq` | `==` instead of `===` |

Files: 5 analysed (4 Python, 1 JavaScript). The score is low on purpose: this small project is dense with problems,
and several score categories are normalised per 1000 lines.
