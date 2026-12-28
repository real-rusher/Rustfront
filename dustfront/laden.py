"""
DUSTFRONT - Der Demo-Shop (seit 0.34.224)
=========================================

Gewuenscht: ein Shop "wie in Spielen, wo man wirklich mit Echtgeld was kaufen
kann" - mit Guthaben, einer Seite zum Aufladen und einer Kasse -,
aber "halt nur als Demo". Darum gilt hier:

* **Es gibt keine Bezahlung.** Kein Feld fuer eine Karte, ein Konto oder eine
  Adresse, keine Verbindung zu irgendeinem Anbieter. Die Kasse endet mit einem
  Satz, der das sagt. Der Hinweis steht auf jeder Seite des Shops.
* **Nur Aussehen.** Keine Ware aendert Schaden, Tempo, Sicht oder Deckung.
* **Nichts wird ausgelost, nichts laeuft ab.** Was es kostet, steht dran.
* **Coins** verdient man (seit 0.34.236) mit jeder zu Ende gespielten Runde,
  im Mehrspieler wie allein (`verdienst`). Wer abbricht, bekommt nichts. Dazu
  gibt es einen Gutscheincode zum Testen (`einloesen`), auf der Seite, auf der
  sonst die Bezahlung kaeme; im Code steht nur eine Pruefsumme davon.

Dieses Modul kennt die Waren und rechnet; die Seiten zeichnet ladenseite.py.

Abgelegt wird alles in den Einstellungen und wandert mit dem Konto
(einstellungen.KONTO_WERTE): `guthaben` (Coins), `gekauft` (Kennungen, mit
Komma getrennt) und was angelegt ist - `aussehen` fuer die Figur wie bisher,
dazu `zier_spur`, `zier_lack`, `zier_auftritt`, `zier_titel`.

Ueber das Netz geht nur, was angelegt ist ("zr", vier Kennungen), und jede
Seite nimmt nur an, was in K.LADEN steht (`zier_saeubern`).
"""

from __future__ import annotations

import hashlib

from . import bestenliste
from . import config as K
from .font import SCHRIFT

L = K.LADEN
WAREN = L["waren"]
PAKETE = L["pakete"]

# Art der Ware -> (Einstellung, in der sie angelegt wird, Name der Art).
ARTEN = {
    "figur": ("aussehen", "FIGUR"),
    "spur": ("zier_spur", "LEUCHTSPUR"),
    "kapsel": ("zier_lack", "KAPSELLACK"),
    "auftritt": ("zier_auftritt", "AUFTRITT"),
    "titel": ("zier_titel", "TITEL"),
}
# Reihenfolge der vier Kennungen in "zr".
ZIER = ("spur", "kapsel", "auftritt", "titel")


# ══════════════════════════════════════════════════════════════════
# Waren
# ══════════════════════════════════════════════════════════════════

def ware(kennung: str) -> dict:
    """Eine Ware oder ein Paket ({} wenn es sie nicht gibt)."""
    return WAREN.get(kennung) or PAKETE.get(kennung) or {}


def ist_paket(kennung: str) -> bool:
    return kennung in PAKETE


def waren_der_art(art: str) -> list:
    """Alle Kennungen einer Art, das Wertvollste zuerst."""
    if art == "paket":
        return sorted(PAKETE, key=lambda i: (-PAKETE[i]["stufe"], PAKETE[i]["name"]))
    return sorted((i for i, w in WAREN.items() if w["art"] == art),
                  key=lambda i: (-WAREN[i]["stufe"], -WAREN[i]["preis"], WAREN[i]["name"]))


def stufe(kennung: str) -> dict:
    """Name und Farbe der Seltenheit."""
    alle = K.SELTENHEIT
    return alle[max(0, min(len(alle) - 1, int(ware(kennung).get("stufe", 0))))]


def geld(cent: int) -> str:
    """1499 -> "14,99 $", mit Punkt bei Tausendern - nur noch an der Kasse."""
    cent = int(cent)
    vz = "-" if cent < 0 else ""
    ganz, rest = divmod(abs(cent), 100)
    text = "%d" % ganz
    if ganz >= 1000:
        text = "%d.%03d" % divmod(ganz, 1000)
    return "%s%s,%02d %s" % (vz, text, rest, L["waehrung"])


def coins(anzahl: int, wort: bool = True) -> str:
    """1499 -> "1.499 COINS"."""
    text = "{:,}".format(int(anzahl)).replace(",", ".")
    return text + (" COIN" if int(anzahl) == 1 else " COINS") if wort else text


# ══════════════════════════════════════════════════════════════════
# Besitz und Guthaben (opt: einstellungen.Einstellungen)
# ══════════════════════════════════════════════════════════════════

def guthaben(opt) -> int:
    try:
        return max(0, min(L["guthaben_max"], int(opt["guthaben"])))
    except (KeyError, TypeError, ValueError):
        return 0


