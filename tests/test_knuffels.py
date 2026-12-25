"""Test de verjaardagsknuffels: de online dienst (lokaal, met wrangler) en het spel in een browser."""
import base64, datetime, functools, http.server, json, os, pathlib, re, shutil, signal, socket, subprocess, sys, tempfile, threading, time
import urllib.error, urllib.request, zoneinfo
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).parent.parent
WRANGLER = os.environ.get("WRANGLER", "npx --yes wrangler@4.177.0").split()
pushes = []


def poort():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Web(http.server.SimpleHTTPRequestHandler):
    dienst = ""

    def do_GET(self):
        if self.path != "/dienst.js":
            return super().do_GET()
        self.send_response(200)
        self.send_header("Content-Type", "text/javascript")
        self.end_headers()
        self.wfile.write(f"self.DIENST='{self.dienst}';".encode())

    def do_POST(self):  # speelt de meldingendienst van Apple of Google
        pushes.append((self.path, dict(self.headers)))
        fout = b'{"reason":"BadJwtToken"}' if "fout" in self.path else b""
        self.send_response(410 if "weg" in self.path else 403 if fout else 201)
        self.send_header("Content-Length", str(len(fout)))
        self.end_headers()
        self.wfile.write(fout)

    def log_message(self, *a):
        pass


def wacht(f, wat, sec=15):
    eind = time.time() + sec
    while time.time() < eind:
        if f():
            return
        time.sleep(.05)
    raise AssertionError(wat)


