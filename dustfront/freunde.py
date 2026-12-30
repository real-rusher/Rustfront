"""
DUSTFRONT - Freunde und Einladungen (seit 0.34.240)
===================================================

**Angemeldet** laeuft alles ueber den Server des Kontos (seit 0.34.253,
docs/KONTO.md 5.10): Anfragen, Zusagen, wer gerade da ist, und Einladungen in
die eigene Lobby. `Dienst` fragt alle K.FREUNDE["abruf"] Sekunden nach und sagt
dabei zugleich, dass man selbst da ist. Jede Anfrage laeuft in einem eigenen
Faden, das Spiel wartet nie.

**Ohne Anmeldung** (oder wenn der Server die Tabellen nicht hat) bleibt es bei
der Liste von 0.34.240: man traegt Namen ein, und haengt unter einem davon eine
Lobby in der Serverliste, ist er da. Sonst weiss das Spiel nichts ueber ihn -
und behauptet dann auch nicht, er sei offline. Dazu gibt es dort und im
Testmodus **Beispielfreunde** (K.FREUNDE["beispiele"]): erfunden, mit dem
Schild TEST, und beitreten kann man ihnen nicht. Ein Schalter blendet sie aus.

Was vom Server kommt, haben andere Spieler geschrieben: Codes gehen durch
`online.code_lesen`, Namen durch `_schild`. Die Seite zeichnet freundeseite.py.
"""

from __future__ import annotations

import random
import sys

from . import config as K
from . import netz
from . import serverliste

F = K.FREUNDE

# Zustaende, in der Reihenfolge der Liste. "unbekannt": ein eigener Freund,
# von dem gerade keine Lobby aushaengt.
# Vom Server kommen dazu: "gestellt" (Anfrage ohne Antwort) und "lokal" (hier
# eingetragen, aber noch nicht angefragt).
RANG = {"lobby": 0, "runde": 1, "online": 2, "unbekannt": 3, "offline": 4, "gestellt": 5, "lokal": 6}


# ══════════════════════════════════════════════════════════════════
# Die eigene Liste
# ══════════════════════════════════════════════════════════════════

def namen(opt) -> list:
    """Die eingetragenen Freunde, gesaeubert und ohne Doppelte."""
    raus = []
    for teil in str(opt["freunde"] or "").split(","):
        name = netz.name_saeubern(teil) if teil.strip() else ""
        if name and name not in raus:
            raus.append(name)
    return raus[:F["hoechstens"]]


def hinzufuegen(opt, eingabe: str, ich: str = "") -> str:
    """Traegt einen Freund ein. Gibt "" zurueck oder den Grund, warum nicht."""
    if not any(c.isalnum() for c in eingabe or ""):
        return "GIB ZUERST EINEN NAMEN EIN"
    name = netz.name_saeubern(eingabe)
    liste = namen(opt)
    if name == ich:
        return "DAS BIST DU SELBST"
    if name in liste:
        return "%s STEHT SCHON IN DER LISTE" % name
    if len(liste) >= F["hoechstens"]:
        return "MEHR ALS %d FREUNDE GEHEN NICHT" % F["hoechstens"]
    opt["freunde"] = ",".join(liste + [name])
    return ""


def entfernen(opt, name: str) -> None:
    opt["freunde"] = ",".join(n for n in namen(opt) if n != name)


# ══════════════════════════════════════════════════════════════════
# Wer macht gerade was
# ══════════════════════════════════════════════════════════════════

def _eintrag(name: str, zustand: str, test: bool, **mehr) -> dict:
    e = dict(name=name, zustand=zustand, test=test, modus="", karte="",
             spieler=0, hoechstens=0, lobby=None, konto="", wo="")
    e.update(mehr)
    return e


def beispiel(name: str, jetzt: float) -> dict:
    """Was ein Beispielfreund gerade tut: aus Name und Uhrzeit gewuerfelt, also
    bei jedem Oeffnen der Seite gleich, bis der Takt um ist."""
    nr = F["beispiele"].index(name)
    rnd = random.Random("%s %d" % (name, int(jetzt / F["takt"])))
    # Die ersten drei haben feste Rollen: so zeigt die Seite immer jeden Fall.
    zustand = ("lobby", "runde", "online")[nr] if nr < 3 else rnd.choice(("online", "offline", "runde"))
    if zustand in ("online", "offline"):
        return _eintrag(name, zustand, True)
    modi = sorted(m for m in K.MODI if not K.MODI[m].get("lobby"))
    platz = K.NETZ["hoechstens"] + 1
    return _eintrag(name, zustand, True, modus=K.MODI[rnd.choice(modi)]["name"],
                    spieler=rnd.randint(2, platz - 1), hoechstens=platz)


