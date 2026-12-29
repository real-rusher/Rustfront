"""
DUSTFRONT - Eigene Musik abspielen (seit 0.34.230)
==================================================

Gewuenscht: eigene Stuecke (ganze Audiodateien) je Situation hineinlegen,
und das Spiel blendet passend ueber. Die Dateien bleiben, wie sie sind:

* Sie liegen im **Datenordner** (pfade.py), Unterordner `eigene_musik/<Lage>/`
  - nicht im Spielordner. AKTUALISIEREN und DATEIEN_PRUEFEN sehen sie nie,
  git auch nicht. (Spaeter, wenn sie ins Repo duerfen: `assets/musik/<Lage>/`
  wird genauso gelesen.)
* Klangfilter (Bass, Hoehen, dumpf, Breite, Lautstaerke) und Anfang/Ende
  wirken nur beim Abspielen, im Speicher. In die Datei wird nie geschrieben;
  die Einstellungen stehen daneben in `musik.json`.

Aufbau:

* `Bibliothek` - welche Stuecke es je Lage gibt, und die Einstellungen.
* `Laden` - ein Faden, der Stuecke dekodiert (und filtert), damit das Bild
  nie auf eine MP3 wartet. Fertige Stuecke bleiben im Speicher, bis
  K.MUSIK_EIGEN["speicher_mb"] voll ist.
* `MusikSpieler` - ein Faden, der 50-mal je Sekunde entscheidet, welche Lage
  klingt, und die Lautstaerken der Stimmen regelt. Eine Stimme ist ein
  Stueck auf einem eigenen Kanal; beim Ueberblenden klingen zwei oder drei.

Wie uebergeblendet wird, steht bei `MusikSpieler._entscheiden`.
"""

from __future__ import annotations

import json
import math
import os
import random
import shutil
import subprocess
import threading
import time
from pathlib import Path

import pygame

from . import config as K
from . import musiklagen as ML

_E = K.MUSIK_EIGEN

try:                                    # nur fuer die Klangfilter
    import numpy as _np
except Exception:                       # noqa: BLE001
    _np = None


def filter_moeglich() -> bool:
    return _np is not None


_ffmpeg_merk = [-1e9, ""]               # (wann gesucht, Pfad)


def ffmpeg_pfad() -> str:
    """Wo ffmpeg liegt, oder "". Gemerkt (seit 0.34.243): gefragt wird je Bild
    im MUSIK-STUDIO und je Datei beim Einlesen, und die Suche durch alle
    Ordner des PATH kostete auf Windows gemessen 12 ms je Bild. Ab und zu neu
    gesucht: wer ffmpeg nachtraeglich installiert, braucht keinen Neustart."""
    jetzt = time.monotonic()
    if jetzt - _ffmpeg_merk[0] > _E["ffmpeg_suche_alle"]:
        _ffmpeg_merk[:] = [jetzt, shutil.which("ffmpeg") or ""]
    return _ffmpeg_merk[1]


def endungen() -> tuple:
    """Was sich hineinlegen laesst - mit ffmpeg auch die zweite Liste."""
    return tuple(_E["direkt"]) + (tuple(_E["mit_ffmpeg"]) if ffmpeg_pfad() else ())


# ═══════════════════════════════════════════════════════════════════════════
# Bibliothek: Dateien und Einstellungen
# ═══════════════════════════════════════════════════════════════════════════

class Stueck:
    """Eine Datei fuer eine Lage."""

    def __init__(self, pfad: Path, lage: str, quelle: str) -> None:
        self.pfad = Path(pfad)
        self.lage = lage
        self.quelle = quelle            # "eigen" (Datenordner) oder "repo" (assets/musik)
        self.name = self.pfad.name
        self.schluessel = "%s/%s" % (lage, self.name)

    def __repr__(self) -> str:
        return "Stueck(%s)" % self.schluessel

    def __eq__(self, other) -> bool:
        return isinstance(other, Stueck) and other.pfad == self.pfad

    def __hash__(self) -> int:
        return hash(str(self.pfad))


def _eigen_ordner() -> Path | None:
    try:
        from . import pfade
        basis = pfade.ordner()
    except Exception:                   # noqa: BLE001
        basis = None
    return (basis / _E["ordner"]) if basis is not None else None


def _repo_ordner() -> Path:
    return Path(__file__).resolve().parent.parent / _E["repo_ordner"]


