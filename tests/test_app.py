"""Controleert de knop om het spel als app te installeren: per toestel, in elke taal, en of de browser het spel echt installeerbaar vindt."""
import json
from playwright.sync_api import sync_playwright
from test_spel import knop_vast, server

SAFARI = "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 "
CHROOM = "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 "
# naam: (user agent, vingers, breedte, hoogte)
TOESTEL = {
    "iphone": (f"Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) {SAFARI}Mobile/15E148 Safari/604.1", 5, 390, 664),
    "ipad": (f"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) {SAFARI}Safari/605.1.15", 5, 820, 1080),
    "android": (f"Mozilla/5.0 (Linux; Android 10; K) {CHROOM}Mobile Safari/537.36", 5, 412, 760),
    "windows": (f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) {CHROOM}Safari/537.36", 0, 1280, 720),
    "windows-raak": (f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) {CHROOM}Safari/537.36 Edg/143.0.0.0", 10, 1280, 720),
    "firefox": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:146.0) Gecko/20100101 Firefox/146.0", 0, 1280, 720),
    "mac-safari": (f"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) {SAFARI}Safari/605.1.15", 0, 1280, 720),
    "mac-chrome": (f"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) {CHROOM}Safari/537.36", 0, 1280, 720),
    "onbekend": (f"Mozilla/5.0 (X11; Linux x86_64) {CHROOM}Safari/537.36", 5, 800, 1200),
}
SPEELDE = {"t": 1, "taal": "nl", "set": {"modes": ["plus"], "sum": 20}, "rewards": [], "kid": {"name": "Test", "asset": ""},
           "demo": {"id": "demo", "name": "Het winterstraatje", "days": 1, "per": 15, "ratio": 1.7, "got": [1, 2, 3], "secret": False}}
VRAAG = """uitkomst => { window.gevraagd = 0; const e = new Event('beforeinstallprompt', {cancelable: true});
    e.prompt = async () => { gevraagd++ }; e.userChoice = Promise.resolve({outcome: uitkomst}); dispatchEvent(e); return e.defaultPrevented }"""


def open_op(b, url, fouten, naam, taal="nl-BE", stand=None, script="", breed=None, hoog=None):
    ua, vingers, w, h = TOESTEL[naam]
    c = b.new_context(user_agent=ua, viewport={"width": breed or w, "height": hoog or h}, locale=taal, timezone_id="Europe/Brussels", has_touch=vingers > 0)
    c.add_init_script(f"Object.defineProperty(navigator, 'maxTouchPoints', {{get: () => {vingers}}});{script}")
    if stand:
        c.add_init_script(f"localStorage.getItem('getallenstraat2') || localStorage.setItem('getallenstraat2', {json.dumps(stand)!r})")
    g = c.new_page()
    # vaste dag, zodat de kerstgroet er nooit over staat
    g.clock.install(time="2026-06-15T09:00:00+01:00")
    g.on("pageerror", lambda e: fouten.append(str(e)))
    g.on("request", lambda r: None if r.url.startswith((url, "data:", "blob:")) else fouten.append("extern: " + r.url))
    g.goto(url)
    g.wait_for_selector("#go:visible")
    return g


