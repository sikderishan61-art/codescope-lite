# Screenshots

Screenshots in this folder are taken from the **running application with real analysis data** (or, where a
filename says `fixtures`/the page shows the amber banner, from the labelled sample-data mode). Never use mock-ups.

## Retaking them

1. Start the backend and the frontend (see the main README) and, for the dashboard, `streamlit run app.py`.
2. Analyse `samples/demo-shop.zip` (upload it in the web UI: Repositories, Add repository, Upload archive).
   For richer pictures also analyse this repository's `analyzer/src` folder.
3. Capture at **1440 x 900** for desktop, **820** for tablet and **390** for phone, dark theme first.
4. Name files `<surface>-<width>-<page>.png`, for example `web-1440-health.png`, `dashboard-1440-dependencies.png`.
5. Scripted capture (Playwright for Python):

```python
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    page = p.chromium.launch().new_page(viewport={"width": 1440, "height": 900})
    page.goto("http://localhost:5173/health")           # React UI
    page.wait_for_load_state("networkidle")
    page.screenshot(path="docs/screenshots/web-1440-health.png", full_page=True)
```

Streamlit renders inside a scrolling container: use a tall viewport (for example height 2200) for full-page captures.
Check each image for horizontal overflow, truncated labels and the "not measured" labels before committing it.
