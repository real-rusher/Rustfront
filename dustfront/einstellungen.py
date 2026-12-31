"""
DUSTFRONT - Einstellungen und Tastenbelegung
============================================

Alles, was der Spieler einstellt, liegt in zwei JSON-Dateien im Benutzer-
ordner des Systems (siehe pfade.py), nicht im Spielordner. Damit ueberlebt
jede Einstellung ein Neuherunterladen des Spiels.

    einstellungen.json   Bild, Ton, Anzeige
    tasten.json          Tastenbelegung

Tasten werden als Namen gespeichert, nicht als Zahlen. In der Datei steht
also "w" und "left shift", nicht 119 und 1073742049. Das kann man von Hand
lesen und notfalls mit einem Texteditor reparieren.

Unbekannte Eintraege in den Dateien werden verworfen, fehlende durch die
Vorgabe ersetzt. Eine kaputte Datei kostet damit hoechstens die eine
Einstellung, die kaputt ist, nie den Start.
"""

from __future__ import annotations

import json

import pygame

from . import pfade

# ══════════════════════════════════════════════════ Vorgaben

VORGABE = {
    # Anzeige
    "fenstermodus": "fenster",     # fenster | randlos | vollbild
    "aufloesung": "1280x720",
    "bildrate": 0,                 # 0 = unbegrenzt, sonst Obergrenze
    "pixelraster": "gefuellt",     # gefuellt | ganzzahlig | ruhig
    # Das Bild von der Grafikkarte aufs Fenster vergroessern lassen statt
    # vom Prozessor (seit 0.34.90). Aus als Vorgabe: auf sehr schwachen
    # Grafikchips kann es langsamer sein, und ohne schnelle Grafikkarte
    # faellt das Spiel ohnehin auf den alten Weg zurueck (core.App).
    "grafikkarte": False,
    # Mit GPU SKALIERT das ganze Bild auf der Grafikkarte zusammensetzen,
    # auch mit BESTE QUALITAET (seit 0.34.148, core.App._gpu_ausgeben).
    # Aus als Vorgabe (gewuenscht: "optional, als Setting im Menue"): der
    # Weg ist neu und auf echten Grafikkarten noch wenig erprobt.
    "gpu_bild": False,
    # Das ganze Gefecht auf der Grafikkarte zeichnen (gl_flaeche.py). Aus als
    # Vorgabe, bis der Umbau fertig ist (docs/GRAFIKKARTE.md).
    "opengl": False,
    # Ton
    "ton_gesamt": 75,
    "ton_effekte": 85,
    "ton_musik": 60,
    # Grafik
    "vignette": True,             # noch ohne Wirkung, der Schalter steht bereit
    # Beim Zoom die Welt in Fensteraufloesung statt ueber 640 x 360 (seit
    # 0.34.138, gewuenscht): kein Qualitaetsverlust, kein Pixelzittern -
    # kostet Rechenzeit, darum aus als Vorgabe.
    "zoom_hochaufloesend": False,
    # Die eigene Standardrunde (seit 0.34.138, gewuenscht: "pro User soll es
    # seine Standardrunde speichern und sie immer automatisch ausgewaehlt
    # haben"). Leer: K.STANDARDRUNDE. Wandert mit dem Konto.
    "eigene_standardrunde": {},
    # Prozent der Staerke, 0 = das Bild steht vollkommen still. Die
    # Vorgabe ist absichtlich 100 und nicht weniger: schwach und selten
    # ist das Ruckeln schon in RUCKELN eingestellt, und zweimal
    # heruntergedreht bliebe von einer Explosion neben einem gar nichts
    # mehr uebrig. Der Regler ist der Griff des Spielers obendrauf.
    "bildschirm_ruckeln": 100,
    "partikel": "viel",            # wenig | normal | viel
    # Spiel
    "tracer": False,
    "tracer_weit": False,
    # Im Mehrspieler: ob die Etage ueber einem zu Beginn jeder Partie
    # gezeigt wird, wo sie ueber Spielflaeche liegt. Aus, weil sie dort
    # genau den Gang verdeckt, in dem geschossen wird; Q schaltet in der
    # Runde um. Plateaus ueber Fels bleiben immer sichtbar.
    "obere_ebenen": False,
    # Wie man in Lobbys heisst, solange man nicht angemeldet ist. Leer
    # heisst SPIELER (sitzung.spielername). Seit 0.32 fragt kein Starter
    # mehr im Terminal danach - eingetragen wird er in der Lobbysuche.
    "spielername": "",
    # Netz (seit 0.34.13). Die eigene Lobby bekommt einen Online-Code
    # (online.py) - an als Vorgabe, so kann jeder ohne Einstellung
    # Freunde einladen. Im LAN sichtbar ist sie nur auf Wunsch: dafuer
    # muss sie auf allen Netzkarten lauschen, und genau das loest unter
    # Windows die Abfrage der Firewall aus.
    "online_lobby": True,
    # Seit 0.34.155: die eigene Lobby (mit Code, angemeldet) in der Serverliste.
    "serverliste": True,
    "lan_offen": False,
    # Freunde (seit 0.34.240, freunde.py): Namen mit Komma, und ob die
    # erfundenen Beispielfreunde (TEST) mit in der Liste stehen.
    "freunde": "",
    "freunde_beispiele": True,
    # Die Rundentafel zeigt erst die einfache Ansicht (regeln.EINFACH).
    # Wer einmal ERWEITERT gewaehlt hat, bekommt sie beim naechsten Mal
    # wieder - wer viel einstellt, soll nicht jedes Mal umschalten.
    "runden_erweitert": False,
    # Barrierefreiheit (seit 0.32). Wie die Blendgranate aussieht, nur bei
    # einem selbst: "normal" ist Weiss mit dem Bild des Werfers
    # (Spielerkosmetik), "weiss" und "schwarz" sind eine einfarbige Flaeche
    # ohne fremdes Bild - fuer alle, denen ein greller Blitz oder fremde
    # Bilder zu viel sind.
    "blendung": "normal",
    # Und der Ton dazu, getrennt (seit 0.32.7): "werfer" spielt den Ton
    # aus der Spielerkosmetik des Werfers, "standard" immer den
    # gewoehnlichen Knall. Getrennt, weil das eine das Auge betrifft und
    # das andere das Ohr - wer das eine nicht verträgt, will das andere
    # vielleicht trotzdem.
    "blendung_ton": "werfer",
    # Experimentell: die Kamera schaut in Blickrichtung voraus (siehe
    # Kamera.vorausschau). Aus als Vorgabe.
    "kamera_blick": False,
    # Wie weit der Punkt vor der Waffe liegt, in Weltpixeln (seit 0.32.6,
    # gemeldet: "noch ein bisschen weit nach vorne"). Vorher fest 110.
    "kamera_blick_weite": 70,
    # Wie die eigene Figur aussieht (seit 0.34.60, Menue AUSRUESTUNG):
    # eine Kennung aus K.FIGUREN, leer fuer die alte Figur. Alle anderen
    # sehen es auch - es geht mit der Weltmeldung mit.
    "aussehen": "",
    # Der Demo-Shop (seit 0.34.224, laden.py): Guthaben in Coins - kein echtes
    # Geld -, was gekauft ist (Kennungen mit Komma) und was davon angelegt ist.
    "guthaben": 0,
    "gekauft": "",
    "zier_spur": "",
    "zier_lack": "",
    "zier_auftritt": "",
    "zier_titel": "",
    # Was frueher nur das Hauptmenue einstellen konnte (seit 0.34.79 hier,
    # damit es nur noch einen Ort fuer Einstellungen gibt): Scanlinien im
    # Hauptmenue, die Startsequenz und das Brummen des Reaktors dort.
    "menue_crt": True,
    "intro": True,
    "ton_menue": 45,
    # Zwischensequenzen (seit 0.34.225, sequenz_teil.py): "an" jede Runde,
    # "neu" jede Szene nur einmal, "aus". Beim Gastgeber entscheidet es auch,
    # ob es vor einer Runde ueberhaupt einen Vorspann gibt - der haelt alle auf.
    "zwischensequenzen": "an",
    "funkbilder": True,
    # Welche Szenen man schon kennt (Kennungen mit Komma) - fuer NUR NEUE und
    # die Haken im KINO.
    "kino_gesehen": "",
    # Komfort (seit 0.34.227, zeiger.py und komfort.py). Das Fadenkreuz im
    # Gefecht statt des Mauspfeils: Form, Farbe, Groesse.
    "fadenkreuz": "kreuz",
    "fadenkreuz_farbe": "creme",
    "fadenkreuz_groesse": "mittel",
    # Die Maus beim Spielen im Fenster halten: "nie", "vollbild", "immer".
    "maus_halten": "vollbild",
    # Ton weiterspielen, wenn ein anderes Fenster vorn ist?
    "ton_hintergrund": True,
    # Bildrate und Ping oben rechts (F3 schaltet dasselbe fuer jetzt um).
    "leistung_zeigen": False,
    # Der letzte Online-Code, dem man beigetreten ist, und wann (Sekunden
    # seit 1970) - steht beim naechsten Mal schon im Feld.
    "letzter_code": "",
    "letzter_code_zeit": 0,
}

