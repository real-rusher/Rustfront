"""
DUSTFRONT - Schrift
===================

Die 5x7-Pixelschrift fuer HUD, Menues des Spiels und das Hauptmenue.

Bis 0.34.150 hatte das Hauptmenue (rustfront_menu.py) eine eigene Kopie
davon - Zeichen fuer Zeichen dieselbe, nur um ein paar Zeichen reicher.
Seit 0.34.151 gibt es sie nur hier: SCHRIFT fuer das Spiel, MENUE_SCHRIFT
fuer das Hauptmenue (mit den Zeichen aus _G_MENUE und echten runden
Klammern).
"""

from __future__ import annotations

import pygame

GW, GH = 5, 7

_G = {
    "A": "01110/10001/10001/11111/10001/10001/10001",
    "B": "11110/10001/10001/11110/10001/10001/11110",
    "C": "01110/10001/10000/10000/10000/10001/01110",
    "D": "11110/10001/10001/10001/10001/10001/11110",
    "E": "11111/10000/10000/11110/10000/10000/11111",
    "F": "11111/10000/10000/11110/10000/10000/10000",
    "G": "01110/10001/10000/10111/10001/10001/01111",
    "H": "10001/10001/10001/11111/10001/10001/10001",
    "I": "11111/00100/00100/00100/00100/00100/11111",
    "J": "00111/00010/00010/00010/00010/10010/01100",
    "K": "10001/10010/10100/11000/10100/10010/10001",
    "L": "10000/10000/10000/10000/10000/10000/11111",
    "M": "10001/11011/10101/10001/10001/10001/10001",
    "N": "10001/11001/10101/10011/10001/10001/10001",
    "O": "01110/10001/10001/10001/10001/10001/01110",
    "P": "11110/10001/10001/11110/10000/10000/10000",
    "Q": "01110/10001/10001/10001/10101/10010/01101",
    "R": "11110/10001/10001/11110/10100/10010/10001",
    "S": "01111/10000/10000/01110/00001/00001/11110",
    "T": "11111/00100/00100/00100/00100/00100/00100",
    "U": "10001/10001/10001/10001/10001/10001/01110",
    "V": "10001/10001/10001/10001/10001/01010/00100",
    "W": "10001/10001/10001/10001/10101/11011/10001",
    "X": "10001/10001/01010/00100/01010/10001/10001",
    "Y": "10001/10001/01010/00100/00100/00100/00100",
    "Z": "11111/00001/00010/00100/01000/10000/11111",
    "0": "01110/10001/10011/10101/11001/10001/01110",
    "1": "00100/01100/00100/00100/00100/00100/01110",
    "2": "01110/10001/00001/00010/00100/01000/11111",
    "3": "11110/00001/00001/01110/00001/00001/11110",
    "4": "00010/00110/01010/10010/11111/00010/00010",
    "5": "11111/10000/11110/00001/00001/10001/01110",
    "6": "00110/01000/10000/11110/10001/10001/01110",
    "7": "11111/00001/00010/00100/01000/01000/01000",
    "8": "01110/10001/10001/01110/10001/10001/01110",
    "9": "01110/10001/10001/01111/00001/00010/01100",
    " ": "00000/00000/00000/00000/00000/00000/00000",
    ".": "00000/00000/00000/00000/00000/01100/01100",
    ",": "00000/00000/00000/00000/01100/01100/01000",
    ":": "00000/01100/01100/00000/01100/01100/00000",
    "-": "00000/00000/00000/11111/00000/00000/00000",
    # Dateinamen wie waffe_schrot sollen lesbar bleiben, wenn die
    # Vorlagentafel sie anschreibt.
    "_": "00000/00000/00000/00000/00000/00000/11111",
    "/": "00001/00001/00010/00100/01000/10000/10000",
    # Seit 0.34.28 fuer den Ziffernblock des Testmodus.
    "*": "00000/10101/01110/11111/01110/10101/00000",
    "=": "00000/00000/11111/00000/11111/00000/00000",
    "!": "00100/00100/00100/00100/00100/00000/00100",
    "?": "01110/10001/00001/00010/00100/00000/00100",
    "%": "11001/11010/00010/00100/01000/01011/10011",
    "+": "00000/00100/00100/11111/00100/00100/00000",
    "[": "01110/01000/01000/01000/01000/01000/01110",
    "]": "01110/00010/00010/00010/00010/00010/01110",
    "<": "00010/00100/01000/10000/01000/00100/00010",
    ">": "01000/00100/00010/00001/00010/00100/01000",
    "\u00b7": "00000/00000/01100/01100/00000/00000/00000",
    # Unendlich. Gebraucht fuer den Vorrat in einer Runde ohne knappe
    # Munition: dort wird nichts abgezogen, und eine Zahl hinzuschreiben,
    # die nie kleiner wird, waere eine Luege.
    "\u221e": "00000/00000/01010/10101/01010/00000/00000",
    # Ä Ö Ü stehen nur der Vollstaendigkeit halber hier. Gezeichnet werden
    # sie seit 0.32 als voller Grundbuchstabe mit zwei Punkten **ueber**
    # der Zeile (siehe _PUNKTE): in sieben Zeilen eingequetscht waren sie
    # zwei Pixel kleiner als jeder andere Buchstabe, und ZURÜCK sah aus
    # wie ZURuCK.
    "\u00c4": "01010/00000/01110/10001/11111/10001/10001",
    "\u00d6": "01010/00000/01110/10001/10001/10001/01110",
    "\u00dc": "01010/00000/10001/10001/10001/10001/01110",
    # Das grosse Eszett. Die Schrift kennt nur Grossbuchstaben, und "SS"
    # fuer ein ss sah in einem deutschen Spiel nach Notloesung aus.
    "\u1e9e": "01110/10001/10010/10110/10001/10001/10110",
}
# Runde Klammern hat die Schrift nicht - eckige schon. Ohne diese Zeile
# stand in jeder Fehlermeldung mit Klammer ein Fragezeichen.
_TRANS = {"\u00e4": "\u00c4", "\u00f6": "\u00d6", "\u00fc": "\u00dc", "\u00df": "\u1e9e",
          "(": "[", ")": "]"}

