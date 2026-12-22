"""
DUSTFRONT - Die Truppenkapsel (seit 0.34.186)
=============================================

Gewuenscht: "Mach mir eine neue Art Hellpods, und zwar wie die Landekapseln
aus 40k. Es sollen an 4 Seiten Luken aufgehen, die sich auf den Boden
absenken, wo dann Bots rauskommen. Es soll die Fallschirmjaeger ersetzen,
sie werden durch die reduzierte Anzahl halt etwas schwaecher." Dann: "6 Tueren
bitte, sechseckige Form."

Der Ablauf (alle Zahlen in K.TRUPPENKAPSEL, das Bild in art_truppenkapsel.py):

1. **Markierung** wie jeder Abwurf (die Fackeln der Dropzone), `vorlauf` s.
2. **Fall** (`fall`): schnell und stabil, die Grundplatte voran, darunter
   Glut. Am Boden zeigen gestrichelte Umrisse, wo die Rampen liegen werden.
3. **Einschlag** (`truppen_einschlag`, ein Effekt - der Gast sieht ihn
   genauso): wer von der anderen Seite darunter steht, nimmt `quetschen`
   Schaden, ein Wagen `fahrzeug`, ein Funkmast `mast`; die eigenen Leute
   werden beiseitegestossen. `anzahl` Bots sitzen jetzt darin - unsichtbar,
   kein Ziel, sie tun nichts (`kapsel_steckt` wie beim Absprung).
4. **Bolzen** nach `auf_nach` s (`truppen_auf`): die sechs Luken kippen nach
   aussen und schlagen als Rampen auf (`truppen_rampen`: Staub an ihren
   Enden).
5. **Aussteigen**: liegen die Rampen, steht jeder Bot von seinem Sitz auf und
   laeuft seine Rampe hinunter (ueber die Eingabe wie jeder Bot, `raus`),
   geschuetzt; danach noch `schutz` s, dann kaempft er wie jeder andere.

Die offene Kapsel bleibt `liegen` s stehen - ein Effekt, kein Hindernis - und
verblasst dann. Gerechnet wird beim Gastgeber (TruppenkapselTeil, ein Anteil
des Gefechts wie SchlachtTeil); der Gast bekommt den Fall ueber die Abwuerfe
der SCHLACHT ("ab"), die Kapsel am Boden ueber die Effekte und die Bots im
Spielereintrag ("kp", wie beim Absprung).
"""

from __future__ import annotations

import math

import pygame

from . import config as K

TK = K.TRUPPENKAPSEL
ART = "truppenkapsel"


def ist(art) -> bool:
    """Ist diese Abwurf-Art die Truppenkapsel?"""
    return art == ART


# ══════════════════════════════════════════════════════════════════
# Fall und Masse (Gastgeber und Gast rechnen gleich)
# ══════════════════════════════════════════════════════════════════

def fallzeit() -> float:
    """So lange faellt sie von `fall.hoehe` bis zum Boden (s)."""
    f = TK["fall"]
    a, v, h = 0.5 * f["beschl"], f["tempo"], f["hoehe"]
    return (-v + math.sqrt(v * v + 4.0 * a * h)) / (2.0 * a)


def hoehe(alter: float) -> float:
    """Wie hoch sie nach `alter` Sekunden Fall noch ist (>= 0)."""
    f = TK["fall"]
    t = max(0.0, float(alter))
    return max(0.0, f["hoehe"] - f["tempo"] * t - 0.5 * f["beschl"] * t * t)


def anteil(alter: float) -> float:
    """1 = ganz oben, 0 = am Boden (fuer art_truppenkapsel.fall)."""
    return max(0.0, min(1.0, hoehe(alter) / TK["fall"]["hoehe"]))


def kodieren(team: int) -> float:
    """Die Seite als Zahl fuer Welt.explosion (0 = keine)."""
    return float(max(0, min(2, int(team) + 1)))


def dekodieren(code: float) -> int:
    return max(0, min(2, int(round(float(code))))) - 1


