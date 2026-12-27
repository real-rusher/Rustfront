"""
DUSTFRONT - Ton
===============

Klangdateien liegen in `assets/sfx/<name>/`; WAV, OGG und MP3 werden geladen.
Der Dateiname in diesem Ordner ist frei. Fuer `schuss_repetierer` hat eine
Aufnahme in `assets/sfx/schuss_repetierer/` Vorrang vor der alten flachen
Datei `assets/sfx/schuss_repetierer.wav` und dem allgemeinen Rueckfall
`assets/sfx/schuss.wav`.

Damit ein Dauerfeuer nicht wie ein Maschinengewehr aus einer einzigen Kopie
klingt, gibt es von jedem Platzhalter drei Fassungen, aus denen zufaellig
gewaehlt wird. Bei echten Dateien passiert dasselbe, sobald
`schuss_repetierer_1.wav`, `_2` und so weiter daneben liegen.
"""

from __future__ import annotations

import array
import math
import random
import sys
import threading
import time
from pathlib import Path

import pygame

from . import config as K

RATE = 44100
ENDUNGEN = K.ASSETS["ton_endungen"]

_PLATZHALTER = {}

# Dateien aus dem Sammelordner bleiben einzelnen Ereignissen zugeordnet.
_KLANG_DATEIEN = {
    "lmg_salve": "dennish18-machine-gun-129928.mp3",
    "schuss_schrot": "universfield-shotgun-blast-352038.mp3",
    "c4_explosion": "dragon-studio-massive-explosion-2-397983.mp3",
    "smoke_grenade": "freesound_community-smoke-bomb-6761.mp3",
}

# Die Quellen einiger Schussaufnahmen enthalten mehrere Schuesse in Folge.
# Im Spiel kommt der Klang je abgegebenem Geschoss; deshalb wird daraus je
# ein Schuss mit seinem kurzen Nachhall, statt dieselbe Salve zu ueberlagern.
_SCHUSS_SEGMENTE = {
    "u_f09vejvoga-gun-shot-350315.mp3": (
        (0.12, 0.76), (1.38, 2.02), (2.21, 2.85), (3.47, 4.11),
        (4.35, 4.99), (5.60, 6.24), (6.45, 7.09), (7.70, 8.34),
    ),
    "freesound_community-clean-machine-gun-burst-98224.mp3": tuple(
        (max(0.0, start - 0.012), start + 0.105)
        for start in (0.02, 0.11, 0.20, 0.29, 0.38, 0.47, 0.56, 0.65,
                      0.74, 0.83, 0.92, 1.01, 1.10, 1.19, 1.28, 1.36)
    ),
}

# Zeitfenster nach dem Abhoeren der Wellenform (Sekunden). Die laengeren
# Originaldateien haben davor oder danach Stille bzw. bei Rauch einen langen
# Hintergrundton, der nicht bei jedem Wurf wiederholt werden soll.
_ZUSCHNITTE = {
    "ribhavagrawal-woosh-230554.mp3": (0.38, 0.62),
    "tmp_7901-951678082.mp3": (0.32, 0.94),
    "grenade-explosion.mp3": (0.38, 1.82),
    "freesound_community-glass-shatter-3-100155.mp3": (0.02, 0.34),
    # Das Flaechenfeuer bleibt 7.5 Sekunden aktiv; die lange Aufnahme traegt
    # das Lodern ueber diesen Zeitraum statt nur den kurzen Zuender.
    "gregorquendel-designed-fire-winds-swoosh-04-116788.mp3": (0.0, 7.5),
    # Der Rauch hat einen langen Gasstrom; der kurze Ausschnitt nahm genau
    # diesen Hauptbestandteil heraus.
    "smoke-grenade-sound-effect.mp3": (0.0, 9.143),
    "freesound_community-sniper-rifle-firing-shot-1-39789.mp3": (0.0, 2.8),
    # Die Aufnahme hat am Anfang rund 0,28 Sekunden digitale Stille; der
    # Schrotknall soll mit dem Schuss einsetzen, nicht erst danach.
    "universfield-shotgun-blast-352038.mp3": (0.14, 2.65),
    "yodguard-spear_thrust-6-382403.mp3": (0.0, 0.72),
    "universfield-combat-impact-352458.mp3": (0.0, 0.72),
    "universfield-hammer-steel-impact-454390.mp3": (0.0, 0.72),
    "fighting.mp3": (0.20, 2.42),
    "gta-v-wasted-death-sound.mp3": (0.0, 4.25),
}


def _ausschnitt(sound, start: float, ende: float):
    """Schneidet PCM-Material im bereits initialisierten Mischerformat."""
    try:
        roh = sound.get_raw()
        mixer = pygame.mixer.get_init()
    except (pygame.error, AttributeError):
        return sound
    if not roh or mixer is None:
        return sound
    rate, form, kanaele = mixer
    byte_pro_wert = abs(form) // 8
    rahmen = max(1, kanaele * byte_pro_wert)
    von = max(0, int(start * rate)) * rahmen
    bis = min(len(roh), int(ende * rate) * rahmen)
    von -= von % rahmen
    bis -= bis % rahmen
    if bis <= von:
        return sound
    try:
        return pygame.mixer.Sound(buffer=roh[von:bis])
    except pygame.error:
        return sound


def platzhalter_klang(name):
    """Registriert einen Erzeuger fuer einen Klang, den es noch nicht gibt."""
    def deko(fn):
        _PLATZHALTER[name] = fn
        return fn
    return deko


# ══════════════════════════════════════════════════════════════════
# Kleine Klangwerkstatt
# ══════════════════════════════════════════════════════════════════

def _rauschen(dur, vol, lp0, lp1, decay=2.4, seed=0, hp=False):
    """Gefiltertes Rauschen. Der Knall eines Schusses ist im Kern genau das.

    Seit 0.34.58 mit lokalen Namen und `-1 + 2 * random()` statt
    `uniform(-1, 1)` - das ist genau deren Rechnung, also dieselben
    Proben, nur ohne zwei Aufrufe je Probe."""
    n = max(1, int(RATE * dur))
    zufall = random.Random(seed).random
    exp = math.exp
    minus_zwei_pi = -2 * math.pi
    spanne = lp1 - lp0
    out = [0.0] * n
    y = prev = 0.0
    for i in range(n):
        p = i / n
        k = 1 - exp(minus_zwei_pi * (lp0 + spanne * p) / RATE)
        y += k * (-1.0 + 2.0 * zufall() - y)
        s = (y - prev) if hp else y
        prev = y
        out[i] = s * (1 - p) ** decay * vol
    return out


def _schlag(f0, f1, dur, vol, decay=3.0):
    """Tiefer Stoss mit fallender Tonhoehe, gibt dem Schuss Koerper."""
    n = max(1, int(RATE * dur))
    out = [0.0] * n
    ph = 0.0
    tp = 2 * math.pi
    sin = math.sin
    for i in range(n):
        p = i / n
        ph += tp * (f0 * (1 - p) + f1 * p) / RATE
        out[i] = sin(ph) * (1 - p) ** decay * vol
    return out


def _mischen(*teile):
    n = max(len(t) for t in teile)
    out = [0.0] * n
    for t in teile:
        out[:len(t)] = [a + s for a, s in zip(out, t)]
    return out


