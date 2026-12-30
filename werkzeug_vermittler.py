"""
DUSTFRONT - Den Vermittler einrichten (seit 0.34.261)
=====================================================

Nur fuer den Besitzer des Spiels, nicht fuer Mitspieler. Einmal ausfuehren
(Doppelklick, oder: py werkzeug_vermittler.py), und jede Lobby ist sofort
erreichbar. Was dahintersteckt, steht in docs/LOBBY_BEITRITT.md.

Legt im kostenlosen Cloudflare-Konto an:
  * feste Tunnel (dustfront-01, dustfront-02, ...), die dauerhaft bleiben,
  * das Programm "lobby" (tools/vermittler/vermittler.mjs), das sie verleiht.
Danach probiert es den ganzen Weg einmal mit dem Spiel selbst aus.

Noch einmal ausfuehren schadet nicht: Vorhandenes wird weiterbenutzt. Dabei
werden aber laufende Lobbys getrennt, also nicht mitten im Spiel.

Der Zugangsschluessel wird nur hier eingetippt. Er wird nirgends gespeichert,
und das Eingerichtete laeuft auch weiter, wenn er abgelaufen ist.
"""

from __future__ import annotations

import getpass
import json
import os
import secrets
import sys
import time
import traceback
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

WURZEL = Path(__file__).resolve().parent
API = os.environ.get("DUSTFRONT_CF_API", "https://api.cloudflare.com/client/v4")
NAME = "lobby"                      # so beginnt die Adresse: lobby.KONTO.workers.dev
TUNNEL = 60                         # so viele Lobbys gleichzeitig (nimmt Cloudflare weniger, dann weniger)
VERSUCHE = (TUNNEL, 40, 25, 10)
LINK = ("https://dash.cloudflare.com/profile/api-tokens?permissionGroupKeys="
        "%5B%7B%22key%22%3A%22workers_scripts%22%2C%22type%22%3A%22edit%22%7D"
        "%2C%7B%22key%22%3A%22argotunnel%22%2C%22type%22%3A%22edit%22%7D"
        "%2C%7B%22key%22%3A%22account_settings%22%2C%22type%22%3A%22read%22%7D%5D"
        "&accountId=*&zoneId=all&name=Dustfront%20Einrichten")


class ApiFehler(Exception):
    def __init__(self, status: int, fehler: list) -> None:
        self.status = status
        super().__init__(("%s %s" % (status, "; ".join(
            "%s %s" % (f.get("code", ""), f.get("message", "")) for f in fehler)))[:300])


def api(schluessel: str, methode: str, pfad: str, daten=None, art: str = "application/json"):
    if daten is not None and not isinstance(daten, bytes):
        daten = json.dumps(daten).encode("utf-8")
    a = urllib.request.Request(API + pfad, data=daten, method=methode, headers={
        "Authorization": "Bearer " + schluessel, "Content-Type": art, "User-Agent": "dustfront"})
    from dustfront import ablage
    try:
        with ablage.oeffnen(a, API + pfad, wartezeit=60.0) as antwort:
            return json.loads(antwort.read().decode("utf-8") or "{}").get("result")
    except urllib.error.HTTPError as e:
        try:
            fehler = json.loads(e.read().decode("utf-8")).get("errors") or []
        except ValueError:
            fehler = []
        raise ApiFehler(e.code, fehler or [{"message": "ohne Angabe"}])


def schluessel_holen() -> tuple:
    """Fuehrt zur richtigen Seite und nimmt den Schluessel entgegen: (Schluessel, Kontonummer)."""
    print("""
============================================================
 SCHRITT 1 von 3: Zugangsschluessel holen
============================================================
 Gleich oeffnet sich eine Seite von Cloudflare im Browser.
 Sie ist schon halb ausgefuellt. Dieses Fenster bleibt
 offen, du kommst danach hierher zurueck.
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
 a) In das Feld "Search for permission groups..." klicken
    und Connectivity eintippen.
 b) Bei "Connectivity Directory" den Haken bei Admin setzen.
    Den Suchtext wieder loeschen, sonst nichts aendern.
 c) Ganz unten weiter, dann "Create token".
 d) Neben dem langen Schluessel auf "Copy" (Kopieren).

============================================================
 SCHRITT 3 von 3: Hier einfuegen
============================================================
 Klick in dieses Fenster, einmal Rechtsklick (oder Strg+V),
 dann Enter. Man sieht dabei nichts. Das ist Absicht.
""")
    for _ in range(5):
        s = getpass.getpass(" Schluessel: ").strip()
        if len(s) < 20:
            print(" Da kam nichts Brauchbares an (%d Zeichen). Noch einmal." % len(s))
            continue
        print(" Angekommen, %d Zeichen. Pruefe ..." % len(s))
        try:
            konten = api(s, "GET", "/accounts?per_page=50")
        except ApiFehler as e:
            if e.status not in (400, 401, 403):
                raise
            print(" Cloudflare nimmt ihn nicht an (%s). Noch einmal kopieren." % e)
            continue
        if konten:
            return s, konten[0]["id"]
        print(" Der Schluessel sieht kein Konto. Bitte einen neuen anlegen.")
    raise SystemExit(" Fuenfmal ging es nicht. Bitte von vorn beginnen.")


