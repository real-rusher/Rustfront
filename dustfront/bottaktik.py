"""
DUSTFRONT - Taktik und Funk der Bots (seit 0.34.27)
===================================================

Gemeldet: "Lass die Bots Callouts kurz vor Aktionen geben, die als kleine
Untertitel ueber ihnen angezeigt werden. Sie sollen auch taktische Aktionen
durchfuehren, wie flankieren, suppression (also auf einen Gegner in Deckung
feuern bzw. auf den Spot direkt neben seiner Deckung, damit er in Deckung
bleibt), breaching (in Kooperation mit anderen Bots) und Feuerschutz fuer
andere Bots und Spieler des Teams."

Ein Anteil des Bot-Hirns (`Taktik`, von `bots.BotHirn` geerbt) und die
Absprache einer Mannschaft (`stuerme_fuehren`). Alles nur beim Gastgeber;
beim Gast kommt davon nur der Funkspruch an (`fk` in der Weltmeldung).
Auch hier gilt, was fuer die Bots immer gilt: sie bedienen dieselbe
Eingabe wie ein Mensch. Niederhalten heisst Fadenkreuz hinschwenken und
abdruecken, mit derselben Streuung und derselben Munition.

**Funk.** Kurz bevor er etwas tut, sagt er es an (`funken`): ein Satz aus
K.BOTS["funk"], fuer `funk_dauer` Sekunden ueber ihm. Er redet nicht
ununterbrochen - zwischen zwei Saetzen liegt `funk_abstand`, und derselbe
Anlass kommt fruehestens nach `funk_wiederholen` wieder.

**Flankieren.** Steht der Gegner hinter einer Kiste, oder ist er hinter
einer Mauer verschwunden, sucht sich einer eine Stelle seitlich von ihm,
von der aus nichts dazwischen steht (`flankenpunkt`), und geht dorthin.
Je Gegner flankiert nur einer (`rolle_nehmen`); die anderen halten ihn
derweil nieder.

**Niederhalten.** Auf die Stelle direkt neben der Deckung, an der der
Gegner herausschauen muss (`druckpunkt`) - oder, wenn es die nicht gibt,
auf die Deckung selbst. Nur, solange genug Munition bleibt. Ein Bot, an
dem Kugeln knapp vorbeifliegen, ist selbst niedergehalten
(`unterdrueckt`): er geht in Deckung und zielt schlechter.

**Feuerschutz.** Wer nachlaedt, angeschlagen ist, am Boden liegt oder
gerade flankiert, braucht Schutz - Bot wie Mensch. Gegner in seiner Naehe
nimmt ein Bot dann lieber ins Visier; ist der Gegner nicht zu sehen, haelt
er ihn nieder.

**Stuermen.** Zwei oder mehr Bots einer Mannschaft, die wissen, wo ein
Gegner steckt, aber ihn nicht sehen, sammeln sich an einer Stelle ausser
Sicht (`sammelpunkt`). Sind alle da (oder dauert es zu lange), ruft der
Erste REIN, wirft seine Granate, und alle gehen zugleich hinein.
"""

from __future__ import annotations

import pygame

from . import config as K


class _Ort:
    """Ein Punkt, der sich wie ein Ziel befragen laesst (pos, ebene) -
    fuer die Granate vor dem Sturm, die auf eine Stelle fliegt und nicht
    auf einen Gegner."""

    radius = 9.0

    def __init__(self, pos, ebene: int) -> None:
        self.pos = pygame.Vector2(pos)
        self.ebene = int(ebene)


# ══════════════════════════════════════════════════════════════════
# Rollen: wer flankiert, wer haelt nieder
# ══════════════════════════════════════════════════════════════════

def rolle_frei(g, gegner, art: str, k) -> bool:
    """Hat noch keiner aus der Mannschaft diese Aufgabe gegen diesen Gegner?"""
    eintrag = getattr(g, "_bot_rollen", {}).get((id(gegner), art))
    if eintrag is None:
        return True
    wer, bis = eintrag
    return wer is k or not wer.lebt or bis < g.welt.zeit


def rolle_nehmen(g, gegner, art: str, k, dauer: float) -> None:
    rollen = g.__dict__.setdefault("_bot_rollen", {})
    if len(rollen) > 200:
        jetzt = g.welt.zeit
        for s in [s for s, (_w, bis) in rollen.items() if bis < jetzt]:
            del rollen[s]
    rollen[(id(gegner), art)] = (k, g.welt.zeit + dauer)


