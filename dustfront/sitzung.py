"""
DUSTFRONT - Von Lobby zu Lobby
==============================

Bis 0.31 gab es zwei Starter, LAN-GASTGEBER und LAN-GAST, und beide fragten
im Terminal nach Name, Adresse und Kennwort. Wer eine Runde verliess, war
draussen - das Fenster ging zu.

Seit 0.32 gibt es nur noch einen Weg hinein: **jeder startet in seiner
eigenen Lobby.** Von dort tritt man den Lobbys der anderen im selben Netz
bei (lan.py findet sie), und wer eine fremde Runde verlaesst - von selbst,
weil der Gastgeber aufhoert oder weil er abgewiesen wurde -, landet wieder
in seiner eigenen Lobby statt vor dem Desktop.

Hier steht nur das Umsteigen. Die Lobby selbst ist das Gefecht mit
`lobby=True` (lobby.py), die Suche ist `LobbySuche` weiter unten.

GRUND fuer "erst verbinden, dann umsteigen": Ein Beitritt, der scheitert
(falsche Adresse, Gastgeber weg), darf einen nicht aus der eigenen Lobby
werfen. Darum wird die neue Verbindung aufgebaut, **bevor** die alte
Szene verlassen wird, und nur wenn sie steht, wird umgestiegen.
"""

from __future__ import annotations

import time

import pygame

from . import config as K
from . import lan
from . import netz
from . import online
from . import plattform
from . import serverliste
from . import ui
from .font import SCHRIFT
from .menues import Menue, _mitte


def _eigene_standardrunde(app) -> dict:
    """Die gespeicherte eigene Standardrunde (seit 0.34.138), oder {}."""
    try:
        return dict(app.opt["eigene_standardrunde"] or {})
    except (KeyError, TypeError, AttributeError):
        return {}


def spielername(app) -> str:
    """Wie man in Lobbys heisst.

    Angemeldet der Kontoname - unter dem stehen auch die Zahlen. Sonst der
    Name aus der Lobbysuche, und ganz ohne alles SPIELER.
    """
    try:
        konto = getattr(app, "konto", None)
    except Exception:                           # noqa: BLE001
        konto = None
    if konto is not None and getattr(konto, "angemeldet", False):
        return netz.name_saeubern(konto.name)
    eigen = ""
    try:
        eigen = str(app.opt["spielername"] or "")
    except (KeyError, TypeError, AttributeError):
        pass
    sauber = netz.name_saeubern(eigen) if eigen.strip() else ""
    if sauber:
        return sauber
    # GRUND fuer die Zahl: Ohne sie hiesse jede Lobby im Netz SPIELER, und
    # in der Liste stuende fuenfmal dasselbe. Das Ende der eigenen Adresse
    # ist im Heimnetz eindeutig und bleibt meist ueber Tage gleich.
    ende = netz.eigene_adresse().rsplit(".", 1)[-1]
    return netz.name_saeubern("SPIELER" + (ende if ende.isdigit() else ""))


