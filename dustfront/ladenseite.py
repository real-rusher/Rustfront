"""
DUSTFRONT - Die Seiten des Demo-Shops (seit 0.34.224)
=====================================================

Was der Shop zeigt. Waren, Preise und Besitz rechnet laden.py; hier wird nur
gezeichnet und geklickt. Eine Szene mit mehreren Seiten:

    regal -> ware -> kauf -> ausgepackt
          -> aufladen -> kasse -> gutschein

Esc geht immer eine Seite zurueck. Auf jeder Seite steht oben, dass es kein
echtes Geld ist (HINWEIS). Die Kasse sieht aus wie eine Kasse, fragt aber nach
nichts: keine Karte, keine Adresse. "JETZT BEZAHLEN" fuehrt auf eine Seite, die
sagt, dass man Coins noch nicht kaufen kann, und nach einem Gutscheincode fragt
(seit 0.34.236) - das einzige Feld im Shop.
"""

from __future__ import annotations

import math

import pygame

from . import art_figuren as figuren
from . import art_kapsel
from . import auftritt
from . import config as K
from . import laden
from . import ui
from .font import SCHRIFT
from .menues import Menue, _umbrechen

HINWEIS = "DEMO-SHOP - KEIN ECHTES GELD - COINS GIBT ES FÜR JEDE ZU ENDE GESPIELTE RUNDE"

REITER = (("ANGEBOTE", "angebote"), ("FIGUREN", "figur"), ("LEUCHTSPUR", "spur"),
          ("KAPSEL", "kapsel"), ("AUFTRITT", "auftritt"), ("TITEL", "titel"),
          ("PAKETE", "paket"), ("BESITZ", "besitz"))

ERKLAERUNG = {
    "figur": "ZU TRAGEN IN JEDER SPIELART. DIE LEUCHTSTREIFEN DEINES TEAMS BLEIBEN GUT ZU SEHEN.",
    "spur": "FÄRBT DEINE GESCHOSSE. SCHADEN UND FLUG BLEIBEN GLEICH. ALLE MITSPIELER SEHEN SIE.",
    "kapsel": "DER LACK DEINER HÖLLENKAPSEL. BAND UND LICHT IN DER FARBE DEINES TEAMS BLEIBEN.",
    "auftritt": "DEIN MOMENT AUF DEM PODEST NACH DER RUNDE.",
    "titel": "STEHT IN DER LOBBY ÜBER DEINEM NAMEN UND NACH DER RUNDE AUF DEM PODEST. IM GEFECHT NICHT.",
}

RAND = 16
KARTE_B, KARTE_H, LUFT = 146, 127, 8
OBEN = 66
JE_SEITE = 8


class Karte(ui.Element):
    """Eine Ware im Regal."""

    def __init__(self, rect, seite, ware: str) -> None:
        super().__init__(rect, "ware:" + ware)
        self.seite = seite
        self.ware = ware
        self.hell = 0.0                      # 0..1, wie weit sie hervorgehoben ist

    def zeichnen(self, ziel) -> None:
        self.seite.karte_zeichnen(ziel, self)


class Preisknopf(ui.Knopf):
    """Der grosse Knopf zum Kaufen, in der Farbe des Shops."""

    def zeichnen(self, ziel) -> None:
        r = self.rect.move(0, 1 if self.gedrueckt else 0)
        if self.gesperrt:
            ui.kasten(ziel, r, K.C_MUTED_DK, (20, 15, 11), 4)
            farbe = K.C_MUTED_DK
        else:
            ui.kasten(ziel, r, K.C_AMBER_LT if self.ueber else K.C_AMBER,
                      (222, 142, 44) if self.ueber else (176, 104, 32), 4)
            farbe = (24, 14, 8)
        SCHRIFT.zeichnen(ziel, ui.kuerzen(self.text, r.width - 10), r.centerx, r.centery - 3, farbe, 1, 1, "mitte")


