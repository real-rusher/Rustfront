# Lageraum: neues Hauptmenü (Konzept)

**Nur Konzept, nicht zusammenführen.** Hier liegen die Quellen des spielbaren Entwurfs, damit sie nicht verloren gehen.
Am Spiel ändert dieser Zweig nichts: keine neue Version, kein Import, kein Test hängt daran.

* Entwurf zum Ausprobieren: https://claude.ai/artifact/1hPTX9MgDLdGH4hhnXci3m
* Alle Bilder, Schriften und das gebaute Modell (`raum/`, `teile/`, `karten/*.webp|png`, `bilder/`, `schrift/`, `karten/figuren6.json`, `karten/bauten7.json`) liegen nur dort, zusammen rund 16 MB.

## Was ist was

| Ordner | Inhalt |
|---|---|
| `seite/` | Die Seite selbst. `welt5.js` Sektoren, Feldzug und Mech. `kern.js` Bildtafeln mit Tiefe in WebGL2. `kugel5.js` Globus, Fahrzeuge, Mech (aus Bauteilen zusammengesetzt) und die Werkszeichnung am Schott. `land.js` das Land vor dem Bugfenster, live in 3D: Gelände, Schatten, Dunst, Himmel. `leben.js` was draußen lebt: Mechs, Kolonnen, Flieger, Einschläge, Rauch. `wucht.js` der Gang des Mechs: Stöße, Schwingen, Staub, je Gestell anders. `seiten5.js` alle Menüpunkte. `tafeln5.js` Aussehen der Geräte. `haupt5.js` Blickwechsel, Eingabe, Ton, Einsätze. |
| `bau/` | Der Raum in Blender (`bpy` 5.3, Cycles). `raum5.py <ansicht> [v\|m]` rendert einen Blick, `tiefe5.py` danach die Tiefen und Kameramaße, `sprites5.py <namen>` die Bedienteile, `deck5.py` den Blick von oben, `raus5l.py alles` bringt alles in Browsergröße nach `seite/`. `kette6.sh` rendert alle Blicke nacheinander, das dauert auf zwei Kernen rund zwei Stunden. `bullauge.py` muss vor `pano` und `schott` laufen. |
| `bau/` Mech | `mech6a.py` fünf Gestelle mit Beinen, `mech6b.py` Köpfe, Arme, Rücken, Schultern, `mw6.py` das Werkzeug dafür, `gestell6.py` wo an jedem Gestell was sitzt, `schau6.py` Vorschau ganzer Mechs, `bau6.py` packt alles samt Fahrzeugen und Zinnfigur nach `karten/figuren6.json`. Jedes Teil passt an jedes Gestell. |
| `bau/plaetze6.py` | Rechnet für jeden Sektor einen festen Platz für den Mech und drei für Fahrzeuge aus: kein Fahrzeug steht je auf dem Platz des Mechs, und die Namen bleiben lesbar. Das Ergebnis steht als `PLATZ` in `welt5.js`. |
| `bau/` Land | `bauten7.py` baut Ruinen, Raffinerie, Kran, Bäume, Häuser, Felsen, die tote Stadt, Kanonenboot und leichte Fahrzeuge als echte Körper und packt sie nach `karten/bauten7.json`. 1 Einheit sind 100 Meter. Gelände, Berge und Nebel rechnet `land.js` selbst auf der Grafikkarte, je Sektor mit eigener Saat. |
| `bau/` Himmel | `wolken7.py` rechnet Wolken als Volumen (numba), `wolken_alle.sh` alle vier Schichten, `pack_himmel.py` setzt daraus vier Himmel zusammen: Abendlicht, Mittagslicht, Umgebungslicht und Deckung. Gefärbt wird im Browser je Tageszeit. |
| `bau/` Fenster | `raum5.py <ansicht> f` rechnet nur die Fensterfläche neu, `flick7.py` setzt sie mit weichem Rand in das alte Bild. `fenster7.sh` macht das für alle Blicke, rund 25 Minuten auf zwei Kernen. |
| `bau/land6*.py`, `landpack.py`, `landmass.py` | Die alten flachen Landschaftsbilder. Gebraucht werden sie nur noch von `bullauge.py` für das kleine Fenster in der Tür. |
| `bau/auszug.py`, `bau/farben5.py` | `auszug.py` liest Einstellungen, Tasten, Spielarten, Regeln, Klassen, Waffen, Shop und Kino aus dem Spiel (Stand 0.34.263). Daraus wurden von Hand die gebrauchten Felder nach `spiel_mittel.json` übernommen, `farben5.py` macht daraus `seite/spiel.json`. **Achtung:** Der rohe Auszug enthält die Streuwerte der Shop-Codes (`code_hash`). Die gehören nie auf die Seite und fehlen hier deshalb. |
| `planet/` | Der Planet: Land, Höhen, Farben, 63 Sektoren. |
| `pruefen/` | Headless-Chrome-Prüfungen, siehe unten. |

Die Pfade in den Skripten zeigen auf `/home/claude/konzept/...`. Wer hier weiterbaut, legt die Ordner dort ab oder ersetzt den Anfang der Pfade.

## Prüfen

* `foto5.py 1280x720 name "platz/seite"`: Bild einer Seite, mit `k` davor wie auf dem Handy.
* `fest.py`: Wechselt auf allen Seiten jede Auswahl durch und meldet, wenn Text oder Linien springen. Danach Maus, Tasten, Rad und Ziehen.
* `draussen.py ziel.png "sek=11,tag=0,t=6"`: nur das Land vor dem Fenster, ohne Raum. `leben_schau.py` dasselbe über die Zeit.
* `filmen.py`: Filmstreifen mit festem Takt, etwa vom Marsch. `wackelkurve.py <gestell>`: Kurven der Erschütterung.
* `fenster_weg.py`: ans Fenster und zurück, mit Klicks und Tasten.
* `weg2.py`: Ganzer Weg. Sektor wählen, Mech schicken, währenddessen ausrüsten, Ankunft, Kapsel, Pause, Sieg, Beenden.
* `node voll.js`: Ist jeder Eintrag der alten Menüs noch da? `node lang.js`: Welche Texte und Kopfzeilen sind zu lang?

## Vor dem Einbau ins Spiel

Auf PR #19 anmelden und die Regeln aus `AGENTS.md` beachten. Die Seite läuft über WebGL2. Das Spiel zeichnet heute alles in Python auf einem Kern, darum hängt der Einbau am Umbau des Fensters auf die Grafikkarte.

## Ohne Grafikkarte prüfen

Im Headless-Chrome braucht das Land vor dem Fenster rund fünf Sekunden je Bild. Prüfungen, bei denen es nicht darum geht, setzen `window.__ohneland=1`, dann bleibt es aus. Wie flüssig es auf echten Geräten läuft, ist nicht gemessen. Wird es langsam, senkt die Seite von selbst die Auflösung und lässt Kleinkram weg.