def kampffaehig(w) -> bool:
    """Lebt `w` und steht noch? Wer am Boden liegt, ist keine Gefahr mehr -
    an keiner Stelle (seit 0.34.52, gemeldet: nach grossen Schlachten
    schossen sie "auf verwundete, am Boden liegende Gegner ... und
    manchmal auf gar nichts")."""
    # Wer noch am Fallschirm haengt (seit 0.34.100), ist auch noch keine.
    # Schneller Weg (seit 0.34.208): ein Kaempfer hat alle fuenf Felder, und
    # die Frage kommt millionenfach je Minute Gefecht - getattr mit Vorgabe
    # kostet doppelt. Fehlt eines (ein Gegner, ein Ding), unten wie bisher;
    # die Antwort ist dieselbe. Ein Merkmal am Wesen, das sich nur beim
    # Umfallen aendert, ginge nicht: Fallschirm und Kapsel zaehlen jeden
    # Schritt herunter, und jedes Lesen von `lebt` wuerde langsamer.
    try:
        return (w.lebt and not w.am_boden and not w.schirm_hoehe > 0.0
                and not w.kapsel_rest > 0.0 and not w.kapsel_steckt > 0.0)
    except AttributeError:
        pass
    return (getattr(w, "lebt", False) and not getattr(w, "am_boden", False)
            and not getattr(w, "schirm_hoehe", 0.0) > 0.0
            and not getattr(w, "kapsel_rest", 0.0) > 0.0 and not getattr(w, "kapsel_steckt", 0.0) > 0.0)


def braucht_schutz(x) -> bool:
    """Braucht dieser Kamerad gerade Feuerschutz?"""
    # Schneller Weg (seit 0.34.149): ein Kaempfer hat diese Felder immer;
    # jeder Bot fragt das je Schritt fuer jeden Kameraden, und getattr mit
    # Vorgabe kostet doppelt. Fehlt eines, unten wie bisher - das Lesen
    # aendert nichts, die Antwort ist dieselbe.
    try:
        if x.am_boden or x.nachlade_rest > 0.0:
            return True
        if x.zieht is not None or x.hilft is not None:
            return True
        if x.leben < K.BOTS["deckung_leben"]:
            return True
    except AttributeError:
        return _braucht_schutz_langsam(x)
    return _braucht_schutz_hirn(x)


def _braucht_schutz_langsam(x) -> bool:
    if getattr(x, "am_boden", False) or getattr(x, "nachlade_rest", 0.0) > 0.0:
        return True
    # Wer einen Gefallenen zieht oder ihm aufhilft, hat keine Hand frei
    # (seit 0.34.40): die anderen decken ihn.
    if getattr(x, "zieht", None) is not None or getattr(x, "hilft", None) is not None:
        return True
    if getattr(x, "leben", 100.0) < K.BOTS["deckung_leben"]:
        return True
    return _braucht_schutz_hirn(x)


def _braucht_schutz_hirn(x) -> bool:
    hirn = getattr(x, "hirn", None)
    if hirn is not None:
        if (getattr(hirn, "taktik", None) or {}).get("art") == "flanke":
            return True
        # Der Anfuehrer eines Trupps unter Feuer (seit 0.34.39): die
        # anderen sollen ihm zuerst helfen.
        trupp = getattr(hirn, "trupp", None)
        if (trupp is not None and trupp.fuehrer is x
                and (getattr(hirn, "getroffen_rest", 0.0) > 0.0
                     or getattr(hirn, "unterdrueckt", 0.0) > 0.0)):
            return True
        plan = getattr(hirn, "sturm", None)
        if plan is not None and plan.get("phase") == "rein":
            return True
    return False


# ══════════════════════════════════════════════════════════════════
# Das Hirn
# ══════════════════════════════════════════════════════════════════