def main():
    srv, fouten = server(), []
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    with sync_playwright() as p:
        b = p.chromium.launch()

        # elk toestel krijgt de juiste stappen
        for naam, keuze, wel, niet in [
            ("iphone", "ios", "Zet op beginscherm", "startscherm"), ("ipad", "ios", "Zet op beginscherm", "Dock"),
            ("android", "android", "Toevoegen aan startscherm", "beginscherm"),
            ("windows", "computer", "Casten, opslaan en delen", "Dock"), ("windows-raak", "computer", "Meer hulpprogramma’s", "Dock"),
            ("mac-chrome", "computer", "installatie-icoon", "Dock"), ("mac-safari", "computer", "Voeg toe aan Dock", "Edge"),
            ("firefox", "computer", "In Safari op een Mac", "beginscherm"), ("onbekend", None, "Kies je toestel", "Dock"),
        ]:
            g = open_op(b, url, fouten, naam)
            g.click("#app")
            tekst = g.inner_text("#installeer")
            assert wel in tekst and niet not in tekst, (naam, tekst)
            aan = g.locator("#installeer [aria-pressed=true]")
            assert (aan.get_attribute("data-toestel") if aan.count() else None) == keuze, naam
            assert g.evaluate("document.documentElement.scrollWidth <= innerWidth"), naam
            # zelf een ander toestel kiezen kan altijd
            for k, zin in [("ios", "Zet op beginscherm"), ("android", "App installeren"), ("computer", "nieuwe icoon")]:
                g.click(f"[data-toestel={k}]")
                assert zin in g.inner_text("#installeer"), (naam, k)
            # toetsen spelen niet door achter de popup, Escape sluit
            vraag = g.inner_text("#stage")
            g.keyboard.press("5")
            assert g.inner_text("#stage") == vraag
            g.keyboard.press("Escape")
            assert not g.is_visible("#installeer")

        # de belofte dat alles bewaard blijft, staat er alleen waar de app dezelfde opslag gebruikt als deze browser
        for naam, blijft in [("android", True), ("windows", True), ("mac-chrome", True), ("mac-safari", False), ("ipad", False), ("firefox", False)]:
            g = open_op(b, url, fouten, naam, stand=SPEELDE)
            g.click("#app")
            assert ("blijft bewaard" in g.inner_text("#installeer")) is blijft and g.locator("#appkopie").count() == (not blijft), naam

        # als app gestart: geen knop
        for naam, script in [("iphone", "Object.defineProperty(navigator, 'standalone', {get: () => true})"),
                             ("android", "const m = window.matchMedia.bind(window); window.matchMedia = q => q.includes('standalone') ? {matches: true, addEventListener() {}} : m(q)")]:
            assert not open_op(b, url, fouten, naam, script=script).is_visible("#app"), naam

        # het installatievenster van de browser opent meteen, en na een weigering komen de stappen
        g = open_op(b, url, fouten, "android", stand=SPEELDE)
        assert g.evaluate(VRAAG, "dismissed"), "de browser toont anders zijn eigen balk"
        g.click("#app")
        assert g.evaluate("gevraagd") == 1 and not g.is_visible("#installeer")
        g.click("#app")
        assert "blijft bewaard" in g.inner_text("#installeer")
        g.evaluate(VRAAG, "accepted")  # komt het venster pas later beschikbaar, dan verschijnt er een knop in de popup
        g.click("#appnu")
        g.wait_for_selector("#installeer", state="hidden")
        assert g.evaluate("gevraagd") == 1
        g.evaluate("dispatchEvent(new Event('appinstalled'))")
        assert not g.is_visible("#app")

        # voortgang: op Apple-toestellen begint de app leeg, dus eerst naar de reservekopie, langs de som voor volwassenen als er een beloning is
        assert "appkopie" not in open_op(b, url, fouten, "iphone").inner_html("#installeer")
        beloning = {**SPEELDE, "rewards": [{"id": "r1", "asset": "", "name": "Speeltuin", "days": 7, "per": 15, "ratio": 1.3, "got": [0, 1]}]}
        for stand in (SPEELDE, beloning):
            g = open_op(b, url, fouten, "iphone", stand=stand)
            voor = g.inner_text("#today")
            g.click("#app")
            g.click("#appkopie")
            if stand is beloning:
                n = [int(x) for x in g.inner_text("#sum").replace("?", "").split() if x.isdigit()]
                g.fill("#gatein", str(n[0] * n[1]))
                g.click("#gateok")
            assert g.evaluate("(r => r.top >= 0 && r.bottom < innerHeight)(document.querySelector('[data-act=export]').getBoundingClientRect())")
            assert not g.is_visible("#app"), "knop hoort alleen op het startscherm"
            g.click("#gear")
            assert g.is_visible("#app") and g.inner_text("#today") == voor
            g.wait_for_timeout(500)
            g.reload()
            g.wait_for_selector("#go:visible")
            assert g.inner_text("#today") == voor, "voortgang verloren"

        # elke taal, ook op een smal scherm, en de knoppen onder de vraag verspringen niet
        for taal, zin, volgende in [("fr-BE", "Sur l’écran d’accueil", "Suivant"), ("en-GB", "Add to Home Screen", "Next")]:
            g = open_op(b, url, fouten, "iphone", taal=taal, breed=320)
            assert g.evaluate("document.documentElement.scrollWidth") <= 320
            g.click("#app")
            assert zin in g.inner_text("#installeer") and g.evaluate("document.querySelector('#installeer').scrollWidth") <= 320
            g.click("#appdicht")
            g = open_op(b, url, fouten, "iphone", taal=taal, breed=360, hoog=700)
            assert g.evaluate("(e => e.scrollWidth <= e.clientWidth && e.scrollHeight <= e.clientHeight + 8)(document.querySelector('#title'))"), "titel afgesneden"
            g.click("#gear")
            knop_vast(g, volgende, False)

        # Chrome zelf: manifest en iconen volstaan
        g = b.new_context().new_page()
        g.goto(url)
        g.wait_for_selector("#go:visible")
        cdp = g.context.new_cdp_session(g)
        mis = [x for x in cdp.send("Page.getInstallabilityErrors")["installabilityErrors"] if x["errorId"] != "in-incognito"]
        assert not mis and not cdp.send("Page.getAppManifest")["errors"], mis
        iconen = g.evaluate("""async () => { const m = await (await fetch('manifest.webmanifest')).json();
            return Promise.all(m.icons.map(async i => { const im = new Image; im.src = i.src; await im.decode(); return [i.sizes, im.naturalWidth + 'x' + im.naturalHeight, i.purpose || 'any'] })) }""")
        assert all(a == c for a, c, _ in iconen) and {("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")} <= {(a, d) for a, _, d in iconen}, iconen
        b.close()
    srv.shutdown()
    assert not fouten, fouten
    print("Installeren als app in orde")


if __name__ == "__main__":
    main()