def liste(opt, lobbys: list, jetzt: float) -> list:
    """Alle Freunde, die man gerade besuchen kann zuerst. `lobbys` kommt aus
    serverliste.Suche."""
    nach_name = {}
    for e in lobbys:
        # Die neueste Zeile zuerst (so sortiert der Server): sie gilt.
        nach_name.setdefault(e["name"], e)
    raus = []
    for name in namen(opt):
        e = nach_name.get(name)
        if e is None:
            raus.append(_eintrag(name, "unbekannt", False))
        else:
            raus.append(_eintrag(name, "lobby" if e["lobby"] else "runde", False, modus=e["modus"],
                                 karte=e["karte"], spieler=e["spieler"],
                                 hoechstens=e["hoechstens"], lobby=e))
    return sortiert(raus + beispiele(opt, jetzt))


def beispiele(opt, jetzt: float) -> list:
    return [beispiel(n, jetzt) for n in F["beispiele"]] if opt["freunde_beispiele"] else []


def sortiert(eintraege: list) -> list:
    """Echte vor erfundenen, darin nach Zustand und Name."""
    return sorted(eintraege, key=lambda e: (e["test"], RANG[e["zustand"]], e["name"]))


def zustand_text(e: dict) -> str:
    z = e["zustand"]
    if z == "lobby":
        return "IN DER LOBBY %d/%d" % (e["spieler"], e["hoechstens"])
    if z == "runde":
        return " ".join(t for t in ("IN RUNDE %d/%d" % (e["spieler"], e["hoechstens"]),
                                    e["modus"], e["karte"]) if t).upper()
    if z == "online" and e["wo"]:
        return "IN EINER LOBBY" if e["wo"] == "lobby" else "IN EINER RUNDE"
    return {"online": "ONLINE", "offline": "OFFLINE", "gestellt": "ANFRAGE GESCHICKT",
            "lokal": "NOCH NICHT ANGEFRAGT", "anfrage": "WILL BEFREUNDET SEIN",
            "einladung": "LÄDT DICH EIN"}.get(z, "KEINE OFFENE LOBBY")


def hindernis(e: dict) -> str:
    """Warum man einem Freund gerade nicht beitreten kann ("" = es geht)."""
    lobby = e["lobby"]
    if lobby is None:
        return ""
    if lobby["version"] != K.VERSION:
        return "VERSION %s" % (lobby["version"] or "ALT")
    if lobby["spieler"] >= lobby["hoechstens"]:
        return "VOLL"
    return ""


# ══════════════════════════════════════════════════════════════════
# Vom Server (KONTO.md 5.10)
# ══════════════════════════════════════════════════════════════════

def _schild(name) -> str:
    """Ein fremder Kontoname, so dass ihn die Schrift zeigen kann."""
    return "".join(c for c in str(name or "").upper() if c.isalnum() and c.isascii() or c in "-_")[:24] or "?"


def _zeilen(stand: dict, was: str) -> list:
    roh = stand.get(was)
    return [z for z in roh if isinstance(z, dict) and z.get("konto")] if isinstance(roh, list) else []


def vom_server(stand: dict, opt) -> list:
    """Freunde, gestellte Anfragen und was hier nur eingetragen ist."""
    raus = []
    for z in _zeilen(stand, "freunde"):
        lobby = serverliste.eintrag_aus_zeile(z.get("lobby"))
        mehr = dict(konto=str(z["konto"]), wo=str(z.get("wo") or "") if z.get("da") else "")
        if lobby is not None:
            zustand = "lobby" if lobby["lobby"] else "runde"
            mehr.update(modus=lobby["modus"], karte=lobby["karte"], spieler=lobby["spieler"],
                        hoechstens=lobby["hoechstens"], lobby=lobby)
        else:
            zustand = "online" if z.get("da") else "offline"
        raus.append(_eintrag(_schild(z.get("name")), zustand, False, **mehr))
    for z in _zeilen(stand, "gestellt"):
        raus.append(_eintrag(_schild(z.get("name")), "gestellt", False, konto=str(z["konto"])))
    # Die Liste von frueher: angefragt wird nur, wen man selbst anklickt.
    # Eingetragene Namen sind auf `namenslaenge` gekuerzt, Kontonamen nicht.
    da = {e["name"][:K.NETZ["namenslaenge"]] for e in raus}
    return raus + [_eintrag(n, "lokal", False) for n in namen(opt) if n not in da]


