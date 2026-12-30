"""Speelt het spel in een browser: antwoorden, bewaren, zonder internet, reservekopie, vaste knoppen, kerstgroet, nieuwjaar, nieuwtje en talen."""
import functools, http.server, json, pathlib, re, tempfile, threading
from PIL import Image
from playwright.sync_api import sync_playwright

PUB = pathlib.Path(__file__).parent.parent / "public"
MODES = ["plus", "min", "maal", "deel", "split", "leg", "te", "buur", "tien"]


class Stil(http.server.SimpleHTTPRequestHandler):
    nieuw = False
    dienst = ""  # deze test speelt zonder de online dienst, zie test_knuffels.py

    def do_GET(self):
        if self.nieuw and self.path in ("/", "/sw.js"):
            html = self.path == "/"
            tekst = b"<!DOCTYPE html><title>Nieuwe versie</title>" if html else (PUB / "sw.js").read_bytes() + b"// nieuw"
            self.send_response(200)
            self.send_header("Content-Type", "text/html" if html else "text/javascript")
            self.send_header("Content-Length", str(len(tekst)))
            self.end_headers()
            self.wfile.write(tekst)
        elif self.path == "/dienst.js":
            self.send_response(200)
            self.send_header("Content-Type", "text/javascript")
            self.end_headers()
            self.wfile.write(f"self.DIENST='{self.dienst}';".encode())
        else:
            super().do_GET()

    def log_message(self, *a):
        pass

    def end_headers(self):  # zoals GitHub Pages: de browser mag alles 10 minuten bewaren
        self.send_header("Cache-Control", "max-age=600")
        super().end_headers()


def server(port=0):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Stil, directory=str(PUB)))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def open_spel(browser, url, fouten, dag="2026-06-15", taal="nl-BE", zone="Europe/Brussels", stand=None, breed=390):
    g = browser.new_context(viewport={"width": breed, "height": 700}, accept_downloads=True, locale=taal, timezone_id=zone).new_page()
    if stand:
        g.add_init_script(f"localStorage.getItem('getallenstraat2') || localStorage.setItem('getallenstraat2', {json.dumps(stand)!r})")
    # vaste dag, zodat de test ook op 25 december hetzelfde doet
    g.clock.install(time=f"{dag}T09:00:00+01:00")
    g.on("pageerror", lambda e: fouten.append(str(e)))
    g.on("request", lambda r: None if r.url.startswith((url, "data:", "blob:")) else fouten.append("extern: " + r.url))
    g.goto(url)
    g.wait_for_selector("#go:visible")
    return g


def poort(g):
    a, c = map(int, re.findall(r"\d+", g.inner_text("#sum")))
    g.fill("#gatein", str(a * c))
    g.click("#gateok")


def knop_vast(g, volgende, poortje=True):
    """Start in de instellingen: speel elke oefening fout tot het antwoord verschijnt. De knop mag nooit verspringen."""
    plaatsen = set()
    for m in MODES:
        g.check(f"[data-c=modes][value={m}]")
        for x in MODES:
            if x != m:
                g.uncheck(f"[data-c=modes][value={x}]")
        g.click("[data-act=play]")
        for _ in range(4):
            if g.is_visible("#pad"):
                for k in ["del", "del", "del", "0", "0"]:
                    g.click(f'[data-k="{k}"]')
            plaatsen.add(round(g.evaluate("document.querySelector('#go').getBoundingClientRect().top")))
            if g.inner_text("#go") == volgende:
                break
            g.click("#go")
        g.click("#gear")
        if poortje:
            poort(g)
    assert len(plaatsen) == 1, plaatsen


def talen(b, url, fouten):
    """Het spel volgt de taal van het toestel, wie al speelde houdt Nederlands, en de keuze in de instellingen wint."""
    for taal, zone, gear in [("fr-FR", "Europe/Brussels", "Réglages"), ("en-US", "Europe/Brussels", "Settings"), ("nl-NL", "Europe/Paris", "Instellingen"),
                             ("tr-TR", "Europe/Brussels", "Instellingen"), ("tr-TR", "Europe/Istanbul", "Settings")]:
        assert open_spel(b, url, fouten, taal=taal, zone=zone).inner_text("#gear") == gear, (taal, zone)
    oud = {"t": 1, "set": {"modes": ["leg"], "sum": 20}, "rewards": [], "kid": {"name": "", "asset": ""}}
    assert open_spel(b, url, fouten, taal="fr-BE", stand=oud).inner_text("#gear") == "Instellingen"
    for taal, volgende, lang in [("fr-BE", "Suivant", "fr-BE"), ("en-GB", "Next", "en-GB")]:
        g = open_spel(b, url, fouten, taal=taal, breed=360)
        g.click("#gear")
        knop_vast(g, volgende, False)
        assert g.evaluate("document.documentElement.lang") == lang
        assert g.evaluate("document.documentElement.scrollWidth") <= 360
        g.select_option("#taal", "nl")
        assert g.inner_text("#gear") == "Naar het spel" and "Wie speelt er?" in g.inner_text("#set")
        g.wait_for_timeout(500)
        g.reload()
        g.wait_for_selector("#go:visible")
        assert g.inner_text("#gear") == "Instellingen", "taalkeuze niet bewaard"
        g.click("#gear")
        assert g.input_value("#taal") == "nl"


