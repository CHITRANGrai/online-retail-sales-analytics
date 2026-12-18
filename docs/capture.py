from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[1] / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1400, "height": 900})
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.goto("http://127.0.0.1:8774/index.html", wait_until="networkidle")
    page.wait_for_selector("#kpis .value", timeout=60000)
    before = page.locator("#kpis .value").first.inner_text()
    page.screenshot(path=str(OUT / "executive.png"), full_page=True)
    page.select_option("#country", "Germany")
    page.wait_for_timeout(800)
    print("before", before, "germany", page.locator("#kpis .value").first.inner_text(), "errors", errors)
    page.goto("http://127.0.0.1:8774/drill.html", wait_until="networkidle")
    page.wait_for_selector("#aovChart", timeout=60000)
    page.screenshot(path=str(OUT / "drill.png"), full_page=True)
    page.goto("http://127.0.0.1:8774/details.html", wait_until="networkidle")
    page.wait_for_selector("#rows tr", timeout=60000)
    page.screenshot(path=str(OUT / "details.png"), full_page=False)
    browser.close()
