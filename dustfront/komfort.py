"""
DUSTFRONT - Komfort im Gefecht (seit 0.34.227)
==============================================

Kleine Dinge, die einem das Spielen leichter machen (gewuenscht: "bisschen
Quality of Life"):

* **Markieren** (mittlere Maustaste oder B): setzt fuer das eigene Team ein
  Zeichen in die Welt, auf die Minikarte und, ausserhalb des Bildes, an den
  Rand - HIER, auf einem sichtbaren Gegner GEGNER, auf einem Fahrzeug dessen
  Namen. Je Spieler eines, `K.MARKE["dauer"]` s lang; noch einmal auf das eigene
  Zeichen nimmt es weg. Das Zeichen bleibt, wo es gesetzt wurde: es verraet,
  wo jemand **war**, und verfolgt ihn nicht.
* **Wer war das?** Wer liegt oder gefallen ist, liest, von wem, womit, wie
  weit weg der stand und wie viel Leben er noch hatte. Dazu ein Tipp.
* **Letzte Waffe** (LEERTASTE): zurueck zur Waffe von vorher.
* **Bildrate und Ping** (F3 oder EINSTELLUNGEN > SPIEL), und beim Gast ohne
  Zutun ein Hinweis, wenn vom Gastgeber nichts mehr kommt.

Netz: Zeichen in der Weltmeldung ("mz"), wer einen erwischt hat je Spieler
("ti"), die Bitte des Gasts ("t": "marke") und die Messung ("ping"/"pong").
"""

from __future__ import annotations

import math
import time

import pygame

from . import config as K, ui
from .font import SCHRIFT

FARBE_ORT = (255, 208, 96)
FARBE_FEIND = (255, 96, 72)
FARBE_WAGEN = (122, 214, 255)

# (Spielarten, leer fuer alle; Text). Geschweift: eine Taste, wie belegt.
TIPPS = (
    ((), "[{nahkampf}] SCHLÄGT ZU, OHNE DASS DU DIE WAFFE WECHSELST."),
    ((), "LANGE FEUERSTÖSSE STREUEN. KURZE TREFFEN."),
    ((), "DIE RECHTE MAUSTASTE KANN BEI JEDER WAFFE ETWAS ANDERES. PROBIER SIE AUS."),
    ((), "NACH EINEM DASH LÄDT ER SICH VON SELBST WIEDER AUF. HEB DIR EINEN AUF."),
    ((), "DAS MAUSRAD ZOOMT HERAUS. WER WEITER SIEHT, STIRBT SPÄTER."),
    ((), "MITTLERE MAUSTASTE ODER [{markieren}]: ZEIG DEINEM TEAM, WAS DU SIEHST."),
    ((), "[{waffe_zuletzt}] BRINGT DICH ZURÜCK ZUR WAFFE VON VORHER."),
    ((), "RAUCH VERDECKT DIE SICHT - AUCH DIE DER BOTS."),
    ((), "SANDSÄCKE, KISTEN UND MAUERN GEHEN KAPUTT. AUCH DEINE."),
    ((), "[{granate}] WIRFT EINE GRANATE, OHNE DASS DU SIE IN DIE HAND NIMMST."),
    ((), "LADE HINTER DECKUNG NACH, NICHT DAVOR."),
    ((), "[{faehigkeit}] NIMMT DIE FÄHIGKEIT DEINER KLASSE IN DIE HAND. LINKSKLICK LEGT SIE HIN."),
    ((), "DU BRENNST? INS WASSER. DAS LÖSCHT SOFORT."),
    (("pve", "pvpve", "stellung", "evakuierung", "ueberfall"),
     "LIEGT EINER, HILF IHM MIT [{nutzen}] AUF. MIT [{ziehen}] ZIEHST DU IHN ERST IN DECKUNG."),
    (("pve", "pvpve"), "DER BLÄHER PLATZT. LASS IHN NICHT NEBEN DIR STERBEN."),
    (("schlacht",), "TAB ÖFFNET DEN NACHSCHUB. PUNKTE GIBT ES FÜR ABSCHÜSSE UND FÜRS HELFEN."),
    (("schlacht",), "EIN PANZER OHNE INFANTERIE IST EIN SARG MIT KETTEN."),
    (("schlacht", "ueberfall"), "PANZER SIND VORN DICK UND HINTEN DÜNN. GEH AUSSEN HERUM."),
    (("stellung",), "MIT TAB BAUST DU SANDSÄCKE UND BESSERST DAS LAGER WIEDER AUS."),
    (("ueberfall",), "HÄLT DIE KOLONNE AN, SCHWÄRMT SIE AUS. SCHIESS NICHT ZU FRÜH."),
    (("ueberfall",), "NICHT ALLES ZÄHLT: ZERSTÖRT ZUERST DIE MARKIERTEN FAHRZEUGE."),
    (("mechkoenig",), "NUR WER IM MECH SITZT, SAMMELT PUNKTE. HOLT DIE ANDEREN HERAUS."),
    (("autoball",), "BLEIB HINTER DEM BALL. BOOST HEBST DU DIR FÜR DEN SCHUSS AUF."),
    (("konvoi",), "DER WAGEN FÄHRT NUR, WENN JEMAND VON ROT DABEI IST UND NIEMAND VON BLAU."),
    (("huegel",), "DER KREIS ZÄHLT FÜR DAS TEAM MIT MEHR LEUTEN DARIN. BEI GLEICHSTAND FÜR KEINES."),
    (("sturmlandung",), "IN DER KAPSEL KANNST DU LENKEN. LANDE NICHT, WO ALLE LANDEN."),
    (("evakuierung",), "DER HELI WARTET NICHT EWIG. SEID IN DER NÄHE, WENN ER KOMMT."),
    (("versus",), "EIN LEBEN JE RUNDE. WER WARTEN KANN, LEBT LÄNGER."),
)