# Was nur das Hauptmenue zeigt (seit 0.34.151 hier statt in einer eigenen
# Schrift in rustfront_menu.py): Pfeile, Anfuehrungszeichen, & und echte
# runde Klammern. GRUND fuer die Trennung: darstellbar() - und damit, was
# in einem Spielernamen erlaubt ist - fragt nur _G; das bleibt, wie es war.
_G_MENUE = {
    "(": "00110/01000/01000/01000/01000/01000/00110",
    ")": "01100/00010/00010/00010/00010/00010/01100",
    ";": "00000/01100/01100/00000/01100/00100/01000",
    "\\": "10000/10000/01000/00100/00010/00001/00001",
    "'": "00100/00100/00000/00000/00000/00000/00000",
    '"': "01010/01010/00000/00000/00000/00000/00000",
    "|": "00100/00100/00100/00100/00100/00100/00100",
    "&": "01100/10010/10100/01000/10101/10010/01101",
    "\u00b0": "01100/10010/01100/00000/00000/00000/00000",
    "\u25b2": "00100/00100/01110/01110/11111/11111/00000",
    "\u25bc": "00000/11111/11111/01110/01110/00100/00100",
    "\u25ba": "01000/01100/01110/01111/01110/01100/01000",
    "\u25c4": "00010/00110/01110/11110/01110/00110/00010",
    "\u2022": "00000/00000/01110/01110/01110/00000/00000",
}
# Pfeile und Punkt fuer die Fusszeilen des Hauptmenues.
HOCH, RUNTER, RECHTS, LINKS, PUNKT = "\u25b2", "\u25bc", "\u25ba", "\u25c4", "\u2022"


# Umlaut -> Grundbuchstabe. Die Punkte kommen zwei Pixel ueber die Zeile.
_PUNKTE = {"\u00c4": "A", "\u00d6": "O", "\u00dc": "U"}
UEBER = 2        # so viele Pixel (mal Skala) ragen die Punkte nach oben


def darstellbar(zeichen: str) -> bool:
    """Kann die Pixelschrift dieses Zeichen zeigen (nach dem Grossschreiben)?
    Seit 0.34.94 fuer frei gewaehlte Namen: alles, was hier nicht als "?"
    erschiene."""
    if zeichen == " ":
        return True
    t = Schrift.vorbereiten(zeichen)
    return all(c == " " or c in _G or c in _PUNKTE for c in t)


# Was die Schrift zeigen kann, aber in keinem Namen stehen darf (seit
# 0.34.224): darstellbar() fragt nur _G. Das Dollarzeichen fuer den Demo-Shop
# und der Haken fuer "gehoert dir", dazu Zeichen fuer laengere Texte.
_G_ZUSATZ = {
    "$": "00100/01111/10100/01110/00101/11110/00100",
    "\u2713": "00000/00001/00001/00010/10010/01100/00100",
    "\u00d7": "00000/00000/10001/01010/00100/01010/10001",
    "\u2192": "00000/00100/00010/11111/00010/00100/00000",
    "&": "01100/10010/10100/01000/10101/10010/01101",
    "'": "00100/00100/00000/00000/00000/00000/00000",
    '"': "01010/01010/00000/00000/00000/00000/00000",
    ";": "00000/01100/01100/00000/01100/00100/01000",
    "\u2013": "00000/00000/00000/11111/00000/00000/00000",
}