def main():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Web, directory=str(ROOT / "public")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url, dp = f"http://127.0.0.1:{srv.server_address[1]}", poort()
    api = Web.dienst = f"http://127.0.0.1:{dp}"
    tmp = tempfile.mkdtemp()
    d = shutil.copytree(ROOT / "dienst", f"{tmp}/dienst", ignore=shutil.ignore_patterns(".wrangler"))
    toml = pathlib.Path(d, "wrangler.toml")
    toml.write_text(toml.read_text().replace("limit = 60", "limit = 10000"))
    omg = {**os.environ, "CI": "1", "WRANGLER_SEND_METRICS": "false", "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
    subprocess.run([*WRANGLER, "d1", "migrations", "apply", "getallenstraat", "--local"], cwd=d, env=omg, check=True, stdout=subprocess.DEVNULL)
    log = open(f"{tmp}/log", "w+")
    dev = subprocess.Popen([*WRANGLER, "dev", "--port", str(dp), "--ip", "127.0.0.1", "--test-scheduled", "--var", f"ORIGINS:{url}", "--var", f"PUSH_TEST:{url}/push/"],
                           cwd=d, env=omg, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        proef(url, api)
    except BaseException:
        log.seek(0)
        print(log.read()[-3000:], file=sys.stderr)
        raise
    finally:
        os.killpg(dev.pid, signal.SIGTERM)
        dev.wait()
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)
    print("Alles in orde")


def proef(url, api):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def vraag(pad, origin=url, **b):
        q = urllib.request.Request(api + pad, json.dumps(b).encode(), {"Origin": origin, "Content-Type": "application/json"})
        try:
            with opener.open(q) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            t = e.read()
            return e.code, json.loads(t) if t else {}

    def leeft():
        try:
            return opener.open(api + "/").status == 200
        except OSError:
            return False

    cron = lambda: opener.open(f"{api}/__scheduled?cron=*+7-8+*+*+*").read()
    wacht(leeft, "de dienst start niet", 60)
    nu = datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Brussels")).date()
    md, morgen = nu.strftime("%m-%d"), (nu + datetime.timedelta(1)).strftime("%m-%d")
    S = lambda n: f"{n:032x}"

    # de dienst aanvaardt alleen het spel zelf en alleen geldige gegevens
    assert vraag("/vandaag", origin="https://elders.example")[0] == 403
    assert vraag("/vandaag")[1]["jarigen"] == []
    for n in ["", "Jan3", "<b>", "http://x.y", "Hitler", "x" * 21, "kut"]:
        assert vraag("/delen", sleutel=S(1), naam=n, dag=md)[0] == 400, n
    for dag in ["02-30", "13-01", "2019-01-01", ""]:
        assert vraag("/delen", sleutel=S(1), naam="Noor", dag=dag)[0] == 400, dag
    assert vraag("/delen", sleutel="kort", naam="Noor", dag=md)[0] == 400
    assert vraag("/melding", sleutel=S(1), endpoint="https://elders.example/x")[0] == 400

    with sync_playwright() as p:
        b = p.chromium.launch()
        fouten = []

        def spel(meld=False):
            c = b.new_context(viewport={"width": 390, "height": 700}, timezone_id="Europe/Brussels")
            if meld:
                c.grant_permissions(["notifications"], origin=url)
            g = c.new_page()
            g.clock.install(time="2026-06-15T09:00:00+02:00")  # geen kerstgroet
            g.on("pageerror", lambda e: fouten.append(str(e)))
            g.goto(url)
            g.wait_for_selector("#go:visible")
            return g

        def deel(g, naam, dag):
            g.click("#gear")
            g.fill("#jnaam", naam)
            g.select_option("#jmaand", str(int(dag[:2])))
            g.select_option("#jdag", str(int(dag[3:])))
            g.click("[data-jarig=deel]")
            assert "akkoord" in g.inner_text("#jnote"), "delen zonder toestemming"
            g.check("#jok")
            g.click("[data-jarig=deel]")
            assert "som" in g.inner_text("#jnote")
            x, y = map(int, re.findall(r"\d+", g.inner_text("label:has(#jsom)")))
            g.fill("#jsom", str(x * y))
            g.click("[data-jarig=deel]")
            g.wait_for_selector("[data-jarig=stop]")

        al_open, wacht_af = spel(), spel()
        al_open.wait_for_timeout(500)
        noor = spel()
        deel(noor, "Noor", md)
        # een spel dat al openstond, krijgt de vraag ook zonder herladen: bij het terugkeren of na enkele minuten
        al_open.clock.fast_forward(61000)
        assert not al_open.is_visible("#feest")
        al_open.evaluate("dispatchEvent(new Event('focus'))")
        al_open.wait_for_selector("#feest:visible")
        wacht_af.clock.fast_forward(301000)
        wacht_af.wait_for_selector("#feest:visible")
        assert vraag("/vandaag")[1]["jarigen"][0].keys() == {"id", "naam"}, "te veel gegevens zichtbaar"
        # wie morgen jarig is, is vandaag niet te zien
        assert vraag("/delen", sleutel=S(2), naam="Lou", dag=morgen)[0] == 200
        assert [x["naam"] for x in vraag("/vandaag")[1]["jarigen"]] == ["Noor"]
        noor.reload()
        noor.wait_for_timeout(700)
        assert not noor.is_visible("#feest"), "de jarige krijgt de vraag over zichzelf"

        # de vraag komt één keer, ook na 'nee'
        nee = spel()
        nee.wait_for_selector("#feest:visible")
        assert "Vandaag is Noor jarig" in nee.inner_text("#feest")
        if len(sys.argv) > 1:
            nee.screenshot(path=f"{sys.argv[1]}/vraag.png")
        nee.click("#feestok")
        nee.wait_for_timeout(700)
        nee.reload()
        nee.wait_for_selector("#go:visible")
        nee.wait_for_timeout(700)
        assert not nee.is_visible("#feest"), "de vraag kwam opnieuw"

        # een knuffel sturen, dubbel telt niet, en de naam gaat alleen mee als die gedeeld wordt
        vriend = spel()
        vriend.click("[data-soort=vos]")
        vriend.wait_for_selector("text=Je knuffel is onderweg")
        if len(sys.argv) > 1:
            vriend.screenshot(path=f"{sys.argv[1]}/verstuurd.png")
        naar = [x["id"] for x in vraag("/vandaag")[1]["jarigen"]]
        for _ in range(2):
            assert vraag("/knuffel", sleutel=S(2), naar=naar, soort="beer")[0] == 200
        assert vraag("/knuffel", sleutel=S(3), naar=naar, soort="<b>")[0] == 400
        noor.reload()
        noor.wait_for_selector("#feest:visible")
        t = noor.inner_text("#feest")
        assert "Gelukkige verjaardag, Noor!" in t and "2 verjaardagsknuffels van Lou en 1 ander kind" in t, t
        if len(sys.argv) > 1:
            noor.screenshot(path=f"{sys.argv[1]}/gekregen.png")
        noor.click("#feestok")
        noor.wait_for_timeout(700)
        noor.reload()
        noor.wait_for_timeout(700)
        assert not noor.is_visible("#feest"), "dezelfde knuffels kwamen opnieuw"

        # meldingen: één per toestel per dag, met een geldige handtekening, en een vervallen adres verdwijnt
        for n, x in [(10, "a"), (11, "weg")]:
            assert vraag("/melding", sleutel=S(n), endpoint=f"{url}/push/{x}")[0] == 200
        cron()
        wacht(lambda: len(pushes) == 2, "geen meldingen")
        cron()
        time.sleep(.5)
        assert sorted(x for x, _ in pushes) == ["/push/a", "/push/weg"], pushes
        kop = pushes[0][1]["Authorization"]
        jwt = json.loads(base64.urlsafe_b64decode(kop.split("t=")[1].split(",")[0].split(".")[1] + "=="))
        assert jwt["aud"] == url and jwt["exp"] > time.time()
        assert vraag("/vandaag", sleutel=S(10))[1]["meld"] and not vraag("/vandaag", sleutel=S(11))[1]["meld"]
        assert vraag("/bericht", sleutel=S(10))[1] == {"knuffel": False, "jarigen": ["Noor"]}

        # een knuffel van voor de meldingen aan stonden, houdt de melding van een latere knuffel niet tegen
        assert vraag("/delen", sleutel=S(20), naam="Sam", dag=md)[0] == 200
        sam = [x["id"] for x in vraag("/vandaag")[1]["jarigen"] if x["naam"] == "Sam"]
        assert vraag("/knuffel", sleutel=S(21), naar=sam, soort="vos")[0] == 200
        assert vraag("/melding", sleutel=S(20), endpoint=f"{url}/push/sam")[0] == 200
        for n in (22, 23):
            assert vraag("/knuffel", sleutel=S(n), naar=sam, soort="vos")[0] == 200
        time.sleep(.7)
        sams = [k for x, k in pushes if x == "/push/sam"]
        assert len(sams) == 1 and sams[0]["Urgency"] == "high", sams
        # proefmelding: het antwoord van de meldingendienst komt terug
        assert vraag("/proef", sleutel=S(20))[1] == {"toestel": True, "status": 201, "reden": ""}
        assert vraag("/proef", sleutel=S(24))[1] == {"toestel": False}
        assert vraag("/melding", sleutel=S(24), endpoint=f"{url}/push/fout")[0] == 200
        assert vraag("/proef", sleutel=S(24))[1] == {"toestel": True, "status": 403, "reden": "BadJwtToken"}
        assert vraag("/stoppen", sleutel=S(20))[0] == 200

        # meldingen aanzetten in het spel (de browser hier kan zich niet echt aanmelden) en tonen in de service worker
        m = spel(meld=True)
        m.click("#feestok")
        m.evaluate(f"""() => {{ PushManager.prototype.subscribe = async o => {{ window.sleutel = o.applicationServerKey.length; return {{ endpoint: '{url}/push/m' }} }} }}""")
        m.click("#gear")
        m.click("[data-jarig=aan]")
        m.wait_for_selector("[data-jarig=uit]")
        assert m.evaluate("sleutel") == 65
        m.click("[data-jarig=proef]")
        m.wait_for_selector("text=De proefmelding is verstuurd")
        assert pushes[-1][0] == "/push/m"
        if len(sys.argv) > 1:
            m.locator("#jarig").screenshot(path=f"{sys.argv[1]}/instellingen.png")
        cdp, reg = m.context.new_cdp_session(m), []
        cdp.on("ServiceWorker.workerRegistrationUpdated", lambda e: reg.extend(e["registrations"]))
        cdp.send("ServiceWorker.enable")
        m.wait_for_timeout(300)
        cdp.send("ServiceWorker.deliverPushMessage", {"origin": url, "registrationId": reg[0]["registrationId"], "data": ""})
        m.wait_for_function("navigator.serviceWorker.ready.then(r => r.getNotifications()).then(n => n[0]?.body.includes('Noor is vandaag jarig'))")
        m.click("[data-jarig=uit]")
        m.wait_for_selector("[data-jarig=aan]")

        # stoppen wist alles, ook bij wie de naam al kreeg
        noor.click("#gear")
        noor.click("[data-jarig=stop]")
        noor.wait_for_selector("[data-jarig=deel]")
        assert vraag("/vandaag")[1]["jarigen"] == []

        # zonder dienst speelt het spel gewoon verder
        Web.dienst = "http://127.0.0.1:9"
        g = spel()
        g.wait_for_timeout(300)
        assert g.is_visible("#go") and not g.is_visible("#feest")
        assert not fouten, fouten
        b.close()


if __name__ == "__main__":
    main()
