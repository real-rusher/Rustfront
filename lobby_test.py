"""DUSTFRONT - Test: Lobby-Beitritt ohne Wartezeit
==================================================

Doppelklicken (oder: py lobby_test.py). Braucht nur Python 3.8 oder neuer.

Das Skript legt in deinem Cloudflare-Konto kurz an: ein kleines Programm
(Worker) und einen Tunnel. Dann verbindet es Gastgeber und Gaeste darueber,
misst Beitritt, Ping und Last, und loescht beides wieder. Den Zugangsschluessel
tippst du nur hier ein: er wird nirgends gespeichert und steht nicht im Ergebnis.

Getestet werden zwei Wege:
  WEG 1  Dauerverbindungen ueber den Worker (ohne cloudflared)
  WEG 2  Tunnel hinter dem Worker (cloudflared ueber TCP, wie im Spiel)
"""
import base64, getpass, hashlib, json, os, platform, socket, ssl, statistics, struct, subprocess, sys
import tempfile, threading, time, traceback, urllib.error, urllib.request, webbrowser

API = os.environ.get("LOBBYTEST_API", "https://api.cloudflare.com/client/v4")
LOKAL = os.environ.get("LOBBYTEST_LOKAL", "")          # nur fuer die Probe ohne Cloudflare: host:port
NAME = "dustfront-lobbytest"
CF_VERSION = "2026.10.0"
CF_SUMME = {"cloudflared-windows-amd64.exe": "86aee4017b26625cee8484c113558f48effa4cd47f7aa05fcf425604e5d2b23c",
            "cloudflared-linux-amd64": "d33ff2d14475178d2012c2c56beba87389ac5ded27649519f198a7d3134a99db"}
GAESTE, SEKUNDEN = int(os.environ.get("LOBBYTEST_GAESTE", "29")), float(os.environ.get("LOBBYTEST_SEK", "40"))

WORKER = r"""
import { DurableObject } from "cloudflare:workers";
export default {
  async fetch(req, env) {
    const u = new URL(req.url), t = u.pathname.split("/");
    if (t[1] !== env.SCHLUESSEL) return new Response("nichts hier", { status: 404 });
    if (t[2] === "da") return new Response("da");
    if (t[2] === "tunnel") {
      if (!env.VPC) return new Response("kein Tunnel", { status: 404 });
      try { return await env.VPC.fetch(new Request("http://127.0.0.1:" + parseInt(t[3]) + "/", req)); }
      catch (e) { return new Response("Tunnel: " + e, { status: 502 }); }
    }
    return env.LOBBY.get(env.LOBBY.idFromName(t[2]), { locationHint: "weur" }).fetch(req);
  }
};
function stueck(nr, d) {
  const b = new Uint8Array(6 + d.byteLength), v = new DataView(b.buffer);
  v.setUint16(0, nr); v.setUint32(2, d.byteLength); b.set(d, 6); return b;
}
export class Lobby extends DurableObject {
  wirt() { return this.ctx.getWebSockets("wirt")[0]; }
  verteilen(d) {
    const v = new DataView(d.buffer, d.byteOffset, d.byteLength); let i = 0;
    while (i + 6 <= d.byteLength) {
      const nr = v.getUint16(i), n = v.getUint32(i + 2);
      if (i + 6 + n > d.byteLength) break;
      const g = this.ctx.getWebSockets("g" + nr)[0];
      if (g) g.send(d.slice(i + 6, i + 6 + n));
      i += 6 + n;
    }
    return i;
  }
  async fetch(req) {
    const u = new URL(req.url), nr = parseInt(u.searchParams.get("nr") || "0"), wirt = u.searchParams.get("rolle") === "wirt";
    if (req.method === "POST") {
      // Ein Strom statt vieler Nachrichten. Vorn: u32 Laenge der Fuellung, dann die Fuellung.
      const r = req.body.getReader(); let rest = new Uint8Array(0), weg = -1;
      for (;;) {
        const { done, value } = await r.read(); if (done) break;
        let d = value;
        if (rest.byteLength) { d = new Uint8Array(rest.byteLength + value.byteLength); d.set(rest); d.set(value, rest.byteLength); rest = new Uint8Array(0); }
        if (weg < 0) { if (d.byteLength < 4) { rest = d; continue; } weg = new DataView(d.buffer, d.byteOffset).getUint32(0); d = d.subarray(4); }
        if (weg > 0) { const k = Math.min(weg, d.byteLength); weg -= k; d = d.subarray(k); }
        if (!d.byteLength) continue;
        if (wirt) { const k = this.verteilen(d); rest = d.slice(k); }
        else { const w = this.wirt(); if (w) w.send(stueck(nr, d)); }
      }
      return new Response("ok");
    }
    const [a, b] = Object.values(new WebSocketPair());
    this.ctx.acceptWebSocket(b, wirt ? ["wirt"] : ["gast", "g" + nr]);
    b.serializeAttachment(wirt ? 0 : nr);
    return new Response(null, { status: 101, webSocket: a });
  }
  webSocketMessage(ws, roh) {
    const nr = ws.deserializeAttachment(), d = new Uint8Array(roh);
    if (nr) { const w = this.wirt(); if (w) w.send(stueck(nr, d)); } else this.verteilen(d);
  }
  webSocketClose(ws) { try { ws.close(1000); } catch {} }
}
"""