# Was in der Datei steht, aber keine Einstellung ist: ZURUECKSETZEN laesst
# es in Ruhe (seit 0.34.227). Vorher war danach auch weg, was man im Shop
# gekauft hatte, das eigene Aussehen, der Name und die Standardrunde.
KEINE_EINSTELLUNG = ("spielername", "aussehen", "eigene_standardrunde", "guthaben", "gekauft",
                     "zier_spur", "zier_lack", "zier_auftritt", "zier_titel", "kino_gesehen",
                     "letzter_code", "letzter_code_zeit", "runden_erweitert",
                     "freunde", "freunde_beispiele")

# Welche Einstellungen zum **Spieler** gehoeren und nicht zum Geraet.
#
# Auf welcher Aufloesung jemand spielt, ist Sache des Rechners, vor dem er
# sitzt. Ob ihm vom Wackeln schlecht wird, ist es nicht - das gilt an
# jedem Rechner, an dem er sich anmeldet. Was hier steht, wandert darum
# spaeter mit dem Konto mit (siehe konto_werte / konto_uebernehmen); alles
# andere bleibt, wo es ist.
KONTO_WERTE = ("bildschirm_ruckeln", "vignette", "partikel",
               "tracer", "tracer_weit", "ton_gesamt", "ton_effekte",
               "ton_musik", "obere_ebenen", "blendung", "kamera_blick",
               "kamera_blick_weite", "blendung_ton", "aussehen",
               "eigene_standardrunde", "guthaben", "gekauft", "zier_spur",
               "zier_lack", "zier_auftritt", "zier_titel",
               "zwischensequenzen", "funkbilder", "kino_gesehen",
               "fadenkreuz", "fadenkreuz_farbe", "fadenkreuz_groesse",
               "ton_hintergrund", "freunde", "freunde_beispiele")