class Bibliothek:
    def __init__(self, eigen: Path | None = None, repo: Path | None = None) -> None:
        self.eigen = eigen if eigen is not None else _eigen_ordner()
        self.repo = repo if repo is not None else _repo_ordner()
        self._liste: dict = {}
        self._gelesen = -1e9
        self.werte = {}
        self.original: set = set()      # Stuecke, deren Filter das Studio gerade umgeht
        self.einstellungen_laden()

    # ── Dateien ──
    def neu_einlesen(self) -> None:
        liste = {}
        for l in K.MUSIK_LAGEN:
            k = l["kennung"]
            stuecke = []
            for quelle, basis in (("eigen", self.eigen), ("repo", self.repo)):
                if basis is None:
                    continue
                ordner = basis / k
                try:
                    namen = sorted(os.listdir(str(ordner)), key=str.lower)
                except OSError:
                    continue
                for n in namen:
                    p = ordner / n
                    if n.startswith(".") or not p.suffix.lower() in endungen() or not p.is_file():
                        continue
                    stuecke.append(Stueck(p, k, quelle))
            if stuecke:
                liste[k] = stuecke
        self._liste = liste
        self._gelesen = time.monotonic()

    def _frisch(self) -> None:
        # Alle paar Sekunden neu: wer eine Datei von Hand in den Ordner legt,
        # hoert sie bald, ohne Neustart.
        if time.monotonic() - self._gelesen > 3.0:
            self.neu_einlesen()

    def stuecke(self, lage: str, nur_an: bool = False) -> list:
        self._frisch()
        alle = list(self._liste.get(lage, ()))
        return [s for s in alle if self.stueck_wert(s, "an")] if nur_an else alle

    def lagen_mit_musik(self) -> set:
        self._frisch()
        return {l for l in self._liste if self.stuecke(l, nur_an=True)}

    def irgendwas(self) -> bool:
        return bool(self.lagen_mit_musik())

    def ordner_fuer(self, lage: str) -> Path | None:
        if self.eigen is None:
            return None
        return self.eigen / lage

    def hinzufuegen(self, lage: str, quelle) -> tuple:
        """Eine Datei in den eigenen Ordner der Lage kopieren (die Datei
        selbst bleibt, wie sie ist). Gibt (ok, Text) zurueck."""
        quelle = Path(str(quelle))
        if lage not in ML.LAGEN:
            return False, "UNBEKANNTE SITUATION"
        if not quelle.is_file():
            return False, "KEINE DATEI: %s" % quelle.name
        endung = quelle.suffix.lower()
        if endung not in endungen():
            if endung in _E["mit_ffmpeg"]:
                return False, "%s GEHT NUR MIT FFMPEG (NICHT GEFUNDEN)" % endung.upper()
            return False, "FORMAT %s KANN DAS SPIEL NICHT ABSPIELEN" % (endung.upper() or "?")
        ziel_ordner = self.ordner_fuer(lage)
        if ziel_ordner is None:
            return False, "KEIN DATENORDNER"
        try:
            ziel_ordner.mkdir(parents=True, exist_ok=True)
            ziel = ziel_ordner / quelle.name
            if ziel.exists() and ziel.resolve() == quelle.resolve():
                return True, "SCHON DA: %s" % quelle.name
            nr = 2
            while ziel.exists():
                ziel = ziel_ordner / ("%s (%d)%s" % (quelle.stem, nr, quelle.suffix))
                nr += 1
            shutil.copyfile(str(quelle), str(ziel))
        except OSError as e:
            return False, "KOPIEREN GING NICHT: %s" % e
        self.neu_einlesen()
        return True, "HINZUGEFÜGT: %s" % ziel.name

    def entfernen(self, stueck: Stueck) -> tuple:
        """Aus der Lage nehmen: die Kopie wandert nach `_entfernt/` (nicht
        geloescht - wer sich verklickt, holt sie dort wieder)."""
        if stueck.quelle != "eigen" or self.eigen is None:
            return False, "LIEGT IM SPIELORDNER (ASSETS/MUSIK) - DORT VON HAND ENTFERNEN"
        try:
            ziel_ordner = self.eigen / "_entfernt" / stueck.lage
            ziel_ordner.mkdir(parents=True, exist_ok=True)
            ziel = ziel_ordner / stueck.name
            nr = 2
            while ziel.exists():
                ziel = ziel_ordner / ("%s (%d)%s" % (stueck.pfad.stem, nr, stueck.pfad.suffix))
                nr += 1
            os.replace(str(stueck.pfad), str(ziel))
        except OSError as e:
            return False, "ENTFERNEN GING NICHT: %s" % e
        self.neu_einlesen()
        return True, "ENTFERNT (LIEGT IN _ENTFERNT): %s" % stueck.name

    # ── Einstellungen ──
    def _einst_datei(self) -> Path | None:
        return (self.eigen / _E["einstellungen"]) if self.eigen is not None else None

    def einstellungen_laden(self) -> None:
        self.werte = {"an": True, "fueller": True, "funk_leiser": True, "lagen": {}, "stuecke": {}}
        datei = self._einst_datei()
        if datei is None:
            return
        try:
            daten = json.loads(datei.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if isinstance(daten, dict):
            for k in ("an", "fueller", "funk_leiser"):
                if isinstance(daten.get(k), bool):
                    self.werte[k] = daten[k]
            for k in ("lagen", "stuecke"):
                if isinstance(daten.get(k), dict):
                    self.werte[k] = {a: dict(b) for a, b in daten[k].items() if isinstance(b, dict)}

    def speichern(self) -> None:
        datei = self._einst_datei()
        if datei is None:
            return
        try:
            datei.parent.mkdir(parents=True, exist_ok=True)
            neu = datei.with_name(datei.name + ".neu")
            neu.write_text(json.dumps(self.werte, indent=1, sort_keys=True, ensure_ascii=False), encoding="utf-8")
            os.replace(str(neu), str(datei))
        except OSError:
            pass

    def lage_wert(self, lage: str, feld: str):
        eigen = self.werte["lagen"].get(lage, {})
        if feld in eigen:
            return eigen[feld]
        l = ML.LAGEN.get(lage, {})
        if feld in l:
            return l[feld]
        return _E["vorgabe_lage"].get(feld)

    def lage_setzen(self, lage: str, feld: str, wert) -> None:
        self.werte["lagen"].setdefault(lage, {})[feld] = wert
        self.speichern()

    def stueck_wert(self, stueck: Stueck, feld: str):
        eigen = self.werte["stuecke"].get(stueck.schluessel, {})
        if feld in eigen:
            return eigen[feld]
        if feld == "an":
            return True
        return _E["vorgabe_stueck"].get(feld)

    def stueck_setzen(self, stueck: Stueck, feld: str, wert) -> None:
        self.werte["stuecke"].setdefault(stueck.schluessel, {})[feld] = wert
        self.speichern()

    def klang(self, stueck: Stueck, feld: str) -> float:
        """Der Wert, der beim Abspielen wirkt: ORIGINAL HOEREN umgeht alle."""
        if stueck.schluessel in self.original:
            return float(_E["vorgabe_stueck"].get(feld) or 0.0)
        return float(self.stueck_wert(stueck, feld) or 0.0)

    def klang_schluessel(self, stueck: Stueck) -> tuple:
        """Alles, was das geladene Stueck aendert (dann muss es neu geladen werden)."""
        try:
            stand = stueck.pfad.stat().st_mtime
        except OSError:
            stand = 0.0
        werte = tuple(self.klang(stueck, f) for f in ("bass", "hoehen", "dumpf", "breite", "beginn", "ende"))
        laut = self.klang(stueck, "laut")
        # Leiser geht ueber den Kanal; nur lauter als die Datei braucht den Filter.
        if not filter_moeglich():
            werte = (0.0, 0.0, 0.0, 100.0) + werte[4:]
            laut = 0.0
        return (str(stueck.pfad), stand) + werte + (max(0.0, laut),)


# ═══════════════════════════════════════════════════════════════════════════
# Laden und Filtern
# ═══════════════════════════════════════════════════════════════════════════

def _db(x: float) -> float:
    return 10.0 ** (x / 20.0)


def _rohdaten(pfad: Path) -> bytes:
    """Das Stueck als 16-Bit-Proben im Format des Mischers."""
    try:
        return pygame.mixer.Sound(str(pfad)).get_raw()
    except (pygame.error, OSError):
        pass
    ff = ffmpeg_pfad()
    if not ff:
        raise OSError("Format geht nur mit ffmpeg")
    rate, _g, kanaele = pygame.mixer.get_init()
    # Dekodiert in den Speicher; die Datei wird nur gelesen.
    erg = subprocess.run([ff, "-v", "error", "-nostdin", "-i", str(pfad), "-f", "s16le", "-acodec", "pcm_s16le",
                          "-ac", str(kanaele), "-ar", str(rate), "-"],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    if erg.returncode != 0 or not erg.stdout:
        raise OSError("ffmpeg konnte die Datei nicht lesen")
    return erg.stdout


def _bild_groesse() -> int:
    _rate, groesse, kanaele = pygame.mixer.get_init()
    return (abs(groesse) // 8) * kanaele


def klangkurve(freq, bass: float, hoehen: float, dumpf: float, laut_db: float):
    """Verstaerkung je Frequenz (numpy-Feld): Bass als weicher Kuhschwanz um
    110 Hz, Hoehen um 5 kHz, DUMPF als Tiefpass (0: aus, 100: ganz dumpf, um
    300 Hz), dazu die Lautstaerke."""
    f = _np.maximum(freq, 1.0)
    def kuhschwanz(f0, db, unten):
        # 0..1 weich ueber zwei Oktaven um f0 (log), unten oder oben.
        x = _np.clip((_np.log2(f / f0) + 1.0) / 2.0, 0.0, 1.0)
        anteil = 0.5 - 0.5 * _np.cos(math.pi * x)
        if unten:
            anteil = 1.0 - anteil
        return 10.0 ** (db * anteil / 20.0)
    kurve = kuhschwanz(110.0, bass, True) * kuhschwanz(5000.0, hoehen, False)
    if dumpf > 0:
        grenze = 20000.0 * (300.0 / 20000.0) ** (min(100.0, dumpf) / 100.0)
        kurve = kurve / _np.sqrt(1.0 + (f / grenze) ** 4)          # 2. Ordnung
    return kurve * _db(laut_db)


def filtern(roh: bytes, rate: int, kanaele: int, bass=0.0, hoehen=0.0, dumpf=0.0, breite=100.0,
            laut_db=0.0) -> bytes:
    """Die Filter auf die Proben, im Speicher (linearphasiges FIR per
    Overlap-Add). Uebersteuert es danach, wird alles gleichmaessig leiser
    statt zu kratzen."""
    neutral = (abs(bass) <= 0.05 and abs(hoehen) <= 0.05 and dumpf <= 0.5 and abs(laut_db) <= 0.05
               and (kanaele != 2 or abs(breite - 100.0) <= 0.5))
    if _np is None or neutral:
        return roh                  # nichts zu tun: bitgenau wie dekodiert
    x = _np.frombuffer(roh, dtype=_np.int16).astype(_np.float32) / 32768.0
    x = x.reshape(-1, kanaele) if kanaele > 1 else x.reshape(-1, 1)
    if kanaele == 2 and abs(breite - 100.0) > 0.5:
        mitte = (x[:, 0] + x[:, 1]) * 0.5
        seite = (x[:, 0] - x[:, 1]) * 0.5 * (breite / 100.0)
        x = _np.stack([mitte + seite, mitte - seite], axis=1)
    if abs(bass) > 0.05 or abs(hoehen) > 0.05 or dumpf > 0.5 or abs(laut_db) > 0.05:
        taps = int(_E["filter_taps"]) | 1
        n = 1 << (taps - 1).bit_length()
        n = max(n, 2 * taps)
        freq = _np.fft.rfftfreq(n, 1.0 / rate)
        h = _np.fft.irfft(klangkurve(freq, bass, hoehen, dumpf, laut_db), n)
        h = _np.roll(h, taps // 2)[:taps] * _np.hanning(taps)
        block = 1 << 16
        groesse = block + taps - 1
        nfft = 1 << (groesse - 1).bit_length()
        H = _np.fft.rfft(h, nfft)
        laenge = x.shape[0]
        raus = _np.zeros((laenge + taps - 1, x.shape[1]), dtype=_np.float32)
        for k in range(x.shape[1]):
            for a in range(0, laenge, block):
                stueck = x[a:a + block, k]
                y = _np.fft.irfft(_np.fft.rfft(stueck, nfft) * H, nfft)[:len(stueck) + taps - 1]
                raus[a:a + len(y), k] += y.astype(_np.float32)
        # Die Verzoegerung des Filters wieder abziehen.
        x = raus[taps // 2:taps // 2 + laenge]
    spitze = float(_np.max(_np.abs(x))) if x.size else 0.0
    if spitze > 0.995:
        x = x * (0.995 / spitze)
    return (_np.clip(x, -1.0, 1.0) * 32767.0).astype(_np.int16).tobytes()


class Geladen:
    """Ein fertig geladenes Stueck: der Klang fuer die Schleife und die Proben,
    aus denen sich ein Einstieg mitten im Stueck schneiden laesst."""

    def __init__(self, roh: bytes, bild: int, rate: int) -> None:
        self.roh = roh
        self.bild = bild                # Bytes je Probe (alle Kanaele)
        self.rate = rate
        self.klang = pygame.mixer.Sound(buffer=roh)
        self.laenge = len(roh) / float(bild * rate)

    def ab(self, sekunde: float):
        """Ein Klang ab dieser Stelle (fuer WEITER, WO ES WAR)."""
        if sekunde <= 0.01:
            return self.klang
        a = int(sekunde * self.rate) * self.bild
        if a >= len(self.roh) - self.bild * 64:
            return self.klang
        return pygame.mixer.Sound(buffer=self.roh[a:])

    @property
    def mb(self) -> float:
        return len(self.roh) / 1048576.0


def laden(bib: Bibliothek, stueck: Stueck) -> Geladen:
    """Dekodieren, zuschneiden (Anfang/Ende) und filtern."""
    rate, _g, kanaele = pygame.mixer.get_init()
    bild = _bild_groesse()
    roh = _rohdaten(stueck.pfad)
    beginn = max(0.0, bib.klang(stueck, "beginn"))
    ende = max(0.0, bib.klang(stueck, "ende"))
    a = int(beginn * rate) * bild
    e = int(ende * rate) * bild if ende > beginn else len(roh)
    roh = roh[a:e] if 0 <= a < e <= len(roh) else roh
    if len(roh) < bild * rate // 4:
        raise OSError("zu kurz")
    if filter_moeglich():
        roh = filtern(roh, rate, kanaele, bib.klang(stueck, "bass"), bib.klang(stueck, "hoehen"),
                      bib.klang(stueck, "dumpf"), bib.klang(stueck, "breite") or 100.0,
                      max(0.0, bib.klang(stueck, "laut")))
    return Geladen(roh, bild, rate)


class Lader:
    """Laedt im Hintergrund, eins nach dem anderen. `holen` gibt sofort
    zurueck: das fertige Stueck, oder None (dann ist es bestellt)."""

    def __init__(self, bib: Bibliothek, sofort: bool = False) -> None:
        self.bib = bib
        self.sofort = sofort            # Tests: gleich laden, ohne Faden
        self._fertig: dict = {}         # Schluessel -> Geladen
        self._benutzt: dict = {}        # Schluessel -> Zeit
        self._fehler: dict = {}         # Schluessel -> Text
        self._bestellt: list = []
        self._lock = threading.Lock()
        self._faden = None
        self.laedt = ""                 # Name, der gerade geladen wird (fuers Studio)

    def holen(self, stueck: Stueck):
        sch = self.bib.klang_schluessel(stueck)
        with self._lock:
            g = self._fertig.get(sch)
            if g is not None:
                self._benutzt[sch] = time.monotonic()
                return g
            if sch in self._fehler:
                return None
            if sch not in [b[0] for b in self._bestellt]:
                self._bestellt.append((sch, stueck))
        if self.sofort:
            self._eins()
            with self._lock:
                return self._fertig.get(sch)
        self._wecken()
        return None

    def fehler(self, stueck: Stueck) -> str:
        return self._fehler.get(self.bib.klang_schluessel(stueck), "")

    def bereit(self, stueck: Stueck) -> bool:
        return self.bib.klang_schluessel(stueck) in self._fertig

    def vormerken(self, stueck: Stueck) -> None:
        self.holen(stueck)

    def _wecken(self) -> None:
        if self._faden is None or not self._faden.is_alive():
            self._faden = threading.Thread(target=self._lauf, name="musik-laden", daemon=True)
            self._faden.start()

    def _lauf(self) -> None:
        while self._eins():
            time.sleep(0.01)

    def _eins(self) -> bool:
        with self._lock:
            if not self._bestellt:
                return False
            sch, stueck = self._bestellt.pop(0)
        self.laedt = stueck.name
        try:
            g = laden(self.bib, stueck)
        except Exception as e:          # noqa: BLE001  kaputte Datei, kein ffmpeg ...
            with self._lock:
                self._fehler[sch] = str(e)[:60] or "GEHT NICHT"
            self.laedt = ""
            return True
        with self._lock:
            # Aeltere Fassungen desselben Stuecks (andere Filter) weg.
            for alt in [k for k in self._fertig if k[0] == sch[0] and k != sch]:
                self._fertig.pop(alt, None)
            self._fertig[sch] = g
            self._benutzt[sch] = time.monotonic()
            self._aufraeumen()
        self.laedt = ""
        return True

    def _aufraeumen(self) -> None:
        grenze = float(_E["speicher_mb"])
        while sum(g.mb for g in self._fertig.values()) > grenze and len(self._fertig) > 2:
            aeltester = min(self._fertig, key=lambda k: self._benutzt.get(k, 0.0))
            self._fertig.pop(aeltester, None)

    def vergessen(self) -> None:
        with self._lock:
            self._fertig.clear()
            self._fehler.clear()


# ═══════════════════════════════════════════════════════════════════════════
# Der Spieler
# ═══════════════════════════════════════════════════════════════════════════

class Stimme:
    """Ein Stueck auf einem Kanal, das ein- oder ausblendet."""

    def __init__(self, kanal, stueck: Stueck, lage: str, geladen: Geladen, ab: float, jetzt: float,
                 ein: float, schleife: bool) -> None:
        self.kanal = kanal
        self.stueck = stueck
        self.lage = lage
        self.geladen = geladen
        self.schleife = schleife
        self.start = jetzt
        self.ab = ab % geladen.laenge if geladen.laenge > 0 else 0.0
        self.stand = 0.0                # 0 still .. 1 voll (linear; hoerbar: sin)
        self.ziel = 1.0
        self.ein = max(0.02, ein)
        self.aus = 2.0
        self.weg = False
        self.naechste_bestellt = False
        self.teil = self.ab > 0.01
        kanal.play(geladen.ab(self.ab))
        if schleife:
            kanal.queue(geladen.klang)

    def position(self, jetzt: float) -> float:
        p = self.ab + (jetzt - self.start)
        if self.schleife and self.geladen.laenge > 0:
            return p % self.geladen.laenge
        return p

    def rest(self, jetzt: float) -> float:
        """Bis zum Ende des Stuecks (beim ersten Durchgang)."""
        return self.geladen.laenge - (self.ab + (jetzt - self.start))

    def hoerbar(self) -> float:
        return math.sin(max(0.0, min(1.0, self.stand)) * math.pi * 0.5)

    def ausblenden(self, dauer: float) -> None:
        self.ziel = 0.0
        self.aus = max(0.02, dauer)

    def schritt(self, dt: float) -> None:
        if self.ziel > self.stand:
            self.stand = min(self.ziel, self.stand + dt / self.ein)
        elif self.ziel < self.stand:
            self.stand = max(self.ziel, self.stand - dt / self.aus)
        # Laeuft die Schleife, immer den naechsten Durchgang anstellen.
        if self.schleife and not self.weg:
            try:
                if self.kanal.get_busy() and self.kanal.get_queue() is None:
                    self.kanal.queue(self.geladen.klang)
            except pygame.error:
                pass

    def zu_ende(self) -> bool:
        if getattr(self, "warten", False):
            return False
        try:
            return not self.kanal.get_busy()
        except pygame.error:
            return True

    def anhalten(self) -> None:
        self.weg = True
        try:
            self.kanal.stop()
        except pygame.error:
            pass


class MusikSpieler:
    """Entscheidet, was klingt, und regelt die Stimmen. Von aussen kommen nur:
    `lagen` (was gerade gilt), `laut` (Regler MUSIK mal GESAMT), `funk`
    (ein Funkbild oder eine Ansage laeuft) und `probe` (ein Stueck vorhoeren)."""

    def __init__(self, bib: Bibliothek | None = None, kanal_von=None, uhr=None, lader: Lader | None = None) -> None:
        self.bib = bib or Bibliothek()
        self.lader = lader or Lader(self.bib)
        self._kanal_von = kanal_von     # Nummer -> Kanal (Tests geben einen eigenen)
        self.uhr = uhr or time.monotonic
        self.lagen: set = {"hauptmenue"}
        self.laut = 0.6
        self.funk = False
        self.probe: Stueck | None = None
        self.stimmen: list = []
        self.lage = ""                  # die Lage, die gerade klingt (oder kommt)
        self.wunsch = ""                # die Lage, die klingen soll
        self._zuletzt: dict = {}        # Lage -> wann sie zuletzt galt
        self._merk: dict = {}           # Lage -> (Stueck, Stelle) fuer WEITER
        self._reihe: dict = {}          # Lage -> Nummer des letzten Stuecks
        self._verbraucht: set = set()   # EINMAL-Lagen, die schon klangen
        self._umschalten_um = None      # mit TAKT: erst zum naechsten Takt
        self._warte_seit = None
        self._funk_stand = 1.0
        self.fueller = 1.0              # Anteil der eingebauten Musik (musik.py)
        self._frei = list(range(int(_E["kanaele"])))
        self._faden = None
        self._halt = False
        self.basis = 0                  # erster eigener Kanal (musik.py setzt ihn)
        self._jetzt_zuletzt = None
        self.verlauf: list = []         # (Zeit, Text) - zeigt das Studio
        self.fehler = ""
        self._sperre = threading.RLock()
        self._probe_war = None
        self.rnd = random.Random()

    # ── Faden ──
    def starten(self) -> None:
        if self._faden is not None and self._faden.is_alive():
            return
        self._halt = False
        self._faden = threading.Thread(target=self._lauf, name="musik-eigen", daemon=True)
        self._faden.start()

    def anhalten(self) -> None:
        self._halt = True
        if self._faden is not None:
            self._faden.join(0.5)
        with self._sperre:
            self._alle_weg()

    def _alle_weg(self) -> None:
        for s in self.stimmen:
            s.anhalten()
        self.stimmen = []
        self._frei = list(range(int(_E["kanaele"])))
        self.lage = ""

    def _lauf(self) -> None:
        while not self._halt:
            try:
                self.schritt()
            except pygame.error:
                return                  # der Mischer ist zu
            except Exception as e:      # noqa: BLE001  nie still sterben: melden, weiter
                self.fehler = "%s: %s" % (type(e).__name__, e)
            time.sleep(float(_E["takt"]))

    def _kanal(self, nr: int):
        if self._kanal_von is not None:
            return self._kanal_von(nr)
        return pygame.mixer.Channel(self.basis + nr)

    def _melden(self, text: str) -> None:
        self.verlauf.append((self.uhr(), text))
        del self.verlauf[:-12]

    # ── Was gilt ──
    def gilt(self, jetzt: float) -> set:
        """Die Lagen von aussen, dazu die, deren HALTEN noch laeuft - aber nur
        mitten im Gefecht: nach der Runde und im Menue haelt nichts nach."""
        lagen = set(self.lagen)
        for l in lagen:
            self._zuletzt[l] = jetzt
        im_gefecht = any(ML.LAGEN.get(l, {}).get("gruppe") in ("gefecht", "ereignis") for l in lagen)
        if im_gefecht:
            for l, seit in self._zuletzt.items():
                if l in lagen or ML.LAGEN.get(l, {}).get("gruppe") not in ("gefecht", "ereignis"):
                    continue
                if jetzt - seit <= float(self.bib.lage_wert(l, "halten") or 0.0):
                    lagen.add(l)
        # Eine EINMAL-Lage darf wieder, sobald sie einmal nicht galt.
        self._verbraucht &= lagen
        return lagen

    def _wunsch(self, jetzt: float) -> str:
        if self.probe is not None:
            return "_probe"
        if not self.bib.werte.get("an", True):
            return ""
        mit = self.bib.lagen_mit_musik() - self._verbraucht
        return ML.hoechste(self.gilt(jetzt), mit)

    # ── Ein Schritt ──
    def schritt(self) -> None:
        with self._sperre:
            self._schritt()

    def _schritt(self) -> None:
        jetzt = self.uhr()
        dt = 0.0 if self._jetzt_zuletzt is None else max(0.0, min(0.25, jetzt - self._jetzt_zuletzt))
        self._jetzt_zuletzt = jetzt
        self._entscheiden(jetzt)
        self._regeln(jetzt, dt)

    def _entscheiden(self, jetzt: float) -> None:
        """Ueberblenden, in dieser Reihenfolge:

        1. Welche Lage soll klingen? Die hoechste, die gilt und Musik hat.
        2. Ist sie neu: mit TAKT erst zum naechsten Takt der laufenden, und
           erst, wenn ihr Stueck geladen ist (bis dahin spielt die alte weiter).
        3. Dann je nach WECHSEL der neuen Lage: UEBERBLENDEN (die alte blendet
           mit ihrem AUS aus, die neue zugleich mit ihrem EIN ein, gleich
           laut gefuehlt: sin/cos), NACHEINANDER (die neue erst, wenn die alte
           still ist) oder SOFORT (beide in 0,05 s).
        4. Innerhalb einer Lage: mit mehreren Stuecken blendet das naechste
           ueber, bevor das laufende endet; mit einem laeuft es nahtlos im
           Kreis. EINMAL: das Stueck einmal, dann die naechste Lage darunter.
        """
        wunsch = self._wunsch(jetzt)
        if self.probe is not self._probe_war:
            # Ein anderes Stueck vorhoeren ist auch ein Wechsel.
            self._probe_war = self.probe
            if self.lage == "_probe":
                self.lage = "_probe_alt"
                self.wunsch = ""
        if wunsch != self.wunsch:
            self.wunsch = wunsch
            self._umschalten_um = self._takt_grenze(jetzt) if wunsch and self.lage else jetzt
            self._warte_seit = jetzt
        if self.wunsch != self.lage and self._umschalten_um is not None and jetzt >= self._umschalten_um:
            if self._wechseln(jetzt, self.wunsch):
                self._umschalten_um = None
            elif jetzt - (self._warte_seit or jetzt) > 8.0:
                # Laedt nicht (kaputte Datei): nicht ewig warten.
                self._verbraucht.add(self.wunsch)
                self._umschalten_um = None
        self._innerhalb(jetzt)

    def _takt_grenze(self, jetzt: float) -> float:
        laufend = self._laufend()
        if laufend is None:
            return jetzt
        bpm = float(self.bib.lage_wert(laufend.lage, "takt") or 0) if laufend.lage != "_probe" else 0.0
        if bpm < 30.0:
            return jetzt
        takt = 4.0 * 60.0 / bpm
        p = laufend.position(jetzt)
        warten = takt - (p % takt)
        return jetzt + (0.0 if warten < 0.03 or warten > takt - 0.03 else warten)

    def _laufend(self):
        lebend = [s for s in self.stimmen if s.ziel > 0.0]
        return lebend[-1] if lebend else None

    def _stueck_fuer(self, lage: str):
        """(Stueck, Stelle) fuer den Einstieg in diese Lage."""
        if lage == "_probe":
            return self.probe, 0.0
        stuecke = self.bib.stuecke(lage, nur_an=True)
        if not stuecke:
            return None, 0.0
        if self.bib.lage_wert(lage, "beginn") == "weiter" and lage in self._merk:
            s, stelle = self._merk[lage]
            if s in stuecke:
                return s, stelle
        return self._naechstes(lage, stuecke), 0.0

    def _naechstes(self, lage: str, stuecke: list):
        if len(stuecke) == 1:
            return stuecke[0]
        alt = self._reihe.get(lage, -1)
        if self.bib.lage_wert(lage, "reihe") == "zufall":
            wahl = [i for i in range(len(stuecke)) if i != alt]
            nr = self.rnd.choice(wahl)
        else:
            nr = (alt + 1) % len(stuecke)
        self._reihe[lage] = nr
        return stuecke[nr]

    def _wert(self, lage: str, feld: str):
        if lage == "_probe":
            return {"ein": 0.3, "aus": 0.6, "wechsel": "blenden", "wiedergabe": "schleife"}.get(feld)
        return self.bib.lage_wert(lage, feld)

    def _wechseln(self, jetzt: float, lage: str) -> bool:
        """Zur Lage wechseln. False: ihr Stueck ist noch nicht geladen."""
        alte = [s for s in self.stimmen if s.ziel > 0.0]
        if not lage:
            for s in alte:
                self._loslassen(s, jetzt, float(self._wert(s.lage, "aus") or 2.0))
            self.lage = ""
            self._melden("STILLE")
            return True
        stueck, stelle = self._stueck_fuer(lage)
        if stueck is None:
            return False
        geladen = self.lader.holen(stueck)
        if geladen is None:
            return False
        wechsel = self._wert(lage, "wechsel") or "blenden"
        ein = float(self._wert(lage, "ein") or 1.0)
        for s in alte:
            aus = float(self._wert(s.lage, "aus") or 2.0)
            self._loslassen(s, jetzt, 0.05 if wechsel == "sofort" else aus)
        if wechsel == "sofort":
            ein = 0.05
        neu = self._stimme(stueck, lage, geladen, stelle, jetzt, ein)
        if neu is None:
            return False
        if wechsel == "nacheinander" and alte:
            neu.ziel = 0.0              # wartet, bis die alten still sind
            neu.warten = True
            try:
                neu.kanal.stop()
            except pygame.error:
                pass
        self._melden("%s  ->  %s" % (ML.LAGEN.get(self.lage, {}).get("titel", "STILLE") if self.lage else "STILLE",
                                     ML.LAGEN.get(lage, {}).get("titel", "PROBE")))
        self.lage = lage
        return True

    def _stimme(self, stueck, lage, geladen, stelle, jetzt, ein):
        if not self._frei:
            # Alle Kanaele belegt: die leiseste sofort weg.
            leiseste = min(self.stimmen, key=lambda s: s.hoerbar())
            self._weg(leiseste)
        if not self._frei:
            return None
        nr = self._frei.pop(0)
        kanal = self._kanal(nr)
        try:
            kanal.set_volume(0.0)
        except pygame.error:
            pass
        schleife = self._wert(lage, "wiedergabe") != "einmal" and (
            lage == "_probe" or len(self.bib.stuecke(lage, nur_an=True)) <= 1)
        s = Stimme(kanal, stueck, lage, geladen, stelle, jetzt, ein, schleife)
        s.nr = nr
        s.warten = False
        self.stimmen.append(s)
        return s

    def _loslassen(self, s: Stimme, jetzt: float, aus: float) -> None:
        if s.ziel <= 0.0 and not getattr(s, "warten", False):
            return
        if getattr(s, "warten", False):
            self._weg(s)
            return
        s.ausblenden(aus)
        if s.lage != "_probe":
            self._merk[s.lage] = (s.stueck, s.position(jetzt) + aus * 0.5)

    def _weg(self, s: Stimme) -> None:
        s.anhalten()
        if s in self.stimmen:
            self.stimmen.remove(s)
        if hasattr(s, "nr") and s.nr not in self._frei:
            self._frei.append(s.nr)
            self._frei.sort()

    def _innerhalb(self, jetzt: float) -> None:
        for s in list(self.stimmen):
            if getattr(s, "warten", False):
                if not any(a.hoerbar() > 0.01 for a in self.stimmen if a is not s):
                    # Jetzt erst beginnen - bis hierhin lief es nicht mit.
                    s.warten = False
                    s.ziel = 1.0
                    s.start = jetzt
                    try:
                        s.kanal.play(s.geladen.ab(s.ab))
                        if s.schleife:
                            s.kanal.queue(s.geladen.klang)
                    except pygame.error:
                        pass
                continue
            if s.ziel <= 0.0:
                if s.stand <= 0.0 or s.zu_ende():
                    self._weg(s)
                continue
            if s.zu_ende():
                # Einmal durch (EINMAL, oder das letzte vor dem naechsten).
                self._weg(s)
                if s.lage == self.lage:
                    if self._wert(s.lage, "wiedergabe") == "einmal":
                        self._verbraucht.add(s.lage)
                    self.lage = ""
                    self.wunsch = ""            # neu entscheiden
                continue
            if s.lage == self.lage and not s.schleife and s.lage != "_probe" \
                    and self._wert(s.lage, "wiedergabe") != "einmal" and not s.naechste_bestellt:
                stuecke = self.bib.stuecke(s.lage, nur_an=True)
                if len(stuecke) > 1:
                    # Zwischen zwei Stuecken derselben Lage: beide gleich lang
                    # (gleich laut gefuehlt), hoechstens ein Viertel des Stuecks -
                    # sonst blendete ein kurzes schon beim Einblenden wieder aus.
                    ueber = min(float(self._wert(s.lage, "aus") or 2.0), max(0.05, s.geladen.laenge * 0.25))
                    rest = s.rest(jetzt)
                    if rest <= ueber + 4.0 and getattr(s, "danach", None) is None:
                        # Rechtzeitig waehlen und laden, dann ueberblenden.
                        s.danach = self._naechstes(s.lage, stuecke)
                        self.lader.vormerken(s.danach)
                    if rest <= ueber and getattr(s, "danach", None) is not None:
                        g = self.lader.holen(s.danach)
                        if g is not None:
                            s.naechste_bestellt = True
                            s.ausblenden(ueber)
                            n = self._stimme(s.danach, s.lage, g, 0.0, jetzt, ueber)
                            if n is not None:
                                self._melden("NÄCHSTES STÜCK: %s" % s.danach.name)

    def _regeln(self, jetzt: float, dt: float) -> None:
        ziel_funk = float(_E["funk_leiser"]) if (self.funk and self.bib.werte.get("funk_leiser", True)) else 1.0
        schritt = dt / max(0.05, float(_E["funk_blende"]))
        if self._funk_stand < ziel_funk:
            self._funk_stand = min(ziel_funk, self._funk_stand + schritt)
        else:
            self._funk_stand = max(ziel_funk, self._funk_stand - schritt)
        for s in self.stimmen:
            s.schritt(dt)
            if s.lage == "_probe":
                lage_laut = 1.0
            else:
                lage_laut = float(self.bib.lage_wert(s.lage, "laut") or 0) / 100.0
            stueck_db = min(0.0, self.bib.klang(s.stueck, "laut"))
            v = s.hoerbar() * self.laut * lage_laut * _db(stueck_db) * self._funk_stand
            try:
                s.kanal.set_volume(max(0.0, min(1.0, v)))
            except pygame.error:
                pass
        # Die eingebaute Musik fuellt die Luecken - oder schweigt.
        if not self.bib.irgendwas() or not self.bib.werte.get("an", True):
            ziel = 1.0
        elif self.bib.werte.get("fueller", True):
            ziel = 0.0 if (self.wunsch or any(s.hoerbar() > 0.02 for s in self.stimmen)) else 1.0
        else:
            ziel = 0.0
        if self.probe is not None:
            ziel = 0.0
        schritt = dt / max(0.05, float(_E["fueller_blende"]))
        self.fueller = min(ziel, self.fueller + schritt) if ziel > self.fueller else max(ziel, self.fueller - schritt)

    # ── Fuers Studio ──
    def zustand(self) -> list:
        """[(Titel der Lage, Stueckname, hoerbar 0..1, blendet "ein"/"aus"/"")]"""
        raus = []
        with self._sperre:
            stimmen = list(self.stimmen)
        for s in stimmen:
            titel = "PROBE" if s.lage == "_probe" else ML.LAGEN.get(s.lage, {}).get("titel", s.lage)
            richtung = "ein" if s.ziel > s.stand else ("aus" if s.ziel < s.stand else "")
            raus.append((titel, s.stueck.name, s.hoerbar(), richtung))
        return raus

    def neu_laden(self, stueck: Stueck) -> None:
        """Nach einer Filteraenderung: das laufende Stueck in der neuen Fassung,
        an derselben Stelle, kurz ueberblendet."""
        with self._sperre:
            self._neu_laden(stueck)

    def _neu_laden(self, stueck: Stueck) -> None:
        jetzt = self.uhr()
        for s in list(self.stimmen):
            if s.stueck == stueck and s.ziel > 0.0:
                g = self.lader.holen(stueck)
                if g is None or g is s.geladen:
                    continue
                stelle = s.position(jetzt)
                s.ausblenden(0.15)
                n = self._stimme(stueck, s.lage, g, stelle, jetzt, 0.15)
                if n is not None:
                    n.naechste_bestellt = s.naechste_bestellt


SPIELER: MusikSpieler | None = None


def spieler() -> MusikSpieler:
    global SPIELER
    if SPIELER is None:
        SPIELER = MusikSpieler()
    return SPIELER