def eigene_lobby(app, hinweis: str = "", headless_port: int | None = None):
    """Eine eigene Lobby aufmachen und in sie wechseln.

    Gibt das neue Gefecht zurueck, oder None, wenn kein Port frei war.
    Der Port wandert: ist 50505 belegt (ein zweites Fenster auf demselben
    Rechner), wird der naechste genommen. `headless_port` legt ihn fest -
    nur fuer die Pruefungen, die ihre Ports selbst verteilen.
    """
    from .mehrspieler import Gefecht

    erster = int(headless_port or K.NETZ["port"])
    wirt = None
    # Seit 0.34.13 lauscht die eigene Lobby nur auf 127.0.0.1, ausser
    # IM LAN SICHTBAR ist an: so fragt die Windows-Firewall nie nach. Von
    # aussen kommt man ueber den Online-Code herein (online.py).
    lan_an = _wahl(app, "lan_offen")
    ports = [erster + i for i in range(1 if headless_port else K.NETZ["port_versuche"])]
    alt = online.abgestellter_port()
    if alt in ports:
        # Zuerst der Port, zu dem der letzte Code noch fuehrt (seit 0.34.254).
        ports.remove(alt)
        ports.insert(0, alt)
    for port in ports:
        try:
            wirt = netz.Gastgeber(port, nur_lokal=not lan_an)
            break
        except OSError:
            continue
    if wirt is None:
        return None
    # Die Pruefungen (headless_port) starten keinen Tunnel von selbst -
    # sie sollen nicht davon abhaengen, ob irgendwo ein cloudflared liegt.
    if _wahl(app, "online_lobby") and not headless_port:
        wirt.tunnel_setzen(True)
    from . import regeln as R
    # Geplant ist zuerst die Standardrunde (K.STANDARDRUNDE): wer neu ist,
    # drueckt START und spielt etwas Vernuenftiges.
    g = Gefecht(app, spielername(app), gastgeber=wirt, lobby=True,
                ansagen=True, heimkehr=True,
                regeln=R.meine_standardrunde(_eigene_standardrunde(app)))
    app.ersetzen(g)
    if hinweis:
        g.melden(hinweis, 6.0)
    # Fehlt cloudflared noch, wird es jetzt geladen - mit Ladebild (0.34.150).
    from .ladebild import zeigen_wenn_noetig
    zeigen_wenn_noetig(app)
    return g


def _wahl(app, name: str) -> bool:
    """Eine Einstellung, und ihre Vorgabe, wenn es keine gibt."""
    from .einstellungen import VORGABE
    try:
        return bool(app.opt[name])
    except (KeyError, TypeError, AttributeError):
        return bool(VORGABE.get(name))


def beitreten(app, adresse: str, passwort: str = "", zugang=None,
              anzeige: str = "") -> str:
    """Einer fremden Lobby beitreten. Gibt "" zurueck oder den Grund.

    Scheitert schon die Verbindung, bleibt alles, wie es war. Was danach
    noch schiefgehen kann - falsches Kennwort, falsche Version, die Lobby
    ist voll -, sagt der Gastgeber; dann geht es von selbst zurueck in die
    eigene Lobby (Gefecht.heim).
    """
    from .mehrspieler import Gefecht

    gast = netz.Gast(adresse, zugang=zugang)
    if not gast.offen:
        gast.schliessen()
        return gast.fehler or "KEINE VERBINDUNG"
    g = Gefecht(app, spielername(app), gast=gast, passwort=passwort,
                heimkehr=True)
    g.wohin = anzeige or adresse
    app.ersetzen(g)
    return ""


def fehler_kurz(text: str) -> str:
    """Eine Socket-Meldung so kurz, dass sie in eine Zeile passt."""
    t = (text or "").upper()
    if "REFUSED" in t or "10061" in t or "111" in t:
        return "DORT IST KEINE LOBBY OFFEN"
    if "TIMED OUT" in t or "10060" in t or "TIMEOUT" in t:
        return "KEINE ANTWORT - FALSCHE ADRESSE?"
    if "UNREACHABLE" in t or "10065" in t or "10051" in t:
        return "ADRESSE NICHT ERREICHBAR"
    if "NAME" in t or "11001" in t or "GETADDRINFO" in t:
        return "ADRESSE UNBEKANNT"
    return t[:40] or "KEINE VERBINDUNG"


# ══════════════════════════════════════════════════════════════════
# Die Liste der Lobbys im Netz
# ══════════════════════════════════════════════════════════════════

ZEILEN = 6          # so viele Lobbys stehen auf einmal da