def tuer_richtung(i: int) -> pygame.Vector2:
    """Wohin Luke `i` (0..5) zeigt - dieselben Richtungen wie im Bild."""
    return pygame.Vector2(1, 0).rotate(30.0 + 60.0 * (int(i) % 6))


def rampe_ende() -> float:
    """So weit von der Mitte liegt das Ende einer offenen Rampe (px)."""
    from . import art_truppenkapsel as atk
    m = atk.masse()
    return m["a_i"] + m["lang"]


def rampe_innen() -> float:
    """So weit von der Mitte liegt das Scharnier einer Rampe (px)."""
    from . import art_truppenkapsel as atk
    return atk.masse()["a_i"]


def aufschlag_zeit() -> float:
    """So lange nach dem Einschlag schlagen die Rampen auf (s)."""
    return TK["auf_nach"] + TK["bolzen"] + TK["tuer_fall"]


def offen_zeit() -> float:
    """... und so lange, bis sie ruhig liegen (dann steigen die Bots aus)."""
    return aufschlag_zeit() + TK["federn"]


def tueren_waehlen(vorn) -> list:
    """Durch welche Luken die Bots aussteigen: die `anzahl`, die am meisten
    nach `vorn` zeigen (zum Gegner) - bei Gleichstand die erste."""
    v = pygame.Vector2(vorn)
    if v.length_squared() < 1e-6:
        v = pygame.Vector2(1, 0)
    reihe = sorted(range(6), key=lambda i: (-round(tuer_richtung(i).dot(v.normalize()), 3), i))
    return reihe[:max(0, min(6, int(TK["anzahl"])))]


# ══════════════════════════════════════════════════════════════════
# Effekte (Welt.explosion -> effekte.ARTEN, beim Gast genauso)
# ══════════════════════════════════════════════════════════════════

def einschlag(welt, pos, ebene: int, code: float) -> None:
    """Sie schlaegt ein: Blitz, Staubwand, Ring, Brocken, Krater - und die
    Kapsel selbst steht da (zwei Teilchen: was flach liegt, vor den Figuren;
    was steht, nach den Mauern)."""
    from . import effekte as fx
    team = dekodieren(code)
    x, y = float(pos[0]), float(pos[1])
    r = fx._rnd(pos, 31)
    R = TK["radius"]
    # Zuerst die Kapsel: Staub und Rauch kommen danach und liegen darueber.
    for art, boden in (("tkapsel_boden", True), ("tkapsel", False)):
        f = fx.Fx(art, x, y, 0.0, ebene, TK["liegen"])
        f.variante = team
        f.boden = boden
        fx._neu(welt, f)
    fx.blitz(welt, x, y, 4, ebene, R * 3.0, 0.09)
    welt.lichtblitz(pygame.Vector2(x, y), ebene, R * 2.6)
    fx.staubwand(welt, r, x, y, ebene, R * 1.1, 20, "staub", tempo=270.0, groesse=(6, 12), dauer=1.6)
    # Keine Druckwelle mehr (seit 0.34.201, gewuenscht: "diese eine
    # Schockwelle, die kommt, wenn Truppkapseln aufschlagen, die kann raus").
    fx.brockenwurf(welt, r, x, y, 4, ebene, 16, 210.0, "erde", (1, 3), hoch=(0.5, 1.4), liegen=4.0)
    fx.funken(welt, r, x, y, 6, ebene, 20, 300.0, 0.4, farbe=(255, 210, 140), hoch=0.5)
    fx.rauch(welt, r, x, y, 3, ebene, "staub", R * 0.5, R * 1.6, 1.8, vz=20.0, zaeh=2.0)
    welt.krater(pygame.Vector2(x, y), ebene, R * 1.05, int(abs(x) * 7 + abs(y) * 13))
    # Dampf zischt aus den Fugen zwischen den Luken, bis die Bolzen knallen.
    for i in range(6):
        w = pygame.Vector2(1, 0).rotate(60.0 * i)
        fx.rauch(welt, r, x + w.x * R * 0.85, y + w.y * R * 0.85, 4, ebene, "grau", 2, r.uniform(4, 7),
                 r.uniform(0.5, 0.8), vz=r.uniform(16, 26), zaeh=2.0,
                 verzoegert=0.1 + i * TK["auf_nach"] / 8.0, dicht=0.6)
    welt.ruckeln(6.0, "explosion", pygame.Vector2(x, y), ebene)
    welt.klang("einschlag", 0.9, pygame.Vector2(x, y), ebene)
    welt.klang("buggy_aufprall", 0.7, pygame.Vector2(x, y), ebene)