BERICHT = []
KURZ = []                 # die Zeilen fuer das Foto am Ende
LINK = ("https://dash.cloudflare.com/profile/api-tokens?permissionGroupKeys=%5B%7B%22key%22%3A%22workers_scripts%22%2C%22type%22%3A%22edit%22%7D"
        "%2C%7B%22key%22%3A%22argotunnel%22%2C%22type%22%3A%22edit%22%7D%2C%7B%22key%22%3A%22account_settings%22%2C%22type%22%3A%22read%22%7D%5D"
        "&accountId=*&zoneId=all&name=Dustfront%20Test")


def sagen(text=""):
    print(text, flush=True)
    BERICHT.append(str(text))


# ---- Netz ------------------------------------------------------------------
_adressen = {}


def adresse_holen(host):
    """Adresse des Workers per HTTPS erfragen, am System vorbei: das merkt sich ein Nein."""
    if LOKAL:
        h, p = LOKAL.split(":")
        return h, int(p)
    if host not in _adressen:
        a = urllib.request.Request("https://cloudflare-dns.com/dns-query?name=%s&type=A" % host,
                                   headers={"Accept": "application/dns-json", "User-Agent": "dustfront"})
        with urllib.request.urlopen(a, timeout=8) as r:
            d = json.loads(r.read().decode())
        ips = [x["data"] for x in d.get("Answer", []) if x.get("type") == 1]
        if not ips:
            raise OSError("Name steht noch nicht im Internet")
        _adressen[host] = ips[0]
    return _adressen[host], 443


def leitung(host):
    s = socket.create_connection(adresse_holen(host), timeout=15)
    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    if not LOKAL:
        s = ssl.create_default_context().wrap_socket(s, server_hostname=host)
    return s


