"""Offline smoke test. Run after python run.py."""
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 1360, "height": 970})
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("request", lambda req: errors.append(req.url) if not req.url.startswith("file:") else None)
    page.goto(Path("output/report.html").resolve().as_uri())
    assert not errors, errors
    assert page.locator("#person option").count() == 50
    assert page.locator("#bars .bar").count() == 14
    page.screenshot(path="docs/overview.png")
    page.click("#next")
    assert "Page 2" in page.inner_text("#page")
    page.select_option("#severity", "High")
    page.select_option("#kind", "Absence")
    page.select_option("#repeat", "yes")
    assert page.inner_text("#count") == "10 matching alerts"
    page.fill("#query", "P004")
    assert page.locator("#rows tr").count() == 1
    page.click("#rows button")
    assert page.input_value("#person") == "P004"
    page.fill("#query", "zzzz")
    assert "No matches" in page.inner_text("#page")
    page.select_option("#person", "P003")
    page.click("#traits button:nth-child(3)")
    assert page.locator("#timeline circle[r='5']").count() >= 2
    page.set_viewport_size({"width": 375, "height": 812})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors, errors
    browser.close()
    print("Offline desktop and mobile checks passed.")
