# Badkamermeubel met spiegelkast

## Vraag

"Maak een nieuw ontwerp voor een badkamermeubel spiegelkast."

Een hangend wastafelmeubel met twee opbouwkommen en een spiegelkast erboven die de schuine dakkant volgt.
Een hangend meubel met een blad valt buiten de kastenspec, dus de bron is `model.py` (vrij FreeCAD-model) en niet `spec.json`.

## Foto's

- `photos/schets.jpg` en `photos/schets-detail.jpg`: handschets met de maten (aanzicht van de wand, aanzicht van de kniewand, grondplan).
- `photos/wand-frontaal.jpg`, `photos/wand-overzicht.jpg`, `photos/wand-schuin.jpg`: de wand waar het meubel komt.
- `photos/kniewand-velux.jpg`, `photos/kniewand-leidingen.jpg`, `photos/hoek.jpg`: de kniewand onder het dakraam, waar het bad komt.

## Maten

Alle maten in mm.
x loopt langs de wand, vanaf de rand van de deuropening naar de hoek met de kniewand.
Hoogtes zijn gemeten vanaf de chape, de afgewerkte vloer komt daar nog bovenop.

| Maat | Waarde | Status |
|---|---|---|
| Wandlengte, deuropening tot hoek | 2575 | gemeten (schets) |
| Plafondhoogte | 2700 | gemeten (schets) |
| Hoogte kniewand in de hoek | 765 | gemeten (schets) |
| Hoek kniewand - dakvlak | 135,4 graden (helling 45,4 graden) | gemeten (schets) |
| Lichtpunt | x 840, hoogte 1950 | gemeten (schets) |
| Toevoer warm en koud | hoogte 700, 1860 vanaf de hoek (x 715) | gemeten (schets), welke van de twee buizen op 1860 zit is niet duidelijk |
| Afvoer | hoogte 650, 1685 vanaf de hoek (x 890) | gemeten (schets) |
| Bad | 800 breed, tegen de kniewand (x 1775 tot 2575) | opgegeven |
| Schakelaars en stopcontact | hoogte 1100 (hart), x 135 tot 350 | hoogte opgegeven, x geschat uit de foto |
| Breedte kniewand | 2740 | gemeten (schets), niet nodig voor dit meubel |
| Leidingen bad op de kniewand | 1320 vanaf rechts | gemeten (schets), niet nodig voor dit meubel |

Afgeleid: het dakvlak zit op hoogte 765 + (2575 - x) × 1,014.
Dat is 2020 op x 1338 en 1576 boven de badrand (x 1775).

## Wensen

- Onderkast en spiegelkast als set.
- Onderkast van 10 cm naast de deuropening tot tegen het bad: x 100 tot 1775, 1675 breed.
- Twee opbouwkommen, twee lades per kom.
- De spiegelkast volgt de schuine kant.
- Op de schets staat ook een kolomkast (totale breedte max 50) en een douche. Die horen niet bij deze opdracht.

## Aannames in het eerste ontwerp

- Onderkast 500 diep, bovenkant blad op 780, zodat de rand van een kom van ca. 130 hoog op ca. 910 komt.
- Blad in 27 mm massief eik, watervast afgelakt. Korpus en fronten in 18 mm vochtwerende MDF, gelakt. Ladebakken in 15 mm berken multiplex.
- Kommen rond 380, kraan op het blad achter de kom. Te bevestigen met de gekozen kom en kraan.
- De afvoer zit hoog (650), dus beide kommen krijgen een ruimtebesparende sifon. De rechterkom wordt achter de lades door de tussenwand aangesloten.
- Spiegelkast 150 diep, even breed als de onderkast (x 100 tot 1775), onderkant korpus op 1200, bovenkant op 2000, 20 mm vrij van het dakvlak.
- Vier spiegeldeuren zonder grepen: ze steken 20 mm onder de kast uit als greep. De schuine deur scharniert aan de hoge kant.
- Het lichtpunt komt in de spiegelkast uit, boven de ophanglat. Daar is plaats voor een led-driver.

## Beslissingen

- 2026-12-11: omvang, breedte (tot tegen het bad, 10 cm van de deur), twee kommen en een spiegelkast die de schuinte volgt vastgelegd met de klant.
- 2026-12-11: eerste ontwerp gemaakt met bovenstaande aannames, wacht op feedback.
- 2026-12-11: spiegelkast gecentreerd op het meubel: even breed als de onderkast (x 100 tot 1775) in plaats van vanaf x 400.
  De schakelaars zitten op 1100 hoog tussen de kom en de spiegel, dus de kast gaat omhoog: deuren vanaf 1180, korpus vanaf 1200.
  Daardoor vier deuren (drie rechte van 409 en de schuine van 438) en vier vakken.
- 2026-12-11: ontwerp goedgekeurd. Bouwplan rev A gemaakt (`out/plan/index.html` en `out/plan/panels.html`), CNC-bestanden in `out/` (FCStd, STEP en DXF per paneel).
  Het plan is in het Engels, zoals de plannen van de kastenplanner.