AUFLOESUNGEN = ["960x540", "1280x720", "1600x900", "1920x1080", "2560x1440"]
FENSTERMODI = ["fenster", "randlos", "vollbild"]
PARTIKEL = ["wenig", "normal", "viel"]
SEQUENZ_WAHL = ["an", "neu", "aus"]
BLENDUNGEN = ["normal", "weiss", "schwarz"]
BLEND_TOENE = ["werfer", "standard"]
BLICK_WEITEN = [40, 55, 70, 85, 100, 120, 150]
RASTER = ["gefuellt", "ganzzahlig", "ruhig"]
FADENKREUZE = ["kreuz", "punkt", "kreis", "winkel", "pfeil"]
FADENKREUZ_FARBEN = ["creme", "gruen", "tuerkis", "gelb", "pink", "rot"]
FADENKREUZ_GROESSEN = ["klein", "mittel", "gross"]
MAUS_HALTEN = ["nie", "vollbild", "immer"]
BILDRATEN = [0, 60, 75, 90, 120, 144, 165, 240]

# Wie die Werte im Menue heissen sollen. Was hier fehlt, wird einfach
# grossgeschrieben angezeigt.
BESCHRIFTUNG = {
    "fenstermodus": {"fenster": "FENSTER", "randlos": "RANDLOS",
                     "vollbild": "VOLLBILD"},
    "pixelraster": {"gefuellt": "FÜLLT DAS FENSTER", "ganzzahlig": "GANZE PIXEL",
                    "ruhig": "FÜLLT, OHNE FLIMMERN"},
    "partikel": {"wenig": "WENIG", "normal": "NORMAL", "viel": "VIEL"},
    "bildrate": {0: "UNBEGRENZT"},
    "fadenkreuz": {"kreuz": "KREUZ", "punkt": "PUNKT", "kreis": "KREIS",
                   "winkel": "WINKEL", "pfeil": "MAUSPFEIL"},
    "fadenkreuz_farbe": {"creme": "CREME", "gruen": "GRÜN", "tuerkis": "TÜRKIS",
                         "gelb": "GELB", "pink": "PINK", "rot": "ROT"},
    "fadenkreuz_groesse": {"klein": "KLEIN", "mittel": "MITTEL", "gross": "GROSS"},
    "maus_halten": {"nie": "NIE", "vollbild": "IM VOLLBILD", "immer": "IMMER"},
    "zwischensequenzen": {"an": "AN", "neu": "NUR NEUE", "aus": "AUS"},
    "blendung": {"normal": "WIE VOM WERFER", "weiss": "NUR WEISS",
                 "schwarz": "NUR SCHWARZ"},
    "kamera_blick_weite": {w: "%d PIXEL" % w for w in BLICK_WEITEN},
    "blendung_ton": {"werfer": "WIE VOM WERFER", "standard": "NUR STANDARD"},
}