class LobbyZeile(ui.Knopf):
    """Eine gefundene Lobby: Name links, dann Spieler, Spielart, Kennwort.

    In Spalten statt als ein zentrierter Satz - sonst springen die Zahlen
    von Zeile zu Zeile hin und her, und man liest schlecht ab, wo Platz ist.
    """

    def __init__(self, rect, eintrag: dict, grund: str = "") -> None:
        super().__init__(rect, eintrag["name"], "lobby:%s" % eintrag["adresse"],
                         gesperrt=bool(grund))
        self.eintrag = eintrag
        self.grund = grund

    def zeichnen(self, ziel) -> None:
        z = self.zustand()
        rahmen, fuellung, schrift = ui.ZUSTAND_FARBEN[z]
        r = self.rect
        ui.kasten(ziel, r, rahmen, fuellung, 4)
        if z == ui.UEBER:
            pygame.draw.rect(ziel, K.C_ORANGE, (r.x, r.y + 3, 2, r.height - 6))
        e = self.eintrag
        y = r.centery - 3
        SCHRIFT.zeichnen(ziel, e["name"], r.x + 10, y, schrift, 1)
        if self.grund:
            SCHRIFT.zeichnen(ziel, self.grund, r.x + 110, y, K.C_RED, 1)
            return
        SCHRIFT.zeichnen(ziel, "%d/%d" % (e["spieler"], e["hoechstens"]),
                         r.x + 110, y, schrift, 1)
        art = "IN DER LOBBY" if e["lobby"] else (e["modus"] or "RUNDE")
        if not e["lobby"] and e["karte"]:
            art += " - " + e["karte"]
        SCHRIFT.zeichnen(ziel, ui.kuerzen(art, 190), r.x + 150, y,
                         K.C_TEAL if e["lobby"] else K.C_AMBER, 1)
        rechts = r.right - 10
        if e.get("online"):
            # Aus der Serverliste (seit 0.34.155), nicht aus dem eigenen Netz.
            SCHRIFT.zeichnen(ziel, "ONLINE", rechts, y, K.C_TEAL, 1, 1, "rechts")
            rechts -= 44
        if e["passwort"]:
            SCHRIFT.zeichnen(ziel, "KENNWORT", rechts, y, K.C_MUTED, 1,
                             1, "rechts")