def urheber_name(wer) -> str:
    """Wie der heisst, der einen erwischt hat: Spieler, Zombie oder Boss."""
    art = getattr(wer, "art", "")
    for tafel in (K.GEGNER, K.BOSSE):
        if art in tafel and not hasattr(wer, "abschuesse"):
            return str(tafel[art].get("name", art)).upper()
    return str(getattr(wer, "name", "") or "").upper()


class KomfortTeil:
    """Mixin fuer `Gefecht`."""

    marken: tuple = ()

    # ---- Der Mauszeiger --------------------------------------------------------
    def zielt_mit_maus(self) -> bool:
        """Ist die Maus gerade das Visier? Dann ist der Zeiger ein Fadenkreuz
        (zeiger.py). In jedem Menue und auf jeder Karte ist sie ein Pfeil."""
        ich = self.ich
        return not (ich is None or self.pausiert or self.vorbei or not ich.lebt or ich.am_boden
                    or getattr(self, "belohnung_offen", False) or getattr(self, "einstieg_offen", False)
                    or getattr(self, "spawner_offen", False) or self._admin_zeile is not None
                    or self.versionsfehler is not None or getattr(self, "_start_bald", None) is not None)

    # ---- Je Schritt ------------------------------------------------------------
    def komfort_schritt(self, dt: float) -> None:
        ich = self.ich
        if ich is not None and ich.lebt:
            jetzt = ich.waffe_name
            alt = self.__dict__.get("_waffe_jetzt")
            if jetzt != alt:
                if alt is not None:
                    self._waffe_davor = alt
                self._waffe_jetzt = jetzt
        if self.marken:
            for m in self.marken:
                m["rest"] -= dt
            self.marken = tuple(m for m in self.marken if m["rest"] > 0.0)
        if not self.ist_gastgeber and self.gast is not None:
            jetzt = time.monotonic()
            if jetzt - self.__dict__.get("_ping_ab", 0.0) >= K.KOMFORT["ping_takt"]:
                self._ping_ab = jetzt
                self.gast.senden({"t": "ping", "v": int(jetzt * 1000.0) % 1000000000})

    def ping_antwort(self, wert) -> None:
        try:
            hin = (int(time.monotonic() * 1000.0) % 1000000000) - int(wert)
        except (TypeError, ValueError):
            return
        if 0 <= hin < 20000:
            alt = self.__dict__.get("ping_ms")
            self.ping_ms = float(hin) if alt is None else alt + (hin - alt) * 0.3

    def komfort_post(self, post: list) -> list:
        """Beim Gast, vor dem Puffer: der haelt Meldungen kurz zurueck, damit
        alles fluessig aussieht - den Ping wuerde das verfaelschen."""
        if post:
            self._post_zuletzt = time.monotonic()
        rest = []
        for n in post:
            if isinstance(n, dict) and n.get("t") == "pong":
                self.ping_antwort(n.get("v"))
            else:
                rest.append(n)
        return rest

    # ---- Rueckfrage im Pausenmenue ----------------------------------------------
    def _geht_verloren(self, schluessel: str) -> bool:
        """Kostet dieser Eintrag jemanden die laufende Runde?"""
        if schluessel in ("raus", "lobby", "neu"):
            return not self.in_lobby and not self.vorbei
        if schluessel == "beenden":
            gaeste = self.ist_gastgeber and any(
                k is not self.ich and not k.ist_bot for k in self.kaempfer.values())
            return gaeste or (not self.in_lobby and not self.vorbei)
        return False

    def menue_fragt(self, schluessel: str) -> bool:
        was, ab = self.__dict__.get("_frage", ("", -99.0))
        return was == schluessel and self._zeit - ab <= K.KOMFORT["frage"]

    def menue_sicher(self, schluessel: str) -> bool:
        """True, wenn der Eintrag jetzt wirken darf."""
        if not self._geht_verloren(schluessel) or self.menue_fragt(schluessel):
            self._frage = ("", -99.0)
            return True
        self._frage = (schluessel, self._zeit)
        return False

    # ---- Letzte Waffe ----------------------------------------------------------
    def waffe_zuletzt(self) -> None:
        ich = self.ich
        davor = self.__dict__.get("_waffe_davor")
        if ich is None or not ich.lebt or davor not in ich.waffen or davor == ich.waffe_name:
            return
        ziel = ich.waffen.index(davor)
        self.werkzeug_weglegen()
        self._waffe_wunsch = ziel
        if self.gruppen_hotbar:
            self._waffe_soll = (ziel, self._zeit)

    # ---- Markieren -------------------------------------------------------------
    def markieren_druck(self) -> None:
        """Beim Spieler selbst: dort, wo die Maus ist."""
        if self.ich is None or self.in_lobby or self.vorbei or self.pausiert:
            return
        ort = self.app.eingabe.ziel_welt(self.kamera, self.ich.pos)
        if self.ist_gastgeber:
            self.marke_setzen(self.ich, ort.x, ort.y, self.blick)
        elif self.gast is not None:
            self.gast.senden({"t": "marke", "x": round(ort.x, 1), "y": round(ort.y, 1), "e": int(self.blick)})

    def marke_setzen(self, k, x, y, ebene) -> bool:
        """Beim Gastgeber: ein Zeichen von `k`. Was darunter liegt, sagt der
        Gastgeber - ein Gegner nur, wenn `k` ihn wirklich sehen kann."""
        M = K.MARKE
        try:
            ort, ebene = pygame.Vector2(float(x), float(y)), int(ebene)
        except (TypeError, ValueError):
            return False
        if not (math.isfinite(ort.x) and math.isfinite(ort.y)) or not 0 <= ebene < len(self.welt.ebenen):
            return False
        e = self.welt.ebene(ebene)
        if not (0 <= ort.x <= e.pixel_breite and 0 <= ort.y <= e.pixel_hoehe):
            return False
        if self._zeit - k.__dict__.get("_marke_ab", -9.0) < M["takt"]:
            return False
        k._marke_ab = self._zeit
        alt = [m for m in self.marken if m["von"] == k.nummer]
        andere = tuple(m for m in self.marken if m["von"] != k.nummer)
        if alt and alt[0]["pos"].distance_to(ort) <= M["greifen"]:
            self.marken = andere                 # noch einmal darauf: weg damit
            return True
        art, name = "ort", ""
        nah = M["greifen"]
        # Ein Mitspieler steht in beiden Listen, ein Wagen in zweien - egal,
        # es zaehlt der naechste.
        for w in list(self.kaempfer.values()) + list(self.welt.wesen) + list(self.fahrzeuge):
            if w is k or w is k.fahrzeug or getattr(w, "ebene", 0) != ebene \
                    or getattr(w, "kaputt", False) or not getattr(w, "lebt", True):
                continue
            wagen = bool(getattr(w, "ist_fahrzeug", False))
            seite = getattr(w, "fraktion", "")
            if not wagen and (seite == k.fraktion or not hasattr(w, "max_leben")
                              or not getattr(w, "trefferbar", True)):
                continue
            weit = w.pos.distance_to(ort) - (getattr(w, "radius", 0.0) if wagen else 0.0)
            if weit > nah or k.pos.distance_to(w.pos) > M["sicht"] \
                    or not self.welt.sicht_frei(k.pos, w.pos, ebene):
                continue
            nah, art, name = weit, "wagen" if wagen else "feind", self.marke_name(w)
            treffer = pygame.Vector2(w.pos)
        if art != "ort":
            ort = treffer
        # Auf ganze Pixel, wie es der Gast gemeldet bekommt (seit 0.34.235):
        # sonst stand das Zeichen dort um einen Pixel daneben.
        ort = pygame.Vector2(round(ort.x), round(ort.y))
        self.marken = andere + (dict(von=k.nummer, team=k.team, fraktion=k.fraktion, pos=ort, ebene=ebene,
                                     art=art, name=name[:16], rest=M["dauer"]),)
        self._marke_klang(k.nummer)
        return True

    @staticmethod
    def marke_name(w) -> str:
        """Was am Zeichen steht. Bei Spielern und Bots nur GEGNER: der Name
        eines Gegners ist etwas, das man sonst nirgends erfaehrt."""
        if getattr(w, "ist_fahrzeug", False):
            return str((getattr(w, "werte", None) or {}).get("name", "FAHRZEUG")).upper()
        return "GEGNER" if hasattr(w, "abschuesse") else urheber_name(w)

    def _marke_meine(self, m) -> bool:
        """Von mir oder aus meinem Team?"""
        ich = self.ich
        return ich is not None and (m["von"] == ich.nummer or (m["fraktion"] == ich.fraktion))

    def _marke_klang(self, von: int) -> None:
        for m in self.marken:
            if m["von"] == von and self._marke_meine(m):
                self.app.klaenge.spielen("erfasst", 0.35)

    def marken_meldung(self) -> list:
        return [[m["von"], round(m["pos"].x), round(m["pos"].y), m["ebene"], m["art"], m["name"],
                 round(m["rest"], 1), m["fraktion"]] for m in self.marken]

    def marken_uebernehmen(self, eintraege) -> None:
        alt = {(m["von"], round(m["pos"].x), round(m["pos"].y)) for m in self.marken}
        neu = []
        for e in eintraege or ():
            try:
                neu.append(dict(von=int(e[0]), pos=pygame.Vector2(float(e[1]), float(e[2])), ebene=int(e[3]),
                                art=str(e[4]), name=str(e[5])[:16], rest=float(e[6]), fraktion=str(e[7]), team=-1))
            except (TypeError, ValueError, IndexError):
                continue
        self.marken = tuple(neu)
        for m in neu:
            if (m["von"], round(m["pos"].x), round(m["pos"].y)) not in alt:
                self._marke_klang(m["von"])

    def marken_sichtbar(self) -> list:
        return [m for m in self.marken if self._marke_meine(m)]

    def marken_zeichnen(self, ziel) -> None:
        from .anzeige import RAND_OBEN, RAND_UNTEN
        for m in self.marken_sichtbar():
            farbe = {"feind": FARBE_FEIND, "wagen": FARBE_WAGEN}.get(m["art"], FARBE_ORT)
            p = self.kamera.zu_bild(m["pos"])
            oben, unten, rand = RAND_OBEN + 14, K.GAME_H - RAND_UNTEN, 18
            innen = pygame.Vector2(max(rand, min(K.GAME_W - rand, p.x)), max(oben, min(unten, p.y)))
            im_bild = innen.distance_to(p) < 1.0
            if self.marken and m["rest"] < 1.0 and int(m["rest"] * 10) % 2:
                continue                         # zum Schluss blinkt es aus
            x, y = int(innen.x), int(innen.y)
            if im_bild:
                y -= 12 + int(2 * math.sin(self._zeit * 5.0))
                pygame.draw.polygon(ziel, (16, 11, 8), [(x - 6, y - 7), (x + 6, y - 7), (x, y + 3)])
                pygame.draw.polygon(ziel, farbe, [(x - 4, y - 6), (x + 4, y - 6), (x, y + 1)])
            else:
                w = math.degrees(math.atan2(p.y - innen.y, p.x - innen.x))
                ecken = [pygame.Vector2(d).rotate(w) + (x, y) for d in ((7, 0), (-4, 5), (-4, -5))]
                pygame.draw.polygon(ziel, (16, 11, 8), [(e.x + 1, e.y + 1) for e in ecken])
                pygame.draw.polygon(ziel, farbe, ecken)
            von = self.kaempfer.get(m["von"])
            meter = int(self.ich.pos.distance_to(m["pos"]) / K.TILE)
            text = "%s %d M" % (m["name"] or "HIER", meter)
            if m["ebene"] != self.blick:
                text += " E%d" % m["ebene"]
            tx = max(4 + SCHRIFT.breite(text) // 2, min(K.GAME_W - 4 - SCHRIFT.breite(text) // 2, x))
            ty = y - 17 if im_bild else (y + 9 if y < K.GAME_H / 2 else y - 16)
            SCHRIFT.zeichnen(ziel, text, tx, ty, farbe, 1, ausrichtung="mitte", schatten=(16, 11, 8))
            if von is not None and von is not self.ich and im_bild:
                SCHRIFT.zeichnen(ziel, von.name.upper(), tx, ty - 9, K.C_MUTED, 1, ausrichtung="mitte",
                                 schatten=(16, 11, 8))

    # ---- Wer war das? ----------------------------------------------------------
    def tod_merken(self, k, wer) -> None:
        """Beim Gastgeber: wer `k` umgeworfen oder erledigt hat."""
        wer = getattr(wer, "von", wer)
        if wer is None:
            return                   # verblutet oder aufgegeben: es bleibt, wer ihn umgeworfen hat
        if wer is k:
            k.tod_info = ["", "", 0, 0]
            return
        waffe = k.toeter_waffe
        waffe = str(K.WAFFEN.get(waffe, {}).get("name", "") or "").upper() if waffe else ""
        ort = getattr(wer, "pos", None)
        k.tod_info = [urheber_name(wer)[:20], waffe[:24],
                      int(k.pos.distance_to(ort) / K.TILE) if ort is not None else 0,
                      int(math.ceil(max(0.0, getattr(wer, "leben", 0.0)))) if getattr(wer, "lebt", False)
                      and not getattr(wer, "am_boden", False) else 0]

    def tod_info_fuehren(self) -> None:
        """Einmal je Schritt beim Gastgeber: wer frisch liegt, bekommt sie, wer
        wieder steht, verliert sie. Den Tod selbst merkt `_tote_abrechnen`."""
        for k in self.kaempfer.values():
            if getattr(k, "ist_bot", False):
                continue
            if k.am_boden:
                if not k.__dict__.get("_tod_liegt"):
                    k._tod_liegt = True
                    self.tod_merken(k, k.toeter)
            elif k.lebt:
                k._tod_liegt = False
                k.tod_info = None

    @staticmethod
    def tod_info_lesen(roh):
        """Aus der Weltmeldung, None wenn nichts (oder Unsinn) da ist."""
        if not isinstance(roh, list) or len(roh) != 4:
            return None
        try:
            return [str(roh[0])[:20], str(roh[1])[:24], int(roh[2]), int(roh[3])]
        except (TypeError, ValueError):
            return None

    def tod_zeile(self) -> str:
        """"ERWISCHT VON NICOLAS - STURMGEWEHR - 23 M", leer ohne Angabe."""
        info = getattr(self.ich, "tod_info", None) if self.ich is not None else None
        if not info:
            return ""
        name, waffe, meter, _leben = info
        if not name:
            return "DAS WARST DU SELBST"
        return "ERWISCHT VON %s" % name + (" - %s" % waffe if waffe else "") + (" - %d M" % meter if meter > 0 else "")

    def tod_leben(self) -> str:
        info = getattr(self.ich, "tod_info", None) if self.ich is not None else None
        if not info or not info[0] or info[3] <= 0:
            return ""
        return "HAT NOCH %d LEBEN" % info[3]

    def tipp(self) -> str:
        """Ein Tipp fuers Warten: je Tod ein anderer, passend zur Spielart."""
        passend = [t for arten, t in TIPPS if (not arten or self.modus in arten)
                   and ("{faehigkeit}" not in t or getattr(self, "faehigkeiten_an", False))]
        # Die der Spielart zuerst: sie helfen hier am meisten.
        passend.sort(key=lambda t: not any(t == b and a for a, b in TIPPS))
        tode = max(0, int(getattr(self.ich, "tode", 0)) - 1)
        text = passend[tode % len(passend)]
        for aktion in ("nahkampf", "markieren", "waffe_zuletzt", "granate", "faehigkeit", "nutzen", "ziehen"):
            text = text.replace("{%s}" % aktion, self._tastenname(aktion))
        return "TIPP: " + text

    # ---- Bildrate, Ping, Leitung ----------------------------------------------
    def leistung_zeichnen(self, ziel) -> None:
        still = self.leitung_still()
        if still >= K.KOMFORT["leitung_still"]:
            text = "KEINE VERBINDUNG ZUM GASTGEBER - SEIT %d S" % int(still)
            r = pygame.Rect((K.GAME_W - SCHRIFT.breite(text) - 16) // 2, 60, SCHRIFT.breite(text) + 16, 15)
            ui.kasten(ziel, r, K.C_RED, (11, 8, 6), 3)
            SCHRIFT.zeichnen(ziel, text, r.centerx, r.y + 4, K.C_RED, 1, ausrichtung="mitte")
        if not (self.app.opt["leistung_zeigen"] or getattr(self.app, "debug", False)):
            return
        text = "%d FPS" % int(round(getattr(self.app, "fps", 0.0)))
        if getattr(self.app, "grafik", None) is not None:
            # Wer hat dieses Bild gezeichnet (gl_flaeche.py)?
            text += "  OPENGL" if hasattr(ziel, "schleier") else "  PROZESSOR"
        elif getattr(self.app, "grafik_grund", ""):
            text += "  OPENGL: " + self.app.grafik_grund
        if not self.ist_gastgeber:
            ping = self.__dict__.get("ping_ms")
            text += "  PING %s" % ("%d" % ping if ping is not None else "...")
        SCHRIFT.zeichnen(ziel, text, K.GAME_W - 32, 10, K.C_MUTED, 1, ausrichtung="rechts", schatten=(16, 11, 8))

    def leitung_still(self) -> float:
        """Sekunden, seit vom Gastgeber nichts mehr kam (beim Gast)."""
        if self.ist_gastgeber or self.vorbei:
            return 0.0
        zuletzt = self.__dict__.get("_post_zuletzt")
        return time.monotonic() - zuletzt if zuletzt is not None else 0.0
