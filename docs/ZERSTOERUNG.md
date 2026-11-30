# Zerstörbare Karte (seit 0.34.170)

Was auf der Karte kaputt geht, womit, und was danach passiert. Code:
`dustfront/zerstoerung.py`, Werte: `K.ZERSTOERUNG` und `K.WIDERSTAND` in
`dustfront/config.py`.

## Grundsatz

Gewünscht: *„etwas geht entweder gar nicht kaputt oder sofort“*. Es gibt
(noch) kein Lebens-System für Kacheln (siehe unten, „Für später“).

* Was kaputt geht, **verschwindet ganz**: es bleibt Boden, kein Stumpf, kein
  Schutt, keine Ruine.
* Dafür fliegen **Splitter in einem Kegel** in die Richtung der Kraft: in
  Fahrtrichtung des Fahrzeugs, in Flugrichtung der Granate/Rakete oder von der
  Explosion weg. Mehr Kraft (schnellere Fahrt, stärkere Sprengung) heißt:
  engerer Kegel, weiter, schneller, mehr Splitter.
* **Mauersplitter schaden ein wenig und stoßen**, alle anderen Splitter
  stoßen nur.
* Jedes Material hat seinen Klang (`holz_bruch`, `mauer_bruch`,
  `metall_bruch`, `sand_bruch`).

## Was womit kaputt geht

| Kachel (Widerstand) | Fahrzeuge | Explosionen | Sonst |
|---|---|---|---|
| Baum / Kaktus (1) | schwere Fahrzeuge fahren ihn um: Panzer, Jagdpanzer und Mechs schon im Anlauf, Panzerwagen, Trosswagen, Funk-, Spulen-, Flakwagen und Werfer ab ihrem Mindesttempo (`baum_ab`). Buggy, Krad, Tragschrauber nie. | jede Explosion in der Nähe | Jagdkanone schlägt durch (ohne ihn zu fällen) |
| Holzkiste (2) | Panzer und Mechs zermalmen sie | kleine Explosionen (Granate, Granatwerfer, die Salve des SCHREITERS …) | **brennt**, wenn Feuer eine Weile an ihr bleibt (Flammenwerfer, Brandfläche), und ist nach dem Abbrennen weg. MG-Feuer: nur Splitter |
| Fass / Metallkiste (2) | – | erst größere: Rakete (Einwegwerfer, Raketenbündel), Kanone, C4, Bombe, Werfer, explodierendes Fahrzeug | Kugeln **prallen manchmal ab** (nur Streifschüsse, flacher als 35°, davon 35 %, mit Metallklang; danach fliegen sie höchstens noch 110 px). Wer das Fass mitten trifft, bleibt stecken |
| Sandsack (3) | Panzer und Mechs **schieben** ihn (bis zu 4 hintereinander) | Explosionen (die Granate nur sehr nah) | – |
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
Den Splitterkegel sieht der Gast über die Explosionsart `bruch`.

## Testmodus

OBJEKTE → ZERSTÖRBAR: BAUMREIHE / HOLZKISTEN / FÄSSER / SANDSÄCKE / MAUER
(fünf Kacheln untereinander). Im Testmenü: KARTE HEILEN.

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
