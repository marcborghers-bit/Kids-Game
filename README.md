# Kids-Game: De Getallenstraat

Rekenspel in het Nederlands voor kinderen die oefenen met getallen tot 100. Elk juist antwoord toont een willekeurig stukje van een beloningsfoto, verspreid over een instelbaar aantal dagen.

- **Oefeningen:** optellen, aftrekken, tafels, deeltafels, splitsen, getallen leggen, tientallen en eenheden, buurgetallen en buurtientallen.
- **Instellingen:** naam en foto van het kind, beloningen, tafels, getallen en reeksen.
- **Opslag:** alles blijft op het toestel zelf (IndexedDB). Er is geen server en geen account nodig. Een reservekopie bewaren en terugzetten kan via de instellingen.

## Lokaal uitproberen

    python3 -m http.server 8000 --directory public

Open daarna http://localhost:8000.

## Online zetten

Zet de inhoud van `public/` op een webadres met https. Er is geen bouwstap. Open het adres op een iPhone of iPad in Safari en kies "Zet op beginscherm". Vul de naam en foto's pas daarna in, via het icoon.

Verander het webadres later liever niet: de gegevens op elk toestel horen bij dat adres.

## Testen

    pip install playwright pillow && playwright install chromium
    python3 tests/test_spel.py

## Lettertypes

Andika en Baloo 2, onder de licenties in `public/LICENSE-*.txt`.