def adresse_holen(s: str, konto: str, soll: str) -> str:
    """Die Gratis-Adresse des Kontos (…workers.dev), notfalls anlegen."""
    try:
        sub = (api(s, "GET", "/accounts/%s/workers/subdomain" % konto) or {}).get("subdomain")
    except ApiFehler as e:
        if e.status in (401, 403):
            raise
        sub = ""
    if not sub:
        teile = soll.split(".")
        wunsch = teile[1] if len(teile) == 4 else "dustfront-" + secrets.token_hex(3)
        sub = api(s, "PUT", "/accounts/%s/workers/subdomain" % konto, {"subdomain": wunsch})["subdomain"]
    return "%s.%s.workers.dev" % (NAME, sub)


def tunnel_anlegen(s: str, konto: str, wie_viele: int) -> list:
    """Die festen Tunnel: vorhandene behalten, fehlende anlegen. [(nr, id, marke)]"""
    da, seite = {}, 1
    while True:
        teil = api(s, "GET", "/accounts/%s/cfd_tunnel?is_deleted=false&per_page=100&page=%d" % (konto, seite)) or []
        da.update({t["name"]: t["id"] for t in teil})
        if len(teil) < 100:
            break
        seite += 1
    raus = []
    for nr in range(1, wie_viele + 1):
        name, marke = "dustfront-%02d" % nr, ""
        if name not in da:
            neu = api(s, "POST", "/accounts/%s/cfd_tunnel" % konto, {"name": name, "config_src": "cloudflare"})
            da[name], marke = neu["id"], neu.get("token") or ""
        if not marke:
            marke = api(s, "GET", "/accounts/%s/cfd_tunnel/%s/token" % (konto, da[name]))
        raus.append((nr, da[name], marke))
        print("\r   Tunnel %d von %d" % (nr, wie_viele), end="", flush=True)
    print()
    return raus


def hochladen(s: str, konto: str, tunnel: list, nachweis: str) -> int:
    """Das Programm mit seinen Tunneln verbinden. Gibt zurueck, mit wie vielen."""
    programm = (WURZEL / "tools" / "vermittler" / "vermittler.mjs").read_text(encoding="utf-8")
    alte = {p.get("id"): p for p in api(s, "GET", "/accounts/%s/workers/scripts" % konto) or []}
    letzter = None
    for n in [v for v in VERSUCHE if v <= len(tunnel)] or [len(tunnel)]:
        meta = {"main_module": "vermittler.mjs", "compatibility_date": "2026-06-01", "bindings":
                [{"type": "durable_object_namespace", "name": "VERGABE", "class_name": "Vergabe"},
                 {"type": "secret_text", "name": "NACHWEIS", "text": nachweis}]
                + [{"type": "vpc_network", "name": "T%d" % nr, "tunnel_id": kennung} for nr, kennung, _ in tunnel[:n]]}
        if (alte.get(NAME) or {}).get("migration_tag") != "v1":
            meta["migrations"] = {"new_tag": "v1", "steps": [{"new_sqlite_classes": ["Vergabe"]}]}
        grenze = "----dustfront" + secrets.token_hex(8)
        koerper = "".join(
            '--%s\r\nContent-Disposition: form-data; name="%s"%s\r\nContent-Type: %s\r\n\r\n%s\r\n' % (grenze, *teil)
            for teil in (("metadata", "", "application/json", json.dumps(meta)),
                         ("vermittler.mjs", '; filename="vermittler.mjs"', "application/javascript+module", programm)))
        try:
            api(s, "PUT", "/accounts/%s/workers/scripts/%s" % (konto, NAME),
                (koerper + "--%s--\r\n" % grenze).encode("utf-8"), "multipart/form-data; boundary=" + grenze)
            api(s, "POST", "/accounts/%s/workers/scripts/%s/subdomain" % (konto, NAME),
                {"enabled": True, "previews_enabled": False})
            return n
        except ApiFehler as e:
            letzter = e
            if e.status in (401, 403):
                break                    # fehlt ein Recht, hilft auch weniger nicht
            print("   Mit %d Tunneln nimmt Cloudflare es nicht (%s)" % (n, e))
    raise letzter


