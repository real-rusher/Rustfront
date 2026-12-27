"""
DUSTFRONT - Die Regeln einer Runde
==================================

Alles, was der Gastgeber fuer eine Runde einstellt, an einer Stelle.

Vorher stand jede Regel fuenfmal da: als Parameter des Gefechts, im
Wunschzettel des Pausenmenues, im Menue selbst, in der Willkommens-
nachricht und in deren Auswertung beim Gast. Eine neue Regel hiess fuenf
Stellen anfassen, und wer eine vergass, hatte eine Regel, die beim Gast
nicht ankam oder sich nicht verstellen liess. Hier steht sie einmal:
Name, erlaubte Werte, wann sie gilt. Das Menue, die Nachricht, die Lobby
und der Rundenplan lesen alle diese Tabelle.

Eine Regelsammlung ist ein schlichtes Woerterbuch. Das ist Absicht: es
geht unveraendert als JSON durchs Netz, laesst sich kopieren und in einen
Rundenplan legen, und `saeubern` macht aus allem, was von aussen kommt,
wieder eine gueltige Sammlung - eine kaputte Nachricht kostet hoechstens
die eine Regel, die kaputt ist.

    regeln.vorgabe()                  eine Sammlung mit allen Vorgaben
    regeln.saeubern(roh, umfeld)      aus beliebigem Input eine gueltige
    regeln.sichtbar(d)                welche Felder bei dieser Spielart gelten
    regeln.verstellen(d, k, +1)       einen Schritt weiter
    regeln.anzeige(d, k)              der Wert als Text fuer Menue und Lobby
    regeln.modus_folgen(d)            nach dem Wechsel der Spielart: passende Karte
    regeln.wirksam(d, k)              der Wert, der wirkt (Vorgabe, wenn nicht sichtbar)
    regeln.karten_art(karte)          front, stellung, ueberfall oder arena

`umfeld` sagt, was es nur beim Gastgeber gibt: seine Loadouts (fuer die
Regel "eines fuer alle") und die Karten auf seiner Platte.
"""

from __future__ import annotations

from . import config as K


def _modi(d, u):
    return [m for m in K.MODI if not K.MODI[m].get("lobby")]


def _karten(d, u):
    """Die eingebaute Karte (leerer Name) und alle aus dem Ordner.

    Ohne Umfeld von der Platte gelesen: auch ein Gast muss eine Karte
    annehmen koennen, die der Gastgeber waehlt - er hat sie ja auch.
    """
    if u and "karten" in u:
        liste = list(u["karten"])
    else:
        from . import world
        liste = list(world.karten_liste())
    # Die Lobby ist kein Schauplatz fuer eine Runde - sie ist der Ort
    # dazwischen. Gueltig ist sie trotzdem (siehe `erlaubt`).
    # AUTOBALL (seit 0.34.231) geht nur auf seiner eigenen Karte: Tore und
    # Anstossplaetze stehen nur dort. Offene Spielarten bieten die ARENA wie
    # jede andere Karte an (0.34.217).
    if _regeln(d).get("ball") and K.AUTOBALL["karte"] in liste:
        return [K.AUTOBALL["karte"]]
    return [""] + [k for k in liste if k != K.LOBBY["karte"]]


def karten_art(karte: str) -> str:
    """Welche Art Karte das ist (K.KARTEN_ARTEN, seit 0.34.204): am Kopf der
    Karte erkannt. Die eingebaute Testkarte ist eine Arena."""
    if not karte:
        return K.KARTEN_ART_SONST
    from . import world
    kopf = world.karte_kopf(karte)
    for art, schluessel in K.KARTEN_ARTEN:
        if all(any(k == s or (k.startswith(s) and k[len(s):].isdigit()) for k in kopf)
               for s in schluessel):
            return art
    return K.KARTEN_ART_SONST


def _karten_passend(d, u):
    """Die Karten, die zur Spielart passen - nur die stehen in der Lobby zur
    Wahl (seit 0.34.204, gewuenscht: "es ist vollkommen okay, dass bestimmte
    Spielmodi nur auf bestimmten Maps funktionieren, fuer die sie extra
    gemacht sind"). Passt keine (die Karte fehlt auf der Platte), alle wie
    bisher: eine Spielart ohne Karte liesse sich gar nicht spielen."""
    alle = _karten(d, u)
    if _regeln(d).get("alle_karten"):
        return alle                # offene Spielarten: jede Karte (seit 0.34.217)
    art = _regeln(d).get("karten", K.KARTEN_ART_SONST)
    passend = [k for k in alle if karten_art(k) == art]
    return passend or alle


def _eigene_karte(d) -> str:
    """Die Karte, fuer die eine Spielart gebaut ist (leer: keine bestimmte)."""
    r = _regeln(d)
    if r.get("ball"):
        return K.AUTOBALL["karte"]         # die Arena (seit 0.34.231)
    if r.get("ueberfall"):
        return K.UEBERFALL["karte"]        # die Heerstrasse (seit 0.34.195)
    if r.get("stellung"):
        return K.STELLUNG["karte"]         # die Festung (seit 0.34.173)
    if r.get("schlacht"):
        return K.SCHLACHT["karte"]
    return ""


def _karte_vorgabe(d) -> str:
    """Die Vorgabe der Regel KARTE: die eigene Karte der Spielart, sonst wie
    immer die eingebaute Testkarte."""
    karte = _eigene_karte(d)
    if karte and karte in _karten_passend(d, None):
        return karte
    return ""


def _karte_wechsel(d, u) -> str:
    """Passt die Karte nicht mehr zur Spielart: die eigene Karte der
    Spielart, sonst die der Standardrunde, sonst die erste, die passt."""
    liste = _karten_passend(d, u)
    for karte in (_eigene_karte(d), K.STANDARDRUNDE.get("karte", "")):
        if karte and karte in liste:
            return karte
    return liste[0] if liste else ""


