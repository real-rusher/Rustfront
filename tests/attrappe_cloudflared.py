#!/usr/bin/env python3
"""Eine Attrappe von cloudflared fuer die Pruefungen (seit 0.34.13).

Benimmt sich nach aussen wie das echte Programm - dieselben Aufrufe,
dieselben Zeilen in der Ausgabe -, geht aber nicht ueber Cloudflare,
sondern bleibt auf dem Rechner:

    tunnel --url tcp://127.0.0.1:PORT
        gibt einen Code aus und meldet "Registered tunnel connection".
        Welcher Port zum Code gehoert, legt sie als Datei im Ordner
        $ATTRAPPE_ORDNER ab.
    access tcp --hostname CODE.trycloudflare.com --url 127.0.0.1:P
        lauscht auf P und reicht jede Verbindung an den Port zum Code
        weiter. Gibt es den Code nicht, schreibt sie die Fehlerzeile, die
        das echte Programm dann schreibt, und legt auf.

    tunnel run   (seit 0.34.261, fester Tunnel: Schluessel in $TUNNEL_TOKEN)
        meldet zwei Verbindungen. Wohin es geht, weiss hier der Vermittler
        (tests/attrappe_vermittler.py) selbst.
    access tcp --hostname http://127.0.0.1:V/CODE --url 127.0.0.1:P
        dasselbe wie oben, aber ueber den Vermittler.

Damit laeuft in den Pruefungen der ganze Weg - Lobby, Code, Eingabe,
Beitritt -, nur Cloudflare selbst nicht.
"""

import os
import socket
import sys
import threading
import time

ORDNER = os.environ.get("ATTRAPPE_ORDNER", ".")
ENDUNG = ".trycloudflare.com"


def log(stufe, text):
    print("2026-01-01T00:00:00Z %s %s" % (stufe, text), flush=True)


def wert(name):
    args = sys.argv[1:]
    return args[args.index(name) + 1] if name in args else ""


def weiterreichen(a, b):
    try:
        while True:
            daten = a.recv(65536)
            if not daten:
                break
            b.sendall(daten)
    except OSError:
        pass
    for s in (a, b):
        try:
            s.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass


def fester_tunnel():
    if not os.environ.get("TUNNEL_TOKEN"):
        log("ERR", "Provided Tunnel token is not valid.")
        sys.exit(1)
    time.sleep(0.1)
    if os.environ.get("ATTRAPPE_KEIN_EDGE"):
        log("ERR", "edge discovery: error looking up Cloudflare edge IPs: the DNS query failed")
    else:
        for i in (0, 1):
            log("INF", "Registered tunnel connection connIndex=%d location=test protocol=http2" % i)
        log("WRN", "Unregistered tunnel connection connIndex=1")
    while True:
        time.sleep(1.0)


def tunnel():
    port = int(wert("--url").rsplit(":", 1)[1])
    # Englisch wie bei Cloudflare (dort z. B. "thermal-underlying-providers-toe").
    code = "sample-tunnel-for-%d" % port
    log("INF", "Requesting new quick Tunnel on trycloudflare.com...")
    time.sleep(0.2)
    log("INF", "|  https://%s%s   |" % (code, ENDUNG))
    with open(os.path.join(ORDNER, code), "w") as f:
        f.write(str(port))
    if os.environ.get("ATTRAPPE_KEIN_EDGE"):
        log("ERR", "edge discovery: error looking up Cloudflare edge IPs: "
                   "the DNS query failed")
    else:
        log("INF", "Registered tunnel connection connIndex=0 location=test protocol=http2")
    while True:
        time.sleep(1.0)


def zum_vermittler(adresse, verbindung):
    """Ein Gast mit cloudflared statt mit wszugang.py: derselbe WebSocket."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from urllib.parse import urlsplit
    from dustfront import wszugang
    u = urlsplit(adresse)
    try:
        ws = wszugang.WebSocket.verbinden(u.hostname, u.port, False, pfad=u.path)
    except wszugang.HandschlagFehler:
        log("ERR", 'failed to connect to origin error="websocket: bad handshake" originURL=' + adresse)
        verbindung.close()
        return

    def her():
        while True:
            daten = ws.empfangen()
            if daten is None:
                verbindung.close()
                return
            verbindung.sendall(daten)
    threading.Thread(target=her, daemon=True).start()
    try:
        while True:
            daten = verbindung.recv(65536)
            if not daten:
                break
            ws.senden(daten)
    except OSError:
        pass
    ws.schliessen()


def zugang():
    ganz = wert("--hostname")
    code = ganz[:-len(ENDUNG)]
    hier = wert("--url")
    port = int(hier.rsplit(":", 1)[1])
    lausch = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    lausch.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    lausch.bind(("127.0.0.1", port))
    lausch.listen(4)
    log("INF", "Start Websocket listener host=127.0.0.1:%d" % port)
    while True:
        verbindung, _ = lausch.accept()
        if ganz.startswith("http"):
            threading.Thread(target=zum_vermittler, args=(ganz, verbindung), daemon=True).start()
            continue
        pfad = os.path.join(ORDNER, code)
        if not os.path.isfile(pfad):
            log("ERR", 'failed to connect to origin error="websocket: bad handshake" '
                       "originURL=https://%s%s" % (code, ENDUNG))
            verbindung.close()
            continue
        with open(pfad) as f:
            ziel = int(f.read().strip())
        weiter = socket.create_connection(("127.0.0.1", ziel))
        for a, b in ((verbindung, weiter), (weiter, verbindung)):
            threading.Thread(target=weiterreichen, args=(a, b), daemon=True).start()


if __name__ == "__main__":
    if sys.argv[1:2] == ["tunnel"] and sys.argv[-1] == "run":
        fester_tunnel()
    elif sys.argv[1:2] == ["tunnel"]:
        tunnel()
    elif sys.argv[1:3] == ["access", "tcp"]:
        zugang()
    else:
        log("ERR", "unbekannter Aufruf %s" % sys.argv[1:])
        sys.exit(2)
