# De Getallenstraat

Rekenspel voor kinderen, in het Nederlands (nl-BE), Belgisch Frans en Engels. Gewone HTML, CSS en JavaScript, zonder bouwstap of bibliotheken.

- `public/index.html`: het hele spel. `p` is wat bewaard blijft (instellingen, beloningen, voortgang), `s` is de huidige vraag.
- `public/sw.js`: werkt zonder internet. Verhoog het nummer in `C` bij elke nieuwe versie en vul `F` aan bij nieuwe bestanden.
- `public/taal.js`: vertalingen, telwoorden en taalkeuze, gedeeld door het spel en `sw.js`.
- `public/uitleg.html`, `uitleg-fr.html` en `uitleg-en.html`: uitleg voor ouders, de pagina die gedeeld wordt. Pas ze alle drie aan als opslag, privacy of installatie verandert.
- `.github/workflows/online.yml`: test en zet `main` online. Wat op `main` komt, krijgen alle gezinnen.
- `public/dienst.js`: adres van de online dienst, gedeeld door het spel en `sw.js`.
- `dienst/`: online dienst voor de verjaardagsknuffels en de dagtellers (Cloudflare Worker en D1). Overzicht van de tellers: `/cijfers`, met een geheime code. Wijzig de database alleen met een nieuw bestand in `dienst/migrations/`.
- `tests/test_taal.py`, `tests/test_spel.py`, `tests/test_knuffels.py` en `tests/test_app.py`: draai deze tests na elke wijziging.

## Afspraken

- Gegevens blijven op het toestel. Voeg geen tracking of externe bestanden toe. De enige uitzondering is `dienst/`: enkel voornaam, dag en maand van de verjaardag, en enkel na toestemming van een ouder, en anonieme totalen per dag, maand en taal (`/tel`) zonder iets dat naar een toestel of kind verwijst. Bewaar daar niets extra zonder `uitleg.html` en de tekst bij de toestemming aan te passen.
- Zet nooit namen, foto's of reservekopieën van kinderen in deze repository.
- Bestaande gegevens op toestellen moeten blijven laden: behoud de IndexedDB-naam `getallenstraat`, de sleutel `stand` en de veldnamen in `p`, of zet ze om in `adopt()`.
- Controleer teruggezette reservekopieën in `restore()`, ook voor nieuwe velden.
- Op een telefoon mogen de knoppen niet verspringen tussen vragen of bij hints. Hints verschijnen over de foto.
- Teksten: schrijf het Nederlands in de code als L`...` (of N`...` in een vaste lijst, en L() bij het tonen) en zet Frans en Engels ernaast in `TEKST` in `taal.js`. Marc leest vertalingen na voor ze online gaan.
- Wat bewaard wordt in `p`, blijft in elke taal gelijk: vertaal pas bij het tonen.
- Nieuwe oefening: vul `M`, `pool`, `name`, `answers`, `draw`, `tip`, `help` en de tekst bij een juist antwoord in `check` aan.
