# DUSTFRONT - Zwischensequenzen (seit 0.34.225)

75 kurze Szenen, alle mit den Figuren, Fahrzeugen und Karten des Spiels
gespielt, keine davon ist ein Video. Sie erzaehlen keine Geschichte (der
Storymodus kommt spaeter und ist hier nicht angefangen), sie rahmen das, was
man ohnehin tut.

| Wo | Was |
| --- | --- |
| **Erster Start** | der Vorspann, einmal je Konto |
| **Vor einer Runde** | eine Szene zur Spielart oder zur Karte, bei allen dieselbe |
| **Nach einer Runde** | ein grosses Wort (SIEG, NIEDERLAGE ...), dann die Schlussszene - jeder Rechner die, die zu ihm passt; jeder gegen jeden und nach laengeren Runden das Podest mit den drei Besten, ihren Figuren, Waffen, Titeln und Auftritten |
| **Mitten im Gefecht** | Funkbilder: ein kleines Fenster rechts mit Bild und Funkspruch (Boss, Atomschlag, letzte Welle, Tragschrauber, Kolonne ...). Haelt nichts an |
| **Hauptmenue** | nach 75 s ohne Eingabe Postkarten aus dem Lager (hoechstens dreimal, nur mit dem Fenster vorn) |
| **KINO** | alles zum Nachsehen: Hauptmenue HILFE & KINO, Pausenmenue (Einzelspieler, Lobby), Testmenue, `python -m dustfront --kino [NAME]` |

**Leertaste** (oder Enter, Esc, Maustaste) ueberspringt immer.

Einstellungen, Reiter SPIEL: **ZWISCHENSEQUENZEN** AN / NUR NEUE / AUS,
**FUNKBILDER** AN / AUS. AUS heisst: alles laeuft wie vor 0.34.225.

## Was wo steht

| Datei | Inhalt |
| --- | --- |
| `dustfront/sequenz.py` | Buehne, Regie, Verzeichnis `SZENEN`, `Abspieler`, `Kino` |
| `dustfront/sequenz_szenen.py` | Vorspann, je Spielart eine, Ereignisse |
| `dustfront/sequenz_ende.py` | Sieg, Niederlage, Unentschieden, Podest |
| `dustfront/sequenz_karten.py` | je Karte eine, dazu vier, die ueberall passen |
| `dustfront/sequenz_postkarten.py` | die Postkarten |
| `dustfront/sequenz_flug.py` | was fliegt und versinkt: Raketen, Granaten, Flaschen, Flieger (seit 0.34.228) |
| `dustfront/podest_bild.py` | das Siegerpodest aus Bloecken (seit 0.34.228) |
| `dustfront/lagerfeuer.py` | das Lagerfeuer: Steinring, Flammen, Licht und Schatten, `Lagerfeuer(r, ort)` (seit 0.34.260; Zahlen in `config.LAGERFEUER`) |
| `dustfront/flagge.py` | die Flagge in FLAGGE ZEIGEN: Tuch, Falten, Mast (seit 0.34.259) |
| `dustfront/logos.py` | die Logos der Mannschaften, dazu sechs auf Vorrat; wer welches traegt, steht in `K.TEAMS` (seit 0.34.259) |
| `dustfront/sequenz_teil.py` | der Teil im Gefecht: Vorspann, Schluss, Funkbilder |
| `dustfront/kinoseite.py` | die Seite KINO |
| `config.SEQUENZ` | alle Zahlen: Balken, Wartezeiten, Fenster, Wetter |

## Eine neue Szene

```python
@szene("pk_beispiel", "postkarte", "MITTAG", "Zwei und ein Topf.", karte="staubtal_offen", dauer=5.5)
def _beispiel(r):
    f = r.feld(14, 8).kulisse()                # eine freie Flaeche, mit ein paar Dingen am Rand
    m = f.mitte                                # ihre Mitte, in Pixeln (eine Kachel: 32)
    r.kamera(m, 1.4)
    koch = r.figur(m + V(40, 0), skin="gefreiter", blick=180)
    gast = r.figur(m + V(-160, 0), skin="funker")
    gast.gehe(m + V(-10, 0))
    yield 2.0                                  # zwei Sekunden weiterlaufen lassen
    yield r.sprich("FUNKER", "Ist noch Suppe da?")
    r.blase(koch, "!")
    yield 1.0                                  # auf- und abgeblendet wird von selbst
```

* `yield sekunden` wartet, `yield from r.bis(lambda: bedingung)` wartet auf etwas.
* Alles aus dem Testmodus geht: `r.wagen`, `r.bot`, `r.zombie`, `r.explosion`,
  `r.buehne` ist ein ganzer Testmodus ohne Leitung und ohne Tastatur.
* Raketen kommen nie aus dem Nichts (seit 0.34.258): `w = r.werfer(ort, winkel, team, ziel)`
  stellt einen Werfer in Stellung, `r.abschuss(w, nach)` schiesst eine Rakete aus seinem
  Rohr. Steht er woanders, zeigt ihn ein Schnitt (`_werferbild` in den Postkarten).
* Steht oder faehrt etwas Grosses an einer festen Stelle, raeumt `r.raeumen(rechteck)` den
  Platz (Weltpixel): `kulisse` stellt sonst Kisten und Baeume hin, und auf kleinen Karten
  ragt das Feld ins Gelaende.
* Gruppe und `fuer` entscheiden, wann sie kommt (`fuer="konvoi"`: vor KONVOI).
* `dauer` muss auf eine Sekunde stimmen; vor einer Runde hoechstens
  `auftakt_hoechstens`. Beides prueft `tests/test_verhalten.py` (szenen_1 bis 4),
  dazu, dass sich etwas bewegt und kein Text aus dem Bild ragt.
* Ansehen: `python -m dustfront --kino pk_beispiel`.

## Im Netz

Szenen laufen auf jedem Rechner fuer sich und rechnen nichts, was zaehlt. Ueber
das Netz geht nur, worauf gewartet wird:

* Weltmeldung `au` = [Nummer, Szene, Sekunden, wie viele noch zuschauen], solange
  der Gastgeber vor der Runde wartet. Er haelt die Runde an, hoechstens 18,5 s; haben
  alle uebersprungen, geht es sofort los. Ob es einen Vorspann gibt, sagt die
  Einstellung des **Gastgebers**; wer selbst AUS hat, sieht solange GLEICH GEHT ES LOS.
* Gast an Gastgeber: `{"t": "auftakt", "nr": n}` (fertig), `{"t": "szene", "an": 1/0}`
  (sieht seine Schlussszene). Solange jemand schaut, hoechstens 20 s, zaehlt die
  Siegtafel nicht herunter.
* Ansagen (`an`) haben ein viertes Feld: welches Funkbild dazugehoert.
