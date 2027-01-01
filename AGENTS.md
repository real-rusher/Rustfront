# Hinweise fuer KI-Assistenten (Jules, Gemini, Copilot, Claude ...)

DUSTFRONT: ein Top-Down-Spiel in Python mit pygame-ce. Wer hier Code
aendert, haelt sich an diese Regeln.

## Arbeitsweise

* **`main` bleibt geschuetzt:** Nie direkt auf `main` pushen.
* KI-Agenten, deren Name **nicht Jules** ist, arbeiten direkt auf
  `multiplayer-test` und pushen ihre fertigen Aenderungen dort als Commit.
  **Jules** arbeitet auf einem eigenen Branch (z. B. `ki/<thema>`) und
  stellt einen Pull Request gegen `multiplayer-test`; der Besitzer prueft
  und uebernimmt ihn.
* Kleine, gezielte Aenderungen. Nichts nebenbei umbauen oder umbenennen.
* **Niemals einen geheimen Schluessel (Supabase secret/service key) in
  eine Datei schreiben.** Der Schluessel im Code ist der oeffentliche
  (publishable) und darf dort stehen.

## Stil

* Namen und Kommentare auf **Deutsch**, ohne Umlaute im Code (ae, oe, ue,
  ss). Im Spiel angezeigter Text darf Umlaute haben.
* Den Stil der umliegenden Datei uebernehmen. Bei nicht offensichtlichen
  Entscheidungen einen Kommentar, der den Grund nennt (warum, nicht was).
* Zahlen zum Einstellen (Tempo, Schaden, Zeiten) gehoeren nach
  `dustfront/config.py`, nicht verstreut in den Code.
* Muss laufen mit **Python 3.8 bis 3.14**: keine Syntax, die neuer als 3.8
  ist (kein `match`, keine `X | Y`-Typen ausserhalb von Anmerkungen; die
  Module haben `from __future__ import annotations`).

## Version und Netz

* Jede Aenderung bekommt eine neue Version: `VERSION` in
  `rustfront_menu.py` erhoehen (letzte Stelle), die Zeile "Aktuell: Version"
  oben im `README.md` anpassen und in der Versionstabelle des README eine
  Zeile ergaenzen (die neueste steht zuoberst).
* Gastgeber und Gast muessen dieselbe Version haben. Was das Netz,
  das Gefecht (`dustfront/mehrspieler.py`, `netz.py`, `lan.py`) oder die
  Karten (`karten/*.txt`) betrifft, **in der README-Zeile ausdruecklich
  sagen** und in `docs/MEHRSPIELER.md` unter "Was im Netz wann dazukam"
  eintragen.
* Statistiken (Konto, Bestenliste) duerfen nie auseinanderlaufen.

## Testmodus: jedes neue Feature gehoert hinein

Seit 0.34.28 gibt es den **Testmodus** (`dustfront/testmodus.py`, im
Hauptmenue TESTMODUS, oder `python -m dustfront --testmodus`). Ab jetzt
gilt fuer **jedes neue Feature**:

* Was sich in die Welt setzen laesst (neue Gegner, Waffen, Wurfwaffen,
  Beute, Fahrzeuge, Objekte, Spielarten-Ziele wie der Kreis), bekommt
  einen **Eintrag im Spawner**: `eintraege()` in `testmodus.py`, mit den
  Einstellungen, die es braucht (`OPTIONEN`). Gegner, Bosse und
  Zielpuppen kommen von selbst aus den Tabellen in `config.py`.
* Was sich einschalten oder ausloesen laesst (neue Regeln, neue KI,
  neue Zustaende), bekommt eine **Zeile im Testmenue** (`_menue_zeilen` /
  `menue_wirken`) oder eine **Taste** auf dem Ziffernblock (`TASTEN`,
  `taste`). Auf jeder Taste steht, was sie tut.
* Was eine KI neu tut, zeigt die **INFO-Ansicht** (Taste 8,
  `_info_zeichnen`) - Linie oder Zustandstext.
* Der Beobachter darf von nichts wahrgenommen oder beeinflusst werden:
  er steht nie in `welt.wesen` und nie in `kaempfer`. Wer neue
  Wahrnehmung baut, fragt diese Listen (oder `ki_unsichtbar`) und nie
  `self.ich` des Gefechts.
* Dazu ein Test in `tests/test_spiel.py`, Abschnitt Testmodus, und eine
  Zeile in `docs/TESTMODUS.md`.

## KI der Wesen

Der Plan fuer die KI aller Wesen (zielorientiert, GOAP) steht in
`docs/KI.md`, mit allen Wuenschen des Besitzers und einem Fahrplan in
Schritten. Wer gesagt bekommt "bau jetzt Schritt N ein", liest dort
zuerst Abschnitt 2 und den Schritt. Ziele, Aktionen und Spezies gehoeren
in `wesen/*.txt`, nicht in den Code.

## Zeichnen: zwei Wege, ein Code

`ziel` ist beim Zeichnen eine pygame-Flaeche **oder** eine auf der
Grafikkarte (`dustfront/gl_flaeche.py`, Regeln in `docs/GRAFIKKARTE.md`).
Wer mit `ziel.blit` und `pygame.draw.*` zeichnet, muss nichts beachten, nur:

* nie von `ziel` lesen (`get_at`, `copy`, `subsurface`);
* eine gemerkte Flaeche, die jedes Bild neu bemalt wird, vor dem `blit`
  anmelden: `gl_flaeche.wechselhaft(ziel, flaeche)`.

Nach jeder Aenderung am Zeichnen `python tests/test_grafikkarte.py`.

## Pruefen vor dem Pull Request

```
pip install pygame-ce
python tests/test_spiel.py      # endet mit "FEHLER: keine" (seit 0.34.238 in Teilen auf allen Kernen)
python tests/test_verhalten.py  # ganze Szenen: was die Bots tun (seit 0.34.52; gleichzeitig auf allen Kernen, --seriell nacheinander)
python tests/test_menues.py
python -m dustfront --kontoseite && python tests/test_konto.py
python tests/test_pruefung.py   # Syntax aller Dateien, Karten, Aufzuege
python tests/test_gastspiegel.py  # Gastgeber und Gast nebeneinander (seit 0.34.235); vor einer Veroeffentlichung mit --lang
```

Beim Arbeiten nur das Betroffene laufen lassen, alles erst am Schluss
(seit 0.34.238):

* `test_spiel.py --nur "0.34.138"` - die Abschnitte, deren Ueberschrift das
  enthaelt, samt dem Vorlauf, den sie brauchen; `--liste` zeigt sie.
* `test_verhalten.py marsch ueberfall_marsch` - nur diese Szenen; `--liste`.
* `--saat N` wuerfelt anders. Mit derselben Saat kommt immer dasselbe heraus:
  faellt eine Pruefung nur bei einer anderen Saat durch, ist sie trotzdem rot.

Ein neuer Abschnitt in `test_spiel.py` beginnt mit `print("\n-- 0.34.x: Titel")`
und legt an, was er braucht: er laeuft in einem eigenen Prozess, und
`tests/teile.py` holt von weiter oben nur, was er beim Namen nennt. Auf
Nebenwirkungen frueherer Abschnitte (`app.opt`, `K.…`, Ports) nie bauen.

Alle sechs muessen mit `FEHLER: keine` enden. Fehler, die nur beim Gast
auftreten, stellt `tests/gastprobe.py` nach (seit 0.34.181): Gastgeber und
Gast mit eigener Tastatur, eigenem Bildtakt und Ping - so wie im Spiel. Fuer neues Verhalten einen
Test in `tests/test_spiel.py` ergaenzen, im Stil der vorhandenen
(`pruef("was gelten soll", bedingung, zusatz)`). Was eine KI in einer
ganzen Szene tun soll, gehoert in `tests/test_verhalten.py` (mehrere
Seeds, `tm._bot_rnd.seed(n)`). Tests nie abschalten oder abschwaechen,
damit sie gruen werden.

### Der Gastspiegel (Pflicht, seit 0.34.235)

`tests/test_gastspiegel.py` spielt jede Spielart, jede Waffe, jede Klasse,
jedes Fahrzeug und jeden Eintrag des Spawners einmal mit Gastgeber und Gast
und vergleicht Stand, Bild, Texte, Klaenge, Effekte und Kamera. Die Liste
kommt aus den Tabellen des Spiels: Neues ist von selbst dabei.

* Ein Fund ist ein Fehler im Spiel, bis das Gegenteil gezeigt ist. In die
  Listen `ERLAUBT_*` (`tests/gastspiegel.py`) darf nur, was der Gast
  nachweislich nicht sieht oder anders bekommt - immer mit Begruendung.
* Einen Fall allein: `--nur rolle:wagen:werfer --bilder ordner` (links das
  Bild des Gastgebers aus den Augen des Gasts, rechts das des Gasts).
* Ein einzelner Bildfund, der mit einer anderen `--saat` verschwindet, ist
  meist Rundung an einer Grenze (Orte kommen auf Zehntel an). Trotzdem das
  Bild ansehen: so fiel auch der falsche Balken der Panzerung auf.
* "Nur einen Augenblick lang" ist kein Fehler: der Test sieht Bild und Texte
  0.15 s spaeter noch einmal an, und Blinken oder eine Uhr, die einen Schritt
  spaeter umspringt, ist dann weg. Steht dieselbe Stelle dort immer wieder,
  hinsehen.
* `ich.fahrzeug` ist beim Gast immer leer: `_mein_wagen()` und `faehrt(k)`
  nehmen. Daran klebte das Zielfernrohr des Jagdpanzers am eigenen Panzer.
* Neue Effekte und Klaenge gehen von selbst an die Gaeste, wenn sie ueber
  `wolke`, `huelse_werfen`, `Welt.klang`, `Welt.aufschrift` ... laufen. Was
  beide Seiten selbst rechnen, bekommt `@beidseitig` (`gastwirkung.py`).
* Hinweise fuer einen Spieler gehen ueber `hinweis_fuer(k, text)`, nie ueber
  `self.hinweis = ...` in Code, den nur der Gastgeber ausfuehrt.