def _seiten(d) -> tuple:
    """(erlaubte Stufen von JE SEITE, Vorgabe) fuer die Karte der Sammlung
    (seit 0.34.132, gewuenscht: "pro Karte ... von sehr wenig zu unglaublich
    viel"). Der Kopf der Karte darf es sagen (`je_seite_bis:`, `je_seite:`),
    sonst richtet es sich nach ihrer begehbaren Flaeche."""
    from . import world
    s = K.SCHLACHT
    alle = list(s["groessen"])
    karte = str(d.get("karte") or "")
    kopf = world.karte_kopf(karte) if karte else {}
    try:
        bis = int(kopf["je_seite_bis"])
    except (KeyError, TypeError, ValueError):
        flaeche = int(kopf.get("_kacheln", 0) or 0)
        # Ohne Datei (die eingebaute Testkarte) ist es eine kleine Karte.
        bis = max(4, flaeche // s["seite_je_kacheln"]) if flaeche else 16
    werte = [g for g in alle if g <= bis] or alle[:1]
    try:
        vorgabe = int(kopf["je_seite"])
    except (KeyError, TypeError, ValueError):
        vorgabe = s["je_seite"]
    vorgabe = max(g for g in werte if g <= max(vorgabe, werte[0]))
    return werte, vorgabe


def _abschuesse_werte():
    return [1, 2, 3, 5, 8, 10, 15, 20, 25, 30, 40, 50, 60, 75, 100, 150, 200]


def _ende_werte(d, u):
    if d.get("ende_art") == "abschuesse":
        return _abschuesse_werte()
    return [60 * m for m in range(1, 31)]


def _loadout_nummern(d, u):
    """Ohne Umfeld jede vernuenftige Nummer: der Gast kennt die Loadouts
    des Gastgebers nicht und soll die Nummer trotzdem stehen lassen."""
    if u is None or "loadouts" not in u:
        return list(range(16))
    return list(range(len(u["loadouts"]) or 1))


def _loadout_name(v, d, u):
    liste = (u or {}).get("loadouts", ())
    if 0 <= v < len(liste):
        return str(liste[v].get("name", "LOADOUT %d" % (v + 1))).upper()
    return "LOADOUT %d" % (v + 1)


def _an_aus(v, d, u):
    return "AN" if v else "AUS"


def _regeln(d):
    return K.MODI.get(d.get("modus"), K.MODI[K.MODUS_VORGABE])


def _endet_selbst(d):
    """Ob die Spielart eine eigene Endbedingung hat.

    Versus endet nach Runden, Huegel am vollen Kreis, alles mit Aufhelfen
    (pve), wenn niemand mehr steht. Nur die anderen fragen, wann Schluss ist.
    Seit 0.34.204 auch die mit eigenem Ziel (MODI eigenes_ende: STELLUNG,
    KONVOI, STURMLANDUNG, UEBERFALL) - dort stand RUNDE ENDET NACH, bewirkte
    aber nichts (Gefecht._ende_pruefen fragt sie nicht).
    """
    r = _regeln(d)
    return bool(r["zone"] or r["revive"] or r["runden"] or r.get("eigenes_ende"))


def _mit_notbremse(d):
    """Versus und Huegel enden selbst, haben aber eine Hoechstdauer.

    Ohne sie liefe ein Huegel, den keiner nimmt, ewig. Pve hat keine:
    dort ist Schluss, wenn keiner mehr steht, und eine Uhr, die eine
    gute Runde abpfeift, waere eine Strafe fuers Gutsein.
    """
    r = _regeln(d)
    return r["zone"] or r["runden"] or r.get("ball", False)


def _ohne_ball(d):
    """Ausruestung gibt es im Autoball nicht - man sitzt im Wagen."""
    return not _regeln(d).get("ball", False)


class Feld:
    """Eine einstellbare Regel.

    werte(d, umfeld) gibt die erlaubten Werte in ihrer Reihenfolge.
    text(v, d, umfeld) macht daraus, was im Menue steht.
    gilt(d) sagt, ob die Regel bei dieser Sammlung ueberhaupt zaehlt -
    eine Haltezeit hat in pvp nichts zu suchen.
    rund: am Ende wieder vorn anfangen (Aufzaehlungen) oder stehen
    bleiben (Zahlen - von 15 Runden auf 1 zu springen, ueberrascht).
    zahl: auch Werte zwischen den Stufen annehmen, solange sie im
    Rahmen liegen. Die Kommandozeile darf "--wert 7" sagen, obwohl das
    Menue in anderen Schritten zaehlt.
    einfach: steht auch in der einfachen Ansicht der Rundentafel
    (seit 0.32, siehe EINFACH).
    """

    def __init__(self, schluessel, name, gruppe, vorgabe, werte, text=None,
                 gilt=None, rund=False, zahl=False, schalter=False,
                 einzug=False, hilfe="", erlaubt=None, gueltig=None):
        self.schluessel = schluessel
        self.einfach = False        # gesetzt nach FELDER, aus EINFACH
        self._name = name
        self.gruppe = gruppe
        self._vorgabe = vorgabe
        self._werte = werte
        self._text = text
        self._gilt = gilt
        self.rund = rund
        self.zahl = zahl
        self.schalter = schalter
        self._einzug = einzug
        self.hilfe = hilfe
        # Gueltig, aber nicht waehlbar: die Lobby als Spielart und als
        # Karte. Sie muss durchs Netz und durch `saeubern`, im Menue
        # durchblaettern soll man sie aber nicht.
        self._erlaubt = erlaubt
        # Gueltig, aber nicht zur Wahl (seit 0.34.204): die Karten, die nicht
        # zur Spielart passen. Die Lobby bietet sie nicht an; was von aussen
        # kommt (Kommandozeile, alter Rundenplan, Pruefungen), bleibt stehen.
        self._gueltig = gueltig

    def name(self, d) -> str:
        """Die Beschriftung. Bei manchen Regeln haengt sie an der Spielart:
        der Endwert heisst in versus Hoechstdauer, sonst "und zwar bei"."""
        return self._name(d) if callable(self._name) else self._name

    def hilfe_text(self, d) -> str:
        """Was unten in der Tafel steht, solange die Zeile gewaehlt ist."""
        return self.hilfe(d) if callable(self.hilfe) else self.hilfe

    def einzug(self, d) -> bool:
        """Eingerueckt, wenn die Zeile zur vorigen gehoert."""
        return bool(self._einzug(d) if callable(self._einzug) else self._einzug)

    def vorgabe(self, d=None):
        return self._vorgabe(d or {}) if callable(self._vorgabe) else self._vorgabe

    def werte(self, d, umfeld=None) -> list:
        if self.schalter:
            return [True, False]
        w = self._werte(d, umfeld) if callable(self._werte) else self._werte
        return list(w)

    def gueltige(self, d, umfeld=None) -> list:
        """Was `saeubern` stehen laesst: sonst dasselbe wie `werte`."""
        if self._gueltig is not None:
            return list(self._gueltig(d, umfeld))
        return self.werte(d, umfeld)

    def text(self, v, d, umfeld=None) -> str:
        if self._text is not None:
            return self._text(v, d, umfeld)
        if self.schalter:
            return _an_aus(v, d, umfeld)
        return str(v)

    def gilt(self, d) -> bool:
        return True if self._gilt is None else bool(self._gilt(d))


def _ende_vorgabe(d):
    """Zeit wie immer; Abschuesse je nachdem, ob ein Konto oder sechs.

    Als Hoechstdauer (versus, huegel) zehn Minuten - so stand es im
    Startskript, und fuenf reichen fuer fuenf Versusrunden nicht.
    """
    if _regeln(d).get("ball"):
        return int(K.AUTOBALL["dauer"])
    if _mit_notbremse(d):
        return 600
    if d.get("ende_art", "zeit") == "zeit":
        return int(K.GEFECHT["rundenzeit"])
    if _regeln(d).get("schlacht"):
        return int(K.SCHLACHT["abschuesse"])
    if _regeln(d)["teams"]:
        return int(K.GEFECHT["team_abschuesse"])
    return int(K.GEFECHT["abschuesse_ziel"])


FELDER = (
    # ── Die Runde
    Feld("modus", "SPIELART", "RUNDE", K.MODUS_VORGABE, _modi,
         text=lambda v, d, u: K.MODI[v]["name"], rund=True,
         erlaubt=lambda v: v in K.MODI,
         hilfe=lambda d: K.MODI[d["modus"]]["hinweis"].upper()),
    Feld("karte", "KARTE", "RUNDE", _karte_vorgabe, _karten_passend,
         text=lambda v, d, u: (v or "TESTKARTE").upper(), rund=True,
         erlaubt=lambda v: v == K.LOBBY["karte"], gueltig=_karten,
         # Seit 0.34.227: was einen auf der Karte erwartet.
         hilfe=lambda d: K.KARTEN_HILFE.get(d.get("karte"), "ZUR WAHL STEHEN DIE KARTEN, DIE ZU DIESER SPIELART PASSEN.")),
    Feld("runden", "RUNDEN", "RUNDE", K.VERSUS["runden"],
         lambda d, u: range(K.VERSUS["runden_grenzen"][0],
                            K.VERSUS["runden_grenzen"][1] + 1),
         gilt=lambda d: _regeln(d)["runden"], zahl=True,
         hilfe="BEI GLEICHSTAND ENTSCHEIDET EINE RUNDE MEHR."),
    Feld("ende_art", "RUNDE ENDET NACH", "RUNDE", "zeit",
         lambda d, u: K.ENDE_ARTEN,
         text=lambda v, d, u: "ZEIT" if v == "zeit" else (
             "PUNKTEN" if _regeln(d).get("ende_punkte") else "ABSCHÜSSEN"),
         gilt=lambda d: not _endet_selbst(d), rund=True,
         hilfe="WAS DIE RUNDE BEENDET."),
    Feld("ende_wert",
         lambda d: ("SPIELZEIT" if not _ohne_ball(d)
                    else "HÖCHSTDAUER" if _mit_notbremse(d) else "GRENZE"),
         "RUNDE", _ende_vorgabe, _ende_werte,
         text=lambda v, d, u: ("%d MIN" % round(v / 60)
                               if d.get("ende_art") == "zeit" else "%d" % v),
         gilt=lambda d: not _endet_selbst(d) or _mit_notbremse(d), zahl=True,
         einzug=lambda d: not _mit_notbremse(d),
         hilfe=lambda d: ("BEI GLEICHSTAND GIBT ES VERLÄNGERUNG, DAS NÄCHSTE TOR ENTSCHEIDET." if not _ohne_ball(d)
                          else "IST DAS ZIEL BIS DAHIN NICHT ERREICHT, IST SCHLUSS." if _mit_notbremse(d)
                          else "NACH DIESER ZEIT IST SCHLUSS." if d.get("ende_art") == "zeit"
                          else "WER DAS ZUERST ERREICHT, GEWINNT.")),
    Feld("tore", "TORE ZUM SIEG", "RUNDE", K.AUTOBALL["tore"],
         lambda d, u: K.AUTOBALL["tore_werte"],
         text=lambda v, d, u: "NUR ZEIT" if not v else "%d" % v,
         gilt=lambda d: not _ohne_ball(d), zahl=True,
         hilfe="WER SO VIELE TORE HAT, GEWINNT SOFORT."),
    Feld("huegel_zeit", "HALTEZEIT", "RUNDE", K.ZONE["haltezeit"],
         lambda d, u: K.ZONE["haltezeiten"],
         text=lambda v, d, u: "%d S" % v,
         gilt=lambda d: _regeln(d)["zone"], zahl=True,
         hilfe="SO LANGE MUSS EIN TEAM IM KREIS MEHR LEUTE HABEN ALS DAS ANDERE."),
    Feld("huegel_verfall", "FORTSCHRITT VERFÄLLT", "RUNDE",
         K.ZONE["verfall_an"], None, schalter=True, einzug=True,
         gilt=lambda d: _regeln(d)["zone"],
         hilfe="AN: DER FORTSCHRITT SINKT WIEDER, WENN KEINER DEN KREIS HÄLT."),
    # Seit 0.34.18: feindliche Spieler (und Bots) stehen auf der Minikarte.
    # Eine Regel des Gastgebers und keine Vorliebe jedes Einzelnen: wer es
    # fuer sich allein einschalten koennte, saehe, was die anderen nicht
    # sehen.
    Feld("gegner_karte", "GEGNER AUF DER MINIKARTE", "RUNDE", False, None,
         schalter=True, gilt=lambda d: _regeln(d)["beute"],
         hilfe="AN: GEGNER STEHEN ALS ROTE PUNKTE AUF DER MINIKARTE, SPIELER WIE BOTS."),
    # Seit 0.34.18: Bots fuellen auf (bots.py). Die Zahl ist, wie viele es
    # insgesamt sein sollen - mit Mannschaften gleichmaessig verteilt. Wer
    # dazukommt, verdraengt einen Bot.
    # Seit 0.34.95: in SCHLACHT steht jede Seite von Anfang an mit so
    # vielen da - wo Menschen fehlen, Bots. Die Regeln zu Bots gelten dort
    # nicht.
    # Seit 0.34.132 je Karte von 1 bis zu dem, was sie traegt (_seiten).
    Feld("schlacht_seite", "JE TEAM", "RUNDE", lambda d: _seiten(d)[1],
         lambda d, u: _seiten(d)[0], zahl=True,
         text=lambda v, d, u: ("%d KÄMPFER" % v) + (" (VIEL!)" if v >= K.SCHLACHT["seite_viel"] else ""),
         # Nicht in STELLUNG und UEBERFALL (seit 0.34.204): dort kommt BLAU in
         # Wellen oder als Kolonne, und ROT sind die Spieler mit VERBUENDETEN.
         gilt=lambda d: bool(_regeln(d).get("schlacht")) and not _regeln(d).get("stellung")
         and not _regeln(d).get("ueberfall"),
         hilfe="SO GROSS IST JEDES TEAM. BOTS ERSETZEN FEHLENDE SPIELER. "
               "WIE VIELE GEHEN, HÄNGT VON DER KARTE AB. AB 42 KANN DAS SPIEL LANGSAMER LAUFEN."),
    # Seit 0.34.129 (gewuenscht): Fahrzeuge und Angriffe kommen in SCHLACHT in
    # Stufen, nach dem Spielverlauf statt nach festen Minuten (K.SCHLACHT
    # freischalten). AUS: alles sofort, wie vorher.
    Feld("freischalten", "FREISCHALTEN", "RUNDE", "normal",
         lambda d, u: ("aus", "schnell", "normal", "langsam"),
         text=lambda v, d, u: {"aus": "AUS - ALLES SOFORT", "schnell": "SCHNELL",
                               "normal": "NORMAL", "langsam": "LANGSAM"}[v],
         # In UEBERFALL steht alles von Anfang an (schlacht.freischalt_stufe).
         gilt=lambda d: bool(_regeln(d).get("schlacht")) and not _regeln(d).get("ueberfall"), rund=True,
         hilfe="PANZER, HELIS UND SCHWERE ANGRIFFE KOMMEN NACH UND NACH DAZU. AUS: ALLES SOFORT."),
    # Seit 0.34.130 (gewuenscht): Hoechstzahl gekaufter Fahrzeuge je Seite
    # (K.SCHLACHT hoechstens_je_seite) nur, wenn eingeschaltet - nur in der
    # erweiterten Ansicht, Vorgabe aus: jede Seite kann beliebig viele haben.
    Feld("fahrzeug_grenze", "FAHRZEUGE BEGRENZEN", "RUNDE", False, None, schalter=True,
         gilt=lambda d: bool(_regeln(d).get("schlacht")),
         hilfe="AN: VON PANZERN, HELIS UND WERFERN HAT JEDES TEAM NUR WENIGE GLEICHZEITIG."),
    # Seit 0.34.180 (gewuenscht): die Bot-Kameraden in STELLUNG abschaltbar.
    # Sonst kaemen sie immer (K.STELLUNG kameraden), auch wer zu zweit allein
    # verteidigen will.
    # Seit 0.34.185 heisst sie KI-UNTERSTUETZUNG (gewuenscht: "einstellen
    # koennen, ob man Friendly-AI-Support hat"), und darunter steht, wie
    # viele es sind.
    # NACHSCHUB in PVP und PVPVE (seit 0.34.216, K.PVP_NACHSCHUB).
    Feld("pvp_nachschub", "NACHSCHUB", "RUNDE", False, None, schalter=True,
         gilt=lambda d: d.get("modus") in K.PVP_NACHSCHUB["modi"],
         hilfe="AN: MIT TAB RUFT JEDER FAHRZEUGE, MECHS UND ABWÜRFE. PUNKTE GIBT ES FÜR ABSCHÜSSE."),
    Feld("pvp_punkte", "STARTPUNKTE", "RUNDE", K.PVP_NACHSCHUB["punkte_start"],
         lambda d, u: K.PVP_NACHSCHUB["punkte_wahl"],
         text=lambda v, d, u: "%d PUNKTE" % v, einzug=True,
         gilt=lambda d: d.get("modus") in K.PVP_NACHSCHUB["modi"] and bool(d.get("pvp_nachschub")),
         hilfe="SO VIELE NACHSCHUBPUNKTE HAT JEDER ZU BEGINN DER RUNDE."),
    Feld("lauftempo", "LAUFTEMPO", "RUNDE", K.LAUFTEMPO["vorgabe"],
         lambda d, u: K.LAUFTEMPO["wahl"], text=lambda v, d, u: "%d %%" % v,
         gilt=_ohne_ball,
         hilfe="SO SCHNELL LAUFEN ALLE, SPIELER WIE BOTS. FAHRZEUGE BLEIBEN GLEICH."),
    Feld("kameraden", "KI-UNTERSTÜTZUNG", "RUNDE", True, None, schalter=True,
         gilt=lambda d: bool(_regeln(d).get("stellung")) or bool(_regeln(d).get("ueberfall")),
         hilfe="AN: BOTS KÄMPFEN AUF EURER SEITE MIT. AUS: NUR DIE SPIELER."),
    # 0: AUTOMATISCH - wie bisher K.STELLUNG kameraden, weniger je weiterem
    # Spieler und nach der Schwierigkeit. Sonst genau so viele.
    Feld("kameraden_zahl", "VERBÜNDETE", "RUNDE", 0, lambda d, u: range(0, K.STELLUNG["kameraden_hoechstens"] + 1),
         text=lambda v, d, u: "AUTOMATISCH" if not v else "%d BOTS" % v, einzug=True,
         gilt=lambda d: (bool(_regeln(d).get("stellung")) or bool(_regeln(d).get("ueberfall")))
         and bool(d.get("kameraden", True)),
         hilfe="WIE VIELE BOTS EUCH HELFEN. AUTOMATISCH: JE MEHR SPIELER, DESTO WENIGER."),
    # UEBERFALL (seit 0.34.195): wie oft jeder wieder einsteigt (an einer
    # Station) und mit wie vielen Nachschubpunkten er anfaengt.
    Feld("uf_leben", "WIEDEREINSTIEG", "RUNDE", K.UEBERFALL["leben"], lambda d, u: K.UEBERFALL["leben_wahl"],
         text=lambda v, d, u: "OHNE GRENZE" if not v else "%d MAL" % v,
         gilt=lambda d: bool(_regeln(d).get("ueberfall")),
         hilfe="SO OFT STEIGT JEDER WIEDER EIN. DAS GEHT NUR AN STATIONEN, DENEN DIE KOLONNE NICHT NAH IST."),
    Feld("uf_punkte", "STARTPUNKTE", "RUNDE", K.UEBERFALL["punkte_start"], lambda d, u: K.UEBERFALL["punkte_wahl"],
         text=lambda v, d, u: "%d PUNKTE" % v,
         gilt=lambda d: bool(_regeln(d).get("ueberfall")),
         hilfe="SO VIELE NACHSCHUBPUNKTE HAT JEDER ZU BEGINN (TAB: FAHRZEUGE, MECHS, ABWÜRFE)."),
    # Seit 0.34.181 je Spielart eine Vorgabe (MODI bots_vorgabe): in den
    # Team-Spielarten ohne Horde (MECHKOENIG, KONVOI, STURMLANDUNG ...) kam mit
    # zwei Menschen sonst nie ein Gegner (gemeldet).
    Feld("bots", "BOTS AUFFÜLLEN BIS", "RUNDE", lambda d: int(_regeln(d).get("bots_vorgabe", 0)),
         lambda d, u: K.BOTS["auffuellen"],
         text=lambda v, d, u: "AUS" if not v else "%d SPIELER" % v,
         gilt=lambda d: _regeln(d)["beute"] and not _regeln(d).get("schlacht"),
         hilfe="BOTS FÜLLEN DIE RUNDE BIS ZU DIESER ZAHL AUF, GLEICH VIELE JE TEAM."),
) + tuple(
    # Seit 0.34.26: Bots fest in eine Mannschaft, egal wie viele Menschen
    # dort sind (Team-Manager im Pausenmenue). Gemeldet: "Sie sollen auf
    # Wahl zu jedem Team hinzugefuegt werden koennen." Je Mannschaft eine
    # Regel, damit es mit einer dritten Mannschaft (K.TEAMS) von selbst
    # mitwaechst. Mit AUFFUELLEN zusammen gilt das Groessere.
    Feld("bots_t%d" % _i, "BOTS IN %s" % _n, "RUNDE", 0,
         lambda d, u: range(0, K.BOTS["je_team_hoechstens"] + 1), zahl=True,
         text=lambda v, d, u: "KEINE" if not v else str(v),
         gilt=lambda d: (_regeln(d)["beute"] and _regeln(d)["teams"]
                         and not _regeln(d).get("schlacht")),
         hilfe="SO VIELE BOTS SPIELEN IMMER IN DIESEM TEAM MIT.")
    for _i, _n in enumerate(K.TEAMS["namen"])
) + (
    Feld("bots_dazu", "BOTS DAZU", "RUNDE", 0,
         lambda d, u: range(0, K.BOTS["je_team_hoechstens"] + 1), zahl=True,
         text=lambda v, d, u: "KEINE" if not v else str(v),
         gilt=lambda d: _regeln(d)["beute"] and not _regeln(d)["teams"],
         hilfe="SO VIELE BOTS SPIELEN IMMER MIT, JEDER GEGEN JEDEN."),
    # Seit 0.34.29: die zielorientierte KI (bot_goap.py, docs/KI.md) neben
    # der klassischen. Eine Regel und kein Umbau: so laesst sich beides in
    # derselben Runde vergleichen, und die klassische bleibt, bis die neue
    # in allem besser ist.
    # Seit 0.34.96 GOAP als Vorgabe (gewuenscht).
    Feld("bot_ki", "BOT-KI", "RUNDE", "goap",
         lambda d, u: K.GOAP["arten"],
         text=lambda v, d, u: v.upper(), rund=True,
         gilt=lambda d: _regeln(d)["beute"],
         hilfe="GOAP: DIE BOTS PLANEN SELBST UND ARBEITEN ZUSAMMEN. KLASSISCH: EINFACHE, FESTE REGELN."),
    # Seit 0.34.96: ob die Funksprueche der Bots ueber ihnen stehen. Bisher
    # fest aus (K.BOTS callouts); gesprochen wird so oder so.
    Feld("funk", "FUNKSPRÜCHE DER BOTS", "RUNDE", False, None, schalter=True,
         gilt=lambda d: _regeln(d)["beute"],
         hilfe="WAS DIE BOTS DEINES TEAMS FUNKEN, STEHT ALS UNTERTITEL ÜBER IHNEN."),
    # ── Die Gegner
    Feld("schwierigkeit", "SCHWIERIGKEIT", "GEGNER", K.SCHWIERIGKEIT_VORGABE,
         lambda d, u: K.SCHWIERIGKEIT,
         text=lambda v, d, u: K.SCHWIERIGKEIT[v]["name"] + _empfehlung(v, d, u),
         # Seit 0.34.179 auch in den neuen Spielarten (MODI stufen=True).
         gilt=lambda d: _regeln(d)["gegner"] or bool(_regeln(d).get("stufen")),
         hilfe="WIE VIELE GEGNER KOMMEN UND WIE STARK SIE SIND. DAHINTER STEHT, WAS FÜR EUCH PASST."),
    Feld("bosse", "BOSSE", "GEGNER", True, None, schalter=True,
         gilt=lambda d: _regeln(d)["gegner"],
         hilfe="AN: IN JEDER FÜNFTEN WELLE KOMMT EIN BOSS."),
    # Seit 0.34.30: Zombies und Bosse mit der zielorientierten KI
    # (gegner_goap.py, docs/KI.md Schritt 3) - wie BOT-KI eine Regel neben
    # der klassischen.
    Feld("gegner_ki", "GEGNER-KI", "GEGNER", "klassisch",
         lambda d, u: K.GOAP["arten"],
         text=lambda v, d, u: v.upper(), rund=True,
         gilt=lambda d: _regeln(d)["gegner"],
         hilfe="GOAP: DIE GEGNER PLANEN SELBST. KLASSISCH: EINFACHE, FESTE REGELN."),
    # ── Die Ausruestung
    Feld("loadouts", "AUSRÜSTUNG", "AUSRÜSTUNG", K.GEFECHT["loadouts"],
         lambda d, u: K.GEFECHT["loadout_arten"],
         text=lambda v, d, u: {"alles": "JEDER HAT ALLES",
                               "eigenes": "EIGENES LOADOUT",
                               "gleich": "EINES FÜR ALLE"}[v], rund=True, gilt=_ohne_ball,
         hilfe=lambda d: {"alles": "JEDER HAT JEDE WAFFE DABEI.",
                          "gleich": "ALLE SPIELEN MIT DENSELBEN WAFFEN."}.get(
             d.get("loadouts"), "JEDER SPIELT MIT DEM LOADOUT, DAS ER UNTER AUSRÜSTUNG GEWÄHLT HAT.")),
    Feld("loadout_nr", "LOADOUT", "AUSRÜSTUNG", 0, _loadout_nummern,
         text=_loadout_name,
         gilt=lambda d: _ohne_ball(d) and d.get("loadouts") == "gleich",
         rund=True, einzug=True,
         hilfe="DIESES LOADOUT TRAGEN ALLE. ZUR WAHL STEHEN DEINE EIGENEN."),
    # Seit 0.34.91: mit Loadouts spielt jeder eine Klasse (gewuenscht,
    # Vorgabe an). Wer ohne Klasse kommt, spielt K.KLASSE_PFLICHT_ERSATZ.
    Feld("klasse_pflicht", "KLASSE PFLICHT", "AUSRÜSTUNG",
         K.GEFECHT["klasse_pflicht"], None, schalter=True, einzug=True,
         gilt=lambda d: _ohne_ball(d) and d.get("loadouts") in ("eigenes", "gleich"),
         hilfe="JEDER SPIELT EINE KLASSE. WER KEINE GEWÄHLT HAT, SPIELT SCHÜTZE."),
    # Seit 0.34.79: die Faehigkeit der Klasse (Taste C) auch im Gefecht.
    # Ohne Loadouts gibt es keine Klasse, also auch keine Faehigkeit.
    # Seit 0.34.85 auch in JEDER HAT ALLES: dort hat jeder jedes Werkzeug.
    Feld("faehigkeiten", "FÄHIGKEITEN / WERKZEUGE", "AUSRÜSTUNG",
         K.GEFECHT["faehigkeiten"], None, schalter=True, einzug=True, gilt=_ohne_ball,
         hilfe="KISTEN, FALLEN, GESCHÜTZE UND DROHNEN AUF TASTE C. HAT JEDER ALLES, WECHSELT X DAS WERKZEUG."),
    Feld("knapp", "MUNITION KNAPP", "AUSRÜSTUNG", False, None, schalter=True, gilt=_ohne_ball,
         hilfe="AN: MUNITION GEHT AUS UND LIEGT IN KISTEN AUF DER KARTE. AUS: UNENDLICH VIEL."),
    # Seit 0.34.157 (gewuenscht): wie viele Magazine man je Waffe hat.
    Feld("magazine", "MAGAZINE JE WAFFE", "AUSRÜSTUNG", K.MUNITION["magazine"],
         lambda d, u: range(1, K.MUNITION["magazine_hoechstens"] + 1), zahl=True, einzug=True,
         gilt=lambda d: _ohne_ball(d) and bool(d.get("knapp")),
         hilfe="SO VIELE MAGAZINE HAT JEDE WAFFE ALS VORRAT. WURFWAFFEN BLEIBEN GLEICH."),
    Feld("medkits", "MEDKITS BEIM EINSTIEG", "AUSRÜSTUNG",
         K.GEFECHT["start_medkits"],
         lambda d, u: range(0, K.GEFECHT["start_medkits_hoechstens"] + 1),
         zahl=True, gilt=_ohne_ball, hilfe="SO VIELE MEDKITS HAT JEDER BEI JEDEM EINSTIEG DABEI."),
    Feld("medkit_spawn", "MEDKITS AUF DER KARTE", "AUSRÜSTUNG",
         K.GEFECHT["medkits_spawnen"], None, schalter=True, gilt=_ohne_ball,
         hilfe="AN: AUF DER KARTE LIEGEN MEDKITS ZUM AUFSAMMELN."),
    Feld("rpg", "RAKETENWERFER", "AUSRÜSTUNG", K.GEFECHT["rpg"], None,
         schalter=True, gilt=_ohne_ball, hilfe="AN: HIN UND WIEDER LIEGT EIN RAKETENWERFER MIT EINEM SCHUSS AUF DER KARTE."),
    Feld("rpg_lenkung", "MIT ZIELERFASSUNG", "AUSRÜSTUNG",
         K.GEFECHT["rpg_lenkung"], None, schalter=True, einzug=True,
         gilt=lambda d: _ohne_ball(d) and bool(d.get("rpg")),
         hilfe="AN: DIE RAKETE FLIEGT DEM ERFASSTEN ZIEL HINTERHER."),
    Feld("mg_schub", "MG-RÜCKSTOSS SCHIEBT", "AUSRÜSTUNG", False, None,
         schalter=True, gilt=_ohne_ball,
         hilfe="AN: JEDER MG-SCHUSS SCHIEBT DICH ZURÜCK. AUS: DAS MG MACHT NUR LANGSAMER."),
    # ── Der Einstieg
    Feld("schutz", "EINSTIEGSSCHUTZ", "EINSTIEG", K.GEFECHT["schutz_an"],
         None, schalter=True, gilt=_ohne_ball, hilfe="AN: NACH DEM EINSTIEG BIST DU KURZ UNVERWUNDBAR."),
    # ── Spielerkosmetik (spielerkosmetik.py). Steht in keinem Menue: der
    # Gastgeber entscheidet es beim Start - MIT oder OHNE KOSMETIK -, und
    # mit Kosmetik geht es erst, wenn alle alles geladen haben. Hier steht
    # es nur, damit die Entscheidung mit den Regeln zu den Gaesten kommt.
    Feld("kosmetik", "KOSMETIK", "AUSRÜSTUNG", False, None,
         schalter=True, gilt=lambda d: False),
)

NACH_NAME = {f.schluessel: f for f in FELDER}

# Was die einfache Ansicht der Rundentafel zeigt (seit 0.32). Gemeldet:
# "Menues fuer neue Spieler: Rundeneinstellungen in einfach und
# erweitert." Wer zum ersten Mal eine Runde aufmacht, soll Spielart,
# Karte, Dauer und Ausruestung sehen und nicht sechzehn Zeilen. Alles
# andere steht unter ERWEITERT und behaelt dort seinen Wert, auch wenn
# es gerade nicht zu sehen ist.
EINFACH = ("modus", "karte", "runden", "ende_art", "ende_wert", "tore", "bots", "kameraden", "kameraden_zahl",
           "uf_leben", "uf_punkte",
           "schlacht_seite", "freischalten",
           "huegel_zeit", "schwierigkeit", "loadouts", "loadout_nr",
           "faehigkeiten")
for _f in FELDER:
    _f.einfach = _f.schluessel in EINFACH
GRUPPEN = ("RUNDE", "GEGNER", "AUSRÜSTUNG", "EINSTIEG")


def vorgabe(**ueber) -> dict:
    """Eine Sammlung mit allen Vorgaben; `ueber` setzt einzelne davon."""
    d = {}
    for f in FELDER:
        d[f.schluessel] = f.vorgabe(dict(d, **ueber))
    d.update(ueber)
    return saeubern(d)


def _passend(f: Feld, v, d, umfeld):
    """v, wenn es erlaubt ist - sonst None."""
    if f._erlaubt is not None:
        try:
            if f._erlaubt(v):
                return v
        except TypeError:          # eine Liste als Spielart, von aussen
            return None
    werte = f.gueltige(d, umfeld)
    if f.schalter:
        return v if isinstance(v, bool) else None
    if f.zahl and werte:
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            return None
        v = max(min(werte), min(max(werte), v))
        return int(v) if float(v).is_integer() else float(v)
    return v if v in werte else None


def saeubern(roh, umfeld=None) -> dict:
    """Aus beliebigem Input eine gueltige Sammlung.

    Der Reihe nach, weil manche Werte von frueheren abhaengen: welche
    Endwerte erlaubt sind, haengt an der Endart, und die Vorgabe dafuer
    an der Spielart. Was fehlt oder nicht passt, bekommt die Vorgabe -
    auch dann, wenn die Regel bei dieser Spielart gar nicht gilt: wer
    danach die Spielart wechselt, soll einen vernuenftigen Wert
    vorfinden und keinen leeren.
    """
    roh = roh if isinstance(roh, dict) else {}
    d = {}
    for f in FELDER:
        v = _passend(f, roh.get(f.schluessel), d, umfeld)
        if f.schluessel == "ende_art" and _mit_notbremse(d):
            v = "zeit"          # eine Hoechstdauer ist eine Zeit
        if v is None:
            v = f.vorgabe(d)
            v = _passend(f, v, d, umfeld)
            if v is None:
                werte = f.werte(d, umfeld)
                v = werte[0] if werte else f.vorgabe(d)
        d[f.schluessel] = v
    return d


def sichtbar(d, erweitert: bool = True) -> list:
    """Die Felder, die bei dieser Sammlung zaehlen, in Menuereihenfolge.

    erweitert=False: nur die aus EINFACH.
    """
    return [f for f in FELDER if f.gilt(d) and (erweitert or f.einfach)]


def verborgen_geaendert(d, umfeld=None) -> list:
    """Erweiterte Regeln, die gelten und nicht auf der Standardrunde stehen.

    Fuer die einfache Ansicht: wer dort nur Spielart und Karte sieht,
    soll trotzdem erfahren, dass unter ERWEITERT etwas verstellt ist -
    sonst wundert er sich, warum die Munition knapp ist.
    """
    standard = standardrunde(umfeld)
    raus = []
    for f in FELDER:
        if f.einfach or not f.gilt(d):
            continue
        # Verglichen mit der Vorgabe *dieser* Spielart, nicht mit der
        # Standardrunde: deren Spielart hat andere Vorgaben.
        if d.get(f.schluessel) != f.vorgabe(d) and \
                d.get(f.schluessel) != standard.get(f.schluessel):
            raus.append(f)
    return raus


def standardrunde(umfeld=None) -> dict:
    """Die Runde, die eine frische Lobby plant (K.STANDARDRUNDE).

    Fehlt die Karte auf dieser Platte, die eingebaute: eine Standardrunde,
    die nicht startet, waere das Gegenteil von dem, wofuer sie da ist.
    """
    d = dict(K.STANDARDRUNDE)
    if d.get("karte") and d["karte"] not in _karten(d, umfeld):
        d["karte"] = ""
    return saeubern(d, umfeld)


def meine_standardrunde(eigene=None, umfeld=None) -> dict:
    """Die eigene Standardrunde des Spielers (seit 0.34.138), sonst
    K.STANDARDRUNDE. Was nicht (mehr) gilt - eine Karte, die fehlt, ein
    Wert aus einer alten Fassung -, raeumt saeubern weg."""
    if isinstance(eigene, dict) and eigene.get("modus"):
        d = dict(eigene)
        if d.get("karte") not in _karten_passend(d, umfeld):
            # Fehlt sie, oder passt sie nicht (mehr) zur Spielart (seit 0.34.204).
            d["karte"] = _karte_wechsel(d, umfeld)
        return saeubern(d, umfeld)
    return standardrunde(umfeld)


def verstellen(d: dict, schluessel: str, schritt: int = 1,
               umfeld=None) -> None:
    """Eine Regel einen Schritt weiter oder zurueck, an Ort und Stelle.

    Liegt der Wert zwischen zwei Stufen (von der Kommandozeile), geht es
    zur naechsten Stufe in der gewuenschten Richtung, nicht zwei weiter.
    Wechselt die Endart, bekommt der Endwert die Vorgabe der neuen: fuenf
    Minuten sind nicht fuenf Abschuesse.
    """
    f = NACH_NAME.get(schluessel)
    if f is None:
        return
    werte = f.werte(d, umfeld)
    if not werte:
        return
    jetzt = d.get(schluessel)
    if jetzt in werte:
        i = werte.index(jetzt) + schritt
    elif f.zahl and isinstance(jetzt, (int, float)):
        if schritt > 0:
            groesser = [i for i, w in enumerate(werte) if w > jetzt]
            i = groesser[0] if groesser else len(werte) - 1
        else:
            kleiner = [i for i, w in enumerate(werte) if w < jetzt]
            i = kleiner[-1] if kleiner else 0
    else:
        i = 0
    if f.rund or f.schalter:
        i %= len(werte)
    else:
        i = max(0, min(len(werte) - 1, i))
    d[schluessel] = werte[i]
    if schluessel == "modus":
        modus_folgen(d, umfeld)
    if schluessel in ("ende_art", "modus"):
        d["ende_wert"] = _ende_vorgabe(d)
    neu = saeubern(d, umfeld)
    d.clear()
    d.update(neu)


def modus_folgen(d: dict, umfeld=None) -> None:
    """Nach einem Wechsel der Spielart, an Ort und Stelle - im Menue
    (verstellen) und seit 0.34.204 auch in der Lobby (plan_verstellen), wo
    die Karte bis dahin stehen blieb, auch wenn die Spielart dort gar nicht
    ging.

    SCHLACHT ist fuer die grosse Karte gedacht und wird nach Abschuessen
    gespielt (seit 0.34.95) - beides als Vorschlag, der Gastgeber kann es
    danach verstellen. STELLUNG (seit 0.34.173) und UEBERFALL (seit
    0.34.195) haben ihre eigene Karte. Jede andere Spielart bekommt, wenn
    die Karte nicht zu ihr passt, eine, die passt (_karte_wechsel).
    """
    if _regeln(d).get("schlacht"):
        karte = _eigene_karte(d)
        if karte in _karten_passend(d, umfeld):
            d["karte"] = karte
        d["ende_art"] = "abschuesse"
    if d.get("karte") not in _karten_passend(d, umfeld):
        d["karte"] = _karte_wechsel(d, umfeld)


def wirksam(d: dict, schluessel: str):
    """Der Wert, der in der Runde wirkt (seit 0.34.204): steht die Regel bei
    dieser Spielart nicht da, ihre Vorgabe - ein Wert, den man nicht sieht,
    soll nichts verstellen."""
    f = NACH_NAME[schluessel]
    if f.gilt(d) and schluessel in d:
        return d[schluessel]
    return f.vorgabe(d)


def _empfehlung(v, d, u) -> str:
    """Hinter der Schwierigkeit: was fuer die Menschen in der Lobby passt
    (seit 0.34.179). Ohne Zahl (kein Umfeld) nichts."""
    try:
        menschen = int((u or {}).get("menschen", 0))
    except (TypeError, ValueError, AttributeError):
        return ""
    if menschen <= 0:
        return ""
    soll = K.empfohlene_stufe(d.get("modus", K.MODUS_VORGABE), menschen)
    if soll == v:
        return " (EMPF.)"
    return " (EMPF. %s)" % K.SCHWIERIGKEIT[soll]["name"]


def anzeige(d: dict, schluessel: str, umfeld=None) -> str:
    f = NACH_NAME[schluessel]
    return f.text(d.get(schluessel, f.vorgabe(d)), d, umfeld)


def kurz(d: dict, umfeld=None) -> str:
    """Eine Zeile fuer den Rundenplan: Spielart, Karte, das Wichtigste."""
    teile = [anzeige(d, "modus", umfeld), anzeige(d, "karte", umfeld)]
    r = _regeln(d)
    if r["runden"]:
        teile.append("%d RUNDEN" % d["runden"])
    elif r.get("ball"):
        teile.append(anzeige(d, "ende_wert", umfeld))
        if d.get("tore"):
            teile.append("%d TORE" % d["tore"])
    elif r["zone"]:
        teile.append("%d S" % d["huegel_zeit"])
    elif not _endet_selbst(d):
        teile.append(anzeige(d, "ende_wert", umfeld)
                     + ("" if d["ende_art"] == "zeit" else (" PKT." if r.get("ende_punkte") else " ABSCH.")))
    if r["gegner"] or r.get("stufen"):
        teile.append(anzeige(d, "schwierigkeit", umfeld))
    return "  ".join(teile)