class Taktik:
    """Funk und Taktik - ein Anteil von bots.BotHirn."""

    def taktik_anlegen(self) -> None:
        self.funk_sperre = 0.0
        self.funk_zuletzt = {}
        self.taktik = None            # laufende Flanke: dict(art, ort, ebene, gegen, bis)
        self.flanke_pause = 0.0
        self.druck_rest = 0.0         # so lange haelt er noch nieder
        self.druck_pause = 0.0
        self.druck_gegen = None
        self.unterdrueckt = 0.0       # so lange ist er selbst niedergehalten
        self.sturm = None             # der Plan seiner Mannschaft, wenn er dabei ist
        self.sturm_wurf = None        # (Ort, Ebene): dorthin wirft er vor dem Sturm
        self.feuerschutz_fuer = None
        self.laden_vorher = False
        self.gesagt = ""              # was er zuletzt gesagt hat (sagen)

    def taktik_zeiten(self, dt: float) -> None:
        # Ausgeschrieben wie bots._zeiten (seit 0.34.75): genau max(0.0, v).
        v = self.funk_sperre - dt
        self.funk_sperre = v if v > 0.0 else 0.0
        v = self.flanke_pause - dt
        self.flanke_pause = v if v > 0.0 else 0.0
        v = self.druck_rest - dt
        self.druck_rest = v if v > 0.0 else 0.0
        v = self.druck_pause - dt
        self.druck_pause = v if v > 0.0 else 0.0
        v = self.unterdrueckt - dt
        self.unterdrueckt = v if v > 0.0 else 0.0

    def sagen(self, text: str, wichtig: bool = False) -> bool:
        """Etwas Eigenes sagen (seit 0.34.39, Trupps): wie `funken`, aber
        mit einem Satz, der aus der Lage entsteht ("ZWEI IM NORDEN!")."""
        b = K.BOTS
        if not text or (self.funk_sperre > 0.0 and not wichtig):
            return False
        self.gesagt = text            # auch ohne Untertitel (K.BOTS["callouts"])
        # Gefunkt hat er so oder so (seit 0.34.96): daran haengt das
        # Funkgeraet eines Fahrzeugs, das ein Bot faehrt.
        self.k.funkt_rest = b["funk_dauer"]
        if b["callouts"] or getattr(self.g, "funk_an", False):
            self.k.funk = text[:b["funk_laenge"]]
            self.k.funk_rest = b["funk_dauer"]
        self.funk_sperre = b["funk_abstand"]
        return True

    def kugel_vorbei(self) -> None:
        """Eine Kugel pfeift knapp an ihm vorbei. Die klassische KI merkt
        sich das nur als `unterdrueckt`; das GOAP-Hirn bekommt Stress."""

    # ── Funk ────────────────────────────────────────────────────────
    def funken(self, anlass: str, wichtig: bool = False) -> bool:
        """Einen Satz zu diesem Anlass ansagen. `wichtig` (Granate, REIN)
        geht auch, wenn er gerade erst etwas gesagt hat."""
        b = K.BOTS
        saetze = b["funk"].get(anlass)
        if not saetze:
            return False
        # Im Stoerkreis eines gegnerischen Funkwagens (seit 0.34.111) kommt
        # nichts durch.
        gestoert = getattr(self.g, "funk_gestoert", None)
        if gestoert is not None and gestoert(self.k):
            return False
        jetzt = self.g.welt.zeit
        if not wichtig:
            if self.funk_sperre > 0.0:
                return False
            if jetzt - self.funk_zuletzt.get(anlass, -1e9) < b["funk_wiederholen"]:
                return False
        self.k.funkt_rest = b["funk_dauer"]
        if b["callouts"] or getattr(self.g, "funk_an", False):
            self.k.funk = self.rnd.choice(saetze)[:b["funk_laenge"]]
            self.k.funk_rest = b["funk_dauer"]
        self.funk_sperre = b["funk_abstand"]
        self.funk_zuletzt[anlass] = jetzt
        return True

    # ── Wer braucht Schutz ─────────────────────────────────────────
    def kameraden(self) -> list:
        k = self.k
        g = self.g
        if not g.mit_teams:
            return []
        return [x for x in g.kaempfer.values()
                if x is not k and x.lebt and x.team == k.team]

    def schutz_bonus(self, w, schuetzlinge: list):
        """(Bonus, Kamerad), wenn dieser Gegner einem Kameraden nahe ist,
        der Schutz braucht - sonst (0, None)."""
        weite = K.BOTS["feuerschutz_weite"]
        for x in schuetzlinge:
            if x.ebene == w.ebene and x.pos.distance_to(w.pos) < weite:
                return K.BOTS["feuerschutz_bonus"], x
        return 0.0, None

    def letzter_feind(self):
        """(Ort, Ebene, Wesen) des zuletzt gesehenen Gegners, wenn er frisch
        genug ist und auf derselben Ebene - sonst None."""
        k = self.k
        jetzt = self.g.welt.zeit
        bestes = None
        for w, (ort, ebene, zeit) in self.gesehen.items():
            if not kampffaehig(w) or ebene != k.ebene:
                continue
            if jetzt - zeit > K.BOTS["gedaechtnis_taktik"]:
                continue
            if bestes is None or zeit > bestes[3]:
                bestes = (pygame.Vector2(ort), ebene, w, zeit)
        return None if bestes is None else bestes[:3]

    # ── Orte ───────────────────────────────────────────────────────
    def druckpunkt(self, ort, ebene: int):
        """Wohin er schiesst, um einen in Deckung zu halten: direkt neben
        die Deckung, wo die Bahn frei ist - dort muesste er herausschauen.
        Gibt es keine solche Stelle, auf die Deckung selbst."""
        k = self.k
        welt = self.g.welt
        ort = pygame.Vector2(ort)
        hin = ort - k.pos
        if hin.length_squared() < 1.0:
            return ort
        # Kurz gemerkt (seit 0.34.52): wer niederhaelt, fragte die Stelle
        # jedes Bild neu ab - bis zu zehn Linien je Bot und Bild.
        merk = self.__dict__.get("_druck_merk")
        jetzt = welt.zeit
        if (merk is not None and merk[0] == ebene and jetzt - merk[1] < K.BOTS["druck_merken"]
                and merk[2].distance_squared_to(ort) < 64.0
                and merk[3].distance_squared_to(k.pos) < 64.0):
            return pygame.Vector2(merk[4])
        raus = ort
        quer = pygame.Vector2(-hin.y, hin.x).normalize()
        for d in K.BOTS["druck_versatz"]:
            for seite in (self.seite, -self.seite):
                p = ort + quer * (seite * d)
                if welt.schuss_halt(p, ebene):
                    continue
                if welt.deckung(k.pos, p, ebene) == "":
                    raus = p
                    break
            if raus is not ort:
                break
        self._druck_merk = (ebene, jetzt, pygame.Vector2(ort), pygame.Vector2(k.pos), pygame.Vector2(raus))
        return pygame.Vector2(raus)

    def flankenpunkt(self, ort, ebene: int):
        """Eine Stelle seitlich vom Gegner, von der aus nichts zwischen ihm
        und dem Gegner steht. Weg von den Kameraden: zwei an derselben
        Stelle sind keine Flanke."""
        k = self.k
        welt = self.g.welt
        ort = pygame.Vector2(ort)
        weg = k.pos - ort
        weg = weg.normalize() if weg.length_squared() > 1.0 else pygame.Vector2(1, 0)
        andere = [x.pos for x in self.kameraden() if x.ebene == ebene]
        bestes, beste = None, 1e9
        for r in K.BOTS["flanke_radien"]:
            for winkel in (70.0, -70.0, 100.0, -100.0, 130.0, -130.0):
                p = ort + weg.rotate(winkel) * r
                if not welt.frei(p, k.radius + 3, ebene, True):
                    continue
                if welt.deckung(p, ort, ebene) != "":
                    continue
                wert = p.distance_to(k.pos)
                for a in andere:
                    if a.distance_to(p) < 90.0:
                        wert += 150.0
                if wert < beste:
                    bestes, beste = p, wert
        return bestes

    def sammelpunkt(self, ort, ebene: int, von=None, weg_von=None):
        """Wo sich der Trupp vor dem Sturm sammelt: nah am Ziel, aber
        ausser Sicht (eine Mauer dazwischen), und auf seiner Seite.
        Mit `weg_von` (seit 0.34.207) die zweite Seite einer Zange: so weit
        um das Ziel herum, dass sie von einer anderen Seite kommen."""
        k = self.k
        welt = self.g.welt
        ort = pygame.Vector2(ort)
        von = k.pos if von is None else pygame.Vector2(von)
        # Zu Fuss nicht viel weiter als die Luftlinie (seit 0.34.207): hinter
        # einer Mauer, um die der Weg weit herum fuehrt, sammelten sie sich
        # sonst - und liefen auf REIN alle zusammen um die Mauer, vom
        # Eingang weg und wieder zurueck (gesehen in der Probe zur Zange).
        # Ein eigenes Feld, nicht wege.feld_zu: das rechnet hoechstens eins
        # je Bild und gibt sonst das einer anderen Stelle. Es breitet sich
        # nur so weit aus, wie hier gefragt wird (ein paar hundert Kacheln).
        from .wege import Feld
        wege = welt.wege
        breite, hoehe = wege.breite[ebene], wege.hoehe[ebene]
        tx0, ty0 = wege.kachel(ort)
        feld = Feld(breite * hoehe, ty0 * breite + tx0 if 0 <= tx0 < breite and 0 <= ty0 < hoehe else -1,
                    wege._nachbarn(ebene), wege.gebiet[ebene])
        umweg = K.BOTS["sturm_weg_faktor"]
        bestes, beste = None, 1e9
        for r in K.BOTS["sturm_zange_radien" if weg_von is not None else "sturm_sammel"]:
            for i in range(16):
                p = ort + pygame.Vector2(r, 0).rotate(i * 22.5)
                if (weg_von is not None and _winkel_abstand(p - ort, pygame.Vector2(weg_von) - ort)
                        < K.BOTS["sturm_zange_winkel"]):
                    continue
                if not welt.frei(p, k.radius + 6, ebene, True):
                    continue
                if welt.sicht_frei(p, ort, ebene):
                    continue
                tx, ty = wege.kachel(p)
                schritte = feld[ty * breite + tx] if 0 <= tx < breite and 0 <= ty < hoehe else -1
                if schritte < 0 or schritte * K.TILE > r * umweg + 2 * K.TILE:
                    continue
                wert = p.distance_to(von)
                if wert < beste:
                    bestes, beste = p, wert
            if bestes is not None:
                return bestes
        return None

    # ── Im Kampf ───────────────────────────────────────────────────
    def taktik_im_kampf(self, z, sichtbar: bool, ein: dict):
        """Was er statt des gewoehnlichen Kampfes tut, solange er einen
        Gegner im Blick hat: (Laufrichtung, Zielpunkt, frei_feuern) - oder
        None. `Zielpunkt` None heisst: wie immer auf den Gegner. Mit
        `frei_feuern` schiesst er auf den Zielpunkt, auch wenn er den
        Gegner nicht trifft - das ist Niederhalten."""
        k = self.k
        g = self.g
        b = K.BOTS
        jetzt = g.welt.zeit
        # Eine laufende Flanke geht weiter.
        if self.taktik is not None and self.taktik.get("gegen") is z:
            t = self.taktik
            fertig = (jetzt > t["bis"] or k.pos.distance_to(t["ort"]) < 14.0
                      or (sichtbar and self.linie == ""
                          and k.pos.distance_to(t["ort"]) < 60.0))
            if not fertig:
                return self._weg_richtung(t["ort"], t["ebene"], ein), None, False
            self.taktik = None
            self.flanke_pause = b["flanke_pause"]
        # Ein laufendes Niederhalten auch.
        if self.druck_rest > 0.0 and self.druck_gegen is z and self._munition_reicht():
            return pygame.Vector2(0, 0), self.druckpunkt(z.pos, z.ebene), True
        if not (sichtbar and self.linie == "hindernis"):
            return None
        # Er steht hinter einer Kiste. Einer flankiert, die anderen halten
        # ihn nieder - und wer allein ist, geht selbst herum.
        if self.flanke_pause <= 0.0 and rolle_frei(g, z, "flanke", k):
            if self.flanke_starten(z):
                return self._weg_richtung(self.taktik["ort"], self.taktik["ebene"],
                                          ein), None, False
        if self.druck_starten(z):
            return pygame.Vector2(0, 0), self.druckpunkt(z.pos, z.ebene), True
        return None

    def flanke_starten(self, gegen, ort=None, ebene=None) -> bool:
        k = self.k
        ort = pygame.Vector2(gegen.pos) if ort is None else pygame.Vector2(ort)
        ebene = k.ebene if ebene is None else ebene
        punkt = self.flankenpunkt(ort, ebene)
        if punkt is None:
            self.flanke_pause = 2.0     # gleich noch einmal suchen kostet nur
            return False
        self.taktik = dict(art="flanke", ort=punkt, ebene=ebene, gegen=gegen,
                           bis=self.g.welt.zeit + K.BOTS["flanke_zeit"])
        rolle_nehmen(self.g, gegen, "flanke", k, K.BOTS["flanke_zeit"])
        self.wegpunkt = None
        self.funken("flanke")
        return True

    def druck_starten(self, gegen, anlass: str = "druck") -> bool:
        if self.druck_pause > 0.0 or not self._munition_reicht():
            return False
        self.druck_rest = K.BOTS["druck_zeit"]
        self.druck_pause = K.BOTS["druck_zeit"] + K.BOTS["druck_pause"]
        self.druck_gegen = gegen
        rolle_nehmen(self.g, gegen, "druck", self.k, K.BOTS["druck_zeit"])
        self.funken(anlass)
        return True

    def druck_pause_faktor(self) -> float:
        """x Pause zwischen zwei Stoessen beim Niederhalten - hier 1, beim
        Feuerschutz fuer einen Retter kuerzer (bot_goap.py)."""
        return 1.0

    def _munition_reicht(self) -> bool:
        """Niederhalten frisst Munition. Nur, solange mehr als `druck_rest`
        des Gewohnten bleibt - die letzten Schuss sind fuer Treffer."""
        k = self.k
        for name in k.waffen:
            d = K.WAFFEN[name]
            if d.get("art") != "schuss":
                continue
            voll = d.get("magazin", 1) + (k.vorrat_voll(name) if hasattr(k, "vorrat_voll")
                                          else K.MUNITION["vorrat"].get(name, 0))
            hat = k.magazin.get(name, 0) + k.vorrat.get(name, 0)
            if not k.knapp or hat > voll * K.BOTS["druck_rest"]:
                return True
        return False

    # ── Ohne Sicht ─────────────────────────────────────────────────
    def taktik_ohne_sicht(self, dt: float, ein: dict):
        """Kein Gegner im Blick, aber eben noch einer gesehen: niederhalten,
        wo er verschwunden ist, oder aussen herum gehen. Gibt (Laufrichtung,
        Zielpunkt, feuern) zurueck, oder None fuer den gewoehnlichen Weg."""
        k = self.k
        g = self.g
        b = K.BOTS
        jetzt = g.welt.zeit
        letzter = self.letzter_feind()
        # Eine laufende Flanke geht weiter, auch ohne Sicht.
        if self.taktik is not None:
            t = self.taktik
            if jetzt > t["bis"] or k.pos.distance_to(t["ort"]) < 14.0 \
                    or not getattr(t["gegen"], "lebt", False):
                self.taktik = None
                self.flanke_pause = b["flanke_pause"]
            else:
                blick = pygame.Vector2(letzter[0]) if letzter else None
                return self._weg_richtung(t["ort"], t["ebene"], ein), blick, False
        if letzter is None:
            return None
        ort, ebene, w = letzter
        if self.druck_rest > 0.0 and self.druck_gegen is w and self._munition_reicht():
            punkt = self.druckpunkt(ort, ebene)
            return pygame.Vector2(0, 0), punkt, self._abdruecken(dt, punkt, ein)
        # Ein Kamerad braucht Schutz in seiner Naehe, oder einer flankiert
        # ihn gerade: dann halten wir ihn unten.
        schutz = [x for x in self.kameraden() if braucht_schutz(x)
                  and x.ebene == ebene and x.pos.distance_to(ort) < b["feuerschutz_weite"]]
        flankiert = not rolle_frei(g, w, "flanke", k)
        if (schutz or flankiert) and rolle_frei(g, w, "druck", k):
            if self.druck_starten(w, "feuerschutz" if schutz else "druck"):
                punkt = self.druckpunkt(ort, ebene)
                return pygame.Vector2(0, 0), punkt, self._abdruecken(dt, punkt, ein)
        # Ist ein Kamerad frei in der Naehe, stuermen sie lieber zu zweit
        # (stuerme_fuehren plant das gleich) - allein herumzugehen kaeme
        # dem zuvor.
        if self.flanke_pause <= 0.0 and rolle_frei(g, w, "flanke", k) \
                and not self.sturm_moeglich():
            if self.flanke_starten(w, ort, ebene):
                return (self._weg_richtung(self.taktik["ort"], ebene, ein),
                        pygame.Vector2(ort), False)
        return None

    def sturm_moeglich(self) -> bool:
        """Koennte die Mannschaft gerade mit ihm einen Sturm planen?"""
        k = self.k
        g = self.g
        if not g.mit_teams:
            return False
        if getattr(g, "_sturm_pause", {}).get(k.team, -1e9) > g.welt.zeit:
            return False
        if any(p["team"] == k.team for p in getattr(g, "_stuerme", ())):
            return False
        for x in g._bots():
            if (x is not k and x.team == k.team and x.lebt and not x.am_boden
                    and x.ebene == k.ebene and x.hirn is not None
                    and x.hirn.sturm is None and x.hirn.ziel is None
                    and x.pos.distance_to(k.pos) < K.BOTS["sturm_weite"]):
                return True
        return False

    def _sieht_druck_gegen(self) -> bool:
        """Sieht er den, den er niederhaelt, gerade (in der letzten halben
        Sekunde)?"""
        g = getattr(self, "druck_gegen", None)
        e = self.gesehen.get(g) if g is not None else None
        if e is not None and e[2] >= self.g.welt.zeit - 0.5:
            return True
        # Wer naeher steht als die gewohnte Sicht, zaehlt wie gesehen: die
        # Weite gilt nur fuer Schuetzen weit draussen (dort lag der Fehler).
        ort = e[0] if e is not None else getattr(g, "pos", None)
        return ort is None or self.k.pos.distance_to(ort) <= K.BOTS["sicht"]

    def druck_reichweite(self, name=None) -> float:
        """So weit haelt er mit dieser Waffe nieder (seit 0.34.169, K.BOTS
        druck_weite): weiter als er gezielt schiesst, nie weiter als die
        Kugel fliegt - aber nur auf einen Schuetzen, den er nicht sieht (der
        gemeldete Fall: ein Scharfschuetze weit draussen). Wen er sieht, den
        haelt er wie bisher in seiner gewohnten Reichweite nieder (die
        Szenen bergen und feuerschutz sind darauf abgestimmt)."""
        name = name or self.k.waffe_name
        reich = self.reichweite_jetzt(name)
        if self._sieht_druck_gegen():
            return reich
        weit = K.BOTS["druck_weite"].get(name)
        if weit is None:
            return reich
        return max(reich, min(float(weit), float(K.WAFFEN[name].get("reichweite", weit))))

    def _abdruecken(self, dt: float, punkt, ein: dict) -> bool:
        """Auf einen Punkt schiessen, auf den das Fadenkreuz gerade zeigt -
        in Feuerstoessen wie im Kampf, mit der Waffe, die passt."""
        k = self.k
        b = K.BOTS
        abstand = k.pos.distance_to(punkt)
        waffe = self._beste_waffe(abstand)
        if waffe is not None and abstand > self.druck_reichweite(waffe[1]):
            # Auf Weite die Waffe, die so weit niederhalten kann (das MG).
            weiter = [p for p in self._waffen_mit_munition()
                      if self.druck_reichweite(p[1]) >= abstand]
            if weiter:
                waffe = max(weiter, key=lambda p: self.druck_reichweite(p[1]))
        if waffe is None:
            return False
        nr, _name = waffe
        if nr != k.waffe and self.waffen_rest <= 0.0 and k.nachlade_rest <= 0:
            ein["waffe"] = nr
            self.waffen_rest = 1.2
            return False
        if k.magazin.get(k.waffe_name, 0) <= 0:
            if k.nachlade_rest <= 0:
                ein["knoepfe"].append("nachladen")
            return False
        if (k.nachlade_rest > 0 or self.reaktion_rest > 0.0
                or abstand > self.druck_reichweite()):
            return False
        from .bots import _winkel_diff, _winkel_zu
        if abs(_winkel_diff(self.blick, _winkel_zu(k.pos, punkt))) > 6.0:
            return False
        if self.stoss_rest <= 0.0 and self.pause_rest <= 0.0:
            # Je Waffe wie im Kampf (seit 0.34.38): ein MG haelt man auch
            # beim Niederhalten lange.
            self.stoss_rest, self._pause_naechste, _still = self._stoss()
            self._pause_naechste *= self.druck_pause_faktor()
        if self.stoss_rest > 0.0:
            if self.stoss_rest <= dt:
                self.pause_rest = self._pause_naechste
            return True
        return False

    # ── Sturm ──────────────────────────────────────────────────────
    def taktik_sturm(self, dt: float, ein: dict):
        """Der Plan der Mannschaft: (Laufrichtung, Blickpunkt, feuern) -
        oder None. Gefeuert wird hier nur die Granate vor dem Sturm."""
        plan = self.sturm
        if plan is None:
            return None
        k = self.k
        if plan.get("aus") or k not in plan["mitglieder"]:
            self.sturm = None
            return None
        ziel = pygame.Vector2(plan["ziel"])
        if plan["phase"] == "sammeln":
            # Jeder etwas versetzt, damit sie nicht aufeinander stehen -
            # in der Zange je an seinem Sammelpunkt (seit 0.34.207).
            nr = plan["mitglieder"].index(k)
            sammel = plan.get("plaetze", {}).get(k.nummer, plan["sammel"])
            dort = [x for x in plan["mitglieder"]
                    if plan.get("plaetze", {}).get(x.nummer, plan["sammel"]) == sammel]
            nr_dort = dort.index(k) if k in dort else nr
            ort = sammel + (pygame.Vector2(16, 0).rotate(nr_dort * 120.0)
                            if nr_dort else pygame.Vector2(0, 0))
            if k.pos.distance_to(ort) < 18.0:
                bereit = plan.setdefault("bereit", set())
                if k.nummer not in bereit:
                    bereit.add(k.nummer)
                    if nr:
                        self.funken("bereit")
                return pygame.Vector2(0, 0), ziel, False
            return self._weg_richtung(ort, plan["ebene"], ein), ziel, False
        # Hinein - der Erste wirft vorher, wenn er noch eine Granate hat.
        if self.sturm_wurf is not None and self.wurf_phase <= 0.0:
            self.wurf_platz = self._wurf_platz()
            if self.wurf_platz >= 0:
                self.wurf_phase = 0.45
                self.funken("granate", wichtig=True)
            else:
                self.sturm_wurf = None
        if self.wurf_phase > 0.0 and self.sturm_wurf is not None:
            will, punkt, werfen, _z = self._werfen(dt, ein, _Ort(*self.sturm_wurf))
            if werfen or self.wurf_phase <= 0.0:
                self.sturm_wurf = None
            return will, punkt, bool(werfen)
        return self._weg_richtung(ziel, plan["ebene"], ein), ziel, False


