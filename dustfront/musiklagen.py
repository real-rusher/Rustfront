"""
DUSTFRONT - Musiklagen: in welcher Situation ist man gerade? (seit 0.34.230)
============================================================================

Fuer die eigene Musik (musikspieler.py): je Bild fragt musik.aus_app die
oberste Szene, welche Lagen (K.MUSIK_LAGEN) gerade gelten. Gelten mehrere,
spielt der Spieler die mit dem hoechsten Rang, die auch Musik hat.

Ein Gefecht meldet mehrere zugleich, z. B. {"boss", "kampf", "erkunden"}:
hat der Boss keine eigene Musik, laeuft eben die zum Kampf. Wie es zu einer
Lage kommt, steht je Funktion. Alles hier liest nur und gilt beim Gastgeber
wie beim Gast gleich (nur, was beide wissen) - die Musik spielt jeder fuer
sich, im Netz aendert sich nichts.
"""

from __future__ import annotations

import time

from . import config as K

LAGEN = {l["kennung"]: l for l in K.MUSIK_LAGEN}
_E = K.MUSIK_EIGEN


def rang(kennung: str) -> int:
    l = LAGEN.get(kennung)
    return int(l["rang"]) if l else -1


# ---- Ereignisse aus Ansagen und Funkbildern --------------------------------------
# Funkbild -> Lage. Das Funkbild selbst kann abgeschaltet sein; gemerkt wird
# es trotzdem (sequenz_teil.funkbild ruft funk_merken vor allem anderen).
FUNK_LAGE = {"letzte_welle": "letzte_welle", "durchbruch": "durchbruch", "kolonne": "kolonne",
             "heli_ruf": "evakuierung", "heli_da": "evakuierung", "mech_da": "mech"}


def funk_merken(szene, kennung: str) -> None:
    lage = FUNK_LAGE.get(kennung)
    if lage:
        szene.__dict__.setdefault("_musik_funk", {})[lage] = time.monotonic()


def _ereignisse(g, jetzt: float) -> set:
    raus = set()
    for lage, seit in (g.__dict__.get("_musik_funk") or {}).items():
        dauer = _E["ereignis_dauer"].get(lage)
        if dauer is None or jetzt - seit <= dauer:
            raus.add(lage)
    return raus


# ---- Gefecht --------------------------------------------------------------------
def gefecht_lagen(g) -> set:
    """Alles, was in einem Gefecht (mehrspieler.Gefecht, auch im Testmodus)
    gerade gilt."""
    if getattr(g, "in_lobby", False):
        return {"lobby"}
    # Vor der Runde: die Szene laeuft, oder man wartet auf die anderen.
    if getattr(g, "_sz_art", "") == "auftakt" or getattr(g, "auftakt", None) is not None:
        return {"auftakt"}
    if getattr(g, "vorbei", False):
        return {_ende_lage(g)}
    lagen = {"erkunden"}
    ich = getattr(g, "ich", None)
    staerke = 0.0
    try:
        wert = g.musik_staerke()
        staerke = float(wert) if wert is not None else 0.0
    except Exception:           # noqa: BLE001  ohne Welt (gerade im Aufbau): ruhig
        staerke = 0.0
    if staerke >= _E["spannung_ab"]:
        lagen.add("spannung")
    if staerke >= _E["kampf_ab"]:
        lagen.add("kampf")
    if staerke >= _E["heftig_ab"]:
        lagen.add("heftig")
    if ich is not None:
        if not getattr(ich, "lebt", True):
            lagen.add("tot")
        elif getattr(ich, "am_boden", False):
            lagen.add("am_boden")
        if getattr(ich, "im_fahrzeug", False):
            lagen.add(_fahrzeug_lage(g, ich))
    try:
        if g._funk_boss():
            lagen.add("boss")
        if g._funk_letzter():
            lagen.add("letzter")
    except Exception:           # noqa: BLE001
        pass
    if getattr(g, "atomschlaege", None):
        lagen.add("atomschlag")
    if _schlussphase(g):
        lagen.add("schlussphase")
    lagen |= _ereignisse(g, time.monotonic())
    return lagen


def _fahrzeug_lage(g, ich) -> str:
    try:
        heli, _platz = g._luft_sitz(ich)
    except Exception:           # noqa: BLE001
        heli = None
    if heli is not None and (getattr(heli, "luft", False) or getattr(heli, "in_der_luft", False)):
        return "luft"
    return "fahrzeug"