def auf(welt, pos, ebene: int, code: float) -> None:
    """Die Bolzen knallen: oben an jeder Luke ein Blitz und Funken."""
    from . import effekte as fx
    x, y = float(pos[0]), float(pos[1])
    r = fx._rnd(pos, 32)
    # Oben am Kopfring - von oben gesehen kaum ausserhalb der Mitte, darum
    # dicht am Fusspunkt und flach (die Teilchen stehen nicht in der
    # Perspektive der Kapsel, sondern im Bild schraeg darueber).
    weit = TK["kopf"] * 1.2
    for i in range(6):
        u = tuer_richtung(i)
        bx, by = x + u.x * weit, y + u.y * weit
        fx.funken(welt, r, bx, by, 3, ebene, 5, 170.0, 0.25, farbe=(255, 236, 180), richtung=None, hoch=0.4)
        fx.rauch(welt, r, bx, by, 3, ebene, "grau", 2, 6, 0.7, vz=14.0, zaeh=2.2, dicht=0.6)
    fx.blitz(welt, x, y, 3, ebene, TK["radius"] * 1.4, 0.05)
    welt.klang("knaller", 0.8, pygame.Vector2(x, y), ebene)


def rampen(welt, pos, ebene: int, code: float) -> None:
    """Die Luken schlagen auf: Staub an jedem Rampenende, ein flacher Ring."""
    from . import effekte as fx
    x, y = float(pos[0]), float(pos[1])
    r = fx._rnd(pos, 33)
    ende = rampe_ende()
    for i in range(6):
        u = tuer_richtung(i)
        ex, ey = x + u.x * ende * 0.9, y + u.y * ende * 0.9
        fx.rauch(welt, r, ex, ey, 2, ebene, "staub", 4, r.uniform(10, 14), r.uniform(0.9, 1.2),
                 vx=u.x * 30.0, vy=u.y * 30.0, vz=10.0, zaeh=2.4, dicht=0.8)
        fx.brockenwurf(welt, r, ex, ey, 2, ebene, 3, 90.0, "erde", (1, 2), hoch=(0.3, 0.7), liegen=3.0)
    fx.ring(welt, x, y, ebene, ende * 0.6, ende * 1.3, 0.3, (226, 210, 170))
    welt.ruckeln(2.0, "explosion", pygame.Vector2(x, y), ebene)
    welt.klang("buggy_tuer", 1.0, pygame.Vector2(x, y), ebene)


def fx_zeichnen(ziel, f, x: float, y: float) -> None:
    """Die stehende Kapsel im Effektsystem (effekte._zeichne): "tkapsel_boden"
    vor den Figuren, "tkapsel" nach den Mauern. Die letzten Sekunden
    verblasst sie."""
    from . import art_truppenkapsel as atk
    rest = f.dauer - f.alter
    deck = 255 if rest >= 3.0 else max(0, int(255 * rest / 3.0))
    if deck <= 0:
        return
    atk.zeichnen(ziel, x, y, int(f.variante), f.alter, "boden" if f.boden else "oben", f.alter, deck,
                 wer=(id(f), int(f.variante)))


# ══════════════════════════════════════════════════════════════════
# Gastgeber: rufen, landen, aussteigen
# ══════════════════════════════════════════════════════════════════