def main():
    srv, fouten = server(), []
    port = srv.server_address[1]
    url = f"http://127.0.0.1:{port}/"
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        foto, kopie = f"{tmp}/foto.jpg", f"{tmp}/kopie.json"
        Image.new("RGB", (800, 600), "#4aa3d8").save(foto)
        b = p.chromium.launch()
        g = open_spel(b, url, fouten)
        g.click("#gear")
        g.set_input_files("#kidphoto", foto)
        g.wait_for_selector("[data-act=kiddel]")
        g.fill("#kidname", "Test")
        g.set_input_files("#photo", foto)
        g.wait_for_selector(".card")
        g.fill("[data-f=name]", "Speeltuin")

        # de knop blijft op dezelfde plaats, bij elke oefening en na elke fout
        knop_vast(g, "Volgende")

        g.check("[data-c=modes][value=plus]")
        g.uncheck("[data-c=modes][value=tien]")
        g.click("[data-act=play]")
        voor = int(re.search(r"nog (\d+)", g.inner_text("#today"))[1])
        juist = 0
        while juist < 4:
            n = re.findall(r"\d+", g.inner_text("#stage"))
            if "Tel op" in g.inner_text("#ask"):
                for x in str(int(n[0]) + int(n[1])):
                    g.click(f'[data-k="{x}"]')
                g.click("#go")
                assert g.get_attribute("#say", "class") == "ok"
                juist += 1
            g.click("#go")
        stand = g.inner_text("#today")
        assert int(re.search(r"nog (\d+)", stand)[1]) == voor - 4, stand

        g.wait_for_timeout(800)
        g.reload()
        g.wait_for_selector("#go:visible")
        assert g.inner_text("#today") == stand and "Test" in g.inner_text("#title")

        srv.shutdown()
        srv.server_close()
        g.reload()
        g.wait_for_selector("#go:visible")
        assert g.inner_text("#today") == stand, "werkt niet zonder internet"
        assert g.evaluate("fetch('kerstman.mp3').then(r => r.blob()).then(b => b.size)") > 10000, "stem ontbreekt zonder internet"
        assert g.evaluate("fetch('fluister.mp3').then(r => r.blob()).then(b => b.size)") > 10000, "fluisterstem ontbreekt zonder internet"
        srv = server(port)

        g.click("#gear")
        poort(g)
        with g.expect_download() as d:
            g.click("[data-act=export]")
        d.value.save_as(kopie)
        k = open_spel(b, url, fouten)
        k.click("#gear")
        k.set_input_files("#import", foto)
        k.wait_for_function("document.querySelector('#bknote').textContent.includes('kon niet')")
        k.set_input_files("#import", kopie)
        k.wait_for_selector(".card")
        assert k.input_value("#kidname") == "Test" and k.input_value("[data-f=name]") == "Speeltuin"

        # de Kerstman komt alleen op 25 december, bij elke start, de eerste tik geeft geluid, de tweede sluit, anders verdwijnt hij vanzelf
        for dag in ["2026-12-24", "2026-12-26", "2026-11-25"]:
            assert not open_spel(b, url, fouten, dag).is_visible("#xmas"), dag
        x = open_spel(b, url, fouten, "2027-12-25")
        assert "Vrolijk kerstfeest!" in x.inner_text("#xmas")
        vraag = x.inner_text("#stage")
        x.evaluate("""() => { window.stem = []; window.bel = 0;
            const p = HTMLMediaElement.prototype.play;
            HTMLMediaElement.prototype.play = function () { stem.push(this); return p.apply(this) };
            const s = AudioBufferSourceNode.prototype.start;
            AudioBufferSourceNode.prototype.start = function (...a) { bel++; return s.apply(this, a) } }""")
        x.click("#xmas button")
        x.wait_for_function("stem.length === 1 && stem[0].currentTime > .3 && stem[0].duration > 3")
        assert x.evaluate("bel") > 10
        assert x.is_visible("#xmas") and not x.is_visible("#xmas button")
        x.click("#xmas")
        x.wait_for_selector("#xmas", state="hidden")
        assert x.inner_text("#stage") == vraag and x.evaluate("stem[0].paused")
        x.reload()
        x.wait_for_selector("#xmas:visible")
        x.wait_for_selector("#xmas", state="hidden", timeout=12000)
        x.click("#gear")
        assert x.is_visible("#set")

        # op 1 januari is er vuurwerk, met dezelfde tikken, ook als de app sinds Kerstmis openstond
        for dag in ["2026-12-31", "2027-01-02", "2027-02-01"]:
            assert not open_spel(b, url, fouten, dag).is_visible("#xmas"), dag
        beeld = "(() => { const c = document.querySelector('#xmas canvas'); return c.getContext('2d').getImageData(0, 0, c.width, c.height).data.some(Boolean) })()"
        for taal, wens in [("nl-BE", "Gelukkig nieuwjaar!"), ("fr-BE", "Bonne année !"), ("en-GB", "Happy New Year!")]:
            x = open_spel(b, url, fouten, "2027-01-01", taal=taal)
            assert wens in x.inner_text("#xmas").replace("\u00a0", " ").replace("\u202f", " ") and "2027" in x.inner_text("#xmas")
        x.wait_for_function(beeld)
        vraag = x.inner_text("#stage")
        x.evaluate("""() => { window.bel = 0; const s = AudioBufferSourceNode.prototype.start;
            AudioBufferSourceNode.prototype.start = function (...a) { bel++; return s.apply(this, a) } }""")
        x.click("#xmas button")
        assert x.evaluate("bel") > 10 and x.is_visible("#xmas") and not x.is_visible("#xmas button")
        x.click("#xmas")
        x.wait_for_selector("#xmas", state="hidden")
        assert x.inner_text("#stage") == vraag
        x.reload()
        x.wait_for_selector("#xmas:visible")
        x.wait_for_selector("#xmas", state="hidden", timeout=14000)
        x = open_spel(b, url, fouten, "2026-12-25")
        x.click("#xmas button")
        x.click("#xmas")
        x.wait_for_selector("#xmas", state="hidden")
        x.clock.set_system_time("2027-01-01T09:00:00+01:00")
        x.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        x.wait_for_selector("#xmas.nj:visible")

        # het nieuwtje komt vanaf 26 december één keer per toestel, en alleen als er een dienst is
        assert not open_spel(b, url, fouten, "2026-12-26").is_visible("#nieuws"), "nieuwtje zonder dienst"
        Stil.dienst = url + "dienst"  # een dienst die niet antwoordt
        for dag in ["2026-12-24", "2026-12-25", "2027-02-01"]:
            assert not open_spel(b, url, fouten, dag).is_visible("#nieuws"), dag
        x = open_spel(b, url, fouten, "2026-12-26")
        assert "Psst" in x.inner_text("#nieuws")
        n = open_spel(b, url, fouten, "2027-01-01")
        assert n.is_visible("#xmas") and not n.is_visible("#nieuws"), "vos en vuurwerk tegelijk"
        x.evaluate("""() => { window.stem = []; const p = HTMLMediaElement.prototype.play;
            HTMLMediaElement.prototype.play = function () { stem.push(this); return p.apply(this) } }""")
        x.click("#nieuws button")
        x.wait_for_function("stem.length === 1 && stem[0].currentTime > .3")
        duur = x.evaluate("stem[0].duration")
        assert duur > 10 and not x.is_visible("#nieuws button")
        x.clock.run_for(round(duur * 1000))
        assert "Vraag mama of papa" in x.inner_text("#nieuws")
        # nog niet weggetikt: het komt terug bij de volgende start
        x.wait_for_timeout(500)
        x.reload()
        x.click("#nieuws button")
        x.clock.run_for(round(duur * 1000))
        x.click("#nieuws .main")
        x.wait_for_selector("#nieuws", state="hidden")
        assert x.is_visible("#stage")
        x.wait_for_timeout(500)
        x.reload()
        x.wait_for_selector("#go:visible")
        assert not x.is_visible("#nieuws"), "het nieuwtje kwam opnieuw"
        # de ouder krijgt één keer een popup, daarna enkel het gele vak
        x.click("#gear")
        assert "Verjaardagsknuffels" in x.inner_text("#wat") and not x.is_visible("#naarjarig")
        x.click("#watok")
        assert not x.is_visible("#wat") and x.evaluate("document.querySelector('#jarig').getBoundingClientRect().top") < 700
        x.click("#gear")
        x.click("#gear")
        assert not x.is_visible("#wat")
        x.click("#naarjarig")
        Stil.dienst = ""

        talen(b, url, fouten)

        # een nieuwe versie is er meteen bij de volgende start, en ook als de app openstond op de achtergrond
        def geinstalleerd():
            n = open_spel(b, url, fouten)
            n.evaluate("navigator.serviceWorker.ready.then(() => new Promise(r => { const k = () => navigator.serviceWorker.controller ? r() : setTimeout(k, 50); k() }))")
            n.goto(url)
            n.wait_for_selector("#go:visible")
            return n

        start, open_app, bezig = geinstalleerd(), geinstalleerd(), geinstalleerd()
        bezig.evaluate("""() => { const b = document.querySelector('#pad [data-k="5"]'); b.click();
            document.querySelector('[data-add="0,1"]')?.click() }""")
        Stil.nieuw = True
        start.goto("about:blank")
        start.goto(url)
        assert start.title() == "Nieuwe versie", "oude versie bleef hangen"
        for x in (open_app, bezig):
            x.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        open_app.wait_for_function("document.title === 'Nieuwe versie'")
        bezig.wait_for_timeout(1500)
        assert bezig.title() == "De Getallenstraat", "herladen midden in een antwoord"
        Stil.nieuw = False
        b.close()
    srv.shutdown()
    assert not fouten, fouten
    print("Alles in orde")


if __name__ == "__main__":
    main()