# ══════════════════════════════════════════════════ Tastenbelegung

# Reihenfolge ist zugleich die Reihenfolge im Menue.
TASTEN_VORGABE = [
    ("vor",         "VORWÄRTS",        ["w", "up"]),
    ("zurueck",     "ZURÜCK",          ["s", "down"]),
    ("links",       "LINKS",            ["a", "left"]),
    ("rechts",      "RECHTS",           ["d", "right"]),
    ("dash",        "DASH",             ["left shift", "right shift"]),
    # Am Boden heisst dieselbe Taste "rufen": wer liegt, kann nichts
    # benutzen, aber er kann auf sich aufmerksam machen.
    ("nutzen",      "BENUTZEN / RUFEN", ["e"]),
    ("ziehen",      "GEFALLENEN ZIEHEN", ["g"]),
    ("ebenen",      "OBERE EBENEN",     ["q"]),
    ("ansicht_hoch", "EBENE DARÜBER",  ["page up"]),
    ("ansicht_runter", "EBENE DARUNTER", ["page down"]),
    ("planen",      "RUNDE EINSTELLEN", ["p"]),
    ("nachladen",   "NACHLADEN",        ["r"]),
    ("heilen",      "MEDKIT",           ["h"]),
    # Im Gefecht zeigt dieselbe Taste, solange sie gehalten wird, den
    # Punktestand (seit 0.34.92, anzeige.Anzeige.tafel_zeigen).
    ("inventar",    "INVENTAR / NACHSCHUB", ["tab"]),
    ("waffe1",      "PLATZ 1",          ["1"]),
    ("waffe2",      "PLATZ 2",          ["2"]),
    ("waffe3",      "PLATZ 3",          ["3"]),
    ("waffe4",      "PLATZ 4",          ["4"]),
    ("waffe5",      "PLATZ 5",          ["5"]),
    ("waffe6",      "PLATZ 6",          ["6"]),
    ("waffe7",      "PLATZ 7",          ["7"]),
    ("waffe8",      "PLATZ 8",          ["8"]),
    ("waffe9",      "PLATZ 9",          ["9"]),
    ("waffe10",     "PLATZ 10",         ["0"]),
    # Seit 0.34.227 (komfort.py): zurueck zur Waffe von vorher.
    ("waffe_zuletzt", "LETZTE WAFFE",   ["space"]),
    ("feuermodus",  "FEUERART",         ["v"]),
    ("nahkampf",    "NAHKAMPF",         ["f"]),
    ("granate",     "GRANATE SOFORT",   ["g"]),
    ("faehigkeit",  "FÄHIGKEIT / WERKZEUG", ["c"]),
    # Seit 0.34.85: in JEDER HAT ALLES das naechste Werkzeug fuer C.
    ("werkzeug",    "WERKZEUG WECHSELN", ["x"]),
    # Seit 0.34.227: ein Zeichen fuers eigene Team. Der Klick aufs Mausrad
    # tut immer dasselbe.
    ("markieren",   "MARKIEREN",        ["b"]),
    ("tracer",      "ZIELLINIE",        ["t"]),
    ("tracer_weit", "LINIE VERLÄNGERN", ["z"]),
    ("pause",       "PAUSE",            ["escape"]),
    ("vollbild",    "VOLLBILD",         ["f11"]),
    ("foto",        "BILDSCHIRMFOTO",   ["f12"]),
    ("debug",       "BILDRATE UND PING", ["f3"]),
]

# Diese Aktionen lassen sich nicht umlegen, sonst sperrt man sich aus.
FEST = {"pause"}