def _schlussphase(g) -> bool:
    if getattr(g, "ende_art", "") != "zeit":
        return False
    try:
        if not g._uhr_laeuft():
            return False
    except Exception:           # noqa: BLE001
        return False
    rest = float(getattr(g, "rest", 0.0) or 0.0)
    return 0.0 < rest <= _E["schluss_s"]


def _ende_lage(g) -> str:
    """Nach der Runde: was die Schlussszene zeigt, sonst dasselbe, was sie
    zeigen wuerde (sequenz_teil._ende_auswahl, ohne den Zufall)."""
    if getattr(g, "_sz_art", "") == "ende" and getattr(g, "_sz", None) is not None:
        try:
            from . import sequenz
            d = sequenz.SZENEN.get(g._sz.kennung)
            gruppe = d.gruppe if d is not None else ""
        except Exception:       # noqa: BLE001
            gruppe = ""
        if gruppe in ("sieg", "niederlage", "podest"):
            return gruppe
        if gruppe == "remis":
            return "unentschieden"
    try:
        mit_teams = bool(getattr(g, "mit_teams", False))
        regeln = getattr(g, "regeln", {}) or {}
        if not mit_teams and not regeln.get("revive") and not regeln.get("koop"):
            return "sieg" if g._ich_gewonnen() else "rundenende"
        if mit_teams and getattr(g, "sieger_team", -1) < 0:
            return "unentschieden"
        return "sieg" if g._ich_gewonnen() else "niederlage"
    except Exception:           # noqa: BLE001
        return "rundenende"


# ---- Einzelspieler --------------------------------------------------------------
def spiel_lagen(s) -> set:
    """Der Einzelspieler (play.Spiel): Grundstimmung nach Feinden in der
    Naehe und Treffern, dazu AUSGESCHIEDEN."""
    held = getattr(s, "held", None)
    welt = getattr(s, "welt", None)
    lagen = {"erkunden"}
    if held is None or welt is None:
        return lagen
    if not getattr(held, "lebt", True):
        return lagen | {"tot"}
    jetzt = time.monotonic()
    m = s.__dict__.setdefault("_musik", {"wert": 0.0, "zeit": jetzt, "leben": held.leben, "nah": 0.0, "zaehl": -1})
    dt = max(0.0, min(0.5, jetzt - m["zeit"]))
    m["zeit"] = jetzt
    anstoss = 0.5 * dt if getattr(held, "feuert", False) else 0.0
    if held.leben < m["leben"] - 0.5:
        anstoss += 0.25
    m["leben"] = held.leben
    if int(jetzt * 2) != m["zaehl"]:
        m["zaehl"] = int(jetzt * 2)
        feinde = 0
        try:
            for x in welt.nahe(held.pos, 360, held.ebene):
                if x is not held and getattr(x, "lebt", False) and getattr(x, "fraktion", "") not in ("", getattr(held, "fraktion", "")):
                    feinde += 1
        except Exception:       # noqa: BLE001
            feinde = 0
        m["nah"] = min(1.0, feinde / 6.0)
    m["wert"] = max(m["nah"] * 0.6, min(1.0, m["wert"] + anstoss - dt * 0.09))
    if m["wert"] >= _E["spannung_ab"]:
        lagen.add("spannung")
    if m["wert"] >= _E["kampf_ab"]:
        lagen.add("kampf")
    if m["wert"] >= _E["heftig_ab"]:
        lagen.add("heftig")
    return lagen


# ---- Was gerade oben liegt -----------------------------------------------------
def aus_stapel(stapel) -> set:
    """Die Lagen fuer den Szenenstapel der App (oben zuletzt)."""
    if not stapel:
        return {"hauptmenue"}
    oben = stapel[-1]
    eigene = getattr(oben, "musik_lagen", None)
    if callable(eigene):
        try:
            return set(eigene())
        except Exception:       # noqa: BLE001  das Studio oder eine Szene im Umbau
            return set()
    spiel = _spiel_im_stapel(stapel)
    if spiel is not None and spiel is not oben:
        # Ein Menue ueber dem Gefecht (Esc, Inventar, Einstellungen daraus).
        name = type(oben).__name__
        if name in ("Inventar",):
            return _lagen_von(spiel)
        return _lagen_von(spiel) | {"pause"}
    if spiel is not None:
        return _lagen_von(spiel)
    return {_menue_lage(oben)}


