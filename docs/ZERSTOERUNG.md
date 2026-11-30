# Zerstörbare Karte (seit 0.34.170)

Was auf der Karte kaputt geht, womit, und was danach passiert. Code:
`dustfront/zerstoerung.py`, Werte: `K.ZERSTOERUNG` und `K.WIDERSTAND` in
`dustfront/config.py`.

## Grundsatz

Gewünscht: *„etwas geht entweder gar nicht kaputt oder sofort“*. Es gibt
(noch) kein Lebens-System für Kacheln (siehe unten, „Für später“).

* Was kaputt geht, **verschwindet als Kachel**: es bleibt Boden, kein Stumpf,
  keine Ruine.
* Seine **Trümmer** (seit 0.34.171) sind Stücke aus dem Bild der Kachel selbst –
  Ziegel, Bretter, Blech, Sackleinen, Laub oder Kaktusfleisch, in jedem
  Kartensatz das, was man vorher sah. Sie fallen und fliegen ein kurzes Stück
  in die Richtung der Kraft (Fahrtrichtung, Flugrichtung, von der Explosion
  weg); viele fallen fast senkrecht, mehr Kraft heißt etwas weiter – C4 wirft
  höchstens gut vier Kacheln weit (`K.ZERSTOERUNG["truemmer"]`). Gelandet
  **bleiben sie liegen** (in den Boden gemalt), und wo die Kachel stand,
  liegt ein Häufchen (`reste`, bei der Mauer am meisten).
* **Mauersplitter schaden ein wenig und stoßen**, alle anderen stoßen nur
  (die Wirkung ist unsichtbar und reicht `splitter.weite`).
* Jedes Material hat seinen Klang (`holz_bruch`, `mauer_bruch`,
  `metall_bruch`, `sand_bruch`).

## Was womit kaputt geht

| Kachel (Widerstand) | Fahrzeuge | Explosionen | Sonst |
|---|---|---|---|
| Baum / Kaktus (1) | schwere Fahrzeuge fahren ihn um: Panzer, Jagdpanzer und Mechs schon im Anlauf, Panzerwagen, Trosswagen, Funk-, Spulen-, Flakwagen und Werfer ab ihrem Mindesttempo (`baum_ab`). Buggy, Krad, Tragschrauber nie. | jede Explosion in der Nähe | Jagdkanone schlägt durch (ohne ihn zu fällen) |
| Holzkiste (2) | Panzer und Mechs zermalmen sie | kleine Explosionen (Granate, Granatwerfer, die Salve des SCHREITERS …) | **brennt**, wenn Feuer eine Weile an ihr bleibt (Flammenwerfer, Brandfläche): das Holz verkohlt in vier Stufen und glüht in den Fugen, Flammen schlagen oben aus dem Deckel, Glut fliegt, Rauch steigt (seit 0.34.171); nach dem Abbrennen ist sie weg. MG-Feuer: nur Splitter |
| Fass / Metallkiste (2) | – | erst größere: Rakete (Einwegwerfer, Raketenbündel), Kanone, C4, Bombe, Werfer, explodierendes Fahrzeug | Kugeln **prallen manchmal ab** (nur Streifschüsse, flacher als 35°, davon 35 %, mit Metallklang; danach fliegen sie höchstens noch 110 px). Wer das Fass mitten trifft, bleibt stecken |
| Sandsack (3) | hält jeden Wagen auf (geschoben wird seit 0.34.171 nicht mehr) | Explosionen (die Granate nur sehr nah) | – |
| Mauer (4) | – | nur schwere Sprengung: Kanone (1–2 Steine), Bombe, Werfer (viel), **C4 an der Mauer: großes Loch zum Breachen** | MG/Gewehr: nur Splitter und Staub („als grübe man sich hinein“) |
| Fels, Beton (5) | – | nie | – |
| Brocken/Trümmer, Wrack | – | nie | – |

## Bots

Fällt etwas weg, werden Wegenetz und Fahrwegenetz **an der Stelle**
nachgeführt (`wege.Wegenetz.kacheln_geaendert`) – ein vollständiger Neubau
dauert 100 bis 600 ms und wäre ein Ruckler. Gebiete, die ein Loch verbindet,
werden eins; gemerkte Abstandsfelder werden beim nächsten Fragen neu
gerechnet. Ein Bot hinter einer Mauer nimmt so sofort das neue Loch
(`tests/test_verhalten.py`, `durchs_loch`: der Weg fällt von 31 auf 8
Schritte).

Noch nicht: Fahrer planen Bäume nicht als Durchfahrt ein (sie fahren außen
herum wie bisher, fällen aber, was im Weg steht).

## Netz

Nur wer die Welt rechnet, zerstört (`Welt.zerstoerung_an`). Jede Änderung
steht in `Welt.kachel_log`; der Gastgeber schickt mit jeder Weltmeldung, was
dazukam (`kz`: Runde, Zahl, neue Einträge). Wer zurückliegt (später
beigetreten, ein Paket verpasst), holt die ganze Liste (`kacheln_bitte` →
`kacheln`). Eine neue Runde setzt alles zurück, bei Gastgeber und Gast.
Die Trümmer rechnet jeder selbst aus der Explosionsart `bruch` (Material,
Kraft, Richtung; das Bild aus dem Kartensatz). Eine brennende Holzkiste ist
eine Brandfläche genau auf ihrer Mitte – daran erkennt sie auch der Gast.

## Testmodus

OBJEKTE → ZERSTÖRBAR: BAUMREIHE / HOLZKISTEN / FÄSSER / SANDSÄCKE / MAUER
(fünf Kacheln untereinander). Im Testmenü: KARTE HEILEN, HOLZKISTEN IM BILD
ANZÜNDEN. Video: `python werkzeug_aufnahme.py einschlaege_mauer` (alle
Einschläge auf eine Mauer nebeneinander).

## Für später: ein Lebens-System

Noch nicht gebaut, auf Wunsch nur notiert. So könnte es aussehen:

* Jede zerstörbare Kachel bekommt Leben je Material (Baum 40, Holzkiste 60,
  Fass 120, Sandsack 150, Mauer 400), gespeichert nur für angeschlagene
  Kacheln (ein Wörterbuch wie `Welt.brennt`).
* Treffer ziehen ab, gewichtet nach Schadensart (`K.PANZERUNG`-ähnlich: Kugel
  wenig, Panzerbrechend und Spreng viel).
* Ab halbem Leben sieht man es (ein Riss-Dekal, ein schiefer Baum); bei 0
  bricht sie wie heute.
* Netz: das Leben bleibt beim Gastgeber, der Gast bekommt nur das Bild
  („angeschlagen“) und den Bruch.
