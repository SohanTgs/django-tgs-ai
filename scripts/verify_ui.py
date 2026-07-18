from pathlib import Path

from playwright.sync_api import sync_playwright


PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_ROOT / ".runtime"
URL = "http://127.0.0.1:8000/"


def verify_viewport(page, name, width, height):
    page.set_viewport_size({"width": width, "height": height})
    page.goto(URL, wait_until="networkidle")
    page.screenshot(path=OUTPUT_DIR / f"tgs-{name}.png", full_page=False)

    dimensions = page.evaluate(
        """() => ({
            innerWidth: window.innerWidth,
            scrollWidth: document.documentElement.scrollWidth,
            composerRight: document.querySelector('.composer').getBoundingClientRect().right,
            headingRight: document.querySelector('.empty-state h1').getBoundingClientRect().right
        })"""
    )
    assert dimensions["scrollWidth"] <= dimensions["innerWidth"], dimensions
    assert dimensions["composerRight"] <= dimensions["innerWidth"], dimensions
    assert dimensions["headingRight"] <= dimensions["innerWidth"], dimensions
    print(f"{name}: {dimensions}")


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page()
    verify_viewport(page, "desktop", 1440, 900)
    verify_viewport(page, "mobile", 390, 844)
    browser.close()