# Wie eine Taste im Menue heissen soll. SDL schreibt "left shift", das ist
# in einer Spalte von 100 Pixeln zu lang. Was hier fehlt, wird unveraendert
# und grossgeschrieben angezeigt.
KURZ = {
    "left shift": "L-SHIFT", "right shift": "R-SHIFT",
    "left ctrl": "L-STRG", "right ctrl": "R-STRG",
    "left alt": "L-ALT", "right alt": "ALT GR",
    "left meta": "L-META", "right meta": "R-META",
    "escape": "ESC", "return": "ENTER", "space": "LEERTASTE",
    "backspace": "RÜCK", "tab": "TAB", "caps lock": "FESTST",
    "up": "HOCH", "down": "RUNTER", "left": "LINKS", "right": "RECHTS",
    "page up": "BILD HOCH", "page down": "BILD RUNTER",
    "insert": "EINFG", "delete": "ENTF", "home": "POS1", "end": "ENDE",
    "print screen": "DRUCK", "menu": "MENÜ",
}


def taste_name(code: int) -> str:
    try:
        return pygame.key.name(code)
    except Exception:
        return "?"


def taste_kurz(name: str) -> str:
    """Anzeigename einer Taste, kurz genug fuer eine Menuespalte."""
    return KURZ.get(name.lower(), name).upper()


def belegung_text(namen) -> str:
    """Alle Tasten einer Aktion als eine Zeile, `-` wenn keine belegt ist."""
    kurz = [taste_kurz(n) for n in namen]
    return " / ".join(kurz) if kurz else "-"


def taste_code(name: str) -> int | None:
    try:
        c = pygame.key.key_code(name)
        return c if c > 0 else None
    except Exception:
        return None


# ══════════════════════════════════════════════════ Ablage