def _zu_sound(proben, gain=1.0):
    init = pygame.mixer.get_init()
    if not init:
        return None
    kanaele = init[2]
    n = len(proben)
    aus = min(n // 3, int(0.008 * RATE))          # kurzer Ausklang, sonst knackt es
    for i in range(aus):
        proben[n - 1 - i] *= i / aus
    spitze = max(1e-6, max(map(abs, proben)))
    norm = min(1.0, 0.94 / spitze) if spitze > 0.94 else 1.0
    # Eine Liste in einem Zug statt je Probe max, min und append (seit
    # 0.34.58, dieselben Werte): das war gemessen die Haelfte der Zeit,
    # die das Anlegen aller Klaenge kostete.
    werte = array.array("h", [
        int((-1.0 if (x := s * norm * gain) < -1.0 else (1.0 if x > 1.0 else x)) * 31000)
        for s in proben])
    if kanaele > 1:
        buf = array.array("h", bytes(2 * kanaele * n))
        for c in range(kanaele):
            buf[c::kanaele] = werte
    else:
        buf = werte
    try:
        return pygame.mixer.Sound(buffer=buf.tobytes())
    except pygame.error:
        return None


# ══════════════════════════════════════════════════════════════════
# Platzhalter
# ══════════════════════════════════════════════════════════════════

@platzhalter_klang("schuss_repetierer")
def _schuss_repetierer(seed=0):
    """Trockener, harter Knall mit kurzem Metallnachhall."""
    return _mischen(
        _rauschen(0.16, 0.95, 7000, 900, 3.2, seed + 1),
        _rauschen(0.05, 0.55, 12000, 6000, 2.0, seed + 2, hp=True),
        _schlag(180, 62, 0.13, 0.65, 3.4),
        [0.0] * int(RATE * 0.012) + _rauschen(0.22, 0.16, 2600, 700, 2.6, seed + 3),
    )


@platzhalter_klang("schuss_schrot")
def _schuss_schrot(seed=0):
    """Tiefer, breiter Schlag, laenger im Ausklang."""
    return _mischen(
        _rauschen(0.34, 1.0, 4200, 320, 2.1, seed + 11),
        _rauschen(0.06, 0.45, 9000, 3000, 1.8, seed + 12, hp=True),
        _schlag(120, 44, 0.30, 0.85, 2.6),
        [0.0] * int(RATE * 0.02) + _rauschen(0.40, 0.22, 1400, 380, 2.2, seed + 13),
    )


@platzhalter_klang("schuss_sturm")
def _schuss_sturm(seed=0):
    """Kuerzer und haerter als der Repetierer, fuer Dauerfeuer gedacht."""
    return _mischen(
        _rauschen(0.11, 0.9, 8000, 1400, 3.6, seed + 21),
        _rauschen(0.04, 0.5, 13000, 7000, 2.2, seed + 22, hp=True),
        _schlag(210, 84, 0.09, 0.55, 3.8),
    )


@platzhalter_klang("lmg_dauer")
def _lmg_dauer(seed=0):
    """Kurzer, weicher MG-Schuss mit leisem mechanischem Ausklang."""
    return _mischen(
        _rauschen(0.075, 0.72, 6200, 700, 2.4, seed + 81),
        _rauschen(0.025, 0.24, 11500, 3800, 2.0, seed + 82, hp=True),
        _schlag(175, 72, 0.13, 0.38, 2.2),
        [0.0] * int(RATE * 0.025)
        + _rauschen(0.11, 0.16, 1800, 430, 2.0, seed + 83),
    )


# Fuer die Salve gibt es nur die Aufnahme im CODEX-Ordner. Fehlt sie oder
# laesst sie sich nicht lesen (MP3 je nach SDL-Fassung), blieb das MG im
# Salvenmodus stumm - darum derselbe Schuss wie im Dauerfeuer als Rueckfall.
platzhalter_klang("lmg_salve")(_lmg_dauer)


@platzhalter_klang("schuss_scharf")
def _schuss_scharf(seed=0):
    """Ein einzelner, sehr lauter Knall mit langem Nachhall."""
    return _mischen(
        _rauschen(0.55, 1.0, 6500, 240, 1.8, seed + 31),
        _rauschen(0.07, 0.6, 11000, 4000, 1.6, seed + 32, hp=True),
        _schlag(150, 46, 0.34, 0.9, 2.2),
        [0.0] * int(RATE * 0.03) + _rauschen(0.7, 0.3, 1800, 300, 1.9, seed + 33),
    )


@platzhalter_klang("granate")
def _granate(seed=0):
    """Tiefer Schlag, Druckwelle, langes Grollen."""
    return _mischen(
        _schlag(90, 28, 0.9, 1.0, 1.8),
        _rauschen(0.8, 0.9, 5000, 160, 1.5, seed + 41),
        [0.0] * int(RATE * 0.04) + _rauschen(1.2, 0.45, 900, 120, 1.4, seed + 42),
    )


@platzhalter_klang("c4_explosion")
def _c4_explosion(seed=0):
    """Rueckfall fuer C4: wie die Granate, aber tiefer und laenger.

    Auch hier gibt es sonst nur die Aufnahme im CODEX-Ordner; ohne sie
    zuendete C4 lautlos.
    """
    return _mischen(
        _schlag(70, 22, 1.2, 1.0, 1.6),
        _rauschen(1.0, 1.0, 4200, 120, 1.4, seed + 91),
        [0.0] * int(RATE * 0.06) + _rauschen(1.6, 0.5, 700, 90, 1.3, seed + 92),
    )


@platzhalter_klang("nahkampf")
def _nahkampf(seed=0):
    """Metall auf Metall, kurz und scharf."""
    return _mischen(
        _rauschen(0.10, 0.7, 9000, 2200, 3.4, seed + 51, hp=True),
        _schlag(620, 280, 0.12, 0.4, 3.0),
        _schlag(1400, 900, 0.09, 0.25, 4.0),
    )


@platzhalter_klang("sturz")
def _sturz(seed=0):
    """Aufsetzen nach einem Fall: dumpfer Schlag und aufwirbelnder Staub.

    Tiefer als der Nahkampf und ohne Metall - man soll ihn nicht mit einem
    Treffer verwechseln, sondern mit Stiefeln auf Blech.
    """
    return _mischen(
        _schlag(150, 58, 0.26, 0.85, 2.2),
        _rauschen(0.30, 0.5, 2600, 420, 2.0, seed + 81),
        [0.0] * int(RATE * 0.02) + _rauschen(0.22, 0.28, 800, 200, 1.8, seed + 82),
    )


@platzhalter_klang("platsch")
def _platsch(seed=0):
    """Ins tiefe Wasser (seit 0.34.140): ein dumpfer Schlag aufs Wasser,
    dann Gluckern und Spritzer."""
    return _mischen(
        _schlag(110, 60, 0.22, 0.7, 2.6),
        _rauschen(0.35, 0.6, 3200, 600, 2.2, seed + 141),
        [0.0] * int(RATE * 0.05) + _rauschen(0.45, 0.3, 1400, 300, 1.6, seed + 142),
    )


@platzhalter_klang("wurf")
def _wurf(seed=0):
    return _rauschen(0.22, 0.4, 1800, 5200, 1.6, seed + 61, hp=True)


@platzhalter_klang("medkit")
def _medkit(seed=0):
    return _mischen(_schlag(520, 760, 0.18, 0.35, 2.0),
                    _rauschen(0.12, 0.2, 3000, 900, 2.4, seed + 71))


@platzhalter_klang("aufheben")
def _aufheben(seed=0):
    return _mischen(_schlag(880, 1180, 0.12, 0.3, 2.4),
                    _schlag(1320, 1760, 0.09, 0.18, 3.0))


@platzhalter_klang("trefferzeichen")
def _trefferzeichen(seed=0):
    """Der eigene Treffer: ein kurzes, helles Ticken. Hoch und trocken,
    damit es durch Schuesse und Explosionen hindurch zu hoeren ist, ohne
    laut zu sein."""
    return _mischen(_schlag(2600, 2100, 0.035, 0.32, 7.0),
                    _rauschen(0.025, 0.18, 9000, 4000, 6.0, seed + 95, hp=True))


@platzhalter_klang("trefferzeichen_toedlich")
def _trefferzeichen_toedlich(seed=0):
    """Erledigt: dasselbe Ticken, dahinter ein tieferer zweiter Schlag."""
    return _mischen(_schlag(2600, 2100, 0.035, 0.30, 7.0),
                    [0.0] * int(RATE * 0.05)
                    + _schlag(900, 620, 0.12, 0.38, 3.5),
                    _rauschen(0.03, 0.16, 9000, 4000, 6.0, seed + 96, hp=True))


@platzhalter_klang("buggy_tuer")
def _buggy_tuer(seed=0):
    """Einsteigen oder Aussteigen: ein Rohr klappert gegen den Sitz, und
    der Motor brummt kurz auf. Kein Motorgeraeusch im Dauerlauf - das
    muesste je Wagen und Entfernung mitlaufen und waere mehr Laerm als
    Nutzen."""
    return _mischen(_schlag(260, 180, 0.08, 0.45, 4.0),
                    _rauschen(0.05, 0.25, 6000, 2000, 5.0, seed + 91, hp=True),
                    [0.0] * int(RATE * 0.07)
                    + _schlag(62, 88, 0.30, 0.42, 1.6),
                    [0.0] * int(RATE * 0.07)
                    + _rauschen(0.30, 0.16, 300, 140, 1.8, seed + 92))


@platzhalter_klang("ueberhitzt")
def _ueberhitzt(seed=0):
    """Eine Chor-Waffe oder ein Fahrzeug-MG ist zu heiss und kuehlt ab (seit
    0.34.130): ein Klacken und Dampf, der zischend entweicht. Einmal, kurz.
    Das elektrische Pfeifen, das darin herunterfuhr, ist seit 0.34.172 weg
    (gemeldet: "dieser hohe Sound soll raus" - der Dampf "ist richtig gut")."""
    return _mischen(_schlag(900, 380, 0.05, 0.35, 3.0),
                    [0.0] * int(RATE * 0.04) + _rauschen(0.95, 0.32, 7600, 2400, 1.3, seed + 131, hp=True),
                    [0.0] * int(RATE * 0.06) + _rauschen(0.7, 0.12, 1400, 600, 2.0, seed + 132))


@platzhalter_klang("bomber")
def _bomber(seed=0):
    """Ein Stueck Triebwerk des Napalm-Bombers (seit 0.34.130): tiefes Grollen,
    ein heulender Turbinenton darin, weich ein- und ausgeblendet - alle 0,45 s
    eines an seinem Ort, die sich ueberlappen und zusammen den Ueberflug
    ergeben."""
    n = int(RATE * 1.2)
    ton = []
    phase = 0.0
    for i in range(n):
        p = i / n
        f = 520.0 + 30.0 * math.sin(p * 9.0)
        phase += 2 * math.pi * f / RATE
        huelle = math.sin(math.pi * p) ** 2
        ton.append(math.sin(phase) * 0.05 * huelle)
    grollen = _rauschen(1.2, 0.55, 260, 220, 0.0, seed + 141)
    rauschen = _rauschen(1.2, 0.18, 1600, 1400, 0.0, seed + 142)
    huelle = [math.sin(math.pi * i / n) ** 2 for i in range(n)]
    return _mischen(ton, [a * h for a, h in zip(grollen, huelle)],
                    [a * h for a, h in zip(rauschen, huelle)])


@platzhalter_klang("anflug")
def _anflug(seed=0):
    """Ein Transportflugzeug zieht vorbei (seit 0.34.138): tiefes
    Propellerbrummen, an- und abschwellend. Fuer Abwurf, Fallschirmjaeger und
    die grosse Aufklaerungsdrohne - vorher klang dort der Quadrokopter der
    Spaehdrohne (gemeldet: "an zufaelligen Stellen den Sound der Drohne")."""
    dauer = 1.6
    n = int(RATE * dauer)
    ton = []
    phase = 0.0
    for i in range(n):
        p = i / n
        f = 92.0 - 10.0 * p                       # leicht fallend: es zieht vorbei
        phase += 2 * math.pi * f / RATE
        blatt = 0.6 + 0.4 * math.sin(2 * math.pi * 23.0 * i / RATE)   # Propellerschlag
        huelle = math.sin(math.pi * p) ** 1.5
        ton.append((math.sin(phase) + 0.35 * math.sin(2 * phase)) * 0.16 * blatt * huelle)
    grollen = _rauschen(dauer, 0.35, 180, 160, 0.0, seed + 151)
    huelle = [math.sin(math.pi * i / n) ** 1.5 for i in range(n)]
    return _mischen(ton, [a * h for a, h in zip(grollen, huelle)])


@platzhalter_klang("napalm_fall")
def _napalm_fall(seed=0):
    """Eine Napalmbombe faellt (seit 0.34.130): ein Pfeifen, das tiefer wird."""
    n = int(RATE * 1.0)
    ton = []
    phase = 0.0
    for i in range(n):
        p = i / n
        f = 1500.0 - 900.0 * p
        phase += 2 * math.pi * f / RATE
        ton.append(math.sin(phase) * 0.14 * min(1.0, p * 6.0) * (1.0 - p * 0.4))
    return _mischen(ton, _rauschen(1.0, 0.05, 3000, 1500, 0.4, seed + 151, hp=True))


@platzhalter_klang("buggy_aufprall")
def _buggy_aufprall(seed=0):
    """Der Buggy faehrt gegen etwas: Blech und ein dumpfer Schlag."""
    return _mischen(_schlag(120, 52, 0.22, 0.8, 2.6),
                    _rauschen(0.18, 0.45, 7000, 1500, 3.0, seed + 93, hp=True),
                    _schlag(780, 520, 0.14, 0.18, 3.6))


@platzhalter_klang("schuss_kanone")
def _schuss_kanone(seed=0):
    """Die Panzerkanone (seit 0.34.59): ein sehr tiefer, harter Schlag mit
    Druck und langem Nachhall - tiefer als jede Handwaffe."""
    return _mischen(
        _schlag(80, 26, 0.7, 1.0, 1.9),
        _rauschen(0.5, 1.0, 5200, 200, 1.7, seed + 101),
        _rauschen(0.06, 0.6, 11000, 4000, 2.0, seed + 102, hp=True),
        [0.0] * int(RATE * 0.05) + _rauschen(1.1, 0.35, 900, 110, 1.5, seed + 103),
    )


@platzhalter_klang("schuss_bug_mg")
def _schuss_bug_mg(seed=0):
    """Bug-MG und Ring-MG: wie das MG zu Fuss, etwas dumpfer - es sitzt
    in Blech."""
    return _mischen(
        _rauschen(0.08, 0.7, 5200, 600, 2.4, seed + 111),
        _rauschen(0.025, 0.2, 10000, 3600, 2.0, seed + 112, hp=True),
        _schlag(150, 64, 0.12, 0.42, 2.2),
    )


platzhalter_klang("schuss_ring_mg")(_schuss_bug_mg)


@platzhalter_klang("schuss_flak_kanone")
def _schuss_flak(seed=0):
    """Der Flak-Vierling (seit 0.34.118): ein harter Schlag mit hellem Knall
    obenauf, kuerzer als die Panzerkanone, lauter als ein MG."""
    return _mischen(
        _schlag(120, 42, 0.3, 0.95, 2.0),
        _rauschen(0.2, 0.9, 6500, 500, 2.2, seed + 201),
        _rauschen(0.04, 0.55, 12000, 4000, 2.0, seed + 202, hp=True),
    )


@platzhalter_klang("flak_burst")
def _flak_burst(seed=0):
    """Eine Flakwolke platzt: ein dumpfes Wummern, darueber ein Knistern von Splittern."""
    return _mischen(
        _schlag(74, 30, 0.38, 0.9, 1.8),
        _rauschen(0.45, 0.6, 3000, 300, 1.6, seed + 211),
        [0.0] * int(RATE * 0.03) + _rauschen(0.3, 0.4, 9000, 2500, 3.0, seed + 212, hp=True),
    )


@platzhalter_klang("fallschirm_riss")
def _fallschirm_riss(seed=0):
    """Der Schirm reisst: ein langes, hohes Reissen von Stoff, ein Knall am Anfang."""
    return _mischen(
        _schlag(300, 120, 0.08, 0.5, 3.0),
        _rauschen(0.55, 0.55, 9500, 1800, 1.1, seed + 221, hp=True),
        _rauschen(0.3, 0.3, 4000, 900, 2.0, seed + 222),
    )


@platzhalter_klang("werfer_explosion")
def _werfer_explosion_ton(seed=0):
    """Der Werfer geht hoch (seit 0.34.120): der lauteste Ton des Spiels. Ein
    Schlag, den man im Bauch spuert, ein langes Grollen darunter, ein
    Rauschen aus Druck und Splittern, ein Knistern und herabfallende Teile."""
    return _mischen(
        _schlag(46, 14, 1.6, 1.0, 1.4),
        _schlag(120, 34, 0.9, 1.0, 1.8),
        _rauschen(1.8, 1.0, 5600, 100, 1.3, seed + 251),
        _rauschen(0.08, 0.7, 12000, 5000, 2.0, seed + 252, hp=True),
        [0.0] * int(RATE * 0.22) + _rauschen(1.5, 0.45, 1600, 140, 1.2, seed + 253),
        [0.0] * int(RATE * 0.5) + _rauschen(1.3, 0.28, 9000, 1800, 2.2, seed + 254, hp=True),
        [0.0] * int(RATE * 0.9) + _schlag(190, 70, 0.3, 0.4, 3.0),
    )


@platzhalter_klang("atomschlag")
def _atomschlag_ton(seed=0):
    """Der Atomschlag (seit 0.34.228): ein Riss, dann nichts - und dann der
    Druck. Ein Schlag, so tief, dass man ihn mehr spuert als hoert, darueber
    ein Sturm, der anschwillt und acht Sekunden lang ausrollt."""
    dauer = 7.5
    sturm = _rauschen(dauer, 1.0, 1500, 70, 0.0, seed + 401)
    grollen = _rauschen(dauer, 1.0, 260, 60, 0.0, seed + 402)
    n = len(sturm)
    for i in range(n):
        s = i / RATE
        huelle = min(1.0, s / 0.35) * math.exp(-s / 2.3)
        wogt = 0.78 + 0.22 * math.sin(s * 3.1 + 0.6 * math.sin(s * 1.3))
        sturm[i] *= huelle * wogt * 0.8
        if i < len(grollen):
            grollen[i] *= min(1.0, s / 0.2) * math.exp(-s / 3.0) * (0.8 + 0.2 * math.sin(s * 5.3))
    pause = [0.0] * int(RATE * 0.16)
    return _mischen(
        _rauschen(0.12, 0.85, 14000, 5000, 1.6, seed + 403, hp=True),
        pause + _schlag(38, 11, 3.2, 1.0, 1.0),
        pause + _schlag(84, 20, 1.6, 1.0, 1.5),
        pause + sturm,
        pause + grollen,
        [0.0] * int(RATE * 1.7) + _schlag(52, 16, 2.0, 0.5, 1.4),
    )


@platzhalter_klang("atom_bomber")
def _atom_bomber_ton(seed=0):
    """Ein Stueck Triebwerk des Atombombers (seit 0.34.231): schwerer und
    tiefer als der Napalm-Bomber. Vier Turbinen, jede um ein paar Hertz
    verstimmt - darum schwebt der Ton -, darunter ein Grollen, das man mehr
    spuert, und das Fauchen der Strahlen. Alle `brumm_takt` s eines an seinem
    Ort; ueberlappend ergeben sie den Ueberflug."""
    dauer = 1.5
    n = int(RATE * dauer)
    sin = math.sin
    tp = 2 * math.pi
    huelle = [math.sin(math.pi * i / n) ** 2 for i in range(n)]
    ton = [0.0] * n
    for f, phase0, laut in ((212.0, 0.0, 0.05), (215.5, 1.1, 0.05), (219.0, 2.3, 0.045), (222.5, 0.7, 0.045),
                            (424.0, 0.4, 0.018), (438.0, 1.9, 0.014)):
        w = tp * f / RATE
        for i in range(n):
            ton[i] += sin(w * i + phase0) * laut
    grollen = _rauschen(dauer, 0.95, 120, 110, 0.0, seed + 411)
    fauchen = _rauschen(dauer, 0.32, 1300, 1200, 0.0, seed + 412)
    zischen = _rauschen(dauer, 0.10, 6000, 6000, 0.0, seed + 413, hp=True)
    for i in range(n):
        s = i / RATE
        wogt = 0.85 + 0.15 * sin(tp * 0.9 * s + 0.4)
        grollen[i] *= huelle[i] * wogt
        fauchen[i] *= huelle[i]
        zischen[i] *= huelle[i]
        ton[i] *= huelle[i] * (0.8 + 0.2 * sin(tp * 2.7 * s))
    return _mischen(ton, grollen, fauchen, zischen)


@platzhalter_klang("atom_ab")
def _atom_ab_ton(seed=0):
    """Die Atombombe klinkt aus (seit 0.34.231): die Schlossbuegel schlagen
    auf, Hydraulik zischt, die Last ist weg - ein tiefer Schlag im Rumpf."""
    return _mischen(
        _schlag(360, 210, 0.07, 0.55, 3.2),
        [0.0] * int(RATE * 0.045) + _schlag(520, 300, 0.05, 0.4, 3.6),
        _rauschen(0.5, 0.28, 5200, 2600, 1.6, seed + 421, hp=True),
        [0.0] * int(RATE * 0.03) + _schlag(70, 40, 0.5, 0.9, 2.0),
        [0.0] * int(RATE * 0.03) + _rauschen(0.6, 0.35, 420, 160, 1.6, seed + 422),
    )


@platzhalter_klang("atom_schirm")
def _atom_schirm_ton(seed=0):
    """Der Bremsschirm reisst auf (seit 0.34.231): ein anschwellendes Rauschen,
    dann der Knall des Tuchs, das sich fuellt, und ein Flattern, das ausklingt."""
    zug = _rauschen(0.32, 0.6, 600, 3600, 0.0, seed + 431)
    n = len(zug)
    for i in range(n):
        zug[i] *= (i / n) ** 1.8
    flattern = _rauschen(1.4, 0.45, 900, 500, 1.4, seed + 432)
    tp = 2 * math.pi
    for i in range(len(flattern)):
        s = i / RATE
        flattern[i] *= 0.55 + 0.45 * math.sin(tp * (14.0 - 5.0 * s) * s)
    knall = int(RATE * 0.3)
    return _mischen(
        zug,
        [0.0] * knall + _schlag(110, 55, 0.35, 1.0, 2.4),
        [0.0] * knall + _rauschen(0.12, 0.8, 9000, 2500, 2.2, seed + 433),
        [0.0] * knall + flattern,
    )


@platzhalter_klang("atom_fall")
def _atom_fall_ton(seed=0):
    """Die Bombe kommt herunter (seit 0.34.231, so lang wie K.ATOMBOMBER
    `fall`): Wind an der Huelle, das Tuch, das im Luftstrom schlaegt, und
    darunter ein tiefer Ton, der langsam faellt und lauter wird - bis zum
    Augenblick des Blitzes, dann reisst alles ab."""
    dauer = float(K.ATOMBOMBER["fall"])
    n = int(RATE * dauer)
    wind = _rauschen(dauer, 0.55, 700, 1600, 0.0, seed + 441)
    tuch = _rauschen(dauer, 0.35, 380, 520, 0.0, seed + 442)
    tp = 2 * math.pi
    sin = math.sin
    ton = [0.0] * n
    phase = 0.0
    for i in range(n):
        p = i / n
        s = i / RATE
        auf = min(1.0, s / 0.25)
        lauter = auf * (0.35 + 0.65 * p ** 1.6)
        wind[i] *= lauter * (0.85 + 0.15 * sin(tp * 0.6 * s))
        tuch[i] *= lauter * (0.5 + 0.5 * sin(tp * 7.5 * s + 0.8 * sin(tp * 1.1 * s))) * (s > 0.75)
        f = 62.0 - 18.0 * p
        phase += tp * f / RATE
        ton[i] = (sin(phase) + 0.3 * sin(2 * phase)) * 0.16 * lauter * p
    return _mischen(wind, tuch, ton)


@platzhalter_klang("werfer_start")
def _werfer_start_ton(seed=0):
    """Eine Rakete des Werfers verlaesst ihr Rohr (seit 0.34.143, gemeldet:
    "die Artillerieraketen ... haben noch keine Sounds"). Schwerer als die
    Panzerfaust: ein Stoss beim Zuenden, ein brausender Schub, der anschwillt
    und lang nachzischt, darunter das Grollen des Rueckstrahls."""
    zischen = _rauschen(0.9, 0.9, 700, 3600, 0.4, seed + 261)
    n = len(zischen)
    for i in range(n):
        p = i / n
        zischen[i] *= min(1.0, p * 10.0) * (1.0 - p) ** 1.1
    return _mischen(
        _schlag(96, 38, 0.35, 0.85, 2.0),
        zischen,
        _rauschen(0.7, 0.5, 320, 90, 1.4, seed + 262),
        _rauschen(0.05, 0.4, 11000, 4000, 2.0, seed + 263, hp=True),
    )


@platzhalter_klang("werfer_anflug")
def _werfer_anflug_ton(seed=0):
    """Eine Rakete des Werfers kommt herunter (seit 0.34.143): ein Heulen,
    das fallend lauter wird und mit dem Einschlag abreisst - wer es hoert,
    hat noch einen Herzschlag Zeit."""
    dauer = 1.1
    n = int(RATE * dauer)
    heulen = []
    phase = 0.0
    for i in range(n):
        p = i / n
        f = 1500.0 - 900.0 * p
        phase += 2 * math.pi * f / RATE
        heulen.append(math.sin(phase) * 0.22 * p ** 1.6)
    rauschen = _rauschen(dauer, 0.5, 2500, 5000, 0.0, seed + 264)
    for i in range(n):
        rauschen[i] *= (i / n) ** 2.2
    return _mischen(heulen, rauschen)


@platzhalter_klang("einschlag")
def _einschlag_ton(seed=0):
    """Eine Rakete oder Bombe schlaegt ein (seit 0.34.143): ein harter
    Schlag, der Druck, dann Erde, die herunterprasselt - kleiner als der
    Werfer, der hochgeht, groesser als die Panzergranate."""
    return _mischen(
        _schlag(70, 18, 1.2, 1.0, 1.5),
        _schlag(150, 45, 0.5, 0.7, 2.2),
        _rauschen(1.2, 1.0, 5200, 120, 1.4, seed + 271),
        _rauschen(0.06, 0.6, 12000, 5000, 2.0, seed + 272, hp=True),
        [0.0] * int(RATE * 0.3) + _rauschen(0.9, 0.3, 7000, 1500, 1.8, seed + 273, hp=True),
    )


@platzhalter_klang("bombe_ab")
def _bombe_ab(seed=0):
    """Die Lunte der Schrottbombe faengt Feuer (seit 0.34.123): ein kurzes
    Kratzen wie ein Streichholz, dann ein Aufzischen."""
    return _mischen(_rauschen(0.05, 0.5, 5200, 2600, 4.0, seed + 241, hp=True),
                    [0.0] * int(RATE * 0.05) + _rauschen(0.22, 0.4, 8500, 3500, 1.6, seed + 243, hp=True))


@platzhalter_klang("bombe_fall")
def _bombe_fall_ton(seed=0):
    """Die fallende Schrottbombe pfeift nicht - ihre Lunte zischt und
    knistert (seit 0.34.123)."""
    knistern = _rauschen(1.0, 0.18, 9500, 4000, 0.4, seed + 242, hp=True)
    r = random.Random(seed + 244)
    for _ in range(14):
        i = r.randrange(0, max(1, len(knistern) - 200))
        for k in range(120):
            knistern[i + k] += (r.random() - 0.5) * 0.5 * (1.0 - k / 120.0)
    return knistern


@platzhalter_klang("absturz")
def _absturz(seed=0):
    """Ein Fahrzeug schlaegt nach dem Sturz auf: Wucht, Blech, Staub."""
    return _mischen(
        _schlag(62, 24, 0.55, 1.0, 2.0),
        _rauschen(0.6, 0.75, 2400, 150, 1.8, seed + 231),
        _schlag(430, 170, 0.32, 0.3, 3.0),
        [0.0] * int(RATE * 0.06) + _rauschen(0.4, 0.35, 7500, 1200, 2.2, seed + 232, hp=True),
    )


@platzhalter_klang("panzer_einschlag")
def _panzer_einschlag(seed=0):
    """Der Einschlag der Kanone: groesser als Granate und C4."""
    return _mischen(
        _schlag(64, 20, 1.3, 1.0, 1.5),
        _rauschen(1.1, 1.0, 4600, 110, 1.3, seed + 121),
        [0.0] * int(RATE * 0.08) + _rauschen(1.8, 0.5, 650, 80, 1.2, seed + 122),
    )


@platzhalter_klang("panzer_motor")
def _panzer_motor(seed=0):
    """Ein Stueck Motor und Kette: tiefes Brummen, darin das Klacken der
    Glieder. Kurz - es wird in einem Takt wiederholt, solange er faehrt."""
    n = int(RATE * 0.45)
    brumm = []
    phase = 0.0
    for i in range(n):
        p = i / n
        phase += 2 * math.pi * (46.0 + 6.0 * math.sin(p * 18.0)) / RATE
        brumm.append(math.sin(phase) * 0.5 * min(1.0, p * 8) * (1 - p) ** 0.6)
    klacken = []
    for k in range(6):
        klacken += [0.0] * int(RATE * 0.06) + _schlag(900, 500, 0.012, 0.18, 4.0)
    return _mischen(brumm, klacken, _rauschen(0.45, 0.18, 500, 200, 0.8, seed + 131))


@platzhalter_klang("panzerwagen_motor")
def _panzerwagen_motor(seed=0):
    """Ein schwerer Diesel, hoeher als der Panzer und ohne Kette."""
    n = int(RATE * 0.38)
    brumm = []
    phase = 0.0
    for i in range(n):
        p = i / n
        phase += 2 * math.pi * (68.0 + 10.0 * math.sin(p * 24.0)) / RATE
        brumm.append(math.sin(phase) * 0.45 * min(1.0, p * 8) * (1 - p) ** 0.7)
    return _mischen(brumm, _rauschen(0.38, 0.2, 800, 300, 0.9, seed + 141))


def _motor_stueck(dauer, grund, wobble, takt_hz, puls, laut, seed, rausch_lp=900, rausch_laut=0.18):
    """Ein Stueck Motor fuer die Wagen, die bis 0.34.143 stumm fuhren: ein
    Grundton mit leichtem Schwanken, gepulst wie die Zuendungen, sanft ein-
    und ausgeblendet, damit die Wiederholung im Takt nicht knackt."""
    n = int(RATE * dauer)
    ton = []
    phase = 0.0
    tp = 2 * math.pi
    sin = math.sin
    for i in range(n):
        p = i / n
        phase += tp * (grund + wobble * sin(p * 20.0)) / RATE
        schlag = 1.0 - puls + puls * (0.5 + 0.5 * sin(tp * takt_hz * i / RATE)) ** 2
        huelle = min(1.0, p * 8.0) * min(1.0, (1.0 - p) * 6.0)
        ton.append((sin(phase) + 0.4 * sin(2.0 * phase)) * laut * schlag * huelle)
    rauschen = _rauschen(dauer, rausch_laut, rausch_lp, rausch_lp * 0.4, 0.0, seed)
    for i in range(n):
        p = i / n
        rauschen[i] *= min(1.0, p * 8.0) * min(1.0, (1.0 - p) * 6.0)
    return _mischen(ton, rauschen)


@platzhalter_klang("buggy_motor")
def _buggy_motor(seed=0):
    """Der Buggy: ein kleiner, drehfreudiger Benziner, heller als die Laster."""
    return _motor_stueck(0.34, 105.0, 12.0, 38.0, 0.45, 0.3, seed + 281, 1400, 0.16)


@platzhalter_klang("krad_motor")
def _krad_motor(seed=0):
    """Das Krad: ein Einzylinder, der knattert - deutlich gepulst."""
    return _motor_stueck(0.28, 82.0, 8.0, 24.0, 0.85, 0.32, seed + 282, 1800, 0.14)


@platzhalter_klang("lkw_motor")
def _lkw_motor(seed=0):
    """Die Laster (Tross-, Spulen-, Funkwagen, Werfer): ein brummiger
    Diesel, tiefer als der Buggy, nicht so schwer wie der Panzerwagen."""
    return _motor_stueck(0.44, 58.0, 7.0, 16.0, 0.4, 0.38, seed + 283, 700, 0.2)


@platzhalter_klang("rotor")
def _rotor(seed=0):
    """Der Tragschrauber: das Wummern der Blaetter ueber einem kleinen
    Motor - "wopp wopp", gut von den Wagen am Boden zu unterscheiden."""
    dauer = 0.4
    n = int(RATE * dauer)
    wumm = _rauschen(dauer, 0.6, 600, 600, 0.0, seed + 284)
    for i in range(n):
        p = i / n
        # Zwei Blaetter, etwa 7 Schlaege je Sekunde je Blatt: 14 Hz.
        blatt = (0.5 + 0.5 * math.cos(2 * math.pi * 14.0 * i / RATE)) ** 6
        wumm[i] *= (0.15 + 0.85 * blatt) * min(1.0, p * 8.0) * min(1.0, (1.0 - p) * 6.0)
    return _mischen(wumm, _motor_stueck(dauer, 120.0, 6.0, 40.0, 0.2, 0.12, seed + 285, 2000, 0.06))


@platzhalter_klang("rammen")
def _rammen(seed=0):
    """Ein Fahrzeug rammt jemanden: dumpfer Schlag, Blech."""
    return _mischen(_schlag(110, 46, 0.26, 0.9, 2.4),
                    _rauschen(0.2, 0.5, 4200, 900, 2.6, seed + 151),
                    _schlag(620, 400, 0.12, 0.16, 3.4))


# Zerstoerung (seit 0.34.170, zerstoerung.py): je Material ein Bruch.
@platzhalter_klang("holz_bruch")
def _holz_bruch(seed=0):
    """Holz bricht: ein trockenes Krachen, Splittern, ein dumpfer Fall."""
    return _mischen(_rauschen(0.08, 0.9, 9000, 2500, 5.0, seed + 171, hp=True),
                    [0.0] * int(RATE * 0.02) + _rauschen(0.35, 0.55, 3200, 600, 2.6, seed + 172),
                    _schlag(140, 70, 0.3, 0.6, 2.4))


@platzhalter_klang("mauer_bruch")
def _mauer_bruch(seed=0):
    """Eine Mauer bricht: tiefer Schlag, dann rieselnde Steine."""
    return _mischen(_schlag(70, 30, 0.9, 1.0, 1.6),
                    _rauschen(0.9, 0.8, 3800, 160, 1.5, seed + 173),
                    [0.0] * int(RATE * 0.25) + _rauschen(1.3, 0.35, 2600, 500, 1.8, seed + 174, hp=True))


@platzhalter_klang("metall_bruch")
def _metall_bruch(seed=0):
    """Ein Fass reisst: Blech kreischt und scheppert."""
    return _mischen(_schlag(520, 260, 0.35, 0.5, 3.0),
                    _schlag(1240, 900, 0.25, 0.25, 3.6),
                    _rauschen(0.4, 0.6, 7000, 1200, 2.4, seed + 175))


@platzhalter_klang("sand_bruch")
def _sand_bruch(seed=0):
    """Ein Sandsack platzt: dumpfer Schlag, rieselnder Sand."""
    return _mischen(_schlag(110, 60, 0.25, 0.7, 2.8),
                    _rauschen(0.7, 0.5, 2400, 400, 1.7, seed + 176))


@platzhalter_klang("metall_abprall")
def _metall_abprall(seed=0):
    """Eine Kugel prallt vom Fass ab: hell und kurz."""
    return _mischen(_schlag(2400, 1500, 0.12, 0.45, 4.2),
                    _rauschen(0.06, 0.35, 11000, 5000, 6.0, seed + 177, hp=True))


@platzhalter_klang("autoball_stoss")
def _autoball_stoss(seed=0):
    """Ein Wagen trifft den Ball: ein hohler, praller Schlag - Gummi und
    Luft, kein Blech."""
    return _mischen(_schlag(170, 95, 0.16, 0.75, 3.4),
                    _schlag(420, 300, 0.07, 0.25, 6.0),
                    _rauschen(0.05, 0.22, 3000, 900, 6.0, seed + 101))


@platzhalter_klang("autoball_tor")
def _autoball_tor(seed=0):
    """Tor: ein Horn in zwei Toenen, darunter ein Rauschen wie eine Menge."""
    horn = []
    n = int(RATE * 1.1)
    for i in range(n):
        p = i / n
        f = 233.0 if p < 0.45 else 311.0
        t = i / RATE
        welle = sum(math.sin(2 * math.pi * f * k * t) / k for k in (1, 2, 3, 4))
        huelle = min(1.0, (p % 0.45) * 40) * (1.0 - p) ** 0.6
        horn.append(welle * 0.16 * huelle)
    return _mischen(horn, _rauschen(1.4, 0.30, 2400, 1200, 1.1, seed + 102))


@platzhalter_klang("autoball_boost")
def _autoball_boost(seed=0):
    """Der Schub zuendet: ein kurzes Fauchen."""
    return _mischen(_rauschen(0.35, 0.40, 2600, 700, 2.4, seed + 103),
                    _schlag(90, 140, 0.25, 0.30, 2.2))


@platzhalter_klang("autoball_pfiff")
def _autoball_pfiff(seed=0):
    """Anstoss: ein Pfiff, leicht trillernd."""
    proben = []
    n = int(RATE * 0.45)
    phase = 0.0
    for i in range(n):
        p = i / n
        f = 2650.0 + 140.0 * math.sin(i / RATE * 2 * math.pi * 28)
        phase += 2 * math.pi * f / RATE
        proben.append(math.sin(phase) * 0.30 * min(1.0, p * 25) * min(1.0, (1 - p) * 8))
    return proben


@platzhalter_klang("menue")
def _menue(seed=0):
    return _schlag(660, 720, 0.05, 0.22, 3.0)


@platzhalter_klang("menue_ok")
def _menue_ok(seed=0):
    return _mischen(_schlag(430, 640, 0.10, 0.28, 2.6),
                    _schlag(880, 1180, 0.08, 0.14, 3.2))


# Der Demo-Shop (seit 0.34.224): warm und tief - ein helles Klingeln war bei
# den Kapseln schon einmal unerwuenscht.
@platzhalter_klang("laden_kauf")
def _laden_kauf(seed=0):
    """Gekauft: eine Schublade rastet ein, darunter ein kurzer Akkord."""
    return _mischen(_rauschen(0.05, 0.35, 5200, 1800, 5.0, seed + 301),
                    [0.0] * int(RATE * 0.05) + _schlag(262, 262, 0.42, 0.22, 2.6),
                    [0.0] * int(RATE * 0.11) + _schlag(330, 330, 0.42, 0.2, 2.6),
                    [0.0] * int(RATE * 0.17) + _schlag(392, 392, 0.5, 0.2, 2.4))


@platzhalter_klang("laden_gut")
def _laden_gut(seed=0):
    """Guthaben kommt dazu: Muenzen auf Holz."""
    teile = [_schlag(196, 196, 0.6, 0.2, 2.2)]
    for i, ab in enumerate((0.0, 0.07, 0.12, 0.2, 0.26, 0.35)):
        teile.append([0.0] * int(RATE * ab) + _mischen(_schlag(900 + 70 * (i % 3), 860, 0.09, 0.16, 4.0),
                                                       _rauschen(0.03, 0.2, 6000, 2500, 6.0, seed + 310 + i)))
    return _mischen(*teile)


@platzhalter_klang("schuss")
def _schuss(seed=0):
    return _schuss_repetierer(seed)


@platzhalter_klang("molotov")
def _molotov(seed=0):
    """Glas zerbricht, dann faengt etwas Feuer.

    Kein Knall: eine Flasche explodiert nicht. Was man hoert, ist ein
    kurzes helles Splittern und danach ein Auflodern - breites Rauschen,
    das ansteigt statt abzufallen. Genau daran erkennt man im Gefecht,
    dass da kein Sprengsatz kam, sondern ein Ort weggenommen wurde.
    """
    glas = _rauschen(0.09, 0.75, 9000, 5200, 2.2, seed + 1, hp=True)
    lodern = _rauschen(0.55, 0.50, 1400, 3000, 0.6, seed + 2)
    # Das Auflodern faengt leise an und wird lauter - umgekehrt zu allem
    # anderen hier.
    n = len(lodern)
    for i in range(n):
        lodern[i] *= min(1.0, (i / n) * 3.0) * (1.0 - i / n) ** 0.8
    return _mischen(glas, [0.0] * int(RATE * 0.03) + lodern)


@platzhalter_klang("rakete")
def _rakete(seed=0):
    """Der Abschuss: ein Zischen, das anschwillt, kein Knall.

    Eine Rakete wird nicht abgefeuert, sie faehrt los. Darum breites
    Rauschen mit einem Anstieg statt eines Abfalls, ein tiefer Schub
    darunter und ein Nachzischen. Wer das hoert, hat noch eine Sekunde.
    """
    zischen = _rauschen(0.45, 0.85, 900, 4200, 0.5, seed + 1)
    n = len(zischen)
    for i in range(n):
        p = i / n
        zischen[i] *= min(1.0, p * 8.0) * (1.0 - p) ** 0.7
    return _mischen(zischen, _schlag(140, 70, 0.22, 0.70, 2.2))


@platzhalter_klang("erfasst")
def _erfasst(seed=0):
    """Zwei kurze hohe Toene: die Erfassung steht.

    Kurz und unverwechselbar. Er sagt dem Schuetzen, dass er loslassen
    kann - und er ist so gebaut, dass man ihn auch im Gefecht hoert,
    ohne dass er wie ein Treffer klingt.
    """
    return _mischen(_schlag(1560, 1560, 0.05, 0.35, 2.0),
                    [0.0] * int(RATE * 0.07)
                    + _schlag(2080, 2080, 0.06, 0.32, 2.0))


@platzhalter_klang("funk_durch")
def _funk_durch(seed=0):
    """Ein Funkspruch ist durch (seit 0.34.58): das kurze Rauschen beim
    Loslassen der Sprechtaste, dann zwei tiefe Quittungstoene.

    Tiefer und weicher als "erfasst", damit man beide nicht verwechselt -
    der eine sagt "schiess", der andere nur "angekommen"."""
    rauschen = _rauschen(0.07, 0.22, 2600, 1400, 1.2, seed, hp=True)
    pause = [0.0] * int(RATE * 0.09)
    return _mischen(rauschen,
                    pause + _schlag(880, 880, 0.07, 0.3, 1.6),
                    pause + [0.0] * int(RATE * 0.11) + _schlag(660, 660, 0.09, 0.3, 1.6))


@platzhalter_klang("blend")
def _blend(seed=0):
    """Der Knall einer Blendgranate: hart, hell, ohne Tiefe.

    Anders als eine Sprenggranate hat sie **keinen** Koerper. Eine
    Sprengladung drueckt, eine Blendladung knallt - also hohes Rauschen
    mit einem sehr kurzen Anstieg und einem Metallnachhall, und kein
    einziger tiefer Schlag darunter. Genau daran hoert man im Gefecht,
    was gerade geflogen kam, bevor man es sieht.
    """
    return _mischen(
        _rauschen(0.12, 1.0, 14000, 9000, 2.0, seed + 1, hp=True),
        _rauschen(0.30, 0.45, 8000, 4000, 2.6, seed + 2, hp=True),
        _schlag(2400, 1800, 0.08, 0.35, 2.2),
    )


@platzhalter_klang("blend_pfeifen")
def _blend_pfeifen(seed=0):
    """Das Pfeifen danach im Ohr. Lang, schmal, langsam verklingend.

    Ein reiner hoher Ton, der zwei Sekunden braucht. Er ist der Grund,
    warum eine Blendgranate wehtut: das Bild ist nach einer Sekunde
    wieder da, das Pfeifen nicht, und solange es laeuft, hoert man keine
    Schritte.
    """
    n = int(RATE * K.BLENDEN["ton_dauer"])
    out = [0.0] * n
    ph = ph2 = 0.0
    tp = 2 * math.pi
    for i in range(n):
        p = i / n
        # Zwei dicht benachbarte Toene: das schwebt leicht und klingt
        # nach Ohr und nicht nach Signalgeber.
        ph += tp * 3150 / RATE
        ph2 += tp * 3184 / RATE
        huelle = min(1.0, p * 40.0) * (1.0 - p) ** 1.6
        out[i] = (math.sin(ph) * 0.6 + math.sin(ph2) * 0.4) * huelle * 0.5
    return out


@platzhalter_klang("speien")
def _speien(seed=0):
    """Der Spuck des Speiers: ein nasses Ausstossen, kurz und tief.

    Gefiltertes Rauschen mit einem Tiefpass, der aufgeht statt zuzu-
    gehen - das klingt nach etwas, das herauskommt, und nicht nach
    etwas, das anschlaegt. Deutlich dumpfer als jeder Schuss, damit man
    im Getuemmel hoert, dass es kein Mitspieler war.
    """
    return _mischen(
        _rauschen(0.16, 0.42, 380, 1500, 2.6, seed),
        _schlag(180, 90, 0.10, 0.28, 4.0),
    )


@platzhalter_klang("boss_ansage")
def _boss_ansage(seed=0):
    """Ein Boss kuendigt an, was er gleich tut.

    Zwei tiefe Toene, der zweite hoeher - ein Hornsignal, kein Knall.
    Es muss sich von allem unterscheiden, was sonst im Bild passiert,
    denn es ist die einzige Warnung, die es gibt; wer es fuer einen
    Schuss haelt, weicht nicht aus.
    """
    n = int(RATE * 0.55)
    out = [0.0] * n
    ph = ph2 = 0.0
    tp = 2 * math.pi
    for i in range(n):
        p = i / n
        # Der Ton steigt in der zweiten Haelfte - das liest sich als
        # "es kommt", waehrend ein fallender Ton nach "vorbei" klingt.
        f = 110.0 + 46.0 * max(0.0, (p - 0.45) / 0.55)
        ph += tp * f / RATE
        ph2 += tp * (f * 1.5) / RATE
        huelle = min(1.0, p * 26.0) * (1.0 - p) ** 1.1
        out[i] = (math.sin(ph) * 0.62 + math.sin(ph2) * 0.22) * huelle * 0.8
    return out


@platzhalter_klang("dash")
def _dash(seed=0):
    """Der Dash: ein kurzes Luftreissen, hell und trocken.

    Rauschen mit einem Tiefpass, der schnell aufgeht - das klingt nach
    Bewegung und nicht nach Aufprall. Kurz, weil man ihn oft hoert, und
    leiser als jeder Schuss, weil er keine Gefahr ankuendigt.
    """
    return _mischen(
        _rauschen(0.14, 0.34, 900, 4200, 3.4, seed, hp=True),
        _rauschen(0.10, 0.18, 300, 900, 4.0, seed + 1),
    )


@platzhalter_klang("ruf")
def _ruf(seed=0):
    """Ein Gefallener ruft. Zwei kurze Toene, der zweite tiefer.

    Es muss sich von allem anderen unterscheiden, was im Gefecht
    klingt - Schuesse, Explosionen, Gegner. Ein Hornsignal nach unten
    liest sich als "hier!", und es ist leise genug, dass es nicht nervt,
    wenn jemand alle anderthalb Sekunden ruft.
    """
    n = int(RATE * 0.42)
    out = [0.0] * n
    ph = 0.0
    tp = 2 * math.pi
    for i in range(n):
        p = i / n
        f = 740.0 if p < 0.45 else 560.0
        ph += tp * f / RATE
        teil = p / 0.45 if p < 0.45 else (p - 0.5) / 0.5
        huelle = 0.0 if 0.45 <= p < 0.5 else min(1.0, teil * 18.0) * (1.0 - teil) ** 1.4
        out[i] = (math.sin(ph) * 0.7 + math.sin(ph * 2.0) * 0.18) * huelle * 0.55
    return out


@platzhalter_klang("herzschlag")
def _herzschlag(seed=0):
    """Zwei Schlaege, der zweite leiser und dichter dahinter.

    Ein Herz macht "lub-dub", nicht "bum". Der Unterschied klingt nach
    einem Koerper statt nach einer Trommel, und genau darum geht es: es
    soll der eigene Brustkorb sein, den man hoert, nicht ein Effekt.

    Sehr tief angesetzt (58 Hz auf 34 Hz), weil ein Herzschlag mehr
    gefuehlt als gehoert wird. Auf kleinen Lautsprechern bleibt davon
    ein dumpfes Klopfen uebrig - auch richtig.
    """
    erster = _schlag(58, 34, 0.14, 0.95, 2.6)
    luecke = [0.0] * int(RATE * 0.17)
    zweiter = _schlag(52, 30, 0.12, 0.62, 3.0)
    # Ein Hauch Rauschen darunter, damit es Koerper hat und nicht wie
    # ein reiner Sinuston klingt.
    koerper = _rauschen(0.30, 0.10, 220, 90, 3.4, seed + 5)
    return _mischen(erster + luecke + zweiter, koerper)


@platzhalter_klang("reload")
def _nachladen(seed=0):
    """Zwei kurze Mechanik-Klicks mit einem kleinen metallischen Nachklang."""
    klick = _rauschen(0.045, 0.6, 7200, 1800, 7.0, seed + 1, hp=True)
    return _mischen(klick, [0.0] * int(RATE * 0.14) + klick,
                    [0.0] * int(RATE * 0.20)
                    + _schlag(720, 380, 0.12, 0.18, 8.0))


@platzhalter_klang("downed_not_dead")
def _gefallen(seed=0):
    """Ein dumpfer Treffer und kurzer Atemstoss fuer den Fall zu Boden."""
    return _mischen(_schlag(105, 48, 0.18, 0.72, 4.0),
                    _rauschen(0.26, 0.22, 1200, 250, 3.0, seed + 2))


@platzhalter_klang("tod")
def _tod(seed=0):
    """Wer stirbt (seit 0.34.34): ein schwerer, nasser Aufschlag und ein
    letzter, abfallender Atemzug. Tiefer und laenger als "downed_not_dead",
    damit man hoert, dass es diesmal vorbei ist."""
    return _mischen(_schlag(82, 34, 0.30, 0.85, 3.2),
                    _rauschen(0.12, 0.30, 2600, 400, 6.0, seed + 3),
                    [0.0] * int(RATE * 0.08)
                    + _rauschen(0.42, 0.18, 900, 140, 2.2, seed + 7))


@platzhalter_klang("smoke_grenade")
def _rauchgranate(seed=0):
    """Eine kleine Huelse, die aufsetzt und leise zu zischen beginnt."""
    zischen = _rauschen(0.50, 0.30, 420, 1500, 1.8, seed + 1)
    return _mischen(_schlag(440, 190, 0.12, 0.48, 4.8),
                    [0.0] * int(RATE * 0.10) + zischen)


@platzhalter_klang("rundenstart")
def _rundenstart(seed=0):
    """Ein knapper Doppelschlag, der den neuen Gefechtsbeginn markiert."""
    return _mischen(_schlag(220, 110, 0.10, 0.48, 3.0),
                    [0.0] * int(RATE * 0.12)
                    + _schlag(330, 165, 0.12, 0.40, 3.0))


@platzhalter_klang("won_match")
def _sieg(seed=0):
    """Ein kurzer aufsteigender Dreiklang fuer einen gewonnenen Durchgang."""
    return _mischen(_schlag(523, 523, 0.12, 0.32, 2.0),
                    [0.0] * int(RATE * 0.10)
                    + _schlag(659, 659, 0.14, 0.30, 2.0),
                    [0.0] * int(RATE * 0.20)
                    + _schlag(784, 784, 0.20, 0.34, 2.0))


# ══════════════════════════════════════════════════════════════════
# Klaenge fuer das Waffenpaket, die Fahrzeuge und die Ausruestung
# (seit 0.34.72). Gemeldet: "Klaenge kannst du mal alle erzeugen." Jeder
# ist eigens gebaut, damit man im Gefecht hoert, was da kommt - bis es
# Aufnahmen gibt (assets/sfx/<name>/ hat Vorrang).
# ══════════════════════════════════════════════════════════════════

def _still(dur):
    return [0.0] * max(0, int(RATE * dur))


def _summen(f0, f1, dur, vol, decay=1.0, rau=0.35, seed=0):
    """Ein schnarrender Ton (fast ein Rechteck): Motoren, Strom, Saegen."""
    n = max(1, int(RATE * dur))
    zufall = random.Random(seed).random
    out = [0.0] * n
    ph = 0.0
    tp = 2 * math.pi
    for i in range(n):
        p = i / n
        ph += tp * (f0 * (1 - p) + f1 * p) / RATE
        roh = math.sin(ph)
        eckig = 1.0 if roh > 0 else -1.0
        out[i] = ((roh * (1 - rau) + eckig * rau) + (zufall() - 0.5) * 0.2) \
            * (1 - p) ** decay * vol
    return out


def _knistern(dur, vol, dichte=0.02, seed=0):
    """Viele kurze Knackser hintereinander: Strom, Feuer, Funken."""
    n = max(1, int(RATE * dur))
    zufall = random.Random(seed)
    out = [0.0] * n
    i = 0
    while i < n:
        laenge = int(RATE * zufall.uniform(0.002, 0.008))
        staerke = zufall.uniform(0.3, 1.0) * vol * (1 - i / n)
        for j in range(min(laenge, n - i)):
            out[i + j] += (zufall.random() * 2 - 1) * staerke * (1 - j / max(1, laenge))
        i += int(RATE * zufall.uniform(dichte * 0.3, dichte * 1.7))
    return out


def _servo(f0, f1, dur, vol, seed=0):
    """Ein Servo: ein heller, leicht schnarrender Ton, der hoch- oder
    herunterzieht, sanft ein- und ausgeblendet (seit 0.34.163, SCHREITER)."""
    ton = _summen(f0, f1, dur, vol, 0.0, 0.18, seed)
    n = len(ton)
    for i in range(n):
        p = i / n
        ton[i] *= min(1.0, p * 6.0) * min(1.0, (1.0 - p) * 4.0)
    return ton


@platzhalter_klang("mech_schritt")
def _mech_schritt(seed=0):
    """Ein Fuss des SCHREITERS setzt auf (seit 0.34.163, gewuenscht: Sound,
    "der sie erkennbar macht und wodurch man die Struktur quasi fuehlt"). In
    der Reihenfolge, in der ein Bein arbeitet: das Knie-Servo zieht hoch,
    dann der schwere, tiefe Aufschlag samt Erde, das Klirren der Zehenplatte
    im Scharnier, zuletzt zischt die Hydraulik nach, die den Stoss abfaengt.
    Seit 0.34.172 ohne das hohe Surren des Knie-Servos (gemeldet: "solche
    Sounds will ich gar nicht mehr hoeren") - es bleibt eine kurze Pause."""
    vor = 0.07
    return _mischen(
        _still(vor) + _schlag(58, 26, 0.42, 1.0, 2.2),
        _still(vor) + _schlag(120, 60, 0.16, 0.45, 2.6),
        _still(vor) + _rauschen(0.30, 0.55, 1600, 90, 2.0, seed + 292),
        _still(vor + 0.012) + _schlag(1250, 820, 0.05, 0.12, 3.5),
        _still(vor + 0.03) + _schlag(1900, 1500, 0.03, 0.06, 4.0),
        _still(vor + 0.11) + _rauschen(0.22, 0.12, 9000, 4500, 1.4, seed + 293, hp=True),
    )


@platzhalter_klang("schuss_mech_mg")
def _schuss_mech_mg(seed=0):
    """Das Zwillings-MG des SCHREITERS: wie das Bug-MG, etwas heller und mit
    dem Rattern des Arms, an dem es haengt."""
    return _mischen(
        _rauschen(0.07, 0.7, 6200, 700, 2.4, seed + 297),
        _rauschen(0.02, 0.22, 11000, 4200, 2.0, seed + 298, hp=True),
        _schlag(170, 80, 0.10, 0.38, 2.2),
        _still(0.012) + _schlag(980, 700, 0.018, 0.08, 4.0),
    )


@platzhalter_klang("schuss_revolver")
def _schuss_revolver(seed=0):
    """Schwerer als der Repetierer, mit langem Nachhall der Trommel."""
    return _mischen(
        _rauschen(0.30, 1.0, 6000, 400, 2.2, seed + 1),
        _schlag(140, 50, 0.24, 0.85, 2.4),
        _still(0.02) + _rauschen(0.35, 0.22, 2000, 400, 2.0, seed + 2))


@platzhalter_klang("schuss_mp")
def _schuss_mp(seed=0):
    """Kurz, hell, leicht - fuer sehr schnelles Feuer."""
    return _mischen(_rauschen(0.07, 0.75, 9000, 2200, 3.8, seed + 3),
                    _schlag(260, 120, 0.06, 0.4, 4.0))


@platzhalter_klang("schuss_minigun")
def _schuss_minigun(seed=0):
    """Ein Ratschen, dicht genug fuer 16 Schuss in der Sekunde."""
    return _mischen(_rauschen(0.05, 0.7, 7000, 1500, 3.0, seed + 4),
                    _summen(380, 300, 0.05, 0.18, 1.0, 0.5, seed + 5))


@platzhalter_klang("schuss_panzerbuechse")
def _schuss_panzerbuechse(seed=0):
    """Ein schwerer, peitschender Knall mit Muendungsbremse."""
    return _mischen(
        _rauschen(0.7, 1.0, 5000, 160, 1.6, seed + 6),
        _schlag(110, 34, 0.45, 1.0, 2.0),
        _rauschen(0.08, 0.6, 13000, 6000, 1.6, seed + 7, hp=True),
        _still(0.05) + _rauschen(0.9, 0.3, 1200, 160, 1.6, seed + 8))


@platzhalter_klang("schuss_doppelflinte")
def _schuss_doppelflinte(seed=0):
    """Tiefer und breiter als das Schrot."""
    return _mischen(_rauschen(0.42, 1.0, 3600, 260, 2.0, seed + 9),
                    _schlag(100, 36, 0.36, 0.95, 2.4))


@platzhalter_klang("schuss_granatwerfer")
def _schuss_granatwerfer(seed=0):
    """Das dumpfe "Blupp" eines 40-mm-Werfers."""
    return _mischen(_schlag(170, 70, 0.18, 0.95, 2.0),
                    _rauschen(0.12, 0.35, 1800, 300, 2.4, seed + 10))


@platzhalter_klang("schuss_bolzer")
def _schuss_bolzer(seed=0):
    """Druckluft und ein Bolzen, der vorschnellt und zurueckfaehrt."""
    return _mischen(_rauschen(0.08, 0.6, 5000, 2000, 2.0, seed + 11, hp=True),
                    _schlag(320, 140, 0.07, 0.8, 3.0),
                    _still(0.06) + _schlag(500, 300, 0.05, 0.4, 3.0))


@platzhalter_klang("schuss_nagler")
def _schuss_nagler(seed=0):
    """Pneumatisches Klacken."""
    return _mischen(_rauschen(0.04, 0.45, 6000, 2600, 3.0, seed + 12, hp=True),
                    _schlag(900, 600, 0.03, 0.4, 4.0))


@platzhalter_klang("schuss_spule")
def _schuss_spule(seed=0):
    """Ein Strahl ohne Flugzeit: ein Krachen und ein hohes Singen."""
    return _mischen(_rauschen(0.18, 1.0, 12000, 3000, 2.4, seed + 13, hp=True),
                    _schlag(1800, 400, 0.35, 0.6, 1.4),
                    _summen(90, 60, 0.4, 0.4, 2.0, 0.3, seed + 14))


@platzhalter_klang("spule_laden")
def _spule_laden(seed=0):
    """Das Summen beim Aufladen - das Ziel soll es hoeren."""
    return _summen(180, 720, 0.6, 0.3, 0.2, 0.25, seed + 15)


@platzhalter_klang("schuss_kettenblitz")
def _schuss_kettenblitz(seed=0):
    """Elektrisches Knistern, das springt."""
    return _mischen(_knistern(0.35, 0.9, 0.012, seed + 16),
                    _summen(120, 80, 0.3, 0.3, 1.6, 0.6, seed + 17))


@platzhalter_klang("schuss_spiegellaser")
def _schuss_spiegellaser(seed=0):
    """Ein kurzes, fallendes Zischen."""
    return _mischen(_schlag(2600, 700, 0.14, 0.6, 1.6),
                    _rauschen(0.06, 0.3, 12000, 8000, 2.0, seed + 18, hp=True))


@platzhalter_klang("schuss_kugelblitz")
def _schuss_kugelblitz(seed=0):
    """Ein tiefes Wummern, als loese sich etwas Schweres."""
    return _mischen(_summen(70, 110, 0.5, 0.6, 1.2, 0.3, seed + 19),
                    _knistern(0.4, 0.4, 0.03, seed + 20))


@platzhalter_klang("plasma")
def _plasma(seed=0):
    """Der Kugelblitz platzt: Knall, Knistern, ein Nachsingen."""
    return _mischen(_rauschen(0.5, 0.9, 7000, 600, 1.8, seed + 21),
                    _knistern(0.8, 0.8, 0.015, seed + 22),
                    _schlag(600, 120, 0.6, 0.5, 1.4))


@platzhalter_klang("flammenwerfer")
def _flammenwerfer(seed=0):
    """Ein Fauchen: tiefes Rauschen mit Knistern darin."""
    return _mischen(_rauschen(0.45, 0.7, 900, 1600, 0.6, seed + 23),
                    _knistern(0.45, 0.35, 0.03, seed + 24))


@platzhalter_klang("kettensaege")
def _kettensaege(seed=0):
    """Ein Zweitakter unter Last."""
    return _mischen(_summen(110, 130, 0.35, 0.6, 0.2, 0.7, seed + 25),
                    _rauschen(0.35, 0.25, 4000, 3000, 0.4, seed + 26, hp=True))


@platzhalter_klang("hammer_boden")
def _hammer_boden(seed=0):
    """Der Bodenschlag: sehr tief, mit Steinknirschen."""
    return _mischen(_schlag(80, 30, 0.5, 1.0, 1.8),
                    _rauschen(0.5, 0.6, 2400, 200, 1.6, seed + 27),
                    _knistern(0.3, 0.3, 0.02, seed + 28))


@platzhalter_klang("schock")
def _schock(seed=0):
    """Der Schockstab: ein harter Funke."""
    return _mischen(_knistern(0.16, 1.0, 0.006, seed + 29),
                    _summen(300, 260, 0.16, 0.4, 1.0, 0.8, seed + 30))


@platzhalter_klang("schlag_faust")
def _schlag_faust(seed=0):
    """Schlagring: ein kurzer, dumpfer Treffer."""
    return _mischen(_schlag(220, 90, 0.07, 0.8, 3.0),
                    _rauschen(0.05, 0.4, 2400, 900, 3.0, seed + 31))


@platzhalter_klang("knaller")
def _knaller(seed=0):
    """Der Knaller (Waffenpaket: "komplett neue Sounds"): ein Boeller -
    heller und duenner als jeder Schuss, mit Papierrascheln."""
    return _mischen(_rauschen(0.09, 1.0, 11000, 3000, 3.0, seed + 32, hp=True),
                    _schlag(700, 300, 0.05, 0.5, 4.0),
                    _still(0.02) + _knistern(0.12, 0.25, 0.01, seed + 33))


@platzhalter_klang("emp")
def _emp(seed=0):
    """Die EMP-Entladung: ein Absacken mit Knistern."""
    return _mischen(_summen(900, 40, 0.7, 0.6, 1.2, 0.5, seed + 34),
                    _knistern(0.6, 0.6, 0.01, seed + 35))


@platzhalter_klang("piepen")
def _piepen(seed=0):
    """Das Piepen der Haftladung und der EMP-Granate, kurz und hoch."""
    return _schlag(2400, 2400, 0.06, 0.45, 0.6)


@platzhalter_klang("klebt")
def _klebt(seed=0):
    """Die Haftladung klebt: ein satter Schmatz auf Blech."""
    return _mischen(_schlag(260, 140, 0.08, 0.6, 3.0),
                    _rauschen(0.06, 0.3, 1800, 600, 3.0, seed + 36))


@platzhalter_klang("gas")
def _gas(seed=0):
    """Die Gasdose zischt."""
    return _rauschen(1.2, 0.45, 6000, 4000, 0.8, seed + 37, hp=True)


@platzhalter_klang("schneeball")
def _schneeball(seed=0):
    return _rauschen(0.12, 0.5, 2000, 600, 2.5, seed + 38)


@platzhalter_klang("wurf_leise")
def _wurf_leise(seed=0):
    """Das Wurfmesser: ein leises Sirren, kaum zu hoeren."""
    return _rauschen(0.18, 0.18, 3000, 7000, 1.8, seed + 39, hp=True)


@platzhalter_klang("nagel_wand")
def _nagel_wand(seed=0):
    return _schlag(1600, 1100, 0.04, 0.3, 4.0)


@platzhalter_klang("falle_klick")
def _falle_klick(seed=0):
    """Wer den Ausloeser spuert: ein Klicken - jetzt springen."""
    return _mischen(_schlag(1800, 1500, 0.03, 0.6, 4.0),
                    _still(0.05) + _schlag(1200, 1000, 0.03, 0.4, 4.0))


@platzhalter_klang("drohne")
def _drohne(seed=0):
    """Vier Rotoren (seit 0.34.87, gemeldet: "der durchgehende Sound der
    Drohne soll durch einen tatsaechlichen Rotor-Sound ersetzt werden").

    Jeder Rotor ein Brummen mit Obertoenen, leicht gegeneinander verstimmt
    (daraus das typische Schweben), dazu Luftrauschen, das im Takt der
    Blaetter zerhackt wird. Gleich laut von Anfang bis Ende und mit weichen
    Raendern: der Klang kommt alle 0,5 s neu (ausruestung.Drohne) und ist
    etwas laenger, so gehen die Wiederholungen ohne Pumpen ineinander."""
    dur = 0.56
    n = int(RATE * dur)
    zufall = random.Random(seed + 40).random
    rotoren = (212.0, 219.0, 226.0, 234.0)
    blatt = 74.0                     # Blattdurchgaenge je Sekunde: das "Wupp"
    phasen = [zufall() * 6.283 for _ in rotoren]
    rand = int(RATE * 0.03)
    tp = 2 * math.pi
    sin = math.sin
    out = [0.0] * n
    y = 0.0
    for i in range(n):
        t = i / RATE
        ton = 0.0
        for j, f in enumerate(rotoren):
            ph = phasen[j] + tp * f * t
            # Obertoene wie eine Saegezahnwelle, oben abgeschnitten.
            ton += sin(ph) + 0.5 * sin(2 * ph) + 0.33 * sin(3 * ph) + 0.2 * sin(4 * ph)
        ton /= len(rotoren) * 2.0
        y += 0.18 * (-1.0 + 2.0 * zufall() - y)          # Rauschen, tiefpassgefiltert
        hack = 0.55 + 0.45 * sin(tp * blatt * t)
        s = ton * 0.55 + y * 1.4 * hack
        huelle = 1.0
        if i < rand:
            huelle = i / rand
        elif i > n - rand:
            huelle = (n - i) / rand
        out[i] = s * huelle * 0.42
    return out


@platzhalter_klang("jet")
def _jet(seed=0):
    """Das Flugzeug des Napalm-Angriffs (seit 0.34.101): man sieht es nicht,
    man hoert es. Ein tiefes Triebwerksdroehnen, das anschwillt, im Vorbei-
    flug am lautesten ist und abklingt; darueber ein Pfeifen, das beim
    Vorbeiflug faellt (wie der Doppler-Effekt)."""
    dur = 4.6
    n = int(RATE * dur)
    zufall = random.Random(seed + 60).random
    tp = 2 * math.pi
    sin = math.sin
    out = [0.0] * n
    y1 = y2 = 0.0
    ph = 0.0
    spitze = 0.42                   # so weit (Anteil) liegt der Vorbeiflug
    for i in range(n):
        p = i / n
        # Huelle: langsam an, nach der Spitze schneller weg.
        if p < spitze:
            huelle = (p / spitze) ** 2.2
        else:
            huelle = (1.0 - (p - spitze) / (1.0 - spitze)) ** 1.6
        r = -1.0 + 2.0 * zufall()
        y1 += 0.035 * (r - y1)              # tiefes Droehnen
        y2 += 0.22 * (r - y2)               # helleres Fauchen
        pfeif = 2300.0 - 900.0 * max(0.0, min(1.0, (p - spitze + 0.08) / 0.16))
        ph += tp * pfeif / RATE
        s = y1 * 2.6 + y2 * 0.35 + sin(ph) * 0.05 * huelle
        out[i] = s * huelle * 0.55
    return out


@platzhalter_klang("napalm")
def _napalm(seed=0):
    """Ein Napalmkanister schlaegt ein: ein dumpfer Wumms, dann das Fauchen
    der Flammen, die sich ausbreiten."""
    return _mischen(_schlag(90, 40, 0.5, 0.6, 2.0),
                    _rauschen(0.9, 0.45, 1800, 500, 1.6, seed + 61),
                    _still(0.08) + _knistern(0.7, 0.3, 0.03, seed + 62))


@platzhalter_klang("horchposten")
def _horchposten(seed=0):
    """Ein Sonar-Ping."""
    return _schlag(1300, 1250, 0.4, 0.35, 2.4)


@platzhalter_klang("emp_aus")
def _emp_aus(seed=0):
    """Ein Fahrzeug faellt aus: der Motor stirbt ab."""
    return _summen(110, 30, 0.6, 0.5, 1.4, 0.6, seed + 41)


@platzhalter_klang("reifen_platt")
def _reifen_platt(seed=0):
    """Ein Reifen platzt auf den Kraehenfuessen."""
    return _mischen(_rauschen(0.08, 0.8, 7000, 2000, 2.6, seed + 42),
                    _still(0.03) + _rauschen(0.5, 0.3, 3000, 1200, 1.2, seed + 43, hp=True))


@platzhalter_klang("schild")
def _schild(seed=0):
    """Eine Kugel prallt am Schild ab."""
    return _mischen(_schlag(2000, 1300, 0.1, 0.4, 3.0),
                    _rauschen(0.05, 0.3, 9000, 5000, 3.0, seed + 44, hp=True))


@platzhalter_klang("schild_durch")
def _schild_durch(seed=0):
    """Eine Kugel schlaegt durch das Schild (seit 0.34.86): heller Schlag
    wie beim Abprallen, dazu ein tiefes Reissen von Blech."""
    return _mischen(_schlag(1700, 600, 0.14, 0.42, 2.2),
                    _schlag(240, 120, 0.22, 0.38, 3.5),
                    _rauschen(0.12, 0.34, 5000, 900, 2.6, seed + 71))


@platzhalter_klang("lost_match")
def _niederlage(seed=0):
    """Ein kurzer fallender Zweiklang fuer eine verlorene Runde."""
    return _mischen(_schlag(330, 330, 0.18, 0.35, 2.5),
                    [0.0] * int(RATE * 0.16)
                    + _schlag(220, 220, 0.24, 0.32, 2.5))


# ══════════════════════════════════════════════════════════════════
# Dumpf machen
# ══════════════════════════════════════════════════════════════════

def dumpf_machen(sound, grenze: float = 620.0, gain: float = 0.72):
    """Eine dumpfe Fassung eines Klangs. Echt gefiltert, nicht leiser.

    "Dumpf" ist keine Lautstaerke, sondern ein Frequenzgang: die Hoehen
    fehlen, der Rest bleibt. Nur leiser zu drehen klingt nach leiser, und
    das ist etwas anderes als "die Welt ist weit weg" - genau dieser
    Unterschied ist der ganze Effekt bei wenig Leben.

    Gerechnet wird mit einem Tiefpass erster Ordnung ueber die rohen
    Proben, so wie `_rauschen` es beim Bauen schon tut. Das kostet einen
    Python-Durchlauf je Klang; darum wird jede Fassung genau einmal
    gebaut und dann behalten. Ein Klang von einer Zehntelsekunde sind
    keine zehntausend Proben - das faellt einmal an und nie wieder.

    Ohne numpy, wie alles hier. `array` reicht.
    """
    try:
        roh = sound.get_raw()
    except (pygame.error, AttributeError):
        return sound
    proben = array.array("h")
    try:
        proben.frombytes(roh)
    except ValueError:
        return sound
    init = pygame.mixer.get_init()
    kanaele = init[2] if init else 1
    rate = init[0] if init else RATE
    k = 1.0 - math.exp(-2.0 * math.pi * grenze / rate)
    # Je Kanal ein eigener Durchlauf, mit Schrittweite statt Modulo: die
    # beiden Kanaele duerfen sich nicht mischen, und ein `i % kanaele` in
    # der innersten Schleife kostet bei vierzigtausend Proben spuerbar.
    n = len(proben)
    for c in range(kanaele):
        y = 0.0
        for i in range(c, n, kanaele):
            y += k * (proben[i] - y)
            v = int(y * gain)
            proben[i] = -32768 if v < -32768 else (32767 if v > 32767 else v)
    try:
        return pygame.mixer.Sound(buffer=proben.tobytes())
    except pygame.error:
        return sound


# ══════════════════════════════════════════════════════════════════
# Registratur
# ══════════════════════════════════════════════════════════════════

# Je Asset-Ordner die eine Werkstatt, die das Spiel mit Fenster benutzt
# (Klaenge.geteilt). Das Hauptmenue startet fuer jedes Spiel ein neues App;
# ohne das hier baute jeder Spielstart alle Klaenge von vorn.
_GETEILT: dict = {}


def im_hintergrund_bauen() -> None:
    """Fuer das Hauptmenue: die Klaenge des Spiels schon bauen lassen,
    waehrend man im Menue steht (seit 0.34.58). Dieselbe Werkstatt
    bekommt dann das Spiel."""
    from .pfade import spielordner
    p = spielordner() / K.ASSETS["ordner"]
    Klaenge.geteilt(p if p.is_dir() else None).vorbauen()


def alle_anhalten() -> None:
    """Vor pygame.quit: jede geteilte Werkstatt anhalten."""
    for k in list(_GETEILT.values()):
        k.werkstatt_anhalten()


def _effekt_kanaele() -> range:
    """Die Kanaele fuer Klaenge: alle nach denen der Spielmusik (musik.py,
    seit 0.34.230 auch die der eigenen Stuecke)."""
    from .musik import RESERVIERT
    return range(RESERVIERT, pygame.mixer.get_num_channels())


class Klaenge:
    FASSUNGEN = K.ASSETS["platzhalter_fassungen"]

    def __init__(self, ordner: Path | None = None) -> None:
        self.ordner = (ordner / K.ASSETS["sfx"]) if ordner is not None else None
        self.ok = False
        self.aus_datei: set[str] = set()
        self.fehler: list[str] = []
        self._cache: dict[str, list] = {}
        self._dumpf_cache: dict[str, list] = {}
        self._dumpf_offen: list[str] = []
        self.rnd = random.Random()
        self.gesamt = K.AUDIO["gesamt"]
        self.effekte = 1.0
        # Wie dumpf die Welt gerade klingt, 0 bis 1. Gesetzt von der
        # Spielszene aus `Befinden.dumpf`; hier wird nur danach gehandelt.
        self.daempfung = 0.0
        # Um wie viele Sekunden ein Klang, der jetzt kommt, spaeter
        # erklingen soll (seit 0.34.58). Die Spielschleife setzt das vor
        # jedem Rechenschritt eines Bildes (App.laufen): die Schritte laufen
        # im Block, und ohne Versatz klangen alle Schuesse eines Bildes im
        # selben Augenblick - bei niedriger Bildrate ein Knall je Bild.
        self.versatz = 0.0
        # Die Werkstatt (seit 0.34.58): ein Faden baut alle Klaenge vorab,
        # statt dass der erste Schuss einer Waffe das Spiel anhaelt. `_baut`
        # haelt je Name, was gerade gebaut wird - wer denselben Namen
        # braucht, wartet darauf, statt ihn ein zweites Mal zu bauen.
        self._schloss = threading.Lock()
        self._baut: dict[str, threading.Event] = {}
        self._reihe = 0               # wie viele Klaenge schon liefen ...
        self._belegt: dict[int, int] = {}      # ... und welcher zuletzt auf welchem Kanal
        self._faden: threading.Thread | None = None
        self._halt = False
        try:
            pygame.mixer.init(frequency=RATE, size=-16, channels=2, buffer=K.AUDIO["puffer"])
            self.ok = pygame.mixer.get_init() is not None
        except pygame.error:
            self.ok = False
        self._format = pygame.mixer.get_init() if self.ok else None
        if self.ok:
            try:
                pygame.mixer.set_num_channels(K.AUDIO["kanaele"])
            except pygame.error:
                pass

    @classmethod
    def geteilt(cls, ordner: Path | None = None) -> "Klaenge":
        """Die Werkstatt fuer diesen Asset-Ordner - einmal je Programmlauf,
        solange der Mischer im selben Format laeuft. Was sie schon gebaut
        hat, bleibt fuer das naechste Spiel."""
        schluessel = str(ordner)
        k = _GETEILT.get(schluessel)
        if k is None or not k.ok or pygame.mixer.get_init() != k._format:
            k = _GETEILT[schluessel] = cls(ordner)
        else:
            try:
                pygame.mixer.set_num_channels(K.AUDIO["kanaele"])
            except pygame.error:
                pass
            k.versatz = 0.0
            k.daempfung = 0.0
        return k

    # ---- Suchen und Bauen -------------------------------------------
    def _dateien(self, name: str) -> list[pygame.mixer.Sound]:
        """Alle passenden Dateien: name.wav, name_1.wav, name_2.ogg, ..."""
        if self.ordner is None or not self.ordner.is_dir():
            return []
        dateiname = _KLANG_DATEIEN.get(name)
        if dateiname:
            pfad = self.ordner / "CODEX" / dateiname
            if pfad.is_file():
                try:
                    self.aus_datei.add(name)
                    sound = pygame.mixer.Sound(str(pfad))
                    zuschnitt = _ZUSCHNITTE.get(dateiname)
                    if zuschnitt:
                        sound = _ausschnitt(sound, *zuschnitt)
                    return [sound]
                except pygame.error as grund:
                    self.fehler.append("%s: %s" % (pfad.name, grund))
        gefunden = []
        # Aufnahmen liegen kuenftig je Klang in einem eigenen Ordner. Der
        # Dateiname ist dabei frei; sortiert bleibt die Auswahl reproduzierbar.
        ordnernamen = [K.KLANG_ORDNER.get(name, name)]
        if name not in ordnernamen:
            ordnernamen.append(name)
        wurzel = name.split("_")[0]
        if wurzel not in ordnernamen:
            ordnernamen.append(wurzel)
        klang_ordner = [self.ordner / n for n in ordnernamen]
        for quelle_ordner in klang_ordner:
            if not quelle_ordner.is_dir():
                continue
            for pfad in sorted(quelle_ordner.iterdir()):
                if pfad.is_file() and pfad.suffix.lower() in ENDUNGEN:
                    try:
                        quelle = pygame.mixer.Sound(str(pfad))
                        segmente = _SCHUSS_SEGMENTE.get(pfad.name)
                        if segmente:
                            gefunden.extend(_ausschnitt(quelle, start, ende)
                                            for start, ende in segmente)
                        elif pfad.name in _ZUSCHNITTE:
                            gefunden.append(_ausschnitt(
                                quelle, *_ZUSCHNITTE[pfad.name]))
                        else:
                            gefunden.append(quelle)
                        self.aus_datei.add(name)
                    except pygame.error as grund:
                        self.fehler.append("%s: %s" % (pfad.name, grund))
            if gefunden:
                return gefunden
        nummern = range(1, K.ASSETS["fassungen"] + 1)
        for kandidat in [name] + ["%s_%d" % (name, i) for i in nummern]:
            for endung in ENDUNGEN:
                pfad = self.ordner / (kandidat + endung)
                if pfad.is_file():
                    try:
                        gefunden.append(pygame.mixer.Sound(str(pfad)))
                        self.aus_datei.add(name)
                    except pygame.error as grund:
                        self.fehler.append("%s: %s" % (pfad.name, grund))
        return gefunden

    def _bauen(self, name: str) -> list:
        # 1. Dateien unter genau diesem Namen
        fassungen = self._dateien(name)
        if fassungen:
            return fassungen
        # 2. Dateien unter dem allgemeinen Namen vor dem Unterstrich
        wurzel = name.split("_")[0]
        if wurzel != name:
            fassungen = self._dateien(wurzel)
            if fassungen:
                return fassungen
        # 3. Platzhalter aus dem Code
        erzeuger = _PLATZHALTER.get(name) or _PLATZHALTER.get(wurzel)
        if erzeuger is None:
            return []
        fassungen = []
        for i in range(self.FASSUNGEN):
            s = _zu_sound(erzeuger(i * 37))
            if s is not None:
                fassungen.append(s)
        return fassungen

    def klang(self, name: str) -> list:
        if not self.ok:
            return []
        hit = self._cache.get(name)
        if hit is not None:
            return hit
        with self._schloss:
            hit = self._cache.get(name)
            if hit is not None:
                return hit
            fertig = self._baut.get(name)
            selbst = fertig is None
            if selbst:
                fertig = self._baut[name] = threading.Event()
        if not selbst:
            # Die Werkstatt baut ihn gerade: auf genau diesen warten.
            fertig.wait()
            return self._cache.get(name) or []
        try:
            hit = self._bauen(name)
            self._cache[name] = hit
        finally:
            # Auch wenn das Bauen scheitert: wer wartet, wartet nicht ewig,
            # und der naechste Versuch baut neu.
            with self._schloss:
                self._baut.pop(name, None)
            fertig.set()
        return hit

    # ---- Werkstatt ---------------------------------------------------
    def vorbauen(self, namen=None) -> None:
        """Alle Klaenge im Hintergrund bauen, dann ihre dumpfen Fassungen.

        Einen Klang anzulegen kostet gemessen 50 bis 380 ms - die Platzhalter
        werden in Python Probe fuer Probe gerechnet, die Aufnahmen
        entpackt und zugeschnitten. Bis 0.34.57 geschah das beim ersten
        Abspielen, mitten im Gefecht: der erste Schuss jeder Waffe hielt
        das Spiel an. Alles zusammen sind rund 2,3 s und 1,4 s fuer die
        dumpfen Fassungen; im Faden faellt das ins Hauptmenue. Die Schuesse
        zuerst - die braucht ein Gefecht am fruehesten."""
        if not self.ok or self._faden is not None:
            return
        if namen is None:
            namen = sorted(K.KLANG_NAMEN, key=lambda n: (
                not (n.startswith("schuss") or n.startswith("lmg")), n))
        namen = list(namen)

        def arbeiten() -> None:
            # Die Klaenge werden Probe fuer Probe in Python gerechnet und
            # halten dabei die GIL. pygame braucht sie im Tonfaden, sobald ein
            # Klang zu Ende ist; wartete der zu lange, lief der Puffer leer und
            # beim ersten Start klang alles wie ein lauter Pulston, bis die
            # Werkstatt fertig war (gemeldet 0.34.135). Darum, solange sie baut,
            # oefter abgeben.
            alt = sys.getswitchinterval()
            sys.setswitchinterval(min(alt, K.AUDIO["werkstatt_wechsel"]))
            try:
                self._alle_bauen(namen)
            finally:
                sys.setswitchinterval(alt)

        self._faden = threading.Thread(target=arbeiten, name="klangwerkstatt",
                                       daemon=True)
        self._faden.start()

    def _alle_bauen(self, namen) -> None:
        """Der Lauf der Werkstatt: erst alle Klaenge, dann die dumpfen."""
        try:
            for name in namen:
                if self._halt:
                    return
                self.klang(name)
                time.sleep(0.001)        # dem Spiel Luft lassen
            for name in namen:
                if self._halt:
                    return
                if name in K.NIE_DUMPF or name in self._dumpf_cache:
                    continue
                fassungen = self.klang(name)
                self._dumpf_cache[name] = ([dumpf_machen(fassungen[0])]
                                           if fassungen else [])
                time.sleep(0.001)
        except Exception:                 # noqa: BLE001
            # Der Mischer ist schon zu, oder eine Datei ist kaputt: dann
            # hoert die Werkstatt auf, und das Spiel baut selbst, wenn es
            # den Klang braucht - mit demselben Fehler wie bisher.
            return

    def werkstatt_warten(self, hoechstens: float | None = None) -> bool:
        """Bis die Werkstatt fertig ist (Tests). True, wenn sie fertig ist."""
        if self._faden is None:
            return True
        self._faden.join(hoechstens)
        return not self._faden.is_alive()

    def werkstatt_anhalten(self) -> None:
        """Vor pygame.quit: die Werkstatt nach ihrem Klang aufhoeren lassen."""
        self._halt = True
        if self._faden is not None:
            self._faden.join(1.0)

    def dumpf(self, name: str) -> list | None:
        """Dieselben Fassungen, nur gefiltert - **wenn sie schon da sind**.

        Gebaut wird nicht hier. Ein Filterlauf kostet gemessen etwa 23
        Millisekunden je Klang, und die mitten im Gefecht zu nehmen waeren
        drei ausgelassene Bilder an genau der Stelle, an der es eng wird.
        Statt dessen wird vorgemerkt und `dumpf_nachziehen` baut je Aufruf
        einen Namen - bis dahin klingt der Klang eben nur leiser.
        """
        hit = self._dumpf_cache.get(name)
        if hit is None and name not in self._dumpf_offen:
            self._dumpf_offen.append(name)
        return hit

    def dumpf_nachziehen(self) -> bool:
        """Einen vorgemerkten Klang filtern. True, wenn etwas getan wurde."""
        while self._dumpf_offen:
            name = self._dumpf_offen.pop(0)
            if name in self._dumpf_cache:
                continue
            # Nur **eine** dumpfe Fassung je Name, auch wenn es drei
            # klare gibt. Abwechslung hoert man an einem Klang, dem die
            # Hoehen fehlen, ohnehin kaum - und das Filtern kostet je
            # Fassung gemessen gut zwanzig Millisekunden. Drei davon in
            # einem Bild waeren ein sichtbarer Haenger.
            fassungen = self.klang(name)
            self._dumpf_cache[name] = ([dumpf_machen(fassungen[0])]
                                       if fassungen else [])
            return True
        return False

    def dumpf_vorbereiten(self) -> None:
        """Alles vormerken, was in dieser Runde schon zu hoeren war.

        Bewusst nur das und nicht die ganze Namensliste: einen Klang
        anzulegen, den es noch gar nicht gibt, kostet ein Vielfaches des
        Filterns - gemessen 521 Millisekunden fuer alle gegen 55 fuer das
        Filtern aller. Was noch nie gespielt wurde, wird auch gleich
        nicht gebraucht; und wenn doch, holt `dumpf` es sich nach.

        Aufgerufen, sobald es einem zum ersten Mal schlecht geht. Gebaut
        wird trotzdem einer nach dem anderen.
        """
        for name in self._cache:
            if name not in K.NIE_DUMPF and name not in self._dumpf_cache:
                if name not in self._dumpf_offen:
                    self._dumpf_offen.append(name)

    # ---- Abspielen ---------------------------------------------------
    def lautstaerke_setzen(self, gesamt: float, effekte: float) -> None:
        self.gesamt = max(0.0, min(1.0, gesamt))
        self.effekte = max(0.0, min(1.0, effekte))

    def daempfung_setzen(self, wert: float) -> None:
        vorher = self.daempfung
        self.daempfung = max(0.0, min(1.0, wert))
        if self.daempfung > 0.0 and vorher <= 0.0:
            self.dumpf_vorbereiten()

    def spielen(self, name: str, lautstaerke: float = 1.0) -> None:
        """Einen Klang abspielen - klar, dumpf, oder zwischen beidem.

        Der Uebergang ist ein echtes Ueberblenden und kein Umschalten:
        bei halber Daempfung laufen beide Fassungen zugleich, jede mit
        ihrem Anteil. Ein hartes Umschalten mitten im Gefecht hoert man
        als Knacks, und ein Knacks an der Stelle, an der es einem
        schlecht geht, ist genau das Gegenteil von dem, was der Effekt
        soll.
        """
        fassungen = self.klang(name)
        if not fassungen:
            return
        laut = max(0.0, min(1.0, lautstaerke * self.gesamt * self.effekte))
        if laut <= 0.0:
            return
        i = self.rnd.randrange(len(fassungen))
        d = 0.0 if name in K.NIE_DUMPF else self.daempfung
        if d < 0.995:
            self._abspielen(fassungen[i], laut * (1.0 - d))
        if d > 0.005:
            gefiltert = self.dumpf(name)
            if gefiltert is None:
                # Noch nicht gefiltert: dann eben nur leiser. Das ist
                # schlechter, aber es ist da, und es ist nie ein Loch.
                if d >= 0.995:
                    self._abspielen(fassungen[i], laut * 0.45)
            elif gefiltert:
                self._abspielen(gefiltert[i % len(gefiltert)], laut * d)

    def _abspielen(self, s, laut: float):
        """Einen Klang auf einem eigenen Kanal abspielen, um `versatz` spaeter.

        Die Lautstaerke gehoert dem Kanal, nicht dem Klang (seit 0.34.58):
        `Sound.set_volume` gilt fuer jede laufende Kopie, und ein ferner
        Schuss drehte den nahen, der noch nachhallte, mit leiser. Ist kein
        Kanal frei, nimmt er den, der am laengsten spielt - dessen Nachhall
        ist am leisesten -, statt den neuen Klang zu verschlucken.
        Gibt den Kanal zurueck, oder None."""
        try:
            if self.versatz >= K.AUDIO["versatz_ab"]:
                s = self._verzoegert(s, self.versatz)
            kanal = self._kanal_waehlen()
            if kanal is None:
                return None
            kanal.set_volume(laut)
            kanal.play(s)
            return kanal
        except pygame.error:
            return None

    def _kanal_waehlen(self):
        """Ein freier Kanal, sonst der, der am laengsten spielt - aber nie
        einer der Spielmusik (seit 0.34.223). `find_channel(True)` raeumt auch
        reservierte, und die Musik spielt immer am laengsten: im vollen
        Gefecht ging sie als Erstes verloren."""
        frei = _effekt_kanaele()
        if not frei:
            return pygame.mixer.find_channel(True)
        nr = next((i for i in frei if not pygame.mixer.Channel(i).get_busy()), None)
        if nr is None:
            nr = min(frei, key=lambda i: self._belegt.get(i, 0))
        self._reihe += 1
        self._belegt[nr] = self._reihe
        return pygame.mixer.Channel(nr)

    def _verzoegert(self, s, sekunden: float):
        """Derselbe Klang mit so viel Stille davor, wie er warten soll.

        Kein Faden und keine Uhr: der Mischer spielt die Stille einfach mit
        ab, auf die Probe genau - auch wenn das Spiel selbst gerade haengt.
        Kostet je Klang eine Kopie seiner Rohdaten (ein Schuss rund 20 bis
        100 KB, weit unter einer Millisekunde)."""
        init = pygame.mixer.get_init()
        if not init or init[1] >= 0:
            return s                           # Stille ist nur bei Vorzeichen 0
        rate, form, kanaele = init
        rahmen = kanaele * (abs(form) // 8)
        stille = bytes(int(min(sekunden, K.AUDIO["versatz_max"]) * rate) * rahmen)
        return pygame.mixer.Sound(buffer=stille + s.get_raw())

    def ton_spielen(self, ton, lautstaerke: float = 1.0) -> None:
        """Einen fertigen Ton abspielen, der nicht aus der Tabelle kommt.

        Fuer die Spielerkosmetik: der Ton eines Mitspielers hat keinen
        Namen hier und keine dumpfe Fassung. Er bekommt dieselbe
        Lautstaerke wie alles andere, und wenn die Welt gerade dumpf
        klingt, ist er eben leiser.
        """
        if not self.ok or ton is None:
            return
        laut = max(0.0, min(1.0, lautstaerke * self.gesamt * self.effekte))
        laut *= 1.0 - 0.55 * self.daempfung
        if laut <= 0.0:
            return
        self._abspielen(ton, laut)

    def stille(self) -> None:
        """Alle Klaenge aus. Die Spielmusik laeuft weiter (seit 0.34.223):
        sie gehoert auch dem Hauptmenue, und nach EINSTELLUNGEN finge sie
        sonst jedes Mal von vorn an."""
        if self.ok:
            try:
                for i in _effekt_kanaele():
                    pygame.mixer.Channel(i).stop()
            except pygame.error:
                pass


# ══════════════════════════════════════════════════════════════════
# Die Toene des Hauptmenues
# ══════════════════════════════════════════════════════════════════

class MenueTon:
    """Die kurzen Toene des Hauptmenues (Auswahl, Bestaetigen, Zurueck ...).

    Bis 0.34.150 eine eigene Klasse in rustfront_menu.py mit eigenem
    Mischer-Aufruf und eigenen Konstanten fuer Rate und Puffer. Seit
    0.34.151 hier: derselbe Mischer wie im Spiel (RATE, K.AUDIO puffer -
    wer ihn zuerst oeffnet, legt ihn fest), dieselbe Lautstaerke (GESAMT
    und EFFEKTE aus den Einstellungen des Spiels). Die Toene selbst sind
    unveraendert.
    """

    def __init__(self, opt) -> None:
        self.opt = opt
        self.ok = False
        self.sounds: dict = {}
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(frequency=RATE, size=-16, channels=2, buffer=K.AUDIO["puffer"])
            self.ok = pygame.mixer.get_init() is not None
        except pygame.error:
            self.ok = False
        if not self.ok:
            return
        try:
            self.sounds["move"] = self._ton(660, 45, 0.22, "square", sweep=0.25)
            self.sounds["enter"] = self._akkord([(330, 55), (495, 90)], 0.28)
            self.sounds["back"] = self._ton(220, 90, 0.24, "square", sweep=-0.4)
            self.sounds["deny"] = self._ton(110, 130, 0.26, "saw", sweep=-0.15)
            self.sounds["tick"] = self._ton(880, 25, 0.14, "square")
            self.sounds["boot"] = self._ton(140, 220, 0.20, "saw", sweep=1.6)
        except Exception:               # noqa: BLE001  ohne Ton geht das Menue trotzdem
            self.ok = False
            return
        self.lautstaerke_setzen()

    @staticmethod
    def _welle(art, phase):
        if art == "square":
            return 1.0 if phase < 0.5 else -1.0
        if art == "saw":
            return 2.0 * phase - 1.0
        if art == "noise":
            return random.uniform(-1.0, 1.0)
        return math.sin(2.0 * math.pi * phase)

    def _ton(self, freq, ms, vol, art="square", sweep=0.0):
        n = max(1, int(RATE * ms / 1000.0))
        buf = array.array("h")
        phase = 0.0
        attack = max(1, int(RATE * 0.003))
        for i in range(n):
            f = freq * (1.0 + sweep * (i / n))
            phase = (phase + f / RATE) % 1.0
            env = (1.0 - i / n) ** 1.5
            env *= min(1.0, i / attack)
            s = int(max(-1.0, min(1.0, self._welle(art, phase) * env * vol)) * 32000)
            buf.append(s)
            buf.append(s)
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def _akkord(self, teile, vol):
        gesamt = sum(p[1] for p in teile)
        n = max(1, int(RATE * gesamt / 1000.0))
        buf = array.array("h")
        idx, acc, phase = 0, 0, 0.0
        for i in range(n):
            while idx < len(teile) - 1 and i > acc + RATE * teile[idx][1] / 1000.0:
                acc += RATE * teile[idx][1] / 1000.0
                idx += 1
            phase = (phase + teile[idx][0] / RATE) % 1.0
            env = min(1.0, (1.0 - i / n) * 2.2) * min(1.0, i / 200.0)
            s = int(max(-1.0, min(1.0, self._welle("square", phase) * env * vol)) * 32000)
            buf.append(s)
            buf.append(s)
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def lautstaerke_setzen(self) -> None:
        if not self.ok:
            return
        m = self.opt["ton_gesamt"] / 100.0
        for s in self.sounds.values():
            s.set_volume(m * self.opt["ton_effekte"] / 100.0 * 0.9)

    def spielen(self, name) -> None:
        if not self.ok:
            return
        snd = self.sounds.get(name)
        if snd is not None:
            try:
                snd.play()
            except pygame.error:
                pass

    def ausklingen(self) -> None:
        if self.ok:
            try:
                pygame.mixer.fadeout(400)
            except pygame.error:
                pass
