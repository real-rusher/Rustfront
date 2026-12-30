# Lobby beitreten: "LOBBY NICHT ERREICHBAR - CODE FALSCH ODER ZU"

Was am 30.12.2026 kaputt war, warum, was seit **0.34.254** anders ist und was
bleibt. Wie das Netz im Ganzen aufgebaut ist, steht in
[`MEHRSPIELER.md`](MEHRSPIELER.md).

## Kurz gesagt

Der Code stimmte, und die Lobby war offen. Cloudflare gab den Code sofort
heraus, machte ihn im Internet aber erst viel spaeter auffindbar, gemessen
rund 15 Minuten. Wer vorher beitrat, bekam die Fehlermeldung. Das Spiel wartet
jetzt, bis der Code geht. Die Verzoegerung selbst liegt bei Cloudflare und ist
von hier aus nicht zu beheben.

## Was man gesehen hat

* Beitreten mit Code: LOBBY NICHT ERREICHBAR - CODE FALSCH ODER ZU, danach
  wieder die eigene Lobby.
* Beitreten ueber die Serverliste: dasselbe, obwohl die Lobby dort stand. Die
  Liste kommt vom Konto-Server, nicht von Cloudflare. Sie wusste also von der
  Lobby, der Weg dorthin fehlte aber noch.
* Der Gastgeber sah niemanden kommen: Die Anfrage erreichte ihn nie.
* Aktualisieren half nicht, denn am Spielstand lag es nicht.

## Die Ursache

Ein Online-Code ist der Name eines "Quick Tunnels" von Cloudflare. Bis jemand
damit hereinkommt, muss zweierlei geschehen:

1. Der Gastgeber verbindet sich mit Cloudflare (`Registered tunnel
   connection`). Das dauert Sekunden.
2. Cloudflare traegt den Namen `CODE.trycloudflare.com` ins DNS ein, das
   Adressbuch des Internets. **Das kam zu spaet.**

Das Spiel hielt den Code schon nach Schritt 1 fuer fertig. Andere melden
dasselbe seit Mitte Dezember 2026:
[cloudflared, Issue 1835](https://github.com/cloudflare/cloudflared/issues/1835).

Zwei Dinge machten es schlimmer:

* **Jede neue Lobby holte einen neuen Code.** Auch ein gescheiterter Beitritt
  fuehrt in eine neue eigene Lobby. Die Wartezeit begann damit von vorn.
* **Zu viele neue Codes in kurzer Zeit** lehnt Cloudflare ab (Fehler 429).

## Was gemessen wurde (30.12.2026, ein Windows-PC)

| Geprueft | Ergebnis |
| --- | --- |
| Zwei Codes von echten, offenen Lobbys | beide nicht im DNS, auch nicht bei den Nameservern von Cloudflare selbst |
| Direkt bei Cloudflare angefragt, am DNS vorbei | Antwort 530, Fehler 1016 (Origin DNS error) |
| Zwei Test-Tunnel, einer ueber HTTP/2, einer ueber QUIC | nach gut 100 Sekunden beide nicht erreichbar; am Protokoll liegt es nicht |
| Ein Test-Tunnel, der stehen blieb | nach 12 Minuten noch nicht erreichbar, **nach rund 15 Minuten** im DNS und erreichbar, danach durchgehend |

Die 15 Minuten sind eine einzelne Messung. Im Issue oben nennen andere etwa
5 bis 8 Minuten. Es kann also kuerzer oder laenger dauern.

## Was seit 0.34.254 anders ist

| Aenderung | Wo |
| --- | --- |
| Das Spiel fragt alle 5 Sekunden per HTTPS bei cloudflare-dns.com, ob der Name schon steht | `online.Namenswache`, `online.name_steht` |
| Der Gastgeber sieht WIRD FREIGESCHALTET mit Uhr | `anzeige.py`, `sitzung.code_zeile` |
| In der Serverliste steht eine Lobby erst, wenn man hineinkommt | `Gastgeber.erreichbar` (`netz.py`), `Gefecht._aushang_fuehren` |
| Wer den Code zu frueh eingibt, wartet und tritt von selbst bei, hoechstens 45 Minuten; ESC bricht ab | `online.GeduldigerZugang` |
| Der Code bleibt beim Verlassen der Lobby erhalten, solange das Spiel laeuft und die naechste Lobby denselben Port bekommt | `online.abstellen`, `online.tunnel_fuer` |
| Lehnt Cloudflare neue Codes ab (429), steht ZU VIELE NEUE CODES da, und die Abstaende zwischen den Versuchen wachsen | `online.Tunnel` |

Ist cloudflare-dns.com gesperrt, verbindet das Spiel sofort, wie vor 0.34.254.
Die Zeiten stehen in `K.ONLINE` (`namen_takt`, `namen_frist`, `namen_geduld`).
Die Pruefungen stehen in `tests/test_spiel.py`, Abschnitt 0.34.254.

## Was bleibt

* Nach jedem Start des Spiels ist der Code neu, und die Wartezeit kann wieder
  anfallen.
* SCHNELLES SPIEL wartet nicht, sondern nimmt die naechste Lobby.
* Ein falsch getippter Code sieht zuerst genauso aus wie ein ganz neuer: Beide
  stehen nicht im DNS. Darum fragt das Spiel beim Warten STIMMT DER CODE?
* Der Beitritt zwischen zwei echten PCs ueber Cloudflare wurde vor der
  Veroeffentlichung nicht geprueft, nur mit einer Attrappe.

## So spielt man damit

1. Beide haben dieselbe Version, mindestens 0.34.254.
2. Der Gastgeber macht die Lobby auf und laesst das Spiel offen.
3. Der Gast gibt den Code ein und wartet, oder er nimmt die Serverliste, sobald
   die Lobby dort erscheint.

## Wenn es wieder auftritt

Zuerst nachsehen, ob der Name im DNS steht (CODE ersetzen):

    nslookup CODE.trycloudflare.com 1.1.1.1

* **Kein Eintrag:** Cloudflare ist noch nicht so weit, oder der Code ist falsch.
* **Eintrag da, Beitritt scheitert trotzdem:** Es ist ein anderer Fehler. Dann
  Versionen vergleichen und pruefen, ob die Lobby noch offen ist.

Beim Testen nicht viele Tunnel hintereinander starten, sonst kommt 429.

## Moeglicher zweiter Weg

Pinggy (kostenlos, ueber `ssh`) gab im Test nach 2 Sekunden eine Adresse, die
sofort ging. Eingebaut ist es nicht: Eine Verbindung endet nach 60 Minuten, und
die Daten laufen unverschluesselt ueber einen weiteren fremden Dienst. bore.pub
und serveo.net gingen im Test nicht.