# ══════════════════════════════════════════════════════════════════
# Die Mannschaft: gemeinsam stuermen
# ══════════════════════════════════════════════════════════════════

def _winkel_abstand(a, b) -> float:
    """Wie weit zwei Richtungen auseinander liegen, 0 bis 180 Grad."""
    if a.length_squared() < 1e-6 or b.length_squared() < 1e-6:
        return 0.0
    return abs((a.angle_to(b) + 180.0) % 360.0 - 180.0)


def stuerme_fuehren(g, dt: float) -> None:
    """Beim Gastgeber, einmal je Schritt: laufende Stuerme weiterschalten,
    und wo zwei oder mehr Bots einer Mannschaft wissen, wo ein Gegner
    steckt, einen neuen planen. Gerechnet wird nur alle `sturm_takt`."""
    b = K.BOTS
    g._sturm_takt = getattr(g, "_sturm_takt", 0.0) - dt
    if g._sturm_takt > 0.0:
        return
    g._sturm_takt = b["sturm_takt"]
    stuerme = g.__dict__.setdefault("_stuerme", [])
    pausen = g.__dict__.setdefault("_sturm_pause", {})
    jetzt = g.welt.zeit
    for plan in list(stuerme):
        plan["mitglieder"] = [x for x in plan["mitglieder"]
                              if x.lebt and not x.am_boden
                              and g.kaempfer.get(x.nummer) is x]
        if len(plan["mitglieder"]) < 2 or jetzt > plan["bis"]:
            _sturm_ende(g, plan)
            continue
        if plan["phase"] == "sammeln":
            da = len(plan.get("bereit", ())) >= len(plan["mitglieder"])
            if da or jetzt > plan["sammeln_bis"]:
                plan["phase"] = "rein"
                plan["bis"] = jetzt + b["sturm_rein_zeit"]
                fuehrer = plan["mitglieder"][0]
                fuehrer.hirn.funken("rein", wichtig=True)
                fuehrer.hirn.sturm_wurf = (pygame.Vector2(plan["ziel"]), plan["ebene"])
        elif plan["phase"] == "rein":
            if all(x.pos.distance_to(plan["ziel"]) < 30.0 for x in plan["mitglieder"]):
                _sturm_ende(g, plan)
    if not g.mit_teams:
        return
    for team in range(len(K.TEAMS["namen"])):
        if pausen.get(team, -1e9) > jetzt or any(p["team"] == team for p in stuerme):
            continue
        # Wer in einem Trupp ist (seit 0.34.39), stuermt mit seinem Trupp,
        # nicht mit irgendwem aus der Mannschaft.
        frei = [x for x in g._bots()
                if x.team == team and x.lebt and not x.am_boden
                and x.hirn is not None and x.hirn.sturm is None
                and x.hirn.ziel is None and x.hirn.taktik is None
                and getattr(x.hirn, "trupp", None) is None]
        for a in frei:
            hinweis = a.hirn.letzter_feind()
            if hinweis is None:
                continue
            ort, ebene, _w = hinweis
            mit = [x for x in frei if x is not a and x.ebene == ebene
                   and x.pos.distance_to(a.pos) < b["sturm_weite"]]
            if not mit:
                continue
            # Nur in Ueberzahl (seit 0.34.44): sonst stuermten drei gegen
            # drei aus ihrer Deckung heraus, gesehen in der Aufnahme.
            if hasattr(a.hirn, "feind_orte"):
                bekannt = len(a.hirn.feind_orte())          # GOAP: auch gehoert und gesagt
            else:
                bekannt = sum(1 for w in a.hirn.gesehen if kampffaehig(w))
            if max(1, bekannt) * b["sturm_ueberzahl"] > len(mit[:b["sturm_leute"] - 1]) + 1:
                continue
            sammel = a.hirn.sammelpunkt(ort, ebene)
            if sammel is None:
                continue
            leute = [a] + mit[:b["sturm_leute"] - 1]
            # Die Zange (seit 0.34.207, gewuenscht: "mehr zusammen agieren
            # und mit ihrem Trupp von mehreren Seiten stuermen"): ab drei
            # Leuten sammelt sich jeder Zweite auf einer anderen Seite des
            # Ziels, ausser Sicht - und auf REIN kommen alle zugleich.
            plaetze = {}
            zange = None
            if len(leute) >= b["sturm_zange_ab"]:
                zweite = leute[1::2]
                mitte = sum((x.pos for x in zweite), pygame.Vector2()) / len(zweite)
                zange = a.hirn.sammelpunkt(ort, ebene, von=mitte, weg_von=sammel)
                if zange is not None:
                    for i, x in enumerate(leute):
                        plaetze[x.nummer] = pygame.Vector2(zange if i % 2 else sammel)
            sammeln = b["sturm_sammeln_zeit"] + (b["sturm_zange_mehr"] if zange is not None else 0.0)
            plan = dict(team=team, mitglieder=leute, alle=list(leute), ziel=pygame.Vector2(ort),
                        ebene=ebene, sammel=sammel, zange=zange, plaetze=plaetze,
                        zange_leute={x.nummer for x in zweite} if zange is not None else set(),
                        phase="sammeln", sammeln_bis=jetzt + sammeln,
                        bis=jetzt + sammeln + b["sturm_rein_zeit"] + 2.0)
            for x in plan["mitglieder"]:
                x.hirn.sturm = plan
                x.hirn.wegpunkt = None
            a.hirn.funken("sammeln", wichtig=True)
            stuerme.append(plan)
            pausen[team] = jetzt + b["sturm_pause"]
            break


