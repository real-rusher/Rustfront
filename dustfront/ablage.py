"""
DUSTFRONT - Ablage fuer Konten, Profile und Werte
=================================================

Hier liegt die Frage, wo ein Konto und seine Zahlen wirklich stehen. Das
Spiel selbst fragt nie danach; es redet mit `konto.py`, und das redet mit
einer Ablage. Es gibt zwei davon, und beide koennen alles:

    LokaleAblage    Dateien im Benutzerordner. Braucht nichts und
                    niemanden, laeuft im Zug ohne Netz, und der
                    Gastgeber einer LAN-Runde kann damit Konten fuer
                    seine Gaeste im Terminal anlegen.
    NetzAblage      Supabase ueber schlichtes HTTPS. Dasselbe Konto auf
                    jedem Rechner, an dem man sich anmeldet.


Warum Supabase
--------------

Gesucht war etwas, das **auf einem frisch heruntergeladenen Spiel sofort
mit einer einfachen Anmeldung funktioniert**, umsonst ist und die Zahlen
nie durcheinanderbringt. Supabase erfuellt das aus vier Gruenden:

1. **Es spricht nur HTTPS und JSON.** Kein SDK, keine Abhaengigkeit,
    kein `pip install` - `urllib.request` aus der Standardbibliothek
    reicht, genau wie schon bei der Portfreigabe in `upnp.py`. Wer das
    Spiel herunterlaedt, hat damit alles, was er braucht.
2. **Der oeffentliche Schluessel darf oeffentlich sein.** Der
    *publishable key* ist dafuer gemacht, im Klienten zu stehen. Er
    darf also mit im Quelltext liegen, und deshalb geht die Anmeldung auf einem neuen
    Rechner sofort, ohne dass irgendwer irgendwo etwas eintragen muss.
    Genau das war die Bedingung.
3. **Kennwoerter fasst das Spiel nie an.** Sie gehen einmal ueber TLS
    zum Anmeldedienst und werden dort mit bcrypt gehasht. Weder liegt
    hier ein Klartextkennwort, noch koennte eines hier liegen.
4. **Zeilenschutz (RLS).** Der mitgelieferte Schluessel kommt an fremde
    Zeilen nicht heran - der Server entscheidet das, nicht der Klient.
    Ein veraenderter Klient nuetzt also nichts.

Was aufgesetzt werden muss und wie die Tabellen aussehen, steht in
`docs/KONTO.md`. Bis das steht, laeuft alles ueber die lokale Ablage
weiter - kein einziger Aufruf im Spiel merkt den Unterschied.


Warum nichts durcheinandergeraet
--------------------------------

Drei Regeln, und alle drei stehen in der Ablage, nicht im Spielcode:

1. **Jede Zahl traegt eine Kennung, die der Klient vergibt.** Die
    Tabelle hat darauf einen eindeutigen Index. Zweimal geschickt heisst
    einmal gespeichert. Ein Wiederholungsversuch nach einem Abbruch kann
    also nichts doppelt zaehlen.
2. **Erst ins Journal, dann ins Netz.** Was in einer Runde passiert ist,
    liegt in dem Augenblick auf der Platte, in dem die Runde endet. Der
    Abgleich ist ein eigener, spaeterer Schritt, der scheitern und
    beliebig oft wiederholt werden darf.
3. **Das Profil zaehlt seine Fassungen.** Wer speichert, schickt die
    Fassung mit, die er gelesen hat; passt sie nicht mehr, lehnt der
    Server ab und der Klient liest neu. Zwei Rechner koennen sich damit
    nicht gegenseitig still ueberschreiben.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

from . import pfade

# ══════════════════════════════════════════════════ Zugang zum Server
#
# Hier hinein kommen die beiden Werte aus der Supabase-Projektseite. Beide
# duerfen oeffentlich sein - der publishable key ist dafuer gedacht.
# Der *secret key* gehoert hier NICHT hinein: er haengt den Zeilenschutz
# aus, und damit waere die ganze Absicherung unten hinfaellig. Solange
# `url` leer ist, benutzt das Spiel die lokale Ablage und sagt das auch.
#
# Steht eine Datei `server.json` im Benutzerordner, gilt die davor. So
# kann man ein eigenes Projekt benutzen, ohne den Quelltext zu aendern.
SERVER = {
    "url": "https://kruokzzrcbfktlsnubno.supabase.co",
    "schluessel": "sb_publishable_CDGENbJNgNC-bTaZHjTJTQ_pTcFWmDN",
    # Die Domaene, hinter der die Spielernamen als Adresse laufen. Sie
    # existiert nicht und soll nicht existieren - siehe `_postfach`.
    # Sie steht hier und nicht im Code, weil der Anmeldedienst eine
    # erfundene Endung ablehnen kann; dann ist es eine Zeile statt einer
    # Suche. Wird sie geaendert, nachdem sich Leute angemeldet haben,
    # sind das andere Konten - also vorher entscheiden.
    "postfach": "spieler.dustfront",
}

SERVER_DATEI = "server.json"
# Eigene Wurzelzertifikate, falls das Netz HTTPS mitliest (siehe tls_kontext).
ZERTIFIKAT_DATEI = "zertifikate.pem"
KONTEN_DATEI = "konten.json"
PROFIL_DATEI = "profil.json"
JOURNAL_DATEI = "journal.json"

# Wie lange auf den Server gewartet wird, bevor aufgegeben wird. Kurz:
# der Abgleich laeuft zwar nebenher, aber niemand soll beim Anmelden
# eine halbe Minute vor einem haengenden Fenster sitzen.
WARTEZEIT = 8.0

# Die Spalten, die die Tabelle `gefecht` mit 0.31 bekommen hat (KONTO.md
# 5.7): mit welcher Fassung gespielt wurde, ob die Runde regulaer endete,
# und wen man wie oft erledigt hat.
SPALTEN_031 = ("version", "ende", "opfer")

NAMENSLAENGE = 24
# Namen, die kein Spieler bekommt. "admin" meldet auf der Kontoseite den
# ADMIN an (KONTO.md 5.8) - ein Spieler gleichen Namens waere dort nicht
# zu erreichen und stuende in jeder Liste neben ihm. Der Server lehnt ihn
# ebenfalls ab; hier steht es nur, damit es sofort und verstaendlich kommt.
VORBEHALTEN = ("admin",)
WORTLAENGE = 72           # bcrypt schneidet darueber ohnehin ab


def server_lesen() -> dict:
    """Zugangsdaten, erst aus dem Benutzerordner, sonst aus SERVER."""
    werte = dict(SERVER)
    pfad = pfade.datei(SERVER_DATEI)
    if pfad is not None and pfad.is_file():
        try:
            roh = json.loads(pfad.read_text(encoding="utf-8"))
            if isinstance(roh, dict):
                for k in ("url", "schluessel", "postfach"):
                    if isinstance(roh.get(k), str) and roh[k].strip():
                        werte[k] = roh[k].strip()
        except (OSError, ValueError):
            pass
    werte["url"] = werte["url"].rstrip("/")
    return werte


# ══════════════════════════════════════════════════ Verschluesselung
#
# Mit dem Server wird nur ueber HTTPS geredet, und das Zertifikat wird
# **immer** geprueft. Ohne Pruefung koennte jeder im selben Netz sich als
# Server ausgeben und Kennwoerter mitlesen - abschalten ist darum keine
# Abhilfe, nie.
#
# Gemeldet war: im Netz einer Klinik scheiterte die Anmeldung mit
# CERTIFICATE_VERIFY_FAILED, waehrend Firefox dieselbe Adresse oeffnete.
# Drei Ursachen kommen dafuer in Frage, und gegen alle drei hilft etwas:
#
# 1. Windows hat die noetige Wurzel noch gar nicht. Windows laedt
#    Wurzelzertifikate erst nach, wenn ein Programm sie ueber Windows
#    selbst anfragt; Python sieht nur, was schon da ist. Abhilfe: die
#    Wurzeln der ueblichen Anbieter liegen dem Spiel bei
#    (dustfront/zertifikate.pem) - zusaetzlich zu denen des Systems.
# 2. Python ab 3.13 prueft streng nach RFC 5280 (VERIFY_X509_STRICT) und
#    lehnt damit viele Zertifikate ab, die Firmen- und Kliniknetze selbst
#    ausstellen - auch wenn Windows ihnen vertraut. Abhilfe: die Strenge
#    wird zurueckgenommen. Die Kette wird trotzdem vollstaendig geprueft,
#    bis zu einer Wurzel, der vertraut wird; nur Formfehler in den
#    Erweiterungen fuehren nicht mehr zur Ablehnung. So halten es auch
#    die Browser.
# 3. Das Netz liest HTTPS mit (eine Firewall, die jede Verbindung mit
#    eigenem Zertifikat neu unterschreibt), und dessen Wurzel kennt nur
#    der Browser. Abhilfe: liegt `zertifikate.pem` im Benutzerordner, wird
#    sie zusaetzlich geladen. Wie man sie aus Firefox bekommt, steht in
#    docs/KONTO.md, Abschnitt 9.

_tls = None


def tls_kontext(neu: bool = False) -> ssl.SSLContext:
    """Der eine Kontext fuer alle HTTPS-Aufrufe. Einmal gebaut, gemerkt."""
    global _tls
    if _tls is not None and not neu:
        return _tls
    k = ssl.create_default_context()                  # die des Systems
    k.verify_flags &= ~getattr(ssl, "VERIFY_X509_STRICT", 0)
    for pfad in zertifikat_dateien():
        try:
            k.load_verify_locations(cafile=str(pfad))
        except (OSError, ssl.SSLError, ValueError):
            pass            # eine kaputte Datei darf das Spiel nicht aufhalten
    _tls = k
    return k


def zertifikat_dateien() -> list:
    """Was zusaetzlich zu den Wurzeln des Systems geladen wird."""
    from pathlib import Path
    aus = [Path(__file__).with_name(ZERTIFIKAT_DATEI)]
    eigene = pfade.datei(ZERTIFIKAT_DATEI)
    if eigene is not None:
        aus.append(eigene)
    return [p for p in aus if p.is_file()]


def tls_fehler(fehler) -> str:
    """Eine Zertifikatspruefung, die scheitert, in Worten, die passen.

    Die Meldung von OpenSSL ist zu lang fuer die Anzeige und sagt nicht,
    was zu tun ist. Kurz: was los ist, und wo es weitergeht. Leer, wenn es
    kein Zertifikatsfehler ist.
    """
    grund = getattr(fehler, "reason", fehler)
    if not isinstance(grund, ssl.SSLCertVerificationError):
        return ""
    code = getattr(grund, "verify_code", 0)
    was = {-1: "WINDOWS LEHNT AB", 7: "SIGNATUR FALSCH", 9: "ZU FRÜH - UHR?",
           10: "ABGELAUFEN", 24: "STELLE UNGÜLTIG", 26: "FALSCHER ZWECK",
           62: "FALSCHER NAME"}.get(code)
    if was is None:
        was = "UNBEKANNT" if code in (2, 18, 19, 20, 21) else "UNGÜLTIG"
    return "ZERTIFIKAT %s [KONTO.MD 9]" % was


# Was beim letzten Zertifikatsfehler los war - fuer die Anmeldetafel,
# die es unter der Meldung zeigt. Ohne Eingabeaufforderung (gemeldet:
# "ich hab kein cmd hier") ist das die einzige Stelle, an der man es
# erfaehrt. Leer, solange nichts schiefging.
TLS_STAND: dict = {}
# Hat Windows schon einmal ja gesagt, wo OpenSSL nein sagte, wird gleich
# Windows gefragt - statt jedes Mal zwei Handschlaege.
_windows_zuerst = False


def _tls_merken(fehler, url: str) -> None:
    grund = getattr(fehler, "reason", fehler)
    text = (getattr(grund, "verify_message", "") or str(grund)).upper()
    global TLS_STAND
    TLS_STAND = {"grund": text[:60], "code": getattr(grund, "verify_code", 0),
                 "aussteller": zertifikat_aussteller(url)[:60]}


def oeffnen(anfrage, url: str, wartezeit: float = WARTEZEIT):
    """urlopen mit der Zertifikatspruefung von oben - und unter Windows,
    wenn OpenSSL ablehnt, mit der von Windows (windows_tls.py).
    `wartezeit`: so lange darf jede einzelne Antwort ausbleiben (auch fuer
    das Laden von cloudflared, online.Lader)."""
    global _windows_zuerst
    from . import windows_tls
    if _windows_zuerst and windows_tls.verfuegbar():
        return windows_tls.oeffner().open(anfrage, timeout=wartezeit)
    try:
        return urllib.request.urlopen(anfrage, timeout=wartezeit,
                                      context=tls_kontext())
    except urllib.error.URLError as fehler:
        if not (tls_fehler(fehler) and windows_tls.verfuegbar()):
            raise
    antwort = windows_tls.oeffner().open(anfrage, timeout=wartezeit)
    _windows_zuerst = True
    return antwort


def zertifikat_aussteller(url: str) -> str:
    """Wer das Zertifikat ausgestellt hat, das unter `url` ankommt.

    Nur fuer die Fehlersuche im Selbsttest: steht hier nicht Google, Let's
    Encrypt oder eine andere bekannte Stelle, sondern der Name einer
    Firewall oder eines Netzes, dann liest das Netz HTTPS mit (Ursache 3
    oben). Dafuer wird die Verbindung **ohne** Pruefung aufgebaut, das
    Zertifikat gelesen und sofort wieder getrennt - es geht nichts hinaus,
    kein Schluessel, kein Kennwort, keine Anfrage.
    """
    import socket
    import tempfile
    try:
        teile = urllib.parse.urlsplit(url)
        wirt, port = teile.hostname, teile.port or 443
        if not wirt:
            return ""
        k = ssl.create_default_context()
        k.check_hostname = False
        k.verify_mode = ssl.CERT_NONE
        with socket.create_connection((wirt, port), timeout=WARTEZEIT) as roh:
            with k.wrap_socket(roh, server_hostname=wirt) as s:
                der = s.getpeercert(binary_form=True)
        if not der:
            return ""
        # Lesen kann Python ein Zertifikat nur aus einer Datei.
        with tempfile.NamedTemporaryFile("w", suffix=".pem", delete=False) as d:
            d.write(ssl.DER_cert_to_PEM_cert(der))
            name = d.name
        try:
            info = ssl._ssl._test_decode_cert(name)
        finally:
            os.unlink(name)
        felder = dict(x[0] for x in info.get("issuer", ()) if x)
        return " / ".join(v for v in (felder.get("organizationName"),
                                      felder.get("commonName")) if v)
    except Exception:          # Fehlersuche darf selbst nicht scheitern
        return ""


# ══════════════════════════════════════════════════ Antwort
#
# Jeder Aufruf gibt dasselbe zurueck, egal welche Ablage antwortet. Kein
# Aufrufer muss unterscheiden, ob gerade eine Datei oder ein Server
# geantwortet hat.

class Antwort:
    __slots__ = ("ok", "daten", "fehler")

    def __init__(self, ok: bool, daten=None, fehler: str = "") -> None:
        self.ok = bool(ok)
        self.daten = daten if daten is not None else {}
        self.fehler = str(fehler)

    def __bool__(self) -> bool:
        return self.ok

    def __repr__(self) -> str:
        return "Antwort(%s, %r)" % (self.ok, self.fehler or self.daten)


def gut(daten=None) -> Antwort:
    return Antwort(True, daten)


def schlecht(fehler: str) -> Antwort:
    return Antwort(False, None, fehler)


# ══════════════════════════════════════════════════ Namen und Kennwoerter

def name_saeubern(name: str) -> str:
    """Ein Kontoname: Buchstaben, Ziffern, Strich, Unterstrich.

    Absichtlich eng. Ein Name steht spaeter ueber der Figur, in der
    Bestenliste und in der Siegtafel; Leerzeichen am Rand, unsichtbare
    Zeichen und Gross-/Kleinschreibung, die zwei Konten gleich aussehen
    laesst, sind dort nur Aerger.
    """
    sauber = "".join(c for c in str(name).strip()
                     if c.isalnum() or c in "-_")
    return sauber[:NAMENSLAENGE]


def name_pruefen(name: str) -> str:
    """Leerer Text, wenn der Name geht, sonst der Grund."""
    if len(name) < 3:
        return "NAME ZU KURZ (MINDESTENS 3)"
    if len(name) > NAMENSLAENGE:
        return "NAME ZU LANG"
    if not name[0].isalnum():
        return "NAME MUSS MIT BUCHSTABE ODER ZIFFER BEGINNEN"
    if name.lower() in VORBEHALTEN:
        return "NAME VORBEHALTEN"
    return ""


def wort_pruefen(wort: str) -> str:
    """Leerer Text, wenn das Kennwort geht, sonst der Grund.

    Bewusst nur eine Laenge und keine Bastelregeln aus Sonderzeichen.
    Was kurze Kennwoerter unsicher macht, ist ihre Kuerze; ein
    erzwungenes Ausrufezeichen macht daraus kein gutes.
    """
    if len(wort) < 8:
        return "KENNWORT ZU KURZ (MINDESTENS 8)"
    if len(wort) > WORTLAENGE:
        return "KENNWORT ZU LANG (HÖCHSTENS %d)" % WORTLAENGE
    return ""


def kennung() -> str:
    """Eine Kennung, die nirgends zweimal vorkommt."""
    return "%s-%s" % (format(int(time.time() * 1000), "x"),
                      secrets.token_hex(8))


# ══════════════════════════════════════════════════ Lokale Ablage

class LokaleAblage:
    """Konten und Zahlen in Dateien im Benutzerordner.

    Das ist keine Notloesung, sondern ein vollwertiger Stand: eine
    LAN-Runde im Keller ohne Internet soll Konten, Loadouts und
    Statistik genauso haben wie eine Runde mit Server. Der Gastgeber
    kann Konten fuer seine Gaeste im Terminal anlegen
    (`python -m dustfront --konto <name>`).

    Kennwoerter liegen als scrypt-Hash mit eigenem Salz je Konto. scrypt
    steht in hashlib, also wieder ohne Fremdpaket, und es ist auf
    Rechenaufwand gebaut - wer die Datei stiehlt, hat damit noch keine
    Kennwoerter.
    """

    art = "lokal"

    # Kosten des Hashs. n=2**14 braucht auf einem heutigen Rechner ein
    # paar Zehntelsekunden - beim Anmelden nicht zu merken, beim
    # Durchprobieren von Millionen Woertern sehr wohl.
    SCRYPT = dict(n=2 ** 14, r=8, p=1, dklen=32)

    def __init__(self, ordner=None) -> None:
        self._ordner = ordner          # nur fuer Tests: ein eigener Ort
        self._zwischen = None

    # ---- Dateien -----------------------------------------------------
    def _pfad(self, name: str):
        if self._ordner is not None:
            return self._ordner / name
        return pfade.datei(name)

    def _lesen(self) -> dict:
        pfad = self._pfad(KONTEN_DATEI)
        if pfad is None or not pfad.is_file():
            return {"fassung": 1, "konten": {}}
        try:
            daten = json.loads(pfad.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"fassung": 1, "konten": {}}
        if not isinstance(daten, dict) or not isinstance(daten.get("konten"), dict):
            return {"fassung": 1, "konten": {}}
        return daten

    def _schreiben(self, daten: dict) -> bool:
        pfad = self._pfad(KONTEN_DATEI)
        if pfad is None:
            return False
        try:
            pfad.parent.mkdir(parents=True, exist_ok=True)
            # Erst daneben schreiben, dann umbenennen. Ein Stromausfall
            # mitten im Schreiben laesst sonst eine halbe Datei zurueck,
            # und die halbe Datei ist alles, was es von den Konten gibt.
            neben = pfad.with_suffix(".neu")
            neben.write_text(json.dumps(daten, indent=1, ensure_ascii=False),
                             encoding="utf-8")
            neben.replace(pfad)
            return True
        except OSError:
            return False

    # ---- Kennwoerter --------------------------------------------------
    @classmethod
    def _hash(cls, wort: str, salz: bytes) -> str:
        roh = hashlib.scrypt(wort.encode("utf-8"), salt=salz, **cls.SCRYPT)
        return base64.b64encode(roh).decode("ascii")

    # ---- Konten -------------------------------------------------------
    def anlegen(self, name: str, wort: str) -> Antwort:
        name = name_saeubern(name)
        fehler = name_pruefen(name) or wort_pruefen(wort)
        if fehler:
            return schlecht(fehler)
        daten = self._lesen()
        schluessel = name.lower()
        if schluessel in daten["konten"]:
            return schlecht("NAME SCHON VERGEBEN")
        salz = os.urandom(16)
        daten["konten"][schluessel] = {
            "kennung": kennung(),
            "name": name,
            "salz": base64.b64encode(salz).decode("ascii"),
            "hash": self._hash(wort, salz),
            "angelegt": int(time.time()),
            "profil": {"fassung": 0, "werte": {}, "loadouts": []},
            "gefechte": {},
        }
        if not self._schreiben(daten):
            return schlecht("KONTEN LASSEN SICH HIER NICHT SPEICHERN")
        return gut({"kennung": daten["konten"][schluessel]["kennung"],
                    "name": name, "sitzung": self._sitzung(schluessel)})

    def anmelden(self, name: str, wort: str) -> Antwort:
        name = name_saeubern(name)
        daten = self._lesen()
        eintrag = daten["konten"].get(name.lower())
        if eintrag is None:
            # Absichtlich dieselbe Auskunft wie beim falschen Kennwort:
            # sonst verraet die Anmeldemaske, welche Namen es gibt.
            return schlecht("NAME ODER KENNWORT FALSCH")
        try:
            salz = base64.b64decode(eintrag["salz"])
        except (KeyError, ValueError):
            return schlecht("KONTO BESCHÄDIGT")
        if not hmac.compare_digest(self._hash(wort, salz),
                                   str(eintrag.get("hash", ""))):
            return schlecht("NAME ODER KENNWORT FALSCH")
        return gut({"kennung": eintrag["kennung"], "name": eintrag["name"],
                    "sitzung": self._sitzung(name.lower())})

    def _sitzung(self, schluessel: str) -> str:
        """Eine Sitzung ist lokal nur der Kontoschluessel.

        Kein Geheimnis noetig: wer die Datei lesen kann, ist ohnehin am
        Rechner angemeldet. Im Netz ist das anders, und dort steht auch
        ein richtiges Token.
        """
        return "lokal:" + schluessel

    def sitzung_pruefen(self, sitzung: str) -> Antwort:
        if not str(sitzung).startswith("lokal:"):
            return schlecht("KEINE LOKALE SITZUNG")
        schluessel = str(sitzung)[6:]
        eintrag = self._lesen()["konten"].get(schluessel)
        if eintrag is None:
            return schlecht("KONTO GIBT ES NICHT MEHR")
        return gut({"kennung": eintrag["kennung"], "name": eintrag["name"],
                    "sitzung": sitzung})

    def abmelden(self, sitzung: str) -> Antwort:
        return gut()

    def namen(self) -> list[str]:
        """Alle angelegten Konten - fuer die Liste im Terminal."""
        return sorted(e["name"] for e in self._lesen()["konten"].values())

    # ---- Profil -------------------------------------------------------
    def profil_lesen(self, sitzung: str) -> Antwort:
        prfg = self.sitzung_pruefen(sitzung)
        if not prfg:
            return prfg
        eintrag = self._lesen()["konten"][str(sitzung)[6:]]
        profil = eintrag.get("profil") or {}
        return gut({"fassung": int(profil.get("fassung", 0)),
                    "werte": dict(profil.get("werte") or {}),
                    "loadouts": list(profil.get("loadouts") or [])})

    def profil_schreiben(self, sitzung: str, profil: dict) -> Antwort:
        prfg = self.sitzung_pruefen(sitzung)
        if not prfg:
            return prfg
        schluessel = str(sitzung)[6:]
        daten = self._lesen()
        eintrag = daten["konten"][schluessel]
        steht = eintrag.get("profil") or {"fassung": 0}
        erwartet = int(profil.get("fassung", 0))
        if erwartet != int(steht.get("fassung", 0)):
            # Jemand anders war schneller. Nicht ueberschreiben, sondern
            # den neuen Stand zurueckgeben - der Aufrufer mischt.
            return Antwort(False, {"fassung": int(steht.get("fassung", 0)),
                                   "werte": dict(steht.get("werte") or {}),
                                   "loadouts": list(steht.get("loadouts") or [])},
                           "PROFIL WURDE ZWISCHENDURCH GEÄNDERT")
        neu = {"fassung": erwartet + 1,
               "werte": dict(profil.get("werte") or {}),
               "loadouts": list(profil.get("loadouts") or [])}
        eintrag["profil"] = neu
        if not self._schreiben(daten):
            return schlecht("PROFIL LÄSST SICH HIER NICHT SPEICHERN")
        return gut(neu)

    # ---- Zahlen -------------------------------------------------------
    def gefechte_senden(self, sitzung: str, eintraege: list) -> Antwort:
        """Rundenergebnisse ablegen. Doppelte werden still verworfen.

        Der Schluessel ist die Kennung der Partie. Dieselbe Runde zweimal
        zu schicken - nach einem Abbruch zum Beispiel - aendert darum
        nichts an den Zahlen. Das ist die ganze Absicherung gegen
        doppeltes Zaehlen, und sie liegt bewusst in der Ablage und nicht
        im Spiel.
        """
        prfg = self.sitzung_pruefen(sitzung)
        if not prfg:
            return prfg
        schluessel = str(sitzung)[6:]
        daten = self._lesen()
        eintrag = daten["konten"][schluessel]
        gefechte = eintrag.setdefault("gefechte", {})
        genommen = []
        for e in eintraege:
            if not isinstance(e, dict):
                continue
            partie = str(e.get("partie") or "")
            if not partie:
                continue
            gefechte[partie] = e
            genommen.append(partie)
        if not self._schreiben(daten):
            return schlecht("ZAHLEN LASSEN SICH HIER NICHT SPEICHERN")
        return gut({"genommen": genommen})

    def gefechte_lesen(self, sitzung: str) -> Antwort:
        prfg = self.sitzung_pruefen(sitzung)
        if not prfg:
            return prfg
        eintrag = self._lesen()["konten"][str(sitzung)[6:]]
        return gut({"gefechte": list((eintrag.get("gefechte") or {}).values())})

    def kosmetik_lesen(self, sitzung: str) -> Antwort:
        """Was im Spiel bearbeitet wurde (seit 0.34.135); vorher gab es
        lokal keine, weil nur die Kontoseite Kosmetik machte."""
        prfg = self.sitzung_pruefen(sitzung)
        if not prfg:
            return prfg
        k = self._lesen()["konten"][str(sitzung)[6:]].get("kosmetik") or {}
        return gut({"ton": str(k.get("ton") or ""), "bild": str(k.get("bild") or ""),
                    "music_kit": str(k.get("music_kit") or "")})

    def kosmetik_schreiben(self, sitzung: str, kennung: str, ton: str, bild: str,
                           music_kit: str = "") -> Antwort:
        prfg = self.sitzung_pruefen(sitzung)
        if not prfg:
            return prfg
        daten = self._lesen()
        daten["konten"][str(sitzung)[6:]]["kosmetik"] = {
            "ton": ton, "bild": bild, "music_kit": music_kit}
        if not self._schreiben(daten):
            return schlecht("KOSMETIK LÄSST SICH HIER NICHT SPEICHERN")
        return gut({})


# ══════════════════════════════════════════════════ Netzablage

def marke_zeiten(marke: str) -> tuple:
    """(ausgestellt, gilt bis) einer Sitzungsmarke in Sekunden, oder (0, 0).

    Eine Marke von Supabase ist ein JWT: drei Teile mit Punkten, der mittlere
    ist lesbar. Geprueft wird hier nichts - das tut der Server.
    """
    try:
        teil = str(marke).split(".")[1]
        inhalt = json.loads(base64.urlsafe_b64decode(teil + "=" * (-len(teil) % 4)))
        return float(inhalt["iat"]), float(inhalt["exp"])
    except (IndexError, KeyError, TypeError, ValueError):
        return 0.0, 0.0


class NetzAblage:
    """Dasselbe ueber Supabase, mit nichts als urllib.

    Angesprochen werden zwei Teile des Projekts:

        /auth/v1/...       Anmeldedienst (GoTrue). Kennwoerter gehen nur
                           hierhin und werden dort mit bcrypt gehasht.
        /rest/v1/...       Die Tabellen (PostgREST). Jede Anfrage traegt
                           das Token der Sitzung, und der Server laesst
                           ueber RLS nur die eigenen Zeilen durch.

    Kein Aufruf hier blockiert laenger als WARTEZEIT, und keiner wirft:
    was schiefgeht, kommt als Antwort mit ok=False zurueck. Ein Server,
    der nicht antwortet, darf niemals einen Spielstart verhindern.
    """

    art = "netz"

    def __init__(self, url: str = "", schluessel: str = "",
                 postfach: str = "") -> None:
        # True, sobald der Server die Spalten von 0.31 nicht kannte
        # (KONTO.md 5.7). Der Selbsttest sagt es dann.
        self.alte_tabelle = False
        werte = server_lesen()
        self.url = (url or werte["url"]).rstrip("/")
        self.schluessel = schluessel or werte["schluessel"]
        self.domaene = (postfach or werte.get("postfach")
                        or SERVER["postfach"]).lstrip("@")

    @property
    def eingerichtet(self) -> bool:
        return bool(self.url and self.schluessel)

    # ---- HTTP ---------------------------------------------------------
    def _rufen(self, weg: str, daten=None, token: str = "",
               methode: str = "", kopf=None) -> Antwort:
        if not self.eingerichtet:
            return schlecht("KEIN SERVER EINGETRAGEN")
        koerper = None
        if daten is not None:
            koerper = json.dumps(daten).encode("utf-8")
        anfrage = urllib.request.Request(
            self.url + weg, data=koerper,
            method=methode or ("POST" if koerper is not None else "GET"))
        anfrage.add_header("apikey", self.schluessel)
        anfrage.add_header("Authorization",
                           "Bearer " + (token or self.schluessel))
        anfrage.add_header("Content-Type", "application/json")
        anfrage.add_header("Accept", "application/json")
        for k, v in (kopf or {}).items():
            anfrage.add_header(k, v)
        try:
            with oeffnen(anfrage, self.url) as antwort:
                roh = antwort.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as fehler:
            try:
                text = fehler.read().decode("utf-8", "replace")
                inhalt = json.loads(text)
                grund = (inhalt.get("msg") or inhalt.get("message")
                         or inhalt.get("error_description") or text)
            except (ValueError, OSError):
                grund = "FEHLER %d" % fehler.code
            return schlecht(str(grund)[:120].upper())
        except (urllib.error.URLError, OSError, ValueError) as fehler:
            zertifikat = tls_fehler(fehler)
            if zertifikat:
                _tls_merken(fehler, self.url)
                return schlecht(zertifikat)
            return schlecht("SERVER NICHT ERREICHBAR (%s)"
                            % str(getattr(fehler, "reason", fehler))[:60])
        if not roh.strip():
            return gut({})
        try:
            return gut(json.loads(roh))
        except ValueError:
            return schlecht("ANTWORT NICHT LESBAR")

    # ---- Konten -------------------------------------------------------
    def _postfach(self, name: str) -> str:
        """Supabase will eine Adresse, das Spiel will einen Namen.

        Angemeldet wird darum mit `<name>@spieler.dustfront`, einer
        Domaene, die es nicht gibt und nie geben wird. Eine echte
        Adresse wird nicht abgefragt: sie waere fuer ein Schulprojekt
        eine Menge personenbezogener Daten, die niemand braucht.

        Welche Domaene es ist, steht in `SERVER["postfach"]` und nicht
        hier - ein Anmeldedienst, der eine erfundene Endung ablehnt,
        soll eine Zeile kosten und keine Suche.
        """
        return "%s@%s" % (name.lower(), self.domaene)

    def anlegen(self, name: str, wort: str) -> Antwort:
        name = name_saeubern(name)
        fehler = name_pruefen(name) or wort_pruefen(wort)
        if fehler:
            return schlecht(fehler)
        antwort = self._rufen("/auth/v1/signup", {
            "email": self._postfach(name), "password": wort,
            "data": {"name": name},
        })
        if not antwort:
            return antwort
        sitzung = self._sitzung_lesen(antwort.daten, name)
        if not sitzung:
            return sitzung
        # Das Profil wird beim Anlegen gleich mit angelegt, damit es
        # spaeter nie den Fall "es gibt noch keines" gibt.
        self._rufen("/rest/v1/profil", {
            "konto": sitzung.daten["kennung"], "name": name,
            "fassung": 0, "werte": {}, "loadouts": [],
        }, token=sitzung.daten["sitzung"],
            kopf={"Prefer": "resolution=merge-duplicates"})
        return sitzung

    def anmelden(self, name: str, wort: str) -> Antwort:
        name = name_saeubern(name)
        antwort = self._rufen("/auth/v1/token?grant_type=password", {
            "email": self._postfach(name), "password": wort,
        })
        if not antwort:
            # Der Server sagt gern genau, was falsch war. Hier nicht:
            # sonst laesst sich abfragen, welche Namen es gibt.
            return schlecht("NAME ODER KENNWORT FALSCH")
        return self._sitzung_lesen(antwort.daten, name)

    def _sitzung_lesen(self, daten, name: str) -> Antwort:
        if not isinstance(daten, dict):
            return schlecht("ANTWORT NICHT LESBAR")
        token = daten.get("access_token")
        nutzer = daten.get("user") or {}
        wer = nutzer.get("id") or (daten.get("id") if "id" in daten else "")
        if not token or not wer:
            # signup ohne Sitzung heisst: der Server will eine Bestaetigung
            # per Post. Fuer dieses Spiel ist das ausgeschaltet, aber wenn
            # jemand ein eigenes Projekt aufsetzt, soll er es erfahren.
            return schlecht("KONTO ANGELEGT, ABER NOCH NICHT BESTÄTIGT")
        return gut({"kennung": str(wer), "name": name, "sitzung": str(token),
                    "erneuern": str(daten.get("refresh_token") or "")})

    def sitzung_pruefen(self, sitzung: str) -> Antwort:
        antwort = self._rufen("/auth/v1/user", token=sitzung)
        if not antwort:
            return antwort
        nutzer = antwort.daten if isinstance(antwort.daten, dict) else {}
        wer = nutzer.get("id")
        if not wer:
            return schlecht("SITZUNG ABGELAUFEN")
        name = ((nutzer.get("user_metadata") or {}).get("name")
                or str(nutzer.get("email", "")).split("@")[0])
        return gut({"kennung": str(wer), "name": name_saeubern(name),
                    "sitzung": sitzung})

    def erneuern(self, marke: str) -> Antwort:
        """Eine abgelaufene Sitzung mit dem Erneuerungstoken auffrischen."""
        antwort = self._rufen("/auth/v1/token?grant_type=refresh_token",
                              {"refresh_token": marke})
        if not antwort:
            return antwort
        return self._sitzung_lesen(antwort.daten, "")

    def abmelden(self, sitzung: str) -> Antwort:
        return self._rufen("/auth/v1/logout", {}, token=sitzung)

    # ---- Freunde (KONTO.md 5.10) --------------------------------------
    def freunde(self, sitzung: str, was: str, **werte) -> Antwort:
        """Eine der Funktionen fuer Freunde rufen. Der Server antwortet mit
        {"ok": ..., "fehler": ...}; ein Nein von ihm ist hier auch eines."""
        antwort = self._rufen("/rest/v1/rpc/" + was, werte, token=sitzung)
        if not antwort:
            return antwort
        if not isinstance(antwort.daten, dict):
            return schlecht("ANTWORT NICHT LESBAR")
        if not antwort.daten.get("ok"):
            return schlecht(str(antwort.daten.get("fehler") or "ABGELEHNT")[:80])
        return antwort

    # ---- Profil -------------------------------------------------------
    def profil_lesen(self, sitzung: str) -> Antwort:
        antwort = self._rufen(
            "/rest/v1/profil?select=fassung,werte,loadouts&limit=1",
            token=sitzung)
        if not antwort:
            return antwort
        zeilen = antwort.daten if isinstance(antwort.daten, list) else []
        if not zeilen:
            return gut({"fassung": 0, "werte": {}, "loadouts": []})
        zeile = zeilen[0]
        return gut({"fassung": int(zeile.get("fassung", 0)),
                    "werte": dict(zeile.get("werte") or {}),
                    "loadouts": list(zeile.get("loadouts") or [])})

    def profil_schreiben(self, sitzung: str, profil: dict) -> Antwort:
        """Nur schreiben, wenn die Fassung noch stimmt.

        Der Filter `fassung=eq.<gelesen>` macht das Ganze: die Zeile
        wird nur veraendert, wenn sie seit dem Lesen niemand angefasst
        hat. Kommt nichts zurueck, war jemand anders schneller - dann
        wird neu gelesen statt blind ueberschrieben.
        """
        erwartet = int(profil.get("fassung", 0))
        antwort = self._rufen(
            "/rest/v1/profil?fassung=eq.%d" % erwartet,
            {"fassung": erwartet + 1,
             "werte": dict(profil.get("werte") or {}),
             "loadouts": list(profil.get("loadouts") or [])},
            token=sitzung, methode="PATCH",
            kopf={"Prefer": "return=representation"})
        if not antwort:
            return antwort
        zeilen = antwort.daten if isinstance(antwort.daten, list) else []
        if not zeilen:
            neu = self.profil_lesen(sitzung)
            return Antwort(False, neu.daten if neu else None,
                           "PROFIL WURDE ZWISCHENDURCH GEÄNDERT")
        zeile = zeilen[0]
        return gut({"fassung": int(zeile.get("fassung", erwartet + 1)),
                    "werte": dict(zeile.get("werte") or {}),
                    "loadouts": list(zeile.get("loadouts") or [])})

    # ---- Zahlen -------------------------------------------------------
    def gefechte_senden(self, sitzung: str, eintraege: list) -> Antwort:
        """Rundenergebnisse hochladen, doppelsicher.

        `resolution=ignore-duplicates` zusammen mit dem eindeutigen
        Index auf (partie, konto) heisst: dieselbe Runde zweimal zu
        schicken aendert nichts. Genau darum darf der Abgleich beliebig
        oft wiederholt werden, ohne dass Zahlen wachsen, die nicht
        sollen.
        """
        if not eintraege:
            return gut({"genommen": []})
        paket = [self._zeile(e) for e in eintraege if isinstance(e, dict)]
        antwort = self._rufen(
            "/rest/v1/gefecht", paket, token=sitzung,
            kopf={"Prefer": "resolution=ignore-duplicates,return=minimal"})
        if not antwort and self._spalte_fehlt(antwort.fehler):
            # Der Server kennt die Spalten von 0.31 noch nicht (KONTO.md
            # 5.7 ist nicht gelaufen). Dann ohne sie - eine Runde ohne
            # Version ist besser als eine, die im Journal festhaengt und
            # alle danach mit aufhaelt. Ob sie abgebrochen war, steht
            # trotzdem drin: in den Werten ("abgebrochen": 1).
            self.alte_tabelle = True
            paket = [{k: v for k, v in z.items() if k not in SPALTEN_031}
                     for z in paket]
            antwort = self._rufen(
                "/rest/v1/gefecht", paket, token=sitzung,
                kopf={"Prefer": "resolution=ignore-duplicates,return=minimal"})
        if not antwort:
            return antwort
        return gut({"genommen": [str(e.get("partie")) for e in eintraege
                                 if isinstance(e, dict) and e.get("partie")]})

    @staticmethod
    def _zeile(e: dict) -> dict:
        """Eine Journalzeile so, wie sie in die Tabelle geht.

        PostgREST will in einem Paket ueberall dieselben Spalten; eine
        alte Zeile aus dem Journal (vor 0.31) hat die neuen nicht. Sie
        bekommt sie, statt das ganze Paket abzulehnen: die Version leer
        ("" heisst "unbekannt"), das Ende "regulaer" - vor 0.31 wurden
        abgebrochene Runden gar nicht gebucht.
        """
        zeile = dict(e)
        zeile.setdefault("version", "")
        zeile.setdefault("ende", "regulaer")
        zeile.setdefault("opfer", [])
        return zeile

    @staticmethod
    def _spalte_fehlt(fehler: str) -> bool:
        """Sagt der Server, dass es eine der neuen Spalten nicht gibt?"""
        text = str(fehler or "").upper()
        return "COLUMN" in text and any(("'%s'" % s.upper()) in text
                                        for s in SPALTEN_031)

    def gefechte_lesen(self, sitzung: str, hoechstens: int = 200) -> Antwort:
        antwort = self._rufen(
            "/rest/v1/gefecht?select=*&order=gespielt.desc&limit=%d" % hoechstens,
            token=sitzung)
        if not antwort:
            return antwort
        zeilen = antwort.daten if isinstance(antwort.daten, list) else []
        return gut({"gefechte": zeilen})


    # ---- Kosmetik -----------------------------------------------------
    def kosmetik_lesen(self, sitzung: str) -> Antwort:
        """Ton und Bild fuer die Blendgranate, so wie die Kontoseite sie
        abgelegt hat (Base64). Leer, wenn es keine Zeile gibt.

        Eine eigene Tabelle und nicht das Profil: das Profil geht bei
        jeder Aenderung eines Loadouts hin und her, und dabei jedes Mal
        eine Viertelmegabyte Ton mitzuschicken waere Verschwendung.
        """
        antwort = self._rufen(
            "/rest/v1/kosmetik?select=blend_ton,blend_bild,music_kit&limit=1",
            token=sitzung)
        if not antwort:
            return antwort
        zeilen = antwort.daten if isinstance(antwort.daten, list) else []
        zeile = zeilen[0] if zeilen and isinstance(zeilen[0], dict) else {}
        return gut({"ton": str(zeile.get("blend_ton") or ""),
                    "bild": str(zeile.get("blend_bild") or ""),
                    "music_kit": str(zeile.get("music_kit") or "")})

    def kosmetik_schreiben(self, sitzung: str, kennung: str, ton: str, bild: str,
                           music_kit: str = "") -> Antwort:
        """Anlegen oder ersetzen in einem (seit 0.34.135, fuer das
        Bearbeiten im Spiel) - derselbe Aufruf wie kosmetikSchreiben der
        Kontoseite."""
        import datetime
        return self._rufen(
            "/rest/v1/kosmetik?on_conflict=konto",
            {"konto": kennung, "blend_ton": ton, "blend_bild": bild, "music_kit": music_kit,
             "geaendert": datetime.datetime.now(datetime.timezone.utc).isoformat()},
            token=sitzung, methode="POST",
            kopf={"Prefer": "resolution=merge-duplicates,return=minimal"})


def waehlen(lokal_erzwingen: bool = False):
    """Die Ablage, die gerade passt.

    Ohne eingetragenen Server wird gar nicht erst gefragt - das Spiel
    laeuft dann vollstaendig lokal und sagt das in der Anmeldemaske.
    """
    if not lokal_erzwingen:
        netz = NetzAblage()
        if netz.eingerichtet:
            return netz
    return LokaleAblage()