def besitz(opt) -> list:
    """Was gekauft ist, in der Reihenfolge des Kaufs - nur, was es gibt."""
    try:
        roh = str(opt["gekauft"] or "")
    except (KeyError, TypeError):
        return []
    raus = []
    for i in roh.split(","):
        if i in WAREN and i not in raus:
            raus.append(i)
    return raus


def hat(opt, kennung: str) -> bool:
    """Gehoert einem die Ware? Ein Paket gehoert einem, wenn alles darin es tut."""
    da = besitz(opt)
    if ist_paket(kennung):
        return all(i in da for i in PAKETE[kennung]["inhalt"])
    return kennung in da


def preis(opt, kennung: str) -> int:
    """Was es jetzt kostet, in Coins. Bei einem Paket nur, was noch fehlt."""
    if not ist_paket(kennung):
        return int(WAREN.get(kennung, {}).get("preis", 0))
    p = PAKETE[kennung]
    da = besitz(opt)
    offen = sum(WAREN[i]["preis"] for i in p["inhalt"] if i not in da)
    # Auf volle Cent, dann auf ,x9 abgerundet: krumme Preise sehen nach Fehler aus.
    cent = int(offen * (100 - p["rabatt"]) / 100.0)
    return max(9, cent // 10 * 10 - 1) if offen else 0


def einzelpreis(kennung: str) -> int:
    """Was der Inhalt eines Pakets einzeln kostet."""
    return sum(WAREN[i]["preis"] for i in PAKETE.get(kennung, {}).get("inhalt", ()))


def kaufen(opt, kennung: str) -> str:
    """Kaufen. Leer, wenn es geklappt hat, sonst warum nicht:
    "unbekannt", "schon" oder "guthaben"."""
    if not ware(kennung):
        return "unbekannt"
    if hat(opt, kennung):
        return "schon"
    kostet = preis(opt, kennung)
    if guthaben(opt) < kostet:
        return "guthaben"
    da = besitz(opt)
    for i in (PAKETE[kennung]["inhalt"] if ist_paket(kennung) else (kennung,)):
        if i not in da:
            da.append(i)
    opt["guthaben"] = guthaben(opt) - kostet
    opt["gekauft"] = ",".join(da)
    opt.speichern()
    return ""


def gutschreiben(opt, cent: int) -> int:
    """Guthaben dazu (oder weg, wenn negativ). Gibt den neuen Stand zurueck."""
    opt["guthaben"] = max(0, min(L["guthaben_max"], guthaben(opt) + int(cent)))
    opt.speichern()
    return opt["guthaben"]


def zuruecksetzen(opt) -> None:
    """Alles auf Anfang: kein Guthaben, nichts gekauft, nichts angelegt."""
    for art, (feld, _name) in ARTEN.items():
        if WAREN.get(str(opt[feld]), {}).get("art") == art:
            opt[feld] = ""
    opt["guthaben"] = 0
    opt["gekauft"] = ""
    opt.speichern()


# ══════════════════════════════════════════════════════════════════
# Anlegen
# ══════════════════════════════════════════════════════════════════

def angelegt(opt, kennung: str) -> bool:
    w = WAREN.get(kennung)
    return bool(w) and hat(opt, kennung) and opt[ARTEN[w["art"]][0]] == kennung


def anlegen(opt, kennung: str) -> bool:
    """Anlegen, was einem gehoert - oder ablegen, wenn es schon angelegt ist."""
    w = WAREN.get(kennung)
    if not w or not hat(opt, kennung):
        return False
    feld = ARTEN[w["art"]][0]
    opt[feld] = "" if opt[feld] == kennung else kennung
    opt.speichern()
    return True


def getragen(opt, art: str) -> str:
    """Die angelegte Ware einer Art, leer fuer keine. Was einem nicht (mehr)
    gehoert, zaehlt nicht - etwa nach einem Wechsel des Kontos."""
    try:
        i = str(opt[ARTEN[art][0]] or "")
    except (KeyError, TypeError):
        return ""
    return i if WAREN.get(i, {}).get("art") == art and hat(opt, i) else ""


def meine_zier(opt) -> tuple:
    """Was von mir ueber das Netz geht: (Spur, Lack, Auftritt, Titel)."""
    if opt is None:
        return ("", "", "", "")
    return tuple(getragen(opt, art) for art in ZIER)


def zier_saeubern(wert) -> tuple:
    """Vier Kennungen aus dem Netz: jede nur, wenn es sie in ihrer Art gibt."""
    raus = ["", "", "", ""]
    if isinstance(wert, (list, tuple)):
        for nr, art in enumerate(ZIER):
            i = wert[nr] if nr < len(wert) else ""
            if isinstance(i, str) and WAREN.get(i, {}).get("art") == art:
                raus[nr] = i
    return tuple(raus)


def zier_setzen(k, zier) -> None:
    """Einem Kaempfer anlegen (schon gesaeubert)."""
    k.zier = tuple(zier)
    k.zier_spur, k.zier_lack, k.zier_auftritt, k.zier_titel = k.zier


def titel_text(kennung: str) -> str:
    w = WAREN.get(kennung, {})
    return w.get("name", "") if w.get("art") == "titel" else ""


# ══════════════════════════════════════════════════════════════════
# Leuchtspur
# ══════════════════════════════════════════════════════════════════

_BUNTE = tuple(i for i, f in L["spuren"].items() if f)


def spur_bild(kennung: str, nummer: int = 0) -> tuple:
    """(Bildname, Farbe der Linie) fuer ein Geschoss. REGENBOGEN wechselt mit
    der Nummer des Geschosses."""
    if kennung not in L["spuren"]:
        return "geschoss", (250, 206, 128)
    if L["spuren"][kennung] is None:
        kennung = _BUNTE[int(nummer) % len(_BUNTE)]
    return "geschoss_" + kennung, L["spuren"][kennung][1]


def spur_farben(bild: str) -> tuple:
    """(dunkel, Farbe) der Linie hinter einem Geschossbild - beim Gast, der
    nur den Bildnamen kennt."""
    f = L["spuren"].get(bild[len("geschoss_"):]) if bild.startswith("geschoss_") else None
    return (f[0], f[1]) if f else ((128, 80, 30), (250, 206, 128))


# ══════════════════════════════════════════════════════════════════
# Coins verdienen (seit 0.34.236)
# ══════════════════════════════════════════════════════════════════

def verdienst(werte: dict, sekunden: float, gewonnen: bool = False, stat=None,
              wellen: int = 0, tore: int = 0) -> list:
    """Was eine zu Ende gespielte Runde bringt: [(Text, Coins), ...], nur, was
    mehr als null ist. `werte` und `stat` wie in Gefecht._werte_von."""
    v = L["verdienst"]
    stat = stat or {}
    sekunden = max(0.0, float(sekunden or 0.0))
    minuten = sekunden / 60.0

    def zahl(name):
        try:
            return max(0.0, float(stat.get(name, 0) or 0))
        except (TypeError, ValueError):
            return 0.0

    team = zahl("fahrzeuge") * v["fahrzeug"] + zahl("erobert") * v["erobert"] + max(0, int(tore)) * v["tor"]
    posten = (
        ("SPIELZEIT", min(v["zeit_max"], minuten * v["zeit_je_min"])),
        ("LEISTUNG", min(v["leistung_max"], minuten * v["leistung_je_min"],
                         bestenliste.mvp_punkte(werte or {}) * v["leistung_je_punkt"])),
        ("FÜRS TEAM", min(v["team_max"], minuten * v["team_je_min"], team)),
        ("WELLEN", min(v["wellen_max"], max(0, int(wellen)) * v["welle"])),
        ("SIEG", v["sieg"] * min(1.0, sekunden / v["sieg_voll_ab"]) if gewonnen else 0),
    )
    return [(text, int(n)) for text, n in posten if int(n) > 0]


def verdienen(app, posten: list) -> list:
    """Die Coins einer Runde gutschreiben und mit dem Konto ablegen."""
    if posten:
        gutschreiben(app.opt, sum(n for _text, n in posten))
        app.konto_sichern()
    return posten


def verdienst_zeichnen(ziel, posten, x: int, y: int) -> None:
    """Zwei Zeilen, mittig: wie viel es gab und wofuer."""
    if not posten:
        return
    SCHRIFT.zeichnen(ziel, "+" + coins(sum(n for _text, n in posten)), x, y, K.C_AMBER_LT, 1, 1, "mitte")
    SCHRIFT.zeichnen(ziel, "  ·  ".join("%s %d" % p for p in posten), x, y + 10, K.C_MUTED, 1, 1, "mitte")


# ══════════════════════════════════════════════════════════════════
# Der Gutscheincode
# ══════════════════════════════════════════════════════════════════

def _summe(wort: str) -> str:
    return hashlib.sha256(("dustfront-laden:" + wort).encode("utf-8")).hexdigest()


def code_passt(getippt: str) -> bool:
    """Gross und klein, Leerzeichen und Striche sind egal. Geprueft wird gegen
    die Pruefsumme."""
    return _summe("".join(c for c in str(getippt).lower() if c.isalnum())) == L["code_hash"]


def coin_paket(nr: int) -> int:
    """Wie viele Coins im Paket `nr` der Seite COINS HOLEN sind, mit Bonus."""
    return sum(L["aufladen"][nr])


def einloesen(opt, code: str, nr: int) -> int:
    """Den Code fuer ein Coin-Paket einloesen. Gibt die Coins zurueck, 0 wenn
    der Code nicht stimmt. Fuer Waren gilt er nicht."""
    if not code_passt(code):
        return 0
    gutschreiben(opt, coin_paket(nr))
    return coin_paket(nr)