def _sturm_ende(g, plan) -> None:
    plan["aus"] = True
    # Alle, nicht nur wer noch dabei ist: wer unterwegs fiel und wieder
    # aufstand, hielte den alten Plan sonst fest und stuermte nie wieder.
    for x in plan.get("alle", plan["mitglieder"]):
        if getattr(x, "hirn", None) is not None and x.hirn.sturm is plan:
            x.hirn.sturm = None
            x.hirn.sturm_wurf = None
    stuerme = getattr(g, "_stuerme", [])
    if plan in stuerme:
        stuerme.remove(plan)


def unterdrueckung_pruefen(g) -> None:
    """Kugeln, die knapp an einem Bot vorbeifliegen, halten ihn unten -
    wie jeden, der weiss, was ihm da um die Ohren pfeift."""
    from .entities import Geschoss
    bots = [x for x in g._bots() if x.lebt and getattr(x, "hirn", None) is not None]
    if not bots:
        return
    weite = K.BOTS["unterdrueckt_weite"]
    for gs in g.welt.wesen:
        if not isinstance(gs, Geschoss) or not gs.lebt:
            continue
        if getattr(gs, "_fass_einmal", False):
            # Vom Fass abgeprallt (seit 0.34.170): taumelt kraftlos, und seine
            # Richtung zeigt nicht mehr zum Schuetzen - sie verriete die Peilung.
            continue
        for x in bots:
            if gs.ebene != x.ebene or gs.quelle_fraktion == x.fraktion:
                continue
            if gs.pos.distance_squared_to(x.pos) < weite * weite:
                if x.hirn.unterdrueckt <= 0.0:
                    x.hirn.funken("beschuss")
                x.hirn.unterdrueckt = K.BOTS["unterdrueckt_zeit"]
                x.hirn.kugel_vorbei()
                # Weckt nur, wer ruhig war (seit 0.34.208, K.BOTS denktakt).
                x.hirn.wecken("schuss", nur_ruhig=True)
                # Woher sie kam (seit 0.34.164): auch eine Kugel, die vorbeigeht,
                # verraet die Richtung des Schuetzen.
                peilen = getattr(g, "schuss_peilen", None)
                if peilen is not None:
                    peilen(x, getattr(gs, "von", None))
