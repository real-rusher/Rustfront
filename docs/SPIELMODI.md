# Neue Spielmodi (Plan seit 0.34.173)

Gewünscht (Besitzer, 30.11.2026): *„Koop-Modi, wo man zum Beispiel eine Base,
die du komplett selber aufbaust, gegen Wellen an GOAP-Bots verteidigen soll
… einige komplett neue Spielmodi, auch in Koop, wo ganz viele neue Features
auf neue und innovative Arten eingesetzt werden – Höllenkapseln, die neuen
Fahrzeuge … das Zerstörungssystem darf keine Probleme machen … auch simplere
für wenige Spieler … welche in Koop, welche mit Teams … Zombies zum Teil,
gerne kombiniert … neue Features, NPCs, Karten, Items, Fahrzeuge, wenn
nötig … in der Qualität nicht nachlassen.“*

Diese Seite ist der Fahrplan. Wer daran weiterarbeitet, hakt hier ab und
trägt ein, was fertig ist (Version, Tests, Testmodus).

## Gemeinsame Regeln für alle neuen Modi

* Ein Modus ist ein Eintrag in `K.MODI` mit eigenen Schaltern (wie
  `schlacht=True`) und, wo nötig, ein eigener Anteil am Gefecht
  (`dustfront/<modus>.py`, als Mixin wie `SchlachtTeil`). Werte nach
  `K.<MODUS>` in `config.py`.
* **Zerstörung**: Jede Runde beginnt mit `welt.kacheln_zuruecksetzen()`
  (gibt es, `_runde_neu`). Was ein Modus baut oder repariert, geht über
  `welt.kachel_aendern` (Netz, Wege, Kartenbild sind dann richtig). Ziele, die
  nicht kaputtgehen dürfen (Kommandostand, Funkmast, Landezone), sind
  **Wesen mit Leben**, keine Kacheln – sonst bricht sie die erste Granate.
  Bauen nie auf jemandem, nie auf Treppen/Wasser, nie auf Zielen.
* Höllenkapsel (`kapsel.py`) ist der Weg für alles, was vom Himmel kommt:
  Nachschub, Fahrzeuge, Mechs, Gegner-Verstärkung. Sie zerquetscht, wer
  darunter steht.
* Jeder Modus: Testmodus-Zeile oder Spawner-Eintrag (AGENTS.md), Tests in
  `tests/test_spiel.py`, eine ganze Szene in `tests/test_verhalten.py`, wenn
  Bots etwas Neues tun, ein Video (`werkzeug_aufnahme.py`).

## Die Modi

### 1. STELLUNG – Koop, Basis gegen Wellen (zuerst)

* **Spieler**: 1–8 Menschen, auf Wunsch Bot-Kameraden (Regel BOTS DAZU).
* **Karte** `karten/stellung.txt` (neu, eigens gebaut): eine Festung links der
  Mitte – Außenmauer mit zwei Toren, Sandsackstellungen davor, Holzkisten als
  Deckung im Hof, Fässer, ein Kommandostand in der Mitte; rechts und oben/unten
  offenes Gelände mit Wäldchen und Felsen, über das die Angreifer kommen.
* **Ziel**: Der **KOMMANDOSTAND** (neues Wesen mit Leben, Funkmast-Bild) muss
  `wellen` Wellen überstehen (Vorgabe 10). Verloren, wenn er fällt oder alle am
  Boden liegen.
* **Wellen aus GOAP-Soldaten** (Spezies `mp_bot`, Team 1): Trupps von außen,
  Ziel ist der Kommandostand. Ab Welle 3 Panzerwagen, ab 5 ein Werfer, der auf
  gesehene Ziele schießt, ab 7 Mechs per Höllenkapsel *hinter* der Mauer, Welle
  10 Endkampf (BOLLWERK + Panzer). Angreifer tragen C4 und sprengen Mauern auf –
  die Zerstörung wird zur Mechanik. Seit 0.34.186 landen in den Wellen 5, 8, 9
  und 10 außerdem Truppenkapseln mit je sechs Soldaten (seit 0.34.201; vorher vier, davor Fallschirmtrupps,
  `K.STELLUNG["kapseln"]`).
* **Wellenende** (seit 0.34.207): Liegen alle Angreifer am Boden und steht keiner
  mehr, der ihnen aufhelfen könnte, sterben sie sofort - die Welle ist gehalten,
  man wartet nicht mehr, bis der letzte verblutet ist. Die Ansagen (WELLE n,
  GEHALTEN, DURCHBRUCH) sieht seitdem auch der Gast.
* **Bauphase** zwischen den Wellen (Vorgabe 40 s): Punkte aus Abschüssen kaufen
  Nachschub (Tafel wie SCHLACHT, eigene Liste): SANDSACKWAND, MAUER AUSBESSERN
  (setzt zerstörte Mauerkacheln der Basis aus `kachel_log` zurück), MG-NEST
  (Selbstschussanlage `geschuetz`), Munition, Sanität, Fahrzeuge und Mechs per
  Höllenkapsel.