class LobbySuche(Menue):
    """Lobbys im eigenen Netz, zum Anklicken. Darunter die Adresse von Hand.

    Liegt als Szene ueber der eigenen Lobby wie die Ausruestung: die Lobby
    laeuft darunter weiter (Gefecht.weiterlaufen), Gaeste, die schon da
    sind, fliegen also nicht hinaus, nur weil man sich umsieht.
    """

    titel = "LOBBY BEITRETEN"

    def __init__(self, app, gefecht=None) -> None:
        # Nur ein Gefecht taugt als Lobby darunter (seit 0.34.156): kam
        # etwas anderes (das Ladebild), stuerzte die Suche ab.
        from .mehrspieler import Gefecht
        self.gefecht = gefecht if isinstance(gefecht, Gefecht) else None
        self.tafel = _mitte(440, 300)
        eigen = getattr(gefecht, "ansager", None)
        # Im LAN gesucht wird nur, wenn IM LAN SICHTBAR an ist (seit
        # 0.34.13): die Antworten kommen ueber eine UDP-Steckdose herein,
        # und auch die kann unter Windows die Firewall-Abfrage ausloesen.
        self.sucher = (lan.Sucher(ohne=eigen.kennung if eigen is not None else "")
                       if _wahl(app, "lan_offen") else None)
        # Die Serverliste (seit 0.34.155): alle Lobbys mit Online-Code, die
        # aushaengen - immer, sie braucht keine Firewall-Abfrage.
        eigener_code = ""
        if gefecht is not None and getattr(gefecht, "ist_gastgeber", False):
            eigener_code = getattr(gefecht.gastgeber, "code", "") or ""
        self.online = serverliste.Suche(app, ohne_code=eigener_code)
        self._stand = None          # woran die Liste zuletzt gebaut wurde
        self.tippt = -1             # welches Textfeld dran ist, -1 = keines
        self._verbinde: tuple[str, str] | None = None
        self._verbinde_bild = 0
        # Beitritt ueber einen Online-Code: der Zugang braucht ein paar
        # Sekunden, bis er steht. So lange laeuft das Bild weiter.
        self._zugang = None
        self._zugang_wort = ""
        self.blatt = 0
        super().__init__(app)
        self._code_vorschlagen(eigener_code)

    def _code_vorschlagen(self, eigener: str) -> None:
        """Den Code schon eintragen (seit 0.34.227): den aus der
        Zwischenablage - meist hat ihn einem gerade jemand geschickt -, sonst
        den von vorhin, falls man wieder zu denselben Leuten will. Auf iOS nur
        den zweiten: dort fragt das System bei jedem Blick in die Ablage nach."""
        o = self.app.opt
        code, woher = "", ""
        if not plattform.IOS:
            ablage = online.einfuegen()
            # Nur mit Bindestrich, so kopiert ihn das Spiel: "schneesturm" in der
            # Ablage ist ein Wort und kein Code (beim Tippen geht beides).
            code = online.code_lesen(ablage) if "-" in ablage else ""
            woher = "CODE AUS DER ZWISCHENABLAGE EINGETRAGEN"
        if not code or code == eigener:
            jung = 0 <= time.time() - int(o["letzter_code_zeit"] or 0) <= K.KOMFORT["code_gilt"]
            code = online.code_lesen(str(o["letzter_code"] or "")) if jung else ""
            woher = "DER CODE VOM LETZTEN MAL IST EINGETRAGEN"
        if not code or code == eigener:
            return
        for f in self.felder:
            if f.name == "adresse" and not f.wert:
                f.wert = online.anzeige(code).lower()
                self.sagen(woher, 6.0)

    # ---- Aufbau -------------------------------------------------------
    def _liste(self) -> list[dict]:
        """Erst die Lobbys im eigenen Netz, dann die aus der Serverliste."""
        lan_liste = self.sucher.liste() if self.sucher is not None else []
        online_liste = self.online.liste() if getattr(self, "online", None) is not None else []
        return lan_liste + online_liste

    def aufbauen(self) -> None:
        r = self.tafel
        alt = {f.name: f.wert for f in getattr(self, "elemente", [])
               if isinstance(f, ui.Textfeld)}
        bx, bw = r.x + 18, r.width - 36
        y = r.y + 44
        liste = self._liste()
        self.blatt = max(0, min(self.blatt, max(0, (len(liste) - 1) // ZEILEN)))
        neu: list[ui.Element] = []
        for i, e in enumerate(liste[self.blatt * ZEILEN:(self.blatt + 1) * ZEILEN]):
            grund = ""
            if e["version"] != K.VERSION:
                grund = "VERSION %s" % (e["version"] or "ALT")
            elif e["spieler"] >= e["hoechstens"]:
                grund = "VOLL"
            neu.append(LobbyZeile((bx, y + i * 22, bw, 19), e, grund))
        # Darunter eine Zeile fuer den Stand der Serverliste (seit 0.34.155).
        y = r.y + 44 + ZEILEN * 22 + 14
        konto = self.app._konto
        angemeldet = konto is not None and konto.angemeldet
        neu.append(ui.Textfeld((bx, y, bw - 96, 17), "CODE", "adresse",
                               wert=alt.get("adresse", ""), laenge=72,
                               label_breite=70,
                               erlaubt=lambda c: c.isalnum() or c in ".:-/ "))
        neu.append(ui.Knopf((bx + bw - 90, y, 90, 17), "BEITRETEN", "hand"))
        neu.append(ui.Textfeld((bx, y + 21, bw - 96, 17), "KENNWORT", "wort",
                               wert=alt.get("wort", ""), verdeckt=True,
                               laenge=K.NETZ["passwortlaenge"], label_breite=70))
        if not angemeldet:
            neu.append(ui.Textfeld(
                (bx, y + 42, bw - 96, 17), "DEIN NAME", "name",
                wert=alt.get("name", str(self.app.opt["spielername"] or "")),
                laenge=K.NETZ["namenslaenge"], label_breite=70,
                erlaubt=lambda c: c.isalnum() or c in "-_"))
        neu.append(ui.Knopf((bx + bw - 90, y + 42, 90, 17), "ZURÜCK", "zurueck"))
        g = self.gefecht
        if g is not None and g.ist_gastgeber and g.gastgeber.tunnel is not None:
            neu.append(ui.Knopf((bx + bw - 90, r.y + 24, 90, 15), "KOPIEREN",
                                "kopieren"))
        self.elemente = neu
        felder = self.felder
        for j, f in enumerate(felder):
            f.aktiv = (j == self.tippt)
        self.wahl = min(self.wahl, len(self.elemente) - 1)

    @property
    def felder(self) -> list:
        return [e for e in self.elemente if isinstance(e, ui.Textfeld)]

    def _wert(self, name: str) -> str:
        for f in self.felder:
            if f.name == name:
                return f.wert
        return ""

    def _feld_setzen(self, i: int) -> None:
        felder = self.felder
        self.tippt = (i % len(felder)) if (felder and i >= 0) else -1
        for j, f in enumerate(felder):
            f.aktiv = (j == self.tippt)

    # ---- Ablauf -------------------------------------------------------
    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        for f in self.felder:
            f.schritt(dt)
        if self.sucher is not None:
            self.sucher.schritt(dt)
        if self.online is not None:
            self.online.schritt(dt)
        self._zugang_fuehren()
        stand = tuple((e["adresse"], e["spieler"], e["lobby"], e["modus"],
                       e["version"], e["passwort"]) for e in self._liste())
        if stand != self._stand:
            self._stand = stand
            self.aufbauen()
        if self._verbinde is not None:
            # Erst ein Bild "VERBINDE ..." zeigen, dann verbinden: der
            # Versuch kann bis zu K.NETZ["wartezeit"] Sekunden dauern, und
            # ein stehendes Bild ohne Erklaerung sieht wie ein Absturz aus.
            self._verbinde_bild += 1
            if self._verbinde_bild >= 2:
                adresse, wort = self._verbinde
                self._verbinde = None
                self._name_merken()
                grund = beitreten(self.app, adresse, wort)
                if grund:
                    self.sagen("KEINE VERBINDUNG: %s" % fehler_kurz(grund), 4.0)

    def _zugang_fuehren(self) -> None:
        """Steht der Zugang zum Code, wird beigetreten; scheitert er, gesagt."""
        z = self._zugang
        if z is None:
            return
        z.schritt()
        from .ladebild import zeigen_wenn_noetig
        zeigen_wenn_noetig(self.app)          # cloudflared erst laden (0.34.150)
        if z.fehler:
            self._zugang = None
            z.schliessen()
            self.sagen("KEINE VERBINDUNG: %s" % z.fehler, 5.0)
            return
        if not z.bereit:
            return
        self._zugang = None
        self._name_merken()
        grund = beitreten(self.app, z.adresse, self._zugang_wort, zugang=z,
                          anzeige=online.anzeige(z.code))
        if grund:
            self.sagen("KEINE VERBINDUNG: %s" % fehler_kurz(grund), 5.0)
        else:
            self.app.opt["letzter_code"] = z.code
            self.app.opt["letzter_code_zeit"] = int(time.time())
            self.app.opt.speichern()

    def _name_merken(self) -> None:
        if not any(f.name == "name" for f in self.felder):
            return
        name = netz.name_saeubern(self._wert("name")) if self._wert("name") else ""
        if name != str(self.app.opt["spielername"] or ""):
            self.app.opt["spielername"] = name
            self.app.opt.speichern()

    def verbinden(self, adresse: str, passwort: str = "") -> None:
        if not adresse.strip():
            self.sagen("GIB ZUERST DEN CODE DES GASTGEBERS EIN")
            return
        if self._zugang is not None:
            return
        code = online.code_lesen(adresse)
        if code:
            self._zugang = online.GeduldigerZugang(code)
            self._zugang_wort = passwort
            return
        from . import feste_tunnel
        nah = feste_tunnel.gemeint(adresse)
        if nah:
            self.sagen("DIESEN CODE GIBT ES NICHT - MEINST DU %s?" % nah.upper(), 8.0)
            return
        self._verbinde = (adresse.strip(), passwort)
        self._verbinde_bild = 0

    def verlassen(self) -> None:
        super().verlassen()
        self._name_merken()
        if self.sucher is not None:
            self.sucher.schliessen()
        if self.online is not None:
            self.online.schliessen()
        if self._zugang is not None:
            self._zugang.schliessen()
            self._zugang = None

    def ausloesen(self, el) -> None:
        if el.name == "zurueck":
            self.zurueck()
        elif el.name == "kopieren":
            self.sagen(code_kopieren(self.gefecht))
        elif el.name == "hand":
            self.verbinden(self._wert("adresse"), self._wert("wort"))
        elif el.name.startswith("lobby:"):
            e = getattr(el, "eintrag", {})
            if e.get("passwort") and not self._wert("wort"):
                self._feld_setzen([f.name for f in self.felder].index("wort"))
                self.sagen("DIESE LOBBY HAT EIN KENNWORT - GIB ES UNTEN EIN")
                return
            self.verbinden(e.get("adresse", ""), self._wert("wort"))

    def taste(self, ev) -> None:
        """Erst ans Textfeld, dann ans Menue - wie in der Anmeldung."""
        if self._zugang is not None:
            # Waehrend des Wartens bricht ESC nur das Warten ab (0.34.254).
            if ev.key == pygame.K_ESCAPE:
                self._zugang.schliessen()
                self._zugang = None
                self.sagen("ABGEBROCHEN")
            return
        felder = self.felder
        if 0 <= self.tippt < len(felder):
            if ev.key == pygame.K_ESCAPE:
                self._feld_setzen(-1)
                return
            if felder[self.tippt].tippen(ev):
                return
            if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                if felder[self.tippt].name in ("adresse", "wort") \
                        and self._wert("adresse"):
                    self.verbinden(self._wert("adresse"), self._wert("wort"))
                else:
                    self._feld_setzen(-1)
                return
        if ev.key == pygame.K_TAB:
            self._feld_setzen(self.tippt + 1)
            return
        if ev.key in (pygame.K_PAGEDOWN, pygame.K_PAGEUP):
            self.blatt += 1 if ev.key == pygame.K_PAGEDOWN else -1
            self.blatt = max(0, self.blatt)
            self.aufbauen()
            return
        if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            el = self.gewaehlt()
            if isinstance(el, ui.Textfeld):
                self._feld_setzen(self.felder.index(el))
                return
        super().taste(ev)

    def maus_druck(self, pos) -> None:
        for i, f in enumerate(self.felder):
            if f.rect.collidepoint(pos):
                self._feld_setzen(i)
                return
        self._feld_setzen(-1)
        super().maus_druck(pos)

    # ---- Bild ---------------------------------------------------------
    def inhalt_zeichnen(self, ziel) -> None:
        r = self.tafel
        g = self.gefecht
        if g is not None and g.ist_gastgeber:
            eigen = "DEIN CODE: %s" % code_zeile(g)
        else:
            eigen = "DEINE ADRESSE: %s" % netz.eigene_adresse()
        SCHRIFT.zeichnen(ziel, ui.kuerzen(eigen, r.width - 140), r.x + 18,
                         r.y + 30, K.C_AMBER if g is not None and g.ist_gastgeber
                         and g.gastgeber.code else K.C_MUTED, 1)
        if self.online is not None:
            SCHRIFT.zeichnen(ziel, ui.kuerzen("SERVERLISTE: " + self.online.zustand, r.width - 40),
                             r.x + 18, r.y + 44 + ZEILEN * 22 + 2, K.C_MUTED_DK, 1)
        if not self._liste():
            y = r.y + 44 + 22
            if self.sucher is None:
                zeilen = ["GIB UNTEN DEN CODE DES GASTGEBERS EIN.",
                          "MIT STRG+V KANNST DU IHN EINFÜGEN.",
                          "",
                          "LOBBYS IM SELBEN NETZ SIEHST DU, WENN UNTER",
                          "EINSTELLUNGEN > NETZ \"IM LAN SICHTBAR\" AN IST."]
            else:
                zeilen = ["SUCHE ..." if self.sucher.sock is not None
                          else "DIE SUCHE GEHT HIER NICHT: %s"
                          % self.sucher.fehler.upper()[:30],
                          "",
                          "LOBBYS IM SELBEN NETZ ERSCHEINEN HIER VON SELBST.",
                          "FÜR EINE LOBBY IM INTERNET GIBST DU UNTEN DEN",
                          "CODE DES GASTGEBERS EIN."]
            for i, zeile in enumerate(zeilen):
                SCHRIFT.zeichnen(ziel, zeile, r.centerx, y + i * 11,
                                 K.C_MUTED if i == 0 else K.C_MUTED_DK, 1, 1,
                                 "mitte")
        anzahl = len(self._liste())
        if anzahl > ZEILEN:
            SCHRIFT.zeichnen(ziel, "SEITE %d/%d  [BILD HOCH/RUNTER]"
                             % (self.blatt + 1, (anzahl - 1) // ZEILEN + 1),
                             r.right - 20, r.y + 30, K.C_MUTED_DK, 1, 1,
                             "rechts")
        warten = (self._verbinde[0] if self._verbinde is not None
                  else online.anzeige(self._zugang.code) if self._zugang is not None
                  else "")
        if warten:
            ui.schleier(ziel, 150)
            z = self._zugang
            geduld = z is not None and z.wartet
            mitte = K.GAME_H // 2 - (54 if geduld else 4)
            SCHRIFT.zeichnen(ziel, "VERBINDE MIT %s ..." % warten,
                             K.GAME_W // 2, mitte, K.C_AMBER, 1, 1,
                             "mitte")
            for i, zeile in enumerate((
                    "DIESER CODE IST NOCH NICHT FREIGESCHALTET: %s" % z.uhr,
                    "CLOUDFLARE BRAUCHT DAFÜR OFT 5 BIS 20 MINUTEN.",
                    "DU TRITTST VON SELBST BEI. STIMMT DER CODE?",
                    "[ESC] ABBRECHEN") if geduld else ()):
                SCHRIFT.zeichnen(ziel, zeile, K.GAME_W // 2, mitte + 16 + i * 11,
                                 K.C_MUTED, 1, 1, "mitte")

    def fusstext(self) -> str:
        return "[KLICK] BEITRETEN   [TAB] FELD   [STRG+V] EINFÜGEN   [ESC] ZURÜCK"


def code_zeile(g) -> str:
    """Wie es um den Online-Code der eigenen Lobby steht, in einer Zeile."""
    t = getattr(g.gastgeber, "tunnel", None) if g is not None else None
    if t is None:
        return "AUS (EINSTELLUNGEN > NETZ)"
    if t.bereit and t.code and not t.erreichbar:
        return "%s (WARTET %s)" % (online.anzeige(t.code), t.wartezeit)
    return t.beschreibung()


def code_kopieren(g) -> str:
    """Den Code in die Zwischenablage. Gibt zurueck, was man sagen soll."""
    code = g.gastgeber.code if g is not None and g.ist_gastgeber else ""
    if not code:
        return "NOCH KEIN CODE: %s" % code_zeile(g)
    code = online.anzeige(code)
    if online.kopieren(code):
        return "CODE KOPIERT: %s" % code
    return "CODE: %s" % code