class WS:
    """Ein WebSocket als Client. `bei` wird je Nachricht im eigenen Faden gerufen."""

    def __init__(self, host, pfad, bei=None):
        t = time.perf_counter()
        self.s, self.puffer, self.sperre, self.offen = leitung(host), b"", threading.Lock(), True
        k = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall(("GET %s HTTP/1.1\r\nHost: %s\r\nConnection: Upgrade\r\nUpgrade: websocket\r\n"
                        "Sec-WebSocket-Version: 13\r\nSec-WebSocket-Key: %s\r\nUser-Agent: dustfront\r\n\r\n" % (pfad, host, k)).encode())
        while b"\r\n\r\n" not in self.puffer:
            d = self.s.recv(4096)
            if not d:
                raise OSError("aufgelegt beim Verbinden")
            self.puffer += d
        kopf, self.puffer = self.puffer.split(b"\r\n\r\n", 1)
        if b" 101 " not in kopf.split(b"\r\n")[0] + b" ":
            raise OSError("%s %s" % (kopf.split(b"\r\n")[0].decode("latin-1"), self.puffer[:160].decode("latin-1")))
        self.dauer = (time.perf_counter() - t) * 1000
        self.s.settimeout(None)
        self.bei = bei
        threading.Thread(target=self._lesen, daemon=True).start()

    def senden(self, d, art=2):
        n, m = len(d), os.urandom(4)
        k = bytes([0x80 | art]) + (bytes([0x80 | n]) if n < 126 else struct.pack(">BH", 0xFE, n) if n < 65536 else struct.pack(">BQ", 0xFF, n)) + m
        lang = (m * (n // 4 + 1))[:n]
        with self.sperre:
            self.s.sendall(k + (int.from_bytes(d, "big") ^ int.from_bytes(lang, "big")).to_bytes(n, "big"))

    def _n(self, n):
        while len(self.puffer) < n:
            d = self.s.recv(65536)
            if not d:
                raise OSError("zu")
            self.puffer += d
        r, self.puffer = self.puffer[:n], self.puffer[n:]
        return r

    def _lesen(self):
        try:
            while True:
                a, n = self._n(2)
                n &= 0x7F
                n = struct.unpack(">H", self._n(2))[0] if n == 126 else struct.unpack(">Q", self._n(8))[0] if n == 127 else n
                d = self._n(n)
                if a & 15 == 8:
                    break
                if a & 15 == 9:
                    self.senden(d, 10)
                elif a & 15 < 3 and self.bei:
                    self.bei(d)
        except (OSError, ValueError):
            pass
        self.offen = False

    def zu(self):
        try:
            self.s.close()
        except OSError:
            pass


class Strom:
    """Ein POST, der offen bleibt: jedes Stueck geht sofort hinaus."""

    def __init__(self, host, pfad, fuellung):
        self.s, self.sperre, self.offen = leitung(host), threading.Lock(), True
        self.s.sendall(("POST %s HTTP/1.1\r\nHost: %s\r\nContent-Type: application/octet-stream\r\nUser-Agent: dustfront\r\n"
                        "Transfer-Encoding: chunked\r\n\r\n" % (pfad, host)).encode())
        self.s.settimeout(None)
        self.senden(struct.pack(">I", fuellung) + os.urandom(fuellung))

    def senden(self, d):
        with self.sperre:
            self.s.sendall(b"%x\r\n" % len(d) + d + b"\r\n")

    def zu(self):
        """Abschliessen und die erste Zeile der Antwort merken: lehnt Cloudflare ab, steht dort warum."""
        self.antwort = "keine"
        try:
            self.s.sendall(b"0\r\n\r\n")
        except OSError:
            pass
        try:
            self.s.settimeout(3)
            self.antwort = self.s.recv(4096).split(b"\r\n")[0].decode("latin-1")[:60] or "aufgelegt"
        except OSError as f:
            self.antwort = str(f)[:60]
        try:
            self.s.close()
        except OSError:
            pass


def rahmen(nr, d):
    return struct.pack(">HI", nr, len(d)) + d


# ---- Messen ----------------------------------------------------------------
def auswerten(z, soll):
    if not z:
        return "keine Antwort (0 von %d)" % soll
    z = sorted(z)
    return "Ping Mitte %.0f ms, 95 %% unter %.0f ms, laengster %.0f ms, angekommen %d von %d" % (
        statistics.median(z), z[int(len(z) * .95) - 1], z[-1], len(z), soll)


class Empfang:
    def __init__(self):
        self.z, self.rest, self.bytes = [], b"", 0

    def __call__(self, d):
        self.bytes += len(d)
        self.rest += d
        *zeilen, self.rest = self.rest.split(b"\n")
        for l in zeilen:
            if l.startswith(b"P "):
                self.z.append((time.perf_counter() - float(l.split()[1])) * 1000)


def lobby(host, schl, gast_art, wirt_art, gaeste=1, sek=4.0, fuellung=0, last=False):
    """Gastgeber und Gaeste ueber den Worker. Der Gastgeber gibt jede Eingabe zurueck -
    mit `last` in Weltmeldungen, so gross wie im Spiel mit 30 Spielern."""
    raum = "/%s/raum-%s" % (schl, os.urandom(4).hex())
    post, reste, sperre, enden = {}, {}, threading.Lock(), []

    def wirt_bekommt(d):
        i = 0
        while i + 6 <= len(d):
            nr, n = struct.unpack(">HI", d[i:i + 6])
            t = reste.get(nr, b"") + d[i + 6:i + 6 + n]
            *zeilen, reste[nr] = t.split(b"\n")
            with sperre:
                post.setdefault(nr, []).extend(zeilen)
            i += 6 + n
            if not last:
                verteilen()

    def verteilen():
        with sperre:
            jetzt, neu = dict(post), post.clear()
        if last:
            b = b"".join(rahmen(nr, b"".join(l + b"\n" for l in jetzt.get(nr, [])) + b"W" + WELT + b"\n") for nr in range(1, gaeste + 1))
        else:
            b = b"".join(rahmen(nr, b"".join(l + b"\n" for l in zs)) for nr, zs in jetzt.items())
        if b:
            raus.senden(b)

    WELT = base64.b64encode(os.urandom(560))            # rund 750 Bytes: gepackt gemessen am 30.12.2026
    wirt = WS(host, raum + "?rolle=wirt", wirt_bekommt)
    enden.append(wirt)
    raus = wirt
    if wirt_art == "strom":
        raus = Strom(host, raum + "?rolle=wirt", fuellung)
        enden.append(raus)
    gs, dauer = [], []
    for nr in range(1, gaeste + 1):
        e = Empfang()
        g = WS(host, raum + "?rolle=gast&nr=%d" % nr, e)
        dauer.append(g.dauer)
        h = g if gast_art == "ws" else Strom(host, raum + "?rolle=gast&nr=%d" % nr, fuellung)
        gs.append((h, e))
        enden += [g, h]
    n, fehler = int(sek * 30), ""
    t0 = time.perf_counter()
    try:
        for i in range(n):
            for h, _ in gs:
                h.senden(b"P %.6f %s\n" % (time.perf_counter(), b"x" * 90))
            if last:
                verteilen()
            rest = t0 + (i + 1) / 30. - time.perf_counter()
            if rest > 0:
                time.sleep(rest)
    except OSError as f:
        fehler = "  ABGEBROCHEN nach %.0f s: %s" % (time.perf_counter() - t0, f)
    ist = time.perf_counter() - t0
    time.sleep(2.0)
    if last:
        try:
            verteilen()
        except OSError:
            pass
        time.sleep(1.0)
    alle = [z for _, e in gs for z in e.z]
    spaet = [z for z in alle if z > 1500]
    for x in reversed(enden):                    # zuerst die Gaeste, zuletzt der Gastgeber
        x.zu()
    text = auswerten(alle, n * gaeste) + fehler
    if not alle:
        text += ", Antwort auf den Strom: " + ", ".join(sorted({x.antwort for x in enden if isinstance(x, Strom)}))
    if last:
        text += ", %.1f Mbit/s an die Gaeste, Dauer %.0f s" % (sum(e.bytes for _, e in gs) * 8 / 1e6 / max(ist, 1), ist)
    gut = len(alle) > .9 * n * gaeste and len(spaet) < .1 * len(alle)
    return gut, text, statistics.median(dauer)


# ---- WEG 2: eine kleine Lobby auf diesem Rechner, dahinter cloudflared ------------
def ws_wirt(welt):
    l = socket.socket()
    l.bind(("127.0.0.1", 0))
    l.listen(64)

    def einer(s):
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        p = b""
        while b"\r\n\r\n" not in p:
            d = s.recv(4096)
            if not d:
                return
            p += d
        kopf, p = p.split(b"\r\n\r\n", 1)
        k = [z.split(b":", 1)[1].strip() for z in kopf.split(b"\r\n") if z.lower().startswith(b"sec-websocket-key:")]
        if not k:
            s.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nda")
            s.close()
            return
        a = base64.b64encode(hashlib.sha1(k[0] + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest())
        s.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: " + a + b"\r\n\r\n")
        w = WS.__new__(WS)
        w.s, w.puffer, w.sperre, w.offen = s, p, threading.Lock(), True
        try:
            while True:
                x, n = w._n(2)
                maske = n & 0x80
                n &= 0x7F
                n = struct.unpack(">H", w._n(2))[0] if n == 126 else struct.unpack(">Q", w._n(8))[0] if n == 127 else n
                m = w._n(4) if maske else b"\0\0\0\0"
                d = w._n(n)
                if x & 15 == 8:
                    return
                if x & 15 < 3:
                    lang = (m * (n // 4 + 1))[:n]
                    d = (int.from_bytes(d, "big") ^ int.from_bytes(lang, "big")).to_bytes(n, "big") + welt[0]
                    s.sendall((bytes([0x82, n2]) if (n2 := len(d)) < 126 else struct.pack(">BBH", 0x82, 126, n2)) + d)
        except (OSError, ValueError):
            pass
        finally:
            s.close()

    def an():
        while True:
            try:
                s, _ = l.accept()
            except OSError:
                return
            threading.Thread(target=einer, args=(s,), daemon=True).start()
    threading.Thread(target=an, daemon=True).start()
    return l.getsockname()[1]


def durch_tunnel(host, pfad, gaeste, sek):
    gs, dauer = [], []
    for _ in range(gaeste):
        e = Empfang()
        g = WS(host, pfad, e)
        gs.append((g, e))
        dauer.append(g.dauer)
    n, fehler, t0 = int(sek * 30), "", time.perf_counter()
    try:
        for i in range(n):
            for g, _ in gs:
                g.senden(b"P %.6f %s\n" % (time.perf_counter(), b"x" * 90))
            rest = t0 + (i + 1) / 30. - time.perf_counter()
            if rest > 0:
                time.sleep(rest)
    except OSError as f:
        fehler = "  ABGEBROCHEN nach %.0f s: %s" % (time.perf_counter() - t0, f)
    ist = time.perf_counter() - t0
    time.sleep(2.0)
    alle = [z for _, e in gs for z in e.z]
    for g, _ in gs:
        g.zu()
    text = auswerten(alle, n * gaeste) + fehler
    if gaeste > 1:
        text += ", %.1f Mbit/s an die Gaeste, Dauer %.0f s" % (sum(e.bytes for _, e in gs) * 8 / 1e6 / max(ist, 1), ist)
    return len(alle) > .9 * n * gaeste, text, statistics.median(dauer)


def cloudflared():
    if os.environ.get("LOBBYTEST_CLOUDFLARED"):
        return os.environ["LOBBYTEST_CLOUDFLARED"]
    datei = "cloudflared-windows-amd64.exe" if os.name == "nt" else "cloudflared-linux-amd64" if sys.platform.startswith("linux") else ""
    if not datei:
        raise OSError("auf diesem System nicht vorbereitet")
    ziel = os.path.join(tempfile.gettempdir(), "lobbytest-" + datei)
    if not os.path.isfile(ziel) or hashlib.sha256(open(ziel, "rb").read()).hexdigest() != CF_SUMME[datei]:
        sagen("   cloudflared wird geladen (vom offiziellen Release, einmalig) ...")
        with urllib.request.urlopen("https://github.com/cloudflare/cloudflared/releases/download/%s/%s" % (CF_VERSION, datei), timeout=60) as r:
            roh = r.read()
        if hashlib.sha256(roh).hexdigest() != CF_SUMME[datei]:
            raise OSError("Pruefsumme von cloudflared falsch")
        with open(ziel, "wb") as f:
            f.write(roh)
        os.chmod(ziel, 0o755)
    return ziel


# ---- Cloudflare -------------------------------------------------------------
class ApiFehler(Exception):
    def __init__(self, status, fehler):
        self.status, self.codes = status, [f.get("code") for f in fehler]
        super().__init__("%s %s" % (status, "; ".join("%s %s" % (f.get("code"), f.get("message")) for f in fehler))[:300])


def api(schluessel, methode, pfad, daten=None, art="application/json"):
    if daten is not None and not isinstance(daten, bytes):
        daten = json.dumps(daten).encode()
    a = urllib.request.Request(API + pfad, data=daten, method=methode,
                               headers={"Authorization": "Bearer " + schluessel, "Content-Type": art, "User-Agent": "dustfront"})
    try:
        with urllib.request.urlopen(a, timeout=40) as r:
            return json.loads(r.read().decode() or "{}").get("result")
    except urllib.error.HTTPError as f:
        try:
            d = json.loads(f.read().decode()).get("errors") or []
        except ValueError:
            d = []
        raise ApiFehler(f.code, d or [{"code": "", "message": "ohne Angabe"}])


def hochladen(schluessel, konto, geheim, tunnel):
    b = [{"type": "durable_object_namespace", "name": "LOBBY", "class_name": "Lobby"},
         {"type": "plain_text", "name": "SCHLUESSEL", "text": geheim}]
    if tunnel:
        b.append({"type": "vpc_network", "name": "VPC", "tunnel_id": tunnel})
    meta = {"main_module": "worker.mjs", "compatibility_date": "2026-06-01", "bindings": b,
            "migrations": {"new_tag": "v1", "steps": [{"new_sqlite_classes": ["Lobby"]}]}}
    g = "----dustfront" + os.urandom(8).hex()
    teile = "".join("--%s\r\nContent-Disposition: form-data; name=\"%s\"%s\r\nContent-Type: %s\r\n\r\n%s\r\n" % (g, n, f, t, i) for n, f, t, i in (
        ("metadata", "", "application/json", json.dumps(meta)),
        ("worker.mjs", "; filename=\"worker.mjs\"", "application/javascript+module", WORKER))) + "--%s--\r\n" % g
    api(schluessel, "PUT", "/accounts/%s/workers/scripts/%s" % (konto, NAME), teile.encode(), "multipart/form-data; boundary=" + g)


def warten_bis_da(host, geheim, frist=900):
    t0, letzte = time.time(), ""
    while time.time() - t0 < frist:
        try:
            s = leitung(host)
            s.sendall(("GET /%s/da HTTP/1.1\r\nHost: %s\r\nConnection: close\r\nUser-Agent: dustfront\r\n\r\n" % (geheim, host)).encode())
            d = b""
            while True:
                x = s.recv(4096)
                if not x:
                    break
                d += x
            if d.split(b"\r\n")[0].split(b" ")[1:2] == [b"200"]:
                return time.time() - t0
            letzte = d.split(b"\r\n")[0].decode("latin-1")
        except (OSError, ValueError) as f:
            letzte = str(f)
        print("   ... noch nicht erreichbar (%d s): %s" % (time.time() - t0, letzte[:70]), flush=True)
        time.sleep(5)
    raise OSError("Adresse kam nicht: " + letzte)


def weg1(host, geheim):
    sagen()
    sagen("WEG 1: Dauerverbindungen ueber den Worker")
    gut, t, d = lobby(host, geheim, "ws", "ws")
    sagen("   Vergleich, einzelne Nachrichten: %s" % t)
    sagen("   Beitritt dauert %.0f ms" % d)
    beste = None
    for f in (0, 1024, 131072, 1048576):
        gut, t, _ = lobby(host, geheim, "strom", "ws", fuellung=f)
        sagen("   Gast als Strom, Fuellung %7d: %s" % (f, t))
        if gut:
            beste = f
            break
    if beste is None:
        sagen("   ERGEBNIS WEG 1: geht nicht, Cloudflare haelt den Strom zurueck")
        KURZ.append("WEG 1: GEHT NICHT (Strom wird zurueckgehalten)")
        return
    gut2, t, _ = lobby(host, geheim, "strom", "strom", fuellung=beste)
    sagen("   Beide als Strom: %s" % t)
    sagen("   Last: %d Gaeste, %d Sekunden ..." % (GAESTE, SEKUNDEN))
    gut3, t, d = lobby(host, geheim, "strom", "ws", GAESTE, SEKUNDEN, beste, True)
    sagen("   Last, Gaeste als Strom: %s" % t)
    sagen("   (unter Last sind bis zu 33 ms im Ping der Takt des Gastgebers)")
    sagen("   ERGEBNIS WEG 1: %s" % ("geht" if gut3 else "geht einzeln, aber nicht unter Last"))
    KURZ.append("WEG 1: %s, %d Gaeste" % ("GEHT" if gut3 else "NUR EINZELN", GAESTE))
    KURZ.append("       " + t.split(", laengster")[0])


def weg2(host, geheim, tunnel, marke):
    sagen()
    sagen("WEG 2: Tunnel hinter dem Worker")
    welt = [b""]
    port = ws_wirt(welt)
    zeilen, p = [], None
    try:
        if marke:
            kw = {"creationflags": 0x08000000} if os.name == "nt" else {}
            p = subprocess.Popen([cloudflared(), "tunnel", "--no-autoupdate", "--protocol", "http2", "--metrics", "127.0.0.1:0", "run"],
                                 env=dict(os.environ, TUNNEL_TOKEN=marke), stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw)
            threading.Thread(target=lambda: [zeilen.append(z.decode("utf-8", "replace").strip()) for z in p.stdout], daemon=True).start()
            t0 = time.time()
            while time.time() - t0 < 40 and not any("Registered tunnel connection" in z for z in zeilen):
                time.sleep(.2)
            steht = any("Registered tunnel connection" in z for z in zeilen)
            sagen("   cloudflared (http2, TCP): %s nach %.1f s" % ("verbunden" if steht else "NICHT verbunden", time.time() - t0))
            if not steht:
                KURZ.append("WEG 2: GEHT NICHT (cloudflared nicht verbunden)")
                sagen("   " + " | ".join(z[:160] for z in zeilen if " ERR " in z)[:500])
                return
        pfad, t0, grund = "/%s/tunnel/%d" % (geheim, port), time.time(), ""
        while time.time() - t0 < 45:
            nach = time.time() - t0
            try:
                gut, t, d = durch_tunnel(host, pfad, 1, 4)
                break
            except OSError as f:
                grund = str(f)
                time.sleep(3)
        else:
            sagen("   ERGEBNIS WEG 2: geht nicht: %s" % grund[:300])
            KURZ.append("WEG 2: GEHT NICHT: %s" % grund[:200])
            sagen("   " + " | ".join(z[:160] for z in zeilen if " ERR " in z)[-400:])
            return
        sagen("   Ein Gast (nach %.0f s): %s" % (nach, t))
        sagen("   Beitritt dauert %.0f ms" % d)
        welt[0] = b"W" + base64.b64encode(os.urandom(560)) + b"\n"
        sagen("   Last: %d Gaeste, %d Sekunden ..." % (GAESTE, SEKUNDEN))
        gut, t, d = durch_tunnel(host, pfad, GAESTE, SEKUNDEN)
        sagen("   Last: %s" % t)
        sagen("   ERGEBNIS WEG 2: %s" % ("geht" if gut else "geht einzeln, aber nicht unter Last"))
        KURZ.append("WEG 2: %s, %d Gaeste" % ("GEHT" if gut else "NUR EINZELN", GAESTE))
        KURZ.append("       " + t.split(", laengster")[0])
    finally:
        if p is not None:
            p.kill()
            p.wait()


def sicher(was, *a):
    try:
        was(*a)
    except Exception as f:                       # noqa: BLE001  ein Weg darf den anderen nicht mitreissen
        sagen("   FEHLER: %s: %s" % (type(f).__name__, str(f)[:300]))
        KURZ.append("FEHLER in %s: %s" % (was.__name__, str(f)[:200]))
        BERICHT.append(traceback.format_exc()[-900:])


def fuehren():
    print("""
============================================================
 SCHRITT 1 von 3: Zugangsschluessel holen
============================================================
 Gleich oeffnet sich eine Seite von Cloudflare im Browser.
 Melde dich dort an, falls gefragt (wie vorhin, mit Google).
 Die Seite ist schon halb ausgefuellt. Dieses Fenster
 bleibt offen, du kommst danach hierher zurueck.
""")
    input(" Enter druecken, dann geht die Seite auf ... ")
    try:
        webbrowser.open(LINK)
    except webbrowser.Error:
        print(" Der Browser ging nicht auf. Adresse:\n" + LINK)
    print("""
============================================================
 SCHRITT 2 von 3: Auf der Seite von Cloudflare
============================================================
 a) Unter "Permissions" (Berechtigungen) stehen drei Zeilen.
 b) Darunter auf "+ Add more" (Weitere hinzufuegen) klicken.
    In die neue Zeile, von links nach rechts:
        Account  |  Connectivity Directory  |  Admin
    Findest du das nicht: Zeile wieder loeschen, weiter mit c.
 c) Ganz unten "Continue to summary"
    (Weiter zur Zusammenfassung)
 d) "Create Token" (Token erstellen)
 e) Neben dem langen Schluessel auf "Copy" (Kopieren)

============================================================
 SCHRITT 3 von 3: Hier einfuegen
============================================================
 Klick in dieses Fenster, einmal Rechtsklick (oder Strg+V),
 dann Enter. Man sieht dabei nichts. Das ist Absicht.
""")


def main():
    sagen("DUSTFRONT Lobby-Test, %s, Python %s, %s" % (time.strftime("%d.%m.%Y %H:%M"), platform.python_version(), platform.system()))
    if LOKAL and "LOBBYTEST_API" not in os.environ:
        weg1("lokal", "probe")
        weg2("lokal", "probe", "", "")
        return
    if "LOBBYTEST_SCHLUESSEL" not in os.environ:
        fuehren()
    schl = os.environ.get("LOBBYTEST_SCHLUESSEL", "")
    konten = None
    for versuch in range(5):
        schl = schl or getpass.getpass(" Schluessel: ").strip()
        if len(schl) < 20:
            print(" Da kam nichts Brauchbares an (%d Zeichen). Noch einmal kopieren und einfuegen." % len(schl))
        else:
            print(" Angekommen, %d Zeichen. Pruefe ..." % len(schl))
            try:
                konten = api(schl, "GET", "/accounts?per_page=50")
                break
            except ApiFehler as f:
                if f.status not in (400, 401, 403) or versuch == 4:
                    raise
                print(" Cloudflare nimmt ihn nicht an (%s). Noch einmal kopieren und einfuegen." % f)
        schl = ""
    if not konten:
        sagen("Der Schluessel sieht kein Konto. Fehlt das Recht Account Settings: Read?")
        return
    konto = konten[0]["id"]
    sagen("Konto gefunden, Schluessel gilt.")
    tunnel = marke = ""
    angelegt = False
    try:
        try:
            sub = (api(schl, "GET", "/accounts/%s/workers/subdomain" % konto) or {}).get("subdomain")
        except ApiFehler as f:
            if f.status in (401, 403):
                raise
            sub = None
        if not sub:
            sub = api(schl, "PUT", "/accounts/%s/workers/subdomain" % konto, {"subdomain": "dustfront-" + os.urandom(3).hex()})["subdomain"]
            sagen("Gratis-Adresse angelegt: *.%s.workers.dev" % sub)
        host, geheim = "%s.%s.workers.dev" % (NAME, sub), os.environ.get("LOBBYTEST_GEHEIM") or os.urandom(9).hex()
        try:                                     # Rest eines abgebrochenen Tests
            api(schl, "DELETE", "/accounts/%s/workers/scripts/%s?force=true" % (konto, NAME))
        except ApiFehler:
            pass
        try:
            r = api(schl, "POST", "/accounts/%s/cfd_tunnel" % konto, {"name": NAME + "-" + os.urandom(3).hex(), "config_src": "cloudflare"})
            tunnel, marke = r["id"], r.get("token") or ""
            if not marke:
                marke = api(schl, "GET", "/accounts/%s/cfd_tunnel/%s/token" % (konto, tunnel))
        except ApiFehler as f:
            sagen("Tunnel fuer WEG 2 ging nicht: %s" % f)
        grund2 = ""
        try:
            hochladen(schl, konto, geheim, tunnel)
        except ApiFehler as f:
            if not tunnel:
                raise
            grund2 = str(f)
            hochladen(schl, konto, geheim, "")
        angelegt = True
        api(schl, "POST", "/accounts/%s/workers/scripts/%s/subdomain" % (konto, NAME), {"enabled": True, "previews_enabled": False})
        sagen("Worker hochgeladen. Warte, bis die Adresse geht (beim ersten Mal ein paar Minuten) ...")
        sagen("Adresse geht nach %.0f s" % warten_bis_da(host, geheim))
        sicher(weg1, host, geheim)
        if tunnel and not grund2:
            sicher(weg2, host, geheim, tunnel, marke)
        else:
            sagen()
            sagen("WEG 2: nicht getestet. %s" % (grund2 or "Kein Tunnel."))
            KURZ.append("WEG 2: NICHT GETESTET: %s" % (grund2 or "kein Tunnel")[:200])
    finally:
        sagen()
        for ist, methode, pfad, was in ((angelegt, "DELETE", "/accounts/%s/workers/scripts/%s?force=true" % (konto, NAME), "Worker"),
                                        (tunnel, "DELETE", "/accounts/%s/cfd_tunnel/%s?cascade=true" % (konto, tunnel), "Tunnel")):
            if ist:
                try:
                    api(schl, methode, pfad)
                    sagen("%s wieder geloescht." % was)
                except Exception as f:           # noqa: BLE001
                    sagen("%s liess sich nicht loeschen (%s). Bitte im Dashboard loeschen: %s" % (was, f, NAME))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sagen("Abgebrochen.")
    except Exception as f:                       # noqa: BLE001
        sagen("FEHLER: %s: %s" % (type(f).__name__, str(f)[:300]))
        KURZ.append("FEHLER: %s" % str(f)[:200])
        BERICHT.append(traceback.format_exc()[-900:])
    print("\n============================================================")
    print(" FERTIG. Mach mit dem Handy ein Foto von diesem Fenster")
    print(" und schick es in den Chat.")
    print("============================================================")
    for z in KURZ or ["nichts gemessen"]:
        print(" " + z)
    print("============================================================")
    ziel = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lobby_test_ergebnis.txt")
    try:
        with open(ziel, "w", encoding="utf-8") as aus:
            aus.write("\n".join(BERICHT) + "\n")
        print(" Alles Genaue steht in: %s" % ziel)
    except OSError:
        pass
    if os.name == "nt":
        input(" Enter schliesst das Fenster.")