* **Neu**: Kommandostand-Wesen, Wellen aus Soldaten-Trupps, Bauzone, Ausbessern.
* **Seit 0.34.185 neu (wie im Verteidigungseinsatz von Helldivers)**: ein Lager in der
  Kartenmitte (HESCO-Wall, drei Tore, Scharten, viel Deckung innen; Satz `festung`),
  der Bereich als `zone:` im Kartenkopf. Die Wellen kommen in **Landungen** an fünf
  Landezonen (`landezoneN:`): 8 s vorher angekündigt und markiert (Boden, Karte,
  Minikarte, Zeile oben, Pfeil am Bildrand), dann Kapseln; Fahrzeuge fahren
  angekündigt vom Aufmarsch los. Eigene Punkte (K.STELLUNG `punkte`): vor der Mauer
  mehr, LANDUNG ZERSCHLAGEN, KEIN DURCHBRUCH, OHNE VERLUSTE. Regel KI-UNTERSTÜTZUNG
  mit VERBÜNDETE (automatisch oder 1–8).

### 2. EVAKUIERUNG – Koop, Zombies mit Auftrag

* **Spieler**: 1–4.
* Start an einer zufälligen Stelle. Drei Aufgaben auf der Karte (Funkrelais
  hochfahren: E halten im Kreis, während Zombies kommen). Danach ruft man den
  Tragschrauber: 90 s Countdown, die Horde wird immer dichter, er landet an der
  Landezone. Wer einsteigt, ist gerettet; Punkte für jeden Geretteten.
* **Höllenkapseln als Stratagem**: jeder hat eine Taste für Nachschub (Munition,
  Sanität, eine schwere Waffe) mit Abklingzeit – die Kapsel zerquetscht Zombies.
* Brecher-Zombies schlagen Holzbarrikaden ein (Zerstörung: `zerstoeren` mit
  Material `holz`, nur Holzkisten/Sandsäcke).

### 3. KONVOI – zwei Teams, Begleitschutz

* Ein Trosswagen fährt einen festen Weg (Wegpunkte im Kartenkopf). Er fährt nur,
  wenn ein Angreifer nah dran und kein Verteidiger näher ist. Kontrollpunkte
  verlängern die Zeit. Verteidiger dürfen Sandsäcke bauen, Angreifer sprengen sie.
* Karte `karten/pass.txt` (neu): ein Gebirgspass mit Engstellen.

### 4. STURMLANDUNG – zwei Teams, alles per Kapsel

* Keine Startbasis: jeder landet per Höllenkapsel, wo er will (eigene Hälfte oder
  bei Kameraden), auch nach dem Tod. Jede Seite hat drei **Funkmasten** (Wesen);
  wer alle gegnerischen zerstört, gewinnt. Mechs als seltene Kapsel.

### 5. MECHKÖNIG – klein, schnell

* Ein Mech landet per Kapsel in der Mitte. Wer drin sitzt, punktet je Sekunde
  (Team oder jeder für sich). Fällt er, landet ein anderer Mech woanders.

### 6. BEUTEZUG – zwei Teams und Zombies

* Zwei Teams auf einer Karte mit Zombiewellen in der Mitte (PVPVE mit Teams).
  Erscheint ein Boss, bekommt die Seite, die ihn erlegt, eine Höllenkapsel mit
  einem Mech. Punkte für Abschüsse und Bosse.

### 7. ÜBERFALL – Koop gegen eine Kolonne (seit 0.34.195)

Gewünscht: *"ein neuer Modus, Überfall, wo man auf einer neuen, sehr
diversen und vielseitigen Karte eine Kolonne überfallen muss, die mit vielen
Bots und Fahrzeugen (alle sollen vertreten sein und laufende Bots) sich in
einer Formation bewegt. Man muss bestimmte Fahrzeuge von denen zerstören und
hat dafür pro Spieler sehr viele Punkte zur Verfügung. Respawns sind begrenzt
und passieren nur an bestimmten Stationen auf der Map."*

* **Karte HEERSTRASSE** (`karten/heerstrasse.txt`, erzeugt mit
  `werkzeug_heerstrasse.py`, 360 x 150 Kacheln): eine Straße von West nach
  Ost durch Dorf, Wald, Furt, Steinbruch, Moor, Gutshof und Burgruine, zwei
  Umgehungen (falls die Straße gesperrt ist), das Depot im Osten und neun
  **Stationen** von ROT (Hochsitz, Mühle, Steinbruch, Fährhaus, ...).
* **ROT** sind alle Menschen (und KI-Verbündete nach der Regel
  KI-UNTERSTÜTZUNG). **BLAU** ist nur die Kolonne: Krad und Buggy als
  Spitze, Panzer, Schreiter, Panzerwagen, Flakwagen, Spulenwagen, die Mechs
  Brecher, Glutstampfer und Bollwerk, Jagdpanzer, Kampfheli und
  Tragschrauber in der Luft, dazu fünf Trupps zu Fuß (Vorhut, zwei Flanken,
  Reserve, Nachhut) – Aufstellung in `K.KOLONNE["aufstellung"]`.
