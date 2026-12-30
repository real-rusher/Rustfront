"""
DUSTFRONT - Feste Tunnel: sofort beitreten (seit 0.34.261)
==========================================================

Gemeldet: Mit einem Online-Code kam man erst herein, wenn die Lobby 10 bis
20 Minuten offen war. Cloudflare traegt den Namen eines neuen Quick Tunnels
(online.Tunnel) erst so spaet ins Internet ein, und daran ist von hier aus
nichts zu aendern (docs/LOBBY_BEITRITT.md).

**Wie es jetzt geht.** Es braucht keinen neuen Namen mehr. Im kostenlosen
Cloudflare-Konto des Projekts liegen feste Tunnel bereit und davor ein
kleines Programm unter einer Adresse, die es immer gibt, der Vermittler
(tools/vermittler/vermittler.mjs, eingerichtet mit werkzeug_vermittler.py):

    Gastgeber                                 Cloudflare                Gast
    Lobby <- WsTor (127.0.0.1) <- cloudflared <- fester Tunnel
                                                 Vermittler /CODE  <-  WebSocket (wszugang.py)

1. Die Lobby denkt sich einen Code aus zwei Woertern aus und leiht damit
   einen freien Tunnel (`/api/oeffnen`). Alle `halten` Sekunden erneuert sie
   die Leihe; bleibt das aus, wird der Tunnel wieder frei.
2. cloudflared laeuft wie bisher, nur mit dem Schluessel dieses Tunnels:
   dasselbe Programm, nur ausgehendes TCP, keine Firewall-Abfrage.
3. Ein Gast nennt dem Vermittler den Code und ist drin. Er braucht dafuer
   kein cloudflared, auf iPhone und iPad ist es derselbe Weg.

**Geht etwas davon nicht** (kein Tunnel frei, Vermittler nicht erreichbar),
nimmt die Lobby von selbst den alten Weg: ein Quick Tunnel mit einem Code
von Cloudflare und seiner Wartezeit. Welcher Weg es ist, sieht man am Code:
unsere Woerter sind deutsch (`WOERTER`), die von Cloudflare englisch.

GRUND fuer das WsTor: durch diese Tunnel kommt beim Gastgeber ein WebSocket
an, die Lobby spricht aber rohes TCP (netz.py). Das WsTor packt aus und ein,
damit an Lobby und Gefecht nichts zu aendern war.
"""

from __future__ import annotations

import base64
import difflib
import hashlib
import json
import os
import queue
import secrets
import socket
import struct
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from . import config as K
from . import online
from . import plattform as geraet
from .wszugang import HandschlagFehler, WebSocket, WsZugang, _MAGIE, _maskieren

F = K.ONLINE["feste"]
KENNUNG = "dustfront"            # User-Agent: mit dem lief der Vorversuch (docs/LOBBY_BEITRITT.md)

