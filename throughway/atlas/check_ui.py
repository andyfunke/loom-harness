"""Optional UI checks. Run with Python Playwright and Chromium installed."""
import shutil
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=shutil.which("chromium"))
    page = browser.new_page(viewport={"width": 1400, "height": 920}, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("https://atlas.test/**", lambda r: r.fulfill(
        content_type="text/html", body=Path(__file__).with_name("index.html").read_text()))
    page.goto("https://atlas.test/")
    page.set_default_timeout(6500)

    def click(selector):
        page.locator(selector).first.click()

    def menu():
        click('[aria-label="Multiverse history"]')

    def worlds():
        return page.evaluate("Atlas.layers().length")

    click("#actLaunch")
    click("#actSheet .primaryAct")
    expect(page.locator("#actSheet")).to_be_hidden()
    expect(page.locator(".actionResult")).to_contain_text("Isolated")
    click("#loom .toFilters")
    for host in ["#loom", "#panel"]:
        if host == "#panel":
            click("#lens button:nth-child(2)")
        for i in [2, 3, 4, 1]:
            click(f"{host} .quad button:nth-child({i})")
            expect(page.locator("#analysisMap")).to_have_count(int(i != 1))
            if i != 1:
                expect(page.locator("#analysisMap")).to_have_attribute("data-clade", str(i-1))

    macros = page.locator("#panel .macroList button").all_text_contents()
    assert len(macros) == 10
    for name in macros:
        click("#panel .macroBar button")
        click(f'#panel .macroList button:text-is("{name}")')
        expect(page.locator("#viewReadout")).to_contain_text(name)
        click("#panel .heading button")

    click("#lens button:last-child")
    click("#composer .janus")
    click("#composer .foldLayer")
    expect(page.locator(".layerStack .layerStack").first).to_be_visible()
    assert worlds() == 4
    menu()
    click('#mvPopup button:text-is("Reset graph")')
    assert worlds() == 3
    page.keyboard.press("ArrowLeft")
    assert worlds() == 4
    menu()
    click('#mvPopup button:text-is("Reset history")')
    click('#mvPopup button:text-is("Delete history")')
    page.reload()
    assert worlds() == 4
    expect(page.locator('[aria-label="Previous state"]')).to_be_disabled()
    menu()
    click('#mvPopup button:text-is("Reset both")')
    click('#mvPopup button:text-is("Reset everything")')
    page.reload()
    assert worlds() == 3
    expect(page.locator('[aria-label="Previous state"]')).to_be_disabled()
    assert not errors, errors
    print("Act, both clade views, ten macros, nested canvases and reset controls passed.")
    browser.close()