* **Ziele**: MUNITIONSTROSS, STABSFUNK und RAKETENWERFER (`K.UEBERFALL
  ["ziele"]`, 1,8-mal so viel Leben). Auf dem Boden, am Bildrand, auf Karte
  und Minikarte markiert. Alle drei zerstört: ROT gewinnt. Erreicht eines
  das Depot und ist keines mehr unterwegs, oder hat ROT keine Leben mehr,
  oder ist die Zeit um (30 min): BLAU gewinnt.
* **Punkte**: jeder startet mit vielen Nachschubpunkten (Regel STARTPUNKTE,
  Vorgabe 150) und alles ist frei. Ein Ziel zerstört: 20 für jeden von ROT,
  10 mehr für den Schützen.
* **Wiedereinstieg** nur an Stationen und nur so oft, wie die Regel
  WIEDEREINSTIEG sagt (Vorgabe 6). Eine Station, der die Kolonne näher als
  650 px ist, ist gesperrt.
* **Die Kolonne** (`dustfront/kolonne.py`) fährt in Formation und passt sie
  fließend an: MARSCH, KONTAKT (Schirm zur Seite des Feindes, weiterziehen),
  HALT (Feind voraus), IGEL (von mehreren Seiten: die Ziele in die Mitte,
  alle im Ring), SPERRE/UMWEG/RÄUMEN (Straße gesperrt), AUFGELOCKERT
  (Artillerie oder Flieger: auseinander und schneller), SPUR HALTEN (Minen),
  VERFOLGUNG (ein Zielwagen gekapert: der nächste Trupp entert ihn),
  DURCHBRUCH (zu wenig übrig: Vollgas zum Depot). Daneben Gegenstoß der
  Reserve, Jagd auf Schützen auf Distanz, Ersatzfahrer, ein neuer
  Kolonnenführer, wenn der alte fällt. Jeder Auftrag an einer Leine: die
  Hauptziele sind die Zielwagen.

## Stand

Seit 0.34.181 fuellen MECHKOENIG, KONVOI, BEUTEZUG und STURMLANDUNG nach Vorgabe mit 8 Bots auf (`bots_vorgabe`); STELLUNG hat kuerzere Bauzeiten, und die Wellen tauchen vor der Festung auf (`anmarsch`) und ziehen zum Kommandostand (`stellung_ziel`).

Seit 0.34.179 haben alle sechs die Regel SCHWIERIGKEIT (`stufen=True` in `K.MODI`, Werte in `K.SCHWIERIGKEIT`); die Lobby zeigt hinter jeder Stufe die Empfehlung fuer die Zahl der Menschen (`K.empfohlene_stufe`, Tabelle `K.STUFE_EMPFEHLUNG`).

| Modus | Stand |
| --- | --- |
| STELLUNG | spielbar seit 0.34.173, neu seit 0.34.185 (Lager, Landezonen, Punkte; stellung.py, art_festung.py, karten/stellung.txt, Tests, Testmodus). Offen: Video, Feinschliff der Balance nach echten Runden, eigene Verhaltensszene |
| EVAKUIERUNG | spielbar seit 0.34.174 (evakuierung.py, jede Karte, Tests, Testmodus). Offen: Video, Feinschliff nach echten Runden |
| KONVOI | spielbar seit 0.34.176 (konvoi.py, jede Karte - die Route kommt aus dem Fahrwegenetz, Tests, Testmodus). Offen: eigene Passkarte |
| STURMLANDUNG | Absprung wie HD2 (fallen, lenken, treffen) seit 0.34.182; spielbar seit 0.34.178 (sturmlandung.py, jede Karte, Tests, Testmodus). Bots schiessen (ungenau) auf Masten seit 0.34.179 |
| MECHKÖNIG | spielbar seit 0.34.175 (mechkoenig.py, jede Karte, Tests, Testmodus). Bots holen sich den Mech seit 0.34.181; seit 0.34.195 fahren Bots im Wagen zum Mech und steigen dort um (`mk_umsteigen`) |
| BEUTEZUG | spielbar seit 0.34.177 (beutezug.py, jede Karte, Tests, Testmodus) |
| ÜBERFALL | spielbar seit 0.34.195 (ueberfall.py, kolonne.py, Karte HEERSTRASSE, Tests, Testmodus, fünf Szenen in test_verhalten.py). Offen: Video, Feinschliff der Balance nach echten Runden |
| AUTOBALL | spielbar seit 0.34.231 (autoball.py, Karte ARENA, Tests, Testmodus). Offen: Bots in gewoehnlichen Runden, Vorhersage des eigenen Wagens beim Gast, echte Klaenge |