class Shop(Menue):
    """Der Demo-Shop. `reiter` oeffnet gleich eine Seite im Regal."""

    titel = "SHOP"
    deckt_zu = True

    def __init__(self, app, reiter: str = "angebote") -> None:
        self.reiter = reiter
        self.blatt = 0                       # Seite im Regal, wenn es mehr als acht sind
        self.seite = "regal"
        self.ware = ""                       # was gerade angesehen wird
        self.betrag = 0                      # welcher Eintrag von K.LADEN["aufladen"]
        self.verstanden = False
        self.seit = 0.0                      # Sekunden auf dieser Seite
        self.code = ""                       # was im Feld GUTSCHEINCODE steht
        self.code_falsch = False
        self.zaehler = float(laden.guthaben(app.opt))      # laeuft dem Guthaben nach
        self.gutschrift_rest = 0.0
        self.sicher = False                  # ZURUECKSETZEN schon einmal gedrueckt
        self.vorher_hatte = ()
        self.tafel = pygame.Rect(0, 0, K.GAME_W, K.GAME_H)
        self._grund = None
        super().__init__(app)

    # ══════════════════════════════════════════════════════════════
    # Aufbau
    # ══════════════════════════════════════════════════════════════
    @property
    def opt(self):
        return self.app.opt

    def liste(self) -> list:
        """Was im gewaehlten Reiter liegt."""
        if self.reiter == "angebote":
            return ["p_orbit", "aschekoenig", "discofieber", "regenbogen", "huehnerparade"]
        if self.reiter == "besitz":
            return laden.besitz(self.opt)
        return laden.waren_der_art(self.reiter)

    def gehe(self, seite: str) -> None:
        self.seite = seite
        self.seit = 0.0
        self.sicher = False
        self.wahl = 0
        self.aufbauen()

    def aufbauen(self) -> None:
        self.elemente = []
        getattr(self, "_bauen_" + self.seite)()
        w = self.waehlbar
        if self.wahl >= len(self.elemente):
            self.wahl = max(0, len(self.elemente) - 1)
        if w and self.elemente[self.wahl].gesperrt:
            self.wahl = self.elemente.index(w[0])

    def _bauen_regal(self) -> None:
        breite = (K.GAME_W - 2 * RAND - 7 * 3) // 8
        for i, (text, name) in enumerate(REITER):
            t = ui.Reiter((RAND + i * (breite + 3), 45, breite, 15), text, "reiter_" + name)
            t.aktiv = name == self.reiter
            self.elemente.append(t)
        alle = self.liste()
        blaetter = max(1, (len(alle) + JE_SEITE - 1) // JE_SEITE)
        self.blatt = max(0, min(blaetter - 1, self.blatt))
        if self.reiter == "angebote":
            # Vorn das grosse Angebot, daneben vier kleine.
            gross = pygame.Rect(RAND, OBEN, 2 * KARTE_B + LUFT, 2 * KARTE_H + LUFT)
            self.elemente.append(Karte(gross, self, alle[0]))
            for i, ware in enumerate(alle[1:5]):
                self.elemente.append(Karte((RAND + (2 + i % 2) * (KARTE_B + LUFT), OBEN + (i // 2) * (KARTE_H + LUFT),
                                            KARTE_B, KARTE_H), self, ware))
        else:
            for i, ware in enumerate(alle[self.blatt * JE_SEITE:(self.blatt + 1) * JE_SEITE]):
                self.elemente.append(Karte((RAND + i % 4 * (KARTE_B + LUFT), OBEN + i // 4 * (KARTE_H + LUFT),
                                            KARTE_B, KARTE_H), self, ware))
        self.elemente.append(Preisknopf((K.GAME_W - RAND - 76, 7, 76, 18), "COINS HOLEN", "aufladen"))
        if blaetter > 1:
            self.elemente.append(ui.Knopf((K.GAME_W // 2 - 116, 335, 68, 15), "ZURÜCK", "blatt-", self.blatt == 0))
            self.elemente.append(ui.Knopf((K.GAME_W // 2 + 48, 335, 68, 15), "WEITER", "blatt+",
                                          self.blatt >= blaetter - 1))
        if self.reiter == "besitz":
            self.elemente.append(ui.Knopf((RAND, 335, 150, 15), "DEMO ZURÜCKSETZEN", "reset"))
        self.elemente.append(ui.Knopf((K.GAME_W - RAND - 112, 335, 112, 15), "SHOP VERLASSEN", "raus"))
        if self.wahl < len(REITER) and not any(isinstance(e, Karte) for e in self.elemente[self.wahl:self.wahl + 1]):
            karte = next((i for i, e in enumerate(self.elemente) if isinstance(e, Karte)), None)
            if self.seit <= 0.0 and karte is not None:
                self.wahl = karte

    RECHTS = pygame.Rect(368, 66, 256, 262)      # die Spalte neben der grossen Vorschau
    LINKS = pygame.Rect(16, 66, 344, 262)

    def _bauen_ware(self) -> None:
        r = self.RECHTS
        w = self.ware
        hat = laden.hat(self.opt, w)
        y = r.bottom - 66
        if hat and not laden.ist_paket(w):
            an = laden.angelegt(self.opt, w)
            self.elemente.append(Preisknopf((r.x + 12, y, r.width - 24, 24), "ABLEGEN" if an else "ANLEGEN", "anlegen"))
        elif hat:
            self.elemente.append(Preisknopf((r.x + 12, y, r.width - 24, 24), "ALLES IN DEINEM BESITZ", "nichts", True))
        else:
            self.elemente.append(Preisknopf((r.x + 12, y, r.width - 24, 24),
                                            "KAUFEN FÜR " + laden.coins(laden.preis(self.opt, w)), "kaufen"))
        self.elemente.append(ui.Knopf((r.x + 12, r.bottom - 34, r.width - 24, 18), "ZURÜCK ZUM REGAL", "zurueck"))

    KAUF = pygame.Rect(170, 78, 300, 240)

    def _bauen_kauf(self) -> None:
        r = self.KAUF
        reicht = laden.guthaben(self.opt) >= laden.preis(self.opt, self.ware)
        if reicht:
            self.elemente.append(Preisknopf((r.x + 20, r.bottom - 62, r.width - 40, 24), "KAUF BESTÄTIGEN", "ja"))
        else:
            self.elemente.append(Preisknopf((r.x + 20, r.bottom - 62, r.width - 40, 24), "COINS HOLEN", "aufladen"))
        self.elemente.append(ui.Knopf((r.x + 20, r.bottom - 32, r.width - 40, 18), "ABBRECHEN", "zurueck"))

    def _bauen_aufladen(self) -> None:
        n = len(K.LADEN["aufladen"])
        b = (K.GAME_W - 2 * RAND - (n - 1) * LUFT) // n
        for i in range(n):
            self.elemente.append(Betrag((RAND + i * (b + LUFT), 100, b, 150), self, i))
        self.elemente.append(ui.Knopf((K.GAME_W // 2 - 80, 300, 160, 18), "ZURÜCK ZUM SHOP", "zurueck"))
        self.wahl = max(self.wahl, min(self.betrag, n - 1))

    KASSE = pygame.Rect(150, 66, 340, 266)

    def _bauen_kasse(self) -> None:
        r = self.KASSE
        self.elemente += [
            ui.Schalter((r.x + 20, r.bottom - 88, r.width - 40, 16), "VERSTANDEN: DAS IST NUR EINE DEMO", "verstanden",
                        self.verstanden, 222),
            Preisknopf((r.x + 20, r.bottom - 64, r.width - 40, 24), "JETZT BEZAHLEN", "zahlen", not self.verstanden),
            ui.Knopf((r.x + 20, r.bottom - 32, r.width - 40, 18), "ZURÜCK", "zurueck"),
        ]

    GUTSCHEIN = pygame.Rect(110, 76, 420, 236)

    def _bauen_gutschein(self) -> None:
        r = self.GUTSCHEIN
        feld = ui.Textfeld((r.x + 40, r.bottom - 98, r.width - 80, 20), "GUTSCHEINCODE", "code", self.code,
                           laenge=K.LADEN["code_laenge"], label_breite=104, erlaubt=lambda z: z.isalnum())
        feld.aktiv = True                    # das einzige Feld: Getipptes gehoert immer ihm
        self.elemente += [feld,
                          Preisknopf((r.x + 40, r.bottom - 62, r.width - 80, 24), "EINLÖSEN", "einloesen"),
                          ui.Knopf((r.x + 40, r.bottom - 32, r.width - 80, 18), "ZURÜCK ZUM SHOP", "regal")]

    def _bauen_ausgepackt(self) -> None:
        if self.seit < self.AUF + 0.5:
            return                              # erst die Kapsel, dann die Knoepfe
        mitte = K.GAME_W // 2
        if laden.ist_paket(self.ware):
            self.elemente.append(Preisknopf((mitte - 90, 296, 180, 22), "WEITER", "regal"))
        else:
            an = laden.angelegt(self.opt, self.ware)
            self.elemente.append(Preisknopf((mitte - 158, 296, 150, 22), "ANGELEGT" if an else "GLEICH ANLEGEN",
                                            "gleich_anlegen", an))
            self.elemente.append(ui.Knopf((mitte + 8, 296, 150, 22), "WEITER", "regal"))

    # ══════════════════════════════════════════════════════════════
    # Bedienung
    # ══════════════════════════════════════════════════════════════
    def ausloesen(self, el) -> None:
        n = el.name
        if n.startswith("reiter_"):
            self.reiter = n[7:]
            self.blatt = 0
            self.seit = 0.0
            self.wahl = next(i for i, (_t, k) in enumerate(REITER) if k == self.reiter)
            self.aufbauen()
            self.wahl = next(i for i, (_t, k) in enumerate(REITER) if k == self.reiter)
        elif n.startswith("ware:"):
            self.ware = n[5:]
            self.gehe("ware")
        elif n in ("blatt-", "blatt+"):
            self.blaettern(1 if n == "blatt+" else -1)
        elif n == "raus":
            self.app.werfen()
        elif n == "aufladen":
            self.gehe("aufladen")
        elif n == "anlegen":
            laden.anlegen(self.opt, self.ware)
            self.app.konto_sichern()
            self.klang("aufheben", 0.6)
            self.aufbauen()
        elif n == "kaufen":
            self.gehe("kauf")
        elif n == "ja":
            self._kaufen()
        elif n.startswith("betrag:"):
            self.betrag = int(n[7:])
            self.verstanden = False
            self.gehe("kasse")
        elif n == "zahlen":
            self.code, self.code_falsch = "", False
            self.gehe("gutschein")
        elif n == "einloesen":
            self._einloesen()
        elif n == "regal":
            self.gehe("regal")
        elif n == "gleich_anlegen":
            if not laden.angelegt(self.opt, self.ware):
                laden.anlegen(self.opt, self.ware)
                self.app.konto_sichern()
                self.klang("aufheben", 0.6)
            self.aufbauen()
        elif n == "zurueck":
            self.zurueck()
        elif n == "reset":
            if not self.sicher:
                # Zweimal druecken: es nimmt alles weg.
                self.sicher = True
                el.text = "WIRKLICH ALLES LÖSCHEN?"
                self.sagen("NOCH EINMAL DRÜCKEN: ALLE COINS UND KÄUFE SIND DANN WEG.", 4.0)
                return
            laden.zuruecksetzen(self.opt)
            self.app.konto_sichern()
            self.sagen("DIE DEMO STEHT WIEDER AM ANFANG.")
            self.gehe("regal")

    def _kaufen(self) -> None:
        self.vorher_hatte = tuple(laden.besitz(self.opt))
        grund = laden.kaufen(self.opt, self.ware)
        if grund:
            self.sagen({"schon": "DAS GEHÖRT DIR SCHON.", "guthaben": "DAFÜR REICHEN DEINE COINS NICHT."}
                       .get(grund, "DAS GIBT ES NICHT MEHR."))
            self.gehe("ware")
            return
        self.app.konto_sichern()
        self.klang("laden_kauf", 0.8)
        self.gehe("ausgepackt")

    def geaendert(self, el) -> None:
        if el.name == "verstanden":
            self.verstanden = el.an
            jetzt = self.wahl
            self.aufbauen()
            self.wahl = jetzt

    def blaettern(self, d: int) -> None:
        alt = self.blatt
        self.blatt += d
        self.seit = 0.0
        self.wahl = 0
        self.aufbauen()
        if self.blatt != alt:
            self.klang("menue", 0.4)

    def zurueck(self) -> None:
        wohin = {"regal": None, "ware": "regal", "kauf": "ware", "aufladen": "regal", "kasse": "aufladen",
                 "gutschein": "kasse", "ausgepackt": "regal"}[self.seite]
        if wohin is None:
            self.app.werfen()
            return
        self.gehe(wohin)

    def ereignis(self, ev) -> None:
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 3:
            self.klang("menue", 0.4)
            self.zurueck()
            return
        if self.seite == "ausgepackt" and self.seit < self.AUF + 0.5 and (
                ev.type == pygame.KEYDOWN or (ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1)):
            self.seit = self.AUF + 0.5            # nicht warten muessen
            self.aufbauen()
            return
        if ev.type == pygame.MOUSEWHEEL and self.seite == "regal":
            self.blaettern(-1 if ev.y > 0 else 1)
            return
        super().ereignis(ev)

    def taste(self, ev) -> None:
        if self.seite == "gutschein":
            # Getipptes gehoert dem Feld, auch wenn der Zeiger gerade auf einem
            # Knopf liegt - sonst waehlten W und S darin etwas aus.
            feld = self.elemente[0]
            if feld.tippen(ev):
                self.code, self.code_falsch = feld.wert, False
                return
            if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and self.gewaehlt() is feld:
                self._einloesen()
                return
        if self.seite == "regal":
            # Im Regal gehen die Pfeile ueber das Raster, Bild auf/ab blaettert,
            # Q und E wechseln den Reiter.
            karten = [i for i, e in enumerate(self.elemente) if isinstance(e, Karte)]
            if ev.key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
                self.blaettern(1 if ev.key == pygame.K_PAGEDOWN else -1)
                return
            if ev.key in (pygame.K_q, pygame.K_e, pygame.K_TAB):
                self.reiter_blaettern(-1 if ev.key == pygame.K_q else 1)
                return
            if ev.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN):
                self._im_raster(ev.key, karten)
                return
        super().taste(ev)

    def _im_raster(self, taste, karten) -> None:
        """Zum naechsten Element in Pfeilrichtung (nach der Lage im Bild)."""
        jetzt = self.gewaehlt()
        if jetzt is None:
            return
        rx, ry = {pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0), pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1)}[taste]
        bestes, wert = None, 1e9
        for i, e in enumerate(self.elemente):
            if e is jetzt or e.gesperrt:
                continue
            dx, dy = e.rect.centerx - jetzt.rect.centerx, e.rect.centery - jetzt.rect.centery
            vor = dx * rx + dy * ry
            quer = abs(dx * ry) + abs(dy * rx)
            if vor <= 4 or (rx and quer > 60):
                continue
            if vor + quer * 2.0 < wert:
                bestes, wert = i, vor + quer * 2.0
        if bestes is not None:
            self.wahl = bestes
            self.klang("menue", 0.35)

    def reiter_blaettern(self, d: int) -> None:
        namen = [k for _t, k in REITER]
        self.reiter = namen[(namen.index(self.reiter) + d) % len(namen)]
        self.blatt = 0
        self.seit = 0.0
        self.aufbauen()
        self.wahl = namen.index(self.reiter)
        self.klang("menue", 0.4)

    def _einloesen(self) -> None:
        """Der Gutscheincode: schreibt das ausgesuchte Coin-Paket gut."""
        dazu = laden.einloesen(self.opt, self.code, self.betrag)
        if not dazu:
            self.code_falsch = True
            self.klang("menue", 0.5)
            return
        self.code = ""
        self.app.konto_sichern()
        self.gutschrift_rest = 2.6
        self.klang("laden_gut", 0.9)
        self.gehe("regal")
        self.sagen("+%s GUTGESCHRIEBEN" % laden.coins(dazu), 3.0)

    def schritt(self, dt: float) -> None:
        alt = self.seit
        self.seit += dt
        self.gutschrift_rest = max(0.0, self.gutschrift_rest - dt)
        ziel = laden.guthaben(self.opt)
        weg = ziel - self.zaehler
        self.zaehler = ziel if abs(weg) < 1.0 else self.zaehler + weg * min(1.0, dt * 6.0)
        if self.seite == "ausgepackt":
            if alt < self.FALL <= self.seit:
                self.klang("einschlag", 0.7)
            if alt < self.AUF <= self.seit:
                self.klang("knaller", 0.6)
            if alt < self.AUF + 0.5 <= self.seit:
                self.aufbauen()
        super().schritt(dt)
        for i, el in enumerate(self.elemente):
            if isinstance(el, ui.Textfeld):
                el.schritt(dt)
            elif isinstance(el, (Karte, Betrag)):
                el.hell += ((1.0 if i == self.wahl else 0.0) - el.hell) * min(1.0, dt * 14.0)

    # ══════════════════════════════════════════════════════════════
    # Bild
    # ══════════════════════════════════════════════════════════════
    def _hintergrund(self, ziel) -> None:
        """Ein Lagerraum: dunkle Platten, eine Lampe, Staub im Licht."""
        if self._grund is None:
            g = pygame.Surface((K.GAME_W, K.GAME_H))
            for y in range(K.GAME_H):
                a = y / K.GAME_H
                g.fill((int(26 - 12 * a), int(19 - 9 * a), int(15 - 7 * a)), (0, y, K.GAME_W, 1))
            for x in range(-K.GAME_H, K.GAME_W, 46):
                pygame.draw.line(g, (31, 23, 17), (x, K.GAME_H), (x + K.GAME_H, 0), 14)
            licht = pygame.Surface((K.GAME_W, K.GAME_H), pygame.SRCALPHA)
            for i in range(12):
                pygame.draw.ellipse(licht, (232, 163, 61, 4), (120 - i * 16, -90 - i * 10, 400 + i * 32, 210 + i * 20))
            g.blit(licht, (0, 0))
            self._grund = g
        ziel.blit(self._grund, (0, 0))
        for i in range(26):
            w = i * 2.399
            x = (i * 97 + self.zeit * (5 + i % 4)) % (K.GAME_W + 20) - 10
            y = (i * 53 + math.sin(self.zeit * 0.4 + w) * 12) % K.GAME_H
            farbe = 46 + 22 * math.sin(self.zeit * 0.9 + w)
            ziel.fill((int(farbe) + 14, int(farbe) + 4, int(farbe) - 8), (int(x), int(y), 1, 1))

    def _kopf(self, ziel) -> None:
        pygame.draw.rect(ziel, (12, 8, 6), (0, 0, K.GAME_W, 28))
        SCHRIFT.zeichnen(ziel, "DUSTFRONT", RAND, 7, K.C_AMBER, 2, 1)
        SCHRIFT.zeichnen(ziel, "SHOP", RAND + 112, 7, K.C_CREAM, 2, 1)
        stand = laden.coins(int(self.zaehler))
        rechts = K.GAME_W - RAND - (84 if self.seite == "regal" else 0)
        b = SCHRIFT.breite(stand, 2)
        glueh = self.gutschrift_rest > 0 and int(self.zeit * 8) % 2 == 0
        SCHRIFT.zeichnen(ziel, stand, rechts, 7, K.C_AMBER_LT if glueh else K.C_CREAM, 2, 1, "rechts")
        SCHRIFT.zeichnen(ziel, "DU HAST", rechts - b - 8, 11, K.C_MUTED, 1, 1, "rechts")
        pygame.draw.rect(ziel, (58, 34, 14), (0, 28, K.GAME_W, 12))
        for x in range(-12, K.GAME_W, 12):
            pygame.draw.line(ziel, (72, 44, 18), (x, 39), (x + 11, 28))
        SCHRIFT.zeichnen(ziel, HINWEIS, K.GAME_W // 2, 31, K.C_AMBER_LT, 1, 1, "mitte")

    def zeichnen(self, ziel, alpha: float) -> None:
        if not self.oben_auf:
            return
        self._hintergrund(ziel)
        self._kopf(ziel)
        getattr(self, "_seite_" + self.seite)(ziel)
        for i, el in enumerate(self.elemente):
            el.ueber = (i == self.wahl) and not el.gesperrt
            el.zeichnen(ziel)
        self.fuss_zeichnen(ziel)

    def fuss_zeichnen(self, ziel) -> None:
        if self.meldung:
            b = SCHRIFT.breite(self.meldung) + 20
            r = pygame.Rect((K.GAME_W - b) // 2, 318, b, 15)
            ui.kasten(ziel, r, K.C_TEAL, (10, 22, 20), 3)
            SCHRIFT.zeichnen(ziel, self.meldung, r.centerx, r.y + 4, K.C_TEAL, 1, 1, "mitte")
        elif self.seite in ("ware", "aufladen"):
            SCHRIFT.zeichnen(ziel, "[ESC] ZURÜCK", K.GAME_W // 2, 344, K.C_MUTED_DK, 1, 1, "mitte")

    # ---- Regal -------------------------------------------------------
    def _seite_regal(self, ziel) -> None:
        alle = self.liste()
        if not alle:
            SCHRIFT.zeichnen(ziel, "NOCH LEER", K.GAME_W // 2, 160, K.C_MUTED, 3, 2, "mitte")
            SCHRIFT.zeichnen(ziel, "WAS DU IM SHOP KAUFST, LIEGT HIER UND LÄSST SICH HIER ANLEGEN.", K.GAME_W // 2, 192,
                             K.C_MUTED, 1, 1, "mitte")
        blaetter = (len(alle) + JE_SEITE - 1) // JE_SEITE
        if blaetter > 1 and self.reiter != "angebote":
            SCHRIFT.zeichnen(ziel, "SEITE %d VON %d" % (self.blatt + 1, blaetter), K.GAME_W // 2, 339, K.C_MUTED, 1, 1,
                             "mitte")
        elif self.reiter != "besitz" and not self.meldung:
            SCHRIFT.zeichnen(ziel, "NUR AUSSEHEN - NICHTS DAVON MACHT DICH STÄRKER", RAND, 339, K.C_MUTED, 1)

    def karte_zeichnen(self, ziel, k: Karte) -> None:
        w = laden.ware(k.ware)
        st = laden.stufe(k.ware)
        nr = self.elemente.index(k) if k in self.elemente else 0
        auf = ui.aufklappen(self.seit, max(0, nr - len(REITER)))
        if auf <= 0.0:
            return
        r = k.rect.move(0, int((1.0 - auf) * 14) - int(round(k.hell * 2)))
        hat = laden.hat(self.opt, k.ware)
        grund = _misch((20, 14, 11), st["farbe"], 0.10 + 0.10 * k.hell)
        ui.kasten(ziel, r, _misch(K.C_MUTED_DK, st["farbe"], 0.35 + 0.65 * k.hell), grund, 5)
        fuss = 34
        bild = pygame.Rect(r.x + 1, r.y + 1, r.width - 2, r.height - fuss)
        alt = ziel.get_clip()
        ziel.set_clip(bild.clip(alt))
        self._schein(ziel, bild, st["farbe"], 0.35 + 0.35 * k.hell)
        self.vorschau(ziel, k.ware, bild, self.zeit + nr * 0.7, gross=r.width > 200, lebhaft=k.hell)
        ziel.set_clip(alt)
        pygame.draw.rect(ziel, st["farbe"], (r.x + 1, r.bottom - fuss, r.width - 2, 2))
        SCHRIFT.zeichnen(ziel, ui.kuerzen(w["name"], r.width - 14), r.x + 7, r.bottom - fuss + 7, K.C_CREAM, 1)
        art = "PAKET" if laden.ist_paket(k.ware) else laden.ARTEN[w["art"]][1]
        SCHRIFT.zeichnen(ziel, art, r.x + 7, r.bottom - 14, K.C_MUTED, 1)
        if hat:
            an = laden.angelegt(self.opt, k.ware)
            SCHRIFT.zeichnen(ziel, "ANGELEGT" if an else "IM BESITZ", r.right - 7, r.bottom - 14,
                             K.C_TEAL if an else K.C_MUTED, 1, 1, "rechts")
        else:
            SCHRIFT.zeichnen(ziel, laden.coins(laden.preis(self.opt, k.ware)), r.right - 7, r.bottom - 14,
                             K.C_AMBER_LT, 1, 1, "rechts")
        if laden.ist_paket(k.ware) and not hat:
            text = "-%d %%" % w["rabatt"]
            b = SCHRIFT.breite(text) + 8
            pygame.draw.rect(ziel, (150, 52, 26), (r.right - b - 5, r.y + 6, b, 12))
            SCHRIFT.zeichnen(ziel, text, r.right - b - 1, r.y + 9, K.C_CREAM, 1)
        elif hat:
            pygame.draw.rect(ziel, (20, 60, 54), (r.right - 18, r.y + 6, 13, 12))
            SCHRIFT.zeichnen(ziel, "\u2713", r.right - 14, r.y + 9, K.C_TEAL, 1)

    def _schein(self, ziel, r, farbe, staerke: float) -> None:
        """Ein weicher Lichtfleck hinter der Ware."""
        rad = max(12, min(r.width, r.height) // 2 + 10)
        s = art_kapsel._schein(rad, tuple(int(c * staerke) for c in farbe), 150)
        ziel.blit(s, s.get_rect(center=(r.centerx, r.centery + 4)), special_flags=pygame.BLEND_RGB_ADD)

    # ---- Vorschau ----------------------------------------------------
    def _figur(self, skin: str, vorsatz: str = "", waffe: str = "sturm", skala: int = 1, winkel: float = 0.0):
        """Das Bild einer Figur, gedreht und in ganzen Pixeln vergroessert."""
        b = self.app.bilder
        if skin:
            n = figuren.bildname(skin, vorsatz, waffe)
            n = n if b.mass(n) else figuren.bildname(skin, vorsatz)
        else:
            n = "spieler_%s%s" % (vorsatz, waffe)
            n = n if n in K.BILD_MASS else ("spieler_" + vorsatz).rstrip("_")
        s = b.gedreht(n, winkel)
        return pygame.transform.scale(s, (s.get_width() * skala, s.get_height() * skala)) if skala > 1 else s

    def meine_figur(self) -> str:
        sk = figuren.saeubern(self.opt["aussehen"])
        return "" if sk in laden.WAREN and not laden.hat(self.opt, sk) else sk

    def vorschau(self, ziel, ware: str, r, zeit: float, gross: bool = False, lebhaft: float = 1.0) -> None:
        """Die Ware in Bewegung, in `r` gezeichnet - im Regal wie auf ihrer Seite."""
        w = laden.ware(ware)
        cx, cy = r.center
        if laden.ist_paket(ware):
            self._vorschau_paket(ziel, w, r, zeit, gross)
            return
        art = w["art"]
        if art == "figur":
            winkel = math.sin(zeit * 0.9) * (22 + 14 * lebhaft)
            s = self._figur(ware, "", "sturm", 4 if gross else 2, winkel)
            ziel.blit(s, s.get_rect(center=(cx, cy + 2)))
        elif art == "spur":
            self._vorschau_spur(ziel, ware, r, zeit, gross)
        elif art == "kapsel":
            self._vorschau_kapsel(ziel, ware, r, zeit, gross)
        elif art == "auftritt":
            fuss = r.bottom - (52 if gross else 20)
            podest = pygame.Rect(cx - (40 if gross else 20), fuss, 80 if gross else 40, 40 if gross else 16)
            pygame.draw.rect(ziel, (70, 56, 42), podest)
            pygame.draw.rect(ziel, (112, 92, 66), (podest.x, podest.y, podest.width, 3))
            s = self._figur(self.meine_figur(), "", "", 3 if gross else 1, -90)
            ziel.blit(s, s.get_rect(center=(cx, fuss - s.get_height() // 4)))
            auftritt.zeichnen(ziel, ware, (cx, fuss), zeit, min(r.width * 0.94, 300), r.height * 0.8)
        elif art == "titel":
            self._vorschau_titel(ziel, w, r, gross)

    def _vorschau_spur(self, ziel, ware: str, r, zeit: float, gross: bool) -> None:
        skala = 2 if gross else 1
        s = self._figur(self.meine_figur(), "", "sturm", skala, 0.0)
        x0, y0 = r.x + (52 if gross else 22), r.centery + (6 if gross else 4)
        ziel.blit(s, s.get_rect(center=(x0, y0)))
        muendung = x0 + s.get_width() // 2 - 2
        ende = r.right - 14
        tempo = 230.0 * skala
        takt = 0.11
        for i in range(12):
            nr = int(zeit / takt) - i
            u = zeit - nr * takt
            if nr % 9 >= 6:                      # kurze Salven mit Pause
                continue
            x = muendung + u * tempo
            y = y0 + ((nr * 37) % 7 - 3) * (u * 0.9) * skala
            if x > ende:
                continue
            bild, farbe = laden.spur_bild(ware, nr)
            dunkel = laden.spur_farben(bild)[0]
            pygame.draw.line(ziel, dunkel, (x - 20 * skala, y), (x - 6 * skala, y), skala)
            pygame.draw.line(ziel, farbe, (x - 8 * skala, y), (x, y), skala)
            b = self.app.bilder.bild(bild)
            if skala > 1:
                b = pygame.transform.scale(b, (b.get_width() * skala, b.get_height() * skala))
            ziel.blit(b, b.get_rect(center=(int(x), int(y))))
            if u < 0.05:
                pygame.draw.circle(ziel, (255, 240, 200), (int(muendung), y0), 3 * skala)
        # Eine Zielscheibe am Ende.
        for rad, farbe in ((9, (196, 186, 166)), (6, (150, 60, 40)), (3, (196, 186, 166))):
            pygame.draw.ellipse(ziel, farbe, (ende - rad * skala // 2, y0 - rad * skala, rad * skala, 2 * rad * skala))

    def _vorschau_kapsel(self, ziel, ware: str, r, zeit: float, gross: bool) -> None:
        seite = laden_kapsel(ware)
        d = int(K.ABSPRUNG["laenge"])
        hoch = int(K.ABSPRUNG["hoehe"])
        licht = int(zeit * 3) % 2 == 0
        s = art_kapsel.zylinder(d, hoch, seite, licht, art_kapsel._fall_winkel(zeit * 34.0))
        skala = 4 if gross else 2
        s = pygame.transform.scale(s, (s.get_width() * skala, s.get_height() * skala))
        sch = art_kapsel._schatten(int(d * skala * 0.6), 130)
        ziel.blit(sch, sch.get_rect(center=(r.centerx + 3, r.centery + s.get_height() // 2 - d * skala // 3)))
        ziel.blit(s, s.get_rect(center=(r.centerx, r.centery + int(2 * math.sin(zeit * 1.7)))))

    def _vorschau_titel(self, ziel, w, r, gross: bool) -> None:
        name = (self.app.konto.name if getattr(self.app.konto, "angemeldet", False) else "") or "DEIN NAME"
        st = K.SELTENHEIT[w["stufe"]]
        s = 2 if gross and SCHRIFT.breite(w["name"], 2) < r.width - 40 else 1
        b = min(r.width - 6, max(SCHRIFT.breite(w["name"], s), SCHRIFT.breite(name, s)) + 20 * s)
        k = pygame.Rect(0, 0, b, 34 * s)
        k.center = (r.centerx, r.centery)
        ui.kasten(ziel, k, st["farbe"], (16, 12, 9), 4)
        pygame.draw.rect(ziel, st["farbe"], (k.x, k.y + 4, 3, k.height - 8))
        SCHRIFT.zeichnen(ziel, ui.kuerzen(name, b - 8, s), k.centerx, k.y + 7 * s, K.C_CREAM, s, 1, "mitte")
        SCHRIFT.zeichnen(ziel, ui.kuerzen(w["name"], b - 8, s), k.centerx, k.y + 20 * s, st["farbe"], s, 1, "mitte")

    def _vorschau_paket(self, ziel, w, r, zeit: float, gross: bool) -> None:
        """Der Inhalt nebeneinander, die Figur vorn."""
        inhalt = w["inhalt"]
        n = len(inhalt)
        if gross:
            vorn = pygame.Rect(r.x, r.y + 14, r.width, r.height - 74)
            self._figuren_gruppe(ziel, inhalt, vorn, zeit, 4)
            b = (r.width - 16) // max(1, n)
            for i, ware in enumerate(inhalt):
                k = pygame.Rect(r.x + 8 + i * b, r.bottom - 62, b - 4, 54)
                st = laden.stufe(ware)
                ui.kasten(ziel, k, _misch(K.C_MUTED_DK, st["farbe"], 0.5), (14, 10, 8), 3)
                alt = ziel.get_clip()
                ziel.set_clip(k.inflate(-2, -2).clip(alt))
                self._klein(ziel, ware, k, zeit)
                ziel.set_clip(alt)
        else:
            self._figuren_gruppe(ziel, inhalt, r, zeit, 2)

    def _figuren_gruppe(self, ziel, inhalt, r, zeit: float, skala: int) -> None:
        figs = [i for i in inhalt if laden.WAREN[i]["art"] == "figur"][:3]
        if not figs:
            return
        # Schraeg nach oben gedreht: so stehen drei nebeneinander, ohne dass
        # ein Gewehr in den Nachbarn ragt.
        b = min(26 * skala, r.width // len(figs))
        for i, sk in enumerate(figs):
            s = self._figur(sk, "", "sturm", skala, (-62 if len(figs) > 1 else 0) + math.sin(zeit * 0.8 + i) * 14)
            ziel.blit(s, s.get_rect(center=(r.centerx + int((i - (len(figs) - 1) / 2.0) * b), r.centery + 2)))

    def _klein(self, ziel, ware: str, k, zeit: float) -> None:
        """Eine Ware ganz klein (im Paket)."""
        art = laden.WAREN[ware]["art"]
        if art == "titel":
            for i, z in enumerate(_umbrechen(laden.WAREN[ware]["name"], k.width - 6)[:3]):
                SCHRIFT.zeichnen(ziel, ui.kuerzen(z, k.width - 4), k.centerx, k.centery - 12 + i * 10, laden.stufe(ware)["farbe"], 1, 1, "mitte")
        elif art == "kapsel":
            s = art_kapsel.zylinder(int(K.ABSPRUNG["laenge"]), int(K.ABSPRUNG["hoehe"]), laden_kapsel(ware), False,
                                    art_kapsel._fall_winkel(zeit * 20.0))
            ziel.blit(s, s.get_rect(center=k.center))
        elif art == "spur":
            for j in range(3):
                bild, farbe = laden.spur_bild(ware, j + int(zeit * 3))
                y = k.centery + (j - 1) * 9
                x = k.x + 14 + (zeit * 70 + j * 23) % max(1, k.width - 20)
                pygame.draw.line(ziel, laden.spur_farben(bild)[0], (x - 14, y), (x - 5, y))
                pygame.draw.line(ziel, farbe, (x - 6, y), (x + 3, y), 2)
        elif art == "auftritt":
            auftritt.zeichnen(ziel, ware, (k.centerx, k.bottom - 6), zeit, k.width * 0.9, k.height * 0.85)
        else:
            s = self._figur(ware, "", "sturm", 1, math.sin(zeit) * 15)
            ziel.blit(s, s.get_rect(center=k.center))

    # ---- Eine Ware ---------------------------------------------------
    def _seite_ware(self, ziel) -> None:
        w = laden.ware(self.ware)
        st = laden.stufe(self.ware)
        l, r = self.LINKS, self.RECHTS
        ui.kasten(ziel, l, _misch(K.C_MUTED_DK, st["farbe"], 0.6), _misch((18, 13, 10), st["farbe"], 0.08), 6)
        alt = ziel.get_clip()
        innen = l.inflate(-2, -2)
        ziel.set_clip(innen)
        # Strahlen hinter der Ware, ganz langsam.
        for i in range(10):
            a = self.zeit * 0.12 + i * math.tau / 10
            p = l.center
            q1 = (p[0] + math.cos(a) * 420, p[1] + math.sin(a) * 420)
            q2 = (p[0] + math.cos(a + 0.22) * 420, p[1] + math.sin(a + 0.22) * 420)
            pygame.draw.polygon(ziel, _misch((18, 13, 10), st["farbe"], 0.13), (p, q1, q2))
        self._schein(ziel, l, st["farbe"], 0.6)
        art = "paket" if laden.ist_paket(self.ware) else w["art"]
        platz = innen if art != "figur" else pygame.Rect(innen.x, innen.y, innen.width, innen.height - 58)
        self.vorschau(ziel, self.ware, platz, self.zeit, gross=True)
        if art == "figur":
            # Dieselbe Figur ohne Team, in Rot und in Blau.
            for i, (vorsatz, text, farbe) in enumerate((("", "OHNE TEAM", K.C_MUTED), ("rot_", K.TEAMS["namen"][0], K.C_TEAM_ORANGE),
                                                        ("blau_", K.TEAMS["namen"][1], K.C_TEAM_BLAU))):
                x = l.centerx + (i - 1) * 96
                s = self._figur(self.ware, vorsatz, "sturm", 1, -20)
                ziel.blit(s, s.get_rect(center=(x, l.bottom - 38)))
                SCHRIFT.zeichnen(ziel, text, x, l.bottom - 14, farbe, 1, 1, "mitte")
        ziel.set_clip(alt)
        ui.kasten(ziel, r, K.C_MUTED_DK, (15, 11, 8), 6)
        pygame.draw.rect(ziel, st["farbe"], (r.x + 1, r.y + 8, 3, 34))
        SCHRIFT.zeichnen(ziel, st["name"] + " - " + ("PAKET" if art == "paket" else laden.ARTEN[art][1]), r.x + 12, r.y + 10,
                         st["farbe"], 1)
        skala = 2 if SCHRIFT.breite(w["name"], 2) <= r.width - 24 else 1
        SCHRIFT.zeichnen(ziel, w["name"], r.x + 12, r.y + 24, K.C_CREAM, skala)
        y = r.y + 50
        for z in _umbrechen(w["text"].upper(), r.width - 24)[:4]:
            SCHRIFT.zeichnen(ziel, z, r.x + 12, y, K.C_CREAM, 1)
            y += 11
        y += 5
        if art == "paket":
            da = laden.besitz(self.opt)
            for i in w["inhalt"]:
                ware = laden.WAREN[i]
                hat = i in da
                SCHRIFT.zeichnen(ziel, "\u2713" if hat else "-", r.x + 12, y, K.C_TEAL if hat else K.C_MUTED, 1)
                SCHRIFT.zeichnen(ziel, ui.kuerzen(ware["name"], 150), r.x + 22, y, K.C_MUTED if hat else K.C_CREAM, 1)
                SCHRIFT.zeichnen(ziel, laden.coins(ware["preis"], False), r.right - 12, y, K.C_MUTED, 1, 1, "rechts")
                y += 11
            y += 3
            SCHRIFT.zeichnen(ziel, "EINZELN %s" % laden.coins(laden.einzelpreis(self.ware)), r.x + 12, y, K.C_MUTED, 1)
            SCHRIFT.zeichnen(ziel, "-%d %%" % w["rabatt"], r.right - 12, y, K.C_ORANGE, 1, 1, "rechts")
            if any(i in da for i in w["inhalt"]) and not laden.hat(self.opt, self.ware):
                SCHRIFT.zeichnen(ziel, "WAS DU SCHON HAST, KOSTET NICHTS.", r.x + 12, y + 12, K.C_TEAL, 1)
        else:
            for z in _umbrechen(ERKLAERUNG[art], r.width - 24):
                SCHRIFT.zeichnen(ziel, z, r.x + 12, y, K.C_MUTED, 1)
                y += 11
            paket = next((p for p, d in laden.PAKETE.items() if self.ware in d["inhalt"]), "")
            if paket and not laden.hat(self.opt, paket):
                y += 5
                for z in _umbrechen("AUCH IM PAKET %s, DORT %d %% GÜNSTIGER." % (laden.PAKETE[paket]["name"],
                                                                                laden.PAKETE[paket]["rabatt"]), r.width - 24):
                    SCHRIFT.zeichnen(ziel, z, r.x + 12, y, K.C_TEAL, 1)
                    y += 11

    # ---- Kaufen ------------------------------------------------------
    def _rechnung(self, ziel, r, y: int, zeilen) -> int:
        """Zeilen mit Text links und Betrag rechts, None ist ein Strich."""
        for z in zeilen:
            if z is None:
                pygame.draw.line(ziel, K.C_MUTED_DK, (r.x + 20, y + 2), (r.right - 21, y + 2))
                y += 9
                continue
            text, betrag, farbe = z
            SCHRIFT.zeichnen(ziel, ui.kuerzen(text, r.width - 60 - SCHRIFT.breite(betrag)), r.x + 20, y, farbe, 1)
            SCHRIFT.zeichnen(ziel, betrag, r.right - 20, y, farbe, 1, 1, "rechts")
            y += 14
        return y

    def _seite_kauf(self, ziel) -> None:
        r = self.KAUF
        w = laden.ware(self.ware)
        ui.tafel(ziel, r)
        SCHRIFT.zeichnen(ziel, "KAUFEN?", r.centerx, r.y + 12, K.C_AMBER, 2, 2, "mitte")
        kostet, hat = laden.preis(self.opt, self.ware), laden.guthaben(self.opt)
        bild = pygame.Rect(r.x + 20, r.y + 34, r.width - 40, 62)
        ui.kasten(ziel, bild, laden.stufe(self.ware)["farbe"], (20, 14, 11), 4)
        alt = ziel.get_clip()
        ziel.set_clip(bild.inflate(-2, -2))
        self.vorschau(ziel, self.ware, bild, self.zeit)
        ziel.set_clip(alt)
        rest = hat - kostet
        self._rechnung(ziel, r, r.y + 106, [
            (w["name"], laden.coins(kostet), K.C_CREAM),
            ("DEINE COINS", laden.coins(hat), K.C_MUTED),
            None,
            ("DANACH" if rest >= 0 else "ES FEHLEN", laden.coins(abs(rest)), K.C_TEAL if rest >= 0 else K.C_RED),
        ])

    # ---- Aufladen ----------------------------------------------------
    def _seite_aufladen(self, ziel) -> None:
        SCHRIFT.zeichnen(ziel, "COINS HOLEN", K.GAME_W // 2, 56, K.C_AMBER, 3, 2, "mitte")
        SCHRIFT.zeichnen(ziel, "WÄHLE EIN PAKET. BEZAHLT WIRD NICHTS - DIE KASSE IST NUR AUFGEMALT.", K.GAME_W // 2, 84,
                         K.C_MUTED, 1, 1, "mitte")
        zeilen = ("COINS BEKOMMST DU AUCH OHNE KASSE: FÜR JEDE ZU ENDE GESPIELTE RUNDE.",
                  "ES GIBT KEINE KARTE, KEIN KONTO UND KEINEN ANBIETER HINTER DIESER SEITE.")
        for i, z in enumerate(zeilen):
            SCHRIFT.zeichnen(ziel, z, K.GAME_W // 2, 266 + i * 12, K.C_MUTED, 1, 1, "mitte")

    def _seite_kasse(self, ziel) -> None:
        r = self.KASSE
        betrag, dazu = K.LADEN["aufladen"][self.betrag]
        ui.tafel(ziel, r)
        SCHRIFT.zeichnen(ziel, "BESTELLÜBERSICHT", r.centerx, r.y + 12, K.C_AMBER, 2, 2, "mitte")
        netto = int(round(betrag / 1.19))
        zeilen = [("COIN-PAKET", laden.coins(betrag), K.C_CREAM)]
        if dazu:
            zeilen.append(("BONUS OBENDRAUF", "+" + laden.coins(dazu), K.C_TEAL))
        zeilen += [None, ("NETTO", laden.geld(netto), K.C_MUTED), ("19 % MEHRWERTSTEUER", laden.geld(betrag - netto), K.C_MUTED),
                   ("GESAMT", laden.geld(betrag), K.C_CREAM), None, ("ZAHLUNGSART", "KEINE (DEMO)", K.C_AMBER)]
        y = self._rechnung(ziel, r, r.y + 38, zeilen)
        SCHRIFT.zeichnen(ziel, "HIER WIRD NACH KEINER KARTE UND KEINEM KONTO GEFRAGT.", r.centerx, y + 3, K.C_MUTED, 1, 1,
                         "mitte")

    def _seite_gutschein(self, ziel) -> None:
        r = self.GUTSCHEIN
        ui.tafel(ziel, r)
        SCHRIFT.zeichnen(ziel, "COINS KAUFEN GEHT NOCH NICHT", r.centerx, r.y + 14, K.C_AMBER, 2, 2, "mitte")
        y = r.y + 42
        for z in _umbrechen("DIESER SHOP IST EINE DEMO, DARUM WURDE AUCH NICHTS ABGEBUCHT. COINS VERDIENST DU, WENN DU "
                            "RUNDEN ZU ENDE SPIELST.", r.width - 50):
            SCHRIFT.zeichnen(ziel, z, r.centerx, y, K.C_MUTED, 1, 1, "mitte")
            y += 12
        SCHRIFT.zeichnen(ziel, "MÖCHTEST DU EINEN GUTSCHEINCODE EINGEBEN?", r.centerx, y + 12, K.C_CREAM, 1, 1, "mitte")
        SCHRIFT.zeichnen(ziel, "DEIN PAKET: " + laden.coins(laden.coin_paket(self.betrag)), r.centerx, y + 27, K.C_TEAL, 1, 1,
                         "mitte")
        if self.code_falsch:
            SCHRIFT.zeichnen(ziel, "DIESEN CODE GIBT ES NICHT." if self.code else "GIB ERST EINEN CODE EIN.", r.centerx,
                             r.bottom - 74, K.C_RED, 1, 1, "mitte")

    # ---- Ausgepackt --------------------------------------------------
    FALL = 0.75                                  # so lange faellt die Kapsel
    AUF = 1.45                                   # dann springt sie auf

    def _seite_ausgepackt(self, ziel) -> None:
        st = laden.stufe(self.ware)
        w = laden.ware(self.ware)
        t = self.seit
        mitte, boden = K.GAME_W // 2, 212
        seite = laden_kapsel(self.ware if w.get("art") == "kapsel" else laden.getragen(self.opt, "kapsel"))
        # Der Boden: ein Kreis aus Licht.
        pygame.draw.ellipse(ziel, (30, 22, 16), (mitte - 150, boden - 26, 300, 70))
        pygame.draw.ellipse(ziel, _misch((30, 22, 16), st["farbe"], 0.25), (mitte - 90, boden - 14, 180, 42))
        if t >= self.AUF:
            a = min(1.0, (t - self.AUF) / 0.5)
            weit = 1.0 - (1.0 - a) ** 3
            alt = ziel.get_clip()
            ziel.set_clip(pygame.Rect(0, 41, K.GAME_W, K.GAME_H - 41))
            for i in range(14):
                w0 = self.zeit * 0.25 + i * math.tau / 14
                p = (mitte, boden - 52)
                lang = 330 * weit
                pygame.draw.polygon(ziel, _misch((22, 16, 12), st["farbe"], 0.22),
                                    (p, (p[0] + math.cos(w0) * lang, p[1] + math.sin(w0) * lang),
                                     (p[0] + math.cos(w0 + 0.2) * lang, p[1] + math.sin(w0 + 0.2) * lang)))
            platz = pygame.Rect(0, 0, 220, 130)
            platz.center = (mitte, boden - 50 - int(8 * weit))
            self._schein(ziel, platz, st["farbe"], 0.8)
            if a > 0.25:
                self.vorschau(ziel, self.ware, platz, self.zeit, gross=True)
            ziel.set_clip(alt)
            if t < self.AUF + 0.12:
                ui.schleier(ziel, 0)
                blitz = pygame.Surface(ziel.get_size())
                blitz.fill(tuple(int(c * (1.0 - (t - self.AUF) / 0.12)) for c in st["farbe"]))
                ziel.blit(blitz, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
            if a >= 1.0:
                SCHRIFT.zeichnen(ziel, st["name"], mitte, 52, st["farbe"], 1, 3, "mitte")
                SCHRIFT.zeichnen(ziel, w["name"], mitte, 66, K.C_CREAM, 2, 2, "mitte")
                SCHRIFT.zeichnen(ziel, "GEHÖRT JETZT DIR", mitte, 272, K.C_TEAL, 1, 2, "mitte")
            return
        if t < self.FALL:
            u = t / self.FALL
            art_kapsel.fall(ziel, (mitte, boden), 1.0 - u ** 2, int(K.ABSPRUNG["laenge"]) * 2, seite, 40.0 * u, self.zeit,
                            [((mitte, boden), min(1.0, 1.0 - u ** 2 + 0.06 * j), 0.04 * j) for j in range(1, 9)],
                            hub_px=300.0, person=True, marke_an=False)
            return
        # Sie steckt im Boden und ruettelt, immer schneller.
        u = (t - self.FALL) / (self.AUF - self.FALL)
        wackel = math.sin(t * (30 + 40 * u)) * (1 + 2.5 * u)
        d, hoch = int(K.ABSPRUNG["laenge"]), int(K.ABSPRUNG["hoehe"])
        s = art_kapsel.zylinder(d, hoch, seite, int(t * 14) % 2 == 0, 40.0)
        s = pygame.transform.scale(s, (s.get_width() * 2, s.get_height() * 2))
        ziel.blit(s, s.get_rect(midbottom=(int(mitte + wackel), boden + 24)))
        for i in range(12):
            w0 = i * math.tau / 12
            weit = 34 + 90 * min(1.0, u * 1.6)
            rad = max(1, int(7 * (1 - u)))
            pygame.draw.circle(ziel, (92, 78, 60), (int(mitte + math.cos(w0) * weit), int(boden + 12 + math.sin(w0) * weit * 0.3)),
                               rad)


class Betrag(ui.Element):
    """Ein Coin-Paket auf der Seite COINS HOLEN."""

    def __init__(self, rect, seite, nr: int) -> None:
        super().__init__(rect, "betrag:%d" % nr)
        self.seite = seite
        self.nr = nr
        self.hell = 0.0

    def zeichnen(self, ziel) -> None:
        betrag, dazu = K.LADEN["aufladen"][self.nr]
        r = self.rect.move(0, -int(round(self.hell * 3)))
        ui.kasten(ziel, r, _misch(K.C_MUTED_DK, K.C_AMBER, 0.2 + 0.8 * self.hell), _misch((18, 13, 10), K.C_AMBER, 0.1 * self.hell), 5)
        # Stapel aus Muenzen, je groesser der Betrag, desto hoeher.
        hoch = 3 + self.nr * 3
        for s in range(1 + self.nr // 2):
            x = r.centerx + (s * 2 - self.nr // 2) * 11
            for j in range(hoch - s * 2):
                y = r.y + 70 - j * 4
                schwank = 1 if self.hell > 0.5 and (j + int(self.seite.zeit * 6)) % 5 == 0 else 0
                pygame.draw.ellipse(ziel, (112, 74, 22), (x - 10 + schwank, y, 20, 8))
                pygame.draw.ellipse(ziel, (236, 180, 66), (x - 10 + schwank, y - 2, 20, 8))
                pygame.draw.ellipse(ziel, (255, 220, 128), (x - 6 + schwank, y - 1, 12, 5), 1)
        SCHRIFT.zeichnen(ziel, laden.coins(betrag, False), r.centerx, r.y + 88, K.C_CREAM, 2, 1, "mitte")
        SCHRIFT.zeichnen(ziel, "COINS", r.centerx, r.y + 105, K.C_CREAM, 1, 1, "mitte")
        SCHRIFT.zeichnen(ziel, ("+%s BONUS" % laden.coins(dazu, False)) if dazu else "OHNE BONUS", r.centerx, r.y + 118,
                         K.C_TEAL if dazu else K.C_MUTED_DK, 1, 1, "mitte")
        SCHRIFT.zeichnen(ziel, laden.geld(betrag), r.centerx, r.y + 134, K.C_AMBER if self.hell > 0.5 else K.C_MUTED, 1, 1,
                         "mitte")


def laden_kapsel(lack: str) -> int:
    """Seite -1 mit dem Lack `lack` (kapsel.mit_lack)."""
    from . import kapsel
    return kapsel.mit_lack(-1, lack)


def _misch(a, b, t: float) -> tuple:
    return tuple(max(0, min(255, int(x + (y - x) * t))) for x, y in zip(a, b))
