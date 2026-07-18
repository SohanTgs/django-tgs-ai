from pathlib import Path

from playwright.sync_api import sync_playwright


project_root = Path(__file__).resolve().parent.parent

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    page.goto("http://127.0.0.1:8000/", wait_until="networkidle")
    page.evaluate(
        """() => {
            window.__tgsStreamSnapshots = [];
            new MutationObserver(() => {
                const content = document.querySelector('#typing-message .message-content');
                const value = content?.innerText.trim();
                if (value && window.__tgsStreamSnapshots.at(-1) !== value) {
                    window.__tgsStreamSnapshots.push(value);
                }
            }).observe(document.querySelector('#messages'), {subtree: true, childList: true, characterData: true});
        }"""
    )
    page.locator("#message-input").fill(
        "Reply with exactly these words: TGS is ready"
    )
    page.locator("#send-button").click()
    assistant = page.locator(".message-assistant:not(#typing-message)")
    assistant.wait_for(state="visible", timeout=180_000)
    response = assistant.last.locator(".message-content").inner_text().strip()
    assert "TGS is ready" in response, response
    assert not assistant.last.evaluate("element => element.classList.contains('message-error')")
    snapshots = page.evaluate("window.__tgsStreamSnapshots")
    assert len(snapshots) >= 2, snapshots
    active_conversation = page.locator(".conversation-item.active a span")
    assert "Reply with exactly" in active_conversation.inner_text()
    page.screenshot(path=project_root / ".runtime" / "tgs-chat-verified.png")
    print(f"TGS response: {response}")
    browser.close()
