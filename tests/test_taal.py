"""Controleert zonder browser of elke tekst in het spel een Franse en Engelse vertaling heeft in public/taal.js."""
import pathlib, re, subprocess, json

PUB = pathlib.Path(__file__).parent.parent / "public"


def sjablonen(t):
    """Alle teksten in L`...` en N`...`, ook geneste, met {0}, {1}… op de plaats van de waarden."""
    uit = []

    def lees(i):  # i staat net na het openende accent
        tekst, n = "", 0
        while t[i] != "`":
            if t.startswith("${", i):
                i, tekst, n = code(i + 2), tekst + "{%d}" % n, n + 1
            else:
                if t[i] == "\\":
                    i += 1
                tekst, i = tekst + t[i], i + 1
        return i + 1, tekst

    def code(i):  # tot de accolade die de waarde sluit
        diep = 0
        while True:
            c = t[i]
            if c == "}" and not diep:
                return i + 1
            diep += (c == "{") - (c == "}")
            if c == "`":
                merk = re.search(r"(?<!\w)[LN]$", t[max(0, i - 2):i])
                plek = len(uit)
                i, tekst = lees(i + 1)
                if merk:
                    uit.insert(plek, tekst)
            elif c in "'\"":
                i += 1
                while t[i] != c:
                    i += 1 + (t[i] == "\\")
                i += 1
            else:
                i += 1

    for m in re.finditer(r"(?<!\w)[LN]`", t):
        uit.append(lees(m.end())[1])
    return uit


def teksten():
    spel, uit = (PUB / "index.html").read_text(), []
    uit += re.findall(r"<\w+[^>]* data-t[ >][^<]*", spel) and [x for x in re.findall(r"<\w+[^>]*? data-t(?: [^>]*)?>([^<]+)", spel)]
    uit += re.findall(r'data-l aria-label="([^"]+)"', spel)
    uit += sjablonen(spel) + sjablonen((PUB / "sw.js").read_text())
    return list(dict.fromkeys(x for x in uit if x not in ("tekst",)))


def main():
    js = "global.self=global;require(process.argv[1]);console.log(JSON.stringify([TEKST,...['nl','fr','en'].map(k=>Array.from({length:99},(_,i)=>TELWOORD[k].woord(i+1)))]))"
    rijen, *woorden = json.loads(subprocess.run(["node", "-e", js, str(PUB / "taal.js")], capture_output=True, text=True, check=True).stdout)
    nodig, er = teksten(), [r[0] for r in rijen]
    assert len(er) == len(set(er)), "dubbel: " + str([x for x in er if er.count(x) > 1])
    assert not set(nodig) - set(er), "zonder vertaling: " + "\n".join(x for x in nodig if x not in er)
    assert not set(er) - set(nodig), "niet meer gebruikt: " + "\n".join(x for x in er if x not in nodig)
    for r in rijen:
        assert len(r) == 3 and all(r), r
        for v in r[1:]:
            for merk in (r"\{\d\}", r"</?b[^>]*>"):
                assert sorted(re.findall(merk, v)) == sorted(re.findall(merk, r[0])), r
    for w, proef in zip(woorden, [{21: "eenentwintig", 72: "tweeënzeventig"}, {21: "vingt-et-un", 71: "septante-et-un", 80: "quatre-vingts", 81: "quatre-vingt-un", 99: "nonante-neuf"}, {12: "twelve", 40: "forty", 85: "eighty-five"}]):
        assert len(set(w)) == 99 and all(w[n - 1] == x for n, x in proef.items()), w
    print("Alle vertalingen in orde")


if __name__ == "__main__":
    main()
