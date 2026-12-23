"""
DUSTFRONT - KINO: alle Zwischensequenzen zum Nachsehen (seit 0.34.225)
======================================================================

Links die Gruppen, in der Mitte die Szenen, rechts eine Vorschau, die wirklich
laeuft: dieselbe Szene, stumm und klein. Enter spielt sie gross ab.

Was schon einmal lief, hat einen Haken; alles andere steht als NEU da. Die
Funkbilder (sequenz_teil.FUNKBILDER) sind eine eigene Gruppe - sie laufen nur
in der Vorschau, weil sie im Gefecht auch nur ein kleines Fenster sind.
"""

from __future__ import annotations

import pygame

from . import config as K
from . import sequenz
from . import sequenz_teil
from . import ui
from .font import SCHRIFT
from .menues import Menue, _umbrechen

GRUPPE_TEXT = {
    "vorspann": "WIE ALLES ANFÄNGT.",
    "spielart": "LAUFEN VOR DER RUNDE - JE SPIELART EINE.",
    "karte": "EIN FLUG ÜBER DIE KARTE, BEVOR ES LOSGEHT.",
    "sieg": "NACH EINER GEWONNENEN RUNDE.",
    "niederlage": "NACH EINER VERLORENEN RUNDE.",
    "remis": "WENN AM ENDE KEINER VORN LIEGT.",
    "podest": "DIE BESTEN DREI DER RUNDE. IHR AUFTRITT KOMMT AUS DEM SHOP.",
    "ereignis": "GROSSE AUGENBLICKE AUS DEM GEFECHT, HIER IN RUHE.",
    "postkarte": "KLEINES AUS DEM LAGER. LAUFEN VON SELBST, WENN IM HAUPTMENÜ EINE WEILE NICHTS PASSIERT.",
    "funk": "DIE KLEINEN FENSTER AM RAND, MITTEN IM GEFECHT.",
}

LINKS = pygame.Rect(14, 34, 122, 296)
LISTE = pygame.Rect(142, 34, 214, 296)
RECHTS = pygame.Rect(362, 34, 264, 296)
SCHAU = pygame.Rect(363, 35, 262, 147)
ZEILE = 16
VORSCHAU_NACH = 0.45            # erst nach so vielen Sekunden auf einer Zeile (s)


def eigene_lage(app) -> dict:
    """Wer in den Szenen mitspielt, wenn keine Runde dahintersteht: man selbst."""
    from . import art_figuren as figuren
    from . import sitzung
    try:
        name = sitzung.spielername(app)
    except Exception:               # noqa: BLE001  ohne Konto und Netz: eben ohne Namen
        name = ""
    skin = figuren.saeubern(app.opt["aussehen"]) or "nomad"
    return {"ich": dict(name=name, team=0, skin=skin, waffe="sturm")}


class Eintrag(ui.Element):
    """Eine Zeile links (Gruppe) oder in der Mitte (Szene)."""

    def __init__(self, rect, seite, name: str) -> None:
        super().__init__(rect, name)
        self.seite = seite

    def zeichnen(self, ziel) -> None:
        self.seite.eintrag_zeichnen(ziel, self)


