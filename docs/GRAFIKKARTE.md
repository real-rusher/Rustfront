# Zeichnen auf der Grafikkarte

Stand des Umbaus auf dem Zweig `gpu-umbau`. Solange der Schalter **OPENGL (IN
ARBEIT)** in den Einstellungen unter VIDEO aus ist (die Vorgabe), zeichnet
alles wie bisher der Prozessor.

Gewuenscht: "Wie koennen wir denn dafuer sorgen, dass die Hardware wirklich
genutzt wird?" Bis dahin malte das Spiel jedes Pixel auf einem einzigen Kern
des Prozessors; die Grafikkarte tat nichts.

## Fahrplan

| Schritt | Was | Stand |
| --- | --- | --- |
| 1 | Fenster mit OpenGL, Schalter, Rueckfall, Atompilz | fertig |
| 2 | Die Welt: Boden, Mauern, Figuren, Fahrzeuge, Zoom | fertig im Gefecht; Ladebild, Zwischensequenzen und ganze Menueseiten zeichnet der Prozessor |
| 3 | Effekte: Rauch, Feuer, Funken, Licht | laufen ueber die Karte; was noch in Python gerechnet wird, kann nach und nach in Shader |
| 4 | Die Spielwelt in einem eigenen Prozess (zweiter Kern) | offen |
| 5 | Physik, Wegsuche und Sicht in C oder Rust | offen, wird spaeter entschieden |

**Zusammengefuehrt wird erst nach Schritt 4** (so entschieden). Bis dahin
gehen normale Updates weiter nach `multiplayer-test`, und von dort wird
regelmaessig in diesen Zweig gemischt, nie umgekehrt. `VERSION`, die
Versionstabelle im README und die Tabelle in `docs/TESTMODUS.md` bleiben hier
unberuehrt, sonst gaebe es bei jedem Mischen Konflikte: die Nummer kommt erst
beim Zusammenfuehren.

## Wie es geht

* **`gl_flaeche.py`, die Zeichenschicht.** `GLFlaeche` sieht fuer das Spiel aus
  wie eine `pygame.Surface`: `blit`, `fblits`, `fill`, `set_clip`, und
  `pygame.draw.*` nimmt sie als Ziel. Sie malt nichts selbst, sie schreibt auf,
  was wohin soll, und schickt es gesammelt an die Grafikkarte. Darum ist der
  Code des Spiels fast unveraendert, und **dieselbe Zeile laeuft auf beiden
  Wegen**.
* **Der Bogen.** Jedes Bild wird einmal hochgeladen und liegt dann auf einem
  grossen Bogen neben allen anderen. Ist er voll, faengt er neu an
  (`Grafik.bogen_nr` zaehlt mit: wer sich Orte darauf merkt, prueft die Nummer).
* **`gl_pilz.py`, `gl_mauern.py`.** Atompilz und Mauern rechnet die Karte ganz
  selbst: einmal hochgeladen, je Bild nur noch ein paar Zahlen.
* **Zusammensetzen.** Welt (mit Zoom), ausblendendes altes Bild beim
  Ebenenwechsel, Anzeige, Minikarte: `Grafik.zusammensetzen`.
* **Rueckfall.** Kein moderngl, kein OpenGL 3.3, keine echte Grafikkarte, Touch:
  der Prozessor zeichnet alles. Kann die Schicht nur etwas Einzelnes nicht
  (`GLNichtMoeglich`), zeichnet er dieses Bild, und nach `K.OPENGL["nochmal"]`
  Sekunden versucht sie es wieder. F3 zeigt, wer gerade zeichnet, und den Grund.

Einstellungen dazu: `K.OPENGL` in `config.py`.

## Regeln fuer neue Effekte

Wer wie bisher mit `ziel.blit(...)` und `pygame.draw.*` auf `ziel` zeichnet, hat
nichts zu tun. Drei Dinge gehen auf der Karte nicht oder nur mit Ansage:

1. **Nicht vom Ziel lesen.** `ziel.get_at`, `ziel.copy`, `ziel.subsurface` und
   `surfarray` auf dem Ziel gibt es dort nicht. Fuer eine Linie, die sich mit dem Boden
   mischt: `gl_flaeche.strich`. Fuer eine Hilfsflaeche:
   `gl_flaeche.hilfsflaeche(ziel, name, groesse) or eigene_flaeche`.
2. **Gemerkte Flaechen, die jedes Bild neu bemalt werden, anmelden**:
   `gl_flaeche.wechselhaft(ziel, flaeche)` vor dem `blit`. Sonst steht das
   alte Bild da. Eine Flaeche, die man jedes Mal neu anlegt, braucht das nicht.
3. **Grosse Flaechen nicht in Python vergroessern**, sondern
   `gl_flaeche.aufziehen(ziel, bild, rect)`: das macht dort die Karte.

Lohnt sich ein eigener Shader? Erst, wenn ein Effekt hunderte Stuecke je Bild
hat, deren Ort Python einzeln ausrechnet. Vorbild: `gl_pilz.py`. Der Weg fuer
den Prozessor bleibt daneben bestehen.

## Pruefen

```
pip install moderngl
python tests/test_grafikkarte.py                    # rund eine Minute
python tests/test_grafikkarte.py --bilder ORDNER    # legt ab, was abweicht
```

Zeichnet dieselbe Welt auf beiden Wegen und vergleicht: alle Formen, den
Atompilz, drei Spielarten mit Zoom, **jeden Eintrag des Spawners** (Neues ist von
selbst dabei) und einen Bogen, der staendig ueberlaeuft. Gerechnet wird mit dem
Ersatztreiber, eine Grafikkarte braucht es dafuer nicht. Kleine Unterschiede sind
normal: Linien und Vielecke runden am Rand um ein Pixel anders.

## Noch offen

* Auf echten Grafikkarten (NVIDIA, AMD, Intel, Mac) ausprobieren; geprueft ist
  bisher nur der Ersatztreiber.
* Ladebild und Zwischensequenzen (`Gefecht.auf_grafikkarte`).
* Die Fernsicht des Testmodus (`fernsicht.py`, ganze Karte): sie ist fuer den
  Prozessor gebaut und bleibt vorerst dort (`Testmodus.auf_grafikkarte`).
* Die Minikarte malt noch der Prozessor, hoechstens `hoch_takt` mal je Sekunde.
