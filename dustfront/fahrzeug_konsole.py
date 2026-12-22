"""
DUSTFRONT - Die Konsole im Fahrzeug
===================================

Seit 0.34.196 (gewuenscht: "dieser Text, der immer angezeigt wird, zum
Beispiel im Heli oder im Fahrzeug, das gefaellt mir nicht. Macht dafuer eine
eigene UI ... an die Seiten ... und dann so anzeigen, wie viele Rockets und
so man noch hat ... neu und innovativ ... dass einem direkt klar ist").

Vorher stand unter jedem Fahrzeug Zeile um Zeile Text: welche Taste was
tut, die Munition als "KANONE 120  RAKETEN 24/24  LENK 4/4", der Zustand
("FAHREN: AB 30 PX/S HEBT ER AB"). Jetzt steht nichts mehr am Fahrzeug, und
an den Raendern sitzt eine Konsole, die man auf einen Blick liest:

    links    der Zustand: das Fahrzeug selbst als Umriss, der sich von
             unten mit seinem Leben fuellt (gruen, gelb, rot), daneben bei
             Helis der Hoehenmesser mit den Flugstufen, am Boden der
             Startlauf bis zum Abheben
    rechts   je Waffe ein Modul, die Munition als das, was sie ist: der
             Gurt als Patronen, die Raketenkaesten von vorn mit vollen und
             leeren Rohren, die Lenkraketen an ihren Schienen, die Bomben,
             die Granate im Rohr mit dem Ladekreis, der heisse Lauf

Oben links an jedem Modul die Taste als Zeichen (Maus links/rechts, eine
Tastenkappe) - ohne Satz dazu. Kurze Woerter nur fuer einen Zustand, den
man sonst nicht saehe (ZU TIEF, ZU WEIT, BAUT AUF).

Die Konsole liest nur und aendert nichts. Sie laeuft beim Gastgeber und
beim Gast aus denselben Werten, die das Netz ohnehin meldet; wo eine Uhr
beim Gast fehlt (Ladezeit), laeuft dort ein Lauflicht statt eines Balkens.
"""

from __future__ import annotations

import math

import pygame

from . import config as K
from .font import SCHRIFT

W, H = K.GAME_W, K.GAME_H
SCHATTEN = (8, 6, 4)
PLATTE = (12, 9, 7, 206)
KANTE = (66, 52, 38)
KANTE_HELL = (104, 84, 60)
MESSING = (206, 164, 78)
MESSING_DK = (120, 90, 40)
LEER = (30, 24, 19)
LEER_RAND = (58, 46, 35)
STAHL = (178, 174, 160)
STAHL_DK = (92, 90, 82)


def _text(ziel, text, x, y, farbe, ausrichtung="links"):
    SCHRIFT.zeichnen(ziel, text, int(x), int(y), farbe, 1, ausrichtung=ausrichtung,
                     schatten=SCHATTEN)


