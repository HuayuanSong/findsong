"""Run with Playwright and Chrome against the local Streamlit app on port 8501."""

from playwright.sync_api import expect, sync_playwright


def exercise(browser, mobile):
    size = {"width": 390, "height": 700} if mobile else {"width": 1280, "height": 700}
    page = browser.new_page(viewport=size, is_mobile=mobile, has_touch=mobile)
    # Keep the test offline and exercise the missing-cover fallback.
    page.route("https://open.spotify.com/oembed**", lambda route: route.fulfill(status=404))
    page.goto("http://127.0.0.1:8501/", wait_until="domcontentloaded")
    app = page.frame_locator("iframe").first
    expect(app.locator("#similar article")).to_have_count(10)
    expect(app.locator("#selected .sleeve svg")).to_be_visible()
    expect(app.locator("canvas")).to_have_count(0)
    footer = app.locator("footer")
    touch = page.context.new_cdp_session(page) if mobile else None

    def scroll(direction):
        # Clicking an off-screen element would auto-scroll, hiding a broken viewport.
        if not mobile:
            page.mouse.move(800, 490)
            page.mouse.wheel(0, 1700 * direction)
            return
        start = 600 if direction > 0 else 120
        for step in range(13):
            finger = {"x": 180, "y": start - direction * step * 39}
            touch.send("Input.dispatchTouchEvent", {
                "type": "touchMove" if step else "touchStart", "touchPoints": [finger],
            })
            page.wait_for_timeout(20)
        touch.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})

    def reach_bottom():
        expect(footer).not_to_be_in_viewport()
        scroll(1)
        if mobile:
            page.wait_for_timeout(350)
            scroll(1)
        expect(footer).to_be_in_viewport(ratio=0.98)

    reach_bottom()
    expect(app.locator("#similar article").last).to_be_in_viewport(ratio=0.98)
    scroll(-1)
    expect(app.locator("#by-genre")).to_be_in_viewport()
    app.locator("#by-genre").click()
    expect(app.locator("#genre-list article")).to_have_count(6)
    reach_bottom()
    expect(app.locator("#more")).to_be_in_viewport(ratio=0.98)
    if not mobile:
        app.locator("#viewport").focus()
        page.keyboard.press("Home")
        expect(app.locator("#by-song")).to_be_in_viewport()
        page.keyboard.press("End")
        expect(footer).to_be_in_viewport(ratio=0.98)
    page.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(channel="chrome")
        for phone in (False, True):
            exercise(chrome, phone)
            print("Touch scrolling passed." if phone else "Wheel and keyboard scrolling passed.")
        chrome.close()