# Die Woerter der eigenen Codes. Kurz, ohne Umlaute, am Telefon zu verstehen.
# Neue duerfen dazu, solange sie nur aus a bis z bestehen (2 bis 12 Zeichen).
WOERTER = tuple("""
abend acker adler affe ahorn alarm amboss ampel anker apfel arena asche atlas auge axt
bach bagger bahn balken ball bambus bank bass bauer baum beere berg besen beton biber biene
birke birne blatt blech blei blitz block blume boden bogen bohne boje bolzen boot brett
brief brise brot brunnen bucht bunker burg busch butter dach dachs damm dampf deich delfin diamant
diesel distel dolch donner dorf dorn drache draht dreieck dschungel duft ebbe eiche eimer eisen
elch elster engel ente erbse erde esel eule fackel faden falke farbe farn fass feder feld fels
fenster feuer fichte figur filter finger fisch flagge flamme flasche floss fluss flut folie
frosch fuchs funk funke gabel gans garten geysir giebel gipfel gitter glas glocke gold graben granit
gras grotte gurke hafen hagel hahn hai hammer hase haus hecht hecke helm hering herbst herd
himmel hirsch hobel hof holz honig horn hummel hund hupe hut igel insel jaguar jeep kabel
kaktus kamel kamin kanal kanne kante kapsel karte kasten kater kegel keller kerze kessel kette
kiefer kies kiste klee klippe knopf kobra koffer kohle kompass koralle korb korn krabbe kran
kreide kreis kreuz krug kupfer kurbel lachs lager lampe lanze lasso laub lava leine leiter
lerche leuchter licht lilie linde linse loch loewe luchs luft lupe magnet mais mantel marder
marmor mast mauer maus meer messing meteor mond moor moos motor mulde muschel nadel nagel
nebel nelke nest netz norden nuss oase ofen olive orkan osten otter palme panther papier
paprika pfad pfeil pferd pflug pilz pinsel pirat planet platte pokal polar prisma pumpe quarz
quelle rabe rad radar radio rakete rampe raupe regen reifen reis ring robbe rohr rose rost
ruder rudel sack salz sand sattel saturn schaf schal schiene schiff schild schilf schirm schlauch
schloss schnee schnur schraube schwan schwert see segel seil senf sessel sichel signal silber
socke sonne spaten specht speer spiegel spinne spule stadt stahl star staub stein stern stiefel
stock strand strauss strom stufe sturm sumpf tal tanne tasse taube teich teller tempel tiger
tinte tisch tonne topf tor torf treppe trichter trommel tuch tukan tulpe tunnel turm ufer uhr
ulme vase vogel vulkan waage wabe wald wal wand wanne wappen wasser weide weizen welle welpe
westen wiese wind winter wolf wolke wolle wurzel zahn zange zaun zebra zelle zelt ziegel zimt
zinn zirkel zitrone zucker zug zweig zwiebel
""".split())
_MENGE = frozenset(WOERTER)


# Der Code der letzten eigenen Lobby: die naechste fragt zuerst nach demselben.
# GRUND: wer kurz woanders mitspielt und zurueckkommt, soll seinen Freunden
# keinen neuen schicken muessen (wie online.abstellen beim Quick Tunnel).
_mein_code: list = []


# Seit 0.34.263 sieht und tippt man nur zwei Woerter: WOLF-KAKTUS. Innen, beim
# Vermittler und auf dem Server heisst derselbe Code wolf-kaktus-dust-front.
# GRUND: beide nehmen nur lange Codes an (vier Woerter, mindestens 8 Zeichen).
# So war dort nichts zu aendern und nichts neu einzurichten. Zwei Woerter sind
# rund 152.000 Codes; wer unter sich bleiben will, nimmt ein Kennwort.
ANHANG = "-dust-front"


def neuer_code() -> str:
    a, b = secrets.SystemRandom().sample(WOERTER, 2)
    return a + "-" + b + ANHANG


def ist_fest(code: str) -> bool:
    """Ist das ein Code von uns und nicht einer von Cloudflare?

    Auch die vier deutschen Woerter von 0.34.261: wer noch so einen bekommt,
    soll lesen, dass die Version nicht passt. Drei davon genuegen (Tippfehler)."""
    teile = str(code or "").split("-")
    return len(teile) == 4 and (str(code).endswith(ANHANG) or sum(t in _MENGE for t in teile) >= 3)


def kurz(code: str) -> str:
    """So zeigt das Spiel einen Code: ohne den Anhang."""
    code = str(code or "")
    return code[:-len(ANHANG)] if code.endswith(ANHANG) else code


def _woerter(text: str) -> list:
    t = str(text or "").strip().lower()
    for von, nach in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        t = t.replace(von, nach)
    return t.replace("-", " ").split()


def aus_eingabe(text: str) -> str:
    """Aus WOLF-KAKTUS, "wolf kaktus" oder "wolfkaktus" den ganzen Code, sonst "".

    Nur, wenn beide Woerter von uns sind: "spiele-pc" bleibt ein Rechner im LAN."""
    teile = _woerter(text)
    if len(teile) == 1:
        t = teile[0]
        wege = [[t[:i], t[i:]] for i in range(2, len(t) - 1) if t[:i] in _MENGE and t[i:] in _MENGE]
        teile = wege[0] if len(wege) == 1 else []       # "dachsturm" ginge auf zwei Arten
    return "-".join(teile) + ANHANG if len(teile) == 2 and _MENGE.issuperset(teile) else ""


