"""
DUSTFRONT - Spielmusik (seit 0.34.221)
======================================

Gewuenscht (Liste "Neue Sachen"): "Spiel Musik". Ohne neue Dateien zum
Herunterladen: die Musik wird beim ersten Start einmal im Hintergrund
erzeugt (ein paar Sekunden, das Spiel laeuft derweil) und dann im
Datenordner abgelegt (`musik/`), beim naechsten Start nur noch geladen.

Aufbau: ein Stueck in d-Moll, 92 Schlaege je Minute, vier Takte
(Dm - B - F - C), die sich wiederholen - aus vier **Ebenen**, die immer
zugleich laufen und nur lauter oder leiser werden:

* FLAECHE   weiche Akkorde (Dreieck, leicht verstimmt, langsam ein- und ausblendend)
* MELODIE   ein Arpeggio darueber, mit Echo
* BASS      gezupfte Achtel auf dem Grundton
* TROMMEL   Kick, Snare, Hi-Hat

Im Menue klingen nur Flaeche und Melodie. Im Gefecht kommen Bass und
Trommel dazu, und je mehr um einen herum los ist (schiessen, getroffen
werden: `Gefecht.musik_staerke`), desto lauter werden sie. Weil alle
Ebenen gleich lang sind und im selben Augenblick starten, bleiben sie im
Takt - die Mischung aendert sich, das Stueck nicht.

Seit 0.34.223 spielt sie vom Hauptmenue an durch. Bis dahin kam sie nach dem
ersten Gefecht nie zurueck (`Klaenge.stille` hielt alle Kanaele an), und im
vollen Gefecht nahm der naechste Knall ihr den Kanal weg: geraeumt wurde immer
der, der am laengsten spielt. Beides laesst ihre Kanaele jetzt in Ruhe
(audio._effekt_kanaele). Haelt sie trotzdem jemand an, setzt der Faden sie nach
`PAUSE` s mit allen Ebenen zugleich neu ein.

Die Lautstaerke folgt dem Regler MUSIK (Einstellungen > TON) mal GESAMT.
Ohne Fenster (Tests, Werkzeuge) spielt nichts.
"""

from __future__ import annotations

import array
import math
import random
import threading
import time
import wave
from pathlib import Path

import pygame

from . import config as K

# Was sich an der Komposition aendert, braucht eine neue Fassung - sonst
# liegt im Datenordner noch die alte und wird geladen.
FASSUNG = 2
EBENEN = ("flaeche", "melodie", "bass", "trommel")
# Seit 0.34.230 gehoeren der Musik auch die Kanaele der eigenen Stuecke
# (musikspieler.py) - direkt nach den Ebenen. Die Klaenge nehmen erst die danach.
RESERVIERT = len(EBENEN) + int(K.MUSIK_EIGEN["kanaele"])

# So lange bleibt es still, nachdem jemand alle Kanaele angehalten hat.
PAUSE = 0.6

# Lautstaerke je Ebene: (Menue, Gefecht ruhig, Gefecht heftig).
MISCHUNG = {
    "flaeche": (0.85, 0.70, 0.60),
    "melodie": (0.55, 0.25, 0.50),
    "bass":    (0.00, 0.35, 0.85),
    "trommel": (0.00, 0.15, 0.90),
}

TEMPO = 92.0                       # Schlaege je Minute
TAKTE = 4
# Die Akkorde (Grundton in Hz, Toene als Halbtoene ueber dem Grundton).
AKKORDE = ((146.83, (0, 3, 7)),    # d-Moll
           (116.54, (0, 4, 7)),    # B-Dur
           (174.61, (0, 4, 7)),    # F-Dur
           (130.81, (0, 4, 7)))    # C-Dur


def _halbton(f: float, n: int) -> float:
    return f * (2.0 ** (n / 12.0))


# ---- Erzeugen ---------------------------------------------------------------

def _laenge(rate: int) -> int:
    return int(rate * 60.0 / TEMPO * 4 * TAKTE)