def post(stand: dict) -> list:
    """Einladungen und Freundschaftsanfragen, die auf eine Antwort warten."""
    from . import online
    raus = []
    for z in _zeilen(stand, "einladungen"):
        code = online.code_lesen(str(z.get("code") or ""))
        if code:
            raus.append(_eintrag(_schild(z.get("name")), "einladung", False, konto=str(z["konto"]),
                                 lobby=dict(adresse=code, version=str(z.get("version") or "")[:16], spieler=0,
                                            hoechstens=1, passwort=False, zeit=z.get("zeit"))))
    return raus + [_eintrag(_schild(z.get("name")), "anfrage", False, konto=str(z["konto"]))
                   for z in _zeilen(stand, "anfragen")]


def wo(app) -> str:
    """Was Freunde ueber einen erfahren: in einer Lobby, in einer Runde, oder
    nur, dass man da ist. Der Testmodus ist keine Runde."""
    test = getattr(sys.modules.get("dustfront.testmodus"), "Testmodus", ())
    for szene in reversed(app.stapel):
        lobby = getattr(szene, "in_lobby", None)
        if lobby is not None and not isinstance(szene, test):
            return "lobby" if lobby else "runde"
    return ""


class Dienst:
    """Haelt den Stand vom Server und schickt, was man anklickt."""

    def __init__(self, app) -> None:
        self.app = app
        self.seite = None                # die offene Seite FREUNDE, sonst None
        self._auftrag = serverliste._Auftrag()
        self._leeren("")

    def _leeren(self, kennung: str) -> None:
        self._kennung = kennung
        self.stand = None                # die letzte Antwort von freunde_stand
        self.fehler = ""
        self.fehlt = False               # der Server hat die Tabellen nicht
        self._rest = 0.0
        self._schlange = []              # (was, Werte, Satz danach)
        self._gesehen = set()            # was schon gemeldet wurde

    @property
    def aktiv(self) -> bool:
        """Laufen Freunde ueber den Server? Sonst gilt die Liste von 0.34.240."""
        return serverliste.angemeldet_mit_server(self.app) and not self.fehlt

    def sagen(self, text: str) -> None:
        if self.seite is not None:
            self.seite.sagen(text, 5.0)
        else:
            self.app.ansagen(text, 5.0)

    # ---- Was man anklickt ---------------------------------------------
    def _schicken(self, was: str, danach: str, **werte) -> None:
        if len(self._schlange) < 10:
            self._schlange.append((was, werte, danach))

    def anfragen(self, name: str) -> None:
        self._schicken("freund_anfragen", name, p_name=name)

    def antworten(self, konto: str, ja: bool) -> None:
        self._raus("anfragen", konto)
        self._schicken("freund_antworten", "IHR SEID JETZT FREUNDE" if ja else "", p_konto=konto, p_ja=ja)

    def entfernen(self, konto: str) -> None:
        self._raus("freunde", konto)
        self._raus("gestellt", konto)
        self._schicken("freund_entfernen", "", p_konto=konto)

    def einladen(self, konto: str, code: str) -> None:
        self._schicken("freund_einladen", "EINLADUNG GESCHICKT", p_konto=konto, p_code=code,
                       p_version=K.VERSION)

    def einladung_weg(self, konto: str) -> None:
        self._raus("einladungen", konto)
        self._schicken("freund_einladen", "", p_konto=konto, p_code="", p_version="")

    def _raus(self, was: str, konto: str) -> None:
        # Gleich aus dem Bild; die naechste Antwort des Servers bestaetigt es.
        if self.stand is not None:
            self.stand[was] = [z for z in _zeilen(self.stand, was) if str(z["konto"]) != konto]

    # ---- Ablauf -------------------------------------------------------
    def schritt(self, dt: float) -> None:
        konto = getattr(self.app, "_konto", None)
        kennung = konto.kennung if serverliste.angemeldet_mit_server(self.app) else ""
        if kennung != self._kennung:
            self._leeren(kennung)
        a = self._auftrag
        if a.ergebnis is not None and not a.laeuft:
            (wer, was, werte, danach), antwort = a.ergebnis
            a.ergebnis = None
            if wer == self._kennung:
                self._fertig(konto, was, werte, danach, antwort)
        self._rest -= dt
        if self.seite is not None:
            self._rest = min(self._rest, F["abruf_seite"])
        if not kennung or a.laeuft or konto.marke_kommt or self.fehlt and self._rest > 0.0:
            return
        if self._schlange:
            auftrag = self._schlange.pop(0)
            self._rest = 0.0             # danach gleich den neuen Stand holen
        elif self._rest <= 0.0:
            auftrag = ("freunde_stand", dict(p_wo=wo(self.app)), "")
            self._rest = F["abruf"]
        else:
            return
        self._starten(konto, kennung, *auftrag)

    def _starten(self, konto, kennung: str, was: str, werte: dict, danach: str) -> None:
        token, ablage = konto.sitzung, konto.ablage
        kopf = (kennung, was, werte, danach)

        def arbeit():
            from .ablage import schlecht
            try:
                return kopf, ablage.freunde(token, was, **werte)
            except Exception as fehler:          # noqa: BLE001  nie das Spiel stoeren
                return kopf, schlecht(str(fehler)[:80].upper())

        self._auftrag.starten(arbeit)

    def _fertig(self, konto, was: str, werte: dict, danach: str, antwort) -> None:
        if not antwort and konto.abgelaufen(antwort.fehler):
            if konto.erneuern_marke:
                # Wird gerade erneuert (marke_kommt), danach geht es weiter.
                self._rest = 0.0
                if was != "freunde_stand":
                    self._schlange.insert(0, (was, werte, danach))
            else:
                self.fehler = "ANMELDUNG ABGELAUFEN - MELDE DICH NEU AN"
                if was != "freunde_stand":
                    self.sagen(self.fehler)
            return
        if was == "freunde_stand":
            if antwort:
                self.stand, self.fehler, self.fehlt = antwort.daten, "", False
                self._melden()
                return
            self.fehler = antwort.fehler
            if serverliste._nicht_eingerichtet(antwort.fehler):
                self.fehlt, self._rest = True, 600.0
            return
        if not antwort:
            self.sagen(antwort.fehler)
            return
        if was == "freund_anfragen":
            entfernen(self.app.opt, danach.upper()[:K.NETZ["namenslaenge"]])
            self.app.opt.speichern()
            danach = ("IHR SEID JETZT FREUNDE" if antwort.daten.get("stand") == "freunde"
                      else "ANFRAGE AN %s GESCHICKT" % _schild(danach))
        if danach:
            self.sagen(danach)

    def _melden(self) -> None:
        """Neues in der Post einmal ansagen, egal, wo man gerade ist."""
        for e in post(self.stand):
            marke = (e["zustand"], e["konto"], (e["lobby"] or {}).get("zeit"))
            if marke in self._gesehen:
                continue
            self._gesehen.add(marke)
            self.sagen("%s %s" % (e["name"], zustand_text(e)))


