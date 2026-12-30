"""
DUSTFRONT - Fadenkreuz, Maus und Bildschirmfoto (seit 0.34.227)
===============================================================

Alles rund ums Fenster, was mit der Welt nichts zu tun hat:

* **Fadenkreuz.** Bis 0.34.226 zielte man mit dem Mauspfeil von Windows. Jetzt
  ist der Zeiger im Gefecht ein Fadenkreuz (GRAFIK: Form, Farbe, Groesse), im
  Menue wieder der Pfeil. Es ist ein echter Mauszeiger des Systems und kein
  gezeichnetes Bild: so haengt es nie hinter der Hand her, auch bei 20 Bildern.
  Seit 0.34.254 waechst es mit dem Fenster mit (`Zeiger.mass`).
* **Maus festhalten.** Mit zwei Bildschirmen rutschte die Maus beim Zielen
  hinaus, und der naechste Klick traf ein anderes Programm. Solange man
  spielt, bleibt sie im Fenster (VIDEO: MAUS FESTHALTEN); in jedem Menue und
  beim Wechsel des Fensters ist sie sofort frei.
* **Bildschirmfoto** (F12): als PNG in den Ordner Bilder, im eigenen Faden,
  damit das Spiel nicht haengt.

Ob gerade gezielt wird, sagt die oberste Szene ueber `zielt_mit_maus()`.
"""

from __future__ import annotations

import math
import threading
import time
from pathlib import Path

import pygame

from . import config as K, pfade

FORMEN = ("kreuz", "punkt", "kreis", "winkel", "pfeil")
FARBEN = {
    "creme": (246, 226, 188), "gruen": (120, 255, 120), "tuerkis": (90, 240, 235),
    "gelb": (255, 232, 70), "pink": (255, 110, 220), "rot": (255, 84, 70),
}
GROESSEN = {"klein": 15, "mittel": 23, "gross": 33}    # Bildschirmpixel bei Mass 1
SKALA_1 = 3.0              # Mass 1: ein Spielpixel ist 3 Bildschirmpixel (1920 x 1080)
MASS_BIS = 4.0
RAND = (16, 11, 8)


def _ungerade(x: float) -> int:
    """Die kleinste ungerade Zahl ab x: nur so gibt es eine Mitte."""
    n = int(math.ceil(x - 1e-6))
    return n if n % 2 else n + 1


