import functools, http.server, threading
from playwright.sync_api import sync_playwright

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

server=http.server.ThreadingHTTPServer(("127.0.0.1",0),Quiet)
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}/projects"
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for project,expected in [("enercast",42),("aerocast",43)]:
        for width,height in [(1440,900),(390,844)]:
            page=browser.new_page(viewport={"width":width,"height":height},reduced_motion="reduce")
            errors=[]
            page.on("pageerror",lambda e: errors.append(str(e)))
            page.goto(f"{url}/{project}/index.html")
            page.locator("#intelligence").scroll_into_view_if_needed()
            assert page.locator(".orbit-node").count()==6
            page.locator(".orbit-node").first.focus()
            assert "simulated observations" in page.locator("#hud-description").inner_text()
            assert page.locator("#hud-voice").get_attribute("aria-pressed")=="true"
            page.locator("#hud-voice").click()
            assert page.locator("#hud-voice").get_attribute("aria-pressed")=="false"
            page.locator("#hud-voice").click()
            assert page.locator("#hud-voice").get_attribute("aria-pressed")=="true"
            assert page.locator("#panorama").is_visible()
            assert page.locator("#panorama").evaluate("e=>e.width>0 && e.height>0")
            page.locator("#panorama-toggle").click()
            assert not page.locator("#panorama").is_visible()
            page.locator("#panorama-toggle").click()
            assert page.locator("#panorama").is_visible()
            page.locator("#hud-stop").click()
            page.locator("#hud-motion").click()
            assert page.locator("#intelligence").evaluate("e=>e.classList.contains('motion-paused')")
            before=page.locator(".orbit-node").first.get_attribute("style")
            page.locator("#hud-right").click()
            assert page.locator(".orbit-node").first.get_attribute("style")!=before
            assert not errors,errors
            page.goto(f"{url}/{project}/models.html")
            page.locator("#workspace").wait_for(state="visible")
            assert page.locator("#models .model").count()==45
            assert page.locator("#ranking tr").count()==expected
            assert page.locator("#forecast circle").count()>0
            assert page.locator("#models .model[data-narration]").count()==45
            page.locator("#search").fill("ARIMA")
            assert 0<page.locator("#models .model").count()<45
            assert not errors,errors
            page.close()
            print(project,width,"PASS",flush=True)
    browser.close()
server.shutdown()