def schluessel_ablegen(adresse: str, tunnel: list, nachweis: str, frist: float = 900.0) -> None:
    """Die Schluessel der Tunnel an den Vermittler. Wartet, bis seine Adresse geht."""
    from dustfront import ablage
    url, anfang, letzte = adresse + "/api/einrichten", time.monotonic(), ""
    daten = json.dumps({"tunnel": [{"nr": nr, "marke": m} for nr, _, m in tunnel]}).encode("utf-8")
    while time.monotonic() - anfang < frist:
        a = urllib.request.Request(url, data=daten, headers={
            "Authorization": "Bearer " + nachweis, "Content-Type": "application/json", "User-Agent": "dustfront"})
        try:
            with ablage.oeffnen(a, url, wartezeit=20.0) as antwort:
                if json.loads(antwort.read().decode("utf-8")).get("tunnel") == len(tunnel):
                    return
        except Exception as e:                  # noqa: BLE001  Name noch nicht da, alte Fassung noch aktiv ...
            letzte = str(e)
        print("   ... noch nicht so weit (%d s): %s" % (time.monotonic() - anfang, letzte[:60]), flush=True)
        time.sleep(5.0)
    raise SystemExit(" Die Adresse %s antwortet nicht: %s" % (adresse, letzte))


def einpendeln(adresse: str, frist: float = 120.0) -> None:
    """Ein frisch hochgeladenes Programm ist nicht sofort ueberall bei Cloudflare.
    Wartet, bis es zehnmal hintereinander antwortet."""
    from dustfront import ablage
    ende, treffer = time.monotonic() + frist, 0
    while treffer < 10 and time.monotonic() < ende:
        try:
            a = urllib.request.Request(adresse + "/api/stand", headers={"User-Agent": "dustfront"})
            with ablage.oeffnen(a, adresse + "/api/stand", wartezeit=10.0) as antwort:
                treffer = treffer + 1 if json.loads(antwort.read().decode("utf-8")).get("tunnel") else 0
        except Exception:                       # noqa: BLE001
            treffer = 0
        time.sleep(0.5)


def ausprobieren(mal: int = 3) -> bool:
    """Den ganzen Weg mit dem Spiel selbst: Lobby auf, Gast hinein, hin und zurueck."""
    import statistics
    from dustfront import feste_tunnel, netz, online
    if online.programm()[1] == online.LADEN_NOETIG:
        print("   cloudflared wird geladen (einmalig) ...")
        l = online.laden_starten()
        while l.laeuft:
            time.sleep(0.2)
    gut = 0
    for i in range(mal):
        wirt = _gastgeber(netz)
        zugang = gast = None
        try:
            t0 = time.perf_counter()
            wirt.tunnel_setzen(True)
            while not wirt.erreichbar and time.perf_counter() - t0 < 90.0:
                wirt.annehmen()
                time.sleep(0.02)
            offen = time.perf_counter() - t0
            if not isinstance(wirt.tunnel, feste_tunnel.FesterTunnel) or wirt.tunnel._ersatz is not None or not wirt.erreichbar:
                print("   Lobby %d: fester Tunnel kam nicht zustande (%s)" % (i + 1, getattr(wirt.tunnel, "grund", "?")))
                continue
            t0 = time.perf_counter()
            zugang = online.GeduldigerZugang(wirt.code)
            while not zugang.bereit and not zugang.fehler and time.perf_counter() - t0 < 30.0:
                zugang.schritt()
                time.sleep(0.005)
            if not zugang.bereit:
                print("   Lobby %d: Beitritt ging nicht: %s" % (i + 1, zugang.fehler))
                print("            Antwort: %s" % getattr(zugang._zugang, "genau", "?"))
                continue
            gast = netz.Gast(zugang.adresse, zugang=zugang)
            nummern, zeiten = [], []
            for n in range(60):
                a = time.perf_counter()
                gast.senden({"t": "probe", "n": n})
                da = False
                while not da and time.perf_counter() - a < 5.0:
                    nummern += wirt.annehmen()
                    for nr, m in wirt.holen():
                        wirt.an_einen(nr, m)
                    da = any(m.get("n") == n for m in gast.holen())
                    time.sleep(0.0005)
                if not da:
                    break
                zeiten.append((time.perf_counter() - a) * 1000.0)
                if n == 0:
                    drin = time.perf_counter() - t0
            if len(zeiten) == 60:
                gut += 1
                print("   Lobby %d: offen nach %.1f s, Gast drin nach %.1f s, Ping %.0f ms   (%s)" % (
                    i + 1, offen, drin, statistics.median(zeiten), online.anzeige(wirt.code)))
            else:
                print("   Lobby %d: nach %d Nachrichten war Schluss" % (i + 1, len(zeiten)))
        finally:
            if gast is not None:
                gast.schliessen()
            elif zugang is not None:
                zugang.schliessen()
            wirt.schliessen()
    online.abgestellte_schliessen()
    time.sleep(1.5)                      # der Faden gibt den Tunnel noch zurueck
    online.alle_beenden()
    return gut == mal


