# DUSTFRONT - Der Mehrspieler, vollstaendig

**Was das hier ist.** Die komplette Beschreibung des LAN-Mehrspielers, wie
er auf dem Zweig `multiplayer-test` in Version 0.19.1 steht: Aufbau,
Protokoll, alle sechs Spielarten, jede Zahl mit Begruendung, jeder Fehler,
der beim Bauen aufgetreten ist, und die Reihenfolge, in der man das Ganze
wieder aufbaut.

**Warum es das gibt.** Der Mehrspieler war ein Test und ist fertig. Der
Hauptzweig geht **ohne** ihn weiter (dort ist er aus der Historie
herausgenommen, siehe Abschnitt 14). Dieses Dokument ist die Bauanleitung
fuer den Tag, an dem er zurueckkommen soll.

**Fuer wen.** Fuer Der Meister, und fuer jede Claude-Instanz, die den Satz
hoert: *"bau mal wieder Mehrspieler ein wie in Version 0.19.1"*. Wer das
liest, braucht ausser dem Spielkern nichts weiter zu wissen.

**Stand beim Schreiben:** Version 0.19.1, PRE-ALPHA, Zweig
`multiplayer-test`. Zwei Testlaeufe gruen: `tests/test_spiel.py` und
`tests/test_menues.py`.

---

## 0. Wie dieses Dokument zu benutzen ist

| Ich will ... | Lies |
| --- | --- |
| verstehen, was es ueberhaupt gibt | 1, 2 |
| es wieder einbauen | 15, dann 3 bis 9 |
| eine Zahl aendern | 11 |
| einen Fehler suchen | 12 |
| wissen, was schon schiefging | 12 |
| wissen, was noch fehlt | 13 |

Drei Arten von Aussagen, immer unterscheidbar:

| Zeichen | Bedeutung |
| --- | --- |
| **FEST** | Steht so im Code. Wer es aendert, aendert Verhalten. |
| **GRUND** | Warum es so ist. Meist ein Fehler, der genau daher kam. |
| **OFFEN** | Bekannte Luecke. Nicht gebaut, bewusst oder aus Zeitmangel. |

---

## 1. Kurzfassung

Vier Dateien, rund 1500 Zeilen. Der Spielkern wurde dafuer fast
vollstaendig in Ruhe gelassen - das war die Bedingung, unter der sich der
ganze Zweig spaeter in einem Stueck wieder entfernen liess. Die beiden
Ausnahmen stehen in 2.4.

| Datei | Zeilen | Was drin steht |
| --- | ---: | --- |
| `dustfront/netz.py` | ~250 | Steckdosen, Verbindungen, JSON-Zeilen. Weiss nichts vom Spiel. |
| `dustfront/mehrspieler.py` | ~1400 | Die Spielszene `Gefecht` und drei Wesen. Weiss alles vom Spiel. |
| `dustfront/upnp.py` | ~250 | Der Weg durch den Router, fuer Runden ueber das Internet. Weiss nichts vom Spiel. |
| `dustfront/online.py` | ~960 | Seit 0.34.13: der Online-Code ueber Cloudflare (7.9). Weiss nichts vom Spiel. |
| `dustfront/feste_tunnel.py` | ~560 | Seit 0.34.261: feste Tunnel, mit denen man sofort beitreten kann (7.9). Weiss nichts vom Spiel. |
| `tools/vermittler/vermittler.mjs` | ~150 | Seit 0.34.261: das Programm im Cloudflare-Konto, das die Tunnel verleiht. |
| `tools/cloudflared/` | - | Lizenz und Pruefsummen von cloudflared. Das Programm selbst laedt das Spiel seit 0.34.150 beim ersten Online-Spiel (`online.Lader`, `ladebild.py`). |
| `dustfront/bestenliste.py` | ~150 | MVP-Punkte und Auszeichnungen ueber alle Runden im Benutzerordner. |
| `dustfront/regeln.py` | ~380 | Seit 0.27: jede Regel einer Runde einmal - Name, Werte, wann sie gilt (12b). |
| `dustfront/lobby.py` | ~690 | Seit 0.27: Lobby, Rundenplan und die Tafel dazu (12b). |
| `dustfront/anzeige.py` | ~530 | Seit 0.27: die Anzeige im Gefecht (12b). |
| `dustfront/wege.py` | ~350 | Seit 0.27: Wegenetz ueber Treppen und Rampen fuer die Gegner (12b). |
| `dustfront/config.py` | +150 | `NETZ`, `MODI`, `TEAMS`, `ZONE`, `VERSUS`, `GEFECHT`, `REVIVE`, `WELLEN_MP`, `GEGNER_MP`, `MUNITION`. |

Dazu: der Einstieg ueber das Hauptmenue (`DUSTFRONT.bat/.command`),
Schalter in `main.py`, die
Lobbysuche (`lan.py`), das Umsteigen zwischen Lobbys (`sitzung.py`, beide
12g) und die Pruefungen im Abschnitt "LAN-Gefecht" von
`tests/test_spiel.py`.

**Acht Spielarten** (die neueren mit eigenem Ziel stehen in `docs/SPIELMODI.md`):

| Schluessel | Name | Gegner | Spieler treffen sich | Aufhelfen | Mannschaften | Endet durch |
| --- | --- | --- | --- | --- | --- | --- |
| `pvp` | PVP | nein | ja | nein | nein | Zeit oder Abschuesse |
| `pve` | PVE | ja | nein | ja | nein | alle liegen am Boden |
| `pvpve` | PVPVE | ja | ja | nein | nein | Zeit oder Abschuesse |
| `team` | TEAM | nein | ja | nein | ja | Zeit oder Teamabschuesse |
| `versus` | VERSUS | nein | ja | ja | ja | Rundensiege (Zeit als Notbremse) |
| `huegel` | HUEGEL | nein | ja | nein | ja | voller Kreis (Zeit als Notbremse) |
| `schlacht` | SCHLACHT | nein | ja | nein | ja | Zeit oder Teamabschuesse (Vorgabe 150) |
| `autoball` | AUTOBALL | nein | nur im Wagen | nein | ja | Tore oder Zeit, bei Gleichstand Verlaengerung |

Dazu seit 0.27 die **Lobby** (`lobby`): keine waehlbare Spielart, sondern
der Ort vor und zwischen den Runden (12b).

---

## 2. Grundentscheidungen

Vier Entscheidungen tragen alles Weitere. Wer eine davon umwirft, baut
etwas anderes.

### 2.1 Der Gastgeber rechnet alles

**FEST.** Ein Rechner hat die einzige echte Welt. Gaeste schicken nur, was
sie druecken, und bekommen zurueck, wo alles steht. Ein Gast simuliert
**nichts** - seine Figuren sind Attrappen, die an gemeldete Stellen gesetzt
werden.

**GRUND.** Kein Streit darueber, wer getroffen hat. Niemand kann durch eine
geaenderte Datei schummeln. Der Preis ist eine Verzoegerung von einem Hin-
und Rueckweg; im LAN sind das unter zwei Millisekunden.

**Die Folge, die man spuert:** Der Gast sieht seine eigene Figur mit
Verzoegerung. Es gibt **keine** Vorhersage (client-side prediction) und
**keine** Korrektur. Im LAN faellt das nicht auf, ueber das Internet waere
es unspielbar. Siehe 13.

### 2.2 Keine Threads

**FEST.** Die Steckdosen stehen auf nicht-blockierend, `select` mit
Zeitlimit 0, einmal je Bild wird nachgesehen, was angekommen ist.

**GRUND.** Ein Spiel hat ohnehin eine Schleife. Die zweite Schleife eines
Threads waere nur eine Quelle fuer Fehler, die man nicht nachstellen kann -
und nicht nachstellbare Fehler sind in einem Spiel mit festen Zeitschritten
das Letzte, was man will.

### 2.3 Eine JSON-Zeile je Nachricht

**FEST.** `json.dumps(...) + "\n"`, UTF-8, ueber TCP.

**GRUND.** Lesbar, mit blossem Auge zu pruefen, und der Zeilenumbruch loest
gleich das Problem, wo eine Nachricht aufhoert. Nicht das sparsamste
Format; bei acht Spielern im LAN ist Bandbreite kein Engpass.

**Wichtig:** TCP kennt keine Nachrichtengrenzen. Was als eine Zeile
losgeschickt wurde, kann in drei Stuecken ankommen, und drei Zeilen koennen
in einem Stueck ankommen. Beides passiert im LAN wirklich. Deshalb haelt
`Leitung` einen Puffer und schneidet an `\n`. Wer das vergisst, bekommt
`json.JSONDecodeError` unter Last - und nur unter Last.

### 2.4 Der Spielkern bleibt unangetastet

**FEST.** `entities.py`, `world.py` und `play.py` wurden fuer den
Mehrspieler so gut wie nicht geaendert (die zwei Ausnahmen stehen unten).
Wo etwas fehlte, wurde es umgangen:

* `Gegner.schritt()` liest `welt.held`. Statt das umzubauen, setzt
  `KampfGegner.schritt()` `welt.held` fuer die Dauer des Schritts auf sein
  eigenes Ziel und gibt es danach zurueck (`try/finally`).
* `Aufsammler` schaut nur auf `welt.held`. `KampfBeute` bringt seine eigene
  Abfrage ueber alle Kaempfer mit.
* Nachladen fuellt im Kern das Magazin randvoll. `Kaempfer.schritt()`
  verrechnet das **nachtraeglich** gegen den Vorrat, statt in den Kern
  einzugreifen.

**GRUND.** Genau dadurch liess sich der ganze Mehrspieler spaeter mit zwei
Reverts aus dem Hauptzweig nehmen, ohne dass am Spiel etwas fehlte.

**Zwei Ausnahmen, ab 0.17.0.** Die Rauchgranate und der Granatensturz
gehoeren zum Spiel, nicht zum Mehrspieler, und stehen darum im Kern:
`Rauchwolke` in `entities.py`, die Liste `welt.rauch` in `world.py`, das
Zeichnen in `render.py`. Der Mehrspieler schickt sie nur ueber die
Leitung. Wer ihn wieder herausnimmt, laesst beides stehen - es funktioniert
im Einzelspieler genauso.

---

## 3. Der Ablauf eines Bildes

Beide Seiten laufen in derselben Szene (`Gefecht`), unterschieden nur durch
`ist_gastgeber`.

**Gastgeber**, in dieser Reihenfolge (`_schritt_gastgeber`):

1. `annehmen()` - neue Gaeste hereinlassen.
2. Nachrichten holen: `hallo` -> `_dazu()` + `willkommen` zurueck;
   `ein` -> `_anwenden()`.
3. `gegangen()` - tote Leitungen wegraeumen, deren Kaempfer auf
   `lebt = False`.
4. Die eigene Eingabe auf die eigene Figur legen.
5. Wenn nicht vorbei: `_beute_nachlegen`, `_wellen`, `_zone`, `_runden`.
6. `_gegnerlast_zaehlen()`.
7. `welt.schritt(dt)` - der gewoehnliche Spielkern.
8. `_revive`, `_tote_abrechnen`, `_ende_pruefen`.
9. Alle `NETZ["takt"]` Sekunden: `_weltmeldung()` an alle.

**Gast** (`_schritt_gast`):

1. Nachrichten holen: `willkommen` -> Spielart uebernehmen;
   `welt` -> alles setzen; `ende` -> Endtafel.
2. Eingabe senden - entweder wenn `eingabe_takt` um ist **oder sofort**,
   wenn ein einmaliger Tastendruck wartet (siehe 12.1).

Ein Gast ruft `welt.schritt()` **nie** auf. Seine `welt.wesen` wird in
`_welt_uebernehmen` gesetzt:

```python
self.welt.wesen = [k for k in self.kaempfer.values() if k.lebt]
self.welt.neue = []
```

Alles andere (Gegner, Beute, Geschosse, Granaten) zeichnet er aus den
gemeldeten Punktlisten. Am Boden (Gegner, Beute, Geraete) geht das seit
0.34.235 fuer die Dauer eines Bildes ueber `FremdesBild` (`_fremde_wesen`)
durch dieselbe Zeichenfolge wie beim Gastgeber - vorher lag es immer ueber
den Figuren.

---

## 4. Das Protokoll, vollstaendig

**Seit 0.34.102 gehen Weltmeldungen als Aenderungen.** Die Felder unten
beschreiben die volle Meldung, wie das Spiel sie baut und liest. Auf der
Leitung (`netz.Leitung`) bekommt jeder Gast nur, was sich seit seiner
letzten Meldung geaendert hat (`"dl": 1`, siehe `netz.welt_aenderung`),
alle 300 Meldungen einmal alles, und jede Meldung traegt ihre Nummer `q`.
Seine Leitung setzt daraus wieder die volle Meldung zusammen
(`netz.welt_anwenden`). Sind mehr als `unterwegs_hoechstens` Meldungen
unbestaetigt unterwegs, faellt die naechste fuer diesen Gast aus; ihre
Ereignisse (`wirkung`) kommen mit der folgenden.

### 4.1 Gast -> Gastgeber

**`hallo`** - einmal beim Verbinden.

```json
{"t": "hallo", "name": "MEISTER"}
```

**`ein`** - der Eingabezustand, rund 30 Mal je Sekunde (bis 0.34.101: 60);
Tastendruecke gehen sofort hinaus. Seit 0.34.102 haengt die Leitung des
Gasts `wq` an: die Nummer `q` der letzten Weltmeldung, die er bekommen hat.

| Feld | Typ | Bedeutung |
| --- | --- | --- |
| `will` | `[x, y]` | Laufrichtung, laenger als 1 wird beim Gastgeber gekuerzt |
| `ziel` | `[x, y]` | Mauszeiger in Weltkoordinaten |
| `feuert` | bool | Feuertaste gehalten |
| `zielt` | bool | zweite Maustaste gehalten |
| `sprint` | bool | Sprinttaste gehalten |
| `nutzen` | bool | Nutzentaste **gehalten** (Treppe und Aufhelfen haengen daran) |
| `waffe` | int | gewuenschte Waffe, `-1` = keine Aenderung |
| `knoepfe` | Liste | einmalige Druecke seit dem letzten Paket: `nachladen`, `heilen`, `tracer`, `tracer_weit` |

**`loadout`** - seit 0.34.12, wenn der Gast sein Loadout im Menue
AUSRUESTUNG aendert. Der Gastgeber merkt es sich (`angemeldet`) und legt
es beim naechsten Einstieg an, nicht sofort.

```json
{"t": "loadout", "lo": {"name": "STURM", "waffen": ["sturm", "schrot"], "wuerfe": ["granate"]}}
```

`nutzen` ist bewusst **gehalten** und nicht **gedrueckt**: Aufhelfen
braucht Zeit. `knoepfe` ist bewusst eine Liste von Ereignissen - siehe
12.1, das ist der wichtigste Fehler des ganzen Zweigs.

### 4.2 Gastgeber -> Gast

**`willkommen`** - einmal je Gast. Die Spielart bestimmt **allein** der
Gastgeber; sonst spielen zwei Leute mit verschiedenen Regeln auf derselben
Karte.

```json
{"t": "willkommen", "id": 2, "name": "GAST",
 "modus": "huegel", "ende_art": "zeit", "ende_wert": 600.0, "knapp": false,
 "schutz": true, "medkits": 1, "medkit_spawn": true}
```

Die letzten drei sind die Schalter aus Abschnitt 7.7. Ein Gast stellt
nichts davon selbst - er uebernimmt, was hier steht.

**`welt`** - der ganze Zustand, `NETZ["takt"]` Mal je Sekunde. Kurze
Schluessel, weil das Paket oft geht.

Je Spieler in `spieler`:

| Kurz | Bedeutung | Kurz | Bedeutung |
| --- | --- | --- | --- |
| `i` | Nummer | `nl` | Nachladerest |
| `n` | Name | `fo` | Fokus (Scharfschuetze) |
| `p` | Position `[x, y]` | `zi` | zielt |
| `w` | Winkel | `tr` | Ziellinie an |
| `e` | Ebene | `tw` | Ziellinie verlaengert |
| `f` | Flughoehe im Sturz | `mk` | Medkits |
| `l` | Leben | `hr` | Heilrest |
| `b` | Waffenname | `sz` | Nahkampfschlag zeigen |
| `a` | Abschuesse | `wi` | wieder in x Sekunden |
| `d` | Tode | `ab` | am Boden |
| `v` | lebt | `br` | Bodenrest |
| `m` | Magazin | `rs` | Aufhelfstand 0..1 |
| `vo` | Vorrat | `tm` | **Mannschaft** (-1 = keine) |
| | | `ra` | **raus** (versus, diese Runde erledigt) |

Dazu global:

| Feld | Bedeutung |
| --- | --- |
| `rest` | Restzeit |
| `schuesse` | `[[x, y, winkel, ebene, name, flug], ...]` - Geschosse und Granaten. `flug` ist die Hoehe ueber der Zielebene: alles ueber 0 faellt gerade und wird beim Gast mit dem Massstab seiner eigenen Hoehe gezeichnet |
| `rauch` | `[[x, y, ebene, radius, alter], ...]` - Rauchwolken. Das Alter genuegt, die Dichte rechnet jede Seite daraus selbst |
| `beute` | `[[x, y, ebene, bild], ...]` |
| `gegner` | `[[x, y, winkel, ebene, art, lebensanteil], ...]` |
| `welle`, `pause`, `offen` | Wellenstand |
| `aus` | Runde vorbei |
| `tp` | **Teampunkte**, Liste |
| `zs` | **Ladestand des Kreises** je Mannschaft |
| `zh` | **wer den Kreis haelt**, -1 = niemand |
| `rn`, `rp` | **Runde**, **Rundenpause** |
| `st` | **Siegermannschaft**, -1 = keine |

**`ende`**

```json
{"t": "ende", "liste": [...], "gewonnen": true, "welle": 4,
 "sieger": 0, "teampunkte": [3, 1]}
```

### 4.3 Was **nicht** uebertragen wird

Einzelne Partikel: wo jeder Funke fliegt, wuerfelt jede Seite selbst.

