# Lobby beitreten: sofort statt nach 10 Minuten

Warum man einer Lobby zeitweise erst nach 10 bis 20 Minuten beitreten konnte,
wie es seit **0.34.261** (nachgebessert in 0.34.262 und 0.34.263) geht und was zu tun ist, wenn es klemmt. Wie das Netz
im Ganzen aufgebaut ist, steht in [`MEHRSPIELER.md`](MEHRSPIELER.md).

## Kurz gesagt

Bisher bestellte jede Lobby bei Cloudflare einen neuen Namen, und seit Dezember
2026 macht Cloudflare neue Namen erst nach Minuten auffindbar. Jetzt leiht sich
die Lobby einen **festen Tunnel**, dessen Adresse laengst im Internet steht.
Klappt das nicht, nimmt sie von selbst den alten Weg mit Wartezeit.

**Eingerichtet ist es seit dem 30.12.2026, mit 60 Tunneln.** Ohne
Einrichtung laeuft alles wie in 0.34.260.

## So haengt es zusammen

    Gastgeber                                    Cloudflare                 Gast
    Lobby <- WsTor (127.0.0.1) <- cloudflared <- fester Tunnel
                                                 Vermittler /CODE  <-  Spiel

| Teil | Wo | Aufgabe |
| --- | --- | --- |
| Vermittler | `tools/vermittler/vermittler.mjs`, laeuft im Cloudflare-Konto | verleiht die Tunnel und fuehrt Gaeste mit einem Code zur richtigen Lobby |
| Feste Tunnel | Cloudflare-Konto, `dustfront-01`, `dustfront-02`, ... | die Verbindung zum Gastgeber, bleiben dauerhaft |
| `FesterTunnel` | `dustfront/feste_tunnel.py` | leiht, startet cloudflared, erneuert, gibt zurueck |
| `WsTor` | ebenda | macht aus dem WebSocket von Cloudflare wieder rohes TCP fuer `netz.py` |
| `FesterZugang` | ebenda | der Weg des Gastes, ohne cloudflared (das ist nur die Reserve) |
| Einstellungen | `K.ONLINE["feste"]` | Adresse und Zeiten; leere Adresse schaltet alles ab |

Zwei deutsche Woerter (WOLF-KAKTUS, seit 0.34.263) heissen fester Tunnel, vier
englische heissen alter Weg. Der Code bleibt gleich, solange das Spiel laeuft.

Innen haengt das Spiel `-dust-front` an (`feste_tunnel.ANHANG`), weil der
Vermittler vier Woerter verlangt und der Server mindestens 8 Zeichen. In der
Serverliste, in Einladungen und bei Cloudflare steht also
`wolf-kaktus-dust-front`; zu sehen ist das nirgends (`online.anzeige`,
`online.code_lesen`). Zwei Woerter sind rund 152.000 Codes: einen fremden zu
erraten ist muehsam, aber nicht unmoeglich. Fuer private Runden gibt es das
Kennwort.

**Serverliste und Freunde** laufen ueber denselben Code. Eine Lobby haengt aus,
sobald sie erreichbar ist, wenn der Gastgeber angemeldet ist und IN DER
SERVERLISTE an ist.

## Einrichten (einmal, nur der Besitzer)

1. Im Spielordner `werkzeug_vermittler.py` doppelklicken (oder
   `py werkzeug_vermittler.py`).
2. Dem Fenster folgen. Es oeffnet die richtige Seite bei Cloudflare, dort wird
   ein Zugangsschluessel erstellt und eingefuegt. Er wird nirgends gespeichert.
3. Am Ende probiert es den ganzen Weg mit drei echten Lobbys aus.

`py werkzeug_vermittler.py --nur-test` macht nur die Probe, ohne Schluessel.
Noch einmal einrichten ist noetig, wenn sich `vermittler.mjs` aendert. Laufende
Lobbys bekommen dabei einen neuen Code. In den ersten Sekunden danach kennen
noch nicht alle Rechner von Cloudflare das Programm und antworten mit 404; das
Werkzeug wartet das seit 0.34.262 ab, bevor es probiert.

## Was gemessen wurde (30.12.2026)

Ein Windows-PC, echtes Cloudflare, einfache Testgaeste statt ganzer Spiele,
Gastgeber und Gaeste auf demselben Rechner:

| Geprueft | Ergebnis |
| --- | --- |
| Beitritt | 0,19 s |
| Ein Gast | 120 von 120 Nachrichten, Ping 41 ms |
| 29 Gaeste, 40 Sekunden | 34.800 von 34.800 Nachrichten, Ping in der Mitte 56 ms, 95 % unter 128 ms, einmal 924 ms |