def gemeint(text: str) -> str:
    """Hat sich jemand in einem Wort vertippt? Dann der Code, der gemeint sein
    duerfte ("wolf-kaktuss" -> "wolf-kaktus"), sonst "". Nur zum Vorschlagen."""
    teile = _woerter(text)
    if len(teile) != 2 or sum(t in _MENGE for t in teile) != 1:
        return ""
    raus = [t if t in _MENGE else (difflib.get_close_matches(t, WOERTER, 1, 0.75) or [""])[0] for t in teile]
    return "-".join(raus) if all(raus) else ""


def an() -> bool:
    """Gibt es einen Vermittler, den man fragen darf?"""
    if not F["adresse"]:
        return False
    # Die Pruefungen fragen nichts im Netz - ausser ihrer eigenen Attrappe.
    return (os.environ.get("DUSTFRONT_OHNE_LADEN", "") in ("", "0")
            or F["adresse"].startswith("http://127.0.0.1"))


class Absage(Exception):
    """Der Vermittler hat geantwortet, aber nicht mit Ja. `status`: HTTP, 0 = keine Antwort."""

    def __init__(self, status: int, grund: str) -> None:
        super().__init__(grund)
        self.status = status


def anfragen(pfad: str, daten=None) -> dict:
    """Eine Frage an den Vermittler. Blockiert, also nur aus einem Faden rufen."""
    from . import ablage
    url = F["adresse"] + pfad
    try:
        a = urllib.request.Request(
            url, data=None if daten is None else json.dumps(daten).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "dustfront"})
        with ablage.oeffnen(a, url, wartezeit=F["frist"]) as antwort:
            roh = antwort.read(65536)
        return json.loads(roh.decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        raise Absage(e.code, "ANTWORT %s" % e.code)
    except Exception as e:                      # noqa: BLE001  nie das Spiel stoeren
        raise Absage(0, str(getattr(e, "reason", None) or e).upper()[:40])


def kommt_durch(code: str) -> bool:
    """Kaeme jetzt ein Gast herein? Fragt von draussen, also aus einem Faden.

    Macht denselben Handschlag wie ein Gast. GRUND (30.12.2026): eine
    gewoehnliche Anfrage kam schon durch, der erste Beitritt danach noch nicht."""
    ziel = urllib.parse.urlsplit(F["adresse"])
    try:
        WebSocket.verbinden(ziel.hostname, ziel.port or 443, ziel.scheme == "https", frist=F["frist"],
                            pfad="/da/" + code, kennung=KENNUNG).schliessen()
        return True
    except HandschlagFehler as e:
        if e.status:
            return False
    # Python kommt hier selbst nicht durch (Zertifikat, siehe FesterZugang):
    # dann genuegt die Anfrage ohne WebSocket, die kann auch Windows pruefen.
    from . import ablage
    url = F["adresse"] + "/da/" + code
    try:
        a = urllib.request.Request(url, headers={"User-Agent": KENNUNG})
        with ablage.oeffnen(a, url, wartezeit=F["frist"]) as antwort:
            return antwort.read(16) == b"da"
    except Exception:                           # noqa: BLE001  gleich noch einmal
        return False


# ══════════════════════════════════════════════════════════════════
# Beim Gastgeber: WebSocket auspacken
# ══════════════════════════════════════════════════════════════════

class WsTor:
    """Lauscht nur auf 127.0.0.1 und macht aus jedem WebSocket mit dem
    richtigen Code eine gewoehnliche Verbindung zur Lobby.

    Der Code wird hier noch einmal geprueft. GRUND: haengt nach einem Absturz
    noch das cloudflared eines frueheren Gastgebers am selben Tunnel, darf
    dessen Gast nicht in der falschen Lobby landen."""

    def __init__(self, code: str, spielport: int) -> None:
        self.code = code
        self.spielport = int(spielport)
        self._offen: set = set()
        self._sperre = threading.Lock()
        self._zu = False
        self._lauscher = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._lauscher.bind(("127.0.0.1", 0))
        self._lauscher.listen(K.NETZ["warteschlange"])
        self._lauscher.settimeout(0.25)          # wie in wszugang.py: damit accept() beim Schliessen endet
        self.port = self._lauscher.getsockname()[1]
        threading.Thread(target=self._annehmen, name="wstor", daemon=True).start()

    def _annehmen(self) -> None:
        while not self._zu:
            try:
                s, _ = self._lauscher.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            threading.Thread(target=self._einer, args=(s,), daemon=True).start()

    def _merken(self, s) -> bool:
        with self._sperre:
            if self._zu:
                return False
            self._offen.add(s)
            return True

    def _einer(self, s) -> None:
        spiel = None
        try:
            if not self._merken(s):
                return
            s.settimeout(K.ONLINE["ws_frist"])
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            puffer = b""
            while b"\r\n\r\n" not in puffer:
                stueck = s.recv(4096)
                if not stueck or len(puffer) > 65536:
                    return
                puffer += stueck
            kopf, puffer = puffer.split(b"\r\n\r\n", 1)
            zeilen = kopf.decode("latin-1").split("\r\n")
            pfad = (zeilen[0].split(" ") + ["", ""])[1].split("?", 1)[0]
            felder = {}
            for z in zeilen[1:]:
                name, _, wert = z.partition(":")
                felder[name.strip().lower()] = wert.strip()
            schluessel = felder.get("sec-websocket-key", "")
            if pfad == "/da/" + self.code:
                # Die Probe des Gastgebers: kommt man von draussen bis hierher?
                if schluessel:
                    s.sendall(self._zusage(schluessel) + self.rahmen(struct.pack(">H", 1000), 0x8))
                else:
                    self._antworten(s, "200 OK", "da")
                return
            if pfad != "/" + self.code or not schluessel:
                self._antworten(s, "404 Not Found", "")
                return
            try:
                spiel = socket.create_connection(("127.0.0.1", self.spielport),
                                                 timeout=K.NETZ["wartezeit"])
            except OSError:
                self._antworten(s, "503 Service Unavailable", "")
                return
            if not self._merken(spiel):
                return
            spiel.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            spiel.settimeout(None)
            s.sendall(self._zusage(schluessel))
            s.settimeout(None)
            schreiben = threading.Lock()
            threading.Thread(target=self._hinaus, args=(spiel, s, schreiben), daemon=True).start()
            self._herein(s, puffer, spiel, schreiben)
        except (OSError, ValueError):
            pass
        finally:
            for x in (s, spiel):
                self._weg(x)

    @staticmethod
    def _zusage(schluessel: str) -> bytes:
        gegen = base64.b64encode(hashlib.sha1(schluessel.encode("latin-1") + _MAGIE).digest())
        return (b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n"
                b"Connection: Upgrade\r\nSec-WebSocket-Accept: " + gegen + b"\r\n\r\n")

    @staticmethod
    def _antworten(s, status: str, text: str) -> None:
        s.sendall(("HTTP/1.1 %s\r\nContent-Type: text/plain\r\nContent-Length: %d\r\n"
                   "Connection: close\r\n\r\n%s" % (status, len(text), text)).encode("ascii"))

    def _weg(self, s) -> None:
        if s is None:
            return
        with self._sperre:
            self._offen.discard(s)
        for tun in (lambda: s.shutdown(socket.SHUT_RDWR), s.close):
            try:
                tun()
            except OSError:
                pass

    @staticmethod
    def rahmen(daten: bytes, art: int = 0x2) -> bytes:
        """Ein Rahmen vom Server: ohne Maske (RFC 6455, 5.1)."""
        n = len(daten)
        if n < 126:
            return struct.pack(">BB", 0x80 | art, n) + daten
        if n < 65536:
            return struct.pack(">BBH", 0x80 | art, 126, n) + daten
        return struct.pack(">BBQ", 0x80 | art, 127, n) + daten

    def _hinaus(self, spiel, s, schreiben) -> None:
        """Lobby -> Gast."""
        try:
            while True:
                daten = spiel.recv(65536)
                if not daten:
                    break
                with schreiben:
                    s.sendall(self.rahmen(daten))
            with schreiben:
                s.sendall(self.rahmen(struct.pack(">H", 1000), 0x8))
        except OSError:
            pass
        self._weg(s)
        self._weg(spiel)

    def _herein(self, s, puffer: bytes, spiel, schreiben) -> None:
        """Gast -> Lobby, bis einer auflegt."""
        def lesen(n):
            nonlocal puffer
            while len(puffer) < n:
                stueck = s.recv(max(4096, n - len(puffer)))
                if not stueck:
                    raise OSError("aufgelegt")
                puffer += stueck
            raus, puffer = puffer[:n], puffer[n:]
            return raus

        while True:
            b1, b2 = lesen(2)
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", lesen(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", lesen(8))[0]
            if n > K.NETZ["hoechstzeile"]:
                return                           # so viel schickt kein Gast auf einmal
            maske = lesen(4) if b2 & 0x80 else None
            daten = lesen(n) if n else b""
            if maske is not None:
                daten = _maskieren(daten, maske)
            art = b1 & 0x0F
            if art == 0x8:
                return
            if art == 0x9:
                with schreiben:
                    s.sendall(self.rahmen(daten, 0xA))
            elif art in (0x0, 0x1, 0x2) and daten:
                spiel.sendall(daten)

    def schliessen(self) -> None:
        with self._sperre:
            self._zu = True
            offen = list(self._offen)
        for s in offen:
            self._weg(s)
        try:
            self._lauscher.close()
        except OSError:
            pass