def _spiel_im_stapel(stapel):
    for szene in reversed(stapel):
        if hasattr(szene, "kaempfer") and hasattr(szene, "welt"):
            return szene
        if type(szene).__name__ == "Spiel" and hasattr(szene, "held"):
            return szene
    return None


def _lagen_von(spiel) -> set:
    # Laeuft in jedem Bild; ein halb aufgebautes Gefecht darf hier nie das
    # Spiel umwerfen - dann gilt eben die ruhige Lage.
    try:
        if hasattr(spiel, "kaempfer"):
            return gefecht_lagen(spiel)
        return spiel_lagen(spiel)
    except Exception:           # noqa: BLE001
        return {"erkunden"}


def _menue_lage(oben) -> str:
    name = type(oben).__name__
    if name == "Shop":
        return "shop"
    if name == "KinoSeite":
        return "kino"
    if name == "Kino":
        if getattr(oben, "taste_beendet", False):
            return "leerlauf"
        liste = getattr(getattr(oben, "abspieler", None), "liste", None) or []
        if list(liste) == ["vorspann"]:
            return "vorspann"
        return "kino"
    if name in ("Einstellungen", "Ausruestung", "Anmeldung"):
        return "einstellungen"
    return "hauptmenue"


def funk_laeuft(stapel) -> bool:
    """Laeuft im Gefecht gerade ein Funkbild? Dann wird die Musik leiser."""
    spiel = _spiel_im_stapel(stapel or ())
    return spiel is not None and getattr(spiel, "_fb", None) is not None


def hoechste(lagen, mit_musik=None) -> str:
    """Die Lage mit dem hoechsten Rang - unter denen in `mit_musik`, wenn
    gegeben (sonst unter allen). "" ohne."""
    kandidaten = [l for l in lagen if l in LAGEN and (mit_musik is None or l in mit_musik)]
    if not kandidaten:
        return ""
    return max(kandidaten, key=lambda l: (rang(l), l))


# ---- Fuers Studio ---------------------------------------------------------------
# Die Stufen der Grundstimmung: wer KAMPF hat, hat im Spiel auch SPANNUNG und
# ERKUNDEN - fehlt KAMPF die Musik, klingt also die naechste darunter.
_STUFEN = ("erkunden", "spannung", "kampf", "heftig")


def beispiel_lagen(kennung: str) -> set:
    """Was im Spiel zugleich gilt, wenn diese Lage dran ist - damit das Studio
    auch zeigt, was klingt, solange die Lage selbst noch keine Musik hat."""
    l = LAGEN.get(kennung)
    if l is None:
        return set()
    if kennung in _STUFEN:
        return set(_STUFEN[:_STUFEN.index(kennung) + 1])
    if l["gruppe"] in ("gefecht", "ereignis"):
        if kennung in ("am_boden", "tot", "kolonne", "fahrzeug", "luft"):
            return {kennung, "erkunden"}
        return {kennung, "kampf", "spannung", "erkunden"}
    if kennung == "pause":
        return {"pause", "erkunden"}
    return {kennung}


def darunter(kennung: str, mit_musik) -> str:
    """Was klingt, wenn diese Lage endet (oder keine Musik hat)."""
    rest = beispiel_lagen(kennung) - {kennung}
    if not rest and LAGEN.get(kennung, {}).get("gruppe") in ("runde", "ende"):
        rest = {"erkunden"} if kennung in ("auftakt", "pause") else {"hauptmenue"}
    return hoechste(rest, mit_musik)


def anzeige(g) -> str:
    """Eine Zeile fuer den Testmodus: die hoechste Lage, die gerade gilt, und
    was davon wirklich klingt (seit 0.34.230)."""
    lagen = _lagen_von(g)
    oben = hoechste(lagen)
    text = "MUSIK %s" % (LAGEN[oben]["titel"] if oben else "-")
    from . import musikspieler
    sp = musikspieler.SPIELER
    if sp is not None and sp.lage and sp.lage in LAGEN and sp.lage != oben:
        text += " (KLINGT: %s)" % LAGEN[sp.lage]["titel"]
    return text