Das war ein Vorversuch mit derselben Technik, noch nicht dieses Programm. Mit
dem Spiel selbst, am selben Abend auf demselben PC direkt nach dem Einrichten:
Lobby offen nach 1,7 s, Gast drin nach 0,3 s, Ping 45 ms. Zwei Lobbys davor
scheiterten noch, eine nachweislich an der 404 von eben.
**Offen** ist der Beitritt zwischen zwei PCs an verschiedenen Anschluessen und
auf verwalteten PCs.

## Grenzen

* **Kosten: keine.** Gratisplan von Cloudflare. Ein Beitritt zaehlt als eine
  Anfrage, eine offene Lobby als eine je Minute, 100.000 am Tag sind frei. Wie
  lange gespielt wird, zaehlt nicht.
* **So viele Lobbys gleichzeitig, wie es Tunnel gibt.** Das Einrichten versucht
  60 und sagt, wie viele Cloudflare nimmt. Alle weiteren nehmen den alten Weg.
* **Die Verbindung vom Vermittler zum Tunnel (Workers VPC) ist bei Cloudflare
  Beta.** Sie kann sich aendern oder spaeter etwas kosten. Dann bleibt der alte
  Weg. Offiziell verlangt sie QUIC (UDP); ueber TCP geht sie im Test mit der
  Adresse 127.0.0.1, zugesagt ist das nicht.
* **Der Schluessel eines Tunnels geht an jeden, der ihn leiht.** Wer ihn
  behaelt und ein eigenes Programm dafuer schreibt, koennte spaeter Gaeste einer
  fremden Lobby abfangen, die gerade denselben Tunnel hat, und sie zu sich
  fuehren. Fuer eine Runde unter Freunden ist das vertretbar; Kennwoerter, die
  man auch anderswo benutzt, gehoeren nicht in eine Lobby. Abhilfe bei
  Missbrauch: die Tunnel im Dashboard loeschen und neu einrichten.
* Mehr als 8 Gaeste laesst das Spiel noch nicht zu (`K.NETZ["hoechstens"]`).

## Wenn es klemmt

| Man sieht | Bedeutet |
| --- | --- |
| Code mit englischen Woertern, WIRD FREIGESCHALTET | Der feste Tunnel ging nicht. Warten hilft; `werkzeug_vermittler.py --nur-test` zeigt, woran es liegt |
| CODE FALSCH ODER ZU bei deutschen Woertern | Tippfehler, oder die Lobby ist zu |
| CLOUDFLARE NICHT ERREICHBAR | Internet weg oder `workers.dev` gesperrt |

Wie viele Tunnel frei sind, zeigt im Browser
`https://lobby.dustfront-9ea9dc.workers.dev/api/stand`.

## Der alte Weg und warum er so langsam ist

Ein Code aus englischen Woertern ist der Name eines "Quick Tunnels". Der
Gastgeber ist nach Sekunden mit Cloudflare verbunden, aber den Namen
`CODE.trycloudflare.com` traegt Cloudflare getrennt davon ins DNS ein, und
**das kommt zu spaet**. Gemessen am 30.12.2026: rund 15 Minuten; andere melden
2 bis 22 ([cloudflared, Issue 1835](https://github.com/cloudflare/cloudflared/issues/1835)).
Direkt bei Cloudflare anfragen, am DNS vorbei, geht nicht (Fehler 1016).

Seit 0.34.254 wartet das Spiel darauf, statt CODE FALSCH zu melden
(`online.Namenswache`, `online.GeduldigerZugang`, hoechstens 45 Minuten, ESC
bricht ab), und in der Serverliste steht eine Lobby erst, wenn man
hineinkommt. Nachsehen, ob ein Name schon steht (CODE ersetzen):

    nslookup CODE.trycloudflare.com 1.1.1.1

Nicht viele Quick Tunnels hintereinander starten: Cloudflare lehnt dann eine
Weile alle neuen ab (429, im Spiel ZU VIELE NEUE CODES).

## Was sonst geprueft und verworfen wurde

| Weg | Warum nicht |
| --- | --- |
| Alles ueber den Vermittler selbst, ohne Tunnel | einzelne Nachrichten sind im Gratisplan begrenzt; als Dauerstrom haelt Cloudflare sie zurueck (gemessen: 0 von 120) |
| Direkt von PC zu PC (iroh) | Windows fragt nach der Firewall, und Mitspieler sehen die IP-Adresse |
| Eigene Domain | kostet Geld; Gratis-Domains verlangen Adresse und Telefonnummer |
| Pinggy | eine Verbindung endet nach 60 Minuten |