# ══════════════════════════════════════════════════════════════════
# Gastgeber: ein geliehener Tunnel
# ══════════════════════════════════════════════════════════════════

class FesterTunnel:
    """Dieselbe Schnittstelle wie online.Tunnel, nur ohne Wartezeit.

    `bereit` heisst hier wirklich: ein Gast kommt herein. Der Gastgeber hat es
    einmal selbst von draussen probiert (`/da/CODE`). Klappt es nicht in
    `start_frist` Sekunden, uebernimmt ein Quick Tunnel (`_ersatz`)."""

    def __init__(self, port: int) -> None:
        self.port = int(port)
        self.grund = ""                  # warum es der alte Weg wurde (zum Nachsehen)
        self._ersatz = None              # online.Tunnel, sobald ausgewichen wurde
        self._lader = None
        self._neustarts = 0
        self._leeren()
        self._starten()

    def _leeren(self) -> None:
        self._code = ""
        self._bereit = False
        self._tor = None
        self._p = None
        self._marke = ""
        self._halt = threading.Event()
        self._haengt = threading.Event()   # cloudflared ist mit Cloudflare verbunden
        self._post: queue.Queue = queue.Queue()
        self._verbunden: set = set()
        self._seit = time.monotonic()

    # ---- Was andere fragen ------------------------------------------------
    @property
    def code(self) -> str:
        return self._ersatz.code if self._ersatz is not None else self._code

    @property
    def bereit(self) -> bool:
        return self._ersatz.bereit if self._ersatz is not None else self._bereit

    @property
    def erreichbar(self) -> bool:
        return self._ersatz.erreichbar if self._ersatz is not None else self._bereit

    @property
    def fehler(self) -> str:
        return self._ersatz.fehler if self._ersatz is not None else ""

    @property
    def wartezeit(self) -> str:
        return self._ersatz.wartezeit if self._ersatz is not None else "0:00"

    @property
    def laeuft(self) -> bool:
        return self._ersatz.laeuft if self._ersatz is not None else \
            self._p is not None and self._p.laeuft

    @property
    def zustand(self) -> str:
        if self._ersatz is not None:
            return self._ersatz.zustand
        return "bereit" if self._bereit else "laedt" if self._lader is not None else "startet"

    def beschreibung(self) -> str:
        if self._ersatz is not None:
            return self._ersatz.beschreibung()
        if self._bereit:
            return online.anzeige(self._code)
        if self._lader is not None:
            return online.lade_text(self._lader)
        return "VERBINDET ..." if self._p is not None else "STARTET ..."

    # ---- Ablauf -----------------------------------------------------------
    def _starten(self) -> None:
        pfad, fehler = online.programm()
        if not pfad:
            if fehler == online.LADEN_NOETIG:
                self._lader = online.laden_starten()     # schritt() startet danach
                return
            self._ausweichen(fehler)                     # der alte Weg nennt den Grund
            return
        self._leeren()
        self._code = _mein_code[0] if _mein_code else neuer_code()
        try:
            self._tor = WsTor(self._code, self.port)
        except OSError as e:
            self._ausweichen(str(e))
            return
        threading.Thread(target=self._leben, name="fester tunnel", daemon=True,
                         args=(self._halt, self._haengt, self._post, self._tor)).start()

    @staticmethod
    def _leben(halt, haengt, post, tor: WsTor) -> None:
        """Im eigenen Faden: leihen, probieren, erneuern, zurueckgeben.
        Redet mit dem Spiel nur ueber `post`."""
        for versuch in range(8):
            try:
                leihe = anfragen("/api/oeffnen", {"code": tor.code, "port": tor.port})
                wer = {"nr": leihe["nr"], "schluessel": leihe["schluessel"]}
                break
            except (Absage, KeyError, TypeError) as e:
                if getattr(e, "status", 0) != 409 or versuch == 7 or halt.is_set():
                    post.put(("absage", str(e)))
                    return
            # Vergeben: meist noch von der eigenen Lobby von eben, deren Rueckgabe
            # unterwegs ist. Kommt der Code nicht frei, wird es ein neuer.
            if versuch < 3:
                halt.wait(0.4)
            else:
                tor.code = neuer_code()
                post.put(("code", tor.code))
        code = tor.code
        post.put(("leihe", str(leihe.get("marke", ""))))
        naechste = time.monotonic() + F["halten"]
        da = False
        while not halt.is_set():
            if not da and haengt.is_set():
                da = kommt_durch(code)
                if da:
                    post.put(("da", ""))
            if time.monotonic() >= naechste:
                naechste = time.monotonic() + F["halten"]
                try:
                    anfragen("/api/halten", wer)
                except Absage as e:
                    if e.status == 410:         # zu lange nichts gehoert (Ruhezustand): der Tunnel ist weg
                        post.put(("weg", ""))
                        return
            halt.wait(0.25 if not da else 1.0)
        try:
            anfragen("/api/schliessen", wer)
        except Absage:
            pass                                # laeuft sonst von selbst ab

    def _cloudflared(self) -> bool:
        pfad, _ = online.programm()
        try:
            # Der Schluessel geht ueber die Umgebung, nicht ueber die Zeile: die
            # koennte jedes Programm auf dem Rechner mitlesen.
            self._p = online.Prozess([pfad, "tunnel", "--no-autoupdate", "--protocol", "http2",
                                      "--metrics", "127.0.0.1:0", "run"],
                                     umgebung={"TUNNEL_TOKEN": self._marke})
        except OSError as e:
            self._ausweichen(str(e))
            return False
        self._verbunden.clear()
        return True

    def schritt(self) -> None:
        if self._ersatz is not None:
            self._ersatz.schritt()
            return
        if self._lader is not None:
            if self._lader.fertig:
                self._lader = None
                self._starten()
            elif self._lader.fehler:
                grund, self._lader = self._lader.fehler, None
                self._ausweichen(grund)
            return
        while True:
            try:
                was, wert = self._post.get_nowait()
            except queue.Empty:
                break
            if was == "absage":
                self._ausweichen(wert)
                return
            if was == "weg":
                self._beenden()
                self._starten()
                return
            if was == "leihe":
                self._marke = wert
                if not self._cloudflared():
                    return
            elif was == "code":
                self._code = wert
            elif was == "da":
                self._bereit = True
                self._neustarts = 0
                _mein_code[:] = [self._code]
        if self._p is not None:
            for zeile in self._p.neue_zeilen():
                # Ein fester Tunnel haelt mehrere Verbindungen; solange eine
                # steht, kommt man herein.
                treffer = online.VERBINDUNG_MUSTER.search(zeile)
                nr = treffer.group(1) if treffer else "0"
                if "Registered tunnel connection" in zeile:
                    self._verbunden.add(nr)
                    self._haengt.set()
                elif "Unregistered tunnel connection" in zeile or "Retrying connection" in zeile:
                    self._verbunden.discard(nr)
            if not self._p.laeuft:
                self._p.beenden()
                self._p = None
                self._neustarts += 1
                # Derselbe Tunnel, derselbe Code: nur das Programm neu.
                if self._neustarts > K.ONLINE["neustart_hoechstens"]:
                    self._ausweichen("CLOUDFLARED BLEIBT STEHEN")
                    return
                if not self._cloudflared():
                    return
        if not self._bereit and time.monotonic() - self._seit > F["start_frist"]:
            self._ausweichen("KOMMT NICHT ZUSTANDE")

    def _ausweichen(self, grund: str) -> None:
        self._beenden()
        self.grund = grund
        self._ersatz = online.Tunnel(self.port)

    def _beenden(self) -> None:
        self._halt.set()
        self._bereit = False
        if self._p is not None:
            self._p.beenden()
            self._p = None
        if self._tor is not None:
            self._tor.schliessen()
            self._tor = None

    def loslassen(self):
        """Die Lobby ist zu: den Tunnel zurueckgeben. Ein Quick Tunnel, auf den
        ausgewichen wurde, kommt zurueck - den hebt online.abstellen auf."""
        self._beenden()
        ersatz, self._ersatz = self._ersatz, None
        return ersatz

    def schliessen(self) -> None:
        self._beenden()
        if self._ersatz is not None:
            self._ersatz.schliessen()