class KinoSeite(Menue):
    titel = "KINO"
    deckt_zu = True

    def __init__(self, app, gruppe: str = "vorspann") -> None:
        sequenz.laden()
        self.gruppen = list(sequenz.GRUPPEN) + [("funk", "FUNKBILDER")]
        self.gruppe = gruppe
        self.zeile = 0
        self.tafel = pygame.Rect(0, 0, K.GAME_W, K.GAME_H)
        self._seit = 0.0                       # wie lange dieselbe Zeile gewaehlt ist
        self._schau = None                     # laufende Vorschau (Abspieler, stumm)
        self._schau_von = ""
        self._schau_bild = pygame.Surface((K.GAME_W, K.GAME_H))
        self._funk_alter = 0.0
        super().__init__(app)

    # ── Was da ist ──────────────────────────────────────────────────
    def szenen(self, gruppe: str = "") -> list:
        """[(Kennung, Name, Text)] der Gruppe."""
        g = gruppe or self.gruppe
        if g == "funk":
            return [(k, v[2] if k in K.BOSSE else FUNK_NAMEN.get(k, v[2]), v[3])
                    for k, v in sequenz_teil.FUNKBILDER.items()]
        return [(s.kennung, s.name, s.text) for s in sequenz.der_gruppe(g)]

    @property
    def kennung(self) -> str:
        alle = self.szenen()
        return alle[self.zeile][0] if 0 <= self.zeile < len(alle) else ""

    def aufbauen(self) -> None:
        self.elemente = []
        for i, (g, _name) in enumerate(self.gruppen):
            self.elemente.append(Eintrag((LINKS.x + 1, LINKS.y + 4 + i * 20, LINKS.width - 2, 19), self, "g:" + g))
        for i, (k, _n, _t) in enumerate(self.szenen()):
            self.elemente.append(Eintrag((LISTE.x + 1, LISTE.y + 4 + i * ZEILE, LISTE.width - 2, ZEILE - 1), self, "s:" + k))
        r, funk = RECHTS, self.gruppe == "funk"
        self.elemente += [
            ui.Knopf((r.x + 10, r.bottom - 66, r.width - 20, 18), "ABSPIELEN", "spielen", funk),
            ui.Knopf((r.x + 10, r.bottom - 44, r.width - 20, 16), "GANZE GRUPPE", "gruppe", funk),
            ui.Knopf((r.x + 10, r.bottom - 24, r.width - 20, 16), "ALLE NEUEN", "neue", not self.neue()),
        ]
        self.wahl = len(self.gruppen) + self.zeile

    def neue(self) -> list:
        """Alles, was hier noch nie lief - ohne die Funkbilder."""
        kennt = sequenz.gesehen(self.app.opt)
        return [s.kennung for g, _n in sequenz.GRUPPEN for s in sequenz.der_gruppe(g) if s.kennung not in kennt]

    # ── Bedienung ───────────────────────────────────────────────────
    def gruppe_waehlen(self, g: str) -> None:
        if g == self.gruppe:
            return
        self.gruppe, self.zeile = g, 0
        self._zeile_neu()
        self.aufbauen()

    def zeile_waehlen(self, i: int) -> None:
        n = len(self.szenen())
        i = max(0, min(n - 1, i))
        if i != self.zeile:
            self.zeile = i
            self._zeile_neu()
            self.klang("menue", 0.3)
        self.wahl = len(self.gruppen) + self.zeile

    def _zeile_neu(self) -> None:
        self._seit = 0.0
        self._funk_alter = 0.0
        self._schau_weg()

    def abspielen(self, liste) -> None:
        if not liste:
            return
        self._schau_weg()
        self._seit = 0.0
        self.app.schieben(sequenz.Kino(self.app, liste, lage=eigene_lage(self.app), danach=self.aufbauen))

    def ausloesen(self, el) -> None:
        if el.name.startswith("g:"):
            self.gruppe_waehlen(el.name[2:])
        elif el.name.startswith("s:") or el.name == "spielen":
            if self.gruppe == "funk":
                self._funk_alter = 0.0
            else:
                self.abspielen([el.name[2:] if el.name.startswith("s:") else self.kennung])
        elif el.name == "gruppe":
            self.abspielen([k for k, _n, _t in self.szenen()])
        elif el.name == "neue":
            self.abspielen(self.neue())

    def taste(self, ev) -> None:
        if ev.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
            namen = [g for g, _n in self.gruppen]
            d = -1 if ev.key in (pygame.K_LEFT, pygame.K_a) else 1
            self.gruppe_waehlen(namen[(namen.index(self.gruppe) + d) % len(namen)])
            self.klang("menue", 0.4)
        elif ev.key in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
            self.zeile_waehlen(self.zeile + (-1 if ev.key in (pygame.K_UP, pygame.K_w) else 1))
        elif ev.key == pygame.K_g and self.gruppe != "funk":
            self.abspielen([k for k, _n, _t in self.szenen()])
        elif ev.key == pygame.K_n:
            self.abspielen(self.neue())
        elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            self.klang("menue_ok", 0.6)
            if self.gruppe == "funk":
                self._funk_alter = 0.0
            else:
                self.abspielen([self.kennung])
        else:
            super().taste(ev)

    def ereignis(self, ev) -> None:
        if ev.type == pygame.MOUSEWHEEL:
            self.zeile_waehlen(self.zeile + (-1 if ev.y > 0 else 1))
            return
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 3:
            self.klang("menue", 0.4)
            self.zurueck()
            return
        super().ereignis(ev)

    # ── Ablauf ──────────────────────────────────────────────────────
    def schritt(self, dt: float) -> None:
        vorher = self.wahl
        super().schritt(dt)
        el = self.gewaehlt()
        if self.wahl != vorher and el is not None and el.name.startswith("s:"):
            self.zeile_waehlen(self.wahl - len(self.gruppen))      # mit der Maus darueber
        if self.app.oben is not self:
            return
        self._seit += dt
        if self.gruppe == "funk":
            self._funk_alter += dt
            if self._funk_alter > K.SEQUENZ["fenster"]["dauer"] + 0.6:
                self._funk_alter = 0.0
            return
        if self._schau is None and self._seit >= VORSCHAU_NACH and self.kennung:
            self._schau = sequenz.Abspieler(self.app, [self.kennung], eigene_lage(self.app), stumm=True)
            self._schau_von = self.kennung
        if self._schau is not None:
            self._schau.schritt(dt)
            if self._schau.fertig:
                self._schau_weg()
                self._seit = -0.6               # kurz schwarz, dann von vorn

    def _schau_weg(self) -> None:
        if self._schau is not None:
            self._schau.abbrechen()
        self._schau = None

    def verlassen(self) -> None:
        self._schau_weg()
        super().verlassen()

    # ── Bild ────────────────────────────────────────────────────────
    def eintrag_zeichnen(self, ziel, el) -> None:
        art, name = el.name[0], el.name[2:]
        r = el.rect
        kennt = sequenz.gesehen(self.app.opt)
        if art == "g":
            an = name == self.gruppe
            if an:
                ziel.fill((44, 30, 16), r)
                ziel.fill(K.C_AMBER, (r.x, r.y, 2, r.height))
            elif el.ueber:
                ziel.fill((26, 20, 15), r)
            text = dict(self.gruppen)[name]
            SCHRIFT.zeichnen(ziel, text, r.x + 9, r.y + 6, K.C_AMBER_LT if an else K.C_CREAM, 1)
            alle = self.szenen(name)
            if name != "funk":
                da = sum(1 for k, _n, _t in alle if k in kennt)
                SCHRIFT.zeichnen(ziel, "%d/%d" % (da, len(alle)), r.right - 6, r.y + 6,
                                 K.C_TEAL if da == len(alle) else K.C_MUTED, 1, ausrichtung="rechts")
            return
        alle = self.szenen()
        nr = [k for k, _n, _t in alle].index(name)
        an = nr == self.zeile
        if an:
            pygame.draw.polygon(ziel, (176, 104, 32), ui.ecken(r, 3))
        farbe = (20, 12, 8) if an else K.C_CREAM
        SCHRIFT.zeichnen(ziel, ui.kuerzen(alle[nr][1], r.width - 44), r.x + 9, r.y + 4, farbe, 1)
        if self.gruppe == "funk":
            return
        if name in kennt:
            x, y = r.right - 14, r.y + 7
            pygame.draw.lines(ziel, farbe if an else K.C_TEAL, False, [(x, y), (x + 2, y + 3), (x + 7, y - 3)], 2)
        else:
            SCHRIFT.zeichnen(ziel, "NEU", r.right - 7, r.y + 4, farbe if an else K.C_AMBER, 1, ausrichtung="rechts")

    def rahmen_zeichnen(self, ziel) -> None:
        ziel.fill((12, 9, 8))
        SCHRIFT.zeichnen(ziel, "KINO", 14, 10, K.C_AMBER, 2, 2)
        gesamt = [s.kennung for g, _n in sequenz.GRUPPEN for s in sequenz.der_gruppe(g)]
        kennt = sequenz.gesehen(self.app.opt)
        SCHRIFT.zeichnen(ziel, "%d VON %d SZENEN GESEHEN" % (sum(1 for k in gesamt if k in kennt), len(gesamt)),
                         K.GAME_W - 14, 14, K.C_MUTED, 1, ausrichtung="rechts")
        for r in (LINKS, LISTE, RECHTS):
            ui.kasten(ziel, r, (62, 48, 34), (18, 14, 11), 4)

    def inhalt_zeichnen(self, ziel) -> None:
        ziel.fill((0, 0, 0), SCHAU)
        if self.gruppe == "funk":
            self._schau_bild.fill((46, 40, 32))
            sequenz_teil.funkbild_malen(self.app, self._schau_bild, self.kennung, self._funk_alter,
                                        sequenz_teil.FUNKBILDER[self.kennung][3])
            F = K.SEQUENZ["fenster"]
            # Der Ausschnitt um das Fenster, unverkleinert.
            aus = pygame.Rect(K.GAME_W - SCHAU.width, F["oben"] + F["hoehe"] // 2 - SCHAU.height // 2, *SCHAU.size)
            ziel.blit(self._schau_bild, SCHAU.topleft, aus)
        elif self._schau is not None:
            self._schau.zeichnen(self._schau_bild, 1.0)
            pygame.transform.smoothscale(self._schau_bild, SCHAU.size, ziel.subsurface(SCHAU))
        alle = self.szenen()
        if 0 <= self.zeile < len(alle):
            _k, name, text = alle[self.zeile]
            y = SCHAU.bottom + 8
            SCHRIFT.zeichnen(ziel, ui.kuerzen(name, RECHTS.width - 20), RECHTS.x + 10, y, K.C_AMBER, 1)
            for i, z in enumerate(_umbrechen(text, RECHTS.width - 20)[:3]):
                SCHRIFT.zeichnen(ziel, z, RECHTS.x + 10, y + 12 + i * 10, K.C_CREAM, 1)
        for i, z in enumerate(_umbrechen(GRUPPE_TEXT[self.gruppe], LINKS.width - 16)[:8]):
            SCHRIFT.zeichnen(ziel, z, LINKS.x + 8, LINKS.y + 214 + i * 10, K.C_MUTED, 1)

    def fusstext(self) -> str:
        return "[PFEILE] WÄHLEN   [ENTER] ABSPIELEN   [G] GANZE GRUPPE   [N] ALLE NEUEN   [ESC] ZURÜCK"


# Wie die Funkbilder in der Liste heissen: nach dem Anlass, nicht nach dem Sprecher.
FUNK_NAMEN = {
    "atom": "ATOMSCHLAG KOMMT", "heli_ruf": "TRAGSCHRAUBER GERUFEN", "heli_da": "TRAGSCHRAUBER GELANDET",
    "mech_da": "MECH GELANDET", "kolonne": "KOLONNE RÜCKT AN", "ziel_weg": "ZIEL ZERSTÖRT",
    "durchbruch": "FEIND IM LAGER", "letzte_welle": "LETZTE WELLE", "letzter": "LETZTER, DER NOCH STEHT",
}