class TruppenkapselTeil:
    """Was das Gefecht fuer die Truppenkapseln tut. Gerufen aus
    SchlachtTeil (schlacht_schritt, belohnung_*) und _anwenden."""

    # ---- Platz ---------------------------------------------------------------
    def truppenkapsel_platz_frei(self, pos, ohne=None, nur_gelaende: bool = False) -> bool:
        """Kann sie hier landen? Der Rumpf braucht `fuss` px frei, und jede der
        sechs Rampen eine Bahn (`bahn_frei` px breit) bis zu ihrem Ende -
        keine Mauer, kein Wagen, kein anderer Abwurf, nicht ueber den Rand.
        `nur_gelaende`: nur Kacheln (beim Einschlag - ein Wagen, der noch
        darunter gefahren ist, wird getroffen wie beim Absprung)."""
        pos = pygame.Vector2(pos)
        welt = self.welt
        ebene = welt.oberste_ebene(pos)
        e = welt.ebene(ebene)
        ende = rampe_ende()
        rand = ende + TK["bahn_frei"]
        if not (rand <= pos.x < e.pixel_breite - rand and rand <= pos.y < e.pixel_hoehe - rand):
            return False
        if not welt.frei(pos, TK["fuss"], ebene):
            return False
        if welt.tief(pos, ebene):
            return False
        if e.daten(int(pos.x // K.TILE), int(pos.y // K.TILE)).get("treppe") is not None:
            return False
        innen = rampe_innen()
        punkte = []
        for i in range(6):
            u = tuer_richtung(i)
            for anteil_ in (0.45, 0.75, 1.0):
                q = pos + u * (innen + (ende - innen) * anteil_)
                if welt.oberste_ebene(q) != ebene or not welt.frei(q, TK["bahn_frei"], ebene):
                    return False
                punkte.append(q)
        if nur_gelaende:
            return True
        for b in getattr(self, "fahrzeuge", ()):
            if int(getattr(b, "ebene", 0)) != ebene:
                continue
            rb = max(float(getattr(b, "huelle_radius", 0.0)), float(b.radius))
            if b.pos.distance_to(pos) < TK["fuss"] + rb:
                return False
            if any(b.pos.distance_to(q) < TK["bahn_frei"] + rb for q in punkte):
                return False
        for ab in getattr(self, "abwuerfe", ()):
            if ab is ohne:
                continue
            ort = ab.ziel if ab.ziel is not None else ab.pos
            if ort.distance_to(pos) < ende + self.abwurf_fuss(ab.art):
                return False
        # Auch nicht dort, wo schon etwas markiert ist und gleich faellt (die
        # Zone zaehlt herunter, ein Abwurf gibt es noch nicht), und nicht in
        # die Rampen einer Kapsel, die schon steht - sonst stehen zwei
        # ineinander.
        zone_ohne = getattr(ohne, "zone", None)
        for z in getattr(self, "dropzonen", ()):
            if z is ohne or z is zone_ohne or not z.einmalig or z.rest <= 0.0:
                continue
            if z.pos.distance_to(pos) < ende + self.abwurf_fuss(z.art):
                return False
        for tk in self.__dict__.get("truppenkapseln") or ():
            if tk[1] == ebene and tk[0].distance_to(pos) < 2.0 * ende:
                return False
        return True

    # ---- Grenze -----------------------------------------------------------------
    def truppenkapsel_grenze(self) -> int:
        """So viele Bots aus Kapseln darf eine Seite zugleich haben: `faktor`
        mal Kaempfer je Seite, mindestens eine Kapsel voll."""
        return max(int(TK["anzahl"]), int(TK["faktor"] * max(1, int(getattr(self, "schlacht_seite", 1)))))

    def truppenkapsel_im_einsatz(self, team: int) -> int:
        """Lebende Bots aus Kapseln dieser Seite, und die, die noch kommen
        (Kapsel angemeldet oder im Fall)."""
        n = sum(1 for k in self.kaempfer.values()
                if getattr(k, "truppenkapsel", False) and k.team == team and k.lebt)
        zonen = [z for z in getattr(self, "dropzonen", ()) if ist(z.art) and z.team == team]
        n += len(zonen) * int(TK["anzahl"])
        n += int(TK["anzahl"]) * sum(1 for a in getattr(self, "abwuerfe", ())
                                     if ist(a.art) and a.team == team and a.zone not in zonen)
        return n

    # ---- Rufen ---------------------------------------------------------------------
    def truppenkapsel_rufen(self, punkt, team: int, vorlauf: float | None = None, st_welle: bool = False):
        """Eine Truppenkapsel fuer `team` anmelden (Gastgeber): die Dropzone
        steht `vorlauf` s, dann faellt sie. Gibt die Zone zurueck."""
        from .schlacht import Dropzone
        zone = Dropzone(pygame.Vector2(punkt), int(team), ART, 0.0, einmalig=True)
        zone.rest = float(TK["vorlauf"] if vorlauf is None else vorlauf)
        if st_welle:
            zone.st_welle = True
        self.dropzonen.append(zone)
        return zone

    def truppenkapsel_faellt(self, ab) -> None:
        """Der Abwurf beginnt (aus schlacht_schritt): ganz oben, die Stelle
        steht gleich fest - sie faellt zu schnell, um auszuweichen."""
        ab.hoehe = TK["fall"]["hoehe"]
        stelle = self.freie_landestelle(ART, ab.pos, 0.0, ab)
        if stelle is not None:
            ab.pos.update(stelle)
        self.welt.klang("werfer_anflug", 0.9, ab.pos, 0)

    # ---- Landen ---------------------------------------------------------------------
    def truppenkapsel_landet(self, ab) -> list:
        """Sie schlaegt ein (aus schlacht_schritt). Gibt die Bots darin zurueck.
        Ist die Stelle im Fall zur Mauer geworden, daneben; ein Wagen, der
        noch darunter gefahren ist, wird getroffen (wie beim Absprung)."""
        if not self.truppenkapsel_platz_frei(ab.pos, ab, nur_gelaende=True):
            stelle = self.freie_landestelle(ART, ab.pos, 0.0, ab)
            if stelle is not None:
                ab.pos.update(stelle)
        pos = pygame.Vector2(ab.pos)
        unten = self.welt.oberste_ebene(pos)
        team = int(ab.team)
        zone = ab.zone
        if zone in self.dropzonen:
            self.dropzonen.remove(zone)
        # Die Bots zuerst: sie sitzen schon darin (und nehmen keinen Schaden),
        # und der erste gilt als der, der getroffen hat.
        feind = self.schlacht_basis(1 - team) if team in (0, 1) and hasattr(self, "schlacht_basis") else None
        vorn = (feind - pos) if feind is not None else pygame.Vector2(1, 0)
        bots = []
        for i, tuer in enumerate(tueren_waehlen(vorn)):
            k = self._bot_dazu(team)
            k.verstaerkung = True
            k.truppenkapsel = True        # fuer die Grenze
            k.darf_fahren = False
            u = tuer_richtung(tuer)
            sitz = pos + u * TK["sitz"]
            k.pos.update(sitz)
            if hasattr(k, "vorher"):
                k.vorher.update(sitz)
            k.ebene = unten
            k.winkel = 30.0 + 60.0 * tuer
            k.tk_ort = pygame.Vector2(pos)
            k.tk_tuer = int(tuer)
            k.tk_raus = 0.0
            # Unsichtbar und kein Ziel, bis die Rampen liegen - nacheinander raus.
            k.kapsel_steckt = offen_zeit() + i * TK["raus_versatz"]
            k.trefferbar = False
            k.schiebbar = False
            k.unverwundbar = max(getattr(k, "unverwundbar", 0.0),
                                 k.kapsel_steckt + TK["raus_hoechstens"] + TK["schutz"])
            k.will.update(0, 0)
            k.tempo.update(0, 0)
            k.feuert = k.zielt = False
            if getattr(zone, "st_welle", False):
                k.st_welle = True
            bots.append(k)
        if hasattr(self, "_kapsel_treffen"):
            self._kapsel_treffen(bots[0] if bots else None, pos, unten, TK, team)
        self.welt.explosion(pos, unten, kodieren(team), "truppen_einschlag")
        self.__dict__.setdefault("truppenkapseln", []).append([pos, unten, team, 0.0, 0])
        return bots

    # ---- Schritt (Gastgeber) ------------------------------------------------------------
    def truppenkapseln_schritt(self, dt: float) -> None:
        """Die Bolzen, das Aufschlagen der Rampen, und die Bots: sitzen,
        aufstehen, die Rampe hinunter."""
        liste = self.__dict__.get("truppenkapseln")
        if liste:
            for tk in list(liste):
                pos, ebene, team, alter, stufe = tk
                alter += dt
                tk[3] = alter
                if stufe == 0 and alter >= TK["auf_nach"]:
                    tk[4] = stufe = 1
                    self.welt.explosion(pygame.Vector2(pos), ebene, kodieren(team), "truppen_auf")
                if stufe == 1 and alter >= aufschlag_zeit():
                    tk[4] = 2
                    self.welt.explosion(pygame.Vector2(pos), ebene, kodieren(team), "truppen_rampen")
                if alter >= max(offen_zeit(), float(TK["liegen"])):
                    # So lange, wie ihr Bild am Boden liegt: so lange landet
                    # keine zweite in ihren Rampen (truppenkapsel_platz_frei).
                    liste.remove(tk)
        ende = rampe_ende() + TK["raus_ueber"]
        for k in list(self.kaempfer.values()):
            ort = k.__dict__.get("tk_ort")
            if ort is None:
                continue
            if not k.lebt:
                self._truppenkapsel_fertig(k, schutz=False)
                continue
            if k.kapsel_steckt > 0.0:
                k.kapsel_steckt = max(0.0, k.kapsel_steckt - dt)
                sitz = ort + tuer_richtung(k.tk_tuer) * TK["sitz"]
                k.pos.update(sitz)
                if hasattr(k, "vorher"):
                    k.vorher.update(sitz)
                k.will.update(0, 0)
                k.tempo.update(0, 0)
                k.feuert = k.zielt = False
                if k.kapsel_steckt <= 0.0:
                    # Aufstehen: ab jetzt zu sehen und zu treffen (aber noch
                    # geschuetzt), die Rampe hinunter.
                    k.trefferbar = True
                    k.schiebbar = True
                    k.tk_raus = float(TK["raus_hoechstens"])
                continue
            k.tk_raus = k.tk_raus - dt
            if k.pos.distance_to(ort) >= ende or k.tk_raus <= 0.0:
                self._truppenkapsel_fertig(k)

    def _truppenkapsel_fertig(self, k, schutz: bool = True) -> None:
        """Draussen (oder tot): ab jetzt ein Bot wie jeder andere."""
        for name in ("tk_ort", "tk_tuer", "tk_raus"):
            k.__dict__.pop(name, None)
        k.kapsel_steckt = 0.0
        k.trefferbar = True
        k.schiebbar = True
        if schutz and k.lebt:
            # Der Schutz seit dem Einschlag reichte bis hier; ab jetzt noch `schutz`.
            k.unverwundbar = float(TK["schutz"])

    # ---- Eingabe (Gastgeber) ----------------------------------------------------------
    def truppenkapsel_eingabe(self, k, ein: dict) -> bool:
        """Auf der Rampe laeuft der Bot hinaus, sonst nichts - seine Eingabe
        zaehlt erst unten. True: die Eingabe ist damit erledigt."""
        if k.__dict__.get("tk_ort") is None:
            return False
        if k.kapsel_steckt > 0.0 or k.__dict__.get("tk_raus", 0.0) <= 0.0:
            return False
        u = tuer_richtung(k.tk_tuer)
        k.will = pygame.Vector2(u)
        k.ziel = k.pos + u * 120.0
        k.sprintet = False
        k.feuert = k.zielt = False
        return True
