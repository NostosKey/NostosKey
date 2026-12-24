"""Loopback-only synthetic browser compatibility and client authorization."""
import ctypes
import http.client
import secrets
import ssl
from playwright.sync_api import sync_playwright
from native_v2 import stock_client

ORIGIN = "https://127.0.0.1:8443"
GATE = "https://localhost:9443"
SITE = "https://orbit.test:9090/"
PAIR = dict(origin=GATE, certPath="/device/client.crt", keyPath="/device/client.key")


def policy():
    ctx = ssl.create_default_context(cafile="/server.crt")

    def get(path, headers=None, method="GET"):
        c = http.client.HTTPSConnection("localhost", 9443, context=ctx, timeout=5)
        try:
            c.request(method, path, headers=headers or {})
            return c.getresponse().status
        finally:
            c.close()

    for wrong_pair in (False, True):
        if wrong_pair:
            ctx.load_cert_chain("/device/other.crt", "/device/other.key")
        try:
            get("/api/config")
        except ssl.SSLCertVerificationError:
            raise
        except (ssl.SSLError, ConnectionResetError, http.client.RemoteDisconnected):
            pass
        else:
            raise AssertionError("unpaired client reached gateway")
    ctx.load_cert_chain(PAIR["certPath"], PAIR["keyPath"])
    assert get("/api/config") == 200
    assert get("/api/config", {"Origin": "chrome-extension://" + "a" * 32}) == 200
    assert get("/api/sync") in (401, 403)
    assert get("/api/config", {"Cookie": "fake=1"}) == 403
    assert get("/api/config", {"Origin": "https://other.test"}) == 403
    for p in ("/", "/admin", "/nk/index.html", "/nk-source/api/sync", "/icons/a"):
        assert get(p) == 404
    for p in ("/api/ciphers", "/api/accounts/register", "/api/sync"):
        assert get(p, method="POST") == 404
    print("PASS  pairing required, API boundaries, no cookies, no cross-site reads")


def shortcut():
    # Real Chromium extension accelerator in the disposable Xvfb display.
    x = ctypes.CDLL("libX11.so.6")
    test = ctypes.CDLL("libXtst.so.6")
    x.XOpenDisplay.restype = ctypes.c_void_p
    display = ctypes.c_void_p(x.XOpenDisplay(None))
    assert display.value
    try:
        keys = [x.XKeysymToKeycode(display, key) for key in (0xffe3, 0xffe1, ord("l"))]
        for down in (1, 0):
            for key in keys if down else reversed(keys):
                test.XTestFakeKeyEvent(display, key, down, ctypes.c_ulong(0))
        x.XSync(display, 0)
    finally:
        x.XCloseDisplay(display)


def mobile(browser, email, password, modern):
    for width in (360, 390):
        page = browser.new_page(viewport={"width": width, "height": 810}, is_mobile=True,
                                has_touch=True, ignore_https_errors=True)
        web = "https://127.0.0.1:8444"
        assert page.request.get(web + "/api/sync").status == 403
        page.context.add_cookies([dict(name="lab", value="paired", url=web, secure=True)])
        page.goto(web + "/nk/index.html" + ("#v2" if modern else ""))
        page.locator("#email").fill(email)
        page.locator("#master").fill(password)
        page.locator("#unlock .primary").tap()
        item = page.locator("button.item").filter(has_text="Synthetic Orbit").first
        item.wait_for(state="attached")
        if item.is_visible():
            item.tap()
        page.get_by_text("tester", exact=True).filter(visible=True).first.wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.close()
        print("PASS  Chromium mobile web unlock and item", width)


def trial(pw, modern):
    email = "v2@example.com" if modern else "extension@example.com"
    password = secrets.token_urlsafe(27) + "Aa1!"
    browser = pw.chromium.launch()

    def fresh(route):
        page = browser.new_page(ignore_https_errors=True, locale="en-US")
        page.goto(ORIGIN + route)
        return page

    if modern:
        stock_client(fresh, email, password, True).close()
    q = fresh("/nk/index.html" + ("#v2" if modern else ""))
    expected = secrets.token_urlsafe(27)
    q.evaluate("""async ([email, master, modern, expected, site]) => {
        if (!modern) await vault.register(email, master);
        await vault.unlock(email, master, modern);
        await vault.read();
        await vault.save({kind:"login",title:"Synthetic Orbit",username:"tester",password:expected,site});
        vault.lock();
    }""", [email,password,modern,expected,SITE])
    mobile(browser, email, password, modern)
    browser.close()
    with pw.chromium.launch_persistent_context("/tmp/profile-" + str(modern), headless=False,
            channel="chromium", client_certificates=[PAIR], ignore_https_errors=True, locale="en-US",
            args=["--disable-extensions-except=/ext", "--load-extension=/ext",
                  "--disable-background-networking", "--disable-dev-shm-usage",
                  "--disable-gpu", "--disable-quic", "--host-resolver-rules=MAP orbit.test 127.0.0.1, MAP other.test 127.0.0.1", "--ignore-certificate-errors"]) as ctx:
        worker = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker")
        p = ctx.pages[0]
        p.set_default_timeout(45000)
        p.goto(worker.url.rsplit("/",1)[0] + "/popup/index.html?uilocation=popout")
        login = p.get_by_role("button", name="Log in",exact=True)
        for _ in range(3):
            login.click()
            p.wait_for_timeout(1500)
            if p.locator("input[type=email]:visible").count():
                break
        p.get_by_text("bitwarden.com",exact=True).first.click()
        p.get_by_text("self-hosted",exact=True).click()
        p.get_by_text("Server URL",exact=True).first.wait_for()
        p.locator("input:visible").last.fill(GATE)
        p.get_by_text("Save",exact=True).click()
        p.get_by_text("self-hosted",exact=True).wait_for()
        p.locator("input[type=email]").fill(email)
        p.get_by_text("Continue",exact=True).click()
        p.locator("input[type=password]:visible").fill(password)
        p.locator("button[type=submit]:visible").click()
        p.get_by_text("Synthetic Orbit",exact=True).first.wait_for()
        assert "tester" in p.locator("body").inner_text()
        print("PASS  gateway extension sign-in and sync", "V2" if modern else "V1")

        for site in ("https://other.test:9090/", SITE):
            tab = ctx.new_page()
            tab.goto(site)
            tab.bring_to_front()
            tab.locator("#user").click()
            tab.wait_for_timeout(1200)
            shortcut()
            if site == SITE:
                tab.wait_for_function("document.querySelector('#pass').value.length > 0", timeout=10000)
                assert tab.locator("#user").input_value() == "tester"
                assert secrets.compare_digest(tab.locator("#pass").input_value(), expected)
            else:
                tab.wait_for_timeout(2000)
                assert not tab.locator("#user").input_value() and not tab.locator("#pass").input_value()
            tab.close()
        print("PASS  shortcut autofill only on matching origin")


if __name__ == "__main__":
    policy()
    with sync_playwright() as pw:
        trial(pw, True)
        trial(pw, False)
