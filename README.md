# Kids-Game: De Getallenstraat

Rekenspel in het Nederlands, Frans en Engels voor kinderen die oefenen met getallen tot 100. Elk juist antwoord toont een willekeurig stukje van een beloningsfoto, verspreid over een instelbaar aantal dagen.

- **Oefeningen:** optellen, aftrekken, tafels, deeltafels, splitsen, getallen leggen, tientallen en eenheden, buurgetallen en buurtientallen.
- **Instellingen:** naam en foto van het kind, beloningen, tafels, getallen en reeksen.
- **Taal:** volgt het toestel, of een eigen keuze in de instellingen. De vertalingen staan in `public/taal.js`.
- **Verjaardagsknuffels:** ouders kunnen een verjaardag delen. Op die dag vraagt het spel één keer aan iedereen om een virtuele knuffel te sturen.
- **Opslag:** alles blijft op het toestel zelf (IndexedDB), behalve een verjaardag die een ouder zelf deelt. Er is geen account nodig. Een reservekopie bewaren en terugzetten kan via de instellingen.

## Lokaal uitproberen

    python3 -m http.server 8000 --directory public

Open daarna http://localhost:8000.

## Online zetten

Elke wijziging op `main` gaat na een geslaagde test vanzelf online via GitHub Pages (`.github/workflows/online.yml`). Daarvoor moet de repository openbaar zijn en moet bij Settings > Pages de bron op "GitHub Actions" staan. De pagina om te delen is `uitleg.html` (Frans: `uitleg-fr.html`, Engels: `uitleg-en.html`).

Een andere webruimte met https kan ook: zet de inhoud van `public/` daar. Er is geen bouwstap. Open het adres op een iPhone of iPad in Safari en kies "Zet op beginscherm". Vul de naam en foto's pas daarna in, via het icoon.

Verander het webadres later liever niet: de gegevens op elk toestel horen bij dat adres.

## Online dienst voor de verjaardagsknuffels

De map `dienst/` is een Cloudflare Worker met een D1-database in de EU. Ze gaat samen met het spel online vanaf `main`, als deze geheimen bij Settings > Secrets and variables > Actions staan: `CLOUDFLARE_ACCOUNT_ID` en `CLOUDFLARE_API_TOKEN` (rechten: Workers Scripts Edit en D1 Edit). Het adres staat in `public/dienst.js`. Is dat leeg, dan toont het spel niets van verjaardagen.

Een ongepaste naam verwijderen kan in het Cloudflare-dashboard, bij D1 > getallenstraat > Console:

    SELECT id, naam, dag FROM kind ORDER BY gemaakt DESC;
    DELETE FROM kind WHERE id = '...';

## Cijfers bekijken

De dienst telt per dag hoeveel toestellen het spel voor het eerst openen (in de browser en als app) hoeveel speelbeurten er zijn, en op hoeveel verschillende toestellen en in welke taal er gespeeld wordt. Het toestel onthoudt zelf of het al geteld is. Er wordt niets per toestel of kind bewaard. Het overzicht staat op een geheime link. Vraag die één keer op in het Cloudflare-dashboard, bij D1 > getallenstraat > Console, en bewaar ze als bladwijzer:

    SELECT 'https://getallenstraat.getallenstraat.workers.dev/cijfers?code=' || v FROM instelling WHERE k = 'cijfers';

## Testen

    pip install playwright pillow && playwright install chromium
    python3 tests/test_taal.py       # ook Node.js nodig
    python3 tests/test_spel.py
    python3 tests/test_app.py        # installeren als app
    python3 tests/test_knuffels.py   # ook Node.js nodig, start de online dienst lokaal

## Licentie

Het spel valt onder de MIT-licentie, zie `LICENSE`. De lettertypes Andika en Baloo 2 vallen onder hun eigen licenties in `public/LICENSE-*.txt`. De stem van de Kerstman (`public/kerstman.mp3`) is "Ho Ho Ho, Merry Christmas!" van Cloud-10 op Freesound (https://freesound.org/people/Cloud-10/sounds/536245/), CC0.
