"""
DUSTFRONT - Freunde und Einladungen (seit 0.34.240)
===================================================

Gewuenscht: Online-Features "erstmal nur zum Test". Diese Liste ist darum
zweigeteilt, und man sieht immer, was was ist:

* **Eigene Freunde** traegt man mit ihrem Namen ein. Eine Freundestabelle auf
  dem Server gibt es noch nicht; was sich ueber einen Freund sagen laesst,
  steht in der Serverliste (serverliste.py): haengt dort eine Lobby unter
  seinem Namen, ist er da, und BEITRETEN fuehrt wirklich hin. Sonst weiss das
  Spiel nichts ueber ihn - und behauptet dann auch nicht, er sei offline.
* **Beispielfreunde** (K.FREUNDE["beispiele"]) sind erfunden. Sie wechseln ihren
  Zustand, laden ein und antworten auf Einladungen, damit man die Seite im
  Betrieb sieht. Jede ihrer Zeilen traegt das Schild TEST, und beitreten kann
  man ihnen nicht. Ein Schalter blendet sie aus.

Dieses Modul rechnet nur; die Seite zeichnet freundeseite.py. Ueber das Netz
geht nichts Neues.
"""

from __future__ import annotations

import random

from . import config as K
from . import netz

F = K.FREUNDE

# Zustaende, in der Reihenfolge der Liste. "unbekannt": ein eigener Freund,
# von dem gerade keine Lobby aushaengt.
RANG = {"lobby": 0, "runde": 1, "online": 2, "unbekannt": 3, "offline": 4}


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
             spieler=0, hoechstens=0, lobby=None)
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
    if opt["freunde_beispiele"]:
        raus += [beispiel(n, jetzt) for n in F["beispiele"]]
    # Echte vor erfundenen, darin nach Zustand und Name.
    return sorted(raus, key=lambda e: (e["test"], RANG[e["zustand"]], e["name"]))


def zustand_text(e: dict) -> str:
    z = e["zustand"]
    if z == "lobby":
        return "IN DER LOBBY %d/%d" % (e["spieler"], e["hoechstens"])
    if z == "runde":
        return " ".join(t for t in ("IN RUNDE %d/%d" % (e["spieler"], e["hoechstens"]),
                                    e["modus"], e["karte"]) if t).upper()
    return {"online": "ONLINE", "offline": "OFFLINE"}.get(z, "KEINE OFFENE LOBBY")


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
# Einladungen
# ══════════════════════════════════════════════════════════════════

class Einladungen:
    """Was diese Sitzung an Einladungen kennt. Bisher nur von und an
    Beispielfreunde: fuer echte fehlt der Weg ueber den Server."""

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