# ══════════════════════════════════════════════════════════════════
# Einladungen
# ══════════════════════════════════════════════════════════════════

class Einladungen:
    """Was diese Sitzung an Einladungen kennt. Nur von und an
    Beispielfreunde; echte laufen ueber `Dienst`."""

    def __init__(self) -> None:
        self.erledigt = set()            # (Name, Takt): angenommen oder abgelehnt
        self.offen = {}                  # Name -> Sekunden bis zur Antwort
        self._rnd = random.Random()

    def eingang(self, opt, jetzt: float) -> list:
        """Wer einen gerade einlaedt: die Beispielfreunde mit fester Lobby oder Runde."""
        if not opt["freunde_beispiele"]:
            return []
        takt = int(jetzt / F["takt"])
        return [beispiel(n, jetzt) for n in F["beispiele"][:2] if (n, takt) not in self.erledigt]

    def erledigen(self, name: str, jetzt: float) -> None:
        self.erledigt.add((name, int(jetzt / F["takt"])))

    def schicken(self, name: str) -> None:
        self.offen.setdefault(name, self._rnd.uniform(*F["antwort"]))

    def schritt(self, dt: float) -> list:
        """Laeuft mit. Gibt [(Name, kommt er)] zurueck, sobald jemand antwortet."""
        antworten = []
        for name in list(self.offen):
            self.offen[name] -= dt
            if self.offen[name] <= 0.0:
                del self.offen[name]
                antworten.append((name, self._rnd.random() < 0.6))
        return antworten


SITZUNG = Einladungen()
