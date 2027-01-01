# Lageraum: neues Hauptmenü (Konzept)

**Nur Konzept, nicht zusammenführen.** Hier liegen die Quellen des spielbaren Entwurfs, damit sie nicht verloren gehen.
Am Spiel ändert dieser Zweig nichts: keine neue Version, kein Import, kein Test hängt daran.

* Entwurf zum Ausprobieren: https://claude.ai/artifact/1hPTX9MgDLdGH4hhnXci3m
* Alle Bilder, Schriften und das gebaute Modell (`raum/`, `teile/`, `karten/*.webp|png`, `bilder/`, `schrift/`, `karten/figuren5.json`) liegen nur dort, zusammen rund 15 MB.

## Was ist was

| Ordner | Inhalt |
|---|---|
| `seite/` | Die Seite selbst. `welt5.js` Sektoren, Feldzug und Mech. `kern.js` Bildtafeln mit Tiefe in WebGL2. `kugel5.js` Globus, Fahrzeuge, Mech. `seiten5.js` alle Menüpunkte. `tafeln5.js` Aussehen der Geräte. `haupt5.js` Blickwechsel, Eingabe, Ton, Einsätze. |
| `bau/` | Der Raum in Blender (`bpy` 5.3, Cycles). `raum5.py <ansicht> [v\|m]` rendert einen Blick, `tiefe5.py` danach die Tiefen und Kameramaße, `sprites5.py <namen>` die Bedienteile, `mech5.py` Mech, Fahrzeuge und Zinnfigur, `aufriss5.py` und `deck5.py` die Bilder am Schott, `raus5l.py alles` bringt alles in Browsergröße nach `seite/`. |
| `bau/auszug.py`, `bau/farben5.py` | `auszug.py` liest Einstellungen, Tasten, Spielarten, Regeln, Klassen, Waffen, Shop und Kino aus dem Spiel (Stand 0.34.263). Daraus wurden von Hand die gebrauchten Felder nach `spiel_mittel.json` übernommen, `farben5.py` macht daraus `seite/spiel.json`. **Achtung:** Der rohe Auszug enthält die Streuwerte der Shop-Codes (`code_hash`). Die gehören nie auf die Seite und fehlen hier deshalb. |
| `planet/` | Der Planet: Land, Höhen, Farben, 63 Sektoren. |
| `pruefen/` | Headless-Chrome-Prüfungen, siehe unten. |

Die Pfade in den Skripten zeigen auf `/home/claude/konzept/...`. Wer hier weiterbaut, legt die Ordner dort ab oder ersetzt den Anfang der Pfade.

## Prüfen

* `foto5.py 1280x720 name "platz/seite"`: Bild einer Seite, mit `k` davor wie auf dem Handy.
* `fest.py`: Wechselt auf allen Seiten jede Auswahl durch und meldet, wenn Text oder Linien springen. Danach Maus, Tasten, Rad und Ziehen.
* `weg2.py`: Ganzer Weg. Sektor wählen, Mech schicken, währenddessen ausrüsten, Ankunft, Kapsel, Pause, Sieg, Beenden.
* `node voll.js`: Ist jeder Eintrag der alten Menüs noch da? `node lang.js`: Welche Texte und Kopfzeilen sind zu lang?

## Vor dem Einbau ins Spiel

Auf PR #19 anmelden und die Regeln aus `AGENTS.md` beachten. Die Seite läuft über WebGL2. Das Spiel zeichnet heute alles in Python auf einem Kern, darum hängt der Einbau am Umbau des Fensters auf die Grafikkarte.