def bild(form: str, farbe: str, groesse: str, mass: float = 1.0) -> pygame.Surface | None:
    """Das Fadenkreuz als Bild, None fuer den Pfeil des Systems. Immer mit
    dunklem Rand: auf Schnee und auf Sand muss man es gleich gut sehen.
    `mass`: so viel groesser und dicker als auf 1920 x 1080."""
    if form not in FORMEN or form == "pfeil":
        return None
    grund = GROESSEN.get(groesse, GROESSEN["mittel"])
    n = _ungerade(grund * mass)
    f = FARBEN.get(farbe, FARBEN["creme"])
    dick = _ungerade((3 if grund >= 33 else 1) * mass)
    rand = max(1, int(round(mass)))
    b = pygame.Surface((n + 2 * rand, n + 2 * rand), pygame.SRCALPHA)
    m = (n + 2 * rand) // 2
    h = dick // 2
    p = _ungerade(mass)                          # der Punkt in der Mitte
    mitte = (m - p // 2, m - p // 2, p, p)
    luft = max(2, n // 6)
    teile = []                                   # Rechtecke, erst dunkel, dann hell
    if form == "kreuz":
        lang = n // 2 - luft
        teile = [(m - h, m - n // 2, dick, lang), (m - h, m + luft + 1, dick, lang),
                 (m - n // 2, m - h, lang, dick), (m + luft + 1, m - h, lang, dick),
                 mitte]
    elif form == "punkt":
        k = max(1, n // 11)
        teile = [(m - k, m - k, 2 * k + 1, 2 * k + 1)]
    elif form == "winkel":
        a, l = n // 2 - max(1, h), max(3, n // 4)      # mit h: sonst fehlt aussen der Rand
        for sx in (-1, 1):
            for sy in (-1, 1):
                x, y = m + sx * a, m + sy * a
                teile += [(min(x, x - sx * l), y - h, l + 1, dick), (x - h, min(y, y - sy * l), dick, l + 1)]
        teile.append(mitte)
    elif form == "kreis":
        r = n // 2 - 1
        pygame.draw.circle(b, RAND, (m, m), r + rand, dick + 2 * rand)
        pygame.draw.circle(b, f, (m, m), r, dick)
        teile = [mitte]
    for r in teile:
        pygame.draw.rect(b, RAND, pygame.Rect(r).inflate(2 * rand, 2 * rand))
    for r in teile:
        pygame.draw.rect(b, f, r)
    return b


def fenster_skala(app) -> float:
    """Fensterpixel je Spielpixel - auch wenn die Grafikkarte vergroessert
    (dann ist `app.skala` 1)."""
    masse = getattr(app, "_fenster_masse", None)
    if not callable(masse) or getattr(app, "fenster", None) is None:
        return SKALA_1
    b, h = masse()
    return max(0.25, min(b / K.GAME_W, h / K.GAME_H))


class Zeiger:
    """Haengt an der App und wird je Bild einmal gefragt (`fuehren`)."""

    def __init__(self, app) -> None:
        self.app = app
        self.stand = None                        # was gerade gilt: (Form, Farbe, Groesse, Mass) oder None
        self.fest = False                        # Maus im Fenster gehalten?
        self.im_fokus = True

    def mass(self) -> float:
        """Wie viel groesser als auf 1920 x 1080 das Fadenkreuz sein muss,
        damit es im Bild gleich gross ist (seit 0.34.254). Vorher hatte es
        ueberall dieselben Pixel: auf feinen Bildschirmen waren die Striche
        ein Viertel Spielpixel duenn und verschwanden vor Sand und Rauch.
        Nie kleiner als 1 - im kleinen Fenster saehe man sonst nichts."""
        return round(min(MASS_BIS, max(1.0, fenster_skala(self.app) / SKALA_1)), 2)

    def _soll(self):
        oben = self.app.oben
        frage = getattr(oben, "zielt_mit_maus", None)
        zielt = bool(frage()) if callable(frage) else False
        o = self.app.opt
        form = (o["fadenkreuz"], o["fadenkreuz_farbe"], o["fadenkreuz_groesse"])
        halten = o["maus_halten"]
        fest = zielt and self.im_fokus and (halten == "immer" or (halten == "vollbild" and self.app.vollbild))
        return (form + (self.mass(),) if zielt and form[0] != "pfeil" else None), fest

    def fuehren(self) -> None:
        """Nur bei einer Aenderung geht etwas ans System."""
        if getattr(self.app, "touch", None) is not None:
            return
        form, fest = self._soll()
        if form != self.stand:
            self.stand = form
            self._setzen(form)
        if fest != self.fest:
            self.fest = fest
            self._halten(fest)

    def neu_setzen(self) -> None:
        """Nach einem neuen Fenster: es kennt weder Zeiger noch Sperre."""
        self.stand, self.fest = "neu", False

    def fokus(self, da: bool) -> None:
        """Zurueck aus einem anderen Fenster wird der Zeiger neu gesetzt: was
        Windows inzwischen damit gemacht hat, weiss das Spiel nicht."""
        self.im_fokus = da
        if da:
            self.stand = "neu"

    def loslassen(self) -> None:
        """Beim Verlassen der Schleife: Pfeil und freie Maus fuers Hauptmenue."""
        if self.stand is not None:
            self.stand = None
            self._setzen(None)
        if self.fest:
            self.fest = False
            self._halten(False)

    def _setzen(self, form) -> None:
        if self.app.headless:
            return
        try:
            b = bild(*form) if form is not None else None
            if b is None:
                pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_ARROW)
            else:
                pygame.mouse.set_cursor(pygame.cursors.Cursor((b.get_width() // 2, b.get_height() // 2), b))
        except (pygame.error, TypeError, ValueError):
            pass                                 # dann bleibt der Pfeil

    def _halten(self, an: bool) -> None:
        if self.app.headless:
            return
        try:
            pygame.event.set_grab(an)
        except pygame.error:
            pass


# ---- Bildschirmfoto ------------------------------------------------------------

def foto_ordner() -> Path | None:
    """`Bilder/Dustfront` des Benutzers, sonst `bilder` neben den
    Einstellungen (immer dort im tragbaren Betrieb), sonst None."""
    kandidaten = []
    if not pfade.tragbar():
        for name in ("Pictures", "Bilder"):
            if (Path.home() / name).is_dir():
                kandidaten.append(Path.home() / name / pfade.NAME)
    eigener = pfade.ordner()
    if eigener is not None:
        kandidaten.append(eigener / "bilder")
    for weg in kandidaten:
        try:
            weg.mkdir(parents=True, exist_ok=True)
            return weg
        except OSError:
            continue
    return None


def foto_sichern(flaeche: pygame.Surface, ordner: Path | None = None, warten: bool = False) -> str:
    """Das Bild ablegen. Gibt zurueck, was man dem Spieler sagt."""
    ziel = ordner if ordner is not None else foto_ordner()
    if ziel is None:
        return "KEIN PLATZ FÜR DAS BILD: NIRGENDS DARF GESCHRIEBEN WERDEN"
    stamm = time.strftime("dustfront_%Y-%m-%d_%H-%M-%S")
    datei = ziel / (stamm + ".png")
    nr = 2
    while datei.exists():
        datei = ziel / ("%s_%d.png" % (stamm, nr))
        nr += 1
    try:
        datei.touch()                            # belegt den Namen, zwei schnelle Druecke sind zwei Bilder
    except OSError:
        return "DAS BILD LIESS SICH NICHT SPEICHERN"

    def schreiben() -> None:
        try:
            pygame.image.save(flaeche, str(datei))
        except (pygame.error, OSError):
            pass
    faden = threading.Thread(target=schreiben, name="bildschirmfoto", daemon=True)
    faden.start()
    if warten:
        faden.join()
    return "BILD GESPEICHERT: %s" % datei