def _gastgeber(netz):
    from dustfront import online
    while True:
        try:
            return netz.Gastgeber(online.freier_port(), nur_lokal=True)
        except OSError:
            continue


def main() -> int:
    sys.path.insert(0, str(WURZEL))
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    from dustfront import config as K
    soll = K.ONLINE["feste"]["adresse"]
    nur_test = "--nur-test" in sys.argv
    if not nur_test:
        s, konto = schluessel_holen()
        print(" Konto gefunden. Es dauert jetzt ein paar Minuten.\n")
        adresse = "https://" + adresse_holen(s, konto, soll.split("//")[-1])
        if os.environ.get("DUSTFRONT_CF_API"):
            adresse = soll                       # nur in der Probe mit einer Attrappe
        print("1. Feste Tunnel anlegen")
        tunnel, nachweis = tunnel_anlegen(s, konto, TUNNEL), secrets.token_urlsafe(32)
        print("2. Vermittler hochladen")
        n = hochladen(s, konto, tunnel, nachweis)
        print("   Laeuft mit %d Tunneln unter %s" % (n, adresse))
        print("3. Tunnel uebergeben")
        schluessel_ablegen(adresse, tunnel[:n], nachweis)
        if adresse != soll:
            print("\n ACHTUNG: Im Spiel ist %s eingetragen," % (soll or "keine Adresse"))
            print(" richtig waere %s" % adresse)
            print(" (dustfront/config.py, ONLINE, feste, adresse). Bitte in den Chat schicken.")
            K.ONLINE["feste"]["adresse"] = adresse
    print("4. Mit dem Spiel ausprobieren")
    einpendeln(K.ONLINE["feste"]["adresse"])
    gut = ausprobieren()
    print("\n============================================================")
    print(" FERTIG. ALLES GEHT." if gut else " EINGERICHTET, ABER DIE PROBE GING NICHT GANZ.")
    print(" Mach mit dem Handy ein Foto von diesem Fenster und")
    print(" schick es in den Chat.")
    print("============================================================")
    return 0 if gut else 1


if __name__ == "__main__":
    ende = 1
    try:
        ende = main()
    except KeyboardInterrupt:
        print("\n Abgebrochen.")
    except SystemExit as e:
        print(e)
    except ApiFehler as e:
        print("\n FEHLER von Cloudflare: %s" % e)
        if e.status in (401, 403):
            print(" Dem Schluessel fehlt ein Recht. War die Zeile mit Connectivity Directory, Admin dabei?")
        print(" Mach bitte ein Foto davon und schick es in den Chat.")
    except Exception:                           # noqa: BLE001  das Fenster soll den Grund noch zeigen
        traceback.print_exc()
        print(" Mach bitte ein Foto davon und schick es in den Chat.")
    if os.name == "nt":
        input(" Enter schliesst das Fenster.")
    sys.exit(ende)