def _mischen(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _bogen(ziel, farbe, mitte, radius, anteil, dicke=2):
    """Ein Kreisbogen von oben im Uhrzeigersinn, `anteil` 0..1."""
    if anteil <= 0.0:
        return
    n = max(3, int(28 * anteil))
    punkte = []
    for i in range(n + 1):
        a = -math.pi / 2 + math.tau * anteil * i / n
        punkte.append((mitte[0] + math.cos(a) * radius, mitte[1] + math.sin(a) * radius))
    pygame.draw.lines(ziel, farbe, False, punkte, dicke)


# ---- Die Daten: was ein Fahrzeug an Waffen und Zustand hat -----------------

class Modul:
    """Eine Waffe (oder ein Geraet) in der Konsole. `art` waehlt das Bild:
    gurt, rohre, werfer, lenk, bomben, granate, hitze, magazin, tank,
    schild, betrieb, anhang. `laden` 0..1 ist der Ladestand des naechsten
    Schusses, -1 heisst: er laedt, aber wie weit, weiss man hier nicht."""

    __slots__ = ("art", "name", "taste", "voll", "jetzt", "laden", "bereit", "hitze",
                 "heiss", "zustand", "warnung", "extra")

    def __init__(self, art, name, taste=None, voll=0, jetzt=0, laden=None, bereit=True,
                 hitze=None, heiss=0.0, zustand="", warnung=False, extra=None) -> None:
        self.art, self.name, self.taste = art, name, taste
        self.voll, self.jetzt, self.laden = int(voll), int(jetzt), laden
        self.bereit, self.hitze, self.heiss = bereit, hitze, heiss
        self.zustand, self.warnung, self.extra = zustand, warnung, extra


def _anteil(rest, dauer):
    """Ladestand aus einer Restzeit: 0 eben angefangen, 1 fertig."""
    if dauer <= 0.0:
        return 1.0
    return max(0.0, min(1.0, 1.0 - float(rest) / float(dauer)))


def _mg_modul(b, taste="lmb"):
    """Ein MG ohne Magazin, das heiss wird (K.FAHRZEUG_WAFFEN hitze)."""
    name = getattr(b, "mg_waffe", None)
    d = K.FAHRZEUG_WAFFEN.get(name or "", {})
    if not d.get("hitze"):
        return None
    return Modul("hitze", "MG", taste, hitze=float(getattr(b, "mg_hitze", 0.0)),
                 heiss=float(getattr(b, "mg_heiss", 0.0)), extra=float(d["hitze"]["sperre"]))


def _mech_magazin(m, name, taste):
    d = K.FAHRZEUG_WAFFEN[m.waffe]
    laden = None if m.rest > 0 else _anteil(m.laden, float(d["nachladen"]))
    return Modul("magazin", name, taste, voll=m.voll, jetzt=m.rest, laden=laden, bereit=m.rest > 0)


def module(b, gast: bool, fahrzeuge=()) -> list:
    """Die Module der Waffen von `b`, von oben nach unten. `fahrzeuge`: alle
    Wagen (fuer den Trosswagen: was er gerade anhaengen koennte)."""
    art = b.art
    raus = []
    if getattr(b, "ist_kampfheli", False):
        w = b.werte
        u = getattr(b, "_uhr", {})
        gurt_voll = int(w["kanone"]["magazin"])
        laden = None
        if b.gurt <= 0:
            laden = -1.0 if gast else _anteil(u.get("gurt", 0.0), float(w["kanone"]["nachladen"]))
        raus.append(Modul("gurt", "KANONE", "lmb", gurt_voll, b.gurt, laden, b.gurt > 0))
        r, lk = w["raketen"], w["lenkraketen"]
        luft = getattr(b, "luft", False)
        for art_m, name, taste, zahl, d, uhr in (("rohre", "RAKETEN", "rmb", b.raketen, r, "rak_laden"),
                                                 ("lenk", "LENKRAKETEN", "f", b.lenkraketen, lk, "lenk_laden")):
            laden = None
            if zahl < int(d["magazin"]):
                dauer = float(d["nachladen_luft"] if luft else d["nachladen_boden"])
                laden = -1.0 if gast else _anteil(u.get(uhr, dauer), dauer)
            raus.append(Modul(art_m, name, taste, int(d["magazin"]), zahl, laden, zahl > 0))
    elif art == "tragschrauber":
        w = b.werte
        voll = int(w["bomben"])
        laden = None
        if b.bomben < voll:
            dauer = float(w["bomben_nachladen_luft"] if b.luft else w["bomben_nachladen"])
            rest = float(getattr(b, "_bomben_rest", 0.0))
            laden = _anteil(rest, dauer) if rest > 0.0 else -1.0
        raus.append(Modul("bomben", "BOMBEN", "lmb", voll, b.bomben, laden,
                          b.bomben > 0 and b.luft and not getattr(b, "bomben_fall", None)))
    elif art in ("panzer", "jagdpanzer"):
        waffe = "jagdkanone" if art == "jagdpanzer" else "kanone"
        dauer = float(K.FAHRZEUG_WAFFEN[waffe]["takt"])
        rest = float(getattr(b, "takt", {}).get("kanone", 0.0))
        raus.append(Modul("granate", "KANONE", "lmb", 1, 1 if rest <= 0.0 else 0,
                          None if rest <= 0.0 else _anteil(rest, dauer), rest <= 0.0))
        mg = _mg_modul(b, "rmb")
        if mg is not None:
            raus.append(mg)
    elif art == "schreiter":
        mg = _mg_modul(b, "lmb")
        if mg is not None:
            raus.append(mg)
        voll = int(K.FAHRZEUG_WAFFEN["mech_raketen"]["magazin"])
        laden = None
        if b.raketen < voll:
            dauer = float(K.FAHRZEUG_WAFFEN["mech_raketen"]["nachladen"])
            laden = -1.0 if gast else _anteil(getattr(b, "_raketen_laden", 0.0), dauer)
        raus.append(Modul("rohre", "RAKETEN", "rmb", voll, b.raketen, laden, b.raketen > 0))
    elif art == "brecher":
        raus.append(_mech_magazin(b.links, "KANONE L", "lmb"))
        raus.append(_mech_magazin(b.rechts, "KANONE R", "rmb"))
    elif art == "glutstampfer":
        t = b.tank
        laden = None if t.rest > 0 else _anteil(t.laden, float(K.FAHRZEUG_WAFFEN[t.waffe]["nachladen"]))
        raus.append(Modul("tank", "FLAMME", "lmb", t.voll, t.rest, laden, t.rest > 0))
        dauer = float(K.FAHRZEUG_WAFFEN["mech_panzerkanone"]["takt"])
        rest = float(b.takt.get("mech_panzerkanone", 0.0))
        raus.append(Modul("granate", "KANONE", "rmb", 1, 1 if rest <= 0.0 else 0,
                          None if rest <= 0.0 else _anteil(rest, dauer), rest <= 0.0))
    elif art == "bollwerk":
        raus.append(_mech_magazin(b.flak_mag, "FLAK", "lmb"))
        stand = float(getattr(b, "schild_stand", 0.0))
        raus.append(Modul("schild", "SCHILD", "rmb", bereit=bool(getattr(b, "schild_oben", False)),
                          zustand="OBEN" if b.schild_oben else ("FÄHRT" if stand > 0.05 else "UNTEN"),
                          extra=stand))
    elif art == "werfer":
        laeuft = list(getattr(b, "nachladen", ()) or ())
        naechst = min((r[0] for r in laeuft), default=None)
        s = K.WERFER["salve"]
        laden = None
        if b.rohre != 63:
            laden = -1.0 if naechst is None else _anteil(naechst, float(s["nachladen_je"]))
        grund = int(getattr(b, "ziel_grund", 3))
        zustand, warnung = "", False
        if b.phase == 0:
            zustand = "EINGEPACKT"
        elif b.phase == 1:
            zustand = "BAUT AUF"
        elif b.einschlaege:
            zustand = "SALVE FLIEGT"
        elif b.bereit and grund != 0:
            zustand, warnung = ("", "ZU NAH", "ZU WEIT", "KEIN ZIEL")[grund], True
        raus.append(Modul("werfer", "SALVE", "lmb", 6, bin(b.rohre & 63).count("1"), laden,
                          bool(b.bereit) and grund == 0, zustand=zustand, warnung=warnung,
                          extra=int(b.rohre) & 63))
        raus.append(_betrieb(b, "AUFBAU", ("FAHRBEREIT", "BAUT AUF", "STEHT", "")))
    elif art == "funkwagen":
        texte = ("FAHRBEREIT", "MAST BAUT AUF", "PEILEN", "")
        m = _betrieb(b, "MAST", texte)
        if b.phase == 2 and getattr(b, "modus", 0) == 1:
            m.zustand = "STÖREN"
        raus.append(m)
    elif art == "spulenwagen":
        rest = float(b.takt.get("blitz", 0.0))
        raus.append(Modul("granate", "BLITZ", "lmb", 1, 1 if rest <= 0.0 else 0,
                          None if rest <= 0.0 else _anteil(rest, float(b.werte["blitz"]["takt"])),
                          rest <= 0.0))
        feld = b.werte["feld"]
        dauer = {1: feld["aufbau"], 2: feld["dauer"], 3: feld["laden"]}.get(int(b.phase), 1.0)
        raus.append(_betrieb(b, "FELD", ("BEREIT", "BAUT AUF", "FELD AKTIV", "LÄDT"), gesamt=dauer))
    elif art == "trosswagen":
        anhang = getattr(b, "anhang", None)
        kand = None
        if anhang is None and fahrzeuge and hasattr(b, "anhang_kandidat"):
            kand = b.anhang_kandidat(fahrzeuge)
        zustand = ""
        if anhang is None:
            zustand = kand.werte.get("name", kand.art).upper() if kand is not None else "FREI"
        raus.append(Modul("anhang", "ANHANG", "rmb", bereit=anhang is not None or kand is not None,
                          zustand=zustand, extra=anhang))
        raus.append(Modul("magazin", "NACHSCHUB", None, int(b.werte.get("entnahmen", 0)),
                          int(getattr(b, "nachschub", 0)), None, int(getattr(b, "nachschub", 0)) > 0))
    else:
        # Buggy, Krad, Panzerwagen, Flakwagen: das MG, wenn es heiss wird
        # (der Vierling des Flakwagens wird es nicht und hat kein Magazin).
        mg = _mg_modul(b, "lmb")
        if mg is not None:
            raus.append(mg)
    return raus


def _betrieb(b, name, texte, gesamt=None) -> Modul:
    """Ein Geraet, das man aufbaut (Werfer, Funkwagen, Spulenwagen): der
    Kreis fuellt sich, solange die Phase laeuft (`phase_rest` von `gesamt`)."""
    phase = int(getattr(b, "phase", 0))
    if gesamt is None:
        gesamt = float(b.werte.get("aufbau", 1.0) or 1.0)
    rest = float(getattr(b, "phase_rest", 0.0))
    laden = None
    if phase in (1, 3):
        laden = _anteil(rest, float(gesamt))
    return Modul("betrieb", name, "rmb", bereit=phase == 2, laden=laden,
                 zustand=texte[phase] if phase < len(texte) else "", extra=phase)


# ---- Die Zeichnung ---------------------------------------------------------

class Konsole:
    """Zeichnet die Konsole fuer das Fahrzeug, in dem man sitzt."""

    def __init__(self) -> None:
        self._wagen_id = None
        self._seit = 0.0
        self._leben_vorher = None
        self._treffer_bis = 0.0
        self._zahlen: dict = {}
        self._blitz: dict = {}
        self._umrisse: dict = {}

    # -- Ganz --
    def zeichnen(self, ziel, g, b, platz: int, jetzt: float) -> None:
        if b is None:
            self._wagen_id = None
            return
        if id(b) != self._wagen_id:
            self._wagen_id = id(b)
            self._seit = jetzt
            self._leben_vorher = None
            self._zahlen.clear()
            self._blitz.clear()
        f = K.KONSOLE
        t = max(0.0, min(1.0, (jetzt - self._seit) / f["einfahren"]))
        rein = 1.0 - (1.0 - t) ** 3
        gast = not getattr(g, "ist_gastgeber", True)
        mods = [] if b.kaputt else module(b, gast, getattr(g, "fahrzeuge", ()))
        # Wer am Steuer sitzt, waehrend vorn ein Schuetze die Waffen fuehrt:
        # die Waffen gedaempft (er sieht sie, schiesst aber nicht).
        fremd = (getattr(b, "ist_kampfheli", False) and platz == 0
                 and getattr(b, "schuetze", None) is not None)
        self._zustand(ziel, g, b, jetzt, int(-f["links_breite"] * (1.0 - rein)))
        self._waffen(ziel, mods, jetzt, int(f["rechts_breite"] * (1.0 - rein)), fremd)

    # -- Links: der Zustand --
    def _zustand(self, ziel, g, b, jetzt, dx) -> None:
        f = K.KONSOLE
        heli = getattr(b, "ist_heli", False)
        breite = f["links_breite"] if heli else f["links_breite"] - 14
        rect = pygame.Rect(6 + dx, f["oben"], breite, 74)
        anteil = max(0.0, min(1.0, b.leben / max(1.0, b.max_leben)))
        if self._leben_vorher is not None and b.leben < self._leben_vorher - 0.5:
            self._treffer_bis = jetzt + f["treffer_blitz"]
        self._leben_vorher = b.leben
        getroffen = jetzt < self._treffer_bis
        rahmen = K.C_RED if getroffen else KANTE
        self._platte(ziel, rect, rahmen)
        # Das Fahrzeug selbst, Nase nach oben; es fuellt sich von unten mit
        # seinem Leben. Darunter die Zahl.
        farbe = (K.C_TEAL if anteil > 0.6 else K.C_AMBER if anteil > 0.3 else K.C_RED)
        if anteil <= 0.3 and int(jetzt * 4) % 2 == 0:
            farbe = _mischen(K.C_RED, K.C_CREAM, 0.35)
        hell, dunkel, mitte = self._umriss(g, b, farbe)
        if hell is not None:
            x = rect.x + 4 + (50 - hell.get_width()) // 2
            y = rect.y + 4 + (50 - hell.get_height()) // 2
            ziel.blit(dunkel, (x, y))
            hoch = int(hell.get_height() * anteil)
            if hoch > 0:
                ziel.blit(hell, (x, y + hell.get_height() - hoch),
                          pygame.Rect(0, hell.get_height() - hoch, hell.get_width(), hoch))
            if heli and not b.kaputt:
                self._rotor(ziel, b, (x + mitte[0], y + mitte[1]), jetzt)
        # Der Lebensbalken unter dem Umriss, in Teilen wie Panzerplatten
        balken = pygame.Rect(rect.x + 5, rect.y + 58, 48, 4)
        pygame.draw.rect(ziel, SCHATTEN, balken.inflate(2, 2))
        teile = 8
        for i in range(teile):
            seg = pygame.Rect(balken.x + i * 6, balken.y, 5, 4)
            voll = max(0.0, min(1.0, anteil * teile - i))
            pygame.draw.rect(ziel, LEER, seg)
            if voll > 0.0:
                pygame.draw.rect(ziel, farbe, (seg.x, seg.y, max(1, int(5 * voll)), 4))
        _text(ziel, "%d" % math.ceil(max(0.0, b.leben)), rect.x + 29, rect.y + 65,
              K.C_RED if getroffen else K.C_CREAM, "mitte")
        if heli:
            self._hoehenmesser(ziel, g, b, pygame.Rect(rect.right - 15, rect.y + 5, 10, 64), jetzt)
        self._tempo(ziel, g, b, pygame.Rect(rect.x, rect.bottom + 3, rect.w, 16), anteil, jetzt)

    def _tempo(self, ziel, g, b, rect, anteil, jetzt) -> None:
        """Unter dem Zustand (seit 0.34.221): wie schnell er faehrt, als
        Leiste mit Strichen - und ist er fast hin, stattdessen rot blinkend
        RAUS mit der Taste zum Aussteigen. Das Tempo liest der Gast aus der
        Bewegung (_tempo_messen), weil ihm `geschw` nicht gemeldet wird."""
        f = K.KONSOLE
        if b.kaputt:
            return
        self._platte(ziel, rect, KANTE)
        if anteil <= f["kritisch"]:
            an = int(jetzt * 4) % 2 == 0
            # In der Luft landet dieselbe Taste, wenn man sie haelt.
            _text(ziel, "%s [%s]" % ("LANDEN" if getattr(b, "in_der_luft", False) else "RAUS",
                                     g._tastenname("nutzen") if hasattr(g, "_tastenname") else "E"),
                  rect.centerx, rect.y + 4,
                  K.C_RED if an else _mischen(K.C_RED, K.C_CREAM, 0.4), "mitte")
            return
        teil = max(0.0, min(1.0, self._tempo_messen(g, b, jetzt) / f["tempo_skala"]))
        striche = 10
        breite = rect.w - 10
        for i in range(striche):
            x = rect.x + 5 + i * breite // striche
            voll = teil * striche > i + 0.15
            hoch = 4 + i // 2
            farbe = (K.C_TEAL if i < 6 else K.C_AMBER if i < 9 else K.C_RED) if voll else LEER
            pygame.draw.rect(ziel, farbe, (x, rect.bottom - 3 - hoch, max(2, breite // striche - 2), hoch))

    def _tempo_messen(self, g, b, jetzt: float) -> float:
        """Das Tempo in px/s, geglaettet. Gemessen ueber `tempo_fenster` s und
        nicht von Bild zu Bild (seit 0.34.223): zwischen zwei Bildern liegt oft
        kein Rechenschritt, und dann stand der Wagen scheinbar."""
        f = K.KONSOLE
        m = self.__dict__.get("_tempo_stand")
        if m is None or m["wagen"] is not b or jetzt < m["zeit"]:
            # Eingestiegen oder umgestiegen: von vorn.
            m = self._tempo_stand = dict(wagen=b, ort=pygame.Vector2(b.pos), zeit=jetzt, roh=0.0, wert=0.0,
                                         bild=jetzt)
        geschw = getattr(b, "geschw", None)
        if geschw is not None and getattr(g, "ist_gastgeber", True):
            m["roh"] = geschw.length()
        elif jetzt - m["zeit"] >= f["tempo_fenster"]:
            m["roh"] = b.pos.distance_to(m["ort"]) / (jetzt - m["zeit"])
            m["ort"], m["zeit"] = pygame.Vector2(b.pos), jetzt
        # Nach der Uhr nachziehen, nicht je Bild - sonst haengt es an der Bildrate.
        dt = max(0.0, min(0.5, jetzt - m["bild"]))
        m["bild"] = jetzt
        m["wert"] += (m["roh"] - m["wert"]) * (1.0 - 0.5 ** (dt / f["tempo_halb"]))
        return m["wert"]

    def _umriss(self, g, b, farbe):
        """Das Bild des Fahrzeugs als Umriss, Nase oben, in 48 Pixeln: hell
        (in `farbe`), dunkel und wo darin die Mitte des Wagens liegt (dort
        sitzt beim Heli der Rotor). Je Bild und Farbe einmal gebaut. Bei den
        Mechs der Rumpf - ihr Grundbild sind nur die Beine."""
        name = getattr(b, "bild", None)
        if not name:
            return None, None, None
        if getattr(b, "ist_mech", False):
            name = b.art + "_rumpf"
        schluessel = (name, farbe)
        fertig = self._umrisse.get(schluessel)
        if fertig is not None:
            return fertig
        try:
            bild = g.renderer.bilder.bild(name)
        except Exception:
            return None, None, None
        maske = pygame.mask.from_surface(bild, 60)
        rahmen = maske.get_bounding_rects()
        if not rahmen:
            return None, None, None
        r = rahmen[0].unionall(rahmen[1:]) if len(rahmen) > 1 else rahmen[0]
        teil = pygame.Surface(r.size, pygame.SRCALPHA)
        teil.blit(bild, (0, 0), r)
        # Die Mitte des Bildes (dort steht der Wagen) im Ausschnitt; nach der
        # Drehung um 90 Grad gegen den Uhrzeiger wird (x, y) zu (y, Breite - x).
        mx, my = bild.get_width() / 2.0 - r.x, bild.get_height() / 2.0 - r.y
        teil = pygame.transform.rotate(teil, 90)
        mass = 48.0 / max(teil.get_width(), teil.get_height())
        mitte = (my * mass, (r.width - mx) * mass)
        klein = pygame.transform.smoothscale(teil, (max(1, int(teil.get_width() * mass)),
                                                    max(1, int(teil.get_height() * mass))))
        m = pygame.mask.from_surface(klein, 70)
        hell = m.to_surface(setcolor=farbe + (235,), unsetcolor=(0, 0, 0, 0))
        # Die Zeichnung schimmert durch: Kanten und Platten bleiben sichtbar.
        innen = klein.copy()
        innen.fill((255, 255, 255, 80), special_flags=pygame.BLEND_RGBA_MULT)
        hell.blit(innen, (0, 0))
        dunkel = m.to_surface(setcolor=(44, 36, 28, 230), unsetcolor=(0, 0, 0, 0))
        umriss = m.outline()
        for p in umriss:
            hell.set_at(p, _mischen(farbe, (255, 255, 255), 0.35) + (255,))
            dunkel.set_at(p, (84, 68, 50, 255))
        if len(self._umrisse) > 24:
            self._umrisse.clear()
        self._umrisse[schluessel] = (hell, dunkel, mitte)
        return hell, dunkel, mitte

    def _rotor(self, ziel, b, mitte, jetzt) -> None:
        """Ueber dem Umriss eines Helis die Rotorscheibe: ein Hauch von Kreis
        und die Blaetter, die sich drehen, solange er laeuft (wie im Bild:
        `_rotor_w` aus luft.py)."""
        w = b.werte
        radius = 21
        blaetter = int(w.get("rotor_blaetter", 2))
        lauf = float(getattr(b, "_rotor_n", 1.0 if getattr(b, "luft", False) else 0.0))
        flaeche = pygame.Surface((radius * 2 + 2, radius * 2 + 2), pygame.SRCALPHA)
        c = (radius + 1, radius + 1)
        pygame.draw.circle(flaeche, (220, 236, 230, int(26 + 40 * lauf)), c, radius)
        pygame.draw.circle(flaeche, (220, 236, 230, int(50 + 60 * lauf)), c, radius, 1)
        winkel = math.radians(float(getattr(b, "_rotor_w", jetzt * 900.0 * lauf)))
        for i in range(blaetter):
            a = winkel + math.tau * i / blaetter
            ende = (c[0] + math.cos(a) * (radius - 1), c[1] + math.sin(a) * (radius - 1))
            pygame.draw.line(flaeche, (236, 240, 228, int(110 + 100 * (1.0 - lauf))), c, ende, 1)
        ziel.blit(flaeche, (int(mitte[0]) - c[0], int(mitte[1]) - c[1]))

    def _hoehenmesser(self, ziel, g, b, r, jetzt) -> None:
        """Die Flughoehe: eine Leiter mit einer Sprosse je Flugstufe, der
        Zeiger dort, wo er fliegt. Am Boden fuellt sich unten der Startlauf
        bis zum Abheben; beim Landen laeuft ein Pfeil nach unten; zu tief
        vor einer hoeheren Tafel blinkt sie rot."""
        f = b.werte
        ebenen = max(1, len(getattr(g.welt, "ebenen", ())))
        pygame.draw.rect(ziel, (20, 15, 11), r)
        pygame.draw.rect(ziel, KANTE, r, 1)
        boden = r.bottom - 3
        hoch = float(f["hoehe"]) + float(f.get("stufe_px", 44.0)) * (ebenen - 1)
        for i in range(ebenen):
            y = boden - int((r.height - 8) * (float(f["hoehe"]) + float(f.get("stufe_px", 44.0)) * i) / hoch)
            pygame.draw.line(ziel, KANTE_HELL, (r.x + 2, y), (r.right - 3, y))
        pygame.draw.line(ziel, MESSING_DK, (r.x + 1, boden), (r.right - 2, boden))
        h = max(0.0, float(getattr(b, "hoehe", 0.0)))
        y = boden - int((r.height - 8) * min(1.0, h / hoch))
        zu_tief = getattr(b, "zu_tief", 0.0) > 0.0
        farbe = K.C_RED if zu_tief and int(jetzt * 6) % 2 == 0 else K.C_TEAL
        if getattr(b, "luft", False):
            pygame.draw.polygon(ziel, farbe, [(r.x - 3, y - 3), (r.x + 1, y), (r.x - 3, y + 3)])
            pygame.draw.line(ziel, farbe, (r.x + 1, y), (r.right - 2, y))
            if getattr(b, "landen", False):
                for i in range(2):
                    yy = y + 4 + int((jetzt * 18 + i * 6) % 12)
                    if yy < boden - 1:
                        pygame.draw.polygon(ziel, K.C_AMBER, [(r.centerx - 2, yy), (r.centerx + 2, yy),
                                                              (r.centerx, yy + 2)])
        else:
            # Am Boden: der Startlauf (Tempo bis `abheben`), als Saeule von unten.
            v = getattr(b, "geschw", pygame.Vector2()).length()
            teil = max(0.0, min(1.0, v / max(1.0, float(f["abheben"]))))
            hoehe_s = int((r.height - 8) * 0.35 * teil)
            if hoehe_s > 0:
                pygame.draw.rect(ziel, K.C_AMBER, (r.x + 3, boden - hoehe_s, r.width - 6, hoehe_s))
        if zu_tief:
            _text(ziel, "ZU TIEF", r.centerx, r.bottom + 3, K.C_RED, "mitte")

    # -- Rechts: die Waffen --
    def _waffen(self, ziel, mods, jetzt, dx, fremd) -> None:
        f = K.KONSOLE
        if not mods:
            return
        hoehen = [self._modul_hoehe(m) for m in mods]
        gesamt = sum(hoehen) + f["luecke"] * (len(mods) - 1)
        y = max(f["oben"], (H - gesamt) // 2 - 14)
        breite = f["rechts_breite"]
        x = W - 6 - breite + dx
        for i, (m, h) in enumerate(zip(mods, hoehen)):
            r = pygame.Rect(x, y, breite, h)
            schluessel = (i, m.art)
            alt = self._zahlen.get(schluessel)
            if alt is not None and m.jetzt < alt:
                self._blitz[schluessel] = jetzt + f["schuss_blitz"]
            self._zahlen[schluessel] = m.jetzt
            blitz = jetzt < self._blitz.get(schluessel, 0.0)
            self._modul(ziel, r, m, jetzt, blitz, fremd)
            y += h + f["luecke"]

    @staticmethod
    def _modul_hoehe(m) -> int:
        return {"gurt": 30, "rohre": 38, "werfer": 34, "lenk": 38, "bomben": 34,
                "granate": 34, "hitze": 26, "magazin": 26, "tank": 26, "schild": 24,
                "betrieb": 28, "anhang": 26}.get(m.art, 26)

    def _platte(self, ziel, r, rahmen, akzent=None) -> None:
        """Eine Platte der Konsole: gekappte Ecken, dunkel durchscheinend,
        eine helle Kante oben; links ein Streifen in der Farbe des Zustands."""
        from . import ui
        ui.kasten(ziel, r, rahmen, PLATTE, 3)
        pygame.draw.line(ziel, (40, 31, 23), (r.x + 3, r.y + 1), (r.right - 4, r.y + 1))
        if akzent is not None:
            pygame.draw.line(ziel, akzent, (r.x + 1, r.y + 4), (r.x + 1, r.bottom - 5), 2)

    def _modul(self, ziel, r, m, jetzt, blitz, fremd) -> None:
        if m.warnung:
            akzent = K.C_RED
        elif m.laden is not None and not m.bereit:
            akzent = K.C_TEAL
        elif m.bereit:
            akzent = K.C_AMBER
        else:
            akzent = K.C_MUTED_DK
        if fremd:
            akzent = K.C_MUTED_DK
        rahmen = KANTE_HELL if blitz else KANTE
        self._platte(ziel, r, rahmen, akzent)
        # Kopf: Taste als Zeichen, Name, rechts die Zahl
        x = r.x + 6
        if m.taste:
            x = self._taste(ziel, x, r.y + 4, m.taste) + 4
        _text(ziel, m.name, x, r.y + 4, K.C_MUTED if not fremd else K.C_MUTED_DK)
        zahl = self._zahl_text(m)
        if zahl:
            farbe = (K.C_RED if (m.voll and m.jetzt <= 0) else
                     K.C_AMBER_LT if blitz else K.C_CREAM)
            if fremd:
                farbe = K.C_MUTED_DK
            if m.art in ("rohre", "lenk", "bomben"):
                # Gross rechts neben dem Bild: die Zahl, auf die man schaut.
                SCHRIFT.zeichnen(ziel, zahl, r.right - 5, r.y + 15, farbe, 2, ausrichtung="rechts",
                                 schatten=SCHATTEN)
            else:
                _text(ziel, zahl, r.right - 5, r.y + 4, farbe, "rechts")
        innen = pygame.Rect(r.x + 6, r.y + 13, r.width - 11, r.height - 16)
        getattr(self, "_bild_" + m.art, self._bild_magazin)(ziel, innen, m, jetzt)
        if fremd:
            s = pygame.Surface(r.size, pygame.SRCALPHA)
            s.fill((12, 9, 7, 120))
            ziel.blit(s, r.topleft)

    @staticmethod
    def _zahl_text(m) -> str:
        if m.art in ("gurt", "rohre", "lenk", "bomben", "magazin", "tank", "werfer"):
            return "%d" % m.jetzt
        return ""

    def _taste(self, ziel, x, y, taste) -> int:
        """Die Taste als kleines Zeichen: eine Maus (links oder rechts hell)
        oder eine Tastenkappe mit dem Buchstaben. Gibt den rechten Rand."""
        if taste in ("lmb", "rmb"):
            r = pygame.Rect(x, y - 1, 6, 9)
            pygame.draw.rect(ziel, SCHATTEN, r.move(1, 1), border_radius=2)
            pygame.draw.rect(ziel, (60, 48, 36), r, border_radius=2)
            seite = pygame.Rect(x if taste == "lmb" else x + 3, y - 1, 3, 4)
            pygame.draw.rect(ziel, K.C_AMBER, seite, border_top_left_radius=2 if taste == "lmb" else 0,
                             border_top_right_radius=2 if taste == "rmb" else 0)
            pygame.draw.line(ziel, (24, 18, 14), (x + 3, y - 1), (x + 3, y + 2))
            pygame.draw.rect(ziel, K.C_MUTED, r, 1, border_radius=2)
            return r.right
        buchstabe = {"f": "F", "r": "R", "e": "E"}.get(taste, taste[:1].upper())
        r = pygame.Rect(x, y - 1, 9, 9)
        pygame.draw.rect(ziel, SCHATTEN, r.move(1, 1), border_radius=2)
        pygame.draw.rect(ziel, (52, 42, 32), r, border_radius=2)
        pygame.draw.rect(ziel, K.C_MUTED, r, 1, border_radius=2)
        SCHRIFT.zeichnen(ziel, buchstabe, r.centerx + 1, y, K.C_AMBER, 1, ausrichtung="mitte")
        return r.right

    def _lade_balken(self, ziel, r, laden, jetzt) -> None:
        """Ein duenner Ladebalken (oder ein Lauflicht, wenn der Stand fehlt)."""
        pygame.draw.rect(ziel, LEER, r)
        if laden is None:
            return
        if laden < 0.0:
            x = r.x + int((jetzt * 40.0) % max(1, r.width + 8)) - 8
            pygame.draw.rect(ziel, K.C_TEAL, pygame.Rect(x, r.y, 8, r.height).clip(r))
        else:
            pygame.draw.rect(ziel, K.C_TEAL, (r.x, r.y, max(1, int(r.width * laden)), r.height))

    # -- Die Bilder je Art --
    def _bild_gurt(self, ziel, r, m, jetzt) -> None:
        """Der Gurt: Patronen in zwei Reihen, jede steht fuer gleich viele
        Schuss; verschossene bleiben als dunkle Glieder. Er leert sich von
        rechts (dort laeuft er in die Kanone)."""
        reihe = (r.width + 1) // 4
        stueck = reihe * 2
        je = max(1.0, m.voll / float(stueck))
        voll = int(math.ceil(m.jetzt / je)) if m.jetzt > 0 else 0
        if m.laden is not None and m.jetzt <= 0:
            voll = int(stueck * max(0.0, m.laden)) if m.laden >= 0.0 else 0
        for i in range(stueck):
            zeile, spalte = divmod(i, reihe)
            x = r.x + spalte * 4
            y = r.y + zeile * 7
            pygame.draw.rect(ziel, (26, 20, 15), (x, y + 5, 4, 1))           # das Glied
            if i < voll:
                pygame.draw.rect(ziel, MESSING_DK, (x, y + 1, 3, 4))
                pygame.draw.rect(ziel, MESSING, (x, y + 1, 2, 4))
                pygame.draw.rect(ziel, STAHL, (x, y, 3, 1))
            else:
                pygame.draw.rect(ziel, LEER_RAND, (x, y + 1, 3, 4), 1)
        if m.laden is not None and m.jetzt <= 0:
            self._lade_balken(ziel, pygame.Rect(r.x, r.bottom - 1, r.width, 1), m.laden, jetzt)

    def _rohr(self, ziel, mitte, voll: bool, laden=None) -> None:
        """Ein Rohr von vorn: voll der helle Kopf der Rakete mit Glanzpunkt,
        leer ein schwarzes Loch mit Rand (laedt es, waechst der Ring)."""
        x, y = int(mitte[0]), int(mitte[1])
        pygame.draw.circle(ziel, (10, 8, 6), (x, y), 3)
        if voll:
            pygame.draw.circle(ziel, (206, 200, 182), (x, y), 2)
            ziel.set_at((x + 1, y + 1), (120, 112, 96))
            ziel.set_at((x - 1, y - 1), (250, 246, 232))
        else:
            pygame.draw.circle(ziel, LEER_RAND, (x, y), 3, 1)
            if laden is not None and laden >= 0.0:
                _bogen(ziel, K.C_TEAL, (x, y), 3, laden, 1)

    def _bild_rohre(self, ziel, r, m, jetzt) -> None:
        """Die Raketenkaesten von vorn: je Kasten ein Kreis voller Rohre. Volle
        Rohre zeigen den Kopf der Rakete, leere sind dunkle Loecher, das
        naechste, das geladen wird, bekommt einen Ring."""
        kaesten = 2 if m.voll >= 12 else 1
        je = int(math.ceil(m.voll / float(kaesten)))
        radius = 10
        for k in range(kaesten):
            cx = r.x + radius + 2 + k * (radius * 2 + 6)
            cy = r.y + radius + 1
            pygame.draw.circle(ziel, (36, 30, 24), (cx, cy), radius + 1)
            pygame.draw.circle(ziel, (78, 72, 54), (cx, cy), radius + 1, 1)
            # Die Rohre: ein Ring aussen, der Rest innen
            orte = []
            aussen = min(je, 8)
            for i in range(aussen):
                a = math.tau * i / aussen - math.pi / 2
                orte.append((cx + math.cos(a) * 6.5, cy + math.sin(a) * 6.5))
            innen = je - aussen
            for i in range(innen):
                a = math.tau * i / max(1, innen) - math.pi / 4
                orte.append((cx + math.cos(a) * 2.4, cy + math.sin(a) * 2.4) if innen > 1 else (cx, cy))
            # Die Kaesten leeren sich abwechselnd (wie die Salve sie verschiesst).
            in_diesem = (m.jetzt + (kaesten - 1 - k)) // kaesten
            for i, p in enumerate(orte):
                voll = i < in_diesem
                naechstes = (not voll and i == in_diesem and m.laden is not None
                             and (m.jetzt % kaesten) == k)
                self._rohr(ziel, p, voll, m.laden if naechstes else None)
        if m.laden is not None and m.laden < 0.0:
            self._lade_balken(ziel, pygame.Rect(r.x, r.bottom - 1, r.width, 1), m.laden, jetzt)

    def _bild_werfer(self, ziel, r, m, jetzt) -> None:
        """Der Werfer von hinten: sechs Rohre in zwei Reihen, im Takt des
        Bits (b.rohre)."""
        bits = int(m.extra or 0)
        kasten = pygame.Rect(r.x, r.y, 38, 18)
        pygame.draw.rect(ziel, (36, 30, 24), kasten)
        pygame.draw.rect(ziel, (78, 72, 54), kasten, 1)
        for i in range(6):
            reihe, spalte = divmod(i, 3)
            p = (kasten.x + 7 + spalte * 12, kasten.y + 5 + reihe * 8)
            self._rohr(ziel, p, bool(bits & (1 << i)))
        if m.zustand:
            _text(ziel, m.zustand, kasten.right + 4, r.y + 5, K.C_RED if m.warnung else K.C_MUTED)
        elif m.bereit:
            if int(jetzt * 2.5) % 2 == 0:
                pygame.draw.rect(ziel, K.C_AMBER, kasten.inflate(2, 2), 1)
        if m.laden is not None:
            self._lade_balken(ziel, pygame.Rect(r.x, r.bottom - 1, r.width, 1), m.laden, jetzt)

    def _bild_lenk(self, ziel, r, m, jetzt) -> None:
        """Die Lenkraketen an ihren Schienen: zwei Paare, Nase oben. Eine
        leere Schiene zeigt nur den Umriss; die naechste fuellt sich von
        unten, waehrend sie geladen wird."""
        n = max(1, m.voll)
        for i in range(n):
            paar, seite = divmod(i, 2)
            x = r.x + 4 + paar * 26 + seite * 8
            y = r.y
            lang = 18
            pygame.draw.line(ziel, (60, 50, 38), (x - 1, y + 2), (x - 1, y + lang))      # Schiene
            if i < m.jetzt:
                pygame.draw.rect(ziel, STAHL_DK, (x, y + 3, 4, lang - 3))
                pygame.draw.rect(ziel, STAHL, (x, y + 3, 3, lang - 4))
                pygame.draw.polygon(ziel, (60, 64, 60), [(x, y + 3), (x + 3, y + 3), (x + 1, y)])
                pygame.draw.line(ziel, K.C_RED, (x, y + 6), (x + 3, y + 6))
                pygame.draw.polygon(ziel, STAHL_DK, [(x - 1, y + lang), (x, y + lang - 4), (x, y + lang)])
                pygame.draw.polygon(ziel, STAHL_DK, [(x + 4, y + lang), (x + 3, y + lang - 4), (x + 3, y + lang)])
            else:
                pygame.draw.rect(ziel, LEER_RAND, (x, y + 3, 4, lang - 3), 1)
                if i == m.jetzt and m.laden is not None and m.laden >= 0.0:
                    h = int((lang - 4) * m.laden)
                    if h > 0:
                        pygame.draw.rect(ziel, K.C_TEAL_DK, (x + 1, y + lang - 1 - h, 2, h))
        if m.laden is not None and m.laden < 0.0:
            self._lade_balken(ziel, pygame.Rect(r.x, r.bottom - 1, r.width, 1), m.laden, jetzt)

    def _bild_bomben(self, ziel, r, m, jetzt) -> None:
        """Die Bomben: Blechdosen mit gelbem Band; die ladende fuellt sich."""
        for i in range(max(1, m.voll)):
            x = r.x + 2 + i * 14
            y = r.y
            koerper = pygame.Rect(x, y + 3, 9, 13)
            if i < m.jetzt:
                pygame.draw.rect(ziel, (70, 66, 56), koerper, border_radius=3)
                pygame.draw.rect(ziel, (132, 126, 108), koerper.inflate(-3, -2), border_radius=2)
                pygame.draw.rect(ziel, K.C_AMBER, (x, y + 8, 9, 2))
                pygame.draw.line(ziel, (210, 200, 170), (x + 4, y + 2), (x + 5, y))           # Lunte
            else:
                pygame.draw.rect(ziel, LEER_RAND, koerper, 1, border_radius=3)
                if i == m.jetzt and m.laden is not None and m.laden >= 0.0:
                    h = int(11 * m.laden)
                    if h > 0:
                        pygame.draw.rect(ziel, K.C_TEAL_DK, (x + 2, y + 15 - h, 5, h))
        if not m.bereit and m.jetzt > 0:
            _text(ziel, "IN DER LUFT", r.x + 2 + max(1, m.voll) * 14 + 2, r.y + 6, K.C_MUTED_DK)
        if m.laden is not None and m.laden < 0.0:
            self._lade_balken(ziel, pygame.Rect(r.x, r.bottom - 1, r.width, 1), m.laden, jetzt)

    def _bild_granate(self, ziel, r, m, jetzt) -> None:
        """Eine Granate im Rohr, mit dem Ladekreis darum. Bereit leuchtet sie."""
        c = (r.x + 9, r.y + 8)
        pygame.draw.circle(ziel, (20, 15, 11), c, 9)
        pygame.draw.circle(ziel, LEER_RAND, c, 9, 1)
        if m.bereit:
            puls = 0.5 + 0.5 * math.sin(jetzt * 5.0)
            pygame.draw.circle(ziel, _mischen(K.C_AMBER, K.C_AMBER_LT, puls), c, 9, 2)
        elif m.laden is not None:
            _bogen(ziel, K.C_TEAL, c, 8, max(0.0, m.laden), 2)
        # Die Granate von der Seite: Huelse Messing, Geschoss Stahl
        farbe_h = MESSING if m.bereit else MESSING_DK
        pygame.draw.rect(ziel, farbe_h, (c[0] - 2, c[1] - 1, 5, 6))
        pygame.draw.polygon(ziel, STAHL if m.bereit else STAHL_DK,
                            [(c[0] - 2, c[1] - 1), (c[0] + 2, c[1] - 1), (c[0], c[1] - 6)])
        text = "BEREIT" if m.bereit else ("%d%%" % int(100 * m.laden) if m.laden and m.laden > 0 else "LÄDT")
        _text(ziel, text, c[0] + 13, c[1] - 3, K.C_AMBER if m.bereit else K.C_TEAL)

    def _bild_hitze(self, ziel, r, m, jetzt) -> None:
        """Der Lauf, der heiss wird: kalt grau, dann gluehend; ueberhitzt
        blinkt er rot, und darunter laeuft die Sperre ab."""
        lauf = pygame.Rect(r.x, r.y + 2, r.width - 2, 4)
        pygame.draw.rect(ziel, (40, 36, 32), lauf)
        h = max(0.0, min(1.0, float(m.hitze or 0.0)))
        if m.heiss > 0.0:
            farbe = K.C_RED if int(jetzt * 6) % 2 == 0 else (120, 30, 20)
            pygame.draw.rect(ziel, farbe, lauf)
            sperre = float(m.extra or 1.0)
            self._lade_balken(ziel, pygame.Rect(r.x, lauf.bottom + 3, r.width - 2, 1),
                              _anteil(m.heiss, sperre), jetzt)
        else:
            for i in range(lauf.width):
                t = i / float(max(1, lauf.width - 1))
                if t > h:
                    break
                farbe = _mischen((150, 140, 124), K.C_AMBER, min(1.0, h * 1.6)) if h < 0.6 else \
                    _mischen(K.C_AMBER, K.C_RED, (h - 0.6) / 0.4)
                pygame.draw.line(ziel, farbe, (lauf.x + i, lauf.y), (lauf.x + i, lauf.bottom - 1))
        # Kuehlrippen
        for i in range(lauf.x + 3, lauf.right - 2, 5):
            pygame.draw.line(ziel, (20, 16, 12), (i, lauf.y), (i, lauf.bottom - 1))

    def _bild_magazin(self, ziel, r, m, jetzt) -> None:
        """Ein Magazin: Striche, einer je Schuss (oder je Teil, wenn es viele sind)."""
        n = max(1, min(24, m.voll))
        je = m.voll / float(n) if m.voll else 1.0
        breite = max(2, (r.width + 1) // n)
        voll = int(math.ceil(m.jetzt / je)) if m.jetzt > 0 else 0
        for i in range(n):
            x = r.x + i * breite
            if x + breite - 1 > r.right:
                break
            farbe = MESSING if i < voll else LEER
            pygame.draw.rect(ziel, farbe, (x, r.y + 1, breite - 1, 5))
        if m.laden is not None:
            self._lade_balken(ziel, pygame.Rect(r.x, r.y + 8, r.width, 1), m.laden, jetzt)

    def _bild_tank(self, ziel, r, m, jetzt) -> None:
        """Der Brennstofftank: ein liegender Zylinder, die Fuellung orange."""
        tank = pygame.Rect(r.x, r.y + 1, r.width - 2, 6)
        pygame.draw.rect(ziel, (40, 30, 22), tank, border_radius=3)
        teil = m.jetzt / float(max(1, m.voll))
        if teil > 0.0:
            innen = pygame.Rect(tank.x + 1, tank.y + 1, max(1, int((tank.width - 2) * teil)), tank.height - 2)
            pygame.draw.rect(ziel, K.C_ORANGE, innen, border_radius=2)
            pygame.draw.line(ziel, K.C_AMBER_LT, (innen.x + 1, innen.y), (innen.right - 2, innen.y))
        pygame.draw.rect(ziel, LEER_RAND, tank, 1, border_radius=3)
        if m.laden is not None:
            self._lade_balken(ziel, pygame.Rect(r.x, tank.bottom + 2, r.width - 2, 1), m.laden, jetzt)

    def _bild_schild(self, ziel, r, m, jetzt) -> None:
        """Ein Zustand mit Lampe: an (hell) oder aus."""
        c = (r.x + 4, r.y + 3)
        pygame.draw.circle(ziel, SCHATTEN, c, 4)
        pygame.draw.circle(ziel, K.C_TEAL if m.bereit else (40, 34, 28), c, 3)
        if m.bereit:
            ziel.set_at((c[0] - 1, c[1] - 1), K.C_CREAM)
        if m.zustand and m.zustand != m.name:
            _text(ziel, m.zustand, r.x + 12, r.y, K.C_TEAL if m.bereit else K.C_MUTED)

    def _bild_betrieb(self, ziel, r, m, jetzt) -> None:
        """Ein Geraet, das man aufbaut: der Kreis fuellt sich beim Aufbau,
        steht es, leuchtet er; daneben das Wort fuer den Zustand."""
        c = (r.x + 5, r.y + 5)
        pygame.draw.circle(ziel, (20, 15, 11), c, 5)
        pygame.draw.circle(ziel, LEER_RAND, c, 5, 1)
        if m.bereit:
            pygame.draw.circle(ziel, K.C_TEAL, c, 3)
        elif m.laden is not None and m.laden >= 0.0:
            _bogen(ziel, K.C_TEAL, c, 4, m.laden, 2)
        elif m.laden is not None:
            a = jetzt * 6.0
            ziel.set_at((int(c[0] + math.cos(a) * 3), int(c[1] + math.sin(a) * 3)), K.C_TEAL)
        if m.zustand:
            _text(ziel, m.zustand, r.x + 14, r.y + 2, K.C_TEAL if m.bereit else K.C_MUTED)

    def _bild_anhang(self, ziel, r, m, jetzt) -> None:
        """Was der Trosswagen zieht: der Name des Anhangs oder FREI."""
        if m.extra is not None:
            _text(ziel, m.extra.werte.get("name", m.extra.art).upper(), r.x, r.y + 1, K.C_CREAM)
        elif m.bereit:
            # Ein leerer Wagen steht hinten: blinkend, was RMB anhaengt.
            farbe = K.C_AMBER if int(jetzt * 3) % 2 == 0 else K.C_AMBER_LT
            _text(ziel, "+ " + m.zustand, r.x, r.y + 1, farbe)
        else:
            _text(ziel, m.zustand, r.x, r.y + 1, K.C_MUTED_DK)
