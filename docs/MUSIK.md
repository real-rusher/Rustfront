# Eigene Musik (seit 0.34.230)

Eigene Stuecke je Situation ins Spiel legen und hoeren, wie sie wirken.
Gemacht fuer Musik, die jemand anderem gehoert: **die Dateien werden nur
kopiert, nie veraendert, nie hochgeladen** und kommen nicht ins Repo.

## Kurz

1. `MUSIK_STUDIO.bat` (Windows) oder `MUSIK_STUDIO.command` (macOS, Linux)
   doppelklicken - oder `python -m dustfront --musikstudio`.
2. Links eine Situation waehlen (z. B. IM GEFECHT > KAMPF).
3. Dateien ins Fenster ziehen (oder `+ DATEIEN HINZUFUEGEN`).
4. Hoeren: ein Klick auf eine Situation ist, als waere das Spiel jetzt dort.
   Rechts laeuft der Clip mit den Geraeuschen des Spiels.
5. Im Spiel laeuft dieselbe Musik, solange oben `EIGENE MUSIK: AN` steht
   (vorgegeben).

## Wo die Dateien liegen

Im **Datenordner** des Spiels, Unterordner `eigene_musik/<Situation>/`. Der
Knopf ORDNER OEFFNEN oeffnet ihn:

| System | Ordner |
| --- | --- |
| Windows | `%APPDATA%\Dustfront\eigene_musik\` |
| macOS | `~/Library/Application Support/Dustfront/eigene_musik/` |
| Linux | `~/.config/dustfront/eigene_musik/` |
| mit `portable.txt` | `daten/eigene_musik/` im Spielordner |

Der Datenordner liegt ausserhalb des Spielordners, oder in `daten/`, das
AKTUALISIEREN und DATEIEN_PRUEFEN beide schuetzen. **Die beiden fassen ihn
also nie an**, und git sieht ihn nicht.

Was man von Hand in einen Unterordner legt, zaehlt auch: das Spiel schaut
alle paar Sekunden nach. ENTFERNEN loescht nichts, es schiebt die Kopie nach
`eigene_musik/_entfernt/`.

Die Einstellungen stehen daneben in `eigene_musik/musik.json`: der Klang je
Stueck, der Uebergang je Situation und die drei Schalter oben im Studio.

Wenn die Musik spaeter ins Repo darf: dieselben Unterordner unter
`assets/musik/<Situation>/` werden genauso gelesen.

## Formate

* Direkt: MP3, OGG, WAV, FLAC, OPUS, AIFF.
* Mit **ffmpeg**, wenn es installiert ist, auch M4A, AAC, WMA, WEBM, MKA,
  MP4, AC3, AMR und 3GP. ffmpeg dekodiert sie beim Abspielen in den
  Speicher; es entsteht keine neue Datei.

## Die Situationen

Es gelten oft mehrere zugleich, z. B. BOSS, KAMPF und ERKUNDEN. Dann klingt
die mit dem **hoechsten Rang, die Musik hat**:

* Hat BOSS keine Musik, klingt eben KAMPF.
* Hat keine davon Musik, spielt die eingebaute Musik (Schalter LUECKENFUELLER).
  Ist der Schalter aus, ist es still.

Erkannt wird das in `dustfront/musiklagen.py`. Gelesen wird nur, was
Gastgeber und Gast beide wissen, im Netz aendert sich also nichts.

| Gruppe | Kennung | Name | Rang | Wann |
| --- | --- | --- | --- | --- |
| MENÜ | `hauptmenue` | HAUPTMENÜ | 5 | Im Hauptmenü des Spiels. |
| MENÜ | `einstellungen` | EINSTELLUNGEN | 10 | Einstellungen, Ausrüstung und Konto, aus dem Hauptmenü. |
| MENÜ | `shop` | SHOP | 11 | Im Demo-Shop. |
| MENÜ | `kino` | KINO | 12 | Auf der KINO-Seite, wo man die Zwischensequenzen ansieht. |
| MENÜ | `leerlauf` | POSTKARTEN | 13 | Postkarten aus dem Lager - laufen, wenn im Hauptmenü 75 s nichts passiert. |
| MENÜ | `vorspann` | VORSPANN | 14 | Der Vorspann beim allerersten Start. |
| LOBBY & START | `lobby` | LOBBY | 15 | In der Lobby, bevor die Runde beginnt (Leute warten, Regeln werden gewählt). |
| LOBBY & START | `auftakt` | RUNDENSTART | 60 | Die Szene direkt vor der Runde (Flug über die Karte, Spielart). |
| LOBBY & START | `pause` | PAUSENMENÜ | 99 | Esc im Gefecht: das Pausenmenü liegt über dem Spiel. |
| IM GEFECHT | `erkunden` | ERKUNDEN | 20 | Im Gefecht, aber gerade ist nichts los: laufen, suchen, warten. |
| IM GEFECHT | `spannung` | SPANNUNG | 25 | Feinde sind in der Nähe, aber noch wird kaum geschossen. |
| IM GEFECHT | `fahrzeug` | IM FAHRZEUG | 30 | Du sitzt in einem Wagen, Panzer oder Mech (am Boden). |
| IM GEFECHT | `luft` | IN DER LUFT | 35 | Du fliegst: Kampfheli oder Tragschrauber. |
| IM GEFECHT | `kampf` | KAMPF | 40 | Es wird geschossen: du schießt oder wirst getroffen. |
| IM GEFECHT | `heftig` | HEFTIGER KAMPF | 45 | Sehr viel los: viele Feinde ganz nah, Dauerfeuer, viel Schaden. |
| EREIGNISSE | `kolonne` | ÜBERFALL | 22 | Spielart ÜBERFALL: die Kolonne rollt (ersetzt ERKUNDEN, solange sie fährt). |
| EREIGNISSE | `schlussphase` | SCHLUSSPHASE | 64 | Die letzten 30 Sekunden einer Runde auf Zeit. |
| EREIGNISSE | `mech` | MECH GELANDET | 66 | Ein Mech ist gelandet - wer zuerst drinsitzt, hat ihn. |
| EREIGNISSE | `letzte_welle` | LETZTE WELLE | 68 | Die letzte Welle der Runde ist angekündigt. |
| EREIGNISSE | `durchbruch` | DURCHBRUCH | 70 | STELLUNG: Feinde sind ins Lager eingedrungen. |
| EREIGNISSE | `evakuierung` | EVAKUIERUNG | 72 | Der Tragschrauber ist gerufen oder steht bereit - alle zur Landezone. |
| EREIGNISSE | `boss` | BOSS | 75 | Ein Boss ist im Spiel (Koloss, Mutter, Brandstifter). |
| EREIGNISSE | `letzter` | LETZTER, DER STEHT | 80 | Alle aus deinem Team liegen oder sind weg - nur du stehst noch. |
| EREIGNISSE | `atomschlag` | ATOMSCHLAG | 85 | Ein Atomschlag ist angekündigt: 12 s bis zum Blitz. |
| EREIGNISSE | `am_boden` | AM BODEN | 88 | Du liegst am Boden und wartest, dass dir jemand aufhilft. |
| EREIGNISSE | `tot` | AUSGESCHIEDEN | 90 | Du bist raus und wartest auf den Wiedereinstieg oder schaust zu. |
| RUNDENENDE | `sieg` | SIEG | 95 | Die Runde ist aus, und du (oder dein Team) hast gewonnen. |
| RUNDENENDE | `niederlage` | NIEDERLAGE | 95 | Die Runde ist aus, und du (oder dein Team) hast verloren. |
| RUNDENENDE | `unentschieden` | UNENTSCHIEDEN | 95 | Die Runde ist aus, und kein Team liegt vorn. |
| RUNDENENDE | `rundenende` | RUNDE VORBEI | 95 | Jeder gegen jeden: die Runde ist aus, gewonnen hat ein anderer. |
| RUNDENENDE | `podest` | SIEGERPODEST | 96 | Die besten drei auf dem Podest (nach längeren Runden). |

Ereignisse aus Funkbildern (letzte Welle, Durchbruch, Kolonne, Evakuierung,
Mech) gelten auch, wenn die Funkbilder in den Einstellungen aus sind. Wie
lange sie gelten, steht in `K.MUSIK_EIGEN["ereignis_dauer"]`.

## Uebergaenge (Reiter UEBERGANG)

| Regler | Was |
| --- | --- |
| EINBLENDEN / AUSBLENDEN | Sekunden. Beim Wechsel blendet die alte Situation mit ihrem AUSBLENDEN aus und die neue mit ihrem EINBLENDEN ein. Beide zusammen klingen gleich laut (sin/cos) |
| NACHKLINGEN | Nur im Gefecht: so lange bleibt die Musik, nachdem die Situation vorbei ist. So springt sie bei kurzen Feuerpausen nicht hin und her |
| LAUTSTAERKE | Je Situation, 0 bis 150 %, mal dem Regler MUSIK des Spiels |
| TAKT (BPM) | Wer das Tempo eintraegt, bekommt Wechsel nur auf den naechsten Takt (4/4). Das Tempo wird gerechnet, nicht aus der Musik ermittelt |
| WECHSEL | UEBERBLENDEN (zugleich), NACHEINANDER (erst aus, dann ein) oder SOFORT |
| WIEDERGABE | IM KREIS, oder EINMAL (danach klingt, was darunter liegt) |
| REIHENFOLGE | Bei mehreren Stuecken: der Reihe nach oder zufaellig, mit Ueberblenden dazwischen |
| WIEDER DRAN | VON VORN, oder WO ES WAR (z. B. macht ERKUNDEN nach dem Kampf dort weiter) |

## Klang (Reiter KLANG, je Stueck)

| Regler | Was |
| --- | --- |
| LAUTSTAERKE | -24 bis +6 dB |
| BASS | +/-12 dB, um 110 Hz |
| HOEHEN | +/-12 dB, um 5 kHz |
| DUMPF | wie durch eine Wand |
| BREITE | 0 mono, 100 wie die Datei, 200 breiter |
| BEGINNT BEI, ENDET BEI | schneidet z. B. Stille am Anfang weg |

Alles wirkt nur beim Abspielen, im Speicher. ORIGINAL schaltet zum Vergleich
auf die unveraenderte Datei.

Fuer Bass, Hoehen, dumpf, Breite und fuer lauter als die Datei braucht es
**numpy**; MUSIK_STUDIO installiert es. Ohne numpy spielt alles, nur ohne
diese Filter.

## Das Studio

| Bereich | Was |
| --- | --- |
| oben | ORDNER OEFFNEN. EIGENE MUSIK: an oder aus im Spiel. LUECKENFUELLER: die eingebaute Musik dort, wo keine eigene liegt. FUNK LEISER: die Musik bei Funkbildern leiser |
| links | Die Gruppen, darunter ABLAEUFE. Ausserdem, wo die Dateien liegen und ob Filter und ffmpeg da sind |
| zweite Spalte | Die Situationen der Gruppe mit der Zahl ihrer Stuecke; ein Lautsprecher bei der, die gerade klingt. Darunter WANN und SONST KLINGT |
| Mitte | Drei Reiter. STUECKE: das Kaestchen sagt, ob das Stueck im Spiel dabei ist; ANHOEREN spielt nur dieses. KLANG. UEBERGANG: WECHSEL TESTEN springt alle 8 s zwischen der Situation und der darunter |
| rechts | Der Clip mit Spielgeraeuschen. JETZT ZU HOEREN zeigt einen Balken je Stueck (+ blendet ein, - blendet aus) und die eingebaute Musik. PROBE-LAUTSTAERKE GESAMT, MUSIK und EFFEKTE aendert die Einstellungen des Spiels nicht. Dazu WIE IM SPIEL und STILLE |
| unten | Was das Ding unter der Maus tut, oder was gerade passiert ist |

Tasten:

| Taste | Was |
| --- | --- |
| OBEN / UNTEN | Situation |
| LINKS / RECHTS | Gruppe |
| TAB | Reiter |
| LEER | ANHOEREN (bei ABLAEUFE: starten) |
| ENTER | die Situation nochmal betreten |
| ESC | beenden |

Das Studio fragt denselben Spieler wie das Spiel: was man dort hoert, hoert
man im Spiel.

## Technik

* `dustfront/musiklagen.py`: welche Situationen gerade gelten.
* `dustfront/musikspieler.py`: die Bibliothek, das Laden im Hintergrund, die
  Filter und die Stimmen.
  * Geladene Stuecke bleiben im Speicher bis `K.MUSIK_EIGEN["speicher_mb"]`.
  * Die Stimmen spielen auf vier eigenen Kanaelen, direkt nach den vier der
    eingebauten Musik (`musik.RESERVIERT`).
* `dustfront/musikstudio.py`: das Studio (`musik_lagen`, `musik_laut`).
* Alle Zahlen stehen in `K.MUSIK_LAGEN`, `K.MUSIK_EIGEN`, `K.MUSIK_STUDIO`
  und `K.MUSIK_ABLAEUFE`.
* Tests: Abschnitt 0.34.230 in `tests/test_spiel.py`, nur mit erzeugten
  Pruefoenen.
