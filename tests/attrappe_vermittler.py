"""Eine Attrappe des Vermittlers fuer die Pruefungen (seit 0.34.261).

Beantwortet dieselben Fragen wie tools/vermittler/vermittler.mjs und fuehrt
Gaeste zum Gastgeber, nur ohne Cloudflare: der "Tunnel" ist eine Verbindung
zu 127.0.0.1. Ob das echte Programm genauso antwortet, prueft
werkzeug_vermittler.py beim Einrichten.
"""

from __future__ import annotations

import json
import re
import socket
import threading
import uuid

CODE = re.compile(r"[a-z]{2,12}(-[a-z]{2,12}){3}")


class Vermittler:
    def __init__(self, tunnel: int = 3) -> None:
        self.frei = list(range(1, tunnel + 1))
        self.leihen: dict = {}           # nr -> dict(code, port, schluessel)
        self.gerufen: list = []          # (Pfad, Antwort), zum Nachsehen
        self.stoerung = 0                # so viele naechste Beitritte mit 502 beantworten
        self.fremd = 0                   # ... mit einer 404-Seite, die nicht vom Vermittler ist
        self._sperre = threading.Lock()
        self._l = socket.socket()
        self._l.bind(("127.0.0.1", 0))
        self._l.listen(16)
        self.adresse = "http://127.0.0.1:%d" % self._l.getsockname()[1]
        threading.Thread(target=self._annehmen, daemon=True).start()

    def _annehmen(self) -> None:
        while True:
            try:
                s, _ = self._l.accept()
            except OSError:
                return
            threading.Thread(target=self._einer, args=(s,), daemon=True).start()

    def schliessen(self) -> None:
        self._l.close()

    # ---- Die Verleihung ---------------------------------------------------
    def _api(self, was: str, d: dict) -> tuple:
        with self._sperre:
            if was == "oeffnen":
                if not CODE.fullmatch(d["code"]) or not 1024 <= d["port"] <= 65535:
                    return 400, {}
                if any(l["code"] == d["code"] for l in self.leihen.values()):
                    return 409, {}
                if not self.frei:
                    return 503, {}
                nr = self.frei.pop(0)
                # Jede Leihe ein neuer Schluessel. Mit dem gleichen fuer denselben
                # Code loeschte die Rueckgabe der alten Leihe, wenn sie spaeter
                # ankam, die neue - ein Wettlauf zweier Faeden, mal so, mal so.
                self.leihen[nr] = dict(code=d["code"], port=d["port"], schluessel="s%d-%s" % (nr, uuid.uuid4().hex))
                return 200, {"nr": nr, "marke": "MARKE%d" % nr, "schluessel": self.leihen[nr]["schluessel"], "gilt": 150}
            meine = self.leihen.get(d.get("nr"), {}).get("schluessel") == d.get("schluessel")
            if was == "halten":
                return (200, {"gilt": 150}) if meine else (410, {})
            if was == "schliessen":
                if meine:
                    del self.leihen[d["nr"]]
                    self.frei.append(d["nr"])
                return 200, {}
        return 404, {}

    def _einer(self, s) -> None:
        try:
            p = b""
            while b"\r\n\r\n" not in p:
                stueck = s.recv(65536)
                if not stueck:
                    return
                p += stueck
            kopf, rest = p.split(b"\r\n\r\n", 1)
            methode, pfad, _ = kopf.split(b"\r\n")[0].decode().split(" ")
            teile = [t for t in pfad.split("/") if t]
            if teile[:1] == ["api"]:
                n = int((re.search(rb"(?i)content-length: *(\d+)", kopf) or [0, 0])[1])
                while len(rest) < n:
                    rest += s.recv(65536)
                status, daten = self._api(teile[1], json.loads(rest.decode()))
                self.gerufen.append((pfad, status))
                self._antworten(s, status, json.dumps(daten))
                return
            code = teile[-1] if teile else ""
            if teile[0] != "da" and self.fremd > 0:
                self.fremd -= 1
                s.sendall(b"HTTP/1.1 404 Not Found\r\nContent-Type: text/html\r\nContent-Length: 13\r\n"
                          b"Connection: close\r\n\r\n<html></html>")
                return
            with self._sperre:
                port = next((l["port"] for l in self.leihen.values() if l["code"] == code), 0)
                gestoert = port and teile[0] != "da" and self.stoerung > 0
                self.stoerung -= bool(gestoert)
            self.gerufen.append((pfad, 502 if gestoert else 200 if port else 404))
            if gestoert or not port:
                self._antworten(s, 502 if gestoert else 404, "")
                return
            ziel = socket.create_connection(("127.0.0.1", port))
            ziel.sendall(p)
            threading.Thread(target=self._reichen, args=(ziel, s), daemon=True).start()
            self._reichen(s, ziel)
        except (OSError, ValueError):
            pass
        finally:
            s.close()

    @staticmethod
    def _antworten(s, status: int, text: str) -> None:
        s.sendall(("HTTP/1.1 %d X\r\nContent-Type: application/json\r\nContent-Length: %d\r\nConnection: close\r\n\r\n%s" % (status, len(text), text)).encode())

    @staticmethod
    def _reichen(a, b) -> None:
        try:
            while True:
                daten = a.recv(65536)
                if not daten:
                    break
                b.sendall(daten)
        except OSError:
            pass
        for x in (a, b):
            try:
                x.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