def _flaeche(rate: int) -> list:
    n = _laenge(rate)
    raus = [0.0] * n
    takt = n // TAKTE
    ein, aus = int(rate * 0.6), int(rate * 0.9)
    for t, (grund, toene) in enumerate(AKKORDE):
        start = t * takt
        for ton in toene:
            for verstimmt in (-0.003, 0.003):
                f = _halbton(grund, ton) * (1.0 + verstimmt)
                schritt = f / rate
                phase = 0.0
                # Ueber das Taktende hinaus ausklingen lassen (in den naechsten
                # Takt hinein, am Ende wieder vorn - die Schleife ist nahtlos).
                for i in range(takt + aus):
                    a = 1.0
                    if i < ein:
                        a = i / ein
                    elif i > takt:
                        a = 1.0 - (i - takt) / aus
                    phase += schritt
                    p = phase - int(phase)
                    wert = (4.0 * p - 1.0) if p < 0.5 else (3.0 - 4.0 * p)    # Dreieck
                    raus[(start + i) % n] += wert * a * 0.06
    return raus


def _melodie(rate: int) -> list:
    n = _laenge(rate)
    raus = [0.0] * n
    schlag = n // (TAKTE * 4)
    achtel = schlag // 2
    dauer = int(rate * 0.45)
    muster = (0, 1, 2, 1, 2, 3, 2, 1)          # Arpeggio: Akkordtoene auf und ab
    for t, (grund, toene) in enumerate(AKKORDE):
        leiter = [_halbton(grund * 2, x) for x in toene] + [grund * 4]
        for j, stufe in enumerate(muster):
            f = leiter[stufe]
            start = t * (n // TAKTE) + j * achtel
            schritt = f / rate
            phase = 0.0
            for i in range(dauer):
                phase += schritt
                p = phase - int(phase)
                wert = 1.0 if p < 0.3 else -1.0      # schmaler Puls: hell, aber nicht schrill
                huelle = math.exp(-i / (rate * 0.12))
                v = wert * huelle * 0.035
                k = (start + i) % n
                raus[k] += v
                # Echo nach drei Achteln, leiser.
                raus[(k + achtel * 3) % n] += v * 0.35
    return raus


def _bass(rate: int) -> list:
    n = _laenge(rate)
    raus = [0.0] * n
    achtel = n // (TAKTE * 8)
    dauer = int(achtel * 0.95)
    for t, (grund, _toene) in enumerate(AKKORDE):
        f0 = grund / 2.0
        for j in range(8):
            f = f0 * (2.0 if j in (3, 7) else 1.0)        # zwei Achtel eine Oktave hoeher
            start = t * (n // TAKTE) + j * achtel
            schritt = f / rate
            phase = 0.0
            for i in range(dauer):
                phase += schritt
                p = phase - int(phase)
                wert = 2.0 * p - 1.0                       # Saege
                huelle = math.exp(-i / (rate * 0.09))
                raus[(start + i) % n] += wert * huelle * 0.11
    return raus


def _trommel(rate: int) -> list:
    n = _laenge(rate)
    raus = [0.0] * n
    rnd = random.Random(92)
    achtel = n // (TAKTE * 8)
    for a in range(TAKTE * 8):
        start = a * achtel
        im_takt = a % 8
        if im_takt in (0, 4, 7):                           # Kick
            phase = 0.0
            for i in range(int(rate * 0.28)):
                f = 45.0 + 95.0 * math.exp(-i / (rate * 0.03))
                phase += f / rate
                raus[(start + i) % n] += math.sin(2 * math.pi * phase) * math.exp(-i / (rate * 0.11)) * 0.42
        if im_takt in (2, 6):                              # Snare
            alt = 0.0
            for i in range(int(rate * 0.2)):
                r = rnd.uniform(-1.0, 1.0)
                alt = alt * 0.4 + r * 0.6
                ton = math.sin(2 * math.pi * 190.0 * i / rate) * 0.3
                raus[(start + i) % n] += (alt + ton) * math.exp(-i / (rate * 0.055)) * 0.2
        # Hi-Hat auf jedem Achtel: Rauschen, nur der helle Teil.
        alt = 0.0
        laut = 0.07 if im_takt % 2 else 0.05
        for i in range(int(rate * 0.045)):
            r = rnd.uniform(-1.0, 1.0)
            hell = r - alt
            alt = r
            raus[(start + i) % n] += hell * math.exp(-i / (rate * 0.012)) * laut
    return raus


_BAUER = {"flaeche": _flaeche, "melodie": _melodie, "bass": _bass, "trommel": _trommel}


def erzeugen(name: str, rate: int) -> array.array:
    """Eine Ebene als 16-Bit-Proben, einkanalig."""
    werte = _BAUER[name](rate)
    # 1.5: gemessen lag die Mischung bei -25 dBFS - unter den Klaengen gut,
    # aber bei Regler 60 kaum zu hoeren.
    return array.array("h", [max(-32767, min(32767, int(v * 32767 * 1.5))) for v in werte])


def _datei(name: str, rate: int) -> Path | None:
    try:
        from . import pfade
        ordner = pfade.ordner()
    except Exception:
        ordner = None
    if ordner is None:
        return None
    return ordner / "musik" / ("%s_%d_%d.wav" % (name, FASSUNG, rate))


def _laden_oder_bauen(name: str, rate: int, kanaele: int):
    """Aus dem Datenordner, sonst erzeugen und dort ablegen."""
    datei = _datei(name, rate)
    if datei is not None and datei.is_file():
        try:
            return pygame.mixer.Sound(str(datei))
        except pygame.error:
            pass
    mono = erzeugen(name, rate)
    if kanaele == 2:
        proben = array.array("h", bytes(len(mono) * 4))
        proben[0::2] = mono
        proben[1::2] = mono
    else:
        proben = mono
    if datei is not None:
        try:
            datei.parent.mkdir(parents=True, exist_ok=True)
            # Aeltere Fassungen dieser Ebene wegraeumen, sie werden nie mehr geladen.
            for alt in datei.parent.glob("%s_*.wav" % name):
                if alt != datei:
                    alt.unlink()
            with wave.open(str(datei), "wb") as w:
                w.setnchannels(kanaele)
                w.setsampwidth(2)
                w.setframerate(rate)
                w.writeframes(proben.tobytes())
        except OSError:
            pass
    return pygame.mixer.Sound(buffer=proben.tobytes())


# ---- Abspielen ----------------------------------------------------------------

class Musik:
    """Ein Faden baut die Ebenen und regelt dann zehnmal je Sekunde ihre
    Lautstaerke. Die Spielschleife sagt nur, was gerade los ist."""

    def __init__(self) -> None:
        self.laut = 0.6             # Regler MUSIK mal GESAMT
        # Wie viel von dieser Musik klingt (seit 0.34.230): 1 ohne eigene
        # Stuecke; mit ihnen fuellt sie nur noch die Luecken (musikspieler.fueller).
        self.anteil = 1.0
        self.stimmung = "menue"
        self.staerke = 0.0          # 0 ruhig bis 1 heftig (nur im Gefecht)
        self._jetzt = {name: 0.0 for name in EBENEN}
        self._kanaele: dict = {}
        self._klaenge: dict = {}
        self._stumm_seit = None
        self._faden = None
        self._halt = False
        self.bereit = False

    def starten(self) -> None:
        if self._faden is not None and self._faden.is_alive():
            return
        if not pygame.mixer.get_init():
            return
        self._halt = False
        # Die ersten Kanaele gehoeren der Musik; die Klaenge suchen sich die
        # anderen (Sound.play nimmt keinen reservierten). Gleich hier, nicht
        # erst im Faden: die eigenen Stuecke (seit 0.34.230) warten nicht, bis
        # die eingebaute Musik gebaut ist.
        try:
            pygame.mixer.set_reserved(RESERVIERT)
        except pygame.error:
            return
        from . import musikspieler
        eigen = musikspieler.spieler()
        eigen.basis = len(EBENEN)
        eigen.starten()
        self._faden = threading.Thread(target=self._lauf, name="musik", daemon=True)
        self._faden.start()

    def anhalten(self) -> None:
        """Vor dem Beenden: der Faden darf den Mischer nicht mehr anfassen."""
        from . import musikspieler
        if musikspieler.SPIELER is not None:
            musikspieler.SPIELER.anhalten()
        self._halt = True
        if self._faden is not None and self.bereit:
            self._faden.join(0.5)
        self.bereit = False
        for k in self._kanaele.values():
            try:
                k.stop()
            except pygame.error:
                pass

    def _lauf(self) -> None:
        try:
            rate, _groesse, kanaele = pygame.mixer.get_init()
            self._klaenge = {name: _laden_oder_bauen(name, rate, kanaele) for name in EBENEN}
            if self._halt:
                return
            pygame.mixer.set_reserved(RESERVIERT)
            self._kanaele = {name: pygame.mixer.Channel(i) for i, name in enumerate(EBENEN)}
            self._anstimmen()
            self.bereit = True
        except (pygame.error, OSError, ValueError, TypeError):
            return
        while not self._halt:
            try:
                self._wachen()
                self._regeln(0.1)
            except pygame.error:
                return                    # der Mischer ist zu: starten() faengt neu an
            time.sleep(0.1)

    def _anstimmen(self) -> None:
        """Alle Ebenen zugleich von vorn, aus der Stille."""
        self._stumm_seit = None
        for name, k in self._kanaele.items():
            self._jetzt[name] = 0.0
            k.stop()
            k.set_volume(0.0)
        for name, k in self._kanaele.items():
            k.play(self._klaenge[name], loops=-1)

    def laeuft(self) -> bool:
        """Spielen alle Ebenen, und auf ihren Kanaelen nichts anderes?"""
        return bool(self._kanaele) and all(
            k.get_busy() and k.get_sound() is self._klaenge[name] for name, k in self._kanaele.items())

    def _wachen(self) -> None:
        """Hat jemand die Kanaele angehalten? Dann nach einer kurzen Pause neu
        einsetzen - alle zusammen, sonst liefen sie nicht mehr im Takt."""
        if self.laeuft():
            self._stumm_seit = None
        elif self._stumm_seit is None:
            self._stumm_seit = time.monotonic()
        elif time.monotonic() - self._stumm_seit >= PAUSE:
            self._anstimmen()

    def ziel(self, name: str) -> float:
        m = MISCHUNG[name]
        if self.stimmung != "gefecht":
            soll = m[0]
        else:
            s = max(0.0, min(1.0, self.staerke))
            soll = m[1] + (m[2] - m[1]) * s
        return soll * self.laut * self.anteil

    def _regeln(self, dt: float) -> None:
        from . import musikspieler
        if musikspieler.SPIELER is not None:
            self.anteil = musikspieler.SPIELER.fueller
        for name, k in self._kanaele.items():
            soll = self.ziel(name)
            jetzt = self._jetzt[name]
            # Langsam ueberblenden: hoch in gut einer Sekunde, runter in drei.
            schritt = dt * (0.8 if soll > jetzt else 0.3)
            jetzt = min(soll, jetzt + schritt) if soll > jetzt else max(soll, jetzt - schritt)
            self._jetzt[name] = jetzt
            k.set_volume(jetzt)


MUSIK = Musik()


def _lautstaerke(opt) -> None:
    if opt is None:
        return
    try:
        MUSIK.laut = opt["ton_gesamt"] / 100.0 * opt["ton_musik"] / 100.0
    except (KeyError, TypeError):
        pass
    _eigen_laut(MUSIK.laut)


def _eigen_laut(laut: float) -> None:
    from . import musikspieler
    if musikspieler.SPIELER is not None:
        musikspieler.SPIELER.laut = laut


def im_hauptmenue(opt) -> None:
    """Aus dem Hauptmenue (rustfront_menu), beim Start und nach jedem Spiel:
    die ruhige Fassung, mit der Lautstaerke aus den Optionen."""
    _lautstaerke(opt)
    MUSIK.stimmung = "menue"
    from . import musikspieler
    eigen = musikspieler.spieler()
    eigen.lagen = {"hauptmenue"}
    eigen.funk = False
    MUSIK.starten()


def aus_app(app) -> None:
    """Je Bild aus der Spielschleife: Lautstaerke aus den Optionen, Stimmung
    aus der obersten Szene (hat sie `musik_staerke`, ist es ein Gefecht)."""
    _lautstaerke(getattr(app, "opt", None))
    if getattr(app, "stumm", False):
        MUSIK.laut = 0.0               # Fenster im Hintergrund (seit 0.34.227)
        _eigen_laut(0.0)
    stapel = getattr(app, "stapel", None)
    # Die eigene Musik (seit 0.34.230): welche Lagen gelten, und ob gerade
    # ein Funkbild laeuft (dann ein wenig leiser).
    from . import musiklagen, musikspieler
    eigen = musikspieler.spieler()
    eigen.lagen = musiklagen.aus_stapel(stapel)
    eigen.funk = musiklagen.funk_laeuft(stapel)
    oben = stapel[-1] if stapel else None
    probe = getattr(oben, "musik_laut", None)
    if callable(probe) and not getattr(app, "stumm", False):
        # Das MUSIK-STUDIO probiert eigene Regler aus, ohne die Einstellungen
        # des Spiels anzufassen.
        MUSIK.laut = probe()
        _eigen_laut(MUSIK.laut)
    fn = getattr(oben, "musik_staerke", None)
    if callable(fn):
        wert = fn()
        if wert is None:
            MUSIK.stimmung = "menue"
        else:
            MUSIK.stimmung = "gefecht"
            MUSIK.staerke = float(wert)
    else:
        MUSIK.stimmung = "menue"