class Einstellungen:
    """Liest und schreibt beide Dateien. Faellt weich zurueck."""

    def __init__(self) -> None:
        self.werte = dict(VORGABE)
        self.tasten: dict[str, list[str]] = {
            name: list(vorgabe) for name, _, vorgabe in TASTEN_VORGABE
        }
        self.gelesen_von: str = "Vorgabe"
        self.laden()

    # ---- Zugriff -----------------------------------------------------
    def __getitem__(self, schluessel: str):
        return self.werte.get(schluessel, VORGABE.get(schluessel))

    def __setitem__(self, schluessel: str, wert) -> None:
        self.werte[schluessel] = wert

    def blick_weite(self) -> float:
        """Wie weit die Kamera vorausschaut, 0 wenn BLICK VORAUS aus ist."""
        if not self["kamera_blick"]:
            return 0.0
        try:
            return float(max(0, min(400, int(self["kamera_blick_weite"]))))
        except (TypeError, ValueError):
            return 70.0

    def ruckel_anteil(self) -> float:
        """Wie stark das Bild wackeln darf, 0.0 bis 1.0.

        Die Einstellung gab es schon, sie hing nur an nichts: der Regler
        stand im Menue und liess sich ziehen, und die Kamera fragte ihn
        nie. Jetzt liest sie ihn bei jedem Bild.
        """
        try:
            wert = float(self["bildschirm_ruckeln"])
        except (TypeError, ValueError):
            wert = 100.0
        return max(0.0, min(1.0, wert / 100.0))

    # ---- Konto -------------------------------------------------------
    # Vorbereitung fuer die Anmeldung: was zum Spieler gehoert, soll auf
    # jedem Geraet gelten, an dem er sich anmeldet. Beide Richtungen sind
    # bewusst reine Woerterbucharbeit und kennen weder Netz noch Datenbank
    # - das haengt sich spaeter aussen an.

    def konto_werte(self) -> dict:
        """Die Einstellungen, die zum Spieler gehoeren, zum Hochladen."""
        return {k: self.werte.get(k, VORGABE[k]) for k in KONTO_WERTE}

    def konto_uebernehmen(self, werte) -> int:
        """Einstellungen aus einem Konto uebernehmen. Gibt die Anzahl zurueck.

        Geprueft wie beim Lesen der Datei: was nicht bekannt ist oder den
        falschen Typ hat, wird verworfen. Eine kaputte Antwort vom Server
        darf hoechstens die eine Einstellung kosten, die kaputt ist.
        """
        if not isinstance(werte, dict):
            return 0
        genommen = 0
        for k, v in werte.items():
            if k in KONTO_WERTE and isinstance(v, type(VORGABE[k])):
                self.werte[k] = v
                genommen += 1
        if genommen:
            self.speichern()
        return genommen

    def codes(self, aktion: str) -> list[int]:
        """Tastencodes einer Aktion, fuer den Vergleich im Spiel."""
        raus = []
        for name in self.tasten.get(aktion, ()):
            c = taste_code(name)
            if c is not None:
                raus.append(c)
        return raus

    def tastentabelle(self) -> dict[str, list[int]]:
        return {a: self.codes(a) for a in self.tasten}

    def belegen(self, aktion: str, code: int) -> str | None:
        """Legt eine Aktion auf eine Taste. Gibt die verdraengte Aktion zurueck.

        Eine Taste gehoert immer nur einer Aktion. War sie schon vergeben,
        wird sie dort entfernt, damit nichts doppelt belegt ist.
        """
        if aktion in FEST:
            return None
        name = taste_name(code)
        verdraengt = None
        for andere, liste in self.tasten.items():
            if andere == aktion or andere in FEST:
                continue
            if name in liste:
                liste.remove(name)
                verdraengt = andere
        self.tasten[aktion] = [name]
        self.speichern()
        return verdraengt

    def zuruecksetzen_tasten(self) -> None:
        self.tasten = {name: list(v) for name, _, v in TASTEN_VORGABE}
        self.speichern()

    def zuruecksetzen_werte(self, namen=None) -> None:
        """Auf die Vorgabe - nur `namen` (die Seite, die man gerade sieht),
        sonst alle. Was keine Einstellung ist, bleibt immer."""
        for name in (VORGABE if namen is None else namen):
            if name in VORGABE and name not in KEINE_EINSTELLUNG:
                self.werte[name] = VORGABE[name]
        self.speichern()

    # ---- Datei -------------------------------------------------------
    def laden(self) -> None:
        d = pfade.datei("einstellungen.json")
        if d is not None and d.is_file():
            try:
                roh = json.loads(d.read_text(encoding="utf-8"))
                for k, v in roh.items():
                    # Nur bekannte Schluessel mit passendem Typ uebernehmen
                    if k in VORGABE and isinstance(v, type(VORGABE[k])):
                        self.werte[k] = v
                self.gelesen_von = str(d)
            except (OSError, ValueError):
                pass
        t = pfade.datei("tasten.json")
        if t is not None and t.is_file():
            try:
                roh = json.loads(t.read_text(encoding="utf-8"))
                # Der Sprint ist seit 0.27 der Dash. Wer ihn umgelegt
                # hatte, soll seine Taste behalten und nicht still auf
                # Shift zurueckfallen.
                if "sprint" in roh and "dash" not in roh:
                    roh["dash"] = roh.pop("sprint")
                bekannt = {name for name, _, _ in TASTEN_VORGABE}
                for k, v in roh.items():
                    if k in bekannt and isinstance(v, list):
                        namen = [str(x) for x in v if taste_code(str(x)) is not None]
                        if namen:
                            self.tasten[k] = namen
                # Eine Aktion, die es beim Speichern noch nicht gab, nimmt
                # keine Taste weg, die der Spieler schon anders belegt hat
                # (seit 0.34.227) - sonst taete ein Druck zwei Dinge.
                vorgabe = {name: v for name, _, v in TASTEN_VORGABE}
                eigene = {t for k in roh if k in bekannt for t in self.tasten[k]
                          if t not in vorgabe[k]}
                for k in bekannt - set(roh):
                    self.tasten[k] = [t for t in self.tasten[k] if t not in eigene]
            except (OSError, ValueError):
                pass

    def speichern(self) -> bool:
        ok = True
        d = pfade.datei("einstellungen.json")
        if d is not None:
            try:
                d.write_text(json.dumps(self.werte, indent=2, ensure_ascii=False),
                             encoding="utf-8")
            except OSError:
                ok = False
        t = pfade.datei("tasten.json")
        if t is not None:
            try:
                t.write_text(json.dumps(self.tasten, indent=2, ensure_ascii=False),
                             encoding="utf-8")
            except OSError:
                ok = False
        return ok

    def aufloesung_paar(self) -> tuple[int, int]:
        try:
            b, h = str(self["aufloesung"]).lower().split("x")
            return max(320, int(b)), max(180, int(h))
        except (ValueError, AttributeError):
            return 1280, 720
