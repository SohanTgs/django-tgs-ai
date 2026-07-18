from pathlib import Path

from playwright.sync_api import sync_playwright


project_root = Path(__file__).resolve().parent.parent
image_url = "/static/chat/img/render-test.svg"
long_line = "result = '" + ("TGS rich code block " * 14) + "'"
rich_message = f"""## Rich response

Here is `inline code` and a Python example:

```python
def greet(name):
    return f"Hello, {{name}}"

{long_line}
```

| Feature | Status |
| --- | --- |
| Scrolling | Ready |
| Code blocks | Ready |
| Images | Ready |

![TGS test image]({image_url})
"""

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel="msedge", headless=True)
    context = browser.new_context(viewport={"width": 390, "height": 844})
    context.grant_permissions(["clipboard-read", "clipboard-write"], origin="http://127.0.0.1:8000")
    page = context.new_page()
    page.goto("http://127.0.0.1:8000/", wait_until="networkidle")
    page.wait_for_function("window.TGSChat && window.marked && window.DOMPurify && window.hljs")

    for index in range(16):
        page.evaluate(
            "text => window.TGSChat.appendMessage('assistant', text, false)",
            f"Earlier message {index + 1}: enough content to make the chat panel scroll.",
        )
    page.evaluate(
        "text => window.TGSChat.appendMessage('assistant', text, false)",
        rich_message,
    )
    image = page.locator(".message-content img").last
    image.wait_for(state="visible")
    page.wait_for_timeout(500)

    code_block = page.locator(".code-block").last
    assert code_block.is_visible()
    assert code_block.locator(".code-language").inner_text() == "PYTHON"
    assert code_block.locator("code.hljs").count() == 1
    assert code_block.locator("pre").evaluate("el => el.scrollWidth > el.clientWidth")

    image_metrics = image.evaluate(
        "el => ({src: el.src, complete: el.complete, naturalWidth: el.naturalWidth, width: el.getBoundingClientRect().width, parentWidth: el.parentElement.getBoundingClientRect().width})"
    )
    assert image_metrics["naturalWidth"] == 800, image_metrics
    assert image_metrics["width"] <= image_metrics["parentWidth"], image_metrics

    scroll_metrics = page.locator("#messages").evaluate(
        "el => ({distance: el.scrollHeight - el.scrollTop - el.clientHeight})"
    )
    assert scroll_metrics["distance"] <= 2, scroll_metrics
    assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")

    code_block.locator(".code-copy").click()
    page.wait_for_function(
        "document.querySelector('.code-copy[title=\"Code copied\"]') !== null"
    )
    assert "def greet" in page.evaluate("navigator.clipboard.readText()")

    layout_metrics = page.evaluate(
        """() => ({
            scrollY: window.scrollY,
            documentHeight: document.documentElement.scrollHeight,
            viewportHeight: window.innerHeight,
            topbarTop: document.querySelector('.topbar').getBoundingClientRect().top,
            composerBottom: document.querySelector('.composer-wrap').getBoundingClientRect().bottom
        })"""
    )
    assert layout_metrics["scrollY"] == 0, layout_metrics
    assert layout_metrics["documentHeight"] == layout_metrics["viewportHeight"], layout_metrics
    assert layout_metrics["topbarTop"] == 0, layout_metrics
    assert layout_metrics["composerBottom"] <= layout_metrics["viewportHeight"], layout_metrics

    page.screenshot(path=project_root / ".runtime" / "tgs-rich-chat.png")
    print({"scroll": scroll_metrics, "image": image_metrics, "layout": layout_metrics})
    browser.close()