**Geaendert in 0.34.235.** Bis dahin stand hier "Partikel, Huelsen,
Blutflecken, Staubwolken, Muendungsfeuer - entsteht bei jedem selbst". Das
stimmte nicht: der Gast rechnet keine Treffer und keine Schritte der anderen,
also entstand bei ihm nichts, und er sah weder Funken noch Huelsen noch Blut.
Jetzt meldet der Gastgeber den **Anlass** (Wirkung `p`: "hier eine Wolke aus
6 Funken"), hoechstens `K.NETZ["kleinkram_hoechstens"]` je Meldung und nur im
Umkreis `kleinkram_weite` um einen Gast. Gemessen: SCHLACHT 90 statt 86 KB/s,
PVE 12.2 statt 11.8. Bei Stau faellt `p` als Erstes weg.

---

## 5. Fraktionen - wer wen treffen kann

Die Trefferabfrage in `world.py` ueberspringt alles, was zur selben
Fraktion gehoert. Alle Spieler tragen von Haus aus `"mensch"`, koennten
sich also nie treffen. `_fraktion_fuer()` regelt das:

| Lage | Fraktion | Wirkung |
| --- | --- | --- |
| mit Mannschaften | `"team0"` / `"team1"` | Nebenmann sicher, Gegner nicht |
| `beute=True`, ohne Mannschaften | `"kaempfer<nr>"` | jeder gegen jeden |
| sonst (pve) | `"mannschaft"` | niemand trifft den anderen |

**Das ist die gesamte Freundfeuer-Logik.** Keine zusaetzliche Abfrage, kein
Schalter. Wer eine dritte Mannschaft will, aendert eine Zeile in
`TEAMS["namen"]` - Zuteilung, Faerbung und Punktetafel rechnen alle ueber
die **Laenge** dieser Listen.

---

## 6. Mannschaften

### 6.1 Zuteilung

**FEST.** `_team_fuer()` gibt den Neuen in die **kleinere** Mannschaft.

**GRUND.** Nicht abwechselnd: wer geht, hinterlaesst sonst eine Luecke, die
nie wieder gefuellt wird. Nach drei Verbindungsabbruechen steht es sonst
3 gegen 1, obwohl vier Leute da sind.

### 6.2 Einstiegsort

**FEST.** `_einstiegsort(team)` wuerfelt `NETZ["hoechstens"] * 6` freie
Punkte und bewertet sie:

```
wert = Abstand zum naechsten Gegner - 0.5 * Abstand zum naechsten eigenen Mann
```

Der beste gewinnt. Ohne Mannschaften genuegt der einfache Fall: der erste
Punkt, der weiter als `GEFECHT["abstand"]` (160 px) von allen weg ist.

**GRUND.** Weit weg von den Gegnern zaehlt, nahe bei den eigenen hilft.
Ohne den zweiten Teil faengt jede Versus-Runde damit an, dass beide
Mannschaften quer ueber die Karte zueinander laufen.

### 6.3 Farben

`TEAMS["farben"]` ist die **helle** Fassung, `TEAMS["dunkel"]` die dunkle.
`_farbe_fuer()` gibt der eigenen Mannschaft hell, der fremden dunkel. Am
Boden liegende sind immer rot.

Die eigene Figur traegt **auch** die Mannschaftsfarbe (sonst weiss man
nicht, wer zu wem gehoert) und bekommt zusaetzlich einen kurzen weissen
Strich ueber dem Namen: *das bist du*. In der Punktetafel steht vor dem
eigenen Namen ein `>`.

---

## 7. Die Spielarten im Einzelnen

### 7.1 pvp

Jeder gegen jeden, jede Figur eine eigene Fraktion. Der Gastgeber waehlt:
Ende nach **Zeit** (`GEFECHT["rundenzeit"]`, 300 s) oder nach
**Abschuessen** (`GEFECHT["abschuesse_ziel"]`, 20). Wer sich selbst
erledigt, zahlt einen Punkt drauf (`punkt_selbst = -1`).

Nach dem Tod steigt man nach `GEFECHT["wieder_nach"]` (3 s) wieder ein, mit
`GEFECHT["schutz"]` (2 s) Unverwundbarkeit.

### 7.2 pve

Alle eine Fraktion, Wellen von Gegnern. Kein Ende nach Zeit - die Runde
endet, wenn **niemand mehr steht**.

Wer faellt, **stirbt nicht**, sondern liegt am Boden: `lebt` bleibt `True`,
damit die Figur weiter gezeichnet wird und ansprechbar bleibt. Am Boden
kriecht man mit `REVIVE["kriechen"]` (35 %) Tempo und kann nichts nutzen.

**Nach jeder Welle steht wieder jeder auf.** Das ist der Ausgleich dafuer,
dass eine Runde sonst mit dem ersten Fehler kippt.

### 7.3 pvpve

Wellen **und** jeder gegen jeden. Endet wie pvp. Kein Aufhelfen - wer
faellt, steigt wieder ein.

### 7.4 team - Deathmatch mit zwei Mannschaften

**FEST.** Abschuesse zaehlen doppelt: einmal fuer den Schuetzen
(Punktetafel) und einmal fuer die Mannschaft (Kopfzeile). Ende nach Zeit
oder nach `GEFECHT["team_abschuesse"]` (30).

Kein Aufhelfen, Wiedereinstieg wie in pvp. Das ist die **schnellste** der
drei Mannschaftsarten und die, in der man am wenigsten falsch machen kann.

### 7.5 versus - ein Leben je Runde

**FEST.**

* Ein Leben je Runde. Wer faellt, liegt am Boden.
* Aufhelfen **nur durch die eigene Mannschaft** (`_darf_helfen`).
* Wer am Boden die Zeit ausreizt, ist fuer die Runde **raus** (`raus`).
* Eine Runde ist zu Ende, wenn eine Mannschaft **niemanden mehr auf den
  Beinen hat**. Am Boden zaehlt noch als stehend - solange jemand
  aufhelfen kann, ist die Runde nicht entschieden.
* Fallen alle gleichzeitig, bekommt niemand den Punkt.
* `VERSUS["runden_bis"]` (3) Rundensiege entscheiden das Gefecht.
* Zwischen zwei Runden `VERSUS["pause"]` (5 s), danach stehen alle wieder
  auf neuen Plaetzen mit vollem Magazin.

**Eigene Zeiten:** am Boden `VERSUS["boden_zeit"]` (20 s statt 45),
Aufhelfen `VERSUS["revive_dauer"]` (4 s statt 3). Die Zeiten stehen am
`Kaempfer`, nicht fest im Code - deshalb kann versus andere haben als pve.

**GRUND fuer kuerzer am Boden:** In pve soll eine Welle zu schaffen sein,
da sind 45 s richtig. In versus wuerde eine Runde damit stehen bleiben:
zwei Leute liegen, niemand kann hin, alle warten. **GRUND fuer laengeres
Aufhelfen:** Aufhelfen ist in versus die staerkste Handlung im Spiel - sie
nimmt der anderen Mannschaft einen sicheren Rundensieg wieder weg. Sie
muss teuer sein.

**Solange eine Mannschaft leer ist, faengt keine Runde an.** Ohne das waere
jede Runde in dem Augenblick entschieden, in dem sie beginnt - der
Gastgeber allein haette in drei Sekunden gewonnen.

### 7.6 huegel - der Kreis in der Mitte

Nach dem Vorbild der Hot Zone aus Brawl Stars.

**FEST.**

* Der Kreis liegt in der **Mitte der Karte**, auf Ebene `ZONE["ebene"]`
  (0), mit Radius `ZONE["radius"]` (96 px = sechs Kacheln).
* Die Mitte wird beim Start aus den Kartenmassen gerechnet, auf **beiden**
  Seiten gleich - der Gast bekommt sie nicht geschickt, er rechnet dieselbe
  Zahl aus.
* Wer drin steht, muss **leben, stehen** (nicht am Boden) und auf der
  **richtigen Ebene** sein.
* Wer die **Mehrheit** hat, laedt fuer seine Mannschaft.
* Bei **Gleichstand laedt niemand** - auch nicht, wenn beide viele Leute
  drin haben. Der Stand verfaellt dann mit `ZONE["verfall"]`.
* Tempo: `je_sekunde + je_kopf * (Vorsprung - 1)`, gedeckelt auf
  `hoechstens`.
* Wer `ZONE["bis"]` (100) erreicht, gewinnt.

| Lage | Vorsprung | laedt je Sekunde |
| --- | ---: | ---: |
| 1 gegen 0 | 1 | 7.0 |
| 2 gegen 1 | 1 | 7.0 |
| 2 gegen 0 | 2 | 9.5 |
| 3 gegen 1 | 2 | 9.5 |
| 3 gegen 0 | 3 | 12.0 |

**GRUND.** Es zaehlt der **Vorsprung**, nicht die Kopfzahl: wer den Kreis
gegen Widerstand haelt, soll nicht schneller sein als der, der ihn leer
vorfindet. Und der Gleichstand macht den Kreis zu dem Ort, an dem man sich
trifft, statt ihn abwechselnd leerzuraeumen: wer allein hineinlaeuft laedt
schnell, wer auf Widerstand trifft muss ihn erst wegraeumen. Bei voller
Ladung dauert eine Runde allein rund 14 Sekunden - deshalb ist die
Anzeige zweifarbig und der Verfall langsam (1.2/s): ein Vorsprung ist
etwas wert, aber nie endgueltig.

**Seit 0.27** stellt der Gastgeber die **Haltezeit** ein (10 bis 180 s,
Vorgabe 15; allein und ohne Gegenwehr gerechnet) und ob der Fortschritt
**verfaellt**. Rate und Verfall werden aus der Haltezeit hochgerechnet
(`zone_faktor`), im selben Verhaeltnis - sonst waere bei drei Minuten ein
kurzer Ausfall mehr wert als eine Minute im Kreis. Gemessen: 15,1 s bei
15, 60,0 s bei 60.

### 7.6b schlacht - links gegen rechts (seit 0.34.95)

Gewuenscht, ein wenig nach Battlefront: eine grosse Karte, keine Phasen.

**FEST.**

* Jede Seite steht von Anfang an mit `JE TEAM` Kaempfern da (Regel
  `schlacht_seite`, Vorgabe `SCHLACHT["je_seite"]` = 24, 12 bis 30). Fehlen
  Menschen, stehen sofort Bots (`bots_soll`); die Regeln zum Auffuellen
  gelten hier nicht.
* Die **Basis** einer Seite ist ihr Rand der Karte: ROT links, BLAU rechts,
  je `SCHLACHT["basis_x"]` der Breite vom Rand (`_schlacht_punkte`, mit
  eigenem Zufall, also bei derselben Karte immer dieselbe). Dort steigt man
  ein (`spawn_umkreis`).
* Jede Basis bekommt ihre **Fahrzeuge** (`SCHLACHT["fahrzeuge"]`: Panzer,
  Panzerwagen, zwei Buggys); ein Wrack kommt an der Basis seiner Seite
  wieder. Die Fahrzeuge aus der Karte bleiben weg - sie stehen nicht gleich
  verteilt.
* `fahrer_je_seite` Bots jeder Seite duerfen fahren (sonst fahren Bots
  nicht), `panzerjaeger_je_seite` tragen Panzerabwehr.
* **Vorstoss:** wer keinen Gegner im Blick hat, zieht erst zur **Mitte**,
  von dort - oder wenn er schon weiter ist - zur **Basis der anderen**
  (`Gefecht.vorstoss_ziel`), zu Fuss wie im Fahrzeug. Die Ziele sind wenige
  feste Punkte je Ort, damit sich die Bots die Wegfelder teilen.
* Gespielt wird nach Abschuessen fuer die Seite (Vorgabe 150) oder nach Zeit.

**Panzerwagen als Truppentransporter.** Faehrt ein Kamerad, sitzen bis zu
`PANZERWAGEN["plaetze"]` (4) Spieler mit E hinten auf - in jeder Spielart,
Bots nicht. Wer aufsitzt, ist nicht zu treffen und faehrt mit; E steigt ab.
Geht der Wagen hoch, fallen alle herunter und bekommen `fahrer_schaden` ab.

**Funkgeraet.** Faehrt ein Bot, funkt der Wagen sichtbar (Wellen ueber der
Antenne, `FAHRZEUG_FUNK`), fuer alle - bis er aussteigt.

**Krad und Jagdpanzer (seit 0.34.107).** Jede Basis bekommt ein Krad dazu
(`SCHLACHT["fahrzeuge"]`); im Nachschub gibt es `krad` (3 Punkte) und
`jagdpanzer` (10). Das Krad hat einen Beifahrer (E, ein Platz), der mit seiner
eigenen Waffe schiesst; Fahrer und Beifahrer sind nicht geschuetzt. Der
Jagdpanzer ist nur fuer Menschen. Plan und Entscheidungen: `docs/FAHRZEUGE.md`.

### 7.6c Bots, Gegner auf der Minikarte, kaputte Buggys (seit 0.34.18)

**Bots** (`dustfront/bots.py`, `K.BOTS`). Gemeldet: "optionale schwache
bots ... die gleichmaessig die teams auffuellen und objectives machen ...
keinen aimbot bzw unfaire Vorteile".

**FEST.**

* Regel `bots`: wie viele Spieler es insgesamt sein sollen (0 = aus), nur
  in Spielarten mit `beute` (pvp, pvpve, team, versus, huegel), nie in
  der Lobby. Mit Mannschaften je Mannschaft `ceil(Zahl / 2)`, mindestens
  so viele, wie Menschen darin sind. Nachgezaehlt wird jede Sekunde und
  sofort, wenn ein Mensch dazukommt (`_bots_fuehren`); zur neuen Runde
  gehen alle Bots und die neue stellt ihre auf, nachdem die Menschen
  eingeteilt sind.
* Ein Bot ist ein `Kaempfer` mit Nummer ab `nummer_ab` (100), `ist_bot`
  und einem `BotHirn`. Er hat keine Leitung: an ihn geht nichts hinaus,
  Spielerkosmetik zaehlt ihn nicht mit, und `sichtbar_fuer_jemanden`
  (Zombies umsetzen, Buggys neu aufstellen) fragt nur Menschen.
* Er schickt je Schritt eine Eingabemeldung wie ein Gast, und der
  Gastgeber legt sie mit `_anwenden` an. Er kann nur, was diese Meldung
  kann - und dort ist ihm das Einsteigen in Buggys gesperrt.
* Loadout zu jedem Leben neu gewuerfelt (`bot_loadout`), ohne C4; bei
  "eines fuer alle" das vorgegebene, C4 durch eine andere Wurfwaffe
  ersetzt. Raketenwerfer hebt er nicht auf.
* Kein Buchen, keine Bestenliste (`bot` in der Endliste), Abschuesse an
  ihm zaehlen wie jeder andere.

**Wie er spielt.** Wahrnehmen alle `takt` (0,1 s): Gegner auf seiner
Ebene, in `sicht`, mit `Welt.sicht_frei` und nicht im Rauchkern; dazu
Schuesse in `gehoer` (ungefaehrer Ort) und wer ihn zuletzt getroffen hat.
Zielen: Reaktionszeit, Drehtempo `dreh`, Zielfehler von `fehler_start` auf
`fehler_min` ueber `fehler_abbau`, auf die Stelle, an der der Gegner jetzt
steht - kein Vorhalten. Feuerstoesse mit Pausen, oft im Stehen. Bewegen:
Wunschabstand je Waffe, seitliches Ausweichen; Wege ueber das Wegenetz der
Zombies (`wege.py`) samt Treppen und Aufzuegen (E nur auf dem Feld). Nie
in ein Loch, und wer haengt, weicht aus. Aufgaben: HUEGEL der Kreis, VERSUS
aufhelfen, sonst Kreise, Seite der anderen und Zufall; nur mit
`gegner_karte` auch, wo die Minikarte Gegner zeigt.

**GRUND.** Gemessen (`tests/test_spiel.py`): erster Schuss nach der
Reaktionszeit, nie schneller als `dreh`, gegen einen Stehenden rund die
Haelfte Treffer, gegen einen, der quer laeuft, kaum welche.

**Gegner auf der Minikarte.** Regel `gegner_karte`: feindliche Spieler und
Bots als rote Punkte. Eine Regel des Gastgebers und keine Vorliebe, damit
alle dasselbe sehen.

**Kaputte Buggys.** Der Wagen ist seit 0.34.18 ein Ziel (`trefferbar`);
wer drinsitzt, ist es so lange nicht, der Wagen reicht jeden Treffer an
ihn weiter (dort 70 %, ausser von den eigenen Leuten). Bei null Leben:
Explosion (Schaden im Umkreis), der Fahrer kommt heraus und bekommt
`fahrer_schaden`, das Wrack brennt `wrack_zeit`, `neu_nach` spaeter steht
ein neuer Wagen auf Ebene 0, weit weg von allen und moeglichst ausser
Sicht (`_fahrzeuge_erneuern`). Zur neuen Runde stehen wieder die Wagen
aus der Karte, alle heil.

---

### 7.6d autoball - Rocket League von oben (seit 0.34.232)

Gemeldet: "man soll mit den Autos quasi Rocket League in 2D spielen
koennen ... auch wenn zwei Autos an den extrem grossen Ball von zwei
verschiedenen Seiten ranfahren, soll er nicht irgendwie durch die
durchgehen". Code in `dustfront/autoball.py`, Werte in `K.AUTOBALL`.

**FEST.**

* Nur auf der Karte **ARENA** (`karten/arena.txt`, `regeln._karten`). Die
  offenen Spielarten bieten sie wie jede Karte an, dort ohne Ball. Der Kartenkopf sagt, wo Ball
  (`ball: M`), Anstossplaetze je Mannschaft (`anstoss_0: R`,
  `anstoss_1: T`) und Torraeume (`tor_0`, `tor_1`, Kacheln, einschliesslich)
  liegen. ROT verteidigt `tor_0` (links).
* Jeder Kaempfer bekommt einen **eigenen Buggy** (`besitzer` = seine
  Nummer), auch wer mitten im Spiel dazukommt; wer geht, nimmt ihn mit.
  Aussteigen geht nicht, die Feuertaste ist der **Boost**.
* Ein **Tor** zaehlt, wenn der Ball **ganz** im Torraum liegt. Gutgeschrieben
  wird dem letzten Spieler der treffenden Mannschaft, der den Ball
  beruehrt hat (`Ball.zuletzt`, `vorletzt`); ein Eigentor zaehlt fuer die
  Mannschaft, aber fuer keinen Schuetzen. Tore je Spieler stehen in
  `tore_von` - **nicht** in der Statistik des Kontos (dort gibt es keine
  Spalte dafuer, und eine neue haette alle alten Runden schief gemacht).
* Nach einem Tor `tor_pause` (3 s) Jubel, dann **Anstoss**: Ball in die
  Mitte, jeder an seinen Platz (die naechsten Marken zuerst, nach
  Spielernummer), `anstoss` (3 s) Countdown, waehrenddessen steht alles.
  Die Uhr laeuft nur, solange gespielt wird.
* Ende: `tore` (Regel, Vorgabe 5, 0 = nur die Zeit) oder die Spielzeit
  (`ende_wert`, Vorgabe 300 s). Gleichstand nach der Zeit: **Verlaengerung**,
  neuer Anstoss, das naechste Tor entscheidet.

**Die Stoesse (`Spielfeld`).** Der Gastgeber rechnet sie nach dem
Weltschritt, wenn die Wagen schon gefahren sind, und vor dem Nachziehen der
Fahrer.

1. Wagen an Wagen: je drei Kreise entlang der Laengsachse, Impuls mit
   Drehung, Lage halb und halb (kann einer nicht, der andere alles).
2. Der Ball wird in **Teilschritten** von hoechstens `teilschritt` (4 px)
   bewegt. Je Teilschritt bis zu `durchgaenge` (8) Durchgaenge: Ball an
   Wand (feste Kacheln und Loecher; die Wand gibt nie nach), Ball an jedem
   Wagen (Wagen als gedrehtes Rechteck 50 x 30, Lage nach Masse
   aufgeteilt, nur wohin der Wagen passt).
3. Was danach noch ueberlappt (`rest_ueberlapp`), **klemmt**: dann weicht
   der Wagen ganz, und kann er das nicht, geht er an seine Stelle vom
   Anfang des Schritts zurueck. Zuletzt noch einmal die Waende.

**GRUND.** Ein Wagen ist 30 px breit, der Ball hat 44 px Radius. Damit
seine Mitte auf die andere Seite eines Wagens kaeme, muesste er in einem
Teilschritt ueber 59 px tief eindringen - er dringt hoechstens 4 ein, plus
die gut 3 px, die ein Wagen je Schritt mit Boost faehrt. Durchtunneln geht
damit schon geometrisch nicht. Der Loeser sorgt dafuer, dass auch keine
Ueberlappung stehen bleibt: gemessen hoechstens 0,14 px, mit sechs wild
fahrenden Wagen ueber 25 s (`tests/test_spiel.py`, Abschnitt Autoball).

Stoesse sind Impulse mit der Drehung des Wagens am Beruehrpunkt (Masse
2,5 : 1, Abprall 0,6) und etwas Reibung: wer den Ball mit der Ecke trifft,
schiebt ihn schraeg und dreht sich selbst ein wenig. Ein Stoss mit Vollgas
schiesst den Ball schneller weg, als der Wagen faehrt.

**Beim Gast.** Er bekommt Ball und Stand mit der Weltmeldung (`ball`,
`ab`) und den Boost je Buggy in `fahrzeuge`. Er rechnet nichts davon
nach; das Rollen des Musters und die Torfunken macht er aus der
gemeldeten Bewegung und dem steigenden Stand selbst - beides nur Bild.

---

**Beim Gast (seit 0.34.232).** Der eigene Wagen wird hier nicht
vorhergesagt und seine Fahrt nicht gepuffert (`Gefecht._fahrer_zustand`
meldet `fest`, `GastTeil._am_steuer_gepuffert`): Boost, Ball und die anderen
Wagen schieben mit, und das rechnet nur der Gastgeber. Der Ball gleitet
zwischen zwei Meldungen wie die Wagen (`Buggy.netz_gezeigt`).

**Bots** stehen in der Lobby nicht zur Wahl; nur der Match-Test im
Testmodus laesst welche fahren (`AutoballTeil._ab_bots_steuern`).

### 7.7 Was der Gastgeber sonst noch stellt

**Seit 0.27 steht jede Regel in `regeln.py`** und wird in der Lobby auf
einer Tafel eingestellt, nicht mehr im Terminal (12b). Die Kommandozeile
geht weiter und belegt die erste geplante Runde vor. Neu dazu:
SCHWIERIGKEIT und BOSSE (alles mit Wellen), EINES FUER ALLE (ein Loadout
des Gastgebers fuer jeden), HALTEZEIT und VERFALL (huegel), HOECHSTDAUER
(versus, huegel).

Die Schalter von 0.19, die zu jeder Spielart gehoeren. Alle stehen im
`willkommen`, keiner ist beim Gast einstellbar.

| Schalter | Kommandozeile | Wirkung |
| --- | --- | --- |
| Knappe Munition | `--knapp` | Vorrat ausserhalb des Magazins, Nachschubkisten alle 18 s |
| Einstiegsschutz | `--kein-schutz` schaltet ihn ab | `GEFECHT["schutz"]` Sekunden unverwundbar nach jedem Einstieg |
| Medkits beim Einstieg | `--medkits N` | 0 bis 9, Vorgabe 1 |
| Medkits auf der Karte | `--keine-medkits` schaltet sie ab | sonst alle 12 s eines, hoechstens 4 gleichzeitig |

**Einstiegsschutz.** Gegen Spawnkilling: wer gerade erst eingestiegen ist,
soll nicht von jemandem erledigt werden, der schon zielt. Er ist sichtbar -
ein Ring um die Figur, der mit der Restzeit kleiner wird. **GRUND fuer den
Ring:** ohne ihn sieht man nur, dass Treffer nichts tun, und haelt es fuer
einen Fehler.

Abschaltbar, weil man ihn auf einer kleinen Karte auch ausnutzen kann: man
laeuft geschuetzt ins Gefecht. Bei zweien lohnt sich das Abschalten, bei
sechsen nicht.

**Medkits.** Dieselbe Idee wie die knappe Munition: ohne Nachschub zaehlt,
was man beim Einstieg dabei hat, und ein Treffer wiegt schwerer. Wer
`--medkits 0 --keine-medkits` setzt, spielt eine Runde ohne jede Heilung -
das ist die haerteste Einstellung und fuer `versus` die interessanteste.

Aufheben bleibt bei `MEDKIT["hoechstens"]` (3) gedeckelt, auch wenn man mit
mehr einsteigt.

---

### 7.8 Das Pausenmenue

**FEST.** Esc macht einen Deckel **in** der Szene auf, keine eigene Szene
darueber.

**GRUND.** Eine geschobene Szene haelt das Gefecht an. Beim Gastgeber
heisst das: jeder Gast friert ein, solange einer ins Menue schaut. Hier
laeuft die Welt weiter, nur die eigene Eingabe ist stillgelegt - und das
Gefecht bleibt rechts neben der Spalte sichtbar. Das ist keine Kosmetik,
sondern eine Warnung: wer hier steht, steht auch in der Welt und kann
erschossen werden.

**Aussehen (seit 0.32, nach Helldivers 2).** Eine dunkle Spalte am
linken Rand, die Eintraege klappen nacheinander von links auf (je 30 ms
versetzt, `ui.aufklappen`), rechts eine Tafel: Spielart, Karte, Spieler,
Zeit oder Punkte, **die naechste Runde**, beim Gastgeber die Adresse, und
darunter in einem Satz, was der gewaehlte Eintrag tut. Das Pausenmenue im
Einzelspieler (`menues.Pause`) sieht genauso aus (`ui.spalteneintrag`).

**Maus.** Zeigen waehlt, Linksklick loest aus, Rechtsklick geht zurueck
wie Esc, das Rad blaettert. Im Menue gehoert die Maus allein dem Menue:

* kein Zoom am Rad,
* **kein Zielen** - das Ziel bleibt, wo es beim Aufmachen war
  (`_ziel_zuletzt`). Vorher drehte sich die Figur fuer alle sichtbar mit,
  waehrend man ueber die Eintraege fuhr;
* **kein Schuss nach WEITER**: der Klick auf WEITER haelt die linke
  Taste noch, wenn das Menue zugeht. `_feuer_sperre` haelt das Feuer
  zurueck, bis beide Maustasten einmal oben waren.

**Eintraege.** Seit 0.32 nur noch Taten, keine Regelzeilen mehr. Bis dahin
stand beim Gastgeber jede Regel der Runde hier, beim Huegel neunzehn
Zeilen - dieselben, die auch die Rundentafel stellt. Jetzt stellt man die
naechste Runde an einer Stelle ein:

| Eintrag | Wer | Wirkt |
| --- | --- | --- |
| WEITER | alle | |
| RUNDE STARTEN (MIT / OHNE KOSMETIK) | Gastgeber, Lobby | sofort |
| NAECHSTE RUNDE EINSTELLEN / ANSEHEN | alle | oeffnet die Tafel (12b) |
| RUNDE NEU STARTEN | Gastgeber, Runde | sofort, setzt alles zurueck |
| TEAMS UND BOTS (bis 0.34.25 MANNSCHAFTEN) | Gastgeber, Lobby und Runden mit PVP-Anteil | in der Lobby fuer die naechste Runde, sonst **sofort** |
| AUSRUESTUNG, KONTO, EINSTELLUNGEN | alle | Szene darueber |
| ANDERER LOBBY BEITRETEN | Lobby | Lobbysuche (12g) |
| LOBBY / GEFECHT VERLASSEN | Gast | in die eigene Lobby (12g) |
| GEFECHT VERLASSEN | Gastgeber, Runde | alle zurueck in die Lobby |
| SPIEL BEENDEN | alle | zu, bzw. zurueck ins Hauptmenue |

**Warum die Regeln erst zur naechsten Runde gelten:** mitten im Gefecht
die Spielart zu wechseln hiesse, Fraktionen, Punkte und Einstiegsplaetze
unter laufenden Kugeln umzubauen. Die Mannschaftseinteilung ist die eine
Ausnahme, weil ihr Zweck das Gegenteil ist: der Gastgeber greift ein,
*weil* es gerade ungleich steht.

**FEST: Eintraege, die etwas tun, reagieren nur auf Enter.** Ein Pfeil auf
"GEFECHT VERLASSEN" haette sonst die Runde beendet - im Test gefunden,
bevor es jemandem passiert ist.

Der Neustart geht als Nachricht `neustart` an alle Gaeste. Es ist
dieselbe Nachricht wie das `willkommen`, nur mit `id = -1`: die eigene
Nummer bleibt dann, wie sie war.

---

### 7.9 Ueber das Internet

**Seit 0.34.261: feste Tunnel zuerst.** Der Weg darunter (Quick Tunnel) braucht
seit Dezember 2026 oft 10 bis 20 Minuten, bis jemand hereinkommt. Darum leiht
sich die Lobby zuerst einen festen Tunnel (`feste_tunnel.FesterTunnel`):

    Lobby auf 127.0.0.1:P <- WsTor <- cloudflared (TUNNEL_TOKEN) <- Vermittler /CODE <- Gast (WebSocket)

* `POST /api/oeffnen` {code, port} -> {nr, marke, schluessel}. `marke` ist der
  Schluessel des Tunnels fuer cloudflared, `schluessel` weist die Leihe nach.
  `POST /api/halten` alle 60 s, `POST /api/schliessen` am Ende; ohne Meldung
  laeuft die Leihe nach 150 s ab. Antwort 410 heisst: weg, neu leihen.
* `GET /da/CODE` (seit 0.34.262 als WebSocket, wie ein Gast) ist die Probe des Gastgebers: erst wenn sie von draussen bis
  zu ihm durchkommt, gilt die Lobby als `bereit` und `erreichbar`.
* `GET /CODE` mit `Upgrade: websocket` ist der Beitritt. Die Spieldaten laufen
  am Vermittler vorbei; ein Beitritt zaehlt dort als eine Anfrage.
* Geht etwas davon nicht, uebernimmt nach hoechstens `start_frist` Sekunden
  `online.Tunnel`, also alles, was hier folgt. Am Code sieht man, welcher Weg
  es ist: zwei deutsche Woerter (`feste_tunnel.WOERTER`) oder vier englische.
  Die zwei Woerter sind nur die Schreibweise (seit 0.34.263): auf dem Netz
  heisst der Code `wolf-kaktus-dust-front` (`feste_tunnel.ANHANG`).

**Seit 0.34.13: der Online-Code.** Gewuenscht: "nicht nur ueber LAN
spielen ... keine Einstellung am Router und kein Dialog der
Windows-Firewall". Beides loest dasselbe aus - jemand lauscht nach
draussen. Also lauscht niemand mehr nach draussen:

    Gastgeber                                                         Gast
    Lobby auf 127.0.0.1:P <- cloudflared tunnel -> Cloudflare <- cloudflared access tcp
                                                                 auf 127.0.0.1:Q <- Spiel

* Die eigene Lobby lauscht nur auf **127.0.0.1** (`netz.Gastgeber(...,
  nur_lokal=True)`). Daran fragt Windows nie nach.
* `online.Tunnel` startet `cloudflared tunnel --protocol http2 --url
  tcp://127.0.0.1:P`. Cloudflare vergibt einen Quick Tunnel
  `thermal-underlying-providers-toe.trycloudflare.com` (die Woerter waehlt
  Cloudflare, englisch) - die vier Woerter sind der
  **Code**. Bereit ist er, wenn cloudflared "Registered tunnel connection"
  schreibt. `--protocol http2` statt QUIC, weil eine UDP-Steckdose, auf der
  Antworten ankommen, unter Windows die Firewall-Abfrage ausloesen kann.
* Der Gast gibt den Code unter LOBBY BEITRETEN ein. `online.Zugang` startet
  `cloudflared access tcp --hostname CODE.trycloudflare.com --url
  127.0.0.1:Q`, wartet auf "Start Websocket listener" und verbindet das
  Spiel ganz gewoehnlich mit 127.0.0.1:Q. **Ab da ist es dieselbe Leitung
  wie im LAN** - dasselbe Protokoll, derselbe autoritative Gastgeber.
* Beide Seiten bauen nur ausgehende Verbindungen auf (Cloudflare, Port 7844
  und 443). Das geht durch jeden Heimrouter, auch hinter Mobilfunk.
* Das Programm (Fassung 2026.10.0, Apache 2.0) laedt das Spiel seit
  0.34.150 beim ersten Spiel ueber das Internet vom offiziellen Release
  (`online.Lader`, Windows amd64, macOS arm64/amd64, Linux amd64/arm64) -
  vorher lag es fuer drei Systeme in `tools/cloudflared` bei (58 MB). Datei
  und Programm werden mit den Pruefsummen aus `K.ONLINE` verglichen, dann
  liegt es im Datenordner; weil das Spiel und kein Browser schreibt, traegt
  es keinen "aus dem Internet"-Vermerk, SmartScreen und Gatekeeper halten
  es nicht an. Waehrenddessen warten `Tunnel` und Zugang im Zustand
  "laedt", das Ladebild (`ladebild.py`) zeigt den Fortschritt, ESC bricht
  ab. Ein installiertes cloudflared geht vor. Die Pruefungen setzen
  `DUSTFRONT_OHNE_LADEN`, damit nie etwas aus dem Netz kommt. Unter Windows haengt es in
  einem Job-Objekt mit KILL_ON_JOB_CLOSE: stuerzt das Spiel ab, endet
  cloudflared mit. `DUSTFRONT_CLOUDFLARED` zeigt auf ein anderes Programm
  (die Pruefungen nehmen `tests/attrappe_cloudflared.py`).
* **"Verbunden" heisst nicht "erreichbar"** (seit 0.34.254). Den Namen eines
  neuen Tunnels traegt Cloudflare getrennt ein, seit Dezember 2026 oft erst
  Minuten spaeter (cloudflared, Issue 1835). `online.Namenswache` fragt
  danach; bis dahin ist `Gastgeber.erreichbar` falsch, die Lobby haengt nicht
  in der Serverliste, und ein Gast mit dem Code wartet (`GeduldigerZugang`).
* Der Code bleibt, solange das Spiel laeuft: schliesst die Lobby, wird ihr
  Tunnel nur abgestellt, und die naechste auf demselben Port nimmt ihn wieder
  (seit 0.34.254, `online.abstellen`). Nach einem Neustart des Spiels ist er
  neu. Bricht der Tunnel ab, startet er nach
  `ONLINE["neustart_nach"]` Sekunden neu, hoechstens dreimal hintereinander.
* Fehler stehen statt des Codes da, in Worten: CLOUDFLARE NICHT
  ERREICHBAR, LOBBY NICHT ERREICHBAR - CODE FALSCH ODER ZU, ... Ein
  falscher Code fuehrt zurueck in die eigene Lobby, mit dem Grund.

**Was nicht geprueft werden konnte:** der Weg ueber Cloudflare selbst. Die
Pruefungen laufen mit einer Attrappe, die dieselben Aufrufe und Zeilen hat
und lokal weiterreicht; das echte cloudflared wurde nur bis zur Vergabe des
Codes ausprobiert (der Rechner, auf dem gebaut wurde, kam nicht weiter ins
Netz). Erster echter Versuch: zwei Rechner, verschiedene Netze.

**Das LAN** ist seitdem ein Schalter: EINSTELLUNGEN > NETZ > IM LAN
SICHTBAR. Erst damit lauscht die Lobby auf allen Netzkarten, und erst
damit gibt es Ansager und Sucher (lan.py) - und die Firewall-Abfrage.
Beide Schalter gelten sofort (`Gefecht.netz_umstellen`): die lauschende
Steckdose wird auf demselben Port getauscht, wer drin ist, bleibt drin.

Der alte Weg (bis 0.34.12 der einzige) folgt, er geht weiter:

**FEST.** `--online` aendert am Spiel **nichts**. Es ist dieselbe Leitung,
dasselbe Protokoll, derselbe autoritative Gastgeber - nur von weiter her.
Der einzige Unterschied liegt davor: der Port muss durch den Router.

Dafuer gibt es genau drei Wege, und nur zwei davon sind ohne eigenen
Server zu haben:

| Weg | Geht das? |
| --- | --- |
| Von Hand im Router freigeben | Immer - aber jeder muss es selbst tun |
| **UPnP**: der Router macht es auf Bitte selbst | Oft. `dustfront/upnp.py` |
| Server in der Mitte, der beide verbindet | Ueberall - braucht einen Rechner, der laeuft. **Gibt es hier nicht.** |

Also UPnP mit Handarbeit als Rueckfall. Drei Schritte, alle mit
Bordmitteln: M-SEARCH per UDP an 239.255.255.250:1900, die genannte
Beschreibung als XML holen, dann `AddPortMapping` per SOAP. Dazu
`GetExternalIPAddress` - die oeffentliche Adresse kommt damit **vom
Router**, nicht von einer fremden Seite im Netz.

**Jeder Fehler endet in upnp.py**, nicht im Gefecht: kein Router,
abgelehnte Freigabe, Zeitueberschreitung - die Runde laeuft trotzdem, nur
eben im eigenen Netz. Und die Freigabe wird beim Beenden wieder
zurueckgenommen; wer das vergisst, hinterlaesst eine offene Stelle bis zum
naechsten Neustart des Routers.

**Kennwort.** Ein Port im Internet steht jedem offen, der die Adresse
kennt. `--passwort` prueft im `hallo`; wer nicht passt, bekommt
`abgelehnt` und die Leitung wird geschlossen, ohne dass ein Platz belegt
oder ein Name uebernommen wird. Das Kennwort wird wie ein Name gesaeubert
(Grossbuchstaben, Ziffern, `-` und `_`), damit man es am Telefon vorlesen
kann.

**OFFEN, und das ist der Punkt, an dem man ehrlich sein muss:** ueber das
Internet ist die Verzoegerung so gross wie die Leitung. Der Gastgeber
rechnet alles, es gibt keine Vorhersage beim Gast (siehe 2.1) - ein Gast
sieht seine eigene Figur erst nach einem Hin- und Rueckweg. Im LAN sind
das zwei Millisekunden, ueber das Internet dreissig bis hundert. Zielen
folgt trotzdem sofort, das rechnet jeder bei sich (12.11). Wer das
Gefecht wirklich ueber das Internet spielen will, braucht als naechstes
eine Vorhersage fuer die eigene Bewegung - und das ist mehr Arbeit als
alles, was hier bisher steht.

---

## 8. Aufhelfen

| Schritt | Was passiert |
| --- | --- |
| Fallen | `am_boden = True`, `lebt` bleibt `True`, Leben auf 0, `boden_rest` laeuft |
| Helfen | Helfer haelt die Nutzentaste in `REVIVE["reichweite"]` (28 px), gleiche Ebene, gleiche Mannschaft |
| Fortschritt | `revive_stand += dt * Anzahl Helfer / revive_dauer` |
| Geschafft | `aufhelfen()`: `REVIVE["danach_leben"]` (40) Leben, `schutz` (2 s) |
| Abgebrochen | `revive_stand` sinkt wieder, `boden_rest` laeuft weiter |
| Zeit um | `Spieler.sterben()` - jetzt richtig tot |

**Zwei Helfer sind doppelt so schnell.** Das belohnt, wenn sich die
Mannschaft sammelt.

**Erst sammeln, dann anwenden.** `_revive` baut zuerst ein Woerterbuch
`{wem: wie viele Helfer}` und wertet es danach aus. Wuerde man beides in
einer Schleife machen, haengt das Ergebnis an der Reihenfolge im
Woerterbuch.

---

## 9. Wellen und Gegner-KI (pve, pvpve)

Ein Gegner aus dem Einzelspieler laeuft immer auf `welt.held` zu. Zu viert
waere das ein Rudel, das geschlossen auf denselben Mann zulaeuft, waehrend
die anderen drei in Ruhe zielen. `KampfGegner` waehlt selbst, nach drei
Regeln:

1. **Naehe zaehlt.** Der naechste ist der wahrscheinlichste.
2. **Gedraenge schreckt ab.** Jeder Gegner, der schon an einem Ziel haengt,
   macht es um `GEGNER_MP["gedraenge"]` (55 %) unattraktiver.
3. **Wer entschieden hat, bleibt dabei** - `ziel_haltezeit` (2.5 s). Ohne
   das wechselt ein Gegner bei jedem Schritt und zappelt auf der Stelle,
   sobald zwei Spieler gleich weit weg sind.

Bewertung (kleiner ist besser):

```
wert = Abstand
     + ebenen_strafe (420)  falls andere Ebene
     + boden_strafe  (900)  falls am Boden
wert *= 1 + Last * gedraenge
```

Wellengroesse:

```
anzahl = grund * (1 + je_welle * (Welle - 1)) * (1 + je_spieler * (Spieler - 1))
```

gedeckelt auf `hoechstens` (40). Ab Welle `brecher_ab` (3) sind
`brecher_anteil` (22 %) davon Brecher.

---

## 10. Darstellung

### 10.1 Der Kreis liegt **im** Boden, nicht darueber

**FEST.** `Renderer.welt_zeichnen()` nimmt einen zusaetzlichen Aufruf
entgegen:

```python
def welt_zeichnen(self, ziel, welt, kamera, alpha, blick_hoehe=None, boden=None)
```

`boden(flaeche, ebene, ecke)` laeuft je Ebene **nach** `ebene_zeichnen` und
**vor** `wesen_zeichnen`. `Gefecht._kreis_zeichnen` haengt sich dort ein
und ruft `Renderer.kreis_zone()`.

**GRUND.** Drei Dinge auf einen Schlag:

1. Die Figuren stehen sichtbar **auf** dem Kreis statt unter einem Schleier.
2. Auf den verkleinerten Tiefenflaechen stimmt der Kreis von selbst - dort
   ist die Flaeche groesser und wird hinterher als Ganzes verkleinert. Der
   Mehrspieler muss von Perspektive nichts wissen.
3. Abdunklung und Dunst der Ebene bekommt er geschenkt: von Ebene 2 aus
   sieht man den Kreis unten liegen, klein und im Dunst, genau wie den
   Boden drumherum.

`kreis_zone()` zeichnet: Flaeche mit `ZONE["fuellung"]` (34) Deckkraft,
pulsender Ring (`ZONE["puls"]`, 0.9 s je Schlag), und den Ladestand als
Bogen, **oben beginnend im Uhrzeigersinn**. Farbe ist die der haltenden
Mannschaft, sonst cremefarben.

### 10.2 Kopfzeile

**Seit 0.27 ersetzt durch `anzeige.py`** (12b). Die Tabelle bleibt als
Beschreibung dessen, was oben in der Mitte steht; die Adresse steht nur
noch in der Lobby und im Pausenmenue.

| Zeile | Wann |
| --- | --- |
| Spielart, Rolle, Adresse | immer, links oben |
| `WELLE n` | mit Gegnern |
| Uhr `m:ss` | ueberall ausser pve |
| `BIS n ABSCHUESSE` / `BIS n TEAMABSCHUESSE` | wenn nach Abschuessen gespielt wird |
| `ROT n : m BLAU` | mit Mannschaften |
| zwei Ladebalken + `ROT HAELT DEN KREIS` / `UMKAEMPFT` | huegel |
| `RUNDE n BIS 3 SIEGEN` / `NAECHSTE RUNDE IN n` / `WARTET AUF MITSPIELER` | versus |

In pve laeuft **keine** Uhr - die Runde endet, wenn alle liegen, eine Uhr
waere eine Zahl ohne Bedeutung.

### 10.3 Ueber den Figuren

Name in der Mannschaftsfarbe, darunter ein Lebensbalken. Am Boden zeigt der
Balken stattdessen den **Aufhelfstand** - wichtiger als das Leben, das
ohnehin null ist - und Helfer sehen `[E]`, aber nur, wenn sie ueberhaupt
helfen duerfen.

---

## 11. Alle Zahlen an einer Stelle

Alle stehen in `config.py`. **Keine Zahl im Code.**

### NETZ

| Name | Wert | Wirkung, wenn man dreht |
| --- | ---: | --- |
| `port` | 50505 | Standardport |
| `hoechstens` | 8 | mehr Gaeste = mehr Verkehr, das Paket waechst linear |
| `puffer` | 65536 | je Leseversuch |
| `hoechstzeile` | 262144 | laenger = Leitung gilt als kaputt (Schutz gegen Speicherfluten) |
| `wartezeit` | 5.0 s | Verbindungsversuch |
| `takt` | 1/60 s | Weltmeldung. Niedriger = ruckeliger beim Gast, sparsamer |
| `eingabe_takt` | 1/60 s | Eingabepakete |
| `namenslaenge` | 10 | die 5x7-Schrift kennt nur Grossbuchstaben |

### GEFECHT

| Name | Wert | Begruendung |
| --- | ---: | --- |
| `team_abschuesse` | 30 | zwei gegen zwei rund sechs Minuten |
| `rundenzeit` | 300 s | fuenf Minuten, eine Runde in einer Pause |
| `abschuesse_ziel` | 20 | pvp ohne Mannschaften |
| `wieder_nach` | 3.0 s | lang genug, dass der Tod weh tut, kurz genug, dass man nicht zusieht |
| `punkt_abschuss` | 1 | |
| `punkt_selbst` | -1 | wer sich selbst erledigt, zahlt drauf |
| `schutz` | 2.0 s | unverwundbar nach dem Einstieg, gegen Spawnkilling |
| `abstand` | 160 px | so weit weg wird eingestiegen |
| `medkit_takt` | 12 s | |
| `medkit_hoechstens` | 4 | |

### TEAMS / ZONE / VERSUS

| Name | Wert | Begruendung |
| --- | ---: | --- |
| `TEAMS["namen"]` | ROT, BLAU | Laenge bestimmt die Anzahl der Mannschaften |
| `ZONE["ebene"]` | 0 | unten, wo alle hinkommen |
| `ZONE["radius"]` | 96 px | sechs Kacheln - gross genug fuer ein Gefecht, klein genug zum Halten |
| `ZONE["bis"]` | 100 | allein rund 14 s |
| `ZONE["je_sekunde"]` | 7.0 | Grundtempo bei Vorsprung 1 |
| `ZONE["je_kopf"]` | 2.5 | Aufschlag je weiterem Kopf Vorsprung |
| `ZONE["hoechstens"]` | 18.0 | auch acht gegen null brauchen noch ueber 5 s |
| `ZONE["verfall"]` | 1.2 | langsam: ein Vorsprung soll etwas wert sein |
| `ZONE["fuellung"]` | 34 | Deckkraft. Hoeher = der Boden verschwindet |
| `ZONE["puls"]` | 0.9 s | ein ruhiger Kreis verschwindet im Boden |
| `VERSUS["runden_bis"]` | 3 | |
| `VERSUS["pause"]` | 5.0 s | |
| `VERSUS["boden_zeit"]` | 20 s | siehe 7.5 |
| `VERSUS["revive_dauer"]` | 4.0 s | siehe 7.5 |

### Einstieg und Heilung (0.17.0)

| Name | Wert | Begruendung |
| --- | ---: | --- |
| `GEFECHT["schutz_an"]` | True | Vorgabe, vom Gastgeber abschaltbar |
| `GEFECHT["start_medkits"]` | 1 | wie im Einzelspieler |
| `GEFECHT["start_medkits_hoechstens"]` | 9 | mehr laesst der Gastgeber nicht zu |
| `GEFECHT["medkits_spawnen"]` | True | abschaltbar, siehe 7.7 |

### RAUCH (0.17.0)

| Name | Wert | Begruendung |
| --- | ---: | --- |
| `radius` | 78 px | eine Tuer und ihr Umfeld, kein halber Raum |
| `dauer` | 14 s | lang genug, um einen Weg zu queren, zu kurz, um eine Stelle dauerhaft zuzustellen |
| `aufbau` | 0.9 s | sie zieht auf, statt dazustehen - wer sie wirft, kommt nicht sofort in Deckung |
| `abbau` | 2.4 s | sie verweht sichtbar, niemand wird ueberrascht |
| `korn` | 3 px | Aufloesung der Wolke, im Massstab der Kacheln daneben |
| `gitter` | 17 px | Maschenweite der groben Lage; die feine ist halb so gross |
| `kern` | 0.70 | bis hierhin deckt sie voll - und verbirgt auch Namen |
| `schwelle` | 0.30 | ab dieser Dichte steht ueberhaupt Rauch. Sie steigt beim Verwehen |
| `grund` / `dicke_hell` | 0.20 / 0.70 | Helligkeit am duennen Rand und Zuwachs durch Dicke |
| `licht_staerke` | 1.1 | wie stark das Gefaelle zum Licht die Tonstufe verschiebt |
| `fremde_ebene` | 0.55 | so viel Deckkraft behaelt Rauch einer anderen Etage |
| `puffer` | 24 | so viele fertige Wolkenbilder werden gehalten |

**Ein Dichtefeld, keine gewuerfelten Kloetze.** Der erste Anlauf wuerfelte
jeden Block einzeln - das ergab Rauschen, kein Rauch: "sieht aus wie
Konfetti" war das Urteil, und es stimmte. Jetzt liegt darunter ein
glattes Feld aus zwei Zufallsgittern (17 px und 8.5 px Maschenweite), die
dazwischen mit einer S-Kurve ueberblendet werden. Benachbarte Stellen
bekommen dadurch aehnliche Werte, und daraus werden zusammenhaengende
Ballen.

**Volumen aus zwei Anteilen.** Wo die Wolke dick ist, streut sie mehr
Licht und ist heller - das gibt ihr den Koerper. Dazu das Gefaelle zum
Licht hin (von oben links, wie im ganzen Spiel) als leichte Kante.
Umgekehrt gewichtet sah es aus wie Gestein: harte Adern mit viel
Kontrast.

**Pixel-Art bleibt es trotzdem**, weil das Feld in Koerner von
`RAUCH["korn"]` (3 px) zerlegt und in sieben Tonstufen quantisiert wird.
Gebaut wird in einem kleinen Puffer, in dem ein Bildpunkt einem Korn
entspricht, und erst am Schluss hart hochskaliert - das ist um
Groessenordnungen schneller, als ein paar tausend Rechtecke einzeln zu
zeichnen.

**Kosten:** rund 4 ms, einmal je Wolke. Das Feld haengt nur an der Lage,
nicht an der Dichte; die verschiebt bloss die Schwelle. Alle
Zeichenstufen bedienen sich also aus demselben Feld. Der erste Anlauf
rechnete es fuenf Mal und brauchte 58 ms - ein sichtbarer Ruckler.

**Deckkraft aus dem Abstand, nicht aus dem Rauschen.** Innerhalb von
`kern` (70 % des Radius) deckt sie voll, darueber in zwei Stufen weniger.
Haengt die Deckkraft am Feld, reisst jede Delle ein durchsichtiges Loch
mitten in die Wand - und zwar genau dort, wo `welt.verdeckt` sagt, hier
sei niemand zu sehen. Beide benutzen jetzt dieselbe Grenze.

**Verborgen heisst wirklich verborgen.** Im Kern ist die Figur nicht zu
sehen **und ihr Name auch nicht** (`welt.verdeckt`, gefragt nach der
Ebene des Verborgenen, nicht des Zuschauers). Ohne die Namensregel waere
die Wand wertlos: man saehe die Gestalt nicht mehr, aber ihr Name
schwebte weiter darueber und zeigte genau, wo sie steht.

Die Rauchgranate macht **keinen** Schaden und haelt **keine** Kugel auf.
Wer hindurchschiesst, trifft - er sieht es nur nicht. **GRUND:** Sicht ist
die Waehrung in diesem Spiel; Rauch, der auch noch schuetzt, waere zwei
Sachen auf einmal. Sie fliegt kuerzer als die Sprenggranate (165 statt
260 px): eine Sichtwand, die man quer ueber die Karte setzen kann, nimmt
dem Gegner die Karte statt einer Stelle.

### Waffenzahlen, die sich in 0.17.0 geaendert haben

| Waffe | Was | Vorher | Jetzt | Warum |
| --- | --- | ---: | ---: | --- |
| Brecheisen | Schaden | 46 | 60 | zwei Treffer toeten (2 x 60 > 100) |
| Brecheisen | Takt | 0.40 s | 0.62 s | gab dem Schlag Gewicht; seit 0.18.0 gibt es ohnehin keine Unverwundbarkeit mehr, die Schlaege schlucken koennte |
| Schrot | Streuung | 7.5 Grad | 5.5 Grad | trifft auf halber Zimmerbreite mit mehr als zwei Kuegelchen |
| Schrot | Reichweite | 210 px | 300 px | bleibt die Waffe fuer kurze Wege, ist aber nicht mehr auf Armlaenge beschraenkt |
| Scharfschuetze | Reichweite | 900 px | 2200 px | weiter, als man sehen kann: das Bild ist 640 px breit, die Karte diagonal rund 1600 |
| Ziellinie | Weite | 900 px | 2200 px | sie soll zeigen, wo der Schuss hingeht, und nicht vorher aufhoeren |

**Das Brecheisen ist der Fall, an dem man sieht, wie zwei Zahlen
aneinanderhaengen.** Mehr Schaden allein haette wenig gebracht: bei 0.40 s
Takt lief jeder zweite Schlag in die Unverwundbarkeit des Getroffenen, man
brauchte drei Schlaege fuer zwei Treffer. Erst der langsamere Takt macht
aus "zwei Treffer toeten" auch "zwei Schlaege toeten".

### REVIVE (pve)

`boden_zeit` 45 s, `dauer` 3 s, `reichweite` 28 px, `danach_leben` 40,
`schutz` 2 s, `kriechen` 0.35.

### MUNITION (Schalter `--knapp`)

Vorrat: Repetierer 42, Sturm 90, Schrot 18, Scharf 10, Granate 3, Rauch 2,
Brecheisen 0. Kiste alle 14 s, hoechstens 4 gleichzeitig, eine Kiste gibt
50 % des vollen Vorrats.

**Das sind rund drei Nachladungen je Waffe, und das ist die ganze Idee.**
Vorher war es das Doppelte - 279 Schuss im Vorrat merkt in einer
Testrunde niemand. Und ein Vorrat, der nie sinkt, macht jede
Munitionskiste nutzlos: man kann nichts auffuellen, was voll ist.

**Der Wiedereinstieg zahlt aus dem Vorrat.** Siehe 12.19 - das war der
eigentliche Fehler.

### Was ich beim naechsten Mal zuerst drehen wuerde

1. `ZONE["radius"]` - 96 px ist auf der Testkarte richtig. Auf einer
   groesseren Karte muss er mitwachsen, sonst findet ihn niemand.
2. `VERSUS["boden_zeit"]` - 20 s fuehlt sich bei zwei gegen zwei richtig
   an, bei vier gegen vier wahrscheinlich zu lang.
3. `GEFECHT["team_abschuesse"]` - haengt stark an der Spielerzahl. Besser
   waere `10 * Spieler`.

---

## 12. Fehlerquellen - was wirklich passiert ist

Dieser Abschnitt ist der wichtigste. Jeder Punkt ist ein Fehler, der
aufgetreten und behoben wurde. Wer den Mehrspieler neu baut, baut sie sonst
alle nochmal.

### 12.1 Einzelne Tastendruecke gehen verloren (schwer)

**Symptom.** Nachladen, Heilen, Ziellinie und Waffenwechsel funktionieren
beim Gast "manchmal". Die Hoehenebenen lassen sich nicht scrollen.

**Ursache.** `gedrueckt()` ist genau **ein Bild** lang wahr. Das Spiel
rechnet 120 Mal je Sekunde, gesendet wird 60 Mal. Wer direkt beim Senden
abfragt, erwischt den Druck nur, wenn er zufaellig im richtigen Bild lag -
statistisch die Haelfte, gefuehlt seltener.

**Behebung.** `knoepfe_sammeln()` laeuft in **jedem** Bild und legt
einmalige Druecke in `self._knoepfe` ab. Das Paket raeumt die Menge leer.
Zusaetzlich wird **sofort** gesendet, wenn etwas wartet:

```python
eilig = bool(self._knoepfe) or self._waffe_wunsch >= 0
if eilig or self._seit_senden >= K.NETZ["eingabe_takt"]:
```

**Merke.** Alles, was einmalig ist, muss zwischen zwei Paketen gesammelt
werden. Alles, was gehalten wird (`feuert`, `nutzen`), darf direkt
abgefragt werden.

### 12.2 `if k.hilft:` - die Null ist falsch (schwer)

**Symptom.** Dem Gastgeber kann niemand aufhelfen. Allen anderen schon.

**Ursache.** Der Gastgeber ist **immer** Spieler 0, und `0` ist in Python
falsch. `if k.hilft:` war fuer ihn nie wahr.

**Behebung.** `hilft = None` statt `hilft = 0`, Abfrage
`if k.hilft is not None:`.

**Merke.** Spielernummern, Ebenen, Indizes: nie auf Wahrheit pruefen,
immer auf `is not None`. Dieser Fehler ist im Test nur aufgefallen, weil
ausdruecklich **dem Gastgeber** aufgeholfen wurde.

### 12.3 Alle Gegner laufen auf denselben Mann

**Symptom.** Eine frische Welle laeuft geschlossen auf einen Spieler zu.

**Ursache.** Die Last wird einmal je Schritt gezaehlt. Beim ersten Waehlen
ist sie ueberall null, also waehlen alle im selben Schritt dasselbe Ziel.

**Behebung.** Die eigene Wahl sofort in `gegnerlast` mitzaehlen, damit der
naechste Gegner sie schon sieht. Messbar: `{1: 6}` wurde zu `{0: 3, 1: 3}`.

### 12.4 Der Gast sah die halbe Runde nicht

Beim ersten Bauen fehlten dem Gast: Granaten, Munitionsanzeige, Treppen
nach oben, sichtbares Nachladen. Ursache war jedes Mal dieselbe: **das Feld
war nicht in der Weltmeldung.** Ein Gast rechnet nichts - was nicht
geschickt wird, gibt es fuer ihn nicht.

**Merke.** Neues Spielerfeld = neue Zeile in `_weltmeldung` **und** in
`_welt_uebernehmen`. Beide, sonst ist es still kaputt. Dieselbe Falle gilt
fuer die neuen Felder `tm`, `ra`, `tp`, `zs`, `zh`, `rn`, `rp`, `st`.

### 12.5 Der Kreis war unsichtbar, obwohl er gezeichnet wurde

**Symptom im Test.** "Kreis in der Mitte" schlug fehl, obwohl 7500
Bildpunkte anders waren.

**Ursache.** Die Figur stand genau auf der Mitte und verdeckte den Kreis
dort - weil der Kreis **unter** den Figuren liegt. Der Test war falsch,
nicht der Code.

**Merke.** Einen Kreis nie in seinem Mittelpunkt pruefen. Der Test misst
jetzt bei halbem Radius (anders) und ausserhalb (gleich), und prueft die
Mitte ausdruecklich auf **gleich** - das belegt, dass die Figur darauf
steht.

### 12.6 Aufhelfen ueber die Mannschaftsgrenze

**Symptom (gefunden, bevor er auftrat).** In versus koennte man den Gegner
aufheben, den man gerade umgelegt hat - und die Runde nie beenden.

**Behebung.** `_darf_helfen()` sitzt an **drei** Stellen: bei der Suche
(`_wem_helfen`), bei der Anzeige (`[E]`) und implizit in der Abrechnung.

### 12.7 Versus allein: Runde nach Runde in Sekunden

**Symptom.** Der Gastgeber allein gewinnt das Gefecht, bevor der erste Gast
verbunden ist.

**Ursache.** "Eine Mannschaft hat niemanden mehr auf den Beinen" ist wahr,
solange die Mannschaft leer ist.

**Behebung.** `_beide_besetzt()`. Keine Runde faengt an, solange eine
Mannschaft leer ist.

### 12.8 Zahlen aus dem Netz

Alles, was von aussen kommt, ist ein **Vorschlag**. `_anwenden()` kuerzt
den Richtungsvektor auf Laenge 1, prueft den Waffenindex gegen die Liste
und faengt jede Umwandlung ab. `_liste_uebernehmen()` laesst die Laenge der
eigenen Listen unveraendert - eine zu kurze oder falsch gefuellte Liste aus
dem Netz darf den Punktestand nicht kippen. Eine kaputte JSON-Zeile wirft
niemanden raus, sie wird uebersprungen.

### 12.9 Kein Ton, kein Ruckeln, kein Blut (schwer, 0.17.0)

**Symptom.** Im ganzen Mehrspieler war nichts zu hoeren, bei Gastgeber wie
Gast. Kein Schuss, keine Explosion, kein Medkit.

**Ursache.** `Welt.klang` ist in `world.py` eine **leere Methode**, genau
wie `ruckeln`, `blutfleck`, `brandfleck` und `kurz_langsam`. Der
Einzelspieler haengt in `play.neu_aufbauen()` die echten Empfaenger daran.
Das Gefecht tat es nie - also lief alles ins Leere, ohne eine einzige
Fehlermeldung.

**Behebung.** `Gefecht._welt_verdrahten()`, aufgerufen im Baukasten.
**Ausser `kurz_langsam`:** die Zeitlupe beim Toeten wuerde beim Gastgeber
die ganze Welt verlangsamen, also auch die Runde aller Gaeste. Ein
Abschuss darf nicht die Runde der anderen bremsen.

**Merke.** Ein leerer Haken meldet sich nie. Wer eine zweite Spielszene
neben `play.py` baut, geht dessen Aufbau Zeile fuer Zeile durch und fragt
bei jeder: braucht meine Szene das auch?

### 12.10 Der Sturztod als Teleport (schwer, 0.17.0)

**Symptom.** Wer eine Ebene hinuntersprang, stand ploetzlich irgendwo
anders auf der Karte. Ohne Todesbild, ohne Wartezeit. Bei Gastgeber und
Gast gleichermassen.

**Ursache.** In `_tote_abrechnen` hing alles an `if k.toeter is not None`:
Todeszaehler, Punkte **und** `wieder_in`. Ein Sturz toetet ohne Toeter
(`aufschlag()` ruft `schaden(..., von=None)`). Also blieb `wieder_in` auf
0.0 stehen, war im selben Bild schon abgelaufen, und der Wiedereinstieg
setzte die Figur sofort auf einen frischen Einstiegsplatz - im Test
gemessen 244 Pixel weit.

**Behebung.** Ein eigenes Merkmal `abgerechnet` am Kaempfer. Jeder Tod
wird genau einmal verbucht, mit oder ohne Toeter; ein Sturztod kostet
ausserdem einen Punkt, wie das Selbsterledigen.

**Merke.** Sobald es einen Tod ohne Verursacher gibt, darf kein Zaehler
mehr am Verursacher haengen. Das Gleiche gilt fuer Ertrinken, Feuer, Sturz
aus der Karte - alles, was spaeter dazukommt.

### 12.11 Die Ziellinie des Gastes zeigte auf seinen Einstieg (0.17.0)

**Symptom.** Beim Gast zeigte die Ziellinie immer auf die Stelle, an der er
eingestiegen war, egal wohin er die Maus hielt. Beim Gastgeber stimmte sie.

**Ursache.** `ziel` steht in **keiner** Weltmeldung - es ist eine Eingabe,
keine Weltlage. Der Gast simuliert nichts, also blieb `ziel` auf dem Wert
aus dem Baukasten: `pos + (1, 0)`, dem Einstiegspunkt.

**Behebung.** `_eigenes_zielen()`, einmal je Bild, aus der eigenen Maus -
nicht aus dem Netz. Das ist zugleich das Richtigere: Zielen soll ohne
Verzoegerung folgen. Geschossen wird weiterhin nur dort, wo der Gastgeber
rechnet; die Linie ist Anzeige, keine Entscheidung.

**Merke.** Die Trennung heisst nicht "der Gast zeigt nur an", sondern:
**Weltlage kommt vom Gastgeber, eigene Eingabe gehoert dem Gast.** Was nur
anzeigt und nichts entscheidet, darf und soll lokal sein.

### 12.12 Granaten prallten an Loechern ab (0.17.0)

**Symptom.** Eine Granate, die ueber eine Kante geworfen wurde, blieb oben
liegen und zuendete eine Etage ueber dem, den sie treffen sollte.

**Ursache.** `welt.bewegen` behandelt Loecher als Wand fuer alles, was das
Klassenmerkmal `faellt` nicht gesetzt hat - und das hatte nur `Spieler`.

**Behebung.** `Granate.faellt = True`, dazu ein `loch_unter`-Test im
Schritt und ein eigenes `aufschlag()` **ohne** Sturzschaden: das geerbte
haette der Granate Fallschaden gegeben, sie waere tot gewesen und haette
nie gezuendet. Der Zuender wartet ausserdem, bis sie liegt, sonst kaeme
der Knall auf der Zielebene an, waehrend sie im Bild noch faellt.

**Merke.** `faellt` ist das Merkmal, das ueber Loecher entscheidet. Alles
Neue, das hinunterfallen koennen soll, braucht es - und dann auch ein
`aufschlag()`, das zu ihm passt.

### 12.14 Unverwundbarkeit nach jedem Treffer (schwer, 0.18.0)

**Symptom.** Wer beschossen wurde, blinkte nach jedem Schuss kurz wie
frisch eingestiegen. Und eine Schrotladung tat kaum etwas.

**Ursache.** `Spieler.schaden` setzte bei **jedem** Treffer
`unverwundbar = 0.6`. Von sieben Schrotkugeln zaehlte damit genau eine -
die erste. Dasselbe traf den Sturz: der Fallschaden machte fuer eine halbe
Sekunde unverwundbar.

**Behebung.** Ersatzlos gestrichen. Unverwundbarkeit gibt es nur noch nach
dem Einstieg, und nur wenn der Gastgeber sie eingeschaltet hat.

**Was das an der Balance aendert:** die Schrotflinte macht auf kurze
Entfernung jetzt wirklich ihre 91 Schaden statt 13. Sie toetet nah in
einem Schuss. Das ist gewollt - eine Schrotflinte, von der sechs von
sieben Kugeln folgenlos bleiben, ist keine.

### 12.15 Der Laserpointer, der nicht wiederkam (0.18.0)

**Symptom.** "Mein Laserpointer ist auf einmal verschwunden und nicht
mehr wiedergekommen."

**Ursache.** Zielhilfen gehoeren zu der Ebene, auf der die Figur steht,
und werden nur gezeichnet, solange man diese auch anschaut. Wer einmal am
Mausrad gedreht hatte - oft versehentlich - schaute fuer den Rest der
Runde eine Etage daneben. Nichts holte ihn zurueck, und der Hinweis dazu
konnte von einem anderen Hinweis verdraengt werden.

**Behebung.** Die verschobene Ansicht kommt nach `GEFECHT["blick_zurueck"]`
Sekunden von selbst zurueck, und ihr Hinweis hat Vorrang vor allen
anderen.

**Merke.** Ein Zustand, in den man mit einer Taste kommt und aus dem nur
dieselbe Taste wieder herausfuehrt, ist eine Falle - besonders, wenn er
etwas ausblendet, das man dauernd braucht.

### 12.16 Die Treppe, die zweimal ausloest (0.19.0)

**Symptom.** Ein Druck auf E an der Treppe, und man steht blinkend
zwischen zwei Etagen - hoch und sofort wieder hinunter.

**Ursache.** `nutzen` wird **gehalten**, nicht gedrueckt; das braucht das
Aufhelfen. Also versuchte jedes Bild einen Ebenenwechsel. Nach dem ersten
steht die Figur auf der Zielkachel - und dort liegt die Treppe zurueck
nach unten.

**Behebung.** `GEFECHT["treppe_takt"]` (1.5 s) Sperre **am Kaempfer**,
nicht an der Kachel. So haelt sie auch, wenn er nach dem Wechsel gleich
auf der naechsten Treppe steht.

**Merke.** Sobald eine Taste gehalten statt gedrueckt ausgewertet wird,
braucht jede Handlung daran eine eigene Sperre. Der Einzelspieler hat das
Problem nicht - er fragt `gedrueckt()` ab.

**Nachtrag 0.27.** Beim Gast kam es wieder: hoch, runter, hoch, alle
anderthalb Sekunden. Die Sperre hielt nur, solange E wirklich losgelassen
wurde - blieb es beim Gast als gehalten stehen (das Loslassen ging an ein
anderes Fenster, weil der Fokus wechselte), nahm er nach jeder Sperre die
Treppe erneut. Jetzt haengt die Treppe am **Druck**: das Ereignis
`nutzen` in `knoepfe`, das je Druck genau einmal kommt und beim Stau nie
verworfen wird. Halten zaehlt nur noch fuers Aufhelfen. Die Sperre ist auf
0,5 s geschrumpft und faengt nur noch einen Doppeldruck ab. Dazu laesst
das Spiel beim Fokusverlust alle Tasten los, und die Tastenwiederholung
ist im Spiel aus - sonst waere ein gehaltenes E wieder eine Folge von
Druecken.

### 12.19 Knappe Munition, die keine war (schwer, 0.19.1)

**Symptom.** Zwei Meldungen, die nach zwei Fehlern klangen: "man kann
trotzdem unendlich oft nachladen" und "die Munitionskisten einzusammeln
funktioniert auch nicht".

**Ursache, eine fuer beide.** `_wieder_einsteigen` setzte
`k.magazin = {alles voll}` - **am Vorrat vorbei**. In einem Deathmatch
stirbt man alle paar Sekunden, bekommt also alle sieben Magazine
geschenkt (60 Schuss) und kommt nie in die Lage, aus dem Vorrat
nachladen zu muessen. Der Vorrat blieb voll. Und was voll ist, kann man
nicht auffuellen: `auffuellen()` gibt False zurueck, die Kiste bleibt
liegen, und es sieht aus, als ginge das Aufheben nicht.

Dazu kam die zweite Haelfte: 279 Schuss Vorrat sind rund zwanzig
Nachladungen. Selbst wer nie starb, merkte in einer Testrunde keine
Grenze.

**Behebung.** `_magazine_fuellen()`: ohne Begrenzung wie immer umsonst,
mit Begrenzung als Nachladen aller Waffen, bezahlt aus dem Vorrat. Dazu
die Vorraete halbiert und der Vorrat je Waffe in der Hotbar sichtbar,
plus die Meldung "KEIN VORRAT", wenn beides leer ist.

**Merke.** Wer eine Ressource begrenzt, muss **jede** Stelle finden, die
sie vergibt - nicht nur die offensichtliche. Und eine Begrenzung, die man
nirgends sinken sieht, ist von einer kaputten nicht zu unterscheiden.

### 12.20 Kleinere Fallen

| Falle | Was passiert |
| --- | --- |
| `welt.wesen` beim Gast vergessen zu setzen | Der Renderer zeichnet nichts; der Gast sieht eine leere Karte. |
| `welt.neue` nicht leeren | Wesen sammeln sich beim Gast an und werden nie weggeraeumt. |
| `_beute_legen` ohne Obergrenze | Nach zehn Minuten liegt die Karte voller Medkits. |
| Ein Test, der `_gedrueckt` gesetzt laesst | Ein Schalter kippt mehrfach - Testfehler, nicht Codefehler. |
| `unverwundbar` nach `aufhelfen()` | Schaden im Test kommt nicht an. Erst `unverwundbar = 0.0` setzen. |
| Ein einzelner `FIXED_DT`-Schritt fuer `rest = 0.01` | Zu kurz. Restzeit knapp unter **einen** Schritt setzen. |
| `Spiel()` ohne Seed im Test | Sporadische Fehlschlaege. Tests geben einen festen Seed. |

### 12.21 Was **nicht** kaputt war

Zwei Dinge sahen nach Fehlern aus und waren keine: die unterschiedlichen
Blutflecken auf beiden Rechnern (Kosmetik wird nicht uebertragen, siehe
4.3) und dass 2 gegen 1 im Kreis nicht schneller laedt als 1 gegen 0 (der
Vorsprung zaehlt, nicht die Kopfzahl, siehe 7.6).

Das gemeldete "etwas laggy" war dagegen **echt**: `NETZ["takt"]` stand auf
1/30, der Gast bekam also 30 Stellungen je Sekunde und zeichnete 120 Bilder
dazwischen. Auf 1/60 erhoeht, dazu `eingabe_takt` eingefuehrt - seitdem
weg. Wer die Zahl senkt, holt sich das Ruckeln zurueck.

---

## 12a. Wellen, Gegner und Bosse

### Der Fehler, der alles ausloeste

Gemessen auf STAUBTAL (3840 mal 2560 Pixel), Welle 1, zwei Spieler:

| | vorher | jetzt |
|---|---|---|
| Abstand zum naechsten Spieler, Median | **1477 px** | 446 px |
| Laufzeit, bis er ankommt | **20 s** | 6 s |
| Weitester | 1975 px (27 s) | 553 px (7 s) |
| Auf einer Ebene ohne jeden Spieler | **4 von 6** | 1 von 6 |

Der Grund war eine Zeile: `freier_punkt(welt, rnd.randrange(ebenen))`.
Eine gewuerfelte Stelle irgendwo auf der Karte, auf einer gewuerfelten
Ebene. Auf der Testkarte (1408 mal 768) fiel das nie auf, weil dort
jeder zufaellige Punkt zwangslaeufig nah liegt - Median 420 Pixel. Auf
einer grossen Karte war eine Welle damit zwanzig Sekunden nichts und
danach ein Troepfeln, und zwei Drittel standen auf einem Plateau, auf
das nur Rampen fuehren.

### Wo sie jetzt herkommen

`_spawnstelle()` in `mehrspieler.py`, vier Regeln (`K.SPAWN`):

1. **Bei jemandem**, nicht ueber der Karte: gewuerfelt wird im Ring um
   einen lebenden Spieler.
2. **Zwischen `nah` (260) und `weit` (620).** Naeher stuende er im
   Gesicht, weiter waere wieder Fussmarsch. Der Abstand gilt gegen
   **jeden** Spieler, nicht nur gegen den gewuerfelten - stand dort
   einmal nur der eine, und prompt entstand auf der kleinen Karte ein
   Gegner 137 Pixel neben dem zweiten Mann.
3. **Moeglichst ausser Sicht** (`welt.sicht_frei`). Geht das nicht - auf
   offenem Sand oft nicht -, dann eben im Blickfeld.
4. **Auf der Ebene eines Spielers**, in 85 Prozent der Faelle.

Dazu **Marken in der Karte**: der Buchstabe `Z` ist eine Spawnstelle,
genau wie `A`, `B`, `C` Kreise sind. STAUBTAL hat 31 davon - am Fuss der
Plateaus, an den Buden, im Depot, an der Mauer -, die Testkarte 21. Auf
offenem Sand steht keine: mitten im Freien aus dem Nichts zu erscheinen
sieht nach Fehler aus, hinter einer Bude hervorzukommen nicht. Marken
sind eine **Bevorzugung, keine Bedingung** - wer eine Karte ohne Z baut,
bekommt trotzdem Gegner.

### Die Haengerwache

Der zweite Fehler, gefunden beim Nachmessen: ein Laeufer stand nach 120
Sekunden immer noch 323 Pixel entfernt an einer Plateauwand, **auf
derselben Ebene** wie die Spieler. Das Ausweichen ist ein Faecher aus
Proben und kein Wegesucher; an einem Plateau von 32 mal 19 Kacheln
reicht es nicht. Und weil eine Welle erst endet, wenn alle liegen, stand
damit die ganze Runde: in 300 Sekunden wurde Welle 2 nicht fertig.

Ein richtiger Wegesucher waere die saubere Antwort und ein eigenes
Stueck Arbeit. Die ehrliche steht in `_haenger_pruefen`: wer sieben
Sekunden lang nicht naeher kommt, wird an eine frische Stelle gesetzt.
Er ist dabei ausser Sicht, weil die Stelle genau darauf geprueft wird.
Danach: fuenf Wellen in 300 Sekunden statt zwei.

**Ein Boss wird nie umgesetzt.** Ihn zu suchen gehoert zur Aufgabe, und
einer, der hinter dem Ruecken neu auftaucht, ist unfair.

### Woraus eine Welle besteht

`K.MISCHUNG`: je Gegnerart, ab welcher Welle es sie gibt und mit welchem
Gewicht. Die Gewichte verschieben sich mit der Wellennummer; der Laeufer
hat einen fallenden Zuschlag und eine Untergrenze - er verschwindet
nicht, aber er macht Platz.

| Welle | neu dabei | Frage, die er stellt |
|---|---|---|
| 1 | LAEUFER | kannst du treffen, bevor er da ist? |
| 2 | RENNER | kannst du dich noch umdrehen? (138 px/s gegen 132 beim Spieler) |
| 3 | BRECHER | reicht deine Munition? |
| 4 | BLAEHER | wo steht ihr gerade? (platzt beim Sterben) |
| 6 | SPEIER | kommst du an ihn heran? (haelt 150-230 px Abstand und spuckt) |

**Hoechstens eine neue Art je Welle**, und keine faellt mit einer
Bosswelle zusammen - Welle 5 ist schon die neue Sache. Ein Test haelt
beides fest.

### Nachschub statt einer Lieferung

Bisher stand die ganze Welle auf einmal da: der Druck kam einmal und war
vorbei, und bei vierzig Gegnern fiel die Bildrate. Jetzt kommt sie in
Schueben zu sechs, mit 3,2 Sekunden Pause, hoechstens 22 zugleich auf
der Karte. Kleine Wellen kommen weiter auf einmal - bei sechs Gegnern
ist ein Nachschub nur eine Verzoegerung.

### Die Bosse

Jede fuenfte Welle, reihum, immer genau einer. Sein Leben waechst mit
der Zahl der Spieler (plus 55 Prozent je weiterem) und mit der Zahl der
Bosse, die schon lagen (plus 30 Prozent). In einer Bosswelle kommt
weniger Fussvolk - der Boss ist die Aufgabe, ein volles Rudel daneben
macht ihn nicht schwerer, nur unuebersichtlich.

| Boss | Faehigkeit | Wozu er zwingt |
|---|---|---|
| **KOLOSS** | Stampfer: 104 px Umkreis, trifft auch hinter Deckung | **weg von ihm** - Nahkampf wird toedlich, eine Ecke hilft nicht |
| **MUTTER** | Brut: ruft alle 5 s drei Renner, hoechstens 14 | **zu ihr hin** - wer die Brut abarbeitet, dreht den Hahn nicht zu |
| **BRANDSTIFTER** | Brand: wirft Feuer dorthin, wo jemand gleich sein wird | **in Bewegung** - er nimmt Stellungen weg, nicht Leben |

**Jede Faehigkeit hat einen Vorlauf** (0,6 bis 0,9 s) und wird
angekuendigt: ein Ring, der sich zuzieht, in der Groesse der Wirkung,
dazu ein Wort ueber dem Boss und ein Ton. Das ist der Unterschied
zwischen einem Boss und einer Steuer - ohne Vorwarnung kann man nur
Abstand halten, mit Vorwarnung wird es eine Frage: reicht die Zeit noch
fuer einen Schuss?

Der Koloss ist **unverschiebbar**. Ohne das traegt ein Sturmgewehr ihn
rueckwaerts aus der Halle, und seine ganze Bedrohung wird eine Frage des
Nachladens.

### Das Feuer eines Gegners verschont Gegner

Gemessen: ein Blaeher, der in einem Rudel von fuenf Laeufern platzte,
toetete durch sein Feuer **alle fuenf**. Damit waere "Blaeher ins Rudel
locken und erschiessen" ein Trick, der eine halbe Welle loescht - und
wer den Trick hat, spielt ihn und nicht das Spiel.

`Brandflaeche` hat darum ein Feld `verschont`. Leer heisst: es brennt
alles, und so bleibt der **Molotow eines Spielers** - das ist ja seine
Aufgabe. Gesetzt wird es nur beim Feuer, das ein Gegner legt. Nachher
gemessen: Blaeher 0 von 5, Molotow weiter 5 von 5.

### Im Netz

Ein Gegner geht als `[x, y, winkel, ebene, art, lebensanteil, kennung,
vorlauf]`. Die beiden letzten sind neu:

* **Kennung**, damit der Gast zwischen zwei Meldungen zeichnen kann.
  Ohne sie stand jeder Gegner die halbe Zeit still und sprang dann -
  derselbe Fehler wie frueher bei den Granaten. Bei einem Laeufer faellt
  das gerade noch durch, bei einem 58 Pixel breiten Koloss nicht.
  Gemessen: Stillstand 2,2 Prozent, Median 0,57 px je Bild.
* **Vorlauf**, damit der Gast die Ankuendigung sieht. Ohne ihn saehe er
  den Stampfer erst am Schaden.

Gemessen ueber 25 Sekunden: Gastgeber und Gast zeigten in **250 von 250**
Proben dieselbe Zahl Gegner.

Nebenbei aufgefallen und mitbehoben: der **Gastgeber zeichnete gar keine
Lebensbalken** fuer Gegner, nur der Gast. Bei einem Laeufer, der nach
zwei Treffern liegt, faellt das nicht auf; bei einem Boss mit 2170 Leben
ist es der Unterschied zwischen "gleich ist er soweit" und "schiesse ich
hier ins Leere?". Jetzt zeichnen beide dasselbe.

---

## 12b. Version 0.27: Lobby, Regeln, Anzeige, und was dabei auffiel

Neunzehn Punkte auf einmal, darum hier nach Thema geordnet.

### Bewegung und Tempo

* **Dash statt Sprint** (`K.DASH`): zwei Ladungen, die nacheinander
  nachladen (3,4 s je Ladung; seit 0.31 drei Ladungen zu 2,7 s). Ein Stoss traegt rund zwei Kacheln
  (gemessen 75 px). Nicht im Sturz, nicht am Boden, nicht beim Medkit,
  nicht beim Ziehen.
* **Langsamer**: Spieler 108 statt 132 px/s, alle Gegner mal 0,85 im
  selben Verhaeltnis. Treffer auf weite Distanz gemessen 13 -> 23 Prozent.
* **Medkit in der Hand**: beim Anlegen (0,8 s) haelt die Figur das Medkit
  statt der Waffe, geht mit 0,55 und schiesst nicht.

### Am Boden

* Nicht mehr schieb- und drehbar. Ein Mitspieler in Reichweite **zieht**
  ihn mit G (`K.ZIEHEN`, 0,52 Tempo; dabei kein Schiessen, kein Aufhelfen).
* Wer liegt, sieht kein "aufhelfen" mehr neben einem anderen Liegenden.
* **Rufen** mit E (1,5 s Sperre): der Randpfeil bei den Mitspielern
  pulst, ist er im Bild, blinkt ueber ihm eine Marke und die Figur zuckt.
  Randpfeile zeigen auf jeden gefallenen Mitspieler ausserhalb des Bildes.
* **Versus**: eine Mannschaft verliert, sobald niemand mehr steht, der
  aufhelfen koennte - nicht erst, wenn alle Uhren abgelaufen sind.
  Rundenzahl einstellbar (gespielte Runden), Gleichstand bringt eine
  Runde als **Matchpoint**.

### Ebenen

* Im Mehrspieler sind obere Ebenen dort ausgeblendet, wo sie ueber
  Spielflaeche liegen (`Renderer.obermaske`); Plateaus ueber Fels bleiben.
  Q schaltet um, die Vorliebe fuer den Rundenstart (OBERE EBENEN) wandert
  mit dem Konto. Was faellt, bleibt sichtbar.
* Granaten behalten ihren Schwung beim Fall ueber eine Kante.
* **Wegenetz** (`wege.py`): Gegner folgen ueber Treppen und Rampen auf
  andere Ebenen; Bosse warten auf ihrer. Dabei gefunden: alle sieben
  Rampen auf STAUBTAL fuehrten seit 0.23 ins Loch.

### Regeln an einer Stelle (`regeln.py`)

Eine Regelsammlung ist ein Woerterbuch. `vorgabe()`, `saeubern(roh)`,
`sichtbar(d)`, `verstellen(d, k, +1)`, `anzeige(d, k)`. Pausenmenue,
Willkommen, Neustart und Lobby lesen alle diese Tabelle. Neu:

| Regel | Werte | Wo |
| --- | --- | --- |
| SCHWIERIGKEIT | leicht, normal, schwer, albtraum (`K.SCHWIERIGKEIT`) | mit Wellen |
| BOSSE | an/aus; aus heisst volle Welle statt Bosswelle | mit Wellen |
| AUSRUESTUNG: EINES FUER ALLE | ein Loadout des Gastgebers fuer jeden | ueberall |
| HALTEZEIT, VERFALL | 10-180 s, an/aus | huegel |
| HOECHSTDAUER | Minuten | versus, huegel |

### Die Lobby (`lobby.py`, `karten/lobby.txt`)

Wer aufmacht, landet in der Lobby (`--sofort` ueberspringt sie). Drei
Bereiche, im Kopf der Kartendatei als Rechtecke: **Arena** (PVP - nur
dort treffen sich Spieler, und nur wenn beide drin stehen), **Schiess-
stand** (vier Puppen: fallen nicht, heilen nach 2,5 s, zeigen den Schaden
als Zahl) und **Gehege** (Zombies, nur wenn jemand drin ist; sie bleiben
am Tor stehen). Auf dem Platz tut niemandem etwas weh. Nichts wird
gebucht.

Der Gastgeber stellt die Runden auf einer Tafel ein (P). Zu sehen ist
zuerst nur die naechste Runde und START; der **Rundenplan** klappt erst
auf Wunsch auf: mehrere Runden, kopieren/einfuegen, Schleife. Nach jeder
geplanten Runde zeigt die Siegtafel 12 s, was kommt, dann geht es weiter
- oder zurueck in die Lobby. Nachricht `plan` an alle Gaeste.

### Die Anzeige (`anzeige.py`)

Feste Orte statt gewachsener Plaetze, und Modi nach den Regeln: Hotbar
gross mit Loadout, klein mit allen Waffen; Vorrat nur bei knapper
Munition; oben Mitte je Spielart Uhr, Welle mit Restzahl und Bossbalken,
Teamstand, Versuspunkte, Kreisbalken. Die Raender bleiben fuer die Pfeile
frei.

### Nur gleiche Versionen (0.27.1)

**FEST.** Der Gast schickt im `hallo` seine Version (`K.VERSION`, gelesen
aus `rustfront_menu.py`), der Gastgeber vergleicht sie **genau** und sagt
sonst mit `abgelehnt` ab: `grund` "VERSION x NOETIG" (hoechstens 24
Zeichen, so viel zeigen alte Gaeste), dazu `version` und `deine`. Ein neuer
Gast zeigt dann die Tafel FALSCHE VERSION. Umgekehrt steht die Version im
`willkommen`/`neustart`; fehlt sie oder weicht sie ab, legt der Gast auf.

**GRUND.** Gastgeber und Gast teilen sich die Arbeit - der Gast schickt
Druecke, der Gastgeber rechnet. Ein Fehler, der in der einen Version
behoben ist, kommt mit der anderen zurueck: so geschehen mit der Treppe
(12.16, Nachtrag). Daraus folgt eine Pflicht: **wer am Netzcode etwas
aendert, zaehlt die Version hoch**, sonst greift die Pruefung nicht.

### Was dabei an Fehlern auffiel

* Der Gast sah die Gesamtmunition anderer Waffen nicht (nur die gehaltene
  ging mit) - und uebernahm die Waffenliste nie: mit eigenem Loadout zeigte
  seine Hotbar neun statt drei Waffen.
* Klaenge des Gastgebers (Bossansage, Spucken) kamen beim Gast nie an.
* Einzelne Tastendruecke fielen bei voller Leitung weg.
* Kartenwechsel beim Gast: zurueck auf die eingebaute Karte ging nicht,
  und die Mitspieler blieben in der alten Welt.
* Der Mannschaftswunsch ging verloren, wenn eine Teamrunde aus einer Runde
  ohne Mannschaften heraus anfing.
* Die Haengerwache setzte Gegner um, die am Ziel standen und kaempften.
* Spawnstellen ueber Loechern auf STAUBTAL.

---

## 12c. Version 0.28: Spielerkosmetik

Ein erster Versuch, wie Spieler selbst etwas ins Spiel bringen: ein
eigener **Ton** und ein eigenes **Bild** fuer die Blendgranate. Gemacht
wird beides in der Kontoseite (KONTO.html, Reiter KOSMETIK), abgelegt im
Konto (Tabelle `kosmetik`, `docs/KONTO.md` 5.6), verteilt in der Lobby,
gezeigt beim Werfen. Alles im Spiel steht in `dustfront/spielerkosmetik.py`;
das Gefecht bindet es wie die Lobby als Mixin ein (`KosmetikTeil`).

### Was der Spieler macht

In der Kontoseite: eine MP3 (oder WAV, OGG) laden, mit der Maus
zuschneiden, Bass bis +40 dB, LAUTER bis +30 dB (weich uebersteuert, tanh),
den klassischen Knall und das Pfeifen **aus dem Spiel** dazumischen,
abklingen lassen. Ein Bild laden, ausschneiden, Filter darueber (Helligkeit,
Kontrast, Farbe, Farbton, Pixel, Frittiert, Grau/Sepia/Umgekehrt, rund).
Darunter eine Vorschau in Spielgroesse mit Blitz und Ton.

### Die zwei Regeln fuer den Ton

**FEST.** 1,0 bis 4,0 Sekunden. Und er **wird immer leiser**: nach 120 ms
Anlauf fuehrt `ton_ausklingen` eine Obergrenze, die nie steigt, geradlinig
auf null faellt und im letzten Abschnitt null ist. Wird der Ton leiser,
folgt die Grenze - hoechstens um `ton_abfall` (0,95) je 20-ms-Abschnitt,
damit nach einer kurzen Luecke zwischen zwei Schlaegen noch etwas kommt.
Was darueber liegt, wird heruntergeregelt; zwischen den Abschnitten gilt
an jeder Kante die kleinere Verstaerkung, also bekommt keine Probe mehr,
als ihr Abschnitt darf.

**GRUND.** Ein Dauerton waere eine Waffe: wer ihn hoert, hoert keine
Schritte mehr. Ein zu kurzer Ton waere ein Klick, kein Knall.

**FEST.** Geprueft wird **im Spiel**, bei jedem Paket - auch beim eigenen
vom Server, auch bei dem eines Mitspielers. Die Seite rechnet die Grenze
fuer ihre Vorschau nach (`tonAusklingen`, Schritt fuer Schritt gleich),
laedt aber den Ton **davor** hoch.

**GRUND.** Eine veraenderte Seite oder ein veraenderter Klient kaeme sonst
mit einem Dauerton durch. Und weil das Spiel die Grenze genau einmal
rechnet, klingt es im Spiel Probe fuer Probe wie in der Vorschau -
`tests/kontoseite_browser.py` prueft genau das.

### Verteilen in der Lobby

Vier Meldungen, alle neben der Weltmeldung her:

| Meldung | Richtung | Inhalt |
| --- | --- | --- |
| `kos` | Gast → Gastgeber, Gastgeber → Gast | ein Teil eines Pakets: `k` Kennung, `i`/`n` Teil von, `d` Daten; vom Gastgeber dazu `von` |
| `kos_index` | Gastgeber → alle | wer welche Kosmetik hat: Nummer → Kennung |
| `kos_hat` | Gast → Gastgeber | was hier schon fertig angekommen ist |
| `kos_weg` | Gast → Gastgeber | ich habe meine entfernt |

Ein Paket ist JSON mit Base64: der Ton **so, wie er vom Konto kam**, und
das PNG. Seit 0.30 traegt das PNG einen tEXt-Abschnitt `dustfront` mit der
Lage im Weiss (`{"x", "y", "h"}`, Anteile am Bildschirm); fehlt er, fuellt
das Bild den ganzen Schirm (`spielerkosmetik.bild_lage`). Die Kennung ist `sha1(ton|bild)`, 16 Zeichen. Jeder Rechner
bereitet den Ton selbst auf; weil das festgelegt ist, kommt ueberall
dasselbe heraus, und die Kennung am Rohen stimmt bei allen.

**FEST.** Teile zu 8000 Zeichen, **zwei je Schritt**, hoechstens 100 je
Paket (das groesste erlaubte hat 92). Kommt eine neue Kennung, ist das alte
Paket hinfaellig - auch was davon noch in der Schlange wartet.

**GRUND.** Eine Viertelmegabyte vor jeder Weltmeldung, und die Lobby
ruckelte, waehrend geladen wird. `netz._schlange_kuerzen` wirft `kos`
nie weg - es ist keine Weltmeldung, die die naechste ersetzt.

Wer geht, nimmt seine Kosmetik mit: der Gastgeber streicht ihn aus dem
Index, und jeder Rechner wirft weg, was nicht mehr darin steht.

### Mit oder ohne - der Gastgeber entscheidet

Gibt es Kosmetik, hat die Tafel (P) und das Pausenmenue statt START zwei
Knoepfe: **MIT KOSMETIK** und **OHNE KOSMETIK**. Oben in der Lobby steht,
wie weit sie verteilt ist ("KOSMETIK LAEDT 2 VON 3").

**FEST.** Mit Kosmetik geht es erst, wenn **jeder Rechner jede Kosmetik
jedes anderen** hat (`kosmetik_stand`, beim Gastgeber aus den `kos_hat`
der Gaeste). Bis dahin ist der Knopf gesperrt, und `plan_starten` lehnt ab.
Die Entscheidung ist die Regel `kosmetik` in `regeln.py` - versteckt, in
keinem Menue, aber sie geht mit den Regeln zu den Gaesten und gilt fuer
den ganzen Rundenplan. In der Lobby gilt Kosmetik immer: dort probiert man
sie aus.

**GRUND.** Sonst hoerte der eine den Ton des Werfers und der andere den
gewoehnlichen Knall, und keiner wuesste, was der andere erlebt.

### Beim Werfen

`Granate` gibt ihren Werfer an `Welt.explosion(..., von=)` weiter, die
Wirkungsmeldung `x` traegt ihn als siebtes Feld (seine Nummer, -1 ohne).
`Welt.blitz` fragt die Szene; hat der Werfer Kosmetik und gilt sie, spielt
sie **seinen Ton** (so laut, wie ein Knall an dieser Stelle waere) statt
Knall und Pfeifen, und legt **sein Bild** ins Weiss - 144 Pixel, so
deckend, wie das Weiss noch ist. Wer keine hat, knallt wie immer.

### Version

**0.28.0.** Neue Meldungen und ein siebtes Feld in `x`: ein Gast von 0.27
verstuende die Lobby nicht mehr. Die Versionspruefung (0.27.1) weist ihn
ab, wie sie soll.

---

## 12d. Version 0.30: Sichtweite, Nebel, Blendung, fallende Gegner

### Sichtweite und Nebel

**FEST.** Das Mausrad stellt im Gefecht ein, wie viel Welt ins Bild passt:
`ZOOM["stufen"]` von 0,75 bis 2. Gezeichnet wird dafuer auf eine Flaeche in
Zoomgroesse (`Renderer.groesse`, `Kamera.zoom`) und danach auf 640 x 360
gebracht; die Anzeige kommt erst danach und bleibt scharf. Zielen rechnet
ueber `Kamera.zu_welt`, Namen, Randpfeile und Zielerfassung ueber
`Kamera.zu_bild`.

**FEST.** Ausserhalb des normalen Bildes (wo die Kamera bei Zoom 1 stuende)
liegt der Nebel. Gezeichnet wird zuerst nur das Gelaende
(`Renderer.nur_gelaende`), darauf der Nebel, und dann das volle Bild -
beschnitten auf das normale Bild (`set_clip`). Wesen ausserhalb werden also
**gar nicht** gezeichnet, und ihre Namen auch nicht.

**GRUND.** Wer weiter sieht, soll Ueberblick haben, keinen Vorteil. Ein
Zoom, der Gegner hinter dem Rand zeigt, waere ein Wandhack, den jeder
eingeschaltet laesst.

Die Ebenenansicht liegt im Gefecht dafuer auf Strg + Mausrad und auf
Bild hoch / Bild runter (umlegbar, `ansicht_hoch`, `ansicht_runter`). Im
Einzelspiel bleibt das Rad bei den Ebenen.

### Blendgranate

**FEST.** Unter `BLENDEN["schwelle"]` (0,4) gibt es kein Weiss. Wer
wegschaut (`abgewandt` 0,35) oder weiter als rund 250 Pixel weg steht,
sieht nur, was jeder sieht: eine weisse Explosion mit Glitzer und
Druckring - ohne Splitter, ohne Brandfleck. Darueber ist das Weiss ganz
weiss und deckend (`deckend_ab`), bis es abklingt.

### Fallende Gegner

**FEST.** Ein Gegner laeuft nie in ein Loch - die Kacheln sind fuer ihn
Wand. Der Rueckstoss steckt aber in einem eigenen Topf (`Gegner.stoss`) und
kennt diese Wand nicht: schiebt ein Treffer einen Gegner ueber die Kante,
faellt er auf die Ebene darunter, mit Sturz und Schaden wie eine Figur.
Waehrenddessen haelt `world.befreien` ihn nicht an der Kante fest
(`Gegner.geschoben`). Bosse lassen sich gar nicht schieben und fallen
darum auch nicht.

**GRUND.** Als Notbremse, nicht als Spielzug: vorher blieb ein Gegner, den
eine Salve ueber den Rand trug, an einer unsichtbaren Kante haengen.

### Lobby: unendliche Munition

`LobbyTeil._lobby_munition` fuellt jedes Magazin, und zwar **nach** dem
Schritt der Welt. Davor nahm der Schuss im selben Schritt gleich wieder
eine Patrone, und die Zahl sprang bei jedem Schuss von 100 auf 99 und
zurueck (gemeldet als Flackern beim MG).

## 12e. Version 0.31: Statistik, Abbrueche, ADMIN

### Wer bucht was

**FEST.** Gerechnet wird weiter nur beim Gastgeber (`Kaempfer.zaehlen`).
Neu gezaehlt: `gegner_abschuesse` und `boss_abschuesse`
(`entities.abschuss_buchen`), `treffer_spieler` und `treffer_gegner`
(`treffer_ziel_buchen`), und beim Buchen `schuesse_pvp`/`treffer_pvp` oder
`schuesse_pve`/`treffer_pve` nach `MODUS_ART`. PVPVE bekommt keine der
beiden - dort ist ein Schuss weder das eine noch das andere.

**FEST.** Ein Spieler faellt erst um und stirbt spaeter (Bodenzeit). Die
Waffe des Treffers, der ihn umwarf, merkt sich `Kaempfer.toeter_waffe`;
gebucht wird sie beim Abrechnen, einmal je Tod. Die Summe `abschuesse`
kommt weiter aus `Kaempfer.abschuesse` - die Zeile je Waffe aendert sie
nicht.

**FEST.** Wen man wie oft erledigt hat: `Kaempfer.opfer` je Nummer, beim
Buchen mit Name und Kontokennung (`_opfer_liste`). Die Kennung schickt der
Gast mit "hallo" (`kt`); wer ohne Konto spielt, steht nur mit Namen da.

### Abbrueche

**FEST.** Endet eine Runde, die laenger als `GEFECHT["abbruch_ab"]` lief,
nicht regulaer, bucht `_abbruch_buchen` sie als `ende = "abgebrochen"`:

* **Gastgeber geht** (ESC, Fenster zu, zurueck in die Lobby, neue Regeln):
  er schickt `{"t":"abbruch","partie","werte"}` an alle, spuelt die
  Leitungen und bucht sich selbst. Die Gaeste buchen ihre Zahlen unter
  derselben Partie.
* **Leitung reisst**: der Gast bucht den letzten `{"t":"stand"}`, den der
  Gastgeber alle `GEFECHT["zwischenstand_takt"]` Sekunden schickt.
* **Gast geht**: er bucht seinen letzten Zwischenstand.
* **Fenster zu**: `App._fenster_zu` verlaesst jetzt alle Szenen wie ESC -
  vorher endete die Schleife einfach, und die Runde war fuer alle weg.
  Danach laedt `Konto.hochladen_vor_ende` noch hoch, was offen ist.

**GRUND.** Getrennt von den regulaeren, weil sonst jede Statistik "je
Runde" kippt: eine nach einer Minute abgebrochene Runde hat wenige
Abschuesse und zaehlt nicht als Runde. Gebucht wird sie trotzdem, weil
die Zahlen darin gespielt wurden.

**FEST.** Jede gebuchte Zeile traegt `version` (`K.VERSION`). Nach einer
Aenderung am Gleichgewicht lassen sich die Zahlen davor und danach trennen.

### Der ADMIN

Ganz im Server (`docs/KONTO.md` 5.8) und auf der Kontoseite; im Spiel ist
nur der Name `admin` vorbehalten (`ablage.VORBEHALTEN`).

### Kleinere Fallen

* **Granaten beim Gast unsichtbar** (gemeldet): gesendet wurde nur, was
  "geschoss", "granate" oder "rauchgranate" hiess. Molotow, Blendgranate und
  Rakete hatten seit den Skins andere Bildnamen. Jetzt geht alles hinaus,
  was ein `Geschoss`, eine `Granate` oder eine `Rakete` ist, mit seinem
  Bildnamen.
* **Neustart beim Gast**: der Abbruch einer alten Runde wird gebucht,
  *bevor* die neuen Regeln gelesen werden - sonst stuende sie unter dem
  neuen Modus.

## 12f. Version 0.31.1: Plateaus als Felsbloecke, Zombies ohne Gewehr

**FEST.** Ein Plateau ist auf der oberen Ebene ein Stueck Boden ueber
Fels der unteren (`obermaske` 0). Sein Deckel wird deckend gezeichnet,
auch wenn die Etage sonst ausblendet; nur was ueber Spielflaeche liegt
(`obermaske` 1), wird durchsichtig (`_ausstanzen` mit
`BLEND_RGBA_MULT`) oder mit `oben_aus` ganz weggenommen.

**FEST.** Zwischen Deckel und Sockel zeichnet `Renderer.klippen_zeichnen`
eine Felswand: je Kante eines Plateaus (`Renderer.klippen`, zu ganzen
Strecken zusammengefasst und je Welt gemerkt) ein Viereck vom Deckelrand
zum Sockelrand. Beide Raender kommen aus `_abbildung` - genau der
Rechnung, mit der die Ebene selbst ins Bild kommt, samt der ganzzahligen
Groesse der Tiefenflaeche. Gezeichnet wird nur, was dem Auge zugewandt
ist; der Rest laege ohnehin unter dem Deckel. Gesteinsbaender, Fugen und
eine helle Oberkante stehen in `KLIPPEN`, die Farbe kommt aus der
Wandkachel des Kartensatzes.

**GRUND.** Gemeldet: von unten sah man den Felsblock, dann Boden "wie
Luft", dann blass und versetzt das Plateau. Die obere Ebene ist naeher am
Auge und darum groesser - das ist richtig. Falsch war, dass nichts den
Deckel mit dem Sockel verband und dass man durch den Deckel hindurchsah.

**Folge.** Was auf dem Boden hinter einem Plateau steht (vom Auge aus
gesehen), verdeckt jetzt der Deckel - wie bei einem echten Felsen. Und es
gilt fuer jede Etage, die auf Wand steht, also auch fuer die Arena.

**FEST.** Laeufer, Brecher und Speier zeichnet `_figur(..., bewaffnet=False)`:
kein Gewehrstummel, kurze Arme wie beim Bewaffneten (bis c + 8), nur einen
Pixel zur Mitte statt zwei, und in einem eigenen Ton: 30 Prozent vom
dunklen Ton zum Rumpfton (`art.ZOMBIE_ARMTON`).

**GRUND.** Der dunkle Rand des Kopfes lag vorher unter der Waffe. Ohne sie
liegt er genau zwischen den Armen, und in derselben Farbe wuchsen Arme und
Kopf zu einem dunklen Klotz zusammen. Ausprobiert und verworfen, jeweils
mit Bild: Klauen und Faeuste (0.31.1), laengere parallele Arme (0.31.3),
den Kopfrand aufhellen - die Arme aufzuhellen war das Unauffaelligste.

---

## 12g. Version 0.32: von Lobby zu Lobby

Gemeldet: "Es soll nicht mehr wirklich LAN-Gast und LAN-Gastgeber geben.
Man soll durch eine Datei direkt in die Lobby kommen und von da aus
anderen Lobbys im selben LAN beitreten koennen. Wenn ein Gast eine Runde
mit einem anderen Gastgeber verlaesst, soll er wieder zurueck in eine
Lobby kommen."

### Jeder ist Gastgeber seiner eigenen Lobby

`sitzung.eigene_lobby(app)` macht einen `Gastgeber` auf und schiebt ein
`Gefecht(lobby=True, ansagen=True, heimkehr=True)`. Es gibt keine Rolle
mehr, die man vorher waehlen muss: wer niemandem beitritt, ist Gastgeber,
und wer beitritt, war es bis eben.

**Der Port wandert.** Ist 50505 belegt - ein zweites Fenster auf demselben
Rechner -, wird 50506 genommen und so weiter (`NETZ["port_versuche"]`).
**FEST:** Unter Windows setzt der Gastgeber dafuer `SO_EXCLUSIVEADDRUSE`
statt `SO_REUSEADDR`. GRUND: `SO_REUSEADDR` heisst unter Windows "darf
sich auf einen belegten Port setzen"; das zweite Fenster haette 50505
bekommen, und die Verbindungen waeren zufaellig beim einen oder anderen
gelandet.

### Erst verbinden, dann umsteigen

`sitzung.beitreten(app, adresse, kennwort)` baut die Verbindung auf,
**bevor** die eigene Lobby zugeht. Scheitert sie, bleibt alles, wie es
war, und die Suche sagt warum (`fehler_kurz`: "DORT IST KEINE LOBBY
OFFEN", "KEINE ANTWORT - FALSCHE ADRESSE?" ...). Steht sie, ersetzt das
Gast-Gefecht den ganzen Stapel; die eigene Lobby wird dabei verlassen, wie
mit Esc - Gaeste, die dort waren, landen ihrerseits daheim.

### Zurueck nach Hause (`heimkehr`)

Ein Gast mit `heimkehr` geht in drei Faellen von selbst in eine neue
eigene Lobby, mit einem Hinweis oben:

| Fall | Hinweis |
| --- | --- |
| Menue: LOBBY / GEFECHT VERLASSEN | - |
| Leitung tot (Gastgeber hoert auf, Netz weg) | VERBINDUNG ZU <NAME> VERLOREN |
| abgewiesen (Kennwort, voll) | ABGEWIESEN: <GRUND> |

Bei einer falschen Version bleibt die Tafel mit beiden Versionen stehen
(12b), Esc fuehrt dann nach Hause statt aus dem Spiel. Die laufende
Runde wird vorher wie jeder Abbruch gebucht (12e). Ohne `heimkehr` - nur
in Pruefungen, die ein Gefecht von Hand bauen - bleibt es beim Alten:
Hinweis und Esc.

Der **Gastgeber** hat keinen Eintrag "verlassen": er ist der Server.
"GEFECHT VERLASSEN" heisst bei ihm "alle zurueck in die Lobby"
(`lobby_betreten`). *SPIEL BEENDEN* haben alle; vom Hauptmenue aus
gestartet fuehrt es dorthin zurueck.

### Die Suche (`lan.py`)

UDP, Port `NETZ["such_port"]` = 50504, ohne Server:

    Sucher  -> Rundruf  "DUSTFRONT?"
    Ansager -> Absender {"name","port","version","spieler","hoechstens",
                         "lobby","modus","karte","passwort","kennung"}

* **Gefragt wird, nicht gerufen.** Nur wer die Liste offen hat, fragt
  (alle `such_takt` = 1,5 s); nur wer gefragt wird, antwortet. Eine Lobby,
  die `such_vergessen` = 5 s nicht geantwortet hat, faellt heraus.
* **Drei Ziele je Frage:** 255.255.255.255, der Rundruf des eigenen
  /24-Netzes (Windows mit mehreren Netzkarten schickt den ersten nur auf
  einer hinaus) und 127.0.0.1.
* **`kennung`** ist eine Zufallszahl je Lobby. Sie haelt die eigene Lobby
  aus der eigenen Liste und fasst zusammen, was ueber zwei Wege antwortet
  (127.0.0.1 und die Netzadresse; die Netzadresse gewinnt).
* **Alles aus dem Netz wird geprueft** (`eintrag_pruefen`): kaputtes JSON,
  Ports ausserhalb 1-65535, Namen mit fremden Zeichen. Beitreten ist
  danach eine ganz normale Verbindung mit allen Pruefungen des Gastgebers
  (Version, Kennwort, Platz) - die Liste verspricht nichts.
* Das **Kennwort** geht nie hinaus, nur *ob* eines gilt. Wer eine Lobby
  mit Kennwort anklickt und keines eingetragen hat, wird erst danach
  gefragt.
* Eine Lobby mit anderer Version oder ohne freien Platz steht in der
  Liste, ist aber gesperrt und sagt warum.

Mehrere Lobbys auf einem Rechner teilen sich den Suchport
(`SO_REUSEADDR`, unter macOS zusaetzlich `SO_REUSEPORT`). Geht der Port
nicht auf, laeuft die Lobby trotzdem, sie ist nur nicht zu finden -
beitreten per Adresse geht weiterhin.

### Rundentafel: einfach und erweitert, Standardrunde

Gemeldet: "Menues fuer neue Spieler: Rundeneinstellungen in einfach und
erweitert, mit einer definierten Standardrunde."

* **Einfach** zeigt nur, was `regeln.EINFACH` nennt: Spielart, Karte,
  Runden, Endart und Dauer, Haltezeit, Schwierigkeit, Ausruestung. Alles
  andere steht unter **ERWEITERT** und behaelt dort seinen Wert. Die
  Wahl gilt je Spieler und bleibt stehen (`runden_erweitert` in
  `einstellungen.json`).
* Ist unter ERWEITERT etwas verstellt, sagt die einfache Ansicht es in
  einer Zeile (`regeln.verborgen_geaendert`) - sonst wundert man sich,
  warum die Munition knapp ist.
* **Standardrunde** (`K.STANDARDRUNDE`, `regeln.standardrunde`): TEAM auf
  STAUBTAL, zehn Minuten, jeder hat alles. Damit plant jede frische Lobby,
  und der Knopf STANDARDRUNDE setzt die gewaehlte Runde darauf zurueck.
  Fehlt die Karte, nimmt sie die eingebaute.

### Name ohne Konto

Angemeldet heisst man wie das Konto. Sonst gilt der Name aus der
Lobbysuche (`einstellungen.json`, `spielername`), und ganz ohne
`SPIELER` plus das Ende der eigenen Adresse (`SPIELER27`) - sonst hiesse
jede Lobby im Netz gleich.

### Internet

Die Startdatei dafuer ist mit LAN-GASTGEBER weggefallen. Es geht ueber
`python -m dustfront --host --online --passwort GEHEIM` (7.9); die anderen
tragen die Adresse in der Lobbysuche unter ADRESSE ein.

### Was im Netz wann dazukam (fuer die Fehlersuche)

Gewuenscht: "Wenn du etwas hinzufuegst, was Auswirkungen auf das LAN hat,
sag Bescheid - dann weiss ich, woran es liegt, wenn es spaeter nicht
geht." Darum hier jede Aenderung daran, was das Spiel im Netz oeffnet oder
schickt. **Neue Eintraege kommen unten dazu**, mit Version.

| Seit | Wer | Richtung | Port | Wofuer | Wenn es blockiert ist |
| --- | --- | --- | --- | --- | --- |
| 0.13 | Gastgeber | eingehend | TCP 50505 | das Spiel selbst | niemand kann beitreten |
| 0.13 | Gast | ausgehend | TCP 50505 | das Spiel selbst | Beitreten scheitert ("KEINE ANTWORT") |
| 0.19 | Gastgeber mit `--online` | Router, UPnP (UDP 1900, HTTP) | - | Port im Router freigeben | nur Internet betroffen, LAN nicht |
| 0.20 | alle mit Konto | ausgehend | HTTPS 443 | Supabase (Konto, Zahlen) | Spielen geht, Zahlen warten im Journal |
| 0.32 | **jeder** (eigene Lobby) | eingehend | TCP 50505, bei Belegung bis 50512 | die eigene Lobby | man kann anderen beitreten, aber niemand einem selbst |
| 0.32 | **jeder** (eigene Lobby) | eingehend | UDP 50504 | Antwort auf die Lobbysuche | die eigene Lobby steht bei anderen nicht in der Liste |
| 0.32 | wer die Lobbysuche offen hat | ausgehend, Rundruf | UDP 50504 | Lobbys im Netz finden | Liste bleibt leer - Adresse von Hand geht weiter |
| 0.34.13 | **jeder** (eigene Lobby) | nur 127.0.0.1 | TCP 50505 (bis 50512) | die eigene Lobby, fuer den Tunnel; die Zeilen 0.32 oben gelten nur noch mit IM LAN SICHTBAR | - (lokal, keine Firewall-Abfrage) |
| 0.34.13 | Gastgeber mit Online-Code | ausgehend | HTTPS 443 (api.trycloudflare.com), TCP 7844 (Cloudflare) | den Quick Tunnel aufbauen | statt des Codes steht CLOUDFLARE NICHT ERREICHBAR; LAN geht weiter |
| 0.34.13 | Gast mit Code | ausgehend | HTTPS 443 (CODE.trycloudflare.com); lokal 127.0.0.1, freier Port | zur Lobby hinter dem Code | LOBBY NICHT ERREICHBAR, zurueck in die eigene Lobby |
| 0.34.155 | jeder (MITSPIELEN offen); Gastgeber mit Online-Code und Konto | ausgehend | HTTPS 443 (Konto-Server, Supabase) | die Serverliste lesen bzw. die eigene Lobby aushaengen (serverliste.py) | SERVERLISTE: ... in MITSPIELEN; LAN und Beitreten per Code gehen weiter |
| 0.34.253 | wer beim Konto angemeldet ist, sobald das Spiel das Konto braucht (Lobby, Seite FREUNDE) | ausgehend | HTTPS 443 (Konto-Server, Supabase) | Freunde und Einladungen: alle 30 s eine Anfrage, 8 s mit offener Seite (freunde.py); rund einmal je Stunde die Anmeldung erneuern (konto.py) | die Seite FREUNDE sagt es; Lobby und Beitreten per Code gehen weiter |
| 0.34.254 | Gastgeber und Gast mit Code | ausgehend | HTTPS 443 (cloudflare-dns.com) | fragen, ob der Name des Codes schon im Internet steht (`online.Namenswache`) | es wird wie vorher sofort verbunden; ein ganz neuer Code kann dann scheitern |
| 0.34.261 | Gastgeber mit Online-Code | ausgehend | HTTPS 443 (lobby.dustfront-9ea9dc.workers.dev), TCP 7844 (Cloudflare); lokal 127.0.0.1, freier Port | einen festen Tunnel leihen und betreiben (feste_tunnel.py) | die Lobby bekommt einen Quick Tunnel mit Wartezeit (0.34.13) |
| 0.34.261 | Gast mit einem deutschen Code | ausgehend | HTTPS 443 (lobby.dustfront-9ea9dc.workers.dev); lokal 127.0.0.1, freier Port | zur Lobby hinter dem Code | CLOUDFLARE NICHT ERREICHBAR; Codes mit englischen Woertern gehen weiter |

Was seit 0.32 anders ist als bei den Playtests davor: Frueher oeffnete nur
der Gastgeber einen Port, jetzt jeder (jeder sitzt in seiner eigenen
| 0.34.130 | Spielereintrag `ul`: je Waffe die Sekunden, die sie noch ueberhitzt ist (0, wenn keine). Brandflaechen in der Weltmeldung mit Feld 7 Dauer und Feld 8 Napalm (1/0). Napalm-Angriffe (`la`) mit Feld 6 Alter - daraus baut der Gast den Bombenplan und zeichnet die fallenden Bomben. Neue Netzklaenge `ueberhitzt`, `bomber` (mit Ort, wandert), `napalm_fall`; der ortlose Ton `jet` beim Napalm entfaellt. Neue Regel `fahrzeug_grenze`. | Gastgeber und Gast muessen 0.34.130 haben |
| 0.34.131 | Schlachtmeldung `fp`: je Eroberungspunkt [Besitzer, Stand mal 1000, Anzahl ROT im Kreis, Anzahl BLAU im Kreis] (nur auf Karten mit Front). Neue Gast-Nachricht `{"t": "einstieg", "wahl": "b2"}` (Basis 2) oder `"p5"` (Punkt 5): wo er nach dem Tod einsteigen will - der Gastgeber prueft beim Einstieg, ob er noch frei ist. Neue Karten `flusstal` und `kanalstadt` mit Kopfzeilen `basisN`, `punktN`, `wegN`, `fahrer` und den Kartenzeichen `+` (seicht), `%` (tief), `|` (Bruecke). | Gastgeber und Gast muessen 0.34.131 haben (und dieselben Karten) |
| 0.34.178 | Neue Spielart `sturmlandung` (MODI: sturmlandung, teams). Die Weltmeldung traegt `sm` = [stehende Masten ROT, BLAU]; die Masten selbst gehen als Geraete (Bild funkmast_rot/_blau), die Landung als Explosionsart `kapsel_einschlag`. | Die Versionspruefung weist 0.34.177 ab |
| 0.34.179 | Regel `schwierigkeit` gilt auch fuer die sechs neuen Spielarten (MODI-Schalter `stufen`); sie wirkt nur beim Gastgeber (Bots, Wellen, Zeiten), die Regeln gehen wie bisher mit. Bots zielen in STURMLANDUNG auf Funkmasten. | Die Versionspruefung weist 0.34.178 ab |
| 0.34.180 | Neue Regel `kameraden` (STELLUNG, Schalter, Vorgabe an): aus = keine Bot-Kameraden in ROT. | Die Versionspruefung weist 0.34.179 ab |
| 0.34.181 | Spielereintrag `ue` (nur solange jemand E zum Uebernehmen haelt): wie weit das Halten beim Gastgeber ist; der Balken des Gasts wartet darauf. Der Gastgeber puffert die Fahrt eines Gasts aus der gepufferten Bewegung (nicht mehr aus `k.will`), beurteilt E an einem Bot-Wagen nach dessen Lage zur Zeit, die der Gast sah (Rueckrechnung), und laesst einen Druck ins Leere 1,5 s weiter gelten. Regel `bots` hat je Spielart eine Vorgabe (MODI `bots_vorgabe`). Neuer Test `tests/gastprobe.py`: zwei Rechner mit eigener Tastatur, eigenem Bildtakt und Leitung mit Ping. | Die Versionspruefung weist 0.34.180 ab |
| 0.34.182 | Spielereintrag `kp` = [Rest der Fallzeit, Rest im Boden, Abwurfstelle x, y] (nur in der Hoellenkapsel, absprung.py). Der Gastgeber nimmt in der Kapsel nur die Richtung als Lenken; der Gast rechnet es vom letzten Stand (`p`, `en`, `ea`) mit seinen Eingaben voraus, nach denselben Kacheln. Die Kapsel-Effekte (`kapsel_einschlag`, `kapsel_auf`) zeichnen mit den neuen Bildern (art_kapsel.py). | Die Versionspruefung weist 0.34.181 ab |
| 0.34.185 | STELLUNG: die Schlacht-Meldung `st` ist jetzt [Welle, Bauzeit, Rest, offene Angreifer, Landungen, Durchbruch]; jede Landung [Nummer, x, y, Art, Wert, Name, Sekunden, Landezone, unterwegs]. Neue Regel `kameraden_zahl`. Karte `stellung.txt` neu (Satz `festung`, Kopfzeilen `zone:` und `landezoneN:`, die der Gast selbst liest). | Die Version muss gleich sein (0.34.185). |
| 0.34.183 | Neue Effektarten `hoellenkapsel_einschlag` / `hoellenkapsel_auf` (die Kapsel eines Menschen: rund, klein); Fallzeit des Absprungs 2,4 s statt 3,2 s. Die steckende Kapsel ist beim Gastgeber ein Ziel (Kugeln bleiben an ihr haengen). | Die Version muss gleich sein (0.34.183). |
| 0.34.186 | Truppenkapsel statt Fallschirmjaeger (truppenkapsel.py, art_truppenkapsel.py). Neue Abwurfart `truppenkapsel` in `sl` (Zone, dann Abwurf mit `alter` - der Gast zeichnet den Fall daraus). Neue Explosionsarten `truppen_einschlag`, `truppen_auf`, `truppen_rampen` (Code = Seite + 1): daraus legt jede Seite die stehende Kapsel selbst als Effekt an (Bolzen, Rampen, 60 s am Boden). Die vier Bots darin tragen `kp` wie in der Hoellenkapsel (Fall-Rest 0, Boden-Rest = bis sie aufstehen): der Gast zeichnet sie bis dahin nicht und rechnet nichts voraus. Der Kauf `truppenkapsel` steht auf der Nummer der Fallschirmjaeger; STELLUNG bringt in den Wellen 5, 8, 9 und 10 Kapseln statt Fallschirmtrupps. | Die Versionspruefung weist 0.34.185 ab |
| 0.34.187 | Neuer Kampfheli (`fahrzeug.Kampfheli`, Art `kampfheli`). Seine Netzfelder (`netz_extra`, 11 Werte): Kanonenwinkel, Gurt, Raketen, Lenkraketen, Salvenrest, Muendungsfeuer, die Einschlaege im Flug [Rest, Gesamt, x, y, Art] und die Lenkraketen im Flug [x, y, Hoehe, Winkel, Tempo, Rest, Ziel, Zielort]; der Gast zaehlt sie bis zur naechsten Meldung herunter und zeichnet daraus Leuchtspur, Rauchfaden und Lenkrakete. Schaden rechnet nur der Gastgeber (`LuftTeil.kampfheli_schritt`, Explosionsarten `jagd_einschlag`, `klein`, `panzer`, `heli_treffer`). Im Gefecht: SHIFT steigt und R sinkt in der Luft, F feuert die Lenkrakete. SCHLACHT: neuer Kauf `kampfheli` (DROPZONE: KAMPFHELI). | Die Versionspruefung weist 0.34.186 ab |
| 0.34.188 | Neue Effektart `rakete_einschlag` (Code = Groesse in Zehnteln * 1000 + Richtung, `effekte.raketen_code`) statt `klein` fuer die Raketen des Kampfhelis, zusaetzlich unter der Lenkrakete. Kampfheli hat einen Mitfahrerplatz (Schuetze): `besetzt_mit` > 0 zeigt ihn beim Gast; die Eingabe des Schuetzen (feuert, zielt, nahkampf, Zeiger) fuehrt beim Gastgeber die Waffen (`Gefecht._mitfahren`), die des Piloten dann nicht. Nachricht `belohnung` hat neu `bots` (0-9): Besatzung zum Fahrzeug, der Gastgeber prueft Plaetze, Preis (+1 je Bot) und Grenze. Fahrzeug-Extra des Tragschraubers/Kampfhelis: Hoehe bis 600 statt 200 (Anflug von oben). | Die Versionspruefung weist 0.34.187 ab |
| 0.34.189 | Abwurfliste `ab` der SCHLACHT-Meldung: neuntes Feld = gekaufte Besatzung (0-16, `Dropzone.besatzung`); der Gast zeichnet den fallenden Wagen damit besetzt. Namen der Insassen von Luftfahrzeugen beim Gast aus `fahrer_nummer` und `besetzt_mit` (nur Zeichnen, nichts Neues im Netz). | Die Versionspruefung weist 0.34.188 ab |
| 0.34.192 | Spielereintrag `eb` = Kennung des erfassten Fahrzeugs (0 fuer keines; der Einwegwerfer erfasst Fahrzeuge, auch Helis in der Luft) und `rw` = 1, solange eine erfasste Rakete auf ihn oder seinen Wagen fliegt (scharfe Warnung beim Gast). Geschosse in `schuesse`: achtes Feld = Hoehe im Bild (die erfasste Rakete steigt zum Heli). Schaden an Helis in der Luft mit der Art der Waffe, Flak mit eigener Art `flak` (nur beim Gastgeber). | Die Versionspruefung weist 0.34.191 ab |
| 0.34.193 | Netz: `rw` mit Abstand, neu `rn` (am Ende dieser Zeile). Gefecht beim Gastgeber: Bots erfassen mit dem Einwegwerfer (halten `zielt`), die erfasste Rakete fliegt mit `lenk_tempo` 340 und `lenk_dreh` 90, gelenkt `flugzeit_lenk` 12 s und `reichweite_lenk` 4200; die letzten `lenk_ab_zeit` 0,2 s lenkt sie nicht, vorbeigeflogen (`lenk_kegel` 90 Grad) verliert sie das Ziel und zerlegt sich in der Luft (Explosion "heli_treffer", die der Gast schon kennt). Spielermeldung: `rw` ist jetzt der Abstand der naechsten erfassten Rakete + 1 (0: keine, vorher nur 0/1), neu `rn` ihre Anzahl - danach pulst die Warnung beim Gast. Die Rauchfahne geht nicht uebers Netz: der Gast baut sie aus den gemeldeten Fluegen (Kennung, Bildname der Rakete). | Die Versionspruefung weist 0.34.192 ab |
| 0.34.177 | Neue Spielart `beutezug` (MODI: beutezug, teams, gegner). Keine neue Meldung: Punkte ueber `tp`, der Mech-Abwurf ueber `sl` (der Gast schaltet das Zeichnen der Abwuerfe ein, sobald `sl` kommt). | Die Versionspruefung weist 0.34.176 ab |
| 0.34.176 | Neue Spielart `konvoi` (MODI: konvoi, teams). Die Weltmeldung traegt `kv` = [Anteil der Route, Restzeit, [ROT, BLAU] am Wagen, Kontrollpunkte als Anteile, erreicht]. Der Wagen selbst geht wie jedes Fahrzeug. | Die Versionspruefung weist 0.34.175 ab |
| 0.34.175 | Neue Spielart `mechkoenig` (MODI: mechkoenig, teams). Keine neue Meldung: der Stand sind die Teampunkte (`tp`), Mech und Abwurfzone gehen wie Fahrzeuge und Dropzonen (`sl`) an den Gast. Abschuesse zaehlen hier nicht fuer das Team. | Die Versionspruefung weist 0.34.174 ab |
| 0.34.174 | Neue Spielart `evakuierung` (MODI: evakuierung, koop, gegner, revive). Die Weltmeldung traegt `ev` = [Phase, Restzeit, Relais [x, y, Stand, da, oben], Landezone [x, y] oder null]; `sl` (Dropzonen, Kapseln) geht jetzt auch ohne SCHLACHT mit, wenn Nachschub laeuft. | Die Versionspruefung weist 0.34.173 ab |
| 0.34.173 | Neue Spielart `stellung` (MODI: schlacht, stellung, koop). Die Schlacht-Meldung traegt `st` = [Welle, 1 in der Bauzeit, Restzeit, offene Angreifer]; der Gast zeichnet daraus die Anzeige oben. Neue Kaeufe bau_sandsack, bau_ausbessern, bau_mg (nur in STELLUNG, nur in der Bauzeit; gebaut wird beim Gastgeber ueber `kachel_aendern`, der Gast bekommt die Kacheln wie die Zerstoerung). Neue Karte `karten/stellung.txt`. | Die Versionspruefung weist 0.34.172 ab |
| 0.34.172 | Keine neue Meldung: die Truemmer (Stuecke aus dem Kachelbild) rechnet jeder aus der Effektart `bruch` selbst, gelandet malt er sie in seinen Boden; eine brennende Holzkiste ist eine Brandflaeche genau auf ihrer Mitte - der Gast erkennt sie daran und zeichnet Glut und Flammen. Sandsaecke werden nicht mehr geschoben. Nachschub: neue Ordnung der Tafel, dieselben Kaeufe und Nummern im Netz. | Die Versionspruefung weist 0.34.171 ab |
| 0.34.195 | Neue Spielart `ueberfall` (MODI: schlacht, ueberfall, teams, koop, stufen) auf der neuen Karte **HEERSTRASSE** (`karten/heerstrasse.txt` - beide brauchen die Datei). Neue Regeln `uf_leben` (WIEDEREINSTIEG) und `uf_punkte` (STARTPUNKTE) in der Lobby. Die Schlacht-Meldung traegt `uf` = [Form als Text, Fortschritt der Kolonne x 1000, Restzeit, Ziele [[Name, Art, x, y, Stand 0/1/2, Leben in Prozent]], gesperrte Stationen [Nummern], Leben [[Spielernummer, Rest oder -1]], Funkspruch]; der Gast zeigt daraus Ziele, Form, Zeit und Leben und sperrt Stationen in seiner Einstiegsliste ("KOLONNE NAH"). Kolonne, Formen, Entern und alles, was die Bots tun, rechnet nur der Gastgeber; die Fahrzeuge und Leute der Kolonne gehen wie alle anderen ueber die Weltmeldung. Gefecht beim Gastgeber: Granate und Rakete tragen ihren Schuetzen nur ins Protokoll der Kolonne ein (`welt.knall_urheber`, nicht als `von` an `welt.explosion` - das ginge an das Gehoer der Bots), damit sie eigene Granaten von Fallen unterscheidet; Bot-Fahrer allgemein: Wendeseite (`_wende_seite`), Feststecken erst ab `steckt_drehung` Grad Drehung. | Die Versionspruefung weist 0.34.194 ab |
| 0.34.196 | Kampfheli: in `netz_extra` hat jeder Eintrag von `einschlaege` ein sechstes Feld, die Hoehe, in der der Schuss einschlaegt (0 am Boden; vorher immer am Boden) - der Gast zeichnet Leuchtspur und Einschlag dort. Gefecht beim Gastgeber: Bots zielen auf Helis in der Hoehe (`bots.luft_punkt`), Schuesse des Kampfhelis treffen Luftziele (`luft.kampfheli_schritt`, `_heli_schuss_luft`), fliegende Helis stossen zusammen und nehmen Schaden (`luft.luft_stoss_schritt`, `K.LUFT_STOSS`, Abschuss als `rammen`), der Tragschrauber-Bot jagt Bodenziele. Keine neue Meldung. | Gastgeber und Gast brauchen 0.34.196 - mit 0.34.195 beim Gast schlagen Heli-Schuesse auf Luftziele scheinbar am Boden ein |
| 0.34.197 | Keine neue Meldung. Gefecht beim Gastgeber (ÜBERFALL): die Kolonne faehrt an einem einzelnen Feind vorn, der seit ein paar Sekunden nicht trifft, nach 6 s HALT vorbei (KONTAKT, `Kolonne._vorbei_ziehen`); der Funkspruch in `uf` kann "VORBEI, ..." enthalten. | Gastgeber und Gast sollen 0.34.197 haben (die Versionspruefung verlangt dieselbe Version); der Gast rechnet von der Kolonne nichts selbst |
| 0.34.264 | Der Druck `faehigkeit` geht nicht mehr hinaus: in die Hand nimmt sie jeder bei sich (`werkzeug.py`). Neu in der Eingabe: der Druck `platzieren` (Linksklick) und dazu `pl` = [Art, x, y, Zeiger x, Zeiger y] - welche Faehigkeit der Spieler sah, wo er dabei stand und wohin er zeigte. Der Gastgeber legt sie von dort aus, wenn das hoechstens `K.WERKZEUG_HAND["gast_abstand"]` neben dem liegt, wo er ihn hat (sonst von seinem Ort aus), und prueft Platz, Pause und ob er die Faehigkeit ueberhaupt gewaehlt hat. |
| 0.34.256 | Wirkung `p`, Art `f` (Schneespur): ein einzelner Fussabdruck am Ort der Meldung, die beiden Werte sind jetzt seine Richtung (Einheitsvektor); vorher der Querabstand eines Paars. |
| 0.34.239 | Kein neues Feld. `spieler` in der Ansage der Lobby (LAN-Suche `lan.py` und Tabelle `lobby`) zaehlt nur noch echte Spieler, ohne Bots. SCHNELLES SPIEL (`schnellspiel.py`) verlaesst sich darauf. Beitritt und Willkommen unveraendert. |
| 0.34.237 | Kein neues Feld. `bolzer` und `nagler` haben einen Eintrag in `K.MUNITION["vorrat"]`: beide Seiten rechnen den vollen Vorrat daraus, also dieselbe Version. |
| 0.34.235 | Wirkungen: `p` (Kleinkram: Wolke, Huelse, Anschlag, Spritzer, Schneespur, Aufprallstaub), `u` (Aufschrift ueber der Welt), `q` (Kameraschlag). `NETZKLAENGE` ist jetzt **jeder** Klang aus `K.KLANG_NAMEN` ausser `K.EIGENE_KLAENGE`. Spielereintrag: `hi` (Hinweis fuer genau diesen Spieler), `ku` (Uhren), `fw` (gewaehlte Faehigkeit), `sc` (Schild), `bl` (leuchtet auf). Fahrzeug: Feld 28 `netz_mehr` (Ruck, Takte, Magazine, Uhren, `lm` Hoechstleben, `bl`), Lebensanteil auf drei Stellen, Magazine in Feld 20 mit Basis 1000. `gegner` Feld 9, `geraete` Felder 8 (Schatten) und 9 (1 leuchtet auf, 2 brennt), Granaten Felder 8 und 9 (Schatten, klebt auf einem Wagen). Etwa 4 % mehr Verkehr. | Gastgeber und Gast brauchen dieselbe Version (wie immer). Fehlt beim Gast ein Effekt: `tests/test_gastspiegel.py --nur ...`; kommt er doppelt, fehlt `@beidseitig` (`gastwirkung.py`). |
| 0.34.234 | Keine neue Meldung. In `NETZKLAENGE` ersetzen `atom_flug` (das Flugzeug vor dem Abwurf) und `atom_fall` (neu) die Klaenge `atom_bomber`, `atom_ab` und `atom_schirm`. Die fallende Bombe zeichnet jeder aus dem Alter in `hl` (`atombombe.py`). |
| 0.34.232 | AUTOBALL (7.6d): neue Spielart `autoball` (MODI: ball, teams) mit Regel `tore` und eigener Karte `karten/arena.txt` (beide brauchen die Datei; Kopf: `ball`, `anstoss_0`, `anstoss_1`, `tor_0`, `tor_1`). Weltmeldung neu `ball` = `[x, y, ebene, vx, vy]` und `ab` = `[Anstoss-Rest, Jubel-Rest, Verlaengerung 0/1, Torteam, Schuetze, {Nummer: Tore}]`, beide nur, wenn ein Ball da ist. `fahrzeuge` je Wagen Feld 26 Boostvorrat (0 bis 100) und Feld 27 Boost brennt (0/1). Der Gast schickt nichts Neues: der Boost ist `feuert`. Klaenge `autoball_stoss`, `autoball_tor`, `autoball_boost`, `autoball_pfiff`. | Die Versionspruefung weist 0.34.230 ab |
| 0.34.231 | Keine neue Meldung, aber vier neue Namen in `NETZKLAENGE`: `atom_bomber`, `atom_ab`, `atom_schirm`, `atom_fall` (der Bomber des Atomschlags, nur der Gastgeber spielt sie aus). Bomber und Bombe zeichnet jeder aus dem Alter in `hl`; beim Gast laeuft es seit der letzten Meldung weiter (`Atomschlag.empfangen`, `schlaege._alter`). Beim Gastgeber trifft der Atomschlag jetzt auch Fliegende (sie stuerzen ab, der Gast sieht es ueber Hoehe und `kaputt` wie beim Abschuss) und zerstoert jedes Fahrzeug im Kreis. |
| 0.34.229 | Keine neue Meldung. Der Gastgeber wartet vor der Runde bis zu 18,5 s auf den Vorspann der anderen (vorher 16 s, die laengsten Kartenszenen dauern 17 s). |
| 0.34.228 | Keine neue Meldung. **Beim Gast laeuft jetzt die Weltuhr** (`welt.zeit`, vorher stand sie auf 0, weil er `Welt.schritt` nie ruft): daran hing der Blitz des Atomschlags (Bild blieb weiss, seit 0.34.220), dazu Spuren, Flammen und das Nachfordern fehlender Kacheln. Atomschlag: Kreis 700, Schaden draussen bis 1000 (`K.ATOMSCHLAG`), Pilz rechnet jeder selbst (`atompilz.py`), die Mauern faellt der Gastgeber. Der Balken beim Uebernehmen folgt der Bestaetigung des Gastgebers. Beide muessen dieselbe Fassung haben, sonst passt der rote Kreis nicht zum Schaden. |
| 0.34.227 | **Fehler behoben:** der Spielereintrag der Weltmeldung hatte `zi` doppelt (zielt / Zier aus dem Shop) - die Zier heisst dort jetzt `zr` (im `hallo` und in `aussehen` bleibt es `zi`). Neu im Spielereintrag: `ti` = [wer, Waffe, Meter, Leben], solange jemand liegt oder tot ist (nie bei Bots). Neu in der Weltmeldung: `mz`, die Zeichen fuers Team; jeder zeigt nur die der eigenen Fraktion (`komfort.py`, `K.MARKE`). Neue Meldungen des Gasts: `marke` (Ort und Ebene; was dort steht, entscheidet der Gastgeber) und `ping` (Uhrzeit des Gasts; der Gastgeber schickt sie als `pong` zurueck, am Puffer des Gasts vorbei). Legt die Leitung eines Online-Codes auf, wartet der Gast bis zu `K.KOMFORT["grund_warten"]` auf den Grund von cloudflared. |
| 0.34.226 | Nichts am Protokoll: nur Texte (Menues, Rundentafel, Nachschub, Hilfen). Ansagen des Gastgebers kommen weiter als Text an, deshalb brauchen beide dieselbe Version. |
| 0.34.225 | Zwischensequenzen (docs/SEQUENZEN.md). Weltmeldung `au` = [Nummer, Szene, Sekunden, wie viele noch zuschauen], solange der Gastgeber vor der Runde auf den Vorspann der anderen wartet (die Runde steht, hoechstens `K.SEQUENZ["auftakt_hoechstens"]`). Neue Meldungen des Gasts: `auftakt` (`nr`: fertig oder uebersprungen) und `szene` (`an` 1/0: sieht seine Schlussszene; solange steht die Uhr der Siegtafel, hoechstens `ende_hoechstens`). Ansagen `an` haben ein viertes Feld, die Kennung eines Funkbilds oder leer. Die Szenen selbst rechnet jeder fuer sich. |
| 0.34.224 | Neues Feld `zi` neben `sk`: vier Kennungen aus dem Demo-Shop (Leuchtspur, Kapsellack, Auftritt, Titel) - im `hallo`, in `aussehen` und im Spielereintrag der Weltmeldung (dort nur, wenn etwas angelegt ist). Jede Seite nimmt nur an, was in `K.LADEN` steht (`laden.zier_saeubern`). Farbige Geschosse reisen als Bildname `geschoss_<farbe>` wie bisher `geschoss`; der Lack der Kapsel steckt vorn in der Zahl von `kapsel.kodieren` (* 100000). |
| 0.34.223 | Keine neue Meldung. Beide rechnen den Abpraller an Mauer und Fels jetzt aus der getroffenen Flaeche (`entities._stoss_achsen`), darum muessen beide dieselbe Fassung haben. Beim Gastgeber: Monster greifen Fahrzeuge an ihrem Umriss an, Fliegende sind kein Ziel, `atomschlag` ist in UEBERFALL gesperrt (`ATOMSCHLAG["gesperrt"]`). |
| 0.34.221 | Neue Lobby-Regel `lauftempo` (100/115/130/150): geht mit den Regeln an den Gast; beide setzen `welt.lauf_faktor`, damit die Vorhersage des Gasts gleich schnell laeuft. |
| 0.34.220 | Brennen: viertes Feld in `zs` des Kaempfers (Rest in s), neuntes Feld im Gegnereintrag (1 = brennt) - die Flammen legt der Gast selbst an. Schlachtmeldung `hl`: Heilfelder und Atomschlaege [Art 0/1, x, y, Seite, Alter]. Neue Wirkung `atom` (Radius): Blitz, Pilz, Druckwelle; die Zerstoerung geht ueber `kachel_log` wie jede andere. Ansage und Rueckzaehlung des Atomschlags ueber die gemeinsame Ansage (0.34.207). |
| 0.34.217 | Lobby: PVP, PVE, PVPVE, TEAM, VERSUS und HUEGEL bieten jede Karte an (`alle_karten` in `MODI`). Keine neue Nachricht im Netz; die Kartenwahl gilt aber nur, wenn Gastgeber und Gast dieselbe Version haben. Dazu: TAB oeffnet in PVP/PVPVE mit NACHSCHUB das Nachschubmenue (in 0.34.216 nur die Punktetafel). |
| 0.34.216 | Neue Regeln `pvp_nachschub` (an/aus) und `pvp_punkte` (Startpunkte) fuer PVP und PVPVE. Mit AN gilt dort das Nachschubmenue wie in SCHLACHT: der Gast schickt `belohnung` wie bisher, der Gastgeber nimmt sie jetzt auch ausserhalb der SCHLACHT an (`Gefecht.kauf_an`), Punkte gehen wie gehabt ueber `pk`, Abwuerfe ueber `sl`. |
| 0.34.215 | Neue Nachricht vom Gast: `{"t": "name", "name", "kt"}`, wenn er sich angemeldet, abgemeldet oder umbenannt hat (`_name_beobachten`); der Gastgeber setzt Name und Konto des Kaempfers und merkt sie fuer die Statistik (`_namen_merken`). Der Gast uebernimmt das Feld `n` der Weltmeldung jetzt jedes Mal, nicht nur beim ersten Sehen. Vorher hiess, wer sich nach dem Oeffnen der Lobby anmeldete, weiter SPIELER mit dem Ende seiner Adresse. |
| 0.34.214 | Keine neue Meldung, kein neues Feld, Karten unveraendert. Gefecht: Flieger-Bots ohne Front suchen (`BotHirn._luft_suchort`) statt zur Kartenmitte zu fliegen; ein Tragschrauber wird in der Luft nie langsamer als `flug_min`, auch nach einem Stoss; der Anlauf am Boden weicht Waenden und Nachbarn aus und setzt notfalls zurueck; was fliegt, haelt am Boden keinen Wagen mehr auf (`_nahe_fuer_passt`). Alles beim Gastgeber gerechnet, der Gast bekommt Orte und Tempo wie bisher. |
| 0.34.213 | Keine neue Meldung, kein neues Feld, Karten unveraendert. Gefecht: ein Schild haelt den Strahl von Flammenwerfer und Mech-Flammenwerfer, wenn es zur Duese schaut (`schaden_an strahl=True`, nur beim Gastgeber gerechnet); wer dahinter steht, wird nicht getroffen, und die brennenden Streifen landen davor. Das Bild des Stroms endet bei Gastgeber und Gast am Schild (`Welt.schild_im_weg` in `flammen_ausstossen`). Napalm wird neu gezeichnet (`art_napalm.py`), allein aus Kennung, Ort und Staerke der Brandflaeche - nichts Neues im Netz. |
| 0.34.212 | Keine neue Meldung, kein neues Feld, Karten unveraendert. Nur beim Gastgeber gerechnet, aber Gefecht: das Schild haelt nur noch Kugeln, Rohrgeschosse und Schlaege aus der Richtung, aus der sie kamen (`entities.schaden_an` gibt `schild_von` an `Kaempfer.schaden`) - keine Explosion, kein Feuer, keine Rakete; die Raketen des Kampfhelis (Rechtsklick) treffen Blech als `spreng` statt `hohlladung` (`K.KAMPFHELI raketen art`); Bots in Fahrzeugen sehen hoechstens so weit wie ein Spieler darin; Bots meiden liegende Sprengfallen nicht mehr; die Kolonne (UEBERFALL) zieht nach `halt_lang` s ohne Treffer auch an einem staerkeren Feind vorbei; Blick und Flaechenfeuer der Bots. Der Testmodus kann ein Match laufen lassen (nur lokal). | Gleiche Version noetig. |
| 0.34.209 | Keine neue Meldung, kein neues Feld, Karten unveraendert. Nur das Bild: das Wasser wird je Bodenblock in einem Stueck gemalt (wasser_bild.py) statt in Kachelbildern; jeder zeichnet es fuer sich. | Gleiche Version noetig. |
| 0.34.208 | Keine neue Meldung, kein neues Feld. Nur beim Gastgeber gerechnet (die Bots): Merkzettel je Denkschritt, Doppelte ueber ein Raster, Bergen rechnet nur der Retter (gleiches Ergebnis wie 0.34.207); Denktakt nach Lage ab 30 Bots oder mit der Fernregel - ruhige Bots denken nur, wenn sie ohnehin hinsehen (jeden 16. bis 24. Schritt), Bots in Not oefter, Weckreize (Treffer, Kamerad faellt, neuer Befehl, Zuruf, Schuss nah) lassen sofort denken. Der Gast sieht wie bisher nur die Figuren. | Gleiche Version noetig. |
| 0.34.207 | Weltmeldung: neues Feld `an` = [Nummer, Text, Dauer], solange eine Ansage der Spielart steht (`Gefecht.ansagen`: STELLUNG, ÜBERFALL, EVAKUIERUNG, KONVOI, MECHKÖNIG, BEUTEZUG); der Gast zeigt jede Nummer einmal (`_spielansage_lesen`). Vorher sah nur der Gastgeber diese Ansagen. Kapseln (Waffen-, Truppen-, Hoellenkapsel) beginnen hoeher (`K.KAPSEL_START_BILD`) und fallen laenger - Gastgeber und Gast muessen dieselben Zahlen haben, sonst stimmt die Landezeit nicht. Wer zieht oder aufhilft, wird mit dem Bild `*_greifen` (ohne Arme) gezeichnet, zum Liegenden gedreht, die Arme zeichnet jeder selbst aus `zieht`/`hilft` (keine neue Meldung). Nur beim Gastgeber gerechnet: liegende Bots einer Seite, auf der keiner mehr steht, sterben sofort (`_niemand_hilft`); Zielfehler, Vorhalt, Schreck, Blick und Zange der Bots. |
| 0.34.206 | Keine neue Meldung. Nur beim Gastgeber gerechnet (Trupps einer Armee, ihre GOAP-Bots): Deckungsplaetze werden angemeldet, Stellungen anderer Trupps zaehlen als belegt, Trupps am selben Gegner teilen sich die Front; Trupps ohne Armee (Runden) wie bisher; Testmodus und Armee stellen nur noch innerhalb der Karte auf (`Welt.platz_innen`). Der Gast sieht wie bisher nur die Figuren. | Gleiche Version noetig. |
| 0.34.205 | Keine neue Meldung. Die Karte HEERSTRASSE (ÜBERFALL) ist neu erzeugt: Strasse 9 statt 7 Kacheln, Umwege 7 statt 5, Schlucht und Depot-Tor breiter - Gastgeber und Gast muessen dieselbe Karte haben. Die Kolonne (`kolonne.py`, nur beim Gastgeber gerechnet) faehrt in Reihen nebeneinander; der Gast sieht wie bisher nur die Wagen. |
| 0.34.204 | Keine neue Meldung. Die Regeln (`regeln.saeubern`) kennen jetzt die Art der Karte (`regeln.karten_art`, K.KARTEN_ARTEN) und bieten je Spielart nur passende an (`MODI karten`); angenommen wird weiter jede Karte, die es gibt. Beim Wechsel der Spielart im Rundenplan stellt der Gastgeber die Karte um (`regeln.modus_folgen`) und schickt den Plan wie immer. Spielarten mit `eigenes_ende` zeigen RUNDE ENDET NACH nicht mehr; `Gefecht.schlacht_seite` nimmt in STELLUNG und UEBERFALL die Vorgabe der Karte (`regeln.wirksam`). | Gleiche Version noetig. |
| 0.34.203 | Keine neue Meldung. Neue Fahrzeugart `flakpanzer` (ein Panzer: dieselben Felder der Fahrzeugliste wie der Panzer, der Aufbau heisst `flakpanzer_turm` und dreht wie der Panzerturm; mit Insasse `flakpanzer_turm_<skin>`), neue Bilder `flakpanzer`, `flakpanzer_wrack`, `flakpanzer_schatten`. Er schiesst wie der Flakwagen (`flak_kanone`, Leuchtspur `flak_schuss`). Neue Belohnung `flakpanzer` im Nachschub. Ein Gast ohne diese Version kennt die Art nicht. | Gleiche Version noetig. |
| 0.34.202 | Keine neue Meldung. In der Geraeteliste (`geraete`) kommen neue Bildnamen: `sprengfalle_platte_scharf` und `sprengfalle_draht_scharf` (die ausgeloeste Falle blinkt), und `sprengfalle_platte` (16 x 16) und `sprengfalle_draht` (12 x 84, mit dem Draht) haben neue Masse. Die Faehigkeit STOLPERDRAHT (Taste C) legt der Gastgeber am Zeiger des Spielers (`stolperdraht_platz`). | Gastgeber und Gast brauchen 0.34.202 (die Versionspruefung verlangt dieselbe) |
| 0.34.201 | Keine neue Meldung, aber neue Felder: die Eingabe des Gasts hat `fh` (F gehalten - Kampfheli erfasst ein Ziel wie der Raketenwerfer); `netz_extra` des Kampfhelis traegt an Stelle 11 die Erfassung (0 bis 1) und an Stelle 12 die Kennung des erfassten Ziels, jede Lenkrakete `[x, y, Hoehe, Winkel, Tempo, Kennung]` (der Gast laesst sie mit dem Tempo weiterfliegen und zeichnet ihre Rauchspur). Stacheldraht legt der Gastgeber am Zeiger des Gasts (`stacheldraht_platz`). In der Flugliste ist der Winkel von Geschossen und Raketen auf dem Weg zu einem Heli jetzt der im Bild (mit dem Steigen, `bild_tempo`), nicht mehr der am Boden. Gefecht beim Gastgeber: Heli-Landen nur solange E gehalten ist (`_landen_halten`, `landen_abbrechen`), Truppkapsel mit 6 Bots, Selbstschussanlage mit Bogen (`im_bogen`) und als Bot-Ziel in `welt.bot_ziele`, Werfer-Bots verteilen ihre Salven (`_werfer_belegt`). | Gastgeber und Gast brauchen 0.34.201 (die Versionspruefung verlangt dieselbe) |
| 0.34.170 | Zerstoerbare Kacheln: die Weltmeldung traegt `kz` = [Runde, Zahl, neue Eintraege [ebene, tx, ty, kachel]]; liegt ein Gast zurueck, schickt er `kacheln_bitte`, der Gastgeber antwortet nur ihm mit `kacheln` (kr, liste). Neue Runde: Rundennummer steigt, beide setzen zurueck. Der Gast zerstoert nicht selbst (`Welt.zerstoerung_an`). Effektart `bruch` (Radius = Material * 100000 + Kraft * 1000 + Richtung). Neue Kaeufe brecher, glutstampfer, bollwerk. | Die Versionspruefung weist 0.34.169 ab |
| 0.34.169 | Geschosse mit `durch_gelaende` (Jagdkanone) fliegen durch Gelaende bis zu dieser Widerstandsstufe (K.WIDERSTAND, Baum/Kaktus); der Gast rechnet seine Geschosse mit denselben Daten. Effekt `jagd_durch`: Stoff 2 = Holz (Radius = 200000 + Weite * 1000 + Richtung). Huelsen und Bots (Anlegen, Niederhalten) rechnet der Gastgeber. Neue Fahrzeugarten `brecher`, `glutstampfer`, `bollwerk` (fahrzeug.ARTEN); `netz_extra` traegt die Magazine (je zwei Stellen) bzw. beim BOLLWERK Flak-Rest * 100 + Schildstand in Zehnteln; Flamme und Flak-Leuchtspur gehen ueber Schussknall und `flak_schuss` wie bisher. | Die Versionspruefung weist 0.34.168 ab |
| 0.34.168 | Nichts Neues im Netz. Bots (Sicht, Zielfernrohr, Peilfeuer, Spruenge, Front, Deckung) - die rechnet der Gastgeber. | Gleiche Version empfohlen |
| 0.34.167 | Nichts Neues im Netz. Fahrzeuge leuchten nur bei Treffern ab 5 Schaden auf. | Gleiche Version empfohlen |
| 0.34.166 | Nichts Neues im Netz. Zahlen des SCHREITERS (Leben, Panzerung, Raketen gegen Blech) - die rechnet der Gastgeber. | Gleiche Version empfohlen |
| 0.34.165 | Nichts Neues im Netz. Der Kugelblitz trifft den Schuetzen wieder nur mit dem Platzen (Schaden rechnet der Gastgeber). | Gleiche Version empfohlen |
| 0.34.164 | Wirkung `k` (Klang): beim Ruf eines Gefallenen als Feld 6 seine Seite - der Gast spielt ihn nur, wenn es seine ist (ohne Feld wie bisher). Abwuerfe `medkit` und `munition` fallen als Kapsel: der Gast rechnet ihre Hoehe aus dem Alter (kapsel.ist_kapsel), Einschlag und Aufsprengen kommen als Effekte `kapsel_einschlag`/`kapsel_auf` wie bei den Waffen. Die Peilung der Bots rechnet nur der Gastgeber. | Gastgeber und Gast brauchen 0.34.164 (ein aelterer Gast zeigt die Kiste am Schirm, wo die Kapsel faellt) |
| 0.34.163 | Neue Fahrzeugart `schreiter` (Mech) in der Weltmeldung; Feld 20 (Zusatzwert je Art) traegt bei ihr die Zahl der Raketen. Seine Schritte (Klang, Staub, Fussabdruck, Ruckeln) und das Surren der Servos rechnet der Gast selbst aus dem gemeldeten Tempo, der Gier und dem Rumpfwinkel (Schwer.staub_gast) - dafuer geht nichts zusaetzlich uebers Netz. Neue Fahrzeugwaffen `mech_mg` (Wirkung "s") und `mech_raketen` (Raketen wie das Raketenbuendel). | Gastgeber und Gast brauchen 0.34.163 (ein aelterer Gast kennt die Art nicht und zeigt einen Buggy) |
| 0.34.161 | Nichts im Netz. Das Gefecht kennt Armeen (armee.py, nur Testmodus): sie laufen beim Gastgeber nach den Trupps; in Runden gibt es keine, dort aendert sich nichts. | Gleiche Version empfohlen |
| 0.34.160 | Wirkung "s" (Schuss): zwei Felder mehr - Nummer des Schuetzen und [vorn, seite, Winkel] der Muendung in seinem Blick. Der Gast haengt den Blitz an die Figur, wie er sie zeichnet; ohne die Felder (aelterer Gastgeber) wie bisher am gemeldeten Ort. | Gastgeber und Gast brauchen 0.34.160 |
| 0.34.159 | Nur Gastseite, keine neue Meldung: der Gast fuehrt den Balken fuers Uebernehmen eines Bot-Wagens selbst; meldet der Gastgeber ihn im Wagen (`fz`), endet die Vorhersage der Figur sofort. | Gleiche Version empfohlen |
| 0.34.158 | Gefecht: E an einem Wagen mit einem Bot der eigenen Seite reicht weiter, je schneller der Wagen faehrt (einsteigen + rand + Tempo * nachlauf) - beim Gastgeber wie im Hinweis des Gasts; beim Krad entscheidet die Seite (Fahrer oder Beiwagen). | Gastgeber und Gast brauchen 0.34.158 |
| 0.34.157 | Regelwerk: neue Regel `magazine` (Zahl, Vorgabe 3; gilt mit `knapp`). Gefecht: Bots am Steuer bremsen, solange ein Mitspieler E zum Uebernehmen haelt; Krad von der Fahrerseite uebernehmbar; Figuren werden sofort aus Wagen geschoben; Wagen, die sich beruehren, kommen voneinander weg; seitlich anliegende Wagen werden nicht mitgeschoben; Wagen in Mauern ruecken frei; Lastwagen haben am Steuer eines Menschen eine eigene Kraft rueckwaerts (Bots wie bisher); ohne knappe Munition keine Munitionskisten. Gast: die Vorhersage der eigenen Figur stoesst an Wagen (auch wenn sie nur Bilder sind), die des eigenen Wagens kommt wie der Gastgeber aus Beruehrungen frei. | Gastgeber und Gast brauchen 0.34.157 |
| 0.34.156 | Effekt `jagd_abprall`: Radius = (Achse + 1) * 1000 + neue Richtung (Achse 0 senkrechte, 1 waagrechte Wand); unter 1000 nur die Richtung wie bisher. Die Jagdkanone fliegt 1800 statt 900 px/s (die Geschossmeldung traegt das Tempo ohnehin). | Die Versionspruefung weist 0.34.155 ab |
| 0.34.155 | Gerufene Waffen fallen als Kapsel: Abwuerfe der Art `waffe_*` ohne Schirm, die Hoehe rechnet der Gast aus dem Alter (kapsel.py). Neue Effekte `kapsel_einschlag` und `kapsel_auf` (Radius = Laenge * 1000 + (Seite + 1) * 100 + Winkel / 4) und `jagd_durch` (Radius = Blech * 100000 + Weite * 1000 + Richtung). Neue Beute `waffe_spule`. Serverliste: HTTPS zum Konto-Server, kein neuer Port. | Die Versionspruefung weist 0.34.154 ab |
| 0.34.154 | Spielereintrag `fz` (nur fuer einen Gast am Steuer): [x, y, Winkel, Tempo x, Tempo y, Gier, Radeinschlag, Kennung, Ebene, fest] - daraus sagt der Gast seinen Wagen voraus (gastseite.py). Am Steuer puffert der Gastgeber die Fahrt eines Gasts (Eingabepuffer wie 0.34.104, auch bei `eingabe_puffer` aus; Handbremse und Stick gehoeren dazu). Fahrzeugeintrag Feld 24/25: MG-Hitze und Sperre. Neue Effekte `jagd_einschlag`, `jagd_abprall`, `mg_heiss`, `stuetze_auf`. Beute `waffe_<name>` (gerufene Waffe, Bild `waffe_<name>`). Endwerte je Spieler mit `stat`. | Gast faehrt wie bisher (Stand des Gastgebers), wenn `fz` fehlt; die Versionspruefung weist 0.34.153 ab |
| 0.34.153 | Keine neuen Pakete. Beim Gast rollen Wagen bei spaeter Meldung mit ihrem gemeldeten Tempo weiter (`K.NETZ` `fahrzeug_vorhalt`) und gleiten von der gezeigten Stelle zur neuen Meldung; die Kamera folgt am Steuer dem gezeichneten Wagen. | Gast
| 0.34.151 | Nichts am Netz und nichts am Gefecht: nur das Hauptmenue zeichnet mit den Bausteinen des Spiels. | Die Versionspruefung weist 0.34.150 ab - Gastgeber und Gast brauchen 0.34.151 |
| 0.34.150 | Protokoll unveraendert. cloudflared kommt nicht mehr aus `tools/cloudflared`, sondern wird beim ersten Online-Spiel vom Release geladen (`online.Lader`); `Tunnel` und `CloudflaredZugang` haben den Zustand "laedt" und starten danach von selbst. Ein Gast ohne cloudflared nimmt den Weg ohne (`wszugang.py`) nur noch, wo es fuer das System keins gibt oder auf iOS. | Die Versionspruefung weist 0.34.149 ab - Gastgeber und Gast brauchen 0.34.150 |
| 0.34.149 | Nichts am Netz und nichts am Gefecht: `Gefecht._fahrzeuge_schieben` und die Bots (`_gefahren_sammeln`, `granate_nah`, `braucht_schutz`) rechnen dasselbe in derselben Reihenfolge, nur schneller - nachgewiesen mit gleichem Zustand Schritt fuer Schritt in 8 Gefechten. Neuer Schalter BILD AUF DER GPU ist nur Darstellung. | Die Versionspruefung weist 0.34.148 ab - Gastgeber und Gast brauchen 0.34.149 |
| 0.34.148 | Nichts am Netz: nur die Darstellung (Bild ueber den Renderer der Grafikkarte, `Gefecht._hochaufloesend_an` gilt jetzt auch mit GRAFIKKARTE). | Die Versionspruefung weist 0.34.147 ab, obwohl sich am Netz nichts aendert - Gastgeber und Gast brauchen 0.34.148 |
| 0.34.147 | Tragschrauber Feld 20: Zusatzwert mit Feld 6 Flughoehe in Ebenen (`flugstufe`) und Feld 7 zu tief (1/0, fuer die Anzeige). Eingabe: in der Luft steigt RMB (`zielt`, Flanke) eine Ebene, `nachladen` (R) sinkt eine - rechnet der Gastgeber. Teamfarben und Kartenzeichen sind nur Darstellung. | Gastgeber und Gast muessen 0.34.147 haben |
| 0.34.146 | Fahrzeugeintrag Feld 21 Hoehe im Sturz ueber eine Kante (0 = steht), Feld 22 Hoehe des ganzen Sturzes, Feld 23 Kippen der Nase in Grad (auch das Nachwippen nach dem Aufschlag). Der Gast zeichnet den Wagen damit fallend (render.fahrzeug_fliegend) und laesst die eigene Ansicht mitsinken. Neue Explosionsart `fahrzeug_aufprall` (Radius = Fallhoehe). Die Luft-Explosionsarten (`flak` ueber dem Boden, `luft_kiste`, `luft_mensch`, `fallschirm_riss`, `bombe_los`, `heli_treffer`) legt jede Seite selbst auf die oberste Ebene am Ort (`Welt.oberste_ebene`). Gefecht: Bomben, Raketen, Napalm, Abwuerfe, Fallschirmjaeger und Landungen treffen die oberste Ebene; das rechnet der Gastgeber. | Gastgeber und Gast muessen 0.34.146 haben |
| 0.34.145 | Keine neuen Pakete. Gefecht: der Kameradenschutz besetzter Wagen gilt wieder (0.34.144 zurueckgenommen); wer im Wagen sitzt, beschaedigt ihn nur mit Explosionen. Rechnet der Gastgeber. | Gastgeber
| 0.34.144 | Keine neuen Pakete. Gefecht: Fahrzeuge nehmen wieder Schaden von der eigenen Seite (nicht von ihren Insassen); Werfer mit 160 Leben und kleinerer Explosion. Rechnet der Gastgeber. | Gastgeber
| 0.34.143 | Keine neuen Pakete. Neue Klaenge in NETZKLAENGE (vom Gastgeber gemeldet): `werfer_anflug`, `bombe_ab`, `bombe_fall` und die Motoren `buggy_motor`, `krad_motor`, `lkw_motor`, `rotor`. Werferstart und Einschlag klingen in den Effekten selbst (`werfer_start`, `einschlag`), die der Gast ohnehin nachspielt. Bots sitzen im Beiwagen des Krads auf und schiessen von dort (der Gast sieht sie dort wie einen Menschen). Beim Neustart baut der Gast die Minikarte gleich mit und rechnet die Zeit des Aufbaus nicht nach. | Gastgeber und Gast
| 0.34.142 | Keine neuen Pakete. Beim Gastgeber denken Bots in grossen Runden seltener, und Bots weit weg von jedem Menschen (auch Gaesten) rechnen im halben Takt. | Gastgeber und Gast muessen 0.34.142 haben |
| 0.34.141 | Keine neuen Pakete, keine neuen Regelwerte. Nur Darstellung: der Gast blendet seine vorausgerechnete eigene Figur zwischen zwei Schritten ein (gastseite._vorhersage_zeigen merkt den vorigen Ort), wie die Kamera. | Gastgeber und Gast sollten 0.34.141 haben |
| 0.34.140 | Keine neuen Pakete. Neuer Klang `platsch` in der Liste der Klaenge, die der Gast gemeldet bekommt. Regelwerte geaendert: Schwimmen im tiefen Wasser (der Gast zeichnet Schwimmer selbst aus der Karte), Treffer nur am Kopf, kein Freundbeschuss auf besetzte Wagen, Wiedereinstieg setzt Medkits zurueck, Kolonne der Bot-Wagen, Fahrphysik (Zurueckrollen). | Gastgeber und Gast muessen 0.34.140 haben |
| 0.34.139 | Keine neuen Pakete. Regelwerte geaendert: Bots am Steuer weichen vorausschauend aus (Mauern, leere Wagen, Wracks, eigene Leute). Der Gastgeber rechnet es, der Gast sieht nur die Fahrt. | Gastgeber und Gast muessen 0.34.139 haben |
| 0.34.138 | Zusatzwert des Tragschraubers (`netz_extra`) hat ein fuenftes Feld: wie lange die naechste Bombe noch laedt (s, 0 = voll). Neuer Klang `anflug` in der Liste der Klaenge, die der Gast gemeldet bekommt. Regelwerte geaendert (Flakwagen fuer Menschen, Volltreffer, Punkte). | Gastgeber und Gast muessen 0.34.138 haben |
| 0.34.135 | Der Gastgeber wendet die Eingaben der Gaeste sofort an (NETZ `eingabe_puffer` aus; der Puffer verzoegerte Dash und Laufen um bis zu 200 ms). Der Abspielpuffer des Gasts haelt hoechstens 80 ms (`puffer_hoechstens`). Das Paketformat bleibt gleich; Regelwerte (Laufen, Punkte, Rueckwaertsgang, Spulengewehr, Bomben, Werfer-Zonen) und die Karten FLUSSTAL und KANALSTADT geaendert. | Gastgeber und Gast muessen 0.34.135 haben |
| 0.34.132 | Regel `schlacht_seite` nimmt 1 bis 150 an, je nach Karte (Kopfzeilen `je_seite`, `je_seite_bis` oder die Flaeche) - der Gast prueft mit seiner eigenen Kartendatei. Gegendruck: die Grenze fuer Ungesendetes ist hoechstens `welt_stau_bytes` oder dreimal die letzte Weltmeldung, je nachdem, was groesser ist. | Gastgeber und Gast muessen 0.34.132 haben |
| 0.34.129 | Eingabe des Gasts: neue Taste `aufgeben` in `knoepfe` (RESPAWN im Escape-Menue, einmal) und Feld `ag` (am Boden R gehalten: aufgeben nach K.REVIVE aufgeben); Weltmeldung `rlz`: Laufzeit der Runde in s (FREISCHALTEN in der Kaufliste des Gasts); neue Regel `freischalten` (aus/schnell/normal/langsam) in der Regelsammlung. | Gastgeber und Gast muessen 0.34.129 haben |
| 0.34.127 | Neue Explosionsart `heli_treffer` in den Welt-Effekten (`x`, Radius = Hoehe): der Tragschrauber wird in der Luft zerstoert. Das fallende Wrack geht ueber die bisherige Fahrzeugmeldung (Leben 0, Hoehe in Feld 20); der Gast zeichnet es in der Luft und macht Rauch und Flammen selbst. | Gastgeber und Gast muessen 0.34.127 haben |
| 0.34.124 | Neue Explosionsarten in den Welt-Effekten (`x`): `einschlag` (Rakete des Werfers), `bombe` (Schrottbombe schlaegt ein), `bombe_los` (Radius = Hoehe des Tragschraubers), `flak_schuss` (Leuchtspur: Radius = Richtung + 360 * (Strecke + 2048 * Zielhoehe)). Bei `flak`, `luft_kiste`, `luft_mensch` liegt der Ort jetzt am Boden unter dem Ziel und der Radius ist die Hoehe; bei `fallschirm_riss` ist der Radius Hoehe * 10 + Seite. `werfer_start`: Radius = Steilheit * 1000 + Richtung des Gestells. Feld 20 des Werfers bekommt ein sechstes Feld: die Steilheit der Rohre (Grad). Feld 20 des Tragschraubers: jede fallende Bombe ist `[Restzeit, x, y, Richtung]` (vorher ohne Richtung). Der Mast des Funkwagens kommt nicht ueber das Netz, der Gast rechnet ihn aus der Phase. | Gastgeber und Gast muessen 0.34.124 haben |
| 0.34.120 | Fahrzeugeintrag Feld 20 des Werfers ist jetzt `[bereit (0/1), Zielgrund, Gestellwinkel (Grad zur Fahrtrichtung, gerundet), Rohrmaske (6 Bits: welches Rohr eine Rakete traegt), [[Restzeit, x, y, Rohr], ...] Raketen]` (vorher `[bereit, Zielgrund, Stufe in 30 Grad, [[Restzeit, x, y]...]]`). Der Gast dreht das Gestell weich zum gemeldeten Winkel und zeichnet die Rohre nach der Maske; die Animation von Auf- und Abbau (`Aufbauwagen.fortschritt`) rechnet er aus der gemeldeten Phase. Neue Explosionsarten in den Welt-Effekten (`x`): `werfer_start` (Radius = Richtung des Gestells in Grad), `werfer_gross`. | Gastgeber und Gast muessen 0.34.120 haben |
| 0.34.118 | Abwurf-Eintrag der Schlachtmeldung (`ab`) bekommt Feld 7: Sekunden seit dem Riss des Schirms (0 = ganz; Flak, `Abwurf.gerissen`). Neue Explosionsarten in den Welt-Effekten (`x`): `flak`, `luft_kiste`, `luft_mensch`, `fallschirm_riss` (Radius = Seite 0/1), `absturz`; neue Teilchenarten beim Zeichnen: `flakrauch`, `fetzen`, `splitter`. Flak-Granaten fliegen beim Gastgeber (Geschosse wie bisher). | Gastgeber und Gast muessen 0.34.118 haben |
| 0.34.115 | Funkwagen: Feld 20 der Fahrzeugmeldung ist jetzt `[Betriebsart, Basis-Team]` (vorher nur die Betriebsart; der Leser nimmt auch noch die einzelne Zahl). Der Gast braucht das Basis-Team, um die Minikarte eines Spielers im Stoerkreis zu verrauschen (`Gefecht.funk_stoerer` rechnet aus der Fahrzeugliste, Fahrer-Team geht vor). Trupp-Funk: Gastgeber rechnet allein. | Gastgeber und Gast muessen 0.34.115 haben |
| 0.34.114 | Neue Fahrzeugart `flakwagen` (ein Panzerwagen: dieselben Felder der Fahrzeugliste, der Aufbau heisst `flak_lafette` und dreht wie der MG-Ring). Das Schliessen der Plaetze (nur Bots am Steuer), der Bot, der mit dem Abwurf kommt, und das Einrasten samt Vorhalten auf Luftziele rechnet allein der Gastgeber; der Gast schickt nichts Neues. | Gastgeber und Gast muessen 0.34.114 haben |
| 0.34.113 | Neue Fahrzeugart `tragschrauber`; Fahrzeugeintrag Feld 20 ist hier [fliegt (0/1), Hoehe in Pixeln, Bomben, [[Restzeit, x, y], ...] fallende Bomben]. Der Gast zeichnet ihn dann in der Schicht ueber allem (Schatten, Rotor). Die Luftziel-Regel (Zeiger auf dem Bild eines Luftziels - Ziel rastet ein) entscheidet der Gastgeber aus dem Weltziel der Eingabe ("ziel"); der Gast schickt nichts Neues. | Gastgeber und Gast muessen 0.34.113 haben |
| 0.34.112 | Neue Fahrzeugart `werfer`; Fahrzeugeintrag Feld 20 ist hier eine Liste [bereit (0/1), Zielgrund (0 gueltig, 1 zu nah, 2 zu weit, 3 kein Ziel), Gestellstufe (0-11, 30 Grad), [[Restzeit, x, y], ...]] - die Raketen in der Luft; der Gast zeichnet Bogen, rote Kreise und Zeichen daraus. Die Entscheidung, ob ein Ziel gilt, trifft nur der Gastgeber. | Gastgeber und Gast muessen 0.34.112 haben |
| 0.34.111 | Neue Fahrzeugart `funkwagen`; Fahrzeugeintrag Feld 20 (`netz_extra`): bei ihm die Betriebsart (0 PEILEN, 1 STOEREN), Phase und Restzeit wie beim Spulenwagen (Felder 18, 19). Die Wirkung (Markieren, Stoeren) rechnet nur der Gastgeber; der Gast sieht die Markierungen wie die einer Drohne. R ("nachladen") schaltet am Steuer die Betriebsart. | Gastgeber und Gast muessen 0.34.111 haben - ein alter Gast zeichnete ihn als Buggy |
| 0.34.110 | Neue Fahrzeugart `spulenwagen`; Fahrzeugeintrag Feld 18 (Phase 0 bereit, 1 baut auf, 2 Feld aktiv, 3 laedt) und Feld 19 (Sekunden bis zur naechsten Phase). Die Maustasten des Fahrers ("feuert", "zielt") gelten auch fuer ihn: Blitz und Feld. Der Nachschub kennt `spulenwagen`. | Gastgeber und Gast muessen 0.34.110 haben - ein alter Gast zeichnete ihn als Buggy ohne Feld |
| 0.34.108 | Neue Fahrzeugart `trosswagen`; Fahrzeugeintrag Feld 17 (`nachschub`): wie viele Entnahmen der Wagen noch hat (0 bei allen anderen Arten). E hinten am Wagen (Eingabe "nutzen") wird vom Gastgeber entschieden - Munition und Medkit gehen an den Spieler. | Gastgeber und Gast muessen 0.34.108 haben - ein alter Gast zeichnete ihn als Buggy und zeigte keinen Hinweis |
| 0.34.107 | Zwei neue Fahrzeugarten in der Fahrzeugmeldung (`art` = `krad` oder `jagdpanzer`, sonst dieselben Felder; der Jagdpanzer meldet Rohrwinkel und Ladezeit wie der Panzer). Ein Krad meldet im Feld `besetzt_mit` (Platz 15) den Beifahrer, dessen Bild "krad_beiwagen_..." folgt daraus. Die Nachschubtafel kennt `krad` und `jagdpanzer`. | Gastgeber und Gast muessen 0.34.107 haben - ein alter Gast zeichnete beide als Buggy |
| 0.34.106 | Weltmeldung "gs": gerade Fluege als {Kennung: [x0, y0, vx, vy, Ebene, Bild, t0]} - einmal je Kugel, neu bei geaendertem Tempo; der Gast rechnet die Lage selbst. Sie fehlen dafuer in "schuesse". | Gastgeber und Gast muessen 0.34.106 haben - ein alter Gast saehe keine Kugeln mehr |
| 0.34.105 | Jede Eingabe des Gasts traegt "sz": welchen Zeitpunkt (Uhr des Gastgebers, wie "zt") er gerade sieht. Der Gastgeber prueft die Kugeln dieses Gasts gegen die Lagen von damals (hoechstens 0,5 s zurueck). | Gastgeber und Gast muessen 0.34.105 haben - ohne "sz" treffen die Kugeln wie bis 0.34.104 |
| 0.34.104 | Jede Eingabe des Gasts traegt "es": so viele Schritte galt die vorige bei ihm. Der Gastgeber wendet Laufrichtung und Dash genau so lange an (Eingabepuffer); alles andere aus der Eingabe sofort. | Gastgeber und Gast muessen 0.34.104 haben - ohne "es" wirkt eine Eingabe wie bis 0.34.103 sofort |
| 0.34.103 | Jede Weltmeldung traegt die Uhr des Gastgebers "zt" (der Gast spielt danach ab). Jede Eingabe des Gasts traegt eine Nummer "en"; der Gastgeber schreibt in den Eintrag dieses Gasts "en" (zuletzt angewendet), "ea" (seit wie vielen Sekunden), "tv" (Tempo) und "lf" (Tempofaktor). Eine neue Laufrichtung geht sofort hinaus (hoechstens 120 je Sekunde). | Gastgeber und Gast muessen 0.34.103 haben - ein alter Gast sieht seine Figur wie bisher mit Verzoegerung, ein alter Gastgeber laesst die Vorhersage des neuen Gasts staendig neu beginnen |
Lobby). Darum kann die Firewall- oder Virenschutzabfrage jetzt bei allen
erscheinen. Wegklicken schadet dem Beitreten nicht. Und die Lobbysuche
braucht Rundrufe (Broadcast) im Netz; manche Firewalls und WLANs lassen die
nicht durch, dann bleibt nur die Adresse von Hand (sie steht in jeder
Lobby oben links).

Nicht im Netz, aber ebenfalls zwischen den Rechnern: was beide **gleich**
haben muessen. Der Gast laedt die Karte aus seinem eigenen Ordner, nur
ihr Name kommt ueber das Netz.

| Seit | Was | Wenn es nicht passt |
| --- | --- | --- |
| 0.34.102 | Weltmeldungen als Aenderungen: "dl": 1 und nur geaenderte Felder ("_weg" fuer weggefallene, Spieler einzeln nach "i" mit "_x", Reihenfolge in "_sp", Listen zeilenweise als {"~": [[Stelle, Zeile]]}, Woerterbuecher als {"~d": ..., "~x": ...}); alle 300 Meldungen eine volle. Jede Weltmeldung traegt eine Nummer "q", jede Eingabe des Gasts die zuletzt erhaltene als "wq". Takt 30 statt 60 je Sekunde (Welt und Eingaben). Sendepuffer je Gast 64 KB. | Gastgeber und Gast muessen 0.34.102 haben - ein alter Gast versteht die Aenderungen nicht und sieht eine stehende Welt |
| 0.34.101 | Kauf "belohnung" mit zweitem Punkt "x2"/"y2" (Napalm: Richtung). Weltmeldung "sl" mit "la" (Bahnen laufender Napalm-Angriffe). Neue Netzklaenge "jet" und "napalm". | Gastgeber und Gast muessen 0.34.101 haben - ein alter Gast kann kein Napalm anfordern und sieht die Bahn nicht |
| 0.34.100 | Je Spieler "sh" (Hoehe am Fallschirm). Je Fahrzeug Feld 16: welche Fraktion es markiert hat (Drohne). Kauf "belohnung" mit "gratis" (zaehlt nur fuer ADMIN). Neue Belohnung "fallschirmjaeger". Netz: eine Leitung, die beim Spuelen zugeht, liefert nichts mehr statt den Gastgeber abstuerzen zu lassen. | Gastgeber und Gast muessen 0.34.100 haben - ein alter Gast sieht Fallschirmjaeger am Boden stehen und keine Pings an Fahrzeugen |
| 0.34.99 | Klassen wirken auf den Schlag auf F (NAHKAEMPFER, SCHILDTRAEGER, SPAEHER). Keine neuen Felder. | Gastgeber und Gast sollten 0.34.99 haben - sonst sieht ein Gast andere Werte im Menue, als der Gastgeber rechnet |
| 0.34.98 | SCHLACHT: Gefallene sterben nach der Bodenzeit (auch ohne Regel AUFHELFEN), Nachschubpunkte je Runde auf 0. Keine neuen Felder. | Gastgeber und Gast sollten 0.34.98 haben - sonst zeigt der Gast andere Punkte als der Gastgeber |
| 0.34.96 | Weltmeldung "sl" (SCHLACHT: Dropzonen, Abwuerfe am Fallschirm, Ueberfluege der Aufklaerungsdrohne). Je Spieler "fu" (funkt gerade), "nk" (Waffe auf F), "pk" (Nachschubpunkte). Neue Nachricht des Gasts "belohnung" (was, x, y). Neue Regel "funk", "bot_ki" mit Vorgabe goap. Taste G ("granate") geht als Druck mit. Neue Karte staubtal_offen. | Gastgeber und Gast muessen 0.34.96 haben - ein alter Gast sieht keine Dropzonen und kann keinen Nachschub kaufen |
| 0.34.95 | Neue Spielart "schlacht" (K.MODI, K.SCHLACHT) und Regel "schlacht_seite" (JE SEITE). Weltmeldung je Spieler: "mf" (fuer welche Fraktion er gerade markiert ist - Drohne, Horchposten). Fahrzeugeintrag: Feld 15 (wie viele hinten auf dem Panzerwagen aufsitzen). Mitfahrer gehen wie Fahrer als "fz" hinaus. Raketen messen an Fahrzeugen vom Blech aus, Einweg-Raketenwerfer und Raketenbuendel haben eigenen Fahrzeugschaden, der Panzerwagen eine schwaechere Panzerung gegen Panzerabwehr. Flammenwerfer: der Gast macht aus dem Schussknall jetzt Hitzeflecken (Welt.flammen) statt Funken. Ein Tastendruck zaehlt beim Gast und beim Gastgeber nur noch einmal je Bild. | Gastgeber und Gast muessen 0.34.95 haben - ein alter Gast kennt SCHLACHT nicht, sieht keine Markierungen und keine Mitfahrer und rechnet einen anderen Schaden an Fahrzeugen |
| 0.34.91 | Regel "klasse_pflicht" (KLASSE PFLICHT, Vorgabe an) geht mit den Regeln an die Gaeste. Loadouts ("lo" im hallo/loadout) haben je Platz eine Waffe: Haupt-, Seiten-, je nach Klasse Spezialwaffe (konto.loadout_saeubern); mit KLASSE PFLICHT bekommt ein Satz ohne Klasse beim Gastgeber die Klasse SCHUETZE. Sturmgewehr streut mehr, Schrot macht weniger Schaden. | Gastgeber und Gast muessen 0.34.91 haben - sonst zeigt ein alter Gast andere Waffen im Menue als er im Gefecht traegt |
| 0.34.87 | Weltmeldung je Spieler: "mo" (Betriebsart der gehaltenen Waffe, z. B. Revolver FAECHERN). Die Gruppen-Hotbar schickt die gewaehlte Waffe gleich beim Tastendruck. | Ein alter Gast sieht beim Revolver weiter immer GEZIELT |
| 0.34.85 | Weltmeldung je Spieler: "aw" (alle Werkzeuge an), "wz" (welches); "wl"/"ml"/"vl" haben in JEDER HAT ALLES 41 statt 10 Eintraege. Eingabe: neuer Knopf "werkzeug" (Taste X). Die Waffenwahl der Gruppen-Hotbar rechnet der Spieler selbst, ins Netz geht wie bisher der Platz ("waffe"). | Ungleiche Versionen: ein alter Gast hat in JEDER HAT ALLES 41 Plaetze ohne Gruppen und kann nur die ersten zehn waehlen |
| 0.34.84 | Eingabe: neues Feld "gl" (Gas, Lenkung) - nur fuer Bots, die der Gastgeber selbst rechnet; von Gaesten wird es nicht angenommen (`Gefecht._fahren` prueft `k.ist_bot`). Sonst Bot-Verhalten im Fahrzeug. | Keine |
| 0.34.80 | Nichts Neues im Netz. Die Bots (bots.py, bot_goap.py, rechnet nur der Gastgeber) merken sich Spuren, umgehen Feuer und geben dem Retter gezielter Feuerschutz. | Keine - ein Gast sieht nur, was der Gastgeber rechnet |
| 0.34.79 | Weltmeldung: neue Liste "geraete" (was Klassen-Faehigkeiten hinlegen: Ort, Richtung, Ebene, Bild, Leben, Kennung, Hoehe), je Spieler "kl" (Klasse) und "fh" (Restzeit je Faehigkeit). Neue Regel "faehigkeiten" (KLASSEN-FAEHIGKEITEN). Die Lobby laeuft mit "eigenes" statt "alles"; eine "loadout"-Nachricht des Gasts ruestet ihn in der Lobby sofort um (`_lobby_umruesten`). | Ungleiche Versionen: ein alter Gast sieht hingelegte Kisten, Fallen und Geschuetze nicht; ein alter Gastgeber kennt die Regel nicht und hat in der Lobby noch "jeder hat alles" |
| 0.34.77 | Nichts Neues im Netz. `mehrspieler.py`: wer im Fahrzeug sitzt, nimmt keinen Schaden (`Kaempfer.schaden`, K.FAHRZEUG "fahrer_geschuetzt"); das Schild laesst 7 % statt 15 % durch; das Zoombild rastet auf die Welt ein (nur Zeichnen). | Ungleiche Versionen: beim Gastgeber gilt seine Regel - der Gast sieht im Fahrzeug trotzdem keinen Schaden, wenn der Gastgeber 0.34.77 hat |
| 0.34.73 | Der Satz (`lo` bei der Anmeldung) traegt `klasse` (fehlt sie, ist es FREI wie bisher); der Gastgeber wendet die Vorteile der Klasse an. Je Spieler das Feld `lm` (Hoechstleben). Neuer Druck `faehigkeit` in den Knoepfen (Taste C), im Gefecht noch ohne Wirkung | Die Versionspruefung weist ab. Ein aelterer Gastgeber kennt keine Klassen und gaebe jedem den freien Satz |
| 0.34.72 | `NETZKLAENGE` (Wirkung `k`) kennt 15 neue Namen: spule_laden, kettensaege, schock, schlag_faust, piepen, klebt, gas, schneeball, wurf_leise, emp_aus, reifen_platt, schild, falle_klick, drohne, horchposten | Die Versionspruefung weist ab. Ein aelterer Gast verwirft die neuen Namen und hoert sie nicht |
| 0.34.71 | Nichts Neues im Netz. `mehrspieler.py` laesst Bots mit `darf_fahren` einsteigen und kennt das Schild (`schild`) im Schaden eines Kaempfers - beides setzt nur der Testmodus; im Gefecht fahren Bots weiter nicht | - |
| 0.34.68 | Neue Wirkung `b` (Strahl der Spule bzw. Blitz: x, y, Ebene, Art `spule`/`blitz`, Punkte flach als Liste). Je Spieler das Feld `ld` (Ladung von Spule und Kettenblitz, fuer die Ladelinie). In der Wirkung `x` die Art `plasma`. Bilder im Flug `laser_flug`, `kugelblitz_flug`. Der Flammenwerfer geht als Schussknall `s` mit der Waffe `flammenwerfer` - der Gast macht daraus die Flammen | Die Versionspruefung weist ab. Ein aelterer Gast saehe keine Strahlen und Fehlbilder |
| 0.34.67 | Welt-Meldung: neue Liste `gas` (x, y, Ebene, Alter, Kennung). Neue Bilder im Flug: `wurfmesser_flug`, `speer_flug`, `schneeball_flug`, `gas_flug`, `teil_kuller_wurf`, `teil_knaller_wurf`; Haftladung und EMP blinken, indem ihr Bild zwischen `..._flug` und `..._flug_an` wechselt. Der Knaller schickt Schussknall `s` mit der Waffe `knaller` | Die Versionspruefung weist ab. Ein aelterer Gast saehe kein Gas und Fehlbilder |
| 0.34.66 | Je Spieler das Feld `zs` (betaeubt, gefroren, fest - Restzeit in Sekunden). In der Wirkung `x` die Arten `nagel` (ein Nagel bleibt stecken; der Radius ist dort die Flugrichtung) und `boden` (Bodenschlag des Hammers). Neues Bild im Flug `nagel_flug` | Die Versionspruefung weist ab. Ein aelterer Gast saehe keine Zustaende und Fehlbilder |
| 0.34.65 | Welt-Meldung: neue Liste `naegel` (x, y, Ebene, Alter, Kennung; die Naegel selbst legt die Kennung), je Fahrzeug ein 15. Feld: wie lange ein EMP es noch stilllegt. Neue Bilder im Flug `haftladung_flug` und `emp_flug`, neue Explosionsart `emp` in der Wirkung `x`. Schaden an Fahrzeugen rechnet weiter nur der Gastgeber, jetzt mit Panzerung je Schadensart | Die Versionspruefung weist ab. Ein aelterer Gast saehe keine Nagelfelder, keinen EMP und Fehlbilder |
| 0.34.64 | Das Raketenbuendel fliegt als `minirakete_flug` (vorher `teil_minirakete`), seine Explosion ist die neue Art `klein` in der Wirkung `x`. Jede Explosion setzt beim Gast selbst einen kurzen Lichtblitz (aus `x`, nichts Neues im Netz) | Die Versionspruefung weist ab. Ein aelterer Gast saehe ein Fehlbild |
| 0.34.62 | Zwoelf Waffen aus dem Waffenpaket. Neue Namen in `wl` und `b` (die Waffen) und in `schuesse`: `teil_granate40` (die Granate des Granatwerfers, mit ihrer Hoehe im Bogen) und `teil_minirakete` (Raketenbuendel). Die Wirkung `l` traegt auch das leere Rohr des Einweg-Raketenwerfers: Bild `teil_rohr_leer`, Blut leer - ohne Blut rutscht es aus, liegt und qualmt, statt einen Spritzer zu hinterlassen. Die Eingabe bleibt gleich, nur `zielt` (rechte Maustaste) ist bei Zwillingen und Doppelflinte ein zweiter Abzug. Der Ziellaser der Panzerbuechse entsteht beim Gast aus der gemeldeten Waffe | Die Versionspruefung weist ab. Ein aelterer Gast kennte die Waffen nicht: Fehlbilder in der Hand und in der Luft |
| 0.34.60 | Skins. `hallo` hat ein Feld `sk`: das Aussehen (eine Kennung aus `K.FIGUREN`, leer fuer die alte Figur). Neue Nachricht `aussehen` vom Gast an den Gastgeber (`sk`), wenn er es im Menue aendert - es gilt sofort. In der Weltmeldung hat jeder Spieler ein Feld `sk`; der Gast nimmt es nur, wenn `art_figuren.saeubern` es durchlaesst (waehlbar, zeigt eine Waffe), sonst die alte Figur. Der Gastgeber prueft genauso. Das Aussehen eines Insassen leitet der Gast aus dem gemeldeten Fahrer ab - in `fahrzeuge` kommt nichts dazu. Bots: das Aussehen folgt aus dem Namen (`bots.bot_aussehen`) und geht ebenfalls ueber `sk` | Die Versionspruefung weist ab. Ein aelterer Gast saehe alle in der alten Figur, ein aelterer Gastgeber naehme kein Aussehen an |
| 0.34.59 | Panzer und Panzerwagen. In `fahrzeuge` je Fahrzeug fuenf Werte mehr: Art (`buggy`, `panzer`, `panzerwagen`), Winkel von Turm bzw. MG-Ring, Ruecklauf von Rohr bzw. Lauf, Drehtempo (daraus laufen beim Gast die Ketten) und wie lange die Kanone noch laedt. Neue Wirkung `l` (wer nach dem Rammen stirbt und fliegt: Ort, Ebene, [Winkel, Tempo x, Tempo y, Dauer, Drehung, Radius], Bild, Blut) - der Gast ruft damit `Welt.leichenflug` auf, nur mit Bildern, die er kennt. Die Explosionsart `panzer` (Feuerball, Rauch, Krater) und die Fahrzeugwaffen (`kanone`, `bug_mg`, `ring_mg`) kommen ueber die vorhandenen Wirkungen `x` und `s`. Neue Netzklaenge `panzer_motor`, `panzerwagen_motor`, `rammen`. Die Eingabe bleibt gleich: im Panzer heisst `feuert` Kanone bzw. Ring-MG, `zielt` Bug-MG, `ziel` wohin Turm und Ring drehen. `karten/staubtal.txt` hat zwei neue Marken (`P` Panzer, `L` Panzerwagen) | Die Versionspruefung weist ab. Ein aelterer Gast saehe Panzer als Buggys, und auf STAUBTAL stuenden bei ihm zwei Fahrzeuge weniger |
| 0.34.58 | Nichts Neues ueber die Leitung. Der Gast verteilt die Klaenge mehrerer Weltmeldungen, die auf einmal ankommen (er rechnet gerade langsam, oder der Gastgeber schickt im Schwall), ueber die Zeit seit der letzten Meldung, statt sie zugleich zu spielen. Jeder Rechner spielt die Klaenge seiner Rechenschritte ueber die Dauer des Bildes verteilt. Im Gefecht (`mehrspieler.py`): Bots sind nicht mehr uebermuetig (`Gefecht.bot_uebermut`, aus; das rechnet nur der Gastgeber), und `_welt_verdrahten` zeichnet die Bilder der Ebenen (Klippen, obere Ebenen) schon beim Laden statt beim ersten Blick - ein Haenger weniger beim ersten Treppensteigen. Die Trupps (Marsch, Funk, Deckung) gibt es nur im Testmodus | Die Versionspruefung weist ab |
| 0.34.57 | Nichts Neues ueber das Netz. Schneller gerechnet und gezeichnet, mit denselben Ergebnissen: Sicht und Deckung, Wegfelder der Bots, Boden, Ausgabe ins Fenster. Sicht und Deckung geben den Bots auf jede Frage dieselbe Antwort wie in 0.34.56 | Die Versionspruefung weist ab |
| 0.34.56 | Nichts Neues ueber das Netz. Bots fliehen in Runden nicht mehr in Panik (`Gefecht.bot_fliehen`), das rechnet nur der Gastgeber | Die Versionspruefung weist ab |
| 0.34.55 | Die Eingabe (`ein`) kennt ein neues Feld `wen`: die Nummer dessen, dem man aufhilft oder den man zieht. Ist es gesetzt, nimmt der Gastgeber genau den (oder keinen), sonst wie bisher den naechsten. Nur Bots setzen es, ein Gast schickt es nicht. Wer schon aufhilft, darf 4 px ueber die Reichweite hinausrutschen (`REVIVE["halten"]`, rechnet der Gastgeber). Ohne Gast baut der Gastgeber die Weltmeldung nicht mehr | Die Versionspruefung weist ab |
| 0.34.54 | Nichts Neues ueber das Netz. Nur das Verhalten der Bots (Feuerschutz beim Bergen), das nur der Gastgeber rechnet | Die Versionspruefung weist ab |
| 0.34.53 | Nichts Neues ueber das Netz. Nur das Verhalten der Bots beim Bergen (ein Retter, die anderen in Deckung), das nur der Gastgeber rechnet | Die Versionspruefung weist ab |
| 0.34.52 | Nichts Neues ueber das Netz. Nur das Verhalten der Bots (Ziele, Abschnitte, Deckung, Bergen, Wurf), das nur der Gastgeber rechnet; dazu rutscht ein Gezogener beim Gastgeber an Ecken entlang - der Gast bekommt wie immer nur den Ort | Die Versionspruefung weist ab |
| 0.34.51 | Nichts Neues ueber das Netz. Nur das Verhalten der Bots im Trupp (nur beim Gastgeber) | Die Versionspruefung weist ab |
| 0.34.50 | **Neues Feld `sp`** je Kaempfer in der Weltmeldung (er sprintet): der Gast wirbelt damit den Staub hinter ihm selbst auf. Sprinten koennen nur Bots - ein `sprint` in der Eingabe eines Gasts zaehlt nicht. Sonst nur das Verhalten der Bots (nur beim Gastgeber) | Die Versionspruefung weist ab. Ein aelterer Gast saehe keinen Staub |
| 0.34.49 | Nichts Neues ueber das Netz. Nur das Verhalten der Bots (Rauch, Bergeplatz, Panik), die nur der Gastgeber rechnet | Die Versionspruefung weist ab |
| 0.34.48 | Nichts Neues ueber das Netz, aber das Gefecht ist anders: Wiederbeleben dauert `K.REVIVE["dauer"]` 5,5 s (war 3). Wer zieht oder aufhilft, bekommt Arme zum Gefallenen gezeichnet - der Gast weiss das aus `zg` und `hf`, die es schon gab. Die Bots (nur beim Gastgeber) gehen dicht an ihre Deckung | Die Versionspruefung weist ab. Gemischt dauerte das Aufhelfen je nach Gastgeber anders lang |
| 0.34.46 | Nichts Neues ueber das Netz. Die Bots (nur beim Gastgeber) schiessen nicht mehr auf Liegende, auch nicht auf liegende Spieler, und nicht in ihre eigene Deckung. Untertitel (`fk`) zeichnet auch der Gast nur, wenn `K.BOTS["callouts"]` an ist | Die Versionspruefung weist ab |
| 0.34.45 | Nichts Neues ueber das Netz. Ein Sturm gibt am Ende alle frei, die mitliefen, auch wer unterwegs fiel (nur beim Gastgeber) | Die Versionspruefung weist ab |
| 0.34.44 | Nichts Neues ueber das Netz. Die Bots (nur beim Gastgeber) stuermen nur noch in Ueberzahl (`K.BOTS["sturm_ueberzahl"]`) | Die Versionspruefung weist ab |
| 0.34.43 | Nichts Neues ueber das Netz, aber das Gefecht ist anders: alle Figuren laufen mit `K.BEWEGUNG["lauf"]` (0,65), alle Geschosse fliegen mit `K.BEWEGUNG["geschoss"]` (0,8). Rechnen tut das der Gastgeber; der Gast sieht nur, was ankommt. Die Bots (nur beim Gastgeber) gehen zuerst in Deckung; ihre Untertitel (`fk`) bleiben leer. Wer zieht, schaut zu dem Gezogenen (auch die eigene Figur beim Gast, aus `zg`) | Die Versionspruefung weist ab. Gemischt liefe das Spiel je nach Gastgeber anders schnell |
| 0.34.40 | Nichts Neues ueber das Netz. Ob man aufhelfen und ziehen darf, fragt das Gefecht jetzt `bergen_an()` (im Spiel dasselbe wie die Regel AUFHELFEN, im Testmodus auch mit VERWUNDETE BOTS). Eine Figur hat `tempo_anteil` (1, im Testmodus nach dem Wiederbeleben weniger) - der Gastgeber rechnet es, der Gast sieht nur die Bewegung | Die Versionspruefung weist ab |
| 0.34.39 | Nichts Neues ueber das Netz. Trupps, Sprechen und Funk gibt es nur im Testmodus; im Gefecht rechnet der Gastgeber dafuer nur nach, ob es Trupps gibt (sonst nichts). Was ein Bot sagt, geht wie jeder Funkspruch eines Bots mit der Weltmeldung (`fk`) | Die Versionspruefung weist ab |
| 0.34.38 | Nichts Neues ueber das Netz. Die Bots rechnet nur der Gastgeber; geaendert hat sich ihr Verhalten (MG haelt laenger, kein Dash, Granate lieber in Gruppen, wer sie trifft, wird ihr Ziel, Explosionen hoeren sie weiter), mit GOAP dazu Innenleben, Bindung und Hoeren. `wesen/bots.txt` braucht nur der Gastgeber | Die Versionspruefung weist ab. Mischen ginge technisch, aber die Bots kaempften je nach Gastgeber anders |
| 0.34.34 | Die Wirkung `d` (ein Tod) ist kuerzer: Ort, Ebene, Fallwinkel, Blut, Radius. Der Gast ruft damit `Welt.tod` auf - Spritzer, Fleck und Todeslaut; eine Leiche gibt es nicht mehr | Die Versionspruefung weist ab. Ein Gast von 0.34.33 laese die neue Meldung falsch |
| 0.34.33 | Neue Wirkung `d` (ein Tod): Ort, Ebene, Blickwinkel, Bildname und "Stil|Blut|Radius|Fallwinkel". Der Gast ruft damit `Welt.tod` in seiner eigenen Welt auf - Leiche, Lache, Spritzer und am Ende der Fleck entstehen bei ihm selbst. Unbekannte Bilder, Stile und Blutarten fallen auf die Vorgabe zurueck, der Radius ist begrenzt | Die Versionspruefung weist ab. Ein aelterer Gast saehe Gegner weiter einfach verschwinden |
| 0.34.30 | Neue Regel `gegner_ki` ("klassisch" / "goap"), gilt in Spielarten mit Gegnern. Die zielorientierte KI der Gegner (gegner_goap.py) rechnet nur der Gastgeber; ueber das Netz geht nichts Neues. `wesen/zombies.txt` braucht nur der Gastgeber | Die Versionspruefung weist ab. Ein aelterer Gast kennt die Regel nicht |
| 0.34.29 | Neue Regel `bot_ki` ("klassisch" / "goap"), im Plan und in den Regeln wie `bots`. Die zielorientierte KI (bot_goap.py) rechnet nur der Gastgeber; ueber das Netz geht von ihr nichts Neues. Die Daten `wesen/*.txt` braucht nur der Gastgeber | Die Versionspruefung weist ab. Ein aelterer Gast kennt die Regel nicht und zeigte sie nicht an |
| 0.34.27 | Je Spieler `fk` (Funkspruch eines Bots, Text, leer wenn keiner) und `fr` (wie lange er noch steht) in der Weltmeldung. Der Gast zeichnet ihn als Untertitel; die Taktik der Bots (bottaktik.py) rechnet nur der Gastgeber | Die Versionspruefung weist ab. Ein aelterer Gast saehe die Sprueche nicht |
| 0.34.26 | Neue Regeln `bots_t0`, `bots_t1` (Bots fest in ROT / BLAU) und `bots_dazu` (ohne Mannschaften), Zahl 0 bis 8, im Plan und in den Regeln wie `bots`; der Team-Manager des Gastgebers (Pausenmenue, TEAMS UND BOTS) setzt sie und die Mannschaft eines Spielers (`tm` in der Weltmeldung, wie bisher). Ausserdem halten alle festen Kacheln Kugeln auf (`Welt.schuss_halt`), und Explosion und Blendgranate werden hinter Hindernissen gedaempft (`Welt.deckung`, K.DECKUNG) - der Gast rechnet seine Geschosse damit genauso wie der Gastgeber | Die Versionspruefung weist ab. Ein aelterer Gast saehe Kugeln durch Kisten fliegen, die beim Gastgeber laengst haengen geblieben sind, und kennt die neuen Regeln nicht |
| 0.34.22 | In der Eingabe des Gasts `rl` (True, wenn `will` von einem Stick kommt - Touch). Im Buggy lenkt der Gastgeber dann in Richtung des Sticks (`Buggy.stick_steuern`) statt wie mit W/A/S/D | Die Versionspruefung weist ab. Ohne das Feld faehrt ein iPhone-Spieler den Buggy, als druecke er W/A/S/D |
| 0.34.20 | iOS-Port (Branch `ios-port`): ein Gast kann einem Online-Code ohne cloudflared beitreten (`wszugang.py`) - ein WebSocket zu `CODE.trycloudflare.com`, darin roh die Bytes des Spiels, wie bei `cloudflared access tcp`. Der Gastgeber sieht keinen Unterschied. Auf iOS kein Gastgeber mit Code (die Lobby sagt AUF IOS NUR BEITRETEN), im LAN schon; die Lobbysuche per Rundruf braucht auf iOS eine Sonderberechtigung von Apple und bleibt dort leer | Die Versionspruefung weist ab, wer nicht 0.34.20 hat. Kommt ein iPhone mit richtigem Code nicht durch (ZUGANG / CODE FALSCH), am Rechner mit `DUSTFRONT_WS_ZUGANG=1` gegenpruefen: geht es dort auch nicht, liegt es am Weg und nicht am iPhone |
| 0.34.19 | Je Spieler `dw` in der Weltmeldung: die Dash-Richtung als [x, y]. Ausserdem halten kleine Hindernisse (Kaktus, Brocken, Kisten, Faesser) nur noch mit ihrer Grundflaeche auf (`Welt.huelle`), der Gast sagt seine Bewegung damit genauso voraus wie der Gastgeber | Die Versionspruefung weist einen aelteren Gast ab. Ohne sie zeigten seine Windlinien immer nach rechts, und an jedem Kaktus zoege ihn der Gastgeber ein Stueck zurueck |
| 0.34.18 | Bots, Gegner auf der Minikarte, kaputte Buggys (7.6c): neue Regeln `bots` (Zahl, 0 = aus) und `gegner_karte` (an/aus); je Spieler `bo` (ist ein Bot; Bots haben Nummern ab 100 und keine Leitung); in `fahrzeuge` je Buggy ein neunter Wert, das Leben von 0 bis 1 (0 = Wrack). STAUBTAL hat zwei `F` mehr | Die Versionspruefung weist einen aelteren Gast ab. Ohne sie saehe er Bots als gewoehnliche Spieler, keine Wracks und drei statt fuenf Buggys an falschen Stellen |
| 0.34.16 | Buggy mit Driften: in der Eingabe des Gasts das Feld `hb` (Handbremse, Dash-Taste gehalten); in `fahrzeuge` je Buggy ein achter Wert `rutschen` (0 bis 1), aus dem der Gast Reifenspuren und Staub zeichnet | Ein aelterer Gast schickt kein `hb`: er kann im Buggy nicht handbremsen. Ein aelterer Gastgeber schickt keinen achten Wert: der Gast sieht keine Reifenspuren an fremden Buggys |
| 0.34.15 | Trefferzeichen: je Spieler `tz` und `tk` in der Weltmeldung - wie oft er getroffen und erledigt hat, als Zaehler. Der Gast zeigt sein X, wenn seine Zahl steigt | Ein aelterer Gastgeber schickt die Felder nicht: dann sieht der Gast kein Zeichen, sonst aendert sich nichts |
| 0.34.14 | Nur Beispiele und Hilfetext: die Codes sind englisch (vergibt Cloudflare) | Nichts am Netz geaendert |
| 0.34.13 | Online-Code ueber Cloudflare (7.9). Die eigene Lobby lauscht ohne IM LAN SICHTBAR nur auf 127.0.0.1, ohne Ansager; die Lobbysuche sucht dann nicht im LAN. Protokoll unveraendert | Ist eine Lobby im LAN nicht mehr zu finden: Schalter IM LAN SICHTBAR beim Gastgeber, oder den Code nehmen. Steht statt des Codes ein Fehler: siehe dessen Wortlaut (7.9) |
| 0.34.12 | Neue Nachricht `loadout` (Gast -> Gastgeber): das im Spiel geaenderte Loadout, gilt ab dem naechsten Einstieg | Ein aelterer Gastgeber ignoriert sie, dann gilt weiter das Loadout vom Verbinden |
| 0.34.11 | Buggys ueberstehen den Rundenstart aus der Lobby (vorher beim Gastgeber weggeraeumt, beim Gast weiter gemeldet); C4 klebt am Buggy und faehrt mit | Kein neues Feld; die Ladung kommt wie jede C4 ueber `schuesse`. Ein Gastgeber mit 0.34.9/0.34.10 meldet Buggys, die bei ihm nicht mehr existieren |
| 0.34.9 | Buggys: neues Feld `fahrzeuge` in der Weltmeldung (`[x, y, winkel, ebene, kennung, fahrer_nummer oder -1, tempo]`), je Spieler `fz` (sitzt im Wagen); Eingabe unveraendert (W/S/A/D und E wie zu Fuss). `karten/staubtal.txt` hat drei `F`-Marken | Aeltere Gaeste sehen keine Buggys und den Fahrer frei schweben; deshalb ist die Version gleich zu halten (wird beim Verbinden ohnehin geprueft) |
| 0.34.8 | Pfeil am Bildrand zum Kreis, ">" im Kreis zum naechsten | Nur Darstellung; der Gast leitet den naechsten Kreis aus Karte und `zk` ab, kein neues Feld |
| 0.34.7 | Vom Tal aus wird die hohe Tafel als Block mit Oberflaeche gezeichnet; `karten/staubtal.txt` an drei Kacheln geaendert (das Werkzeug erzeugt jetzt unabhaengig von der Hash-Saat dieselbe Karte) | Darstellung beim Gast genauso; kein neues Feld. Gastgeber und Gast brauchen dieselbe Version und Kartendatei |
| 0.34.6 | STAUBTAL komplett neu (`karten/staubtal.txt`, erzeugt von `werkzeug_staubtal.py`), dazu elf neue Kachelarten mit eigenen Kartenzeichen (`r b s h k w : ; _ " =`) | Eine aeltere Version liest die neuen Zeichen als Sand: Fels, Brocken, Mauern aus Sandsaecken waeren bei ihr begehbar, beim Gastgeber nicht. Darum Gastgeber und Gast **dieselbe Version und dieselbe Kartendatei** (die Version wird beim Beitreten geprueft); kein Protokollwechsel, kein neues Feld |
| 0.34.5 | Der Gast zeichnet gemeldete Gegner, Beute und Geschosse in derselben Reihenfolge wie der Gastgeber (Mauern verdecken sie) | Nur Darstellung beim Gast, gleiche Daten, kein neues Feld; dieselbe Version wie immer |
| 0.34.2 | STAUBTAL: Aussenposten um Kreis B gebaut, Plateaustreifen im Nordosten entfernt | Gastgeber und Gast brauchen dieselbe Version und `karten/staubtal.txt`; kein Protokollwechsel |
| 0.34.1 | STAUBTAL: drei untere Aufzuege und einige Felder korrigiert; SCHNEEFELD: zwei Aufzuege dazu; Brecher-Koerper schmaler; Gegner waehlen den naechsten Aufzug | Gastgeber und Gast brauchen dieselbe Version und dieselben Kartendateien; kein Protokollwechsel |
| 0.34.0 | Aufzuege nutzen wieder E und wechseln genau eine Ebene; Schutzbereiche wurden neu gestaltet | Gastgeber und Gast brauchen dieselbe Version und `karten/staubtal.txt`; kein Protokollwechsel |
| 0.33.0 | STAUBTAL-Aufzuege wurden an Plateau-Raender verschoben; dazu kam die lokale Einzelspielerkarte SCHNEEFELD | Gastgeber und Gast brauchen dieselbe Version und `karten/staubtal.txt`; kein Protokollwechsel. SCHNEEFELD wird nur lokal gestartet |
| 0.32.29 | STAUBTAL wurde auf 300 × 240 Kacheln erweitert; Hotzones und Aufzuege liegen nach dem neuen Lageplan | Der Gast laedt Karten aus dem eigenen Ordner. Gastgeber und Gast brauchen deshalb dieselbe Version samt gleicher Kartendatei; das Drahtprotokoll blieb unveraendert |
| 0.32.27 | C4-Ladungen, ihre 5-Sekunden-Ladezeit und Admin-Befehle laufen ueber die bestehende Welt- und Eingabemeldung; der Brecher hat eine vergroesserte Trefferflaeche | Gastgeber und Gaeste muessen dieselbe Version haben, sonst fehlen C4-Zuenderstatus oder Trefferabgleich |
| 0.32.26 | Der Brecher hat 95 Leben und eine dunklere Gestalt ohne Bruststreifen | Gastgeber und Gast brauchen dieselbe Version, damit Gegnerwerte uebereinstimmen; kein Protokollwechsel |
| 0.32.24 | RPG-Schaden und Explosionsradius wurden auf 150 und 104 Weltpixel erhoeht | Gastgeber und Gast brauchen dieselbe Version, damit Treffer gleich berechnet werden |
| 0.32.23 | Die Endmeldung enthaelt je Spieler die MVP-Punkte und MVP-Auszeichnung der Runde | Gastgeber und Gast brauchen dieselbe Version, sonst kennt der Gast die MVP-Zeile nicht |
| 0.32.11 | STAUBTAL hat zwei neue Kachelarten (Aufzug `^` und `v`) | eine alte Version kennt sie nicht und saehe dort Boden - darum wird die Version beim Beitreten verglichen, und ein alter Gast wird abgewiesen |

Das persoenliche Music Kit wird vom eigenen Konto geladen und nur auf dem
eigenen Rechner fuer Sieg und Niederlage abgespielt. Es wird nicht ueber
das Gefecht an andere verteilt. Auf dem Kontoserver muss vorher die neue
Spalte samt Groessenpruefung aus `docs/KONTO.md`, Abschnitt 5.6, angelegt
und die aktualisierte ADMIN-Funktion aus Abschnitt 5.8 eingespielt sein.

**0.32.12:** Gameplay-Randfehler im gemeinsamen Spielerkern behoben:
verzoegerte Medkits heilen keine toten oder am Boden liegenden Spieler,
Waffenwechsel bricht die Heilung ab, Stuerze beenden den Dash, und
Geschosse mit Nulltempo loesen beim Treffer keinen Absturz aus. Kartenraender
gelten nicht als Loecher, dadurch wechseln Raketen dort nicht ungewollt die
Ebene. Das Drahtprotokoll bleibt gleich; Gastgeber und Gast muessen wegen
des geaenderten Spielverhaltens dieselbe Version verwenden.

**0.32.13:** Das Weltpaket schickt zusaetzlich `df`, die verbleibende Zeit
der Dash-Bildfolge. Damit zeichnet der Gast dieselben Nachbilder und den
Ausklang wie der Gastgeber. Kein neuer Port; aeltere Versionen kennen das
Feld nicht und werden wie ueblich beim Beitritt abgewiesen.

**0.32.14:** Die Dash-Animation wurde visuell ueberarbeitet. Das Netzpaket,
die Karte und die Mehrspielerregeln bleiben unveraendert.

**0.32.15:** Dash-Windlinien und Medkit-Pixelkorrektur sind rein visuell;
Netzpaket und Karten bleiben unveraendert.

**0.32.16:** Windlinien bauen sich nacheinander auf und das Muendungsfeuer
sitzt vor dem Lauf. Rein visuell; Netzpaket und Karten bleiben unveraendert.

**0.32.18:** Das Gefecht meldet jetzt auch Nachladen, Zu-Boden-Gehen und den
Rundenstart als Klangereignisse an Gaeste weiter. Der vorhandene Nahkampfeffekt
enthaelt ausserdem die Trefferart (organisch/metallisch), damit der Gast den
gleichen Einschlag wie der Gastgeber hoert. Kein neuer Port; wegen der neuen
Ereignisse muessen Gastgeber und Gaeste dieselbe Version nutzen.

**0.32.19:** Der lokale Nahkampfeingabeweg spielt keinen zusaetzlichen
Platzhalterklang mehr ab. Der Schwung- oder Trefferklang kommt wie zuvor aus
dem gemeldeten Welt-Ereignis; das Paketformat und die Netzereignisse bleiben
unveraendert. Gastgeber und Gast muessen wegen des Klangverhaltens dieselbe
Spielversion verwenden.

## 13. Was fehlt

**OFFEN**, bewusst, weil es ein Test war:

* **Keine Vorhersage beim Gast.** Ueber das Internet unspielbar. Wer das
  will, braucht Eingabepuffer, Rueckrechnung und Korrektur - das ist mehr
  Arbeit als der ganze jetzige Mehrspieler.
* **`NETZ["stumm_nach"]` wird nicht benutzt.** Ein Gast, dessen Rechner
  einfach stehen bleibt, faellt erst auf, wenn TCP die Leitung abbricht.
  Die Zahl steht bereit, die Pruefung fehlt.
* **Kein Wiedereinstieg nach Verbindungsabbruch.** Wer rausfliegt, ist weg;
  beim Wiederverbinden bekommt er eine neue Nummer und faengt bei null an.
* **Keine Karte fuer Mannschaften.** `testkarte()` hat keine getrennten
  Einstiegsseiten. `_einstiegsort` gleicht das aus, ersetzt aber keine
  Karte mit zwei Basen.
* **Der Kreis liegt immer in der geometrischen Mitte.** Keine Pruefung, ob
  dort Boden ist. Bei 96 px Radius ist immer genug frei - auf einer
  anderen Karte muss man das pruefen.
* **Kein Ton fuer Mannschaftsereignisse.** Kein Klang beim Erobern, kein
  Rundenende-Signal.
* ~~Kein Wegesucher.~~ Seit 0.27 gibt es ihn (`wege.py`, 12b). Die
  Haengerwache bleibt als Rueckfall.

---

## 14. Wo das alles liegt

| Zweig | Version | Inhalt |
| --- | --- | --- |
| `main` | 0.15.0 | **ohne** Mehrspieler. Die zwei Mehrspieler-Commits wurden zurueckgenommen. |
| `multiplayer-test` | 0.16.0 | **mit** Mehrspieler, vollstaendig, dieser Stand. |

**Versionsnummern.** 0.15.0 gehoert dem Hauptzweig, 0.16.0 diesem. Keine
Nummer wird zweimal vergeben, auch nicht ueber Zweige hinweg - siehe
README, Abschnitt "Versionsnummern".

**Starten:**

```
python -m dustfront --lobby
python -m dustfront --host --name MEISTER --modus huegel --ende zeit --wert 600
python -m dustfront --join 192.168.1.7:50505 --name GAST
python -m dustfront --bestenliste
```

`--modus` ist einer von `pvp pve pvpve team versus huegel`, `--ende` ist
`zeit` oder `abschuesse`, `--knapp` begrenzt die Munition. Zum Spielen
ohne Kommandozeile `DUSTFRONT.bat` bzw. `.command` starten und im
Hauptmenue MEHRSPIELER waehlen.

---

## 15. Wiederaufbau, Schritt fuer Schritt

Die Reihenfolge ist wichtig: jeder Schritt ist fuer sich lauffaehig und
pruefbar. Wer sie umstellt, sitzt vor einem Stapel, der nicht laeuft und
nicht sagt, woran es liegt.

**Schritt 1 - `netz.py`.** `Leitung` mit Puffer und Zeilenschnitt,
`Gastgeber` (annehmen, holen, gegangen, an_alle, an_einen), `Gast`, dazu
`adresse_lesen`, `eigene_adresse`, `name_saeubern`. Weiss nichts vom Spiel.
*Pruefbar:* zwei Steckdosen auf `127.0.0.1`, eine Nachricht hin und
zurueck.

**Schritt 2 - `config.py`.** `NETZ`, `MODI` mit den fuenf Schaltern
(`gegner`, `beute`, `revive`, `teams`, `runden`, `zone`), `GEFECHT`.
*Pruefbar:* alle Spielarten haben alle Schluessel.

**Schritt 3 - `Kaempfer` und `Gefecht`, nur pvp.** Fraktion je Spieler,
`_dazu`, `_einstiegsort`, `_meine_eingabe`, `_anwenden`, `_weltmeldung`,
`_welt_uebernehmen`, `knoepfe_sammeln` (siehe 12.1!). **Und
`_welt_verdrahten()`** - Ton, Ruckeln, Blut- und Brandflecken, siehe 12.9;
ohne das laeuft alles davon still ins Leere. *Pruefbar:* zwei Szenen ueber
echte Steckdosen, beide sehen einander, einer trifft den anderen, und man
hoert es.

**Schritt 4 - Namen, Punkte, Bestenliste, Endtafel.** *Pruefbar:* Runde
endet nach Zeit und nach Abschuessen.

**Schritt 5 - Zeichnen beim Gast.** `_fremde_wesen` und `_fremde_luft` fuer
Beute, Gegner, Geschosse, Granaten. Zielhilfen und Ziellinie nicht vergessen -
`zeichnen()` muss **beide** rufen, und `_eigenes_zielen()` gehoert dazu
(12.11). *Pruefbar:* der Gast sieht eine fliegende Granate, und seine
Ziellinie folgt seiner Maus.

**Schritt 6 - pve.** `REVIVE`, `Kaempfer.sterben` ohne Tod, `_revive`
(erst sammeln, dann anwenden), `KampfBeute`, `KampfGegner` mit eigener
Zielwahl (12.3), `_wellen`. *Pruefbar:* dem **Gastgeber** aufhelfen (12.2),
Gegner verteilen sich.

**Schritt 7 - pvpve und knappe Munition.** `MUNITION`, Vorrat,
Munitionskisten, Nachladen gegen den Vorrat verrechnen.

**Schritt 8 - Mannschaften.** `TEAMS`, `team` in `MODI`, `_team_fuer`,
`_fraktion_fuer` mit Team, `_einstiegsort` mit Team, Teamkonto in
`_tote_abrechnen`, `tm` in der Weltmeldung, Farben in `_farbe_fuer`,
Teamkopf in der Anzeige. *Pruefbar:* zwei Mannschaften, zwei Fraktionen,
ein Abschuss zaehlt fuer die Mannschaft.

**Schritt 9 - versus.** `VERSUS`, `runden`-Schalter, `raus`, `_runden`,
`_runde_aufbauen`, `_beide_besetzt` (12.7), `_darf_helfen` (12.6), eigene
Boden- und Aufhelfzeiten am `Kaempfer`. *Pruefbar:* Runde geht an die
Mannschaft, die noch steht; nach der Pause stehen alle wieder mit vollem
Magazin.

**Schritt 10 - huegel.** `ZONE`, `zone_mitte` aus den Kartenmassen,
`in_der_zone`, `_zone`, `boden=`-Aufruf in `welt_zeichnen`,
`Renderer.kreis_zone`, Balken in der Kopfzeile. *Pruefbar:* der Kreis ist
im Bild nachweisbar (12.5), Gleichstand laedt nicht, der volle Kreis
beendet das Gefecht.

**Schritt 11 - Startdateien und Schalter.** `--host`, `--join`, `--modus`,
`--ende`, `--wert`, `--knapp`, `--kein-schutz`, `--medkits`,
`--keine-medkits`, `--bestenliste`; die vier Startdateien. Alle Schalter
gehoeren ins `willkommen`, sonst spielt der Gast nach anderen Regeln.

**Schritt 12 - Tests.** Alles oben Genannte gehoert in
`tests/test_spiel.py`, mit **echten** Steckdosen auf `127.0.0.1`. Was dort
nicht durchgeht, geht auch im LAN nicht durch.

---

## 16. Was die Tests pruefen

Im Abschnitt "LAN-Gefecht" von `tests/test_spiel.py`, rund 60 Pruefungen.
Jede Zeile hier ist eine Zeile dort.

**Verbinden:** Gastgeber macht auf, Gast verbindet sich, beide kennen
beide, Namen kommen unveraendert an, Positionen stimmen ueberein, jeder hat
eine eigene Fraktion, zwei Spieler treffen sich wirklich, ein Gast, der
abbricht, reisst den Gastgeber nicht mit.

**Gast sieht alles:** Medkits erscheinen und sind nutzbar, Ziellinie und
Zielhilfen, Mausrad scrollt die Ebenen, Granaten sind sichtbar, Munition
wird angezeigt, Treppen funktionieren, Nachladen ist zu sehen.

**Spielarten:** Spielart und Endbedingung kommen beim Gast an; pvp endet
bei der gewaehlten Abschusszahl; pve hat eine Fraktion, Wellen starten und
wachsen mit der Spielerzahl, Gegner verteilen sich, Aufhelfen funktioniert
**auch beim Gastgeber**, pve endet wenn alle liegen, jede Welle hilft
allen auf; knappe Munition nimmt nur, was der Vorrat hergibt.

**Mannschaften:** Gastgeber in Mannschaft 0, der Neue in die kleinere,
zwei Mannschaften sind zwei Fraktionen, gleiche Mannschaft gleiche
Fraktion, Mannschaft kommt beim Gast an, ein Abschuss zaehlt fuer die
Mannschaft und den Schuetzen, team endet bei der Teamabschusszahl, der
Gast erfaehrt den Sieger.

**versus:** kuerzere Bodenzeit und laengeres Aufhelfen, dem Gegner hilft
niemand, dem eigenen Mann schon, am Boden ist die Runde nicht entschieden,
abgelaufene Bodenzeit heisst raus, die Runde geht an die Mannschaft die
noch steht, Pause laeuft, nach der Pause neue Runde mit vollem Magazin und
Abstand, genug Rundensiege beenden das Gefecht, allein faengt keine Runde
an.

**huegel:** Kreis liegt in der Kartenmitte, der Gast rechnet dieselbe
Mitte, drinnen/draussen/falsche Ebene, allein laedt es, Gleichstand laedt
nicht, Vorsprung 2 laedt schneller, Obergrenze haelt, Ladestand kommt beim
Gast an, voller Kreis beendet das Gefecht, **der Kreis ist im Bild
nachweisbar** und die Figur steht darauf.

**Die gemeldeten Fehler aus 0.17.0:** beide Seiten haben einen echten
Tonausgang, spueren Treffer in der Kamera und hinterlassen Flecken, aber
keine Zeitlupe; ein Sturztod versetzt niemanden, zaehlt trotzdem als Tod
und wartet die uebliche Zeit ab; die Ziellinie des Gastes trifft genau den
Mauszeiger und dreht die Figur sofort mit; Rauch und fallende Granaten
kommen beim Gast an und verschwinden dort auch wieder.

**Die neuen Schalter:** Einstiegsschutz an und aus, Zahl der Medkits beim
Einstieg, Medkit-Nachschub an und aus - jeder davon beim Gastgeber gesetzt
und beim Gast nachgeprueft.

**Granate und Rauch (im Spielkern, ohne Netz):** eine Granate rollt ueber
die Kante, faellt weich (unter 8 px je Bild) und zuendet erst unten; eine
Rauchgranate macht genau eine Wolke, die aufzieht, im Bild wirklich
verdeckt - auf ihrer Ebene und von der Ebene darueber - und nach ihrer
Zeit verschwindet.

**Balance, gemessen statt geglaubt:** zwei Brecheisenschlaege toeten, einer
nicht, und der Takt liegt ueber der Unverwundbarkeit; Schrot trifft auf 260
px und nah trotzdem haerter; der Scharfschuetze trifft auf 900 px, weiter
als das Bild breit ist.

**In `tests/test_menues.py`:** Bestenliste anlegen, eintragen, sortieren,
Neustart ueberleben, kaputte Datei abfangen, Namen saeubern, Adressen
zerlegen.

**Spielerkosmetik (0.28):** zu kurz, zu lang, falsches Format, ein Kopf,
der mehr Proben behauptet, als da sind; der Ton wird immer leiser, endet in
Stille, kein Abschnitt liegt ueber der Grenze, ein Knall, der schnell genug
abklingt, bleibt unangetastet; PNG zu gross, kaputt, kein PNG; Teile in
falscher Reihenfolge, falscher Fingerabdruck; das Konto merkt sich die
eigene und vergisst eine abgelehnte. Im Netz mit drei echten Rechnern:
alle bekommen alles, ein Neuer sperrt MIT KOSMETIK, bis er alles hat,
gefaelschte Pakete werden abgelehnt, mit Kosmetik klingt und zeigt die
Blendgranate den Werfer - beim Gastgeber wie beim Gast, im Bild
nachgewiesen -, ohne Kosmetik und ohne Werferkosmetik knallt sie wie immer;
aendern, entfernen und gehen kommen bei allen an.

**In `tests/test_gastspiegel.py`** (seit 0.34.235): Gastgeber und Gast
nebeneinander, alles aus den Tabellen des Spiels, verglichen in Stand, Bild,
Texten, Klaengen, Effekten und Kamera. Nicht geprueft: ob etwas gut aussieht
oder sich gut anfuehlt, Ruckeln bei schlechter Leitung (dafuer `gastprobe.py`)
und mehr als ein Gast zugleich.

**In `tests/kontoseite_browser.py`** (Chromium ueber Playwright, mit
vorgetaeuschtem Server): die Grenze der Seite ist Probe fuer Probe die des
Spiels; WAV und MP3 laden, zu kurz abgelehnt, Zuschneiden mit der Maus
bleibt in den Grenzen; was die Seite hochlaedt, nimmt das Spiel an und es
klingt dort wie in der Vorschau; entfernen loescht die Zeile; fehlt die
Tabelle, sagt die Seite, was zu tun ist.

---

## 17. Der eine Satz zum Merken

Der Gastgeber rechnet, der Gast zeigt an. Alles, was der Gast sehen soll,
muss in der Weltmeldung stehen - und alles, was nur einen Augenblick lang
wahr ist, muss gesammelt werden, bevor es ins Paket geht.