class Schrift:
    def __init__(self, menue: bool = False) -> None:
        zeichen = dict(_G_ZUSATZ, **_G)
        if menue:
            zeichen.update(_G_MENUE)
        self._rows = {k: v.split("/") for k, v in zeichen.items()}
        self._cache: dict[tuple, pygame.Surface] = {}
        # Das Hauptmenue zeigt runde Klammern als runde Klammern.
        self._trans = {k: v for k, v in _TRANS.items() if k not in "()"} if menue else _TRANS

    @staticmethod
    def vorbereiten(text: str) -> str:
        """Wie das Spiel den Text zeigt (Grossbuchstaben, Umlaute, Klammern)."""
        return "".join(_TRANS.get(c, c.upper() if c.isalpha() else c) for c in text)

    def _vorbereitet(self, text: str) -> str:
        trans = self._trans
        return "".join(trans.get(c, c.upper() if c.isalpha() else c) for c in text)

    def breite(self, text: str, skala=1, abstand=1) -> int:
        n = len(self._vorbereitet(text))
        return 0 if n == 0 else n * (GW + abstand) * skala - abstand * skala

    def flaeche(self, text: str, farbe, skala=1, abstand=1) -> pygame.Surface:
        key = (text, farbe, skala, abstand)
        hit = self._cache.get(key)
        if hit is not None:
            return hit
        t = self._vorbereitet(text)
        # Mit Umlaut ist die Flaeche oben um UEBER hoeher; zeichnen() setzt
        # sie entsprechend hoeher an, die Grundlinie bleibt, wo sie war.
        oben = UEBER if any(c in _PUNKTE for c in t) else 0
        s = pygame.Surface((max(1, self.breite(text, skala, abstand)),
                            (GH + oben) * skala), pygame.SRCALPHA)
        schritt = (GW + abstand) * skala
        for i, ch in enumerate(t):
            if ch in _PUNKTE:
                for px in (1, 3):
                    pygame.draw.rect(s, farbe, (i * schritt + px * skala, 0,
                                                skala, skala))
                ch = _PUNKTE[ch]
            rows = self._rows.get(ch) or self._rows["?"]
            for ry, row in enumerate(rows, oben):
                lauf = 0
                for rx in range(GW + 1):
                    an = rx < GW and row[rx] == "1"
                    if an:
                        lauf += 1
                    elif lauf:
                        pygame.draw.rect(s, farbe, (i * schritt + (rx - lauf) * skala,
                                                    ry * skala, lauf * skala, skala))
                        lauf = 0
        if len(self._cache) > 700:
            self._cache.clear()
        self._cache[key] = s
        return s

    def zeichnen(self, ziel, text, x, y, farbe, skala=1, abstand=1, ausrichtung="links",
                 schatten=None):
        s = self.flaeche(text, farbe, skala, abstand)
        if ausrichtung == "rechts":
            x -= s.get_width()
        elif ausrichtung == "mitte":
            x -= s.get_width() // 2
        y -= s.get_height() - GH * skala        # Umlautpunkte ragen nach oben
        if schatten is not None:
            if (len(farbe) == 3 and len(schatten) == 3
                    and not ziel.get_flags() & pygame.SRCALPHA):
                # Schrift und Schatten in einer Flaeche (seit 0.34.75): beide
                # sind ganz deckend oder ganz durchsichtig, auf ein deckendes
                # Ziel kommt also genau dasselbe wie mit zwei Blits.
                ziel.blit(self._mit_schatten(text, farbe, schatten, skala, abstand, s), (x, y))
                return s.get_width()
            ziel.blit(self.flaeche(text, schatten, skala, abstand), (x + skala, y + skala))
        ziel.blit(s, (x, y))
        return s.get_width()

    def _mit_schatten(self, text, farbe, schatten, skala, abstand, s):
        key = ("schatten", text, tuple(farbe), tuple(schatten), skala, abstand)
        hit = self._cache.get(key)
        if hit is not None:
            return hit
        sch = self.flaeche(text, schatten, skala, abstand)
        hit = pygame.Surface((s.get_width() + skala, s.get_height() + skala), pygame.SRCALPHA)
        hit.blit(sch, (skala, skala))
        hit.blit(s, (0, 0))
        if len(self._cache) > 700:
            self._cache.clear()
        self._cache[key] = hit
        return hit


SCHRIFT = Schrift()
MENUE_SCHRIFT = Schrift(menue=True)
