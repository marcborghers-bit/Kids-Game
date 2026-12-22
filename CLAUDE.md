# De Getallenstraat

Rekenspel voor kinderen, in het Nederlands (nl-BE). Gewone HTML, CSS en JavaScript, zonder bouwstap of bibliotheken.

- `public/index.html`: het hele spel. `p` is wat bewaard blijft (instellingen, beloningen, voortgang), `s` is de huidige vraag.
- `public/sw.js`: werkt zonder internet. Verhoog het nummer in `C` bij elke nieuwe versie en vul `F` aan bij nieuwe bestanden.
- `public/uitleg.html`: uitleg voor ouders, de pagina die gedeeld wordt. Pas ze aan als opslag, privacy of installatie verandert.
- `.github/workflows/online.yml`: test en zet `main` online. Wat op `main` komt, krijgen alle gezinnen.
- `tests/test_spel.py`: draai deze test na elke wijziging.

## Afspraken

- Gegevens blijven op het toestel. Voeg geen server, tracking of externe bestanden toe.
- Zet nooit namen, foto's of reservekopieën van kinderen in deze repository.
- Bestaande gegevens op toestellen moeten blijven laden: behoud de IndexedDB-naam `getallenstraat`, de sleutel `stand` en de veldnamen in `p`, of zet ze om in `adopt()`.
- Controleer teruggezette reservekopieën in `restore()`, ook voor nieuwe velden.
- Op een telefoon mogen de knoppen niet verspringen tussen vragen of bij hints. Hints verschijnen over de foto.
- Nieuwe oefening: vul `M`, `pool`, `name`, `answers`, `draw`, `tip`, `help` en de tekst bij een juist antwoord in `check` aan.