# ══════════════════════════════════════════════════════════════════
# Gast
# ══════════════════════════════════════════════════════════════════

class FesterZugang:
    """Der Weg eines Gastes zu einem Code von uns, wie online.Zugang.

    Zuerst ohne cloudflared: das muss niemand laden, und es steht sofort.
    Kommt Python nicht durch - auf verwalteten Rechnern prueft manchmal nur
    Windows das Zertifikat richtig (windows_tls.py) -, nimmt er cloudflared."""

    def __init__(self, code: str) -> None:
        self.code = code
        self._reserve = False
        ziel = urllib.parse.urlsplit(F["adresse"])
        self._weg = WsZugang(code, ziel=(ziel.hostname, ziel.port or 443), tls=ziel.scheme == "https",
                             name=ziel.hostname, pfad="/" + code, geduld=F["geduld"], kennung=KENNUNG)

    @property
    def adresse(self) -> str:
        return self._weg.adresse

    @property
    def bereit(self) -> bool:
        return self._weg.bereit

    @property
    def fehler(self) -> str:
        return "" if self._andersherum else self._weg.fehler

    @property
    def genau(self) -> str:
        """Die letzte Absage im Wortlaut (werkzeug_vermittler.py)."""
        return getattr(self._weg, "genau", "") or self._weg.fehler

    @property
    def laedt(self) -> bool:
        return bool(getattr(self._weg, "laedt", False))

    @property
    def _andersherum(self) -> bool:
        """Liegt es am Weg und nicht an der Lobby?"""
        return bool(not self._reserve and self._weg.fehler and not self._weg.bereit
                    and "LOBBY" not in self._weg.fehler and geraet.prozesse_erlaubt()
                    and (online.programm()[0] or online.programm()[1] == online.LADEN_NOETIG))

    def schritt(self) -> None:
        if self._andersherum:
            self._weg.schliessen()
            self._reserve = True
            self._weg = online.CloudflaredZugang(self.code, F["adresse"] + "/" + self.code)
        self._weg.schritt()

    def schliessen(self) -> None:
        self._weg.schliessen()
