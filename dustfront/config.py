"""
DUSTFRONT - Konfiguration und Inhalte
=====================================

Hier stehen alle Zahlen und Tabellen. Im restlichen Code steht keine einzige
frei schwebende Zahl, die man zum Ausbalancieren suchen muesste.

Aufgeteilt in drei Bereiche:

    TECHNIK     Aufloesung, Zeitschritt, Fenster. Aendert man selten.
    GEFUEHL     Beschleunigung, Rueckstoss, Kameraruckeln. Daran schraubt man.
    INHALTE     Kacheln, Waffen, Gegner. Das waechst spaeter.

Neue Waffen, Gegner oder Kacheln kommen als Eintrag in die passende Tabelle,
nicht als neue Klasse.
"""

from __future__ import annotations

# ══════════════════════════════════════════════════ TECHNIK

GAME_W, GAME_H = 640, 360        # Aufloesung, in der gerechnet und gezeichnet wird
TILE = 32                        # Kantenlaenge einer Kachel in Pixeln
WELT_PLATZ_RINGE = 20            # Welt.platz_innen: so viele Ringe (je halbe Kachel) sucht es nach freiem Boden
START_FENSTER = (1280, 720)

FIXED_DT = 1.0 / 120.0           # fester Simulationsschritt
MAX_SCHRITTE = 5                 # Notbremse, falls ein Bild sehr lange braucht
# Grosse Schlachten (seit 0.34.242): frisst das Rechnen mehr als `an` der Zeit
# eines Kerns, rechnet die Welt in doppelt so langen Schritten; unter `aus`
# (gemessen im groben Takt) wieder fein. Sonst rechnet das Spiel nur noch und
# zeichnet kaum: ab 100 % brachen die FPS auf 10 bis 20 ein.
TAKT_GROB = dict(an=0.40, aus=0.16, glaetten=0.04)
ZIEL_FPS = 0                     # 0 = unbegrenzt, Begrenzung kommt aus den Optionen

# Zeichenreihenfolge innerhalb einer Ebene
SCHICHT_BODEN, SCHICHT_DEKAL, SCHICHT_OBJEKT, SCHICHT_FLUG = 0, 1, 2, 3

# ══════════════════════════════════════════════════ FARBEN

# Uebernommen aus den Mockups, damit Menue und Spiel zusammenpassen.
C_VOID = (9, 6, 5)
C_BODEN = (46, 36, 27)
C_BODEN_2 = (39, 30, 22)
C_FUGE = (30, 22, 16)
C_WAND = (64, 52, 39)
C_WAND_OBEN = (92, 76, 56)
C_WAND_KANTE = (28, 21, 15)

# Der Wuestensatz. Heller, gelber, ohne Platten und ohne Nieten - Sand
# hat keine Fugen. Die Wand ist Lehm und Fels statt Blech: eine Karte im
# Freien darf nicht aussehen wie ein Gang im Rumpf, sonst haette man sie
# sich sparen koennen.
C_SAND = (96, 79, 54)
C_SAND_KORN = (116, 97, 66)
C_SAND_DUNKEL = (72, 58, 40)
C_FELS = (110, 92, 66)
C_FELS_OBEN = (146, 124, 90)
C_FELS_KANTE = (56, 44, 31)
C_CREAM = (238, 226, 203)
C_AMBER = (232, 163, 61)
C_ORANGE = (226, 98, 47)
C_RUST = (150, 60, 30)
C_TEAL = (63, 210, 192)
C_TEAL_DK = (28, 96, 90)
C_MUTED = (131, 108, 82)
C_MUTED_DK = (84, 66, 49)
C_RED = (203, 62, 42)
# Seit 0.34.151 hier statt in rustfront_menu.py: was nur das Hauptmenue
# braucht (Boden der Hintergrundszene, Linien und Tafeln).
C_AMBER_LT = (250, 208, 133)
C_GROUND = (33, 23, 16)
C_GROUND_DK = (23, 15, 11)
C_GROUND_LT = (46, 33, 23)
C_PANEL = (14, 10, 8)
C_LINE = (74, 52, 34)
C_LINE_DK = (46, 32, 21)
# Die zwei Seiten (seit 0.34.147, gewuenscht: "klarere Farben ... sodass Orange
# immer das eine und Blau immer das andere ist"): ROT ist Orange, BLAU ist
# Blau - ueberall gleich, egal auf welcher Seite man selbst steht. Zombies gruen.
C_TEAM_ORANGE = (255, 138, 30)
C_TEAM_ORANGE_DK = (156, 72, 18)
C_TEAM_BLAU = (52, 136, 255)
C_TEAM_BLAU_DK = (26, 66, 142)
C_ZOMBIE = (98, 214, 72)
C_HULL = (170, 152, 112)
C_HULL_DK = (108, 94, 66)
C_HULL_SH = (58, 47, 32)
C_BLUT = (96, 30, 22)

# ══════════════════════════════════════════════════ GEFUEHL

# Tempo. Etwas langsamer als bis 0.26, und aus einem gemessenen Grund:
# auf Distanz war kaum zu treffen. Nachgebaut mit denselben Regeln wie
# Spieler.schritt(), ein Ziel, das Haken schlaegt, und ein Schuetze, der
# ideal vorhaelt - Trefferquote mit dem Sturmgewehr auf 470 Pixel:
#
#     bis 0.26, gehend (132)          20 %
#     bis 0.26, sprintend (205)       13 %
#     jetzt (108, kein Sprint)        23 %
#
# Der groesste Hebel war dabei nicht das Tempo, sondern der Sprint: er
# machte jedes flüchtende Ziel auf offenem Sand fast unerreichbar. Er ist
# darum durch den Dash ersetzt - schnell sein geht weiter, aber nur kurz
# und nur, wenn man es sich einteilt.
#
# Die Beschleunigung ist bewusst nur leicht gesenkt. Weniger davon macht
# Treffen gemessen **schwerer**, nicht leichter: das Ziel steckt dann
# laenger in einer Richtungsaenderung, und auf die kann man nicht
# vorhalten (110 px/s mit 600 Beschleunigung: 19,6 % gegen 23,4 % mit 1250).
# Tempo aller Figuren und Geschosse (seit 0.34.43). Gemeldet: "Das Ganze
# erscheint mir ein bisschen zu schnell, nicht wirklich erkennbar ... ich
# wollte, dass sich das ein bisschen wie RimWorld anschaut ... das
# Bewegungstempo ist viel zu schnell. Mach das Bewegungstempo bei allen
# langsamer, und dass die Shells ein kleines bisschen langsamer fliegen."
# Die Zahlen unten (SPIELER, GEGNER, BOSSE, WAFFEN) bleiben, wie sie
# abgestimmt sind; diese Faktoren gelten fuer alle zugleich, damit das
# Verhaeltnis (der Renner ist schneller als ein Spieler ...) bleibt.
BEWEGUNG = dict(
    lauf=0.65,                # x Lauftempo von Spielern, Bots, Gegnern und Bossen
    geschoss=0.8,             # x Tempo jedes Geschosses (die Reichweite bleibt)
)

# Zurufe (seit 0.34.50): jeder Bot sagt den Bots in Sprechweite
# (K.TRUPP["sprech_weite"]), was er sieht - nicht im selben Augenblick,
# ein Satz dauert. Daneben der Funk der Anfuehrer (K.TRUPP["funk_dauer"]).
# Gemeldet: "zwei separate Kommunikationssysteme ... alle Bots mit Bots in
# der Naehe sprechen ... Das Sprechen muss dabei nicht instant sein."
SPRECHEN = dict(
    dauer=(0.8, 1.4),         # so lange dauert ein Zuruf, bis die anderen ihn haben (s)
    wiederholen=6.0,          # denselben Gegner sagt er erst nach so langer Zeit wieder an
    gedaechtnis=6.0,          # so lange weiss einer, was ihm zugerufen wurde
    zeigen=12,                # so viele Zurufe zeigt der Testmodus unten links
)

# Sprinten (seit 0.34.50) - nur die Bots, der Spieler kann es (noch) nicht.
# Gemeldet: "ein nettes Feature waere, dass die Bots sprinten koennen ...
# mit einer bestimmten Sprintausdauer, in passenden Situationen, zum
# Beispiel unter Panik, wenn eine Granate eingeschlagen ist."
SPRINT = dict(
    faktor=1.5,               # x Lauftempo beim Sprinten
    dauer=3.0,                # so viele Sekunden reicht volle Ausdauer
    erholung=0.25,            # so viel Ausdauer (Anteil) kommt je Sekunde ohne Sprint zurueck
    mindest=0.35,             # so viel muss da sein, um einen Sprint zu beginnen
    staub_takt=0.08,          # so oft wirbelt er Staub auf (s)
)

SPIELER = dict(
    radius=9.0,
    # Pixel pro Sekunde bei vollem Lauf (war 132, dann 108; seit 0.34.43 mal
    # BEWEGUNG["lauf"])
    # Seit 0.34.135 1,3 mal so schnell (gewuenscht: "Spieler sind extrem langsam").
    tempo=108.0 * BEWEGUNG["lauf"] * 1.3,
    beschleunigung=1150.0,    # wie schnell das Tempo erreicht wird (war 1250)
    bremsung=1400.0,          # wie schnell er steht, wenn man loslaesst (war 1500)
    leben=100.0,
    # Kein Unverwundbarkeitsfenster nach einem Treffer. Es gab einmal
    # eines (0.6 s) und es war ein Fehler: von einer Schrotladung zaehlte
    # genau ein Kuegelchen, und Getroffene blinkten wie frisch
    # eingestiegen. Schutz gibt es nur nach dem Einstieg, siehe
    # GEFECHT["schutz"].
    stiefel_abstand=26.0,     # Pixel zwischen zwei Staubwolken
)

# Fussspuren im Schnee (seit 0.34.256 ein Fuss nach dem anderen). Die Masse
# richten sich nach der Figur: sie ist 18 px breit (radius 9), ein Stiefel
# also halb so lang, und die Fuesse setzen unter den Schultern auf.
FUSSSPUR = dict(
    schritt=18.0,             # Pixel von einem Fuss zum anderen
    quer=3.5,                 # so weit links und rechts der Laufrichtung
    hinten=5.0,               # so weit hinter der Mitte der Figur
    laenge=9.0,
    breite=4.4,
    auswaerts=7.0,            # Grad, um die die Fussspitze nach aussen zeigt
    farbe=(67, 105, 128),
    deckkraft=130,
    dauer=24.0,               # Sekunden, bis eine Spur verweht ist
    hoechstens=900,
)

# Der Dash ersetzt den Sprint.
#
# Zwei Ladungen, die sich **nacheinander** wieder fuellen: erst die eine,
# dann die andere. Wer beide verbraucht, wartet also doppelt so lange auf
# die zweite - das ist der Unterschied zum Sprint, den man einfach
# gedrueckt hielt. Ein Dash ist eine Entscheidung.
#
# Ein Stoss von 0,16 s auf 430 px/s bringt rund 70 Pixel - gut zwei
# Kacheln. Genug, um aus einem Feuer, einer Stampferwelle oder einer
# Schusslinie zu kommen; zu wenig, um damit ueber die Karte zu reisen.
DASH = dict(
    ladungen=3,               # seit 0.31 drei statt zwei
    nachladen=2.7,            # Sekunden je Ladung, eine nach der anderen (vorher 3.4)
    tempo=430.0,              # Pixel pro Sekunde waehrend des Stosses
    dauer=0.16,               # so lange haelt der Stoss
    sperre=0.30,              # frueher geht der naechste nicht
    auslauf=1.25,             # am Ende auf so viel Lauftempo abgefangen
    staub=10,                 # Staubwolken beim Absprung
    bild_ausklang=0.08,       # Windfahne verblasst kurz nach dem Stoss
    bild_wind_start=(0.0, 0.045, 0.090),
    bild_wind_aufbau=0.04,
    bild_wind_abstand=(22, 34, 46),
    bild_wind_laenge=(9, 7, 5),
    bild_wind_seite=(0, -4, 4),
    bild_wind_hell=(190, 190, 184),
    bild_wind_dunkel=(103, 99, 91),
)

MUENDUNGSFEUER = dict(
    versatz=10.0,             # Lichtkern liegt vor der Laufspitze
    # Bis so weit von der Figur (px) haengt der Blitz an ihr (seit 0.34.160,
    # Welt.muendung_anker) - weiter weg ist es ein Fahrzeug oder Geschuetz.
    anker_weite=40.0,
)

KAMERA = dict(
    # je hoeher, desto straffer klebt sie am Spieler. Bis 0.32.5 waren es
    # 11: beim Laufen hing das Bild 10 Pixel hinterher und zog nach dem
    # Anhalten sichtbar nach - mit Zoom vergroessert (gemeldet). Mit 15
    # sind es 7.
    nachlauf=15.0,
    maus_zug=0.26,            # wie weit sie in Blickrichtung vorlaeuft
    maus_max=54.0,
    # Experimentell, Barrierefreiheit "BLICK VORAUS" (seit 0.32, aus als
    # Vorgabe): ein unsichtbarer Punkt vor der Waffe, in Blickrichtung,
    # ist die Bildmitte. Wie weit vorn, stellt jeder selbst ein
    # (einstellungen.py, kamera_blick_weite; Vorgabe 70, bis 0.32.5 fest 110).
    blick_nachlauf=6.0,       # weicher als sonst: Drehen soll nicht reissen
)

# Beim Zeichnen dreht sich ein Wesen erst, wenn sein Blick sich um so viele
# Grad geaendert hat (seit 0.34.96, render._gezeigter_winkel) - kleiner als
# eine Drehstufe der Bilder (3 Grad), damit Zielen genau bleibt.
# Gedrehte Bilder (seit 0.34.141, core.drehen_mittig): pygame.transform.rotate
# liefert je nach Winkel gerade oder ungerade Breiten, und die Mitte des Bildes
# lag dann mal auf, mal zwischen zwei Pixeln - beim Drehen sprang alles um einen
# halben Spielpixel hin und her (gemeldet: "Fahrzeuge zittern stark"). Jetzt
# wird ein `fein`-fach vergroessertes Bild gedreht und genau um die Mitte herum
# wieder abgetastet: ungerade Breite und Hoehe, die Mitte immer auf demselben
# Pixel. `an`: aus = wie vor 0.34.141.
DREHEN = dict(
    an=True, fein=4,
    # Hoechstens so viele Bilder (Figuren, Tuerme, Hubschrauber ...) werden je
    # Bild der Welt neu gedreht; die uebrigen zeigen fuer dieses Bild den
    # naechsten schon gedrehten Winkel, wenn einer hoechstens `naechster` Grad
    # daneben liegt (seit 0.34.207, core.SPARSAM). Kam man in UEBERFALL an
    # die Kolonne, drehten sich 40 Bots in neue Winkel: rund zehn Drehungen
    # je Bild, ueber 10 ms.
    neu_je_bild=4, naechster=12,
)

FIGUR_DREH_RUHE = 2.6

# Was hoch ueber allem fliegt (seit 0.34.96, die Spaehdrohne): so viele
# Pixel ueber ihrem Schatten, so viel groesser, Schatten so versetzt.
HOCH_OBEN = dict(hoehe=26, gross=1.25, schatten=(6, 10))

# Namen und Balken der Insassen eines Luftfahrzeugs (seit 0.34.189): sie
# stehen ueber dem Heli, wo er gezeichnet ist (also um seine Hoehe nach
# oben), nicht bei seinem Schatten am Boden. `ueber`: so weit ueber seiner
# Mitte, als Anteil von achse + kreis (der halben Laenge); `zeile`: so viele
# Pixel steht der Schuetze ueber dem Piloten.
LUFT_SCHILD = dict(ueber=0.55, zeile=14)

# Das Zielfernrohr (seit 0.34.96, Waffen mit scope=True): mit der rechten
# Maustaste laeuft das Bild weit zum Mauszeiger (zug, hoechstens weite),
# und um den Zeiger ist ein Kreis von `linse` Weltpixeln klar - auch im
# Nebel, aber nur bis zum Zeiger: die erste Mauer oder ein Fahrzeug auf
# dem Weg dorthin haelt den Blick an.
SCOPE = dict(zug=0.82, weite=1500.0, linse=72.0, ring=(36, 30, 24), fadenkreuz=(214, 64, 48))

# Sichtweite im Gefecht (Mausrad, seit 0.30). 1 ist das normale Bild; mehr
# heisst: mehr Welt im Bild, kleiner gezeichnet. Alles ausserhalb des
# normalen Bildes liegt im **Nebel**: man sieht das Gelaende gedaempft,
# aber keine Wesen - keine Gegner, keine Mitspieler, keine Granaten. Ein
# weiterer Blick ist damit Ueberblick, kein Vorteil.
# Aufs Fenster bringen (seit 0.34.77, core.App.viewport_rechnen): liegt das
# Fenster so nah an einem ganzen Vielfachen von 640 x 360, rastet die
# Vergroesserung darauf ein - der Rest wird abgeschnitten oder bleibt als
# schmaler Rand. Bei krummen Faktoren (1919 Pixel breit = 2,998) wurden
# sonst manche Pixelreihen doppelt statt dreifach gezeigt, an festen
# Stellen des Bildschirms, und alles, was darunter durchlief, veraenderte
# beim Umschauen seine Textur (gemeldet mit zwei Bildern).
FENSTER_EINRASTEN = 0.04
# Nach oben (das Bild wird groesser als das Fenster) nur, solange je Seite
# hoechstens so viele Spielpixel wegfallen (seit 0.34.200): 1919 x 1079
# rastet weiter auf 3x ein, ein maximiertes Fenster auf 1366 x 768 (705
# hoch) nicht mehr - es verlor oben und unten fast 4 Pixel der Anzeige.
FENSTER_EINRASTEN_UEBER = 1.0
# So viel Platz bleibt im Fenstermodus um das Fenster frei (Breite, Hoehe;
# seit 0.34.200): Titelleiste und Taskleiste. Ist die AUFLOESUNG groesser
# als der Bildschirm weniger das, wird das Fenster kleiner angelegt.
FENSTER_PLATZ = (16, 96)

# Abtastraster fuer alles, was skaliert aufs Bild kommt (seit 0.34.77,
# render.Renderer._tiefen_plan und Gefecht._zoom_zeichnen): Breiten, die
# von der genauen um so viele Pixel abweichen duerfen, damit ein kleines
# Raster passt, und das groesste Raster in Weltpixeln. Groesser heisst:
# die Hilfsflaeche wird um so viel breiter.
TIEFENRASTER = dict(
    versuche=(0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6),
    groesstes=48,
    hoch_rand=2,              # BESTE QUALITAET: so viele Pixel Rand rund um die Leinwand (0.34.141)
)

ZOOM = dict(
    stufen=(0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 2.75),
    start=1.0,
    weich=12.0,               # wie schnell der Zoom nachzieht
    hoechst=2.0,              # so weit hinaus ohne besonderes Fahrzeug
    # Bis zu diesem Zoom ist alles klar, erst dahinter liegt der Nebel
    # (seit 0.34.95; vorher 1, also schon direkt hinter dem normalen Bild;
    # seit 0.34.135 1,75 statt 1,5 - gewuenscht: "der Nebel soll noch etwas
    # zurueckgehen").
    klar=1.75,
    # Fahrzeuge, die weiter sehen (seit 0.34.135): Art -> (hoechster Zoom,
    # klar bis, wann). Der Funkwagen sieht aufgebaut seinen ganzen Peilkreis
    # (470 px Radius, also 940 px hoch: 2,75 * 360 = 990), der Tragschrauber
    # in der Luft weiter. Faellt der Zustand weg, springt der Zoom auf die
    # hoechste erlaubte Stufe zurueck; kommt er, zoomt das Bild einmal hinaus.
    fahrzeug={"funkwagen": (2.75, 2.75, "aufgebaut"), "tragschrauber": (2.5, 2.25, "luft"),
              "kampfheli": (2.75, 2.5, "luft")},
    nebel=(14, 10, 8, 168),   # Farbe und Deckkraft des Nebels
    nebel_rand=(96, 78, 56),  # die Kante des normalen Bildes
)

# Aus so vielen Weltpixeln ueber ihrer Stelle (im Bild) kommt jede Kapsel -
# Waffen-, Truppen- und Hoellenkapsel (seit 0.34.207, gemeldet: sie "spawnen
# so auf halber Hoehe", im Testmodus mitten im Bild): mehr als das hoechste
# Bild (groesste Zoomstufe mal Bildhoehe) samt Kapsel und Rauch. So sieht
# niemand, wo sie anfaengt, wo auch immer ihre Stelle im Bild liegt. Dafuer
# fallen sie etwas laenger (gewuenscht: "okay, wenn man dafuer ein bisschen
# laenger zum Droppen braucht").
KAPSEL_START_BILD = max(ZOOM["stufen"]) * GAME_H + 110.0

# Kameraruckeln.
#
# Hier lag einer der haesslichsten gemeldeten Fehler: beim Gastgeber
# zitterte das Bild ununterbrochen, bei den Gaesten ruehrte sich fast
# nichts. Die Ursache war keine Kleinigkeit im Zahlenwerk, sondern der
# Aufbau. `Welt.ruckeln` war **eine einzige Rueckmeldung ohne Absender
# und ohne Ort**, und die Spielszene haengte sie stur an ihre eigene
# Kamera. Der Gastgeber rechnet aber die ganze Welt: jeder Schuss, jeder
# Treffer, jede Granate und jeder Sturz **aller** Spieler auf **allen**
# Ebenen lief bei ihm zusammen. Gemessen an einer Runde, in der ein
# einziger anderer Spieler 1600 Pixel entfernt und eine Etage hoeher den
# Abzug hielt: 2,09 Pixel Dauerzittern beim Gastgeber, in 100 % der
# Bilder, Spitzen bis 7,95 - und 0,00 beim Gast, der ja nichts rechnet.
#
# Darum entscheidet ab jetzt nicht mehr der Ausloeser, sondern der
# Zuschauer. Jede Meldung sagt, **was** passiert ist, **wo** und **wem**;
# die Szene rechnet daraus aus, ob es sie ueberhaupt angeht:
#
#   * eine andere Ebene ruckelt gar nicht,
#   * in der Ferne ruckelt nichts (`reichweite`),
#   * was ein anderer tut, zaehlt nur zum Teil (`fremd`),
#   * und zwischen zwei Schlaegen liegt eine Sperre, damit Dauerfeuer
#     kein Dauerzittern mehr ergibt.
#
# Dazu die zweite Haelfte des Auftrags: selten und schwach. `anlass`
# haelt je Vorgang einen Faktor auf den Wert, der in der Waffentabelle
# steht. Der eigene Gewehrschuss steht auf 0,10 und liegt damit unter
# `schwelle` - er ruckelt schlicht nicht mehr. Uebrig bleibt, was ein
# Ruckeln verdient: eine Explosion neben einem, ein Treffer, den man
# selbst abbekommt, und der eigene Sturz.
RUCKELN = dict(
    staerke=1.0,          # Gesamtfaktor, greift auf alles
    max=3.2,              # so weit reisst es das Bild hoechstens (vorher 9.0)
    abbau=6.4,            # wie schnell es verklingt (vorher 2.6)
    schwelle=0.40,        # darunter wird gar nicht erst geruckelt
    sperre=0.22,          # Mindestabstand zweier Schlaege in Sekunden
    fremd=0.55,           # was ein anderer ausloest, zaehlt nur zum Teil
    reichweite=240.0,     # ab hier ist fremdes Ruckeln ganz weg
    fremde_ebene=0.0,     # eine andere Etage ruckelt nicht mit
    anlass=dict(
        schuss=0.10,      # der Dauerkandidat: bleibt unter der Schwelle
        wurf=0.0,         # eine Granate zu werfen ruckelt nicht
        nahkampf=0.12,
        treffer=0.16,     # wenn es einen selbst trifft
        explosion=0.30,
        sturz=0.35,
        schritt=0.28,     # der SCHREITER setzt einen Fuss auf (seit 0.34.163)
        tod=0.0,          # dass jemand faellt, reisst niemandem das Bild
    ),
)

# Farbiger Schein an den Bildraendern, fuer Zustaende, die man dauernd
# sieht: beim Aufhelfen zum Beispiel. Die Mitte bleibt frei, sonst sieht
# man nicht mehr, wer von wo kommt.
GLUT = dict(
    breite=42,                # so weit reicht der Schein ins Bild
    stufen=7,                 # so viele Rahmen bilden den Verlauf
    deckung=64,               # Deckkraft des innersten Rahmens
)

TREFFER = dict(
    blitz=0.09,               # Sekunden, die ein Getroffener hell aufleuchtet
    blitz_fahrzeug_ab=5.0,    # ein Fahrzeug leuchtet erst ab so viel Schaden (nach Panzerung) auf
    rueckstoss=118.0,         # Schub, den ein Treffer dem Ziel gibt
    zeitlupe=0.045,           # kurze Verlangsamung beim Toeten
)

# Das Trefferzeichen (seit 0.34.15): trifft man einen Gegner, springt am
# Mauszeiger kurz ein X auf, und es tickt. Erledigt (oder umgeworfen)
# heisst: ein groesseres rotes X und ein tieferer Ton. Nur der Schuetze
# sieht und hoert es - es ist seine Rueckmeldung, nicht die des Ziels.
TREFFERMARKE = dict(
    dauer=0.20,               # Sekunden fuer ein gewoehnliches Zeichen
    dauer_toedlich=0.45,
    abstand=0.06,             # schneller hintereinander zaehlt nicht neu (Feuer, Schrot)
    luecke=6,                 # Abstand der Striche vom Zeiger, in Bildpixeln
    laenge=5,
    laenge_toedlich=7,
    pop=0.5,                  # so viel groesser springt es auf
    laut=0.55,                # Lautstaerke des Tons
)

# ══════════════════════════════════════════════════ BEFINDEN
#
# Wie es einem geht, ohne dass man auf eine Zahl schaut.
#
# Ein Lebensbalken ist eine Zahl in Balkenform: man muss hinsehen, um sie
# zu lesen, und im Gefecht sieht man nicht hin. Was hier steht, arbeitet
# am Rand des Blickfelds und im Ohr - dort, wo man etwas merkt, ohne es
# anzusehen.
#
# Der rote Schein setzt unterhalb von `ab` ein und waechst. Unter
# `dauerhaft_ab` bleibt er stehen und **pulst**, mit einem Herzschlag im
# Ohr; je weniger Leben, desto schneller. Und mit jedem Schlag wird alles
# andere dumpfer - Schuesse, Schritte, spaeter die Musik. Das ist der
# eigentliche Griff: nicht lauter werden, sondern die Welt wegnehmen.
#
# Der Herzschlag laeuft in **Klassen** und nicht stufenlos. Ein Ton, der
# sich unmerklich beschleunigt, merkt niemand; drei klar verschiedene
# Zustaende merkt jeder, und man weiss nach zwei Runden, in welchem man
# steckt.
BEFINDEN = dict(
    ab=0.70,              # ab diesem Lebensanteil faerbt sich der Rand
    dauerhaft_ab=0.38,    # darunter bleibt er stehen und pulst
    breite=64,            # so weit reicht der Schein ins Bild
    stufen=9,             # so viele Rahmen bilden den Verlauf
    deckung_max=132,      # Deckkraft des innersten Rahmens bei null Leben
    farbe=(148, 24, 18),
    # Ein Treffer schlaegt sofort auf und verklingt wieder. Ohne das
    # merkt man einen Treffer erst daran, dass der Balken kuerzer ist.
    treffer_stoss=0.55,
    treffer_abbau=2.1,
    # Puls. Sekunden je Schlag, von `dauerhaft_ab` bis null Leben.
    puls_langsam=1.20,
    puls_schnell=0.50,
    puls_tiefe=0.50,      # wie stark der Schein mit dem Schlag atmet
    puls_schaerfe=2.6,    # je hoeher, desto knapper der Schlag
    # Herzschlag im Ohr: drei Klassen, je Klasse eine Lautstaerke.
    klassen=(0.38, 0.24, 0.12),
    klassen_laut=(0.30, 0.52, 0.80),
    # Wie dumpf alles andere wird. 0 = unveraendert, 1 = ganz weggenommen.
    dumpf_max=0.85,
)

# Das Medkit. Der Gegenschlag zum roten Rand: **blau, kalt und sehr
# klar** - und danach ein paar Sekunden Ruhe.
#
# Nachgesehen, wie andere Spiele so etwas machen: der Adrenalinschuss in
# Left 4 Dead 2 dreht den Kontrast hoch, zieht die Farbe heraus und legt
# eine starke Vignette an - "tunnel vision through increased vignetting,
# maxes out the color correction to suck the color from the shot". Das
# ist genau die Sprache, die hier gebraucht wird, nur in die andere
# Richtung: nicht enger und rot, sondern weiter, kalt und scharf.
#
# Drei Griffe, alle drei ohne Shader, alle drei auf der fertigen Flaeche:
#
#   Kontrast   Bild verdoppeln, Mitte abziehen. out = 2*in - grau.
#              Das ist eine harte Kontrastkurve, und Kontrast ist das,
#              was das Auge als "scharf" liest - ohne dass ein einziger
#              Pixel schaerfer wird, was bei Pixelkunst auch nicht ginge.
#   Kaelte     mit einem kuehlen Ton multiplizieren. Der Rostton der
#              Welt faellt dabei zusammen, das Blau bleibt stehen.
#   Blitz      ein kurzer heller Anschlag, hart einsetzend und langsam
#              ausklingend. Er markiert den Augenblick.
MEDKIT_BLICK = dict(
    dauer=1.30,           # so lange ist es kalt und klar
    blitz=0.18,           # davon der helle Anschlag
    farbe=(104, 198, 236),
    rand_deckung=110,     # blauer Schein am Rand
    kontrast=0.80,        # 0 = wie sonst, 1 = volle Verdoppelung
    # Um welchen Grauwert der Kontrast dreht. **Nicht 128.** Die Welt von
    # DUSTFRONT ist dunkel: gemessen liegt ihre mittlere Helligkeit bei
    # 36 von 255. Mit 128 als Drehpunkt faellt alles unter der Mitte ins
    # Schwarze, und wer ein Medkit anlegt, sieht eine Sekunde lang gar
    # nichts mehr - ausgerechnet in dem Moment, in dem er getroffen wurde.
    # Der Drehpunkt gehoert also dorthin, wo das Bild wirklich liegt.
    kontrast_mitte=44,
    kaelte=0.60,          # wie weit es ins Kalte kippt
    kalt_ton=(196, 228, 255),   # damit wird multipliziert
    kalt_hebung=118,      # so viel Blau kommt dazu, hebt die Schatten
    ruhe=3.0,             # so lange bleiben roter Schein und Puls danach weg
)

# ══════════════════════════════════════════════════ AUSSENHAUT
#
# Texturen und Klaenge. Alles, was das Spiel zeigt und hoert, hat einen
# Namen. Zu jedem Namen sucht das Spiel zuerst eine Datei und zeichnet oder
# rechnet nur dann selbst, wenn keine da ist:
#
#     assets/<name>.png           Bild
#     assets/sfx/<name>/<datei>.wav, .ogg oder .mp3   Klang
#
# Eine hingelegte Datei ersetzt den Platzhalter, ohne dass eine Zeile Code
# geaendert wird. Welche Namen es gibt, steht in BILD_MASS und KLANG_NAMEN
# weiter unten; `python -m dustfront --vorlagen` schreibt von jedem Bild
# eine masshaltige Vorlage zum Uebermalen heraus.

# Grosse Bilder fuer das Menue AUSRUESTUNG (seit 0.34.82): je Waffe oder
# Gegenstand eine Datei assets/menue/<kennung>.jpg, gemacht mit den Prompts
# aus docs/BILDPROMPTS.md. Fehlt eine, zeigt das Menue das Pixelbild.
MENUEBILDER = dict(
    ordner="menue",               # Unterordner von ASSETS["ordner"]
    endungen=(".jpg", ".png", ".webp"),
)

ASSETS = dict(
    ordner="assets",              # Name des Ordners neben dem Paket
    sfx="sfx",                    # Unterordner fuer die Klaenge
    gebaut="gebaut",              # Unterordner fuer Bilder, die das Spiel sonst selbst ausrechnet
    bild_endungen=(".png", ".webp", ".bmp"),
    ton_endungen=(".wav", ".ogg", ".mp3"),
    fassungen=8,                  # name_1 bis name_8 als Abwechslung
    platzhalter_fassungen=3,      # so viele Kopien je erzeugtem Klang
    vorlagen="assets_vorlage",    # dorthin schreibt --vorlagen
)

# Fehlt ein Bild ganz, also Datei und Platzhalter, zeigt das Spiel diese
# Flaeche. Grell und absichtlich haesslich, damit es niemand uebersieht.
C_FEHLT = (255, 0, 220, 180)

# Flaechen, die nicht auf einer Kachel sitzen, sondern sich nach der Groesse
# dessen richten, was sie wirft: der Schatten nach dem Koerper, der Blutfleck
# nach dem Wesen, der Brandfleck nach dem Wirkungskreis. Gemalt sind sie in
# einem Basismass (siehe BILD_MASS), und der Renderer rechnet sie von dort
# auf die gebrauchte Groesse. Hier steht, fuer welchen Wert das Basismass
# gilt.
DEKAL = dict(
    schatten_radius=20.0,     # Koerperradius, fuer den das Basisbild gilt
    schatten_breite=2.3,      # Faktor Radius -> Breite des Ovals
    schatten_hoehe=1.15,      # Faktor Radius -> Hoehe des Ovals
    schatten_luft=0.34,       # so klein wird er, wenn das Wesen hoch fliegt
    blut_radius=9.0,          # Wesensradius, fuer den das Basisbild gilt
    brand_radius=78.0,        # Wirkungskreis, fuer den das Basisbild gilt
    wand_versatz=7,           # so weit faellt der Schlagschatten einer Wand
)

# Blut je Art (seit 0.34.33). Gemeldet: "je nach Entity anderes Blut."
# `farbe` faerbt den Fleck am Boden (das Bild "blut" gibt die Form - wer es
# ersetzt, behaelt seine Form, die Farbe kommt von hier; "mensch" bleibt
# ungefaerbt, so wie gemalt), `spritzer` die Tropfen beim Tod, `groesse`
# macht den Fleck groesser als der Koerper allein.
BLUT = {
    "mensch":  dict(farbe=None,           spritzer=(128, 26, 20), groesse=1.15),
    "zombie":  dict(farbe=(78, 40, 24),   spritzer=(96, 52, 30),  groesse=1.1),
    "saeure":  dict(farbe=(88, 150, 40),  spritzer=(132, 196, 64), groesse=1.35),
    "galle":   dict(farbe=(170, 142, 44), spritzer=(214, 186, 70), groesse=1.6),
    "koloss":  dict(farbe=(52, 16, 14),   spritzer=(80, 24, 20),  groesse=1.25),
    "brut":    dict(farbe=(92, 50, 110),  spritzer=(136, 80, 156), groesse=1.3),
    "asche":   dict(farbe=(40, 36, 34),   spritzer=(255, 140, 40), groesse=1.2),
}

# Wie Wesen sterben (seit 0.34.33). Gemeldet: "gerade kann ich nie sicher
# sein, ob die einfach verschwinden oder ob die tot sind." Wer stirbt,
# hinterlaesst Spritzer, einen Fleck im Blut seiner Art und einen Todeslaut
# (Klang "tod"). Wer nur verschwindet (Testmodus ENTF, ein Bot verlaesst
# die Runde), hinterlaesst nichts. Die Leiche, die 0.34.33 noch umfallen
# liess, ist seit 0.34.34 wieder draussen ("Der Fleck reicht").
TOD = dict(
    # Wer welches Blut hat. Jede Art aus GEGNER und BOSSE muss hier stehen -
    # tests/test_spiel.py prueft das.
    wesen={
        "spieler": "mensch",
        "laeufer": "zombie",
        "renner": "zombie",
        "brecher": "zombie",
        "speier": "saeure",
        "blaeher": "galle",
        "koloss": "koloss",
        "mutter": "brut",
        "brandstifter": "asche",
        # NPCs und Tiere im Testmodus (seit 0.34.60, testmodus.Bewohner).
        "zivil": "mensch",
    },
    spritzer=18,              # Tropfen beim Tod
    laut=0.7,                 # Lautstaerke des Todeslauts ...
    laut_gross=0.95,          # ... und bei einem grossen Wesen (Radius ab 14)
)

# Sollmass jedes Bildes in Pixeln.
#
# Eine Datei darf in jeder Aufloesung gemalt sein: passt sie nicht auf das
# Mass, wird sie beim Laden darauf gebracht, und zwar hart Pixel fuer Pixel,
# ohne Weichzeichnen. Wer also in doppelter oder vierfacher Groesse malt,
# bekommt sauberes Herunterrechnen geschenkt. Wer ein anderes Mass will,
# aendert die Zahl hier, nicht den Code.
#
# Kacheln muessen TILE gross sein, sonst reissen Luecken in die Karte.
# Figuren sitzen mittig auf einer quadratischen Flaeche und schauen nach
# rechts, damit das Drehen stimmt.
BILD_MASS = {
    # Kacheln
    "leer":             (TILE, TILE),
    "boden":            (TILE, TILE),
    "boden_2":          (TILE, TILE),
    "boden_3":          (TILE, TILE),
    "boden_4":          (TILE, TILE),
    # Der Wuestensatz. Dieselben Masse, eigener Name: wer eine
    # Karte im Freien baut, bekommt Sand statt Blech.
    "sand":             (TILE, TILE),
    "sand_2":           (TILE, TILE),
    "sand_3":           (TILE, TILE),
    "sand_4":           (TILE, TILE),
    "sand_wand":        (TILE, TILE),
    "sand_kiste":       (TILE, TILE),
    # Gelaende und Kleinkram (seit 0.34.6, siehe KACHELN). Die stehenden
    # davon haben ausserdem ein Bild "<name>_oben" weiter unten.
    "fels":             (TILE, TILE),
    "fels_2":           (TILE, TILE),
    "fels_3":           (TILE, TILE),
    "brocken":          (TILE, TILE),
    "brocken_2":        (TILE, TILE),
    "brocken_3":        (TILE, TILE),
    "sandsack":         (TILE, TILE),
    "holzkiste":        (TILE, TILE),
    "kaktus":           (TILE, TILE),
    "schrott":          (TILE, TILE),
    "schrott_2":        (TILE, TILE),
    "schrott_3":        (TILE, TILE),
    "piste":            (TILE, TILE),
    "piste_2":          (TILE, TILE),
    "piste_3":          (TILE, TILE),
    "piste_4":          (TILE, TILE),
    "kies":             (TILE, TILE),
    "kies_2":           (TILE, TILE),
    "kies_3":           (TILE, TILE),
    "kies_4":           (TILE, TILE),
    "pflaster":         (TILE, TILE),
    "pflaster_2":       (TILE, TILE),
    "pflaster_3":       (TILE, TILE),
    "gestruepp":        (TILE, TILE),
    "gestruepp_2":      (TILE, TILE),
    "gestruepp_3":      (TILE, TILE),
    "gestruepp_4":      (TILE, TILE),
    "dielen":           (TILE, TILE),
    "dielen_2":         (TILE, TILE),
    # Wasser und die Saetze gruen und stadt (seit 0.34.131, art_gelaende).
    "seicht":           (TILE, TILE),
    "seicht_2":         (TILE, TILE),
    "seicht_3":         (TILE, TILE),
    "wasser":           (TILE, TILE),
    "wasser_2":         (TILE, TILE),
    "wasser_3":         (TILE, TILE),
    "kanal":            (TILE, TILE),
    "kanal_2":          (TILE, TILE),
    "kanal_3":          (TILE, TILE),
    "gras":             (TILE, TILE),
    "gras_2":           (TILE, TILE),
    "gras_3":           (TILE, TILE),
    "gras_4":           (TILE, TILE),
    "feldstein":        (TILE, TILE),
    "moosfels":         (TILE, TILE),
    "moosfels_2":       (TILE, TILE),
    "moosfels_3":       (TILE, TILE),
    "baum":             (TILE, TILE),
    "feldweg":          (TILE, TILE),
    "feldweg_2":        (TILE, TILE),
    "feldweg_3":        (TILE, TILE),
    "feldweg_4":        (TILE, TILE),
    "ufer":             (TILE, TILE),
    "ufer_2":           (TILE, TILE),
    "ufer_3":           (TILE, TILE),
    "ufer_4":           (TILE, TILE),
    "wiese":            (TILE, TILE),
    "wiese_2":          (TILE, TILE),
    "wiese_3":          (TILE, TILE),
    "wiese_4":          (TILE, TILE),
    "steg":             (TILE, TILE),
    "steg_2":           (TILE, TILE),
    "asphalt":          (TILE, TILE),
    "asphalt_2":        (TILE, TILE),
    "asphalt_3":        (TILE, TILE),
    "asphalt_4":        (TILE, TILE),
    "schild_klasse":    (32, 32),       # das Schild des SCHILDTRAEGERS (seit 0.34.138)
    "hof":              (TILE, TILE),
    "hof_2":            (TILE, TILE),
    "hof_3":            (TILE, TILE),
    "hof_4":            (TILE, TILE),
    "ziegel":           (TILE, TILE),
    "beton":            (TILE, TILE),
    "beton_2":          (TILE, TILE),
    "beton_3":          (TILE, TILE),
    "truemmer":         (TILE, TILE),
    "truemmer_2":       (TILE, TILE),
    "truemmer_3":       (TILE, TILE),
    "wrack":            (TILE, TILE),
    "wrack_2":          (TILE, TILE),
    "wrack_3":          (TILE, TILE),
    "strasse":          (TILE, TILE),
    "strasse_2":        (TILE, TILE),
    "strasse_3":        (TILE, TILE),
    "strasse_4":        (TILE, TILE),
    "schutt":           (TILE, TILE),
    "schutt_2":         (TILE, TILE),
    "schutt_3":         (TILE, TILE),
    "schutt_4":         (TILE, TILE),
    "gehweg":           (TILE, TILE),
    "gehweg_2":         (TILE, TILE),
    "gehweg_3":         (TILE, TILE),
    "rasen":            (TILE, TILE),
    "rasen_2":          (TILE, TILE),
    "rasen_3":          (TILE, TILE),
    "rasen_4":          (TILE, TILE),
    "fliesen":          (TILE, TILE),
    "fliesen_2":        (TILE, TILE),
    "kasernenplatz":    (TILE, TILE),
    "kasernenplatz_2":  (TILE, TILE),
    "kasernenplatz_3":  (TILE, TILE),
    "kanal_seicht":     (TILE, TILE),
    "kanal_seicht_2":   (TILE, TILE),
    "kanal_seicht_3":   (TILE, TILE),
    # Verschneiter Kachelsatz fuer die lokale Hoehenkarten-Demo.
    "schnee":           (TILE, TILE),
    "schnee_2":         (TILE, TILE),
    "schnee_3":         (TILE, TILE),
    "schnee_4":         (TILE, TILE),
    "schnee_fels":      (TILE, TILE),
    "gitter":           (TILE, TILE),
    "wand":             (TILE, TILE),
    "kiste":            (TILE, TILE),
    "treppe_hoch":      (TILE, TILE),
    "treppe_runter":    (TILE, TILE),
    "luke":             (TILE, TILE),
    "aufzug_tuer":      (TILE, TILE),
    "aufzug_schacht":   (TILE, TILE),
    # Figuren, quadratisch und nach rechts schauend. Die Figur mit Waffe
    # braucht mehr Flaeche als die Figur allein, sonst ragt der Lauf der
    # Scharfschuetzenwaffe hinaus.
    "spieler":          (28, 28),
    "spieler_repetierer": (56, 56),
    "spieler_sturm":      (56, 56),
    "spieler_schrot":     (56, 56),
    "spieler_scharf":     (56, 56),
    "spieler_lmg":        (56, 56),
    "spieler_rakete":     (56, 56),
    "spieler_granate":    (56, 56),
    "spieler_rauch":      (56, 56),
    "spieler_molotov":    (56, 56),
    "spieler_blend":      (56, 56),
    "spieler_brecheisen": (56, 56),
    "spieler_medkit":     (56, 56),   # waehrend des Anlegens
    "spieler_boden":      (28, 28),   # wer am Boden liegt
    "leiche":             (28, 28),   # eine Leiche, die bald verschwindet (Testmodus, 0.34.40)
    "gegner_laeufer":   (28, 28),
    "gegner_brecher":   (44, 44),
    "gegner_renner":    (24, 24),
    "gegner_speier":    (30, 30),
    "gegner_blaeher":   (34, 34),
    "puppe":            (28, 28),     # Zielpuppe im Schiessstand der Lobby
    # Bosse. Sie sind deutlich groesser als alles andere - man soll auf
    # den ersten Blick sehen, dass da etwas anderes steht.
    "boss_koloss":      (58, 58),
    "boss_mutter":      (48, 48),
    "boss_brandstifter": (46, 46),
    # Kleinkram
    "geschoss":         (8, 4),
    "speichel":         (10, 6),
    "muendung":         (20, 20),
    "medkit":           (16, 14),
    "munikiste":        (16, 14),
    "granate":          (10, 10),
    "c4_brick":         (12, 8),
    "rauchgranate":     (10, 10),
    "molotov":          (10, 10),
    "blendgranate":     (10, 10),
    "flugrakete":       (16, 8),
    "minirakete_flug":  (18, 8),    # Raketenbuendel im Flug (seit 0.34.64)
    "nagel_flug":       (9, 3),     # ein Nagel des Naglers im Flug (seit 0.34.66)
    "nagel_steckt":     (7, 3),     # und wo er stecken bleibt
    "wurfmesser_flug":  (13, 5),    # Wurfmesser im Flug und am Boden (seit 0.34.67)
    "speer_flug":       (30, 5),    # Speer im Flug und am Boden
    "schneeball_flug":  (7, 7),
    "gas_flug":         (9, 9),     # Gasgranate
    "laser_flug":       (14, 3),    # Spiegellaser (seit 0.34.68)
    "geschuetz_oben":   (20, 20),   # Selbstschussanlage (seit 0.34.69)
    "funkmast_rot":     (30, 30),   # STURMLANDUNG (seit 0.34.178)
    "funkmast_blau":    (30, 30),
    "kanister":         (12, 16),
    "stacheldraht":     (64, 10),
    "sprengfalle_platte": (16, 16),        # seit 0.34.202 eine Tellermine (vorher 12 x 12)
    "sprengfalle_platte_scharf": (16, 16),
    "sprengfalle_draht": (12, 84),         # seit 0.34.202 mit dem Draht im Bild (vorher 10 x 8)
    "sprengfalle_draht_scharf": (12, 84),
    "sanitasche":       (12, 10),
    "kugelblitz_flug":  (15, 15),   # Kugelblitz
    "haftladung_flug":  (9, 9),     # Haftladung im Flug und klebend (seit 0.34.65)
    "emp_flug":         (9, 9),     # EMP-Granate im Flug (seit 0.34.65)
    "emp_flug_an":      (9, 9),     # ... mit Licht (Blinken, seit 0.34.67)
    "haftladung_flug_an": (9, 9),
    "nagel":            (5, 5),     # ein Kraehenfuss im Nagelfeld (seit 0.34.65)
    "rpg_kiste":        (18, 14),
    "huelse":           (4, 3),
    # Waffensymbole fuer Hotbar und Inventar, Seitenansicht nach rechts
    "waffe_repetierer": (26, 11),
    "waffe_sturm":      (26, 11),
    "waffe_schrot":     (26, 11),
    "waffe_scharf":     (26, 11),
    "waffe_lmg":        (26, 11),
    "waffe_rakete":     (26, 11),
    "waffe_granate":    (26, 11),
    "waffe_c4":         (26, 11),
    "waffe_detonator":  (26, 11),
    "waffe_detonator_bereit": (26, 11),
    "waffe_rauch":      (26, 11),
    "waffe_molotov":    (26, 11),
    "waffe_blend":      (26, 11),
    "waffe_brecheisen": (26, 11),
    # Dekale und Schatten. Das Mass ist hier ein Basismass: das Spiel rechnet
    # die Flaeche auf die Groesse um, die es gerade braucht. Wer sie ersetzt,
    # malt also nicht fuer eine feste Groesse, sondern eine Form.
    "schatten":         (48, 24),
    "blut":             (26, 26),
    "brandfleck":       (156, 156),
    "wandschatten":     (TILE + DEKAL["wand_versatz"], TILE + DEKAL["wand_versatz"]),
    # Draufsicht auf die Oberseite stehender Kacheln (seit 0.34.3, siehe
    # STEHEN). Die Kachelbilder darueber sind halb von vorn gemalt.
    "wand_oben":        (TILE, TILE),
    "sand_wand_oben":   (TILE, TILE),
    "schnee_fels_oben": (TILE, TILE),
    "kiste_oben":       (24, 24),
    "sand_kiste_oben":  (22, 22),
    "fels_oben":        (TILE, TILE),
    "fels_2_oben":      (TILE, TILE),
    "fels_3_oben":      (TILE, TILE),
    "brocken_oben":     (24, 24),
    "brocken_2_oben":   (24, 24),
    "brocken_3_oben":   (24, 24),
    "sandsack_oben":    (TILE, TILE),
    "holzkiste_oben":   (26, 26),
    # Die brennende Holzkiste (seit 0.34.172): Stufe 0 bis 3, zwei Flacker-Bilder.
    **{"holzkiste_glut_%d_%d" % (_st, _fl): (TILE, TILE) for _st in range(4) for _fl in range(2)},
    **{"holzkiste_glut_%d_%d_oben" % (_st, _fl): (26, 26) for _st in range(4) for _fl in range(2)},
    "kaktus_oben":      (18, 18),
    "schrott_oben":     (TILE, TILE),
    "schrott_2_oben":   (TILE, TILE),
    "schrott_3_oben":   (TILE, TILE),
    "feldstein_oben":   (TILE, TILE),
    "moosfels_oben":    (TILE, TILE),
    "moosfels_2_oben":  (TILE, TILE),
    "moosfels_3_oben":  (TILE, TILE),
    "baum_oben":        (22, 22),
    "ziegel_oben":      (TILE, TILE),
    "beton_oben":       (TILE, TILE),
    "beton_2_oben":     (TILE, TILE),
    "beton_3_oben":     (TILE, TILE),
    "truemmer_oben":    (26, 26),
    "truemmer_2_oben":  (26, 26),
    "truemmer_3_oben":  (26, 26),
    "wrack_oben":       (24, 30),
    "wrack_2_oben":     (24, 30),
    "wrack_3_oben":     (24, 30),
    # Satz festung fuer STELLUNG (seit 0.34.185)
    "hesco":            (TILE, TILE),
    "hesco_oben":       (TILE, TILE),
    "hesco_2":          (TILE, TILE),
    "hesco_2_oben":     (TILE, TILE),
    "hesco_3":          (TILE, TILE),
    "hesco_3_oben":     (TILE, TILE),
    "betonblock":       (TILE, TILE),
    "betonblock_oben":  (28, 28),
    "betonblock_2":     (TILE, TILE),
    "betonblock_2_oben":(28, 28),
    "betonblock_3":     (TILE, TILE),
    "betonblock_3_oben":(28, 28),
    "panzerigel":       (TILE, TILE),
    "panzerigel_oben":  (26, 26),
    "panzerigel_2":     (TILE, TILE),
    "panzerigel_2_oben":(26, 26),
    "panzerigel_3":     (TILE, TILE),
    "panzerigel_3_oben":(26, 26),
    "betonboden":       (TILE, TILE),
    "betonboden_2":     (TILE, TILE),
    "betonboden_3":     (TILE, TILE),
    "betonboden_4":     (TILE, TILE),
    "betonboden_5":     (TILE, TILE),
    "betonboden_6":     (TILE, TILE),
    "betonboden_7":     (TILE, TILE),
    "vignette":         (GAME_W, GAME_H),
}

# Klaenge liegen in assets/sfx. Gesucht wird erst unter dem vollen Namen,
# dann unter dem Teil vor dem Unterstrich: fuer "schuss_repetierer" also
# schuss_repetierer.wav, danach schuss.wav.
KLANG_NAMEN = (
    "schuss",               # Rueckfall fuer jede Schusswaffe ohne eigene Datei
    "schuss_repetierer",
    "schuss_sturm",
    "schuss_schrot",
    "schuss_scharf",
    "lmg_salve",
    "lmg_dauer",
    "c4_explosion",
    "granate",
    "sturz",                # Aufsetzen nach einem Fall
    "nahkampf",
    "nahkampf_schwung",
    "nahkampf_treffer_organisch",
    "nahkampf_treffer_metall",
    "wurf",
    "medkit",
    "aufheben",
    "molotov",              # Glas zerbricht und Feuer faengt
    "molotov_glass",
    "molotov_whoosh",
    "smoke_grenade",
    "reload",
    "rundenstart",
    "won_match",
    "lost_match",
    "downed_not_dead",
    "tod",                  # wer stirbt (seit 0.34.34)
    "blend",                # der Knall der Blendgranate
    "rakete",               # der Abschuss
    "erfasst",              # Ton, wenn die Erfassung steht
    "blend_pfeifen",        # das Pfeifen danach im Ohr
    "speien",               # der Spuck des Speiers
    "boss_ansage",          # ein Boss kuendigt an, was er gleich tut
    "dash",                 # der kurze Stoss
    "ruf",                  # wer am Boden liegt, ruft nach Hilfe
    "trefferzeichen",       # eigener Treffer (seit 0.34.15)
    "trefferzeichen_toedlich",   # eigener Treffer, der erledigt
    "buggy_tuer",           # in den Buggy und wieder heraus (seit 0.34.9)
    "buggy_aufprall",       # der Buggy rumst gegen etwas
    "autoball_stoss",       # ein Wagen trifft den Ball (seit 0.34.232)
    "autoball_tor",         # Tor! Horn und Jubel
    "autoball_boost",       # der Raketenschub zuendet
    "autoball_pfiff",       # Anstoss
    "funk_durch",           # ein Funkspruch ist durch (seit 0.34.58)
    # Panzer und Panzerwagen (seit 0.34.59) - Platzhalter, bis es Aufnahmen gibt.
    "schuss_kanone",        # die Panzerkanone
    "schuss_bug_mg",        # das Bug-MG des Panzers
    "schuss_ring_mg",       # das MG im Ring des Panzerwagens
    "schuss_flak_kanone",   # der Flak-Vierling (seit 0.34.118)
    "flak_burst",           # eine Flakwolke platzt
    "fallschirm_riss",      # der Schirm eines Abwurfs reisst
    "absturz",              # ein Fahrzeug schlaegt nach dem Sturz auf
    "werfer_explosion",     # der Werfer geht hoch (seit 0.34.120)
    "atomschlag",           # der Atomschlag (seit 0.34.228)
    "atom_flug",            # das Flugzeug kommt, man sieht es nie (seit 0.34.234)
    "atom_fall",            # die Bombe faellt (seit 0.34.231)
    "werfer_start",         # eine Rakete des Werfers startet (seit 0.34.143)
    "werfer_anflug",        # sie heult herunter, kurz vor dem Einschlag
    "einschlag",            # Rakete oder Bombe schlaegt ein
    "buggy_motor",          # Motoren (seit 0.34.143): Buggy,
    "krad_motor",           # Krad,
    "lkw_motor",            # Laster (Tross-, Spulen-, Funkwagen, Werfer)
    "rotor",                # und der Tragschrauber
    "bombe_ab",             # die Lunte der Schrottbombe wird gezuendet (seit 0.34.123)
    "bombe_fall",           # die zischende Lunte der fallenden Bombe
    "panzer_einschlag",     # die Granate der Kanone schlaegt ein
    "panzer_motor",         # Ketten und Motor, in einem Takt, solange er faehrt
    "panzerwagen_motor",
    "rammen",               # ein Fahrzeug rammt jemanden
    "holz_bruch",           # Baum oder Holzkiste bricht (seit 0.34.170)
    "mauer_bruch",          # eine Mauer bricht
    "metall_bruch",         # ein Fass reisst
    "sand_bruch",           # ein Sandsack platzt oder wird geschoben
    "metall_abprall",       # eine Kugel prallt vom Fass ab
    "mech_schritt",         # der SCHREITER setzt einen Fuss auf (seit 0.34.163)
    "schuss_mech_mg",       # sein Zwillings-MG

    # Seit 0.34.72 (gemeldet: "Klaenge kannst du mal alle erzeugen"): die
    # Waffen aus dem Paket, Fahrzeuge und Ausruestung. Jeder hat einen
    # eigenen Platzhalter in audio.py, bis es Aufnahmen gibt.
    "schuss_revolver", "schuss_mp", "schuss_minigun", "schuss_panzerbuechse",
    "schuss_doppelflinte", "schuss_granatwerfer", "schuss_bolzer", "schuss_nagler",
    "schuss_spule", "spule_laden", "schuss_kettenblitz", "schuss_spiegellaser",
    "schuss_kugelblitz", "plasma", "flammenwerfer", "kettensaege", "hammer_boden",
    "schock", "schlag_faust", "knaller", "emp", "piepen", "klebt", "gas",
    "schneeball", "wurf_leise", "nagel_wand", "falle_klick", "drohne", "horchposten", "anflug", "platsch",
    "emp_aus", "reifen_platt", "schild", "schild_durch",
    "ueberhitzt",           # eine Chor-Waffe ueberhitzt und kuehlt ab (seit 0.34.130)
    "bomber",               # ein Stueck Triebwerk des Napalm-Bombers (seit 0.34.130)
    "napalm_fall",          # eine Napalmbombe pfeift im Fall (seit 0.34.130)
    # Seit 0.34.154 in der Liste: sie spielten schon, wurden aber nicht
    # vorgebaut - die erste Napalmbombe hielt das Spiel kurz an.
    "jet",                  # der Bomber zieht ueber die Karte
    "napalm",               # eine Napalmbombe schlaegt auf und brennt

    # Der eigene Herzschlag bei wenig Leben. Wie jeder andere Name auch
    # ersetzbar: assets/sfx/herzschlag.wav gilt vor dem Platzhalter.
    "herzschlag",
    "menue",
    "menue_ok",
    "laden_kauf",           # der Demo-Shop (seit 0.34.224)
    "laden_gut",
)

# Was nur dem eigenen Leben gilt (seit 0.34.235): jeder hoert seinen eigenen.
# Alles andere meldet der Gastgeber (Gefecht._klang); was beide Seiten selbst
# machen (Schritte der Mechs, Aufsetzen), traegt @beidseitig (gastwirkung.py).
EIGENE_KLAENGE = ("herzschlag",)
NETZKLAENGE = tuple(n for n in KLANG_NAMEN if n not in EIGENE_KLAENGE)

# Einige Aufnahmen sind absichtlich in Unterordnern nach Art sortiert.
# Der Spielcode fragt weiter nach einem lesbaren Ereignisnamen.
KLANG_ORDNER = {
    "nahkampf_schwung": "nahkampf/into_air",
    "nahkampf_treffer_organisch": "nahkampf/hit_organic",
    "nahkampf_treffer_metall": "nahkampf/hit_metal",
    "molotov_glass": "molotov/glass_shatter",
    "molotov_whoosh": "molotov/fire_whoosh",
}

# Klaenge, die **nicht** gedaempft werden, wenn es einem schlecht geht.
# Der eigene Herzschlag wird ja gerade lauter, nicht leiser, und die
# Menuetoene gehoeren nicht in die Welt.
NIE_DUMPF = ("herzschlag", "menue", "menue_ok", "laden_kauf", "laden_gut")

AUDIO = dict(
    gesamt=0.75,              # Gesamtlautstaerke
    # Mischerpuffer in Proben (seit 0.34.136, vorher 512 = 12 ms): mit 1024
    # (23 ms) laeuft er nicht leer, wenn der Klangfaden kurz die GIL haelt -
    # sonst wiederholte die Karte den letzten Puffer, ein lauter Pulston.
    # Gleich in rustfront_menu.MIX_PUFFER (wer zuerst oeffnet, gilt).
    puffer=1024,
    # So oft gibt der Klangfaden die GIL ab, solange er baut (s; Python
    # sonst 0.005). pygame braucht sie im Tonfaden, wenn ein Klang endet.
    werkstatt_wechsel=0.0005,
    schuss=0.85,              # Lautstaerke der Schuesse
    # Wie ein Ton mit der Entfernung leiser wird. Bis `nah` ist er voll
    # zu hoeren, ab `weit` nicht mehr; dazwischen faellt er gleichmaessig
    # ab. `fremde_ebene` gilt fuer alles, was eine Etage hoeher oder
    # tiefer passiert - man hoert es, aber gedaempft durch den Boden.
    nah=190.0,
    weit=1150.0,
    leiseste=0.06,            # darunter wird nichts mehr abgespielt
    fremde_ebene=0.45,
    # Klaenge eines Bildes zeitrichtig (seit 0.34.58): jeder Rechenschritt
    # klingt um seinen Anteil am Bild spaeter, statt alle auf einmal.
    versatz_ab=0.004,         # kuerzer wird nicht verzoegert (s)
    versatz_max=0.25,         # laenger auch nicht - so lang darf ein Bild hoechstens sein
    kanaele=64,               # so viele Klaenge zugleich; dann weicht der aelteste
)

# Mass der Uebersichtstafel, die `--vorlagen` neben die Einzelbilder legt.
VORLAGEN = dict(
    spalten=5,
    zelle=(104, 54),          # Breite mal Hoehe einer Zelle
    rand=8,
    kopf=22,                  # Platz fuer die Ueberschrift
    luft=16,                  # Platz unter dem Bild fuer Name und Mass
    lupe=2,                   # so oft wird die fertige Tafel hochskaliert
    karo=(26, 20, 15),        # Schachbrett hinter durchsichtigen Stellen
    karo_2=(34, 27, 20),
    karo_feld=4,
)

# ══════════════════════════════════════════════════ NETZ
#
# LAN-Mehrspieler. Ein Rechner rechnet (der Gastgeber), die anderen
# schicken ihre Eingaben und bekommen den Zustand zurueck.

NETZ = dict(
    port=50505,               # Standardport, frei waehlbar beim Start
    hoechstens=8,             # so viele Gaeste nimmt ein Gastgeber an
    warteschlange=8,
    puffer=65536,             # so viel wird je Versuch von der Leitung gelesen
    hoechstzeile=262144,      # laengere Nachricht = Leitung gilt als kaputt
    wartezeit=5.0,            # Sekunden, die ein Verbindungsversuch dauern darf
    # Seit 0.34.102 je 30 statt 60 je Sekunde (gemeldet: Lag bis zum Rauswurf
    # auf langsamem Internet). Der Gast ueberblendet nach dem gemessenen
    # Abstand (Gefecht.misch), Tastendruecke gehen sofort hinaus.
    takt=1.0 / 30.0,          # so oft schickt der Gastgeber den Weltzustand
    eingabe_takt=1.0 / 30.0,  # so oft schickt ein Gast seine Eingaben
    eingabe_mindest=1.0 / 120.0,  # eine neue Laufrichtung geht sofort, aber nicht oefter
    # Weltmeldungen als Aenderungen (netz.Leitung._welt_senden, seit
    # 0.34.102): voll_alle - so oft kommt trotzdem alles (Meldungen);
    # welt_stau_bytes - liegt mehr ungesendet, faellt die naechste Meldung
    # fuer diesen Gast aus; wirkung_hoechstens - so viele Ereignisse
    # ausgelassener Meldungen werden nachgereicht.
    welt_aenderungen=True,
    voll_alle=300,
    welt_stau_bytes=24000,
    # Quittungen: so viele Weltmeldungen duerfen unbestaetigt unterwegs sein
    # (bei 30 je Sekunde gut eine Drittelsekunde), und hoechstens so viele
    # werden in Folge ausgelassen, falls keine Quittung mehr kommt.
    unterwegs_hoechstens=10,
    auslassen_hoechstens=30,
    wirkung_hoechstens=400,
    # Funken, Staub, Huelsen, Blut (seit 0.34.235, gastwirkung.py): so viele je
    # Weltmeldung, und nur, was ein Gast so nah (px) bei sich hat - das Bild
    # ist 640 x 360, dazu der Vorausblick zur Maus.
    kleinkram_hoechstens=24,
    kleinkram_weite=560.0,
    # Was der Gast selbst rechnet (gastseite.py, seit 0.34.103).
    # Puffer: Weltmeldungen nach der Uhr des Gastgebers abspielen, um
    # takt + puffer_schwankung x gemessene Schwankung verzoegert (zwischen puffer_mindest
    # und puffer_hoechstens s). Mehr als puffer_meldungen im Puffer: alles
    # sofort. uhr_drift: so schnell (s je s) wird der Uhrvergleich vergessen.
    puffer_an=True,
    puffer_mindest=0.03,
    # Nicht hoeher: Treffer rechnet der Gastgeber, wo die Gegner bei ihm
    # stehen - jede Verzoegerung hier heisst, man zielt weiter hinter ihnen
    # her (bis zur Treffer-Rueckrechnung, docs/CLIENTSEITE.md Stufe D).
    puffer_hoechstens=0.08,     # seit 0.34.135 (0.15): weniger Verzoegerung im Bild
    # Wagen beim Gast (seit 0.34.153, gemeldet: "die ganze Zeit hin und her
    # gerissen"): kommt die naechste Meldung spaet, rollt der Wagen mit seinem
    # gemeldeten Tempo weiter - hoechstens bis `fahrzeug_vorhalt` Meldungs-
    # abstaende nach der letzten -, statt stehen zu bleiben; kommt sie, gleitet
    # er von dort, wo er gezeichnet ist, statt zurueckzuspringen. Liegt die
    # neue Stelle weiter als `fahrzeug_sprung` px weg, springt er hin.
    fahrzeug_vorhalt=3.0,
    fahrzeug_sprung=160.0,
    puffer_meldungen=20,
    puffer_schwankung=1.0,
    uhr_drift=0.01,
    # Vorhersage der eigenen Figur: ab vorhersage_sprung px Unterschied
    # springt sie, darunter gleitet sie mit vorhersage_glaetten (je s); ohne
    # Antwort des Gastgebers laenger als vorhersage_ohne_antwort s bleibt
    # sie stehen; vorhersage_spur: so viele Schritte merkt sie sich (120 = 1 s).
    vorhersage_an=True,
    vorhersage_sprung=72.0,
    vorhersage_glaetten=10.0,
    # So nah muss ein Fahrzeug sein, damit die Vorhersage es fragt (seit 0.34.157).
    vorhersage_wagen_nah=90.0,
    vorhersage_ohne_antwort=0.75,
    vorhersage_spur=480,
    vorhersage_nachrechnen=24,  # so viele Schritte rechnet der Abgleich hoechstens nach
    # Vorhersage des eigenen Wagens (seit 0.34.154, gastseite.py): an/aus; ab
    # wagen_sprung px Unterschied springt er, darunter gleitet die Anzeige mit
    # wagen_glaetten (je s) nach, der Winkel ab wagen_sprung_winkel Grad; der
    # Abgleich rechnet hoechstens wagen_nachrechnen Schritte neu (120 = 1 s,
    # sonst gilt der Stand des Gastgebers). Ohne: der Tragschrauber (fliegt).
    wagen_vorhersage=True,
    wagen_sprung=96.0,
    wagen_sprung_winkel=50.0,
    wagen_glaetten=7.0,
    wagen_nachrechnen=150,
    wagen_ohne_vorhersage=("tragschrauber", "kampfheli"),
    # Am Steuer puffert der Gastgeber die Fahrt eines Gasts (siehe eingabe_puffer
    # unten, gastseite.WirtTeil) - auch wenn der Puffer fuer Figuren aus ist.
    wagen_puffer=True,
    # Eingabepuffer beim Gastgeber (gastseite.WirtTeil, seit 0.34.104): die
    # Bewegung eines Gasts genau so viele Schritte, wie er sie gemeint hat.
    # Mehr als eingabe_vorlauf_hoechstens Schritte Vorlauf (200 ms) werden
    # sofort abgebaut; war eingabe_fenster Schritte (1 s) lang immer mehr als
    # eingabe_vorlauf_ruhig da, ein Schritt.
    # Seit 0.34.135 aus (gemeldet: "der Dash ist bei Gaesten extrem verzoegert",
    # "Laufen fuehlt sich schwammig an"): bis zu 200 ms Vorlauf hiess, jede
    # Bewegung und jeder Dash wirkten beim Gastgeber so viel spaeter, und die
    # Vorhersage des Gasts musste staendig nachziehen. Jetzt wirkt alles sofort.
    eingabe_puffer=False,
    eingabe_vorlauf_hoechstens=24,
    eingabe_vorlauf_ruhig=2,
    eingabe_fenster=120,
    # Treffer-Rueckrechnung (seit 0.34.105, docs/CLIENTSEITE.md Stufe D): die
    # Kugeln eines Gasts treffen, wo die Ziele standen, als er sie sah -
    # hoechstens rueck_hoechstens s zurueck. Gemessen sieht ein Gast bei
    # 300 ms Ping rund 0,4 s zurueck (Hin- und Rueckweg, Puffer,
    # Ueberblendung). Hoeher hiesse: wer beschossen wird, wird oefter noch
    # getroffen, obwohl er bei sich schon hinter der Deckung war.
    # rueck_lagen: so viele Schritte merkt sich der Gastgeber (72 = 0,6 s);
    # rueck_suchweite: so viel weiter sucht der Treffer nach Zielen, die
    # seitdem weitergelaufen sind.
    rueck_an=True,
    rueck_hoechstens=0.5,
    rueck_lagen=72,
    rueck_suchweite=220.0,
    rueck_tempo=450.0,        # px/s: so schnell bewegt sich hoechstens etwas
    # Gerade Fluege rechnet der Gast (seit 0.34.106): jede Kugel geht nur
    # einmal hinaus (Start, Tempo, Uhrzeit), nicht in jeder Meldung.
    flug_beim_gast=True,
    # Der Sendepuffer des Systems je Gast (Bytes). Klein, damit sich dort
    # nichts sekundenlang staut: was nicht hinausgeht, merkt der Gegendruck.
    sendepuffer=65536,
    probe_ziel="10.255.255.255",   # nur um die eigene Adresse zu erfahren
    namenslaenge=10,
    passwortlaenge=16,        # laenger wird abgeschnitten
    stumm_nach=8.0,           # ohne Lebenszeichen gilt ein Gast als weg
    # So viele Zeilen duerfen sich hoechstens stauen, wenn die Leitung
    # gerade nicht mehr annimmt. Darueber wird das Ueberholte weggeworfen
    # statt nachgeschickt: eine Weltmeldung von vorhin sagt nichts, was
    # die naechste nicht besser sagt. Zwei Sekunden Takt sind reichlich
    # und trotzdem klein genug, dass kein Rueckstand entsteht.
    stau_zeilen=120,
    # Lobbys im eigenen Netz finden (lan.py). Ein eigener UDP-Port neben
    # dem Spielport: der Spielport wandert, wenn auf einem Rechner zwei
    # Lobbys offen sind, der Suchport muss fuer alle derselbe sein.
    such_port=50504,
    such_takt=1.5,            # so oft fragt die offene Liste nach
    such_vergessen=5.0,       # so lange ohne Antwort, dann faellt sie raus
    port_versuche=8,          # so viele Spielports ab `port` probiert die Lobby
)

# Spielen ueber das Internet (seit 0.34.13, dustfront/online.py).
#
# Weder Router noch Firewall muessen etwas erlauben: niemand lauscht nach
# draussen. Der Gastgeber haengt seine Lobby an einen kostenlosen "Quick
# Tunnel" von Cloudflare (Programm cloudflared) und bekommt dafuer einen
# Code aus vier Woertern (seit 0.34.261 zuerst an einen festen, siehe `feste`). Wer den Code eingibt, verbindet sich ueber
# dasselbe Programm - beide Seiten bauen nur ausgehende Verbindungen auf,
# und was lokal lauscht, lauscht nur auf 127.0.0.1. Genau das loest weder
# eine Freigabe im Router noch die Abfrage der Windows-Firewall aus.
ONLINE = dict(
    # Die Serverliste (seit 0.34.155, serverliste.py): alle `takt` s haengt ein
    # Gastgeber seine Lobby neu aus; was `gilt` s nicht erneuert wurde, zeigt
    # der Server nicht mehr (siehe docs/KONTO.md, Serverliste). Die Suche fragt
    # alle `suche_takt` s und zeigt hoechstens `hoechstens` Lobbys.
    serverliste=dict(takt=30.0, gilt=90, suche_takt=8.0, hoechstens=60),
    # SCHNELLES SPIEL (seit 0.34.239, schnellspiel.py), alles in Sekunden:
    # fruehestens nach `mindestens` beitreten, auf die Serverliste hoechstens
    # `warten`, auf das Willkommen eines Gastgebers `aufnahme`; eine Lobby, die
    # nicht ging, `sperre` lang auslassen.
    schnellspiel=dict(mindestens=1.0, warten=5.0, aufnahme=12.0, sperre=60.0),
    version="2026.10.0",      # die Fassung von cloudflared, die das Spiel laedt
    # Seit 0.34.150 nicht mehr im Spiel mitgeliefert (das waren 58 MB fuer
    # drei Systeme, von denen jeder eines braucht), sondern beim ersten
    # Spiel ueber das Internet geladen - unveraendert vom offiziellen
    # Release von Cloudflare und gegen die Pruefsumme hier verglichen.
    # Abgelegt wird es im Datenordner (pfade.py); so traegt die Datei
    # keinen "aus dem Internet"-Vermerk eines Browsers, und weder
    # SmartScreen noch Gatekeeper halten sie an.
    quelle="https://github.com/cloudflare/cloudflared/releases/download/{version}/{datei}",
    # Je System: die Datei im Release, ihre Pruefsumme, der Name des
    # Programms (in einem .tgz: der Name darin) und dessen Pruefsumme.
    # Ohne Archiv sind beide Summen dieselbe.
    pakete={
        "windows-amd64": ("cloudflared-windows-amd64.exe",
                          "86aee4017b26625cee8484c113558f48effa4cd47f7aa05fcf425604e5d2b23c",
                          "cloudflared.exe",
                          "86aee4017b26625cee8484c113558f48effa4cd47f7aa05fcf425604e5d2b23c"),
        "darwin-arm64": ("cloudflared-darwin-arm64.tgz",
                         "a2f79ff7b9420aa537d74af239f376da170bbabeb529aec416002adac6a72e70",
                         "cloudflared",
                         "72edfd3eea463aef4d5cb89e2e209cecb048cc756c2b01915de2e0ad7cb39830"),
        "darwin-amd64": ("cloudflared-darwin-amd64.tgz",
                         "903845b81828c8cb3c5d13d816a2de71c06a3da5785469df8eb0e1b736d92f9f",
                         "cloudflared",
                         "0560c9ab7281ac3f746055323623ed23bc0405b6dab9400474020cba33a978da"),
        "linux-amd64": ("cloudflared-linux-amd64",
                        "d33ff2d14475178d2012c2c56beba87389ac5ded27649519f198a7d3134a99db",
                        "cloudflared",
                        "d33ff2d14475178d2012c2c56beba87389ac5ded27649519f198a7d3134a99db"),
        "linux-arm64": ("cloudflared-linux-arm64",
                        "e6422b9d4f72d3194bc5a38676f13667c06666523217b842a877d72a80b5ac08",
                        "cloudflared",
                        "e6422b9d4f72d3194bc5a38676f13667c06666523217b842a877d72a80b5ac08"),
    },
    laden_block=65536,        # so viele Bytes liest der Lader je Durchgang
    laden_frist=20.0,         # so lange darf das Laden ohne ein Byte stehen
    endung=".trycloudflare.com",
    start_frist=40.0,         # so lange darf der Tunnel brauchen, bis der Code steht
    zugang_frist=15.0,        # so lange darf der Zugang des Gastes brauchen
    neustart_nach=20.0,       # ein abgebrochener Tunnel wird so viel spaeter neu versucht
    neustart_hoechstens=3,    # so oft hintereinander, dann bleibt es beim Fehler
    # Seit 0.34.254: steht der Name eines Codes schon im Internet? Cloudflare
    # traegt ihn seit Dezember 2026 oft erst Minuten nach der Vergabe ein.
    # Gefragt wird per HTTPS, nicht ueber das System: das merkte sich ein Nein.
    namen_quelle="https://cloudflare-dns.com/dns-query?name={name}&type=A",
    namen_takt=5.0,           # Sekunden zwischen zwei Fragen
    namen_frist=6.0,          # so lange darf eine Antwort dauern
    namen_geduld=2700.0,      # so lange wartet ein Gast auf den Namen (gemessen am 30.12.2026: 15 Minuten)
    # Feste Tunnel (seit 0.34.261, feste_tunnel.py): mit ihnen kommt man sofort
    # herein. `adresse`: der Vermittler im Cloudflare-Konto des Projekts, leer
    # schaltet ihn ab (dann nur Quick Tunnels). `halten`: so oft erneuert eine
    # Lobby ihre Leihe - der Vermittler gibt den Tunnel nach 150 s ohne Meldung
    # frei. `frist`: so lange darf eine Antwort dauern. `start_frist`: steht der
    # Tunnel bis dahin nicht, nimmt die Lobby einen Quick Tunnel. `geduld`: so
    # lange klopft ein Gast weiter an, wenn der Gastgeber gerade neu verbindet.
    feste=dict(adresse="https://lobby.dustfront-9ea9dc.workers.dev",
               halten=60.0, frist=8.0, start_frist=25.0, geduld=6.0),
    # Der Weg eines Gastes ohne cloudflared (seit 0.34.20, wszugang.py):
    # dasselbe, was `cloudflared access tcp` tut, in Python. Auf iOS darf
    # ein Spiel kein zweites Programm starten.
    ws_frist=12.0,            # so lange darf der Handschlag mit Cloudflare dauern
    ws_block=16384,           # so viele Bytes liest der Weg je Durchgang
)

# Freunde und Einladungen (seit 0.34.240, freunde.py). `beispiele` sind
# erfundene Mitspieler, im Spiel ueberall mit TEST beschriftet; `takt`: so
# lange (s) behaelt einer seinen Zustand; `antwort`: nach so vielen Sekunden
# antwortet er auf eine Einladung.
# Angemeldet laufen Freunde ueber den Server (seit 0.34.253): alle `abruf`
# Sekunden fragt das Spiel nach, mit offener Seite FREUNDE alle `abruf_seite`.
# Der Server haelt einen 90 Sekunden nach der letzten Frage fuer weg.
FREUNDE = dict(
    abruf=30.0,
    abruf_seite=8.0,
    hoechstens=40,
    beispiele=("ROSTLOTTE", "KOLBEN_KAI", "FUNKER_FIN", "STAUBMAUS", "DIESEL-DORA"),
    takt=240.0,
    antwort=(1.5, 4.0),
)

# Touch-Steuerung (seit 0.34.20, dustfront/touch.py). An auf iOS, auf dem
# Rechner mit DUSTFRONT_TOUCH=1 zum Ausprobieren. Masse in Pixeln der
# Spielflaeche (640 x 360); auf einem iPhone ist ein Pixel davon etwa ein
# Punkt, und Apple empfiehlt Ziele ab 44 Punkten.
TOUCH = dict(
    stick_radius=34.0,        # so weit reicht ein Stick bis zum Anschlag
    tot=0.18,                 # Anteil des Radius, der noch nichts tut
    voll_ab=0.72,             # ab diesem Anteil laeuft man mit voller Kraft
    feuer_ab=0.55,            # der rechte Stick schiesst ab diesem Anteil
    ziel_nah=55.0,            # Abstand des Zielpunkts bei leicht gedruecktem Stick
    ziel_weit=190.0,          # ... und am Anschlag (Wurfweite einer Granate)
    links_bis=0.42,           # der linke Stick nimmt Finger bis hier (Anteil der Breite)
    knopf_radius=19.0,
    deckkraft=110,            # 0 bis 255, so sichtbar liegen Sticks und Knoepfe
    zwei_finger_rad=22.0,     # so weit schieben zwei Finger im Menue fuer eine Rad-Raste
    zoom_schritt=26.0,        # so viel weiter oder enger zwei Finger fuer eine Zoomstufe
    hotbar_zugabe=14,         # so viel hoeher als gezeichnet nimmt ein Hotbar-Platz Finger an
    # In Menues ein kleiner ESC-Knopf oben rechts: manche Schirme (Inventar,
    # Rundentafel) verlaesst man sonst nur mit der Escape-Taste.
    esc_mitte=(624, 14),
    esc_radius=11.0,
    # Die Knoepfe: Aktion (wie in K.TASTEN der Einstellungen), Aufschrift,
    # Mitte auf der Spielflaeche, Art. Oben rechts bleibt frei: dort steht
    # die Ebenenanzeige (E0, E1, E2) und darunter der Punktestand.
    # "halten" haelt die Taste, solange der Finger liegt (Dash ist im Buggy
    # die Handbremse, Nutzen hilft auf);
    # "druck" ist ein kurzer Druck; "waffe" schaltet zur naechsten Waffe;
    # "umschalten" haelt die Taste bis zum naechsten Druck (Zielen mit dem
    # Scharfschuetzengewehr).
    knoepfe=(
        ("pause",     "II",   (568, 22),  "druck"),
        ("ebenen",    "EBN",  (526, 22),  "druck"),
        ("inventar",  "INV",  (484, 22),  "druck"),       # nur allein (Testkarte)
        ("dash",      "DASH", (596, 232), "halten"),
        ("nachladen", "R",    (552, 268), "druck"),
        ("nutzen",    "E",    (596, 186), "halten"),
        ("heilen",    "+",    (508, 290), "druck"),
        ("nahkampf",  "F",    (552, 222), "druck"),
        ("waffe",     "WFF",  (596, 278), "waffe"),
        ("zweit",     "ZIEL", (552, 176), "umschalten"),
    ),
)

# Die drei Spielarten im Mehrspieler.
#
#   pvp     nur Spieler gegeneinander, endet nach Zeit oder Abschuessen
#   pve     alle zusammen gegen Wellen, endet wenn alle am Boden liegen
#   pvpve   Wellen und Spieler gegeneinander, endet wie pvp
#
# gegner  = es kommen Wellen
# beute   = Spieler koennen sich gegenseitig treffen
# revive  = wer faellt, liegt am Boden und kann aufgeholfen bekommen
# teams   = zwei Mannschaften statt jeder fuer sich
# runden  = ein Leben je Runde, wer zuerst genug Runden hat, gewinnt
# zone    = ein Kreis in der Kartenmitte, der erobert wird
#
# Seit 0.34.204 (gewuenscht: "es ist vollkommen okay, dass bestimmte
# Spielmodi nur auf bestimmten Maps funktionieren, fuer die sie extra
# gemacht sind"):
# karten        = welche Art Karte die Spielart braucht (KARTEN_ARTEN);
#                 ohne den Eintrag die Arenen. Nur die stehen in der Lobby
#                 zur Wahl.
# eigenes_ende  = die Spielart endet selbst (Ziel, Masten, Depot ...) - die
#                 Regel RUNDE ENDET NACH bewirkt dort nichts und steht nicht da.
# ende_punkte   = "nach Abschuessen" zaehlt dort Punkte des Teams.
# `alle_karten` (seit 0.34.217, gewuenscht: "bei so offenen Sachen wie PvP,
# PvE und so immer alle Maps auswaehlen"): die offenen Spielarten ohne
# eigenes Ziel bieten jede Karte an, auch Front, Festung und Heerstrasse.
MODI = {
    "pvp":    dict(name="PVP",    gegner=False, beute=True,  revive=False,
                   teams=False, runden=False, zone=False, alle_karten=True,
                   hinweis="Jeder gegen jeden."),
    "pve":    dict(name="PVE",    gegner=True,  beute=False, revive=True,
                   teams=False, runden=False, zone=False, alle_karten=True,
                   hinweis="Alle zusammen gegen die Wellen."),
    "pvpve":  dict(name="PVPVE",  gegner=True,  beute=True,  revive=False,
                   teams=False, runden=False, zone=False, alle_karten=True,
                   hinweis="Jeder gegen jeden, und dazu kommen die Wellen."),
    "team":   dict(name="TEAM",   gegner=False, beute=True,  revive=False,
                   teams=True,  runden=False, zone=False, alle_karten=True,
                   hinweis="Zwei Teams. Jeder Abschuss zählt für dein Team."),
    "versus": dict(name="VERSUS", gegner=False, beute=True,  revive=True,
                   teams=True,  runden=True,  zone=False, alle_karten=True,
                   hinweis="Zwei Teams, ein Leben je Runde. Mitspieler können dir aufhelfen."),
    "huegel": dict(name="HÜGEL", gegner=False, beute=True,  revive=False,
                   teams=True,  runden=False, zone=True, alle_karten=True,
                   hinweis="Zwei Teams. Der Kreis gehört, wer mehr Leute darin hat."),
    # Seit 0.34.95: zwei Armeen auf einer grossen Karte, links gegen
    # rechts, mit Fahrzeugen in jeder Basis (K.SCHLACHT). Gewuenscht, ein
    # wenig nach Battlefront: keine Phasen, nur Abschuesse fuer die Seite.
    "schlacht": dict(name="SCHLACHT", gegner=False, beute=True, revive=False,
                     teams=True, runden=False, zone=False, schlacht=True, karten="front",
                     hinweis="Zwei Armeen, links gegen rechts, mit Fahrzeugen. "
                             "Jeder Abschuss zählt für dein Team."),
    # STELLUNG (seit 0.34.173, gewuenscht: "eine Base gegen Wellen an
    # GOAP-Bots verteidigen, in Koop"): alle Menschen in ROT halten eine
    # Festung, BLAU kommt nur in Wellen (K.STELLUNG, stellung.py). Darunter
    # laeuft SCHLACHT (Nachschub, Dropzonen, Front), deshalb schlacht=True.
    "stellung": dict(name="STELLUNG", gegner=False, beute=True, revive=False,
                     teams=True, runden=False, zone=False, schlacht=True, stellung=True, stufen=True,
                     koop=True, karten="stellung", eigenes_ende=True,
                     hinweis="Koop: Haltet den Kommandostand gegen Wellen aus Soldaten, "
                             "Fahrzeugen und Mechs. Zwischen den Wellen wird gebaut."),
    # EVAKUIERUNG (seit 0.34.174, evakuierung.py): Koop gegen die Zombiewellen
    # mit Auftrag - drei Relais hochfahren, Tragschrauber rufen, einsteigen.
    "evakuierung": dict(name="EVAKUIERUNG", gegner=True, beute=False, revive=True,
                        teams=False, runden=False, zone=False, evakuierung=True, stufen=True, koop=True,
                        hinweis="Koop: Fahrt drei Funkrelais hoch, ruft den "
                                "Tragschrauber und steigt ein, bevor er abhebt."),
    # MECHKOENIG (seit 0.34.175, mechkoenig.py): ein Mech, zwei Teams - wer
    # drinsitzt, punktet je Sekunde. Klein und schnell, auch fuer wenige.
    "mechkoenig": dict(name="MECHKÖNIG", gegner=False, beute=True, revive=False,
                       teams=True, runden=False, zone=False, mechkoenig=True, stufen=True, bots_vorgabe=8,
                       ende_punkte=True,
                       hinweis="Ein Mech landet in der Mitte. Wer drinsitzt, punktet für sein Team; "
                               "fällt er, kommt der nächste."),
    # KONVOI (seit 0.34.176, konvoi.py): ROT begleitet einen Trosswagen ueber
    # die Karte, BLAU haelt ihn auf.
    "konvoi": dict(name="KONVOI", gegner=False, beute=True, revive=False,
                   teams=True, runden=False, zone=False, konvoi=True, stufen=True, bots_vorgabe=8,
                   eigenes_ende=True,
                   hinweis="ROT begleitet den Trosswagen bis ans Ziel, BLAU hält ihn auf. "
                           "Er fährt nur, wenn ROT nah dran ist und BLAU nicht."),
    # BEUTEZUG (seit 0.34.177, beutezug.py): zwei Teams und die Zombiewellen -
    # Zombies und Bosse bringen Punkte, ein Boss dazu einen Mech per Kapsel.
    "beutezug": dict(name="BEUTEZUG", gegner=True, beute=True, revive=False,
                     teams=True, runden=False, zone=False, beutezug=True, stufen=True, bots_vorgabe=8,
                     ende_punkte=True,
                     hinweis="Zwei Teams, dazwischen die Horde. Zombies bringen Punkte, "
                             "wer den Boss erlegt, bekommt einen Mech."),
    # STURMLANDUNG (seit 0.34.178, sturmlandung.py): keine Basis - jeder kommt
    # per Hoellenkapsel; wer alle drei Funkmasten der anderen zerstoert, gewinnt.
    "sturmlandung": dict(name="STURMLANDUNG", gegner=False, beute=True, revive=False,
                         teams=True, runden=False, zone=False, sturmlandung=True, stufen=True, bots_vorgabe=8,
                         eigenes_ende=True,
                         hinweis="Jeder landet per Höllenkapsel. Zerstört die drei Funkmasten "
                                 "der anderen, bevor sie eure zerstören."),
    # UEBERFALL (seit 0.34.195, ueberfall.py und kolonne.py, gewuenscht: "eine
    # Kolonne ueberfallen ... mit vielen Bots und Fahrzeugen in Formation ...
    # bestimmte Fahrzeuge zerstoeren ... sehr viele Punkte ... Respawns
    # begrenzt, nur an bestimmten Stationen"). Koop: alle Menschen sind ROT,
    # BLAU ist die Kolonne. Darunter laeuft SCHLACHT (Nachschub, Dropzonen).
    "ueberfall": dict(name="ÜBERFALL", gegner=False, beute=True, revive=False,
                      teams=True, runden=False, zone=False, schlacht=True, ueberfall=True, stufen=True,
                      koop=True, karten="ueberfall", eigenes_ende=True,
                      hinweis="Koop: Überfallt die Kolonne. Zerstört die markierten Fahrzeuge, bevor sie "
                              "das Depot erreichen. Wieder einsteigen nur an Stationen, und nicht beliebig oft."),
    # AUTOBALL (seit 0.34.232, autoball.py): jeder im eigenen Buggy, ein
    # grosser Ball, zwei Tore - Rocket League von oben. "ball" ist der
    # Schalter, an dem das Gefecht es erkennt. Uhr, Tore und Verlaengerung
    # fuehrt die Spielart selbst; die Uhr stellt man trotzdem ein (SPIELZEIT).
    "autoball": dict(name="AUTOBALL", gegner=False, beute=False, revive=False,
                     teams=True, runden=False, zone=False, ball=True, karten="autoball",
                     eigenes_ende=True,
                     hinweis="Im Buggy den Ball ins fremde Tor."),
    # Keine Spielart, die man waehlt, sondern der Ort dazwischen: hier
    # landet man beim Aufmachen und nach jeder Runde (siehe LOBBY).
    # "gegner" steht an, weil es im Gehege Zombies gibt - Wellen gibt es
    # keine, das Gefecht fragt vorher nach `lobby`.
    "lobby":  dict(name="LOBBY",  gegner=True,  beute=True,  revive=False,
                   teams=False, runden=False, zone=False, lobby=True,
                   hinweis="Herumlaufen, üben und auf die Runde warten."),
}
MODUS_VORGABE = "pvp"

# Welche Art eine Karte ist (seit 0.34.204), am Kopf der Karte erkannt: die
# erste Zeile, deren Schluessel alle im Kopf stehen (auch mit Nummer dahinter,
# "landezone1"), gilt. Eine Spielart mit `karten` (MODI) bekommt in der Lobby
# nur Karten dieser Art; ohne `karten` die Arenen - Karten ohne Lager,
# Strasse oder Festung. So stehen die grossen Frontkarten nur bei SCHLACHT,
# die Festung nur bei STELLUNG und die Heerstrasse nur bei UEBERFALL.
# Was einen auf der Karte erwartet - die Hilfe zur Zeile KARTE (seit 0.34.227).
KARTEN_HILFE = {
    "": "DIE KLEINE TESTKARTE MIT DREI EBENEN.",
    "arena": "DAS SPIELFELD FÜR AUTOBALL: EIN EBENER PLATZ, LINKS UND RECHTS EIN TOR.",
    "flusstal": "GROSS UND GRÜN. EIN FLUSS TRENNT DIE SEITEN, ÜBER BRÜCKEN UND FURTEN KOMMT MAN HINÜBER.",
    "heerstrasse": "SEHR LANG. EINE STRASSE DURCH DORF, SCHLUCHT UND WALD, MIT EINER BRÜCKE. GUT FÜR HINTERHALTE.",
    "kanalstadt": "GROSSE ZERSCHOSSENE STADT. HÄUSERKAMPF ZU BEIDEN SEITEN EINES KANALS.",
    "schneefeld": "KLEIN UND KALT. OFFENE FLÄCHE UM EIN PAAR GEBÄUDE HERUM.",
    "staubtal": "GROSSE WÜSTE AUF DREI EBENEN. WER OBEN AUF DEN TAFELBERGEN STEHT, SIEHT WEIT.",
    "staubtal_offen": "GROSSE, FLACHE WÜSTE MIT WENIG DECKUNG. DAS RICHTIGE FÜR FAHRZEUGE.",
    "stellung": "MITTELGROSS. EIN BEFESTIGTES LAGER, RINGSUM LANDEZONEN.",
}

# Komfort im Gefecht (seit 0.34.227, komfort.py).
KOMFORT = dict(
    ping_takt=1.0,           # so oft misst der Gast den Ping
    leitung_still=2.0,       # so lange nichts vom Gastgeber: Hinweis im Bild
    frage=4.0,               # so lange gilt "NOCH EINMAL DRÜCKEN"
    grund_warten=0.6,        # so lange wartet der Gast nach dem Auflegen auf den Grund von cloudflared
    code_gilt=12 * 3600,     # so lange steht der letzte Online-Code im Feld
)
# Zeichen fuers eigene Team (mittlere Maustaste oder B).
MARKE = dict(
    dauer=12.0,              # so lange steht es
    takt=0.35,               # so schnell hintereinander darf einer markieren
    greifen=30.0,            # so nah am Mauspunkt gilt es einem Gegner, einem Wagen, dem eigenen Zeichen
    sicht=1100.0,            # nur bis hier wird ein Gegner oder Wagen erkannt
)

KARTEN_ARTEN = (
    ("autoball", ("tor_", "anstoss_")),        # zwei Tore und Anstossplaetze (seit 0.34.232)
    ("ueberfall", ("strasse", "depot")),       # Route der Kolonne und ihr Depot
    ("stellung", ("zone", "landezone")),       # Lager zum Halten, Landezonen der Wellen
    ("front", ("basis", "punkt")),             # Lager beider Seiten und Punkte dazwischen
)
KARTEN_ART_SONST = "arena"

# STELLUNG (seit 0.34.173, stellung.py): Koop-Verteidigung einer Festung.
# Die Menschen (und `kameraden` Bots) sind ROT und halten den Punkt
# KOMMANDOSTAND der Karte; faellt er an BLAU, ist die Runde verloren. BLAU
# kommt nur in Wellen - Bots, die nicht wiederkommen (`verstaerkung`), dazu
# Fahrzeuge mit Fahrer, Mechs per Abwurf und Fallschirmjaeger hinter die
# Mauer. Zwischen den Wellen ist Bauzeit: Sandsaecke, Mauern ausbessern,
# MG-Nester (K.SCHLACHT belohnungen, Gruppe BAUEN).
STELLUNG = dict(
    karte="stellung",
    wellen=10,                 # so viele Wellen, dann ist sie gehalten
    # Seit 0.34.181 kuerzer (gemeldet: "es kommen lange keine Gegner"): vorher
    # 35 und 40 s, und dazu eine halbe Minute Fussmarsch vom Lager.
    erste_bau=20.0,            # Bauzeit vor der ersten Welle (s)
    bau=30.0,                  # Bauzeit zwischen den Wellen (s)
    vorposten_jeder=3,         # hat die Karte Vorposten: jeder dritte Soldat zieht zuerst dorthin, die anderen zum Stand
    grund=5,                   # Soldaten in Welle 1 ...
    je_welle=2.2,              # ... so viele mehr je Welle
    je_spieler=0.35,           # ... und so viel mehr Anteil je weiterem Menschen
    hoechstens=60,             # mehr kommen in keiner Welle
    gleichzeitig=16,           # so viele Soldaten der Welle hoechstens zugleich auf der Karte
    schub=4,                   # so viele kommen auf einmal nach
    schub_pause=2.5,           # so lange zwischen zwei Schueben (s)
    kameraden=3,               # so viele Bots kaempfen mit den Menschen (ROT), Regel VERBUENDETE AUTOMATISCH
    kameraden_hoechstens=8,    # so viele kann man hoechstens fest einstellen (Regel VERBUENDETE)
    bonus=4,                   # Punkte fuer jeden Menschen nach einer gehaltenen Welle
    bonus_je_welle=1,          # ... und so viel mehr je Welle
    kommandostand="KOMMANDOSTAND",   # der Punkt der Karte, der nicht fallen darf
    kommandostand_zaeh=4.0,    # so viel langsamer als ein gewoehnlicher Punkt faellt er
    kommandostand_gewicht=3.0, # so viel wichtiger ist er den Kameraden als ein bedrohter Punkt
    # Fahrzeuge mit Fahrer ab dieser Welle (Welle: Arten), sie kommen von den Lagern.
    fahrzeuge={3: ("panzerwagen",), 4: ("krad", "krad"), 5: ("panzerwagen", "werfer"),
               6: ("panzer",), 7: ("panzerwagen", "flakwagen"), 8: ("panzer", "jagdpanzer"),
               9: ("panzer", "panzerwagen", "werfer"), 10: ("panzer", "panzer", "jagdpanzer")},
    # Mechs am Schirm, nahe der Festung (Welle: Arten).
    mechs={4: ("schreiter",), 6: ("glutstampfer",), 7: ("brecher",), 8: ("schreiter", "glutstampfer"),
           9: ("bollwerk", "brecher"), 10: ("bollwerk", "brecher", "glutstampfer")},
    # So viele Truppenkapseln je Welle (seit 0.34.186 statt Fallschirmjaeger-Trupps).
    kapseln={5: 1, 8: 1, 9: 2, 10: 2},
    abwurf_weite=(420.0, 820.0),            # Karte ohne Landezonen: so weit vom Kommandostand landet alles
    # Landungen (seit 0.34.185, gewuenscht: "klar auf der Map markiert, wo
    # Gegner-Drops und Spawns passieren, wie im Defense Mode in Helldivers").
    # Jede Welle kommt in Trupps; jeder Trupp wird an einer Landezone der
    # Karte (`landezoneN:` im Kopf) angekuendigt - auf dem Boden, auf Karte
    # und Minikarte und mit Pfeil am Bildrand - und landet nach `vorwarnung`
    # in Kapseln. Fahrzeuge fahren vom Aufmarsch (Basen von BLAU) los, auch
    # angekuendigt.
    vorwarnung=8.0,            # so lange vorher wird eine Landung angekuendigt (s)
    trupp=(3, 5),              # so viele Soldaten landen zusammen
    landungen_zugleich=2,      # so viele Landungen hoechstens zugleich angekuendigt
    landung_pause=3.0,         # so lange zwischen zwei Ankuendigungen (s)
    kapsel_takt=0.3,           # so lange zwischen den Kapseln eines Trupps (s)
    lz_streuung=110.0,         # so weit um die Mitte der Landezone schlagen sie ein (px)
    lz_radius=165.0,           # so gross ist die Landezone auf Boden und Karte (px)
    nachlauf=3.0,              # so lange bleibt die Marke nach der Landung stehen (s)
    alarm_takt=8.0,            # so oft hoechstens die Meldung DURCHBRUCH (s)
    # Punkte in STELLUNG (seit 0.34.185, gewuenscht: "das Punktesystem fuer
    # diesen Modus umbauen"). Sie sind die Waehrung fuer Nachschub und BAUEN
    # (schlacht_punkte) und zaehlen nicht ins Konto.
    punkte=dict(
        abschuss=1,            # je Angreifer
        vor_der_mauer=1,       # ... mehr, wenn er draussen faellt (noch nicht im Lager)
        landung=3,             # ein ganzer Trupp faellt, ohne ins Lager zu kommen: fuer jeden Verteidiger
        kein_durchbruch=4,     # die Welle kam nirgends ins Lager: fuer jeden Verteidiger
        ohne_verluste=3,       # in der Welle ist kein Verteidiger gefallen
    ),
    # Bauen (BAUEN in der Nachschubtafel): nur so weit um den Kommandostand.
    bau_weite=900.0,
    sandsack_laenge=3,         # so viele Saecke legt ein Kauf quer
    ausbessern_weite=150.0,    # so weit um den Klick wird ausgebessert (Mauer, Sandsack, Holzkiste)
    # Nach so vielen Sekunden einer Welle zaehlen bis zu `frist_rest` Nachzuegler,
    # die sich irgendwo festgelaufen haben, nicht mehr (die Welle gilt als gehalten).
    frist=300.0, frist_rest=2,
)

# EVAKUIERUNG (seit 0.34.174, evakuierung.py). Die Zombies sind die Wellen
# aus PVE; dazu Horden an den Relais und an der Landezone (`horde_*` je Minute).
EVAKUIERUNG = dict(
    relais=3,                  # so viele Funkrelais
    relais_abstand=1100.0,     # so weit liegen sie voneinander und vom Einstieg (px, kleiner auf kleinen Karten)
    radius=70.0,               # wer so nah steht, faehrt es hoch
    halten=30.0,               # so lange braucht einer allein (s)
    mehr=0.5,                  # jeder weitere im Kreis: so viel schneller
    ruf=75.0,                  # so lange braucht der Tragschrauber (s)
    warten=40.0,               # so lange wartet er an der Landezone (s)
    einsteigen=3.0,            # so lange muessen alle, die noch stehen, in der Zone sein
    zone_radius=110.0,
    zone_abstand=1300.0,       # so weit liegt die Landezone vom letzten Relais
    horde_takt=6.0,            # so oft kommt ein Schub der Horde (s)
    horde_relais=24.0,         # Zombies je Minute, solange jemand ein Relais hochfaehrt
    horde_ruf=42.0,            # ... waehrend man auf den Tragschrauber wartet
    horde_hoechstens=55,       # mehr Zombies auf einmal nicht
    # Welche Arten die Horde schickt, ab welcher Welle.
    horde_arten=(("laeufer", 1), ("renner", 2), ("brecher", 3), ("speier", 4), ("blaeher", 5)),
)

# MECHKOENIG (seit 0.34.175, mechkoenig.py).
MECHKOENIG = dict(
    ziel=100,                  # so viele Punkte gewinnen (Vorgabe; ENDE NACH ABSCHUESSEN stellt es um)
    punkte_je_s=1.0,           # so viele Punkte je Sekunde im Mech
    erster=6.0,                # so lange nach Rundenbeginn kommt der erste (s)
    pause=8.0,                 # so lange nach dem Fall der naechste (s)
    leben_faktor=1.6,          # so viel mehr Leben als ein gewoehnlicher Mech dieser Art
    arten=("schreiter", "glutstampfer", "brecher", "bollwerk"),
    mitte_anteil=0.32,         # er landet hoechstens so weit (Anteil der kuerzeren Kartenseite) von der Mitte
    weg_vom_letzten=500.0,     # ... und nicht naeher an der Stelle des letzten (px)
    umsteigen=220.0,           # so nah am freien Mech steigt ein Bot aus seinem Wagen und nimmt den Mech (px, seit 0.34.195)
)

# KONVOI (seit 0.34.176, konvoi.py).
KONVOI = dict(
    zeit=240.0,                # so viel Zeit hat ROT am Anfang (s)
    zeit_bonus=90.0,           # so viel mehr an jedem Kontrollpunkt
    kontrollpunkte=(1.0 / 3.0, 2.0 / 3.0),   # Anteile der Route
    nah=150.0,                 # so nah muss man am Wagen sein, damit man zaehlt
    tempo=36.0,                # px/s mit einem Angreifer
    mehr=0.25,                 # jeder weitere: so viel schneller ...
    hoechstens=1.75,           # ... bis hoechstens so viel
    rueck_nach=10.0,           # so lange allein, dann rollt er zurueck
    rueck_tempo=12.0,          # px/s
    einstieg_hinten=600.0,     # ROT steigt so weit hinter dem Wagen ein
    einstieg_vorn=1100.0,      # BLAU so weit vor ihm
    abfangen=420.0,            # so weit vor dem Wagen ziehen Bots von BLAU hin
    laenge_hoechstens=7000.0,  # laengere Routen enden vorher (auf grossen Karten waeren es sonst 13 km)
)

# BEUTEZUG (seit 0.34.177, beutezug.py).
BEUTEZUG = dict(
    zombie=1,                  # so viele Teampunkte je Zombie
    boss=10,                   # ... je Boss (dazu ein Mech per Kapsel)
    mechs=("brecher", "glutstampfer", "schreiter", "bollwerk"),
)

# STURMLANDUNG (seit 0.34.178, sturmlandung.py).
STURMLANDUNG = dict(
    masten=3,                  # Funkmasten je Team
    mast_leben=1400.0,         # so viel haelt einer aus (Kugeln ritzen, Sprengstoff zaehlt)
    mast_radius=13.0,
    mast_weite=(260.0, 900.0), # so weit vom Anker der eigenen Seite stehen sie
    mast_abstand=380.0,        # so weit mindestens voneinander
    landen_weite=(90.0, 260.0),   # so weit von einem Kameraden oder Masten schlaegt man ein
    kapsel_laenge=34,          # so gross ist die Kapsel eines Menschen (kapsel.kodieren)
    quetschen=160.0,           # so viel Schaden fuer den, auf den sie faellt
    quetschen_weite=26.0,
    schutz=1.5,                # so lange ist man nach der Landung geschuetzt (s)
    bots_angriff=0.7,          # so viele Bots greifen Masten an, die anderen bewachen
    # Seit 0.34.179 schiessen Bots auf Masten (gewuenscht: "schlecht, aber sie
    # machen es"): so viel groesser ihr Zielfehler darauf, und so viel weiter
    # weg (px) zaehlt ein Mast bei der Wahl - ein Mensch in Sicht geht vor.
    bot_mast_fehler=3.0,
    bot_mast_abschlag=700.0,
)

# Lobby-Regel LAUFTEMPO (seit 0.34.221, gewuenscht "schnellere Geschwindigkeit"):
# alle Figuren - Spieler und Bots - laufen um so viele Prozent schneller.
# Fahrzeuge, Monster und Geschosse bleiben, wie sie sind.
LAUFTEMPO = dict(wahl=(100, 115, 130, 150), vorgabe=100)

# NACHSCHUB in JEDER GEGEN JEDEN (seit 0.34.216, gewuenscht: "PvP ... wo aber
# auch das Stratagem-System verfuegbar ist ... alle gegen alle"): eine Regel
# der Lobby fuer PVP und PVPVE. Jeder hat eigene Punkte, Abschuesse bringen
# welche (K.SCHLACHT punkte), TAB oeffnet dieselbe Tafel wie in SCHLACHT.
# Gesperrt ist, was an zwei Seiten haengt: Bots aus der Kapsel (wem
# gehorchen sie?), Aufklaerung und Funkwagen (fuer eine Seite), Bauen.
PVP_NACHSCHUB = dict(
    modi=("pvp", "pvpve"),
    punkte_start=20,                 # so viele hat jeder zu Beginn der Runde
    punkte_wahl=(0, 10, 20, 40, 80),
    gesperrt=("truppenkapsel", "aufklaerung", "funkwagen", "bau_sandsack", "bau_ausbessern", "bau_mg"),
    abstand=350.0,                   # so nah an einem anderen Kaempfer landet nichts (px)
)

# UEBERFALL (seit 0.34.195, ueberfall.py): die Spielart. Die Kolonne selbst
# (Aufstellung, Formation, KI) steht in K.KOLONNE.
UEBERFALL = dict(
    karte="heerstrasse",
    # Wie oft jeder von ROT wieder einsteigt (Regel WIEDEREINSTIEG, 0 = ohne Grenze).
    leben=6,
    leben_wahl=(3, 6, 10, 0),
    # Nachschubpunkte je Mensch zu Beginn (gewuenscht: "sehr viele Punkte").
    punkte_start=150,
    punkte_wahl=(80, 150, 250, 400),
    punkte=dict(
        abschuss=1,            # je Soldat der Kolonne
        ziel=20,               # ein Zielfahrzeug zerstoert: fuer jeden von ROT
        ziel_selbst=10,        # ... und fuer den, der es zerstoert hat, noch einmal so viel
        begleiter=2,           # ein anderes Fahrzeug der Kolonne (dazu der Preis wie in SCHLACHT)
    ),
    # Die Zielfahrzeuge (Art, Name). Sie halten `ziel_leben` mal so viel aus.
    ziele=(("trosswagen", "MUNITIONSTROSS"), ("funkwagen", "STABSFUNK"), ("werfer", "RAKETENWERFER")),
    ziel_leben=1.8,
    # Stationen (die Basen von ROT auf der Karte): dort steigt ROT ein, aber
    # nicht, solange die Kolonne naeher als `station_sperre` px ist.
    station_sperre=650.0,
    # Kein Abwurf naeher als so viel an der Kolonne (sonst fiele ein Panzer auf sie).
    vorsprung=1400.0,         # px auf der Route: so weit vor dem Kopf liegt die Station, an der ROT einsteigt
    abwurf_abstand=260.0,
    # So lange hoechstens (s) - dann hat die Kolonne durchgehalten.
    zeit=1800.0,
    kameraden=2,               # Bots fuer ROT (Regel KI-UNTERSTUETZUNG, VERBUENDETE AUTOMATISCH)
)

# Die Kolonne (seit 0.34.195, kolonne.py): wer mitfaehrt, in welcher Rolle,
# wie die Formation atmet und worauf die Fuehrung wie reagiert.
KOLONNE = dict(
    takt=0.5,                  # so oft beurteilt die Fuehrung die Lage (s)
    # Die Aufstellung von vorn nach hinten: (Rolle, Art). "trupp" ist ein
    # Trupp zu Fuss, alles andere ein Fahrzeug mit Fahrer. Seit 0.34.205
    # darf ein Eintrag auch eine REIHE sein - mehrere (Rolle, Art)
    # nebeneinander, von links nach rechts: jeder Zielwagen faehrt in der
    # Mitte, links und rechts ein Begleiter. Gewuenscht: "dass diese
    # Fahrzeuge wirklich immer ... nicht umringt, aber dass halt immer noch
    # Fahrzeuge neben ihnen fahren" - einspurig schoss ein Jagdpanzer von
    # der Seite jedes Ziel frei ab. In einer Spur (SPUR HALTEN) fahren die
    # Reihen wieder hintereinander, links zuerst.
    aufstellung=(
        ("spitze", "krad"), ("spitze", "buggy"),
        ("vorhut", "trupp"), (("vorhut", "panzer"), ("vorhut", "schreiter")),
        (("geleit", "panzerwagen"), ("ziel", "trosswagen"), ("geleit", "spulenwagen")),
        ("flanke", "trupp"),
        (("flak", "flakwagen"), ("ziel", "funkwagen"), ("schwer", "brecher")),
        ("reserve", "trupp"),
        # Der Flakpanzer (seit 0.34.203) deckt die hintere Haelfte gegen Flieger.
        (("flak", "flakpanzer"), ("ziel", "werfer"), ("schwer", "glutstampfer")),
        ("flanke", "trupp"),
        (("nachhut", "jagdpanzer"), ("nachhut", "bollwerk")), ("nachhut", "trupp"),
        ("luft", "kampfheli"), ("luft", "tragschrauber"),
    ),
    reihe_quer=80.0,           # so weit nebeneinander fahren die Wagen einer Reihe (Mitte zu Mitte)
    reihe_abstand=150.0,       # ... und so weit hinter der Reihe davor (Wagen sind bis 96 px lang)
    trupp=5,                   # so viele Mann je Trupp (nach Schwierigkeit mehr oder weniger)
    trupp_je_spieler=0.15,     # ... und so viel Anteil mehr je weiterem Menschen
    # Abstaende in der Reihe (px auf der Route, nach hinten) und zur Seite.
    abstand=118.0,             # zwischen zwei Fahrzeugen
    abstand_trupp=150.0,       # so lang ist ein Trupp in der Reihe
    spitze_vor=(300.0, 430.0), # so weit vor der Kolonne fahren Krad und Buggy
    flanke_seite=150.0,        # so weit neben der Strasse gehen die Flankentrupps
    trupp_quer=60.0,           # die Leute eines Trupps in zwei Reihen, so weit auseinander
    luft_hoehe=260.0,          # so weit seitlich kreisen die Hubschrauber (jeder auf seiner Seite)
    luft_abstand=320.0,        # ... und so weit nebeneinander fliegen sie zum Feind hin (seit 0.34.205)
    luft_ankommen=90.0,        # so nah faehrt der Kampfheli an seinen Platz heran (seit 0.34.205) ...
    luft_neu=0.5,              # ... und holt ihn so oft neu (s)
    # Tempo (px/s), auf das die Spitze der Kolonne zugeht.
    tempo=46.0,                # Marsch
    tempo_kontakt=30.0,        # mit Kontakt an der Seite oder hinten (durchziehen)
    tempo_eilig=72.0,          # raus aus dem Feuer, Durchbruch
    tempo_minen=16.0,          # die Spitze prueft die Spur
    beschleunigen=18.0,        # so schnell aendert sich das Tempo (px/s je s)
    aufholen=90.0,             # wer hinter seinem Platz ist, faehrt so viel schneller
    warten=260.0,              # ist ein Zielwagen weiter hinter seinem Platz, wartet die Spitze
    # Testmodus (Spawner UEBERFALL: KOLONNE): so lang wird die Route, und
    # die kleine Kolonne.
    test_weite=3600.0,
    test_klein=(("spitze", "krad"), ("vorhut", "trupp"), ("geleit", "panzerwagen"),
                ("ziel", "trosswagen"), ("nachhut", "trupp")),
    abstand_halten=22.0,      # px Rand zu Rand: weniger vor der Nase, und der Wagen wartet
    aufmarsch_dehnung=0.72,   # so eng steht die Reihe am Anfang (1 = Marschabstand)
    platz_nah=26.0,            # so nah am Platz: halten
    platz_vor=70.0,            # ... und im Fahren auf einen Punkt so weit vor dem Platz zu (seit 0.34.205)
    # Lage: wen die Kolonne kennt und wie gefaehrlich er ist.
    gedaechtnis=9.0,           # so lange bleibt ein gesehener Gegner in der Lage (s)
    fern_ab=650.0,             # weiter weg: ein Schuetze auf Distanz (Scharfschuetze)
    nah_weite=1000.0,          # so weit von der Kolonne zaehlt ein Gegner zur Lage
    gewicht=dict(fuss=1.0, fahrzeug=3.0, mech=4.0, luft=2.5),
    # Formen und wann.
    igel_seiten=3,             # aus so vielen Richtungen: einigeln
    igel_druck=1.6,            # ... oder so viel mehr Gegner(-gewicht) als eigene Leute in der Naehe
    igel_raus=6.0,             # so lange ohne Grund dafuer, dann geht es weiter (s)
    form_halten=3.0,           # so lange haelt eine Form mindestens (ausser im Notfall)
    # Vorbei statt warten (seit 0.34.197): ist vorn nur noch ein schwacher Feind
    # (Gewicht bis halt_schwach, also ein Mann zu Fuss; zwei halten sie weiter
    # an) und trifft er seit halt_ruhe s keinen, faehrt die Kolonne nach
    # halt_hoechstens s HALT unter Schirm an ihm vorbei.
    halt_hoechstens=6.0, halt_ruhe=3.0, halt_schwach=1.5,
    # Seit 0.34.212: auch an einem staerkeren Feind vorbei, wenn er so lange
    # keinen trifft (gemeldet: Tross stand ohne Grund, bis ein Heli darueberflog).
    halt_lang=12.0,
    igel_ring=(170.0, 270.0),  # Fahrzeuge, Leute: so weit um die Ziele im Igel
    igel_ziele=62.0,           # ... und die Ziele selbst so weit um die Mitte (im Dreieck)
    dehnung_feuer=1.7,         # unter Artillerie oder aus der Luft: so weit auseinander
    feuer_merken=8.0,          # so lange gilt ein Einschlag ohne Schuetzen als Artillerie (s)
    minen_merken=25.0,         # so lange faehrt sie nach einer Sprengfalle vorsichtig (s)
    schirm=170.0,              # so weit ruecken die Begleiter zur bedrohten Seite
    schirm_ziel=50.0,          # ... und die Zielwagen davon weg (mit ihrer ganzen Reihe)
    schirm_reihe=40.0,         # ... der Begleiter neben dem Ziel nur so weit: er bleibt dicht daneben
    # Gegenstoss, Jagd und Verfolgung: wer geht, wie weit, wie lange.
    gegenstoss_weite=520.0,    # Gegner so nah an der Kolonne: die Reserve greift an
    gegenstoss_staerke=1.6,    # ... wenn sie nicht staerker als so viel mal die Reserve sind
    leine=700.0,               # weiter weg von ihrem Platz geht kein Trupp (Hauptziel im Kopf)
    leine_zeit=40.0,           # so lange hoechstens ein Gegenstoss oder eine Jagd (s)
    jagd_treffer=2,            # so oft trifft ein Schuetze auf Distanz, dann wird er gejagt
    jagd_merken=15.0,          # ... innerhalb so vieler Sekunden
    # Sperre: liegt etwas auf der Strasse vor der Spitze?
    sperre_vor=520.0,          # so weit voraus wird geprueft (px)
    sperre_umweg=2.6,          # ein Umweg darf hoechstens so viel mal laenger sein
    raeumen_zeit=9.0,          # so lange brauchen die Pioniere, um eine Sperre zu sprengen (s)
    raeumen_weite=150.0,       # so weit um die Sperre wird geraeumt (px)
    # Durchbruch: so wenig von der Kolonne uebrig - Vollgas zum Depot.
    durchbruch_unter=0.4,
    ziel_angeschlagen=0.5,     # ein Zielwagen unter so viel Leben: in die Mitte, schneller
    fuehrer_pause=6.0,         # faellt der Kolonnenfuehrer: so lange keine neue Lage (s)
    ersatz_weite=520.0,        # so weit holt die Kolonne einen Ersatzfahrer
    # Ein gekaperter Zielwagen: steht ein Soldat der Kolonne so nah daran (px
    # ueber den Wagenrand) und faehrt er langsamer als `entern_tempo`, zieht er
    # den Fahrer nach `entern_dauer` Sekunden heraus (wie E halten).
    entern_weite=40.0,
    entern_tempo=30.0,
    entern_dauer=2.0,
    verfolgung_weite=1100.0,   # weiter weg von der Kolonne: sie gibt ihn auf und zieht mit den anderen Zielen weiter
    # Stau-Waechter: ein Wagen weit hinter seinem Platz, der `stau_zeit` s
    # nicht vom Fleck kommt (an einem Baum, hinter einem stehenden Mech),
    # sucht `stau_frei` s lang den Weg selbst ueber das Wegenetz.
    stau_zeit=5.0,
    stau_frei=6.0,
    igel_wenden=2500.0,        # so viel Weg zaehlt das Wenden, wenn der Igel hinter einem Ziel steht
    igel_strasse=320.0,        # weiter hinten (Route) als der Igel: auf der Strasse aufschliessen
    igel_strasse_quer=300.0,   # ... wenn er hoechstens so weit neben der Strasse steht
    tauschen_ab=60.0,          # so weit (px auf der Route) ist ein Wagen am Vordermann vorbei: sie tauschen die Plaetze
)

# Absprung in der Hoellenkapsel (seit 0.34.182, absprung.py): wie in Helldivers 2
# faellt man aus der Hoehe, lenkt die Kapsel und trifft, was darunter steht.
ABSPRUNG = dict(
    # Seit 0.34.183 (gemeldet: "faellt gefuehlt mit 0.1x speed"): vorher stieg
    # sie in 3,2 s nur 70 Bildpixel herab. Jetzt kommt sie von oben ueber den
    # Bildrand und wird immer schneller (Hoehe = hub * (1 - u ** kurve), u der
    # vergangene Anteil der Fallzeit) - am Ende rund 400 Bildpixel je Sekunde.
    dauer=2.4,                 # so lange faellt die Kapsel (s)
    hub=320.0,                 # so hoch (Bildpixel) beginnt sie ueber ihrer Stelle am Boden
    # So hoch beginnt sie fuer alle anderen (seit 0.34.207): ueber jedem
    # Bildrand. Wer selbst faellt, behaelt `hub` - seine Kamera springt zur
    # Kapsel und zoomt hinaus, so steht sie anfangs knapp ueber seinem Bild.
    hub_fremd=KAPSEL_START_BILD,
    kurve=3.0,                 # wie stark sie beschleunigt (2 = wie im freien Fall)
    lenk_tempo=230.0,          # so schnell wandert die Stelle beim Lenken (px/s)
    lenk_weite=440.0,          # so weit hoechstens von der Abwurfstelle (px)
    lenk_aus=0.3,              # die letzten Sekunden geht kein Lenken mehr
    rand=40.0,                 # so weit bleibt sie vom Kartenrand
    platz_radius=14.0,         # so viel Platz braucht sie zum Einschlagen (px)
    suche_weit=260.0,          # so weit wird um eine besetzte Stelle eine freie gesucht
    # Seit 0.34.183 kleiner (gewuenscht: "sodass genau eine Person reinpasst").
    laenge=26,                 # so gross ist die Kapsel eines Menschen (kapsel.kodieren)
    treffer_weite=26.0,        # wer so nah an der Einschlagstelle steht, wird getroffen
    quetschen=400.0,           # Schaden fuer Figuren und Zombies darunter (sicher toedlich)
    fahrzeug=160.0,            # ... fuer einen Wagen darunter
    mast=220.0,                # ... fuer einen Funkmast darunter
    steckt=0.6,                # so lange steckt man nach dem Einschlag noch in der Kapsel (s)
    schutz=1.5,                # so lange ist man danach geschuetzt (s)
    kamera_sprung=300.0,       # weiter weg: die Kamera springt zur Kapsel, statt nachzuziehen
    # Am Boden ist sie ein Hindernis (seit 0.34.183, gemeldet: "keine Hitbox,
    # Schuesse gehen durch"): Kugeln bleiben an ihr haengen (Metall), solange
    # man darin steckt. So weit reicht sie (Halbmesser, px).
    huelle=13.0,
    # So hoch steht die Kapsel (Bildpixel Seitenwand, seit 0.34.183 - gewuenscht
    # "3D-Rendering, achte auf eine gute Hoehe"; 30 war "viel zu hoch"): etwas
    # niedriger als eine Mauer (24), kaum hoeher als breit.
    hoehe=18,
    # Aussehen (art_kapsel.hoellenkapsel): immer gleich gross (vorher schrumpfte
    # sie zum Boden hin - gemeldet "wtf?"), so schnell dreht sie sich im Fall.
    drall=40.0,
    # Im Fall alle `fall_stufe` Grad ein eigenes Bild (seit 0.34.222, gewuenscht
    # "Hellpods-Lag reparieren"). Jedes kostet 2 bis 7 ms; seit 0.34.223 baut
    # ein Faden alle beim Start des Spiels, darum sind es wieder 6 Grad - mit 18
    # drehte sich die Kapsel in sichtbaren Spruengen.
    fall_stufe=6.0,
    # Waehrend des eigenen Falls zoomt das Bild so weit hinaus (man sieht, wohin
    # man lenken kann) und zum Einschlag wieder zurueck.
    zoom=1.5,
    spur_takt=0.035, spur_laenge=40,   # Rauchspur: so oft ein Ort, so viele hoechstens
)

# Die Truppenkapsel (seit 0.34.186, truppenkapsel.py, art_truppenkapsel.py):
# ersetzt die Fallschirmjaeger. Gewuenscht "wie die Landekapseln aus 40k ...
# 6 Tueren, sechseckige Form": sie faellt schnell und stabil, schlaegt ein, und
# nach `auf_nach` Sekunden sprengen Bolzen ihre sechs Luken ab, die als Rampen
# auf den Boden fallen. Sechs Sitze, aber nur `anzahl` = 4 Bots - einer weniger
# als vorher am Schirm ("sie werden durch die reduzierte Anzahl halt etwas
# schwaecher"). Alle Masse in Welt-Pixeln.
TRUPPENKAPSEL = dict(
    anzahl=6,                  # so viele Bots steigen aus: einer je Rampe (seit 0.34.201, vorher 4)
    radius=27.0,               # Eckradius der sechseckigen Grundplatte
    sockel=3.0,                # so hoch ist die Grundplatte (der Boden innen)
    hoehe=44.0,                # so hoch reichen die Luken (der Kopfring)
    kopf=9.0,                  # Eckradius oben, wo die Luken anliegen
    flosse=68.0,               # so hoch ragen die Flossen an den Ecken
    luke_dicke=2.2,
    # Seit 0.34.207 hoeher (KAPSEL_START_BILD): gut 1,8 s Fall statt 1,3 s.
    fall=dict(hoehe=1400.0, tempo=300.0, beschl=500.0),
    perspektive=1.6,           # so viel groesser erscheint sie ganz oben (wie ABSPRUNG)
    # So weit ueber ihrem Ziel steht sie im Bild ganz oben - seit 0.34.207
    # ueber jedem Bildrand (vorher 70: man sah sie mitten im Bild erscheinen).
    bild_hoch=KAPSEL_START_BILD,
    vorlauf=1.8,               # so lange steht die Markierung, bevor sie faellt (s)
    fuss=30.0,                 # so viel Platz braucht der Rumpf (px, Radius)
    bahn_frei=8.0,             # ... und jede Rampe so breit frei
    treffer_weite=30.0,        # wer so nah am Einschlag steht, wird getroffen
    quetschen=400.0, fahrzeug=220.0, mast=260.0,           # Schaden darunter (andere Seite)
    auf_nach=0.7,              # so lange steht sie geschlossen (s) ...
    bolzen=0.08,               # ... die Bolzen knallen, dann fallen die Luken
    tuer_fall=0.42,            # so lange fallen sie (s)
    federn=0.16, feder_grad=7.0,                          # und federn einmal nach
    sitz=15.0,                 # dort stehen die Bots auf (px vor der Mitte, Richtung ihrer Luke)
    raus_versatz=0.15,         # einer nach dem anderen (s)
    raus_hoechstens=1.6,       # so lange laufen sie hoechstens die Rampe hinunter (s), geschuetzt
    raus_ueber=6.0,            # draussen sind sie so weit hinter dem Rampenende (px)
    schutz=0.8,                # so lange sind sie danach noch geschuetzt (s)
    liegen=60.0,               # so lange liegt die offene Kapsel da (s), dann verblasst sie
    nicht_basis=900.0,         # nie naeher an der eigenen Basis (im Nachschub)
    faktor=2.5,                # hoechstens so viele Bots aus Kapseln je Seite: Faktor mal Kaempfer je Seite
)

# Das Funkgeraet der Fahrzeuge (seit 0.34.95, gewuenscht): sitzt ein Bot
# am Steuer, funkt der Wagen sichtbar - Wellen ueber der Antenne, bis er
# aussteigt. `antenne` ist (vorn, quer) als Anteil von Laenge und Breite.
FAHRZEUG_FUNK = dict(takt=1.1, wellen=3, radius=(4.0, 15.0), antenne=(-0.75, -0.7),
                     farbe=(150, 232, 214))

# SCHLACHT (seit 0.34.95). Jede Seite hat von Anfang an `je_seite`
# Kaempfer; wo Menschen fehlen, stehen sofort Bots. Die Basis einer Seite
# ist ihr Rand der Karte: links ROT, rechts BLAU (`basis_x` der Breite vom
# Rand). Dort steigt man ein, und dort stehen die Fahrzeuge der Seite -
# die Fahrzeuge aus der Karte bleiben weg, sie stuenden ungleich verteilt.
# Bots ohne Gegner im Blick stossen erst zur Mitte vor, dann zur Basis
# der anderen (`vorstoss_ziel`), statt die ganze Karte abzusuchen.
SCHLACHT = dict(
    je_seite=24,
    # Seit 0.34.132 (gewuenscht: "von sehr wenig zu unglaublich viel", je
    # Karte): alle Stufen; welche eine Karte anbietet, sagt ihr Kopf
    # (`je_seite_bis:`, `je_seite:`) oder ihre Groesse (seite_je_kacheln).
    groessen=(1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 30, 36, 42, 50, 60, 75, 100, 125, 150),
    seite_je_kacheln=380,      # ohne Angabe: je so viele begehbare Kacheln ein Kaempfer je Seite
    seite_viel=42,             # ab so vielen je Seite steht VIEL! im Menue (gemessen: bis ~40 je Seite haelt ein
                               # gewoehnlicher Rechner die 120 Schritte je Sekunde, 100 je Seite braucht ~2,5 mal so lang)
    # Seit 0.34.96 die offene Karte (gewuenscht: Fahrzeuge sollen nutzbar sein).
    # Seit 0.34.131 FLUSSTAL: die erste Karte mit Front (Eroberungspunkte).
    karte="flusstal",
    abschuesse=150,            # Vorgabe, wenn nach Abschuessen gespielt wird
    basis_x=0.08,              # Anteil der Kartenbreite vom Rand
    basis_proben=160,          # so viele freie Punkte werden je Basis geprueft
    # Seit 0.34.117: zwei Trosswagen und ein Flakwagen (der kommt mit einem Bot am
    # Steuer, siehe K.FLAK konvoi_*). Seit 0.34.129 je Eintrag die Stufe, ab der
    # er an der Basis steht (FREISCHALTEN, siehe `freischalten`): erst die
    # leichten, dann Flak und der zweite Trosswagen, zuletzt der Panzer. Ist
    # FREISCHALTEN aus, steht alles von Anfang an da (wie vorher).
    fahrzeuge=(("buggy", 2, 0), ("krad", 1, 0), ("panzerwagen", 1, 0), ("trosswagen", 1, 0),
               ("trosswagen", 1, 1), ("flakwagen", 1, 1), ("panzer", 1, 2)),
    fahrzeug_umkreis=420.0,    # so weit um die Basis stehen die Wagen
    spawn_umkreis=340.0,       # so weit um die Basis steigt man ein
    fahrer_je_seite=4,         # so viele Bots jeder Seite duerfen fahren
    panzerjaeger_je_seite=2,   # hoechstens so viele Bots jeder Seite tragen Panzerabwehr
    mitte_nah=260.0,           # so nah an der Mitte gilt sie als erreicht
    streuung=180.0,            # Ziele des Vorstosses so weit gestreut
    ziele_je=4,                # so viele feste Punkte je Ziel (Wegfelder teilen)
    # Seit 0.34.96. Lage ohne Funk: wer einen Gegner sieht, meldet es seiner
    # Seite (alle `melde_takt` s); Bots ohne Ziel ziehen zum naechsten
    # frischen Kampf in `lage_weite`, der nicht aelter als `lage_alt` ist.
    melde_takt=1.0,
    lage_raster=256.0,         # Meldungen auf dieses Raster (Wegfelder teilen)
    lage_alt=10.0,
    lage_weite=1100.0,         # seit 0.34.133 kleiner (vorher 1600: fast jeder kam zu jedem Kampf)
    kampf_zulauf=3,            # so viele Bots gehen hoechstens zugleich zu einem gemeldeten Kampf
    fahrer_weite=4000.0,       # so weit faehrt ein Fahrer ohne Auftrag zu einem gemeldeten Kampf (seit 0.34.201)
    fahrer_neu=6.0,            # so oft fragt ein Fahrer ohne Auftrag neu, wohin (s, seit 0.34.201)
    fahrzeug_zuletzt=20.0,     # so lange nach dem Aussteigen gehoert ein Wagen noch der Seite seines Fahrers (Punkte)
    zulauf_halten=25.0,        # so lange gilt die Zusage eines Bots fuer einen Kampf (s)
    stosstrupp=0.25,           # dieser Anteil zieht ohne Umweg ueber die Mitte zur Basis der anderen
    # Front: mehr als `front_ab` Bots einer Seite teilen sich auf `spuren`
    # Abschnitte quer zur Karte, `spur_abstand` px auseinander.
    front_ab=4,                # seit 0.34.133 immer in Abschnitten (vorher erst ab 20)
    spur_tiefe=520.0,          # so weit liegt die Mitte eines Abschnitts vor oder hinter der Kartenmitte
    spuren=5,
    spur_abstand=620.0,
    # Aufsitzen: Bots gehen zu einem Panzerwagen in dieser Weite, der
    # Fahrer setzt so weit vor Gegnern oder einem gemeldeten Kampf ab und
    # faehrt danach mit hoechstens diesem Gas weiter.
    # Dropzonen und Abwuerfe (seit 0.34.96, schlacht.py). hoehe: so hoch
    # beginnt ein Abwurf, sinken: px/s, vorlauf: so lange vorher zaehlt die
    # Zone sichtbar herunter, start: Vorlauf zum Rundenstart, vorlauf_kauf:
    # nach einem Kauf. bild_hub: so viel der Hoehe sieht man als Versatz
    # nach oben. sperre_basis: so weit um die feindliche Basis nichts kaufen.
    # Seit 0.34.100 beginnt ein Abwurf deutlich hoeher (gewuenscht: "die
    # Fahrzeuge sollen was weiter oben spawnen und dann wie bisher
    # absinken") - er kommt von oben ins Bild, statt darin aufzutauchen.
    # Landung (seit 0.34.100): ausweichen_ab - unter dieser Hoehe treibt er zu
    # einer freien Stelle, wenn unter ihm ein Fahrzeug, ein anderer Abwurf
    # oder Fels liegt (mit treiben px/s, gesucht bis suche_weit px weit).
    # Wer bei der Landung darunter steht, wird beiseite gestossen (stoss) und
    # nimmt quetschen Schaden; warnen_ab: ab da blinkt der Schatten rot.
    abwurf=dict(hoehe=460.0, sinken=60.0, vorlauf=8.0, start=3.0, vorlauf_kauf=6.0,
                bild_hub=0.55, schirm=(64, 26), schirm_kiste=(30, 14), schirm_ueber=30, kisten=3,
                sperre_basis=1800.0, ausweichen_ab=300.0, treiben=70.0, suche_weit=420.0,
                stoss=520.0, quetschen=15.0, warnen_ab=160.0),
    # Seit 0.34.138 wie eine Evakuierungszone (XCOM 2, gewuenscht): ein Feld so
    # gross wie das Fahrzeug plus `rand` px (Kisten: `kiste` px), an den Ecken
    # blaue Fackeln; je Fackel `rauch` Wolken, die `steigen` px aufsteigen,
    # bis `rauch_gross` px wachsen und mit `wind` verwehen.
    # Seit 0.34.138: die Basiswagen stehen zum Rundenstart sofort da, und freie
    # Bot-Fahrer (darf_fahren) bis `basis_fahrer_weite` px sitzen gleich darin.
    basis_sofort=True, basis_fahrer_weite=900.0,
    fahrer_anteil=0.45,        # seit 0.34.138: so viel der Seite darf fahren (hoechstens so viele, wie die Basen Wagen haben)
    drop_frei_vorn=6,          # seit 0.34.138: so viele 8-px-Schritte muss ein Basiswagen zur Front frei losfahren koennen
    dropzone=dict(radius=40, radius_kiste=22, grund=46, grund_puls=60,
                  rand=10, kiste=40,
                  # Seit 0.34.140 Leuchtfackeln am Boden mit dichtem Rauch (schlacht._leuchtfackel):
                  # Wolken je Fackel, wie schnell sie nachkommen, wie hoch sie steigen und wie
                  # gross sie werden, wie sehr der Wind sie wegtraegt, wie dicht sie am Anfang sind.
                  rauch=22, rauch_tempo=0.26, steigen=64.0, rauch_gross=30, wind=0.65, rauch_deck=245.0,
                  rauch_freund=(120, 170, 255), rauch_feind=(240, 88, 72), rauch_alt=(150, 150, 160),
                  licht_freund=(110, 180, 255), licht_feind=(255, 96, 70),
                  zeichen=dict(buggy="B", flakwagen="A", flakpanzer="A", tragschrauber="H", kampfheli="G", werfer="W", funkwagen="F", spulenwagen="S", krad="K", jagdpanzer="J", schreiter="X", brecher="X", glutstampfer="X", bollwerk="X", panzer="P", panzerwagen="L", munition="M",
                               medkit="+")),
    # Punkte (nur Menschen). Ein zerstoertes Fahrzeug bringt seit 0.34.129 die
    # Haelfte seines Kaufpreises (`fahrzeug_anteil`, mindestens `fahrzeug_min`),
    # was man nicht kaufen kann (Trosswagen) `fahrzeug` - vorher pauschal 5:
    # ein Krad brachte mehr, als es kostete.
    # Seit 0.34.134 gebucht schon beim Umwerfen (am Boden), egal ob er danach
    # wiederbelebt wird; seit 0.34.135 wieder 1 Punkt (gewuenscht).
    # Seit 0.34.138 (gewuenscht: "neue Arten, Punkte zu gewinnen ... man soll
    # nie Sachen aufgeben muessen, weil sie keine Punkte bringen, aber sich
    # eine Zeit lang bewusst auf etwas fokussieren koennen"):
    #   aufhelfen 3 statt 5,
    #   erobern     jeder Mensch im Kreis, wenn ein Punkt an seine Seite faellt,
    #   serie       ein Abschuss innerhalb `serie_zeit` s nach dem vorigen: so viel
    #               mehr (der dritte, vierte ... in Folge; bis `serie_hoechstens`),
    #   jagd        ein Fahrzeug innerhalb `jagd_zeit` s nach dem vorigen: so viel mehr,
    #   sold        alle `sold_takt` s jeder Mensch, `sold_halten` mehr, wenn die
    #               eigene Seite mehr Eroberungspunkte haelt als die andere.
    punkte=dict(abschuss=1, fahrzeug=3, fahrzeug_anteil=0.5, fahrzeug_min=2, aufhelfen=3,
                erobern=3, serie=1, serie_zeit=20.0, serie_ab=2, serie_hoechstens=3,
                jagd=2, jagd_zeit=90.0, sold=1, sold_halten=1, sold_takt=60.0),
    # Was man kaufen kann: (Kennung, Kosten, Name). Seit 0.34.129 billiger
    # (gewuenscht: "es kaufen ja nur Spieler, und es gibt nicht so viele").
    belohnungen=(
        ("munition", 2, "MUNITIONSABWURF"),
        ("medkit", 2, "SANITÄTSABWURF"),
        ("buggy", 3, "DROPZONE: BUGGY"),
        ("krad", 2, "DROPZONE: KRAD"),
        ("aufklaerung", 4, "AUFKLÄRUNGSDROHNE"),
        ("napalm", 7, "NAPALM-ANGRIFF"),
        # Seit 0.34.220 (schlaege.py): heilt die eigene Seite im Kreis.
        ("heilfeld", 4, "HEILFELD"),
        # Seit 0.34.220: der teuerste Eintrag. Toetet alles im Kreis, jede Seite.
        ("atomschlag", 30, "ATOMSCHLAG"),
        # Die Truppenkapsel (seit 0.34.186) ersetzt die Fallschirmjaeger: vier
        # Bots statt fuenf, dafuer schnell und mit Einschlag.
        ("truppenkapsel", 6, "TRUPPENKAPSEL"),
        ("panzerwagen", 6, "DROPZONE: PANZERWAGEN"),
        ("panzer", 9, "DROPZONE: PANZER"),
        ("jagdpanzer", 8, "DROPZONE: JAGDPANZER"),
        ("schreiter", 8, "DROPZONE: SCHREITER"),
        # Seit 0.34.170 zum Testen im Spiel (gewuenscht: "mach die Mechs mal
        # fuer mich zum Testen ins Main Game rein").
        ("brecher", 9, "DROPZONE: BRECHER"),
        ("glutstampfer", 8, "DROPZONE: GLUTSTAMPFER"),
        ("bollwerk", 8, "DROPZONE: BOLLWERK"),
        ("spulenwagen", 8, "DROPZONE: SPULENWAGEN"),
        ("funkwagen", 6, "DROPZONE: FUNKWAGEN"),
        ("werfer", 10, "DROPZONE: WERFER"),
        ("tragschrauber", 9, "DROPZONE: TRAGSCHRAUBER"),
        # Seit 0.34.207 24 statt 16 (gewuenscht: "Macht den Heli mal deutlich
        # teurer, der ist nämlich wirklich sehr, sehr stark").
        ("kampfheli", 24, "DROPZONE: KAMPFHELI"),      # seit 0.34.187
        ("flakwagen", 5, "DROPZONE: FLAKWAGEN"),
        ("flakpanzer", 11, "DROPZONE: FLAKPANZER"),     # seit 0.34.203: schwer gepanzert, teuer
        # Schwere Waffen am Fallschirm (seit 0.34.154, gewuenscht: "ueber das
        # Stratagem-Menue callen, fuer Punkte als Airdrop"). Wer sie traegt,
        # laesst sie beim Tod fallen - jeder Mensch kann sie dann aufheben.
        # Seit 0.34.155 billiger (gewuenscht: "die sind ja schwaecher als
        # Fahrzeuge, die aehnlich viel kosten") und mit dem Spulengewehr.
        ("waffe_minigun", 3, "WAFFE: MINIGUN"),
        ("waffe_flammenwerfer", 2, "WAFFE: FLAMMENWERFER"),
        ("waffe_raketenbuendel", 3, "WAFFE: RAKETENBÜNDEL"),
        ("waffe_panzerbuechse", 3, "WAFFE: PANZERBÜCHSE"),
        ("waffe_spule", 3, "WAFFE: SPULENGEWEHR"),
        # Nur in STELLUNG (seit 0.34.173): bauen in der Festung.
        ("bau_sandsack", 2, "BAUEN: SANDSACKWALL"),
        ("bau_ausbessern", 3, "BAUEN: MAUER AUSBESSERN"),
        ("bau_mg", 4, "BAUEN: MG-NEST"),
    ),
    # Die Nachschubtafel in Gruppen (seit 0.34.172, gewuenscht: "das Schlacht-
    # Anforderungsmenue ein bisschen umdesignen, neu gliedern"): zwei Spalten,
    # je Gruppe eine Ueberschrift. (Ueberschrift, Spalte, Eintraege). Was hier
    # fehlt, steht unten in der rechten Spalte unter SONST.
    nachschub_gruppen=(
        ("UNTERSTÜTZUNG", 0, ("munition", "medkit", "heilfeld", "aufklaerung", "truppenkapsel", "napalm",
                              "atomschlag")),
        ("WAFFEN", 0, ("waffe_flammenwerfer", "waffe_panzerbuechse", "waffe_minigun",
                       "waffe_raketenbuendel", "waffe_spule")),
        ("SCHWER", 0, ("panzer", "jagdpanzer", "werfer")),
        # Der Kampfheli (seit 0.34.187) steht rechts beim Tragschrauber: links
        # haette die Spalte eine Zeile zu viel fuer Hilfe und ADMIN-Zeile. Aus
        # demselben Grund steht der Flakpanzer (seit 0.34.203) rechts beim Flakwagen.
        ("FAHRZEUGE", 1, ("krad", "buggy", "panzerwagen", "flakwagen", "flakpanzer", "funkwagen",
                          "spulenwagen", "tragschrauber", "kampfheli")),
        ("MECHS", 1, ("schreiter", "brecher", "glutstampfer", "bollwerk")),
        # Nur in STELLUNG zu sehen (SchlachtTeil._tafel bauen=True).
        ("BAUEN", 1, ("bau_sandsack", "bau_ausbessern", "bau_mg")),
    ),
    # Kurze Namen fuer die Tafel (der volle steht unten, wenn man waehlt).
    nachschub_kurz=dict(munition="MUNITION", medkit="SANITÄT", aufklaerung="DROHNE",
                        truppenkapsel="TRUPPENKAPSEL", napalm="NAPALM", bau_sandsack="SANDSACKWALL",
                        heilfeld="HEILFELD", atomschlag="ATOMSCHLAG",
                        bau_ausbessern="AUSBESSERN", bau_mg="MG-NEST",
                        # Seit 0.34.188 kurz: daneben stehen fuenf Kaestchen (Besatzung).
                        panzerwagen="PZ-WAGEN"),
    # FREISCHALTEN (seit 0.34.129, Regel der Runde): was man kaufen kann, kommt
    # in Stufen - nicht nach festen Minuten, sondern nach dem Spielverlauf,
    # damit es bei 5 wie bei 30 Minuten passt. Der Verlauf ist der Anteil der
    # abgelaufenen Rundenzeit (bei einer Runde nach Abschuessen der groessere
    # von: Abschuesse der fuehrenden Seite am Ziel, Laufzeit an `bezug`).
    # `stufen`: Anteil, ab dem Stufe 1, 2, 3 gilt; `hoechstens`: spaetestens
    # nach so vielen Sekunden (lange Runden warten sonst zu lange). AUS: alles sofort.
    stufe=dict(munition=0, medkit=0, krad=0, buggy=0, aufklaerung=0, bau_sandsack=0, bau_ausbessern=0, bau_mg=0,
               panzerwagen=1, flakwagen=1, funkwagen=1, truppenkapsel=1, napalm=1,
               panzer=2, jagdpanzer=2, flakpanzer=2, schreiter=2, spulenwagen=2, tragschrauber=2,
               brecher=2, glutstampfer=2, bollwerk=2,
               werfer=3, kampfheli=3, heilfeld=1, atomschlag=3,
               waffe_flammenwerfer=0, waffe_panzerbuechse=0, waffe_minigun=1, waffe_raketenbuendel=1,
               waffe_spule=1),
    freischalten=dict(
        schnell=dict(stufen=(0.05, 0.12, 0.22), hoechstens=(60, 150, 270)),
        normal=dict(stufen=(0.10, 0.22, 0.35), hoechstens=(120, 270, 450)),
        langsam=dict(stufen=(0.15, 0.32, 0.50), hoechstens=(180, 420, 660)),
        bezug=900.0,              # Runde nach Abschuessen: so lange gilt als ganze Runde (s)
    ),
    # So viele gekaufte je Seite gleichzeitig (lebend oder noch im Anflug) -
    # seit 0.34.130 nur mit der Regel HÖCHSTENS JE SEITE (Vorgabe aus).
    hoechstens_je_seite=dict(panzerwagen=3, flakwagen=2, flakpanzer=1, funkwagen=1, jagdpanzer=2, schreiter=2,
                             brecher=2, glutstampfer=2, bollwerk=2,
                             spulenwagen=1, panzer=2, tragschrauber=1, kampfheli=1, werfer=1),
    # Nur in der eigenen Haelfte abzuwerfen: wirkt auf Entfernung, gehoert nach hinten.
    nur_eigene_haelfte=("funkwagen", "werfer", "tragschrauber", "kampfheli"),
    belohnung_hilfe=dict(bau_sandsack="DREI SANDSÄCKE, NUR NAHE DER FESTUNG", bau_ausbessern="BAUT ZERSTÖRTES IM KREIS WIEDER AUF", bau_mg="FEUERT VON SELBST AUF ALLES VON BLAU", flakpanzer="FLAK-VIERLING MIT SCHWERER PANZERUNG", flakwagen="FLAK GEGEN FLIEGER, EIN BOT SCHIESST", tragschrauber="FLIEGT, SIEHT ALLES, ZWEI BOMBEN", kampfheli="KANONE, RAKETEN UND LENKRAKETEN", werfer="SALVEN AUF GESEHENE ZIELE, ZERBRECHLICH", funkwagen="PEILT UND STÖRT, WENN ER AUFGEBAUT IST", spulenwagen="BLITZ UND EMP, WENN ER AUFGEBAUT IST", krad="SEHR SCHNELL, ABER OHNE SCHUTZ", jagdpanzer="SCHIESST WEIT, NUR VON VORN GEPANZERT", schreiter="MECH: MG UND RAKETEN, DREHT DEN RUMPF",
                         brecher="MECH: ZWEI MASCHINENKANONEN",
                         glutstampfer="MECH: FLAMMENWERFER UND PANZERKANONE",
                         bollwerk="MECH: FLAK-ZWILLING UND SCHILD",
                         heilfeld="HEILT EINE WEILE DEIN TEAM IM KREIS",
                         atomschlag="TRIFFT ALLE IM KREIS, AUCH DEIN TEAM",
                         munition="DREI KISTEN AM FALLSCHIRM", medkit="DREI MEDKITS AM FALLSCHIRM",
                         buggy="SCHNELL UND WENDIG, PLATZ FÜR MITFAHRER", aufklaerung="ZEIGT GEGNER IM UMKREIS EINE WEILE AN",
                         panzerwagen="GEPANZERT, MIT GESCHÜTZTURM", panzer="SCHWERE PANZERUNG UND GROSSE KANONE",
                         truppenkapsel="SECHS BOTS. ERSCHLÄGT, WAS DRUNTER STEHT",
                         napalm="ERST ANFANG, DANN RICHTUNG ANKLICKEN",
                         waffe_minigun="KAPSEL. STIRBST DU, BLEIBT SIE LIEGEN",
                         waffe_flammenwerfer="KAPSEL. STIRBST DU, BLEIBT ER LIEGEN",
                         waffe_raketenbuendel="KAPSEL. STIRBST DU, BLEIBT ES LIEGEN",
                         waffe_panzerbuechse="KAPSEL. STIRBST DU, BLEIBT SIE LIEGEN",
                         waffe_spule="KAPSEL. STIRBST DU, BLEIBT ES LIEGEN"),
    # Gerufene Waffen (seit 0.34.154): mit wie viel Vorrat sie kommen (Anteil
    # vom vollen Vorrat der Waffe; das Magazin ist immer voll) und ob eine
    # Munitionskiste sie nachfuellt.
    # Seit 0.34.155 fuellen Kisten sie doch nach (gewuenscht).
    waffen_abwurf=dict(vorrat=1.0, kiste_fuellt=True),
    # Die Abwurfkapsel der gerufenen Waffen (seit 0.34.155, kapsel.py):
    # so lange stehen die Fackeln, aus dieser Hoehe faellt sie mit diesem
    # Anfangstempo und dieser Beschleunigung, so lange
    # steckt sie zu im Boden, so lange liegen Ring und Klappen. `groesse`:
    # Laenge der Kapsel je Waffe (Pixel), `fuss`: wen sie beim Einschlag
    # beiseitestoesst.
    # Seit 0.34.207 aus 2000 statt 520 (mal abwurf.bild_hub 0,55 = 1100 Bild-
    # pixel, KAPSEL_START_BILD) und sanfter beschleunigt: gut 1,6 s statt 0,5 s.
    kapsel=dict(vorlauf=1.5, hoehe=2000.0, tempo=380.0, beschl=1000.0, auf_nach=0.6,
                liegen=9.0, fuss=16.0, groesse_vorgabe=28,
                groesse=dict(minigun=30, raketenbuendel=30, panzerbuechse=34,
                             flammenwerfer=28, spule=28, munition=32, medkit=32),
                # Seit 0.34.164 kommen auch diese in der Kapsel; beim Aufsprengen
                # liegen `abwurf` "kisten" Kisten so weit von der Mitte (Pixel).
                kisten=("munition", "medkit"), kisten_abstand=7.0),
    # Napalm-Angriff (seit 0.34.101): ein Flugzeug, das man nicht sieht, nur
    # hoert, wirft entlang einer Bahn Napalm. Die Bahn ist immer gleich lang
    # (laenge_anteil der Kartenhoehe) - der zweite Klick gibt nur die
    # Richtung. Die Bomben fallen unregelmaessig: Abstand abstand (Faktor
    # zufaellig in streu), mit luecke_chance eine Luecke von luecke px,
    # seitlich bis seitlich px daneben. Jede hinterlaesst ein Feuer mit
    # radius px, das dauer s brennt. So brennt nie die ganze Bahn, und man
    # kommt mit etwas Geschick hindurch. vorlauf: so lange nach dem Kauf, bis
    # das Flugzeug den Start erreicht; tempo: px/s; fall: so lange faellt
    # eine Bombe.
    # Seit 0.34.130: das Napalm brennt deutlich laenger (vorher 16-24 s) und
    # anders als gewoehnliches Feuer (FEUER napalm_*); man hoert den Bomber
    # nur in seiner Naehe - alle `brumm_takt` s ein Stueck Triebwerk dort, wo
    # er ist (von `hoeren_ab` bis `hoeren_bis` der Bahn), und die Bomben fallen
    # sichtbar (`fall` s aus `bombe_hoehe` px, mit `bombe_schwung` seines Tempos).
    napalm=dict(laenge_anteil=0.5, tempo=950.0, vorlauf=2.5, fall=1.1, abstand=105.0,
                streu=(0.6, 1.7), luecke_chance=0.28, luecke=(110.0, 210.0), seitlich=46.0,
                radius=(40.0, 72.0), dauer=(30.0, 42.0), wenigstens_luecken=3,
                hoeren_ab=-0.7, hoeren_bis=1.7, brumm_takt=0.45, brumm_laut=1.4,
                bombe_hoehe=170.0, bombe_schwung=0.3),
    # Die Aufklaerungsdrohne (seit 0.34.100 ein grosser Starrfluegler, hoch
    # oben). markiert: so lange bleiben Pings ueber Gegnern und Fahrzeugen
    # (vorher 15 s). flug_hub: so hoch fliegt sie im Bild ueber ihrem
    # Schatten, parallaxe: so viel schneller als der Boden zieht sie vorbei.
    aufklaerung=dict(radius=650.0, markiert=20.0, dauer=7.0, anflug=1400.0,
                     flug_hub=96.0, parallaxe=0.45, spannweite=96),
    # Die Nachschubkarte (seit 0.34.100): Nebel ueberall, ausser so weit um die
    # eigenen Leute und im Kreis einer eigenen Drohne.
    karte_sicht=650.0,
    karte_nebel=(10, 8, 6, 170),
    # Fallschirmjaeger (seit 0.34.100; seit 0.34.186 nicht mehr im Nachschub -
    # die Truppenkapsel ersetzt sie): anzahl Bots der eigenen Seite, in einer
    # Keilformation (abstand px) innerhalb breite px um den Punkt, nie naeher
    # als nicht_basis an der eigenen Basis. Sie beginnen hoehe hoch und sinken
    # mit sinken px/s; in der Luft tun sie nichts, sehen aber schon.
    fallschirmjaeger_schirm=(30, 13),
    fallschirmjaeger=dict(anzahl=5, abstand=46.0, breite=140.0, nicht_basis=900.0,
                          hoehe=420.0, sinken=70.0, versatz=0.8, waffen=("sturm", "mp", "unterhebel",
                                                                          "sturm", "autoschrot")),
    # Hoechstens so viele lebende Fallschirmjaeger je Seite (seit 0.34.154,
    # gewuenscht: "2 bis 3 mal so viele wie das komplette Team"): dieser Faktor
    # mal Kaempfer je Seite (SCHLACHT-Groesse, Menschen und Bots). Bei 6 je Seite
    # sind es 15 - drei Abwuerfe -, bei 16 je Seite 40.
    fallschirmjaeger_faktor=2.5,
    aufsitzen_weite=260.0,
    krad_aufsitzen_weite=360.0,   # in den Beiwagen eines Krads (seit 0.34.143)
    absetzen_vor=650.0,
    nach_absetzen_tempo=70.0,   # px/s
    # Bots hinten auf einem Wagen, den ein Mensch faehrt oder niemand (seit
    # 0.34.188, gewuenscht: "dass die Bots auch irgendwann an einer sinnvollen
    # Stelle aussteigen"): sie steigen ab, wenn der Wagen `mitfahrer_stand` s
    # steht, nachdem er gefahren ist (der Fahrer haelt zum Absetzen), wenn ein
    # Gegner naeher als `absetzen_vor` ist und der Wagen langsamer als
    # `mitfahrer_langsam` px/s, wenn `mitfahrer_warten` s niemand ans Steuer
    # kommt - und spaetestens nach `mitfahrer_hoechstens` s beim naechsten
    # Halt, auch bei einem Bot-Fahrer.
    mitfahrer_stand=2.5,
    mitfahrer_langsam=60.0,
    mitfahrer_warten=30.0,
    mitfahrer_hoechstens=120.0,
    mitfahrer_fleck=40.0,        # px: weniger weit bewegt heisst "steht"
    mitfahrer_bot_stand=8.0,     # ein Bot-Fahrer parkt nach der Fahrt so lange: absteigen
    mitfahrer_steckt=1,          # ... oder steckt so oft (ab 0) an derselben Stelle fest (seit 0.34.195)
    # Besatzung zum Fahrzeug (seit 0.34.188, gewuenscht: "Kaestchen zum
    # Ankreuzen neben jedem Fahrzeug, wo man mit jedem Kaestchen einen Bot
    # hinzufuegt"): je Platz (Fahrer + werte "plaetze") ein Kaestchen, jeder
    # Bot kostet `preis` Punkte mehr. Es sind zusaetzliche Bots wie die
    # Fallschirmjaeger (`verstaerkung`); je Seite hoechstens `faktor` mal
    # Kaempfer je Seite davon (mindestens `mindestens`). Ein Luftfahrzeug mit
    # Pilot kommt ohne Schirm: es sinkt aus `luft_hoehe` mit `luft_sinken` px/s
    # auf seine Flughoehe und landet nicht.
    besatzung=dict(preis=1, faktor=2.0, mindestens=5, luft_hoehe=460.0, luft_sinken=120.0),
)

# Auf Luftziele zielen (seit 0.34.135): liegt der Zeiger so viel ausserhalb
# ihres Radius noch auf dem Bild, rastet er trotzdem ein.
LUFT_ZIELEN = dict(
    volltreffer=6.0,          # so nah am Wagen (px) zaehlt ein Einschlag als Volltreffer (seit 0.34.138)
    fang_extra=12.0,
    treffer_extra=14.0,       # ... und eine Kugel trifft es so viel ausserhalb noch (Streuung)
    # Eine erfasste Rakete steigt im Bild zum Heli hoch und ist nach diesem
    # Anteil des Wegs oben (seit 0.34.193): ab da zeigt das Bild den
    # Abstand, nach dem sie trifft oder vorbeigeht.
    rakete_oben=0.6,
    # Kanone und Raketen des Kampfhelis auf ein Luftziel (seit 0.34.196): so
    # viel ihres Schadens am Boden. Voll war ein Heli-Duell nach 3 s vorbei -
    # zu kurz, um es zu sehen oder auszuweichen.
    heli_waffen=0.45,
    # Bis zu diesem Abstand vom Heli am Boden zielt ein Bot auf sein Bild
    # (bots.luft_punkt, wie seit 0.34.196). Gegen das wilde Drehen unter dem
    # Heli (gemeldet 0.34.201) half das Weiterruecken nicht messbar - das tun
    # der gleitende Zielfehler und `nah_mindest`; ein Punkt weit daneben
    # bleibt, wo er ist.
    bot_bild_weite=90.0,
    # Steht der Heli fast ueber dem Schuetzen, liegt der Punkt am Boden unter
    # ihm dicht vor seinen Fuessen - jede kleine Bewegung drehte die Figur
    # einmal um sich selbst (gemeldet 0.34.201). Naeher als `nah_mindest` px
    # wird er in Richtung des Bilds hinausgeschoben.
    nah_mindest=44.0)

# Fliegende Helis stossen aneinander (seit 0.34.196, gemeldet: "zwei Helis
# fliegen einfach uebereinander, das ist sloppy"). Jeder ist ein Kreis von
# `anteil` mal seinem luft_radius (die Rotorscheibe); wer ueberlappt, wird
# auseinandergeschoben, der leichtere weiter (`masse` je Art). Wer schneller
# als `schaden_ab` px/s aufeinander zufliegt, nimmt je px/s darueber
# `schaden_je` Schaden, und beide verlieren `bremse` ihres Tempos.
LUFT_STOSS = dict(anteil=0.85, masse=dict(kampfheli=3.0, tragschrauber=1.0),
                  schaden_ab=90.0, schaden_je=0.35, bremse=0.5, pause=0.4,
                  # Ein Bot am Steuer weicht aus (seit 0.34.203, bots._luft_ausweichen):
                  # kaeme er einem anderen Heli in `ausweichen_zeit` s naeher als
                  # `ausweichen_rand` px Rand zu Rand, lenkt er so stark zur Seite
                  # (1 = 45 Grad). Gerechnet wird nur, wer hoechstens `ausweichen`
                  # px plus die Wege in dieser Zeit weg ist; wer schwebt, mit
                  # `ausweichen_absicht` px/s.
                  ausweichen=120.0, ausweichen_zeit=2.5, ausweichen_rand=60.0, ausweichen_lenk=1.5,
                  ausweichen_absicht=40.0)

# Ein Fahrzeug von einem Bot der eigenen Seite uebernehmen (seit 0.34.134):
# E am Wagen wirft ihn hinaus (nicht beim Flakwagen); steigt man aus, steigt er
# wieder ein, wenn er so nah ist.
# Seit 0.34.138: E so lange `halten` (s), um einen Bot vom Steuer zu holen;
# auf einen Panzerwagen sitzt auf, wer bis `aufsitzen_rand` px am Blech steht
# (vorher zaehlte der Abstand zur Mitte, am Heck war man zu weit weg).
FAHRZEUG_UEBERNEHMEN = dict(zurueck_weite=900.0, halten=0.6, aufsitzen_rand=18.0,
                            # So lange nach dem letzten gehaltenen E bremst ein
                            # Bot am Steuer und wartet (seit 0.34.157).
                            warten=0.3,
                            bremse=1100.0,      # px/s je Sekunde, so scharf haelt er dann an
                            # Reichweite fuer E an einem Bot-Wagen (seit 0.34.158):
                            # einsteigen + rand + Tempo * nachlauf. Ein fahrender Wagen
                            # war, bis das E beim Gastgeber ankam, schon weiter
                            # (Netz, verzoegertes Bild beim Gast) - E tat nichts.
                            rand=16.0, nachlauf=0.3,
                            # Seit 0.34.181 (gemeldet: "Leiste beim Fahrzeug
                            # uebernehmen wird nicht angezeigt oder es geht gar
                            # nicht"): ein Druck auf E, der ins Leere ging, gilt
                            # so lange (s) weiter, solange E gehalten ist - kommt
                            # der Wagen in Reichweite, beginnt das Halten dort.
                            druck_puffer=1.5,
                            # So weit darf man waehrend des Haltens von der
                            # Reichweite abkommen (der Wagen rollt beim Bremsen).
                            halten_rand=60.0,
                            # Der Balken des Gasts laeuft bis hierhin, bis der
                            # Gastgeber das Halten bestaetigt ("ue"); kommt
                            # nach `bestaetigen` Sekunden nichts, verschwindet er.
                            gast_vorlauf=0.85, bestaetigen=0.9)

# Die Front in SCHLACHT (seit 0.34.131, dustfront/front.py). Gilt auf Karten,
# die ihre Basen, Eroberungspunkte und Wege im Kopf nennen (FLUSSTAL,
# KANALSTADT). Gewuenscht: Hotzonen, die "wenn eingenommen, keine Punkte
# bringen", sondern Einstiegspunkte werden; nach dem Tod eine Karte mit
# allen Einstiegen zur Wahl; Bots in kleinen Gruppen auf verschiedenen
# Wegen, in Formationen, verteilt auf die Einstiege - eine Front.
FRONT = dict(
    radius=210.0,              # Eroberungskreis eines Punktes (px)
    zeit=14.0,                 # so lange braucht einer allein von neutral bis ganz (s)
    mehr=0.4,                  # jeder weitere der Mehrheit macht es so viel schneller ...
    hoechstens=2.6,            # ... bis hoechstens so viel mal
    zurueck=0.06,              # niemand da: zurueck zum Stand des Besitzers (Anteil je s)
    einstieg_umkreis=150.0,    # so weit um einen Punkt steigt man ein (px)
    basis_umkreis=210.0,       # ... um eine Basis
    umkaempft=520.0,           # ein Gegner so nah am Punkt: dort steigt keiner ein (px)
    wieder_nach=7.0,           # Wiedereinstieg in SCHLACHT mit Front (s): Zeit zum Waehlen
    takt=1.5,                  # so oft plant die Front einer Seite neu (s)
    knoten_zusammen=96.0,      # Wegpunkte so nah beieinander sind ein Knoten (px)
    punkt_anschluss=420.0,     # so weit sucht ein Punkt den naechsten Wegknoten (px)
    # Gruppengroessen und wie oft: auch einmal einer allein oder zu zweit.
    gruppen=((1, 0.15), (2, 0.32), (3, 0.3), (4, 0.23)),
    sammeln=3.0,               # so lange wartet eine neue Gruppe am Einstieg auf ihre Leute (s)
    wegpunkt_nah=70.0,         # so nah am Wegpunkt: weiter zum naechsten (px)
    warten_ab=150.0,           # faellt einer weiter zurueck, geht der Anfuehrer langsamer (px)
    warten_tempo=0.55,
    form_abstand=46.0,         # Abstand in der Formation (px)
    spur_abstand=40.0,         # in der Reihe auf der Spur des Anfuehrers (px)
    halten_ring=(0.3, 0.85),   # am Punkt: so weit vom Mittelpunkt (Anteil des Radius)
    halten_neu=(14.0, 26.0),   # so lange haelt eine Gruppe einen sicheren Punkt, dann weiter (s)
    kampf_weite=520.0,         # ein gemeldeter Kampf so nah am Anfuehrer zieht die Gruppe an
    kampf_pause=14.0,          # ... danach so lange kein neuer Umweg (s)
    gewicht_angriff=1.0,       # Gewichte der Ziele: Punkt an der Front angreifen,
    gewicht_bedroht=1.7,       # eigenen Punkt verteidigen, der bedroht ist,
    gewicht_halten=0.3,        # eigenen Punkt an der Front halten,
    gewicht_basis=0.9,         # Basis der anderen (wenn alle Punkte uns gehoeren)
    bedroht=640.0,             # Gegner so nah: ein eigener Punkt gilt als bedroht (px)
    front_faktor=1.6,          # bis so viel weiter als der naechste gilt ein Punkt als Front
    weg_teilen=0.9,            # Aufschlag je Gruppe, die eine Kante zum selben Ziel nimmt
    einstieg_last=0.6,         # Aufschlag je Bot, der von dort schon zu diesem Ziel ging
    einstieg_weit=2.6,         # weiter als so viel mal der naechste: dorthin kein Bot
    anflug=(70.0, 150.0),      # der letzte Wegpunkt liegt so weit vor dem Punkt (px)
    fahrer=4,                  # so viele Bots je Seite fahren, wenn die Karte nichts sagt
    # Seit 0.34.133 (gewuenscht: "nicht alle Bots zum selben Fight, sondern
    # unabhaengige Ziele und Vorstoesse an verschiedenen Stellen"):
    kampf_gruppen=1,           # so viele Gruppen biegen hoechstens zugleich zu einem gemeldeten Kampf ab
    kampf_weg=520.0,           # ... und nur, wenn er so nah an ihrem eigenen Weg liegt (px)
    verdacht_weite=330.0,      # weiter weg gehoerte Schuesse lassen eine Gruppe nur hinschauen, nicht hingehen
    ziel_anteil=0.36,          # mehr als dieser Anteil der Bots einer Seite geht nie zum selben Ziel
    gewicht_vorstoss=0.32,     # Punkte hinter der Front: kleine Stosstrupps (1-2) gehen dorthin
    vorstoss_ab=8,             # ... wenn die Seite wenigstens so viele Bots hat
)


def basis_wagen(bis_stufe: int = 99) -> list:
    """Die Basis-Fahrzeuge der SCHLACHT bis zu dieser Stufe als (Art, Anzahl),
    je Art zusammengezaehlt (seit 0.34.129 haben die Eintraege eine Stufe)."""
    zusammen: dict = {}
    for eintrag in SCHLACHT["fahrzeuge"]:
        art, anzahl = eintrag[0], eintrag[1]
        stufe = eintrag[2] if len(eintrag) > 2 else 0
        if stufe <= bis_stufe:
            zusammen[art] = zusammen.get(art, 0) + anzahl
    return list(zusammen.items())


# Die Standardrunde (seit 0.32): womit eine frische Lobby plant, und was
# der Knopf STANDARDRUNDE auf der Rundentafel einstellt. Gedacht fuer die,
# die zum ersten Mal dabei sind - zwei Mannschaften, damit niemand allein
# gegen alle steht, zehn Minuten auf der richtigen Karte, und jeder hat
# alles, damit man nicht vorher ein Loadout bauen muss. Was hier fehlt,
# bekommt die Vorgabe aus regeln.py.
STANDARDRUNDE = dict(modus="team", karte="staubtal", ende_art="zeit",
                     ende_wert=600, loadouts="alles")

# Zwei Mannschaften. Mehr waeren eine Zeile hier und sonst nichts - die
# Zuteilung, die Faerbung und die Punktetafel rechnen alle ueber die Laenge
# dieser Listen.
# Mannschaften und ihre Farben.
#
# Eine Mannschaft ist nicht eine Farbe, sondern eine **Kombination** aus
# dreien - und die Figur selbst traegt sie, nicht nur ihr Name. Das ist der
# Unterschied, auf den es im Gefecht ankommt: Namen werden ausgeblendet,
# sobald jemand im Rauch steht oder zu weit weg ist, und auf einer anderen
# Ebene sieht man von einer Gestalt nur noch ihren Umriss. Wer dann erst
# ueberlegen muss, ob der da drueben zu ihm gehoert, hat schon verloren.
#
#   rumpf    die grosse Flaeche. Sie entscheidet auf Entfernung.
#   kante    Schatten und Umriss. Sie haelt die Figur vom Boden getrennt.
#   akzent   der helle Punkt am Kopf. Er sagt, wohin sie schaut.
#   hud      dieselbe Farbe fuer Schrift und Balken, kraeftiger
#   hud_dunkel  dieselbe fuer die fremde Mannschaft, gedaempft
#
# Die beiden Kombinationen sind bewusst gegensaetzlich gewaehlt: warm
# gegen kalt. Auf dem staubbraunen Boden trennen sich Orange und Tuerkis
# noch dann, wenn beide klein und halb verdeckt sind.
TEAMS = dict(
    namen=("ROT", "BLAU"),
    # Seit 0.34.147 klares Orange und klares Blau (vorher Orangerot und Tuerkis).
    farben=(C_TEAM_ORANGE, C_TEAM_BLAU),
    dunkel=(C_TEAM_ORANGE_DK, C_TEAM_BLAU_DK),
    # Wer welches Logo traegt (seit 0.34.259, alle in logos.py); "frei" sind
    # alle ohne Mannschaft: KOOP, jeder gegen jeden.
    logos=("widder", "falke"),
    logo_frei="skorpion",
    kombi=(
        dict(name="ROT",
             rumpf=(190, 98, 44), kante=(76, 34, 14), akzent=(255, 176, 76),
             hud=C_TEAM_ORANGE, hud_dunkel=C_TEAM_ORANGE_DK),
        dict(name="BLAU",
             rumpf=(64, 106, 172), kante=(20, 36, 76), akzent=(122, 186, 255),
             hud=C_TEAM_BLAU, hud_dunkel=C_TEAM_BLAU_DK),
    ),
)

# Der Kreis in der Kartenmitte, nach dem Vorbild der Hot Zone.
#
# Wer drin steht, laedt fuer sein Team. Stehen beide Mannschaften drin,
# zaehlt nur die Mehrheit - bei Gleichstand passiert nichts, und genau das
# macht den Kreis zum Ort, an dem man sich trifft, statt ihn abwechselnd
# leerzuraeumen.
ZONE = dict(
    ebene=0,                  # auf welcher Ebene der Kreis liegt
    radius=96.0,              # in Welt-Pixeln
    bis=100.0,                # so weit muss ein Team laden
    je_sekunde=7.0,           # Fortschritt je Sekunde bei Mehrheit
    je_kopf=2.5,              # Aufschlag je Kopf Mehrheit
    hoechstens=18.0,          # mehr laedt niemand je Sekunde
    verfall=1.2,              # so schnell sinkt der Stand, wenn keiner haelt
    # Seit 0.27 stellt der Gastgeber ein, wie lange man den Kreis halten
    # muss - in Sekunden, allein und ohne Gegenwehr gerechnet, weil das
    # die Zahl ist, die man sich vorstellen kann. Die Rate oben wird
    # daraus hochgerechnet, der Verfall im selben Verhaeltnis: sonst
    # waere bei drei Minuten Haltezeit ein kurzer Ausfall mehr wert als
    # eine Minute im Kreis. Die Vorgabe entspricht dem alten Wert (100
    # bei 7 je Sekunde, gut 14 Sekunden).
    haltezeit=15,
    haltezeiten=(10, 15, 20, 30, 45, 60, 90, 120, 180),
    verfall_an=True,          # sinkt der Stand, wenn keiner haelt?
    ring=3,                   # Dicke des Rings in Pixeln
    fuellung=34,              # Deckkraft der Flaeche
    puls=0.9,                 # Sekunden fuer einen Pulsschlag des Rings
    # Hat eine Karte mehrere Kreise, zieht der Kampf nach dieser Zeit
    # zum naechsten weiter. Drei Kreise **zugleich** waeren auf einer
    # sehr grossen Karte keine grosse Karte, sondern drei kleine: die
    # Mannschaften teilen sich auf und treffen sich nie. Einer, der
    # weiterzieht, haelt sie beisammen - man muss den Weg gehen.
    wechsel=75.0,
    # Seit 0.34.8: wo der Kreis liegt und wohin er als naechstes zieht.
    # Ist er nicht im Bild (oder auf einer anderen Ebene), zeigt ein
    # grosser Pfeil in seiner Farbe am Bildrand auf ihn. Im Kreis liegt
    # ein ">" auf dem Boden, das zum naechsten Kreis zeigt.
    randpfeil=15.0,           # halbe Laenge des Pfeils am Rand, Bildpixel
    randpfeil_abstand=22,     # so weit bleibt seine Mitte vom Bildrand weg
    weiter_groesse=0.40,      # das ">" im Kreis, Anteil am Radius
    weiter_dicke=9.0,         # seine Strichstaerke, Welt-Pixel
    weiter_deckkraft=150,
)

# Der Buggy (seit 0.34.9, dustfront/fahrzeug.py). Steht, wo die Karte ein
# F hat - auf STAUBTAL an der Tankstelle, in Westdorf und auf der Ranch.
# Seit 0.34.18 zerstoerbar (siehe unten); wer drin sitzt, bekommt von jedem Schaden nur einen Teil
# ab und wird nicht weggestossen. Gelenkt wird wie ein Auto: W/S Gas und
# Bremse (rueckwaerts), A/D lenken, Shift ist die Handbremse (seit
# 0.34.16). Geschossen wird am Steuer nicht.
#
# Seit 0.34.16 faehrt er mit Reifen, die seitlich nur so viel halten,
# wie sie koennen (Einspurmodell, siehe Buggy._physik): wird es mehr,
# rutscht er. Alle Kraefte hier je Masse, also Pixel je Sekunde im
# Quadrat. Abgestimmt in einer Simulation gegen diese Ziele: voll
# eingelenkt bei Hoechstfahrt bricht das Heck langsam aus und faengt sich
# (kein Dreher), die Handbremse dreht ihn um gut 150 Grad, ohne dass er
# stehen bleibt, und in mittelschnellen Kurven haelt er.
FAHRZEUG = dict(
    marke="F",                # Buchstabe in der Karte, wo einer steht
    # Seit 0.34.143 brummt jeder Wagen, solange einer faehrt (vorher nur
    # Panzer und Panzerwagen; gemeldet: "ganz viele Sachen haben noch keine
    # Sounds"). Welcher Ton, und wie oft er wiederholt wird (s).
    motor_klang="buggy_motor",
    motor_takt=0.3,
    hoechst=250.0,            # bis hierher zieht der Motor (wirklich: ~220, Luft)
    rueckwaerts=145.0,         # seit 0.34.135 schneller (95)
    motor=420.0,              # Antrieb hinten, im Stand; nimmt mit dem Tempo ab
    bremse=520.0,             # wenn man gegen die Fahrtrichtung drueckt
    rollen=55.0,              # so schnell wird er ohne Gas langsamer
    luft=0.0011,              # Luftwiderstand, waechst mit dem Tempo im Quadrat
    lenk_max=32.0,            # Grad Radeinschlag im Stand
    lenk_abfall=0.5,          # bei Hoechstfahrt nur noch die Haelfte davon
    lenk_tempo=290.0,         # so schnell drehen die Raeder ein (Grad je Sekunde)
    achse_vorn=12.0,          # Abstand der Achsen von der Mitte (Pixel)
    achse_hinten=12.0,
    traegheit=230.0,          # wie traege er sich um sich selbst dreht
    griff_vorn=420.0,         # so viel Seitenkraft halten die Vorderraeder
    griff_hinten=300.0,       # die hinteren weniger: das Heck kommt zuerst
    steif=3600.0,             # Seitenkraft je Radiant Schraeglauf, bis zur Grenze
    schlupf_spitze=9.0,       # Grad Schraeglauf, ab dem ein Reifen rutscht
    gleiten=0.75,             # so viel Griff bleibt beim Rutschen
    handbremse_griff=0.45,    # so viel Seitengriff haben die blockierten Hinterraeder
    handbremse_bremse=110.0,
    antrieb_kreis=1.0,        # wie sehr Gas den Seitengriff hinten kostet
    durchdrehen=1.0,          # mehr Antrieb als Griff x das: die Raeder drehen durch
    gegenlenken=0.5,          # so viel des Driftwinkels lenkt er selbst gegen
    # Ohne Lenktaste: mehr Gegenlenken und weniger Heckschub - losgelassen
    # heisst "geradeaus", sonst haelt das Gas ihn ewig im Drift (siehe 0.34.16).
    gegenlenken_los=1.2,
    antrieb_kreis_los=0.25,
    drift_grenze=29.0,        # ab diesem Driftwinkel (Grad) faengt ihn die Stuetze
    drift_grenze_hb=69.0,     # mit Handbremse erst hier
    drift_stuetze=30000.0,    # wie kraeftig sie zurueckdreht
    rueck_roll_grenze=60.0,   # rollt er so nah an gerade nach hinten (Grad), stuetzt sie nicht (0.34.140)
    v_min=55.0,               # unter diesem Tempo rechnet der Schraeglauf ruhiger
    spur_ab=0.25,             # ab so viel Rutschen bleiben Reifenspuren (0 bis 1)
    spur_abstand=2.5,         # Pixel zwischen zwei Spurpunkten
    kreis=13.0,               # Radius der beiden Kreise, mit denen er anstoesst
    achse=14.0,               # Abstand der Kreise von seiner Mitte
    einsteigen=46.0,          # so nah muss man dran sein
    schaden_anteil=0.7,       # so viel von jedem Schaden kommt beim Fahrer an
    # Seit 0.34.77 kommt im Fahrzeug gar nichts an (gemeldet: "Personen in
    # Fahrzeugen sollen keinen Schaden nehmen") - weder Treffer am Wagen noch
    # an der Figur selbst. Die Anteile (schaden_anteil, fahrer_anteil)
    # gelten nur, wenn das hier False ist. Geht der Wagen hoch, ist man
    # draussen: das zaehlt nicht (fahrer_schaden).
    fahrer_geschuetzt=True,
    aufprall=0.25,            # so viel Tempo bleibt nach einem Aufprall (rueckwaerts)
    aufprall_hart=140.0,      # ab diesem Tempo rumst es (Ton, Ruckeln)
    staub_ab=80.0,            # ab diesem Tempo wirbelt er Staub auf
    staub_takt=0.05,
    staub_farbe=(206, 184, 142),  # heller als der Schrittstaub: er soll hinter dem Wagen stehen
    staub_groesse=3,
    hinweis_zeit=3.0,         # so lange steht "[E] AUSSTEIGEN" nach dem Einsteigen
    # Mit einem Stick (Touch, seit 0.34.22) faehrt er dorthin, wohin der
    # Stick zeigt, statt W/A/S/D nachzuahmen (fahrzeug.Buggy.stick_steuern).
    stick_tot=0.2,            # so wenig gedrueckt tut noch nichts
    stick_voll_lenken=40.0,   # Grad Abweichung, ab der voll eingeschlagen wird
    stick_wenden=110.0,       # Grad: weiter weg wird nur halb Gas gegeben, er wendet
    stick_zurueck=150.0,      # Grad: fast entgegen heisst bremsen, im Stand rueckwaerts
    stick_bremsen_ab=50.0,    # bis zu diesem Tempo faehrt er dann rueckwaerts
    # Seit 0.34.18 geht er kaputt (gemeldet: "autos sollen kaputt gehen
    # koennen und dann respawnen random auf der map"). Seit 0.34.65 mit
    # Panzerung (PANZERUNG): ein Sturmgewehr braucht rund 24 Treffer, eine
    # Granate fuenf, eine Rakete zwei.
    leben=380.0,
    explosion_radius=70.0,    # wenn er hochgeht
    explosion_schaden=70.0,   # in der Mitte, nach aussen weniger
    fahrer_schaden=55.0,      # was der Fahrer abbekommt (vor den 70 %)
    wrack_zeit=9.0,           # so lange brennt das Wrack, dann ist er weg
    neu_nach=12.0,            # und so viel spaeter steht irgendwo ein neuer
    neu_abstand=320.0,        # so weit von jedem Spieler weg (Weltpixel)
    rauch_takt=0.12,          # Qualm aus dem Wrack
    balken_breite=26,         # Lebensbalken ueber einem beschaedigten Wagen
)

# ── Panzer und Panzerwagen (seit 0.34.59) ──────────────────────────
#
# Entwurf aus dem Paket `rustfront_fahrzeuge` (README_IMMEDIATELY.md),
# Grafik und Verhalten vom Besitzer abgenommen. Bilder in
# dustfront/art_fahrzeuge.py, Fahren in dustfront/fahrzeug.py. Gemeldet
# als Entscheidung: "einer steuert ein Fahrzeug" - der Fahrer faehrt mit
# W A S D und zielt mit der Maus (Turm bzw. MG-Ring folgen ihr).
#
# Masse in Spielpixeln, ausser wo "Entwurf" steht (mal `groesse`).
FAHRZEUG_BILD = dict(
    # Wanne und Aufbau gegenueber dem ersten Entwurf. Der Besitzer hat
    # 1,0, 1,2 und 1,4 gesehen und 1,4 genommen: dann haben die Insassen
    # Spielergroesse. Kuppel, MG-Ring und Insasse wachsen NICHT mit.
    groesse=1.4,
    flaeche=128,              # Bildmass von Wanne und Turm
    ring_flaeche=64,          # Bildmass des MG-Rings
    kette_teilung=2.6,        # Entwurfspixel je Kettenglied
    phasen=12,                # Stufen je Kettenglied (im Video so)
    # So viele gedrehte Wannen, Tuerme und Mechbeine merkt er sich (je etwa
    # 25 KB). Seit 0.34.207 768 statt 96: an der Kolonne in UEBERFALL
    # brauchen die fahrenden Ketten und laufenden Beine rund 150 verschiedene
    # je Sekunde - bei 96 flog jedes heraus, bevor es wieder dran war, und
    # wurde je Bild neu gedreht.
    gedreht_speicher=768,
    # Und so viele gedrehte Wannen mit beiden Ketten in derselben Phase (je
    # etwa 40 KB, seit 0.34.247): 12 je Winkel und Art, daraus wird jede
    # Verbindung von links und rechts ohne neues Drehen zusammengesetzt.
    phasen_speicher=1536,
    # Hoechstens so viele laufende Wannen und Beine werden je Bild der Welt
    # neu gedreht (je etwa 0,4 ms); die uebrigen zeigen fuer ein Bild die
    # letzte Fassung im selben Winkel (seit 0.34.207, core.SPARSAM).
    neu_je_bild=2,
)

PANZER = dict(
    marke="P",                # Buchstabe in der Karte
    name="PANZER",
    # Fahren: ein Kettenfahrzeug, kein Einspurmodell. Dreht auf der
    # Stelle, driftet nicht. Zielwerte aus dem abgenommenen Video.
    hoechst=45.0,             # px/s vorwaerts
    rueckwaerts=44.0,          # seit 0.34.135 schneller (26)
    beschleunigung=55.0,
    bremse=120.0,             # gegen die Fahrtrichtung gedrueckt
    rollen=90.0,              # ohne Gas
    drehen=80.0,              # Grad je Sekunde auf der Stelle
    drehen_fahrt=0.55,        # bei Hoechstfahrt dreht er nur noch so viel davon
    dreh_beschl=320.0,        # Grad je Sekunde im Quadrat
    aufprall=0.0,             # so viel Tempo bleibt nach einem Aufprall (rueckwaerts)
    aufprall_hart=40.0,       # ab diesem Tempo rumst es
    # Fussabdruck als Rechteck (lokal, +x = vorn), aus dem Paket (RAMMEN)
    vorn=44.0, hinten=-44.0, halb=29.7,
    ketten_abstand=23.8,      # von der Mitte bis zur Kettenmitte (17 Entwurfspixel)
    kette_teilung=3.64,       # Spielpixel je Glied: Weg je Kettenphase
    spur_abstand=3.0,         # Kettenspuren im Sand, Pixel zwischen zwei Abdruecken
    spur_deckkraft=46,
    # Turm: dreht unabhaengig, ca. 50 bis 70 Grad je Sekunde
    turm_vor=2.8,             # Drehpunkt so weit vor der Wannenmitte (2 Entwurfspixel)
    turm_dreh=60.0,
    muendung=51.3,            # Muendung der Kanone vor der Turmmitte (44 Turmpixel)
    bug_mg=(46.9, 7.0),       # Muendung des Bug-MGs, in der Wanne (33,5 / 5)
    ruecklauf=5.0,            # das Rohr faehrt nach dem Schuss so weit zurueck
    ruecklauf_tempo=14.0,     # und kommt so schnell wieder vor (px/s)
    ruck=1.5,                 # die Wanne ruckt so weit zurueck
    ruck_tempo=10.0,
    # Was er aushaelt. Wie viel von welchem Treffer ankommt, steht seit
    # 0.34.65 in PANZERUNG (Kugeln zerkratzen nur den Lack).
    leben=950.0,
    fahrer_anteil=0.2,        # so viel von jedem Treffer kommt beim Kommandanten an
    explosion_radius=96.0,
    explosion_schaden=95.0,
    fahrer_schaden=40.0,
    wrack_zeit=14.0,
    neu_nach=30.0,
    einsteigen=60.0,          # so nah muss man an der Mitte sein
    balken_breite=40,
    motor_takt=0.42,          # so oft brummt der Motor, waehrend er faehrt (s)
    motor_klang="panzer_motor",   # auch fuer den Jagdpanzer (seit 0.34.143; vorher stumm)
    # Mit einem Stick (Touch): wie beim Buggy (fahrzeug.Buggy.stick_steuern).
    stick_tot=0.2,
    stick_voll_lenken=40.0,
    stick_wenden=110.0,
    stick_zurueck=150.0,
    stick_bremsen_ab=20.0,
    # Rammen: Schaden nur ueber die Front und ab der Schwelle, in Leben:
    # (Tempo - schwelle) * je_px. Im Paket in "Treffern" eines Laeufers
    # (4 je Laeufer, 44 Leben) - hier umgerechnet: 1/25 Treffer = 0,44.
    ramm_schwelle=20.0,
    ramm_je_px=0.44,
    ramm_stoss=1.2,
    ramm_extra=40.0,
)

PANZERWAGEN = dict(
    marke="L",
    name="PANZERWAGEN",
    # Gewuenscht "wie ein Striker": zieht zaeh an, wird dann sehr schnell,
    # ist sehr schlecht lenkbar. Faehrt mit dem Einspurmodell des Buggys
    # (Buggy._physik) - nur mit diesem zweiten Satz Werte. Abgestimmt
    # gegen die Zielwerte aus dem Paket:
    #   Beschleunigung a(v) = (motor + motor_wachsen * v) * (1 - (v/hoechst)^3)
    #   -> 26 px/s nach 1,2 s, rund 240 px/s nach 5 s, hoechstens 320
    #   Wenderadius wende_grund + wende_je_tempo * v (Buggy: rund 40)
    hoechst=320.0,
    rueckwaerts=110.0,
    # Kraft rueckwaerts (px/s je s, seit 0.34.157): vorher motor * 0.6 = 17,
    # zum Rangieren viel zu zaeh. Gilt auch fuer die Wagen, die von hier erben.
    # Nur fuer Menschen am Steuer - Bots fahren mit der alten (Buggy._physik).
    rueck_motor=170.0,
    # Seit 0.34.96 deutlich wendiger (gewuenscht): zieht frueher an,
    # wendet auf engerem Kreis, lenkt schneller ein, faehrt flotter zurueck.
    motor=28.0,
    motor_wachsen=0.75,
    bremse=260.0,
    rollen=34.0,
    luft=0.0,
    wende_grund=70.0,
    wende_je_tempo=0.45,
    lenk_max=24.0,            # nur fuer die Stick-Steuerung und als Grenze
    lenk_abfall=0.0,
    lenk_tempo=150.0,
    achse_vorn=25.2,          # Vorderachse 18 Entwurfspixel vor der Mitte
    achse_hinten=19.0,        # zwischen den beiden Hinterachsen
    traegheit=1100.0,
    griff_vorn=560.0,
    griff_hinten=500.0,
    steif=5200.0,
    schlupf_spitze=7.0,
    gleiten=0.8,
    handbremse_griff=0.55,
    handbremse_bremse=120.0,
    antrieb_kreis=0.6,
    durchdrehen=1.0,
    gegenlenken=0.4,
    gegenlenken_los=1.0,
    antrieb_kreis_los=0.25,
    drift_grenze=24.0,
    drift_grenze_hb=50.0,
    drift_stuetze=60000.0,
    v_min=55.0,
    spur_ab=0.3,
    spur_abstand=2.5,
    aufprall=0.2,
    aufprall_hart=120.0,
    staub_ab=70.0,
    staub_takt=0.05,
    staub_farbe=(206, 184, 142),
    staub_groesse=3,
    staub_hinten=34.0,        # Staub hinter den Hinterachsen, nicht aus der Mitte
    staub_quer=19.6,
    unscharf_ab=72.0,         # ab diesem Tempo sind die Reifen verwischt (0,4 Stollen je Bild)
    stick_tot=0.2,
    stick_voll_lenken=40.0,
    stick_wenden=110.0,
    stick_zurueck=150.0,
    stick_bremsen_ab=50.0,
    # Fussabdruck aus dem Paket (RAMMEN), +x = vorn
    vorn=47.6, hinten=-43.4, halb=24.5,
    reifen_abstand=19.6,      # Reifenmitte von der Mitte (14 Entwurfspixel)
    reifen_teilung=3.01,      # Spielpixel je Stollen
    # Der MG-Ring: Mitte (-12,5 Entwurfspixel), dreht mit ca. 120 Grad je s
    ring=(-17.5, 0.0),
    ring_dreh=120.0,
    ring_muendung=29.0,
    ring_ruecklauf=1.5,
    ring_ruecklauf_tempo=20.0,
    leben=620.0,              # wie viel ankommt: PANZERUNG
    fahrer_anteil=0.45,       # der Schuetze steht im Ring, Kopf und Schultern frei
    explosion_radius=84.0,
    explosion_schaden=85.0,
    fahrer_schaden=50.0,
    wrack_zeit=12.0,
    neu_nach=24.0,
    einsteigen=56.0,
    # Truppentransporter (seit 0.34.95): faehrt jemand, steigen bis zu so
    # viele Spieler hinten auf (E). Bots nicht.
    plaetze=4,
    balken_breite=36,
    motor_takt=0.36,
    motor_klang="panzerwagen_motor",   # auch fuer den Flakwagen (seit 0.34.143)
    ramm_schwelle=40.0,
    ramm_je_px=0.37,          # 1/30 Treffer eines Laeufers
    ramm_stoss=1.35,
    ramm_extra=30.0,
)

# ── Krad und Jagdpanzer (seit 0.34.107) ────────────────────────────
#
# Zwei der Fahrzeuge aus dem Konzept "Fahrzeuge fuer grosse Karten" (die
# Seite mit den Entscheidungen des Besitzers). Beide fuer die SCHLACHT.

# Das Krad: ein Motorrad mit Beiwagen, eine Abwandlung des Buggys (gleiches
# Einspurmodell, eigene Werte). Das schnellste Fahrzeug, aber ohne
# Panzerung: wer drinsitzt, bekommt jeden Treffer ganz ab. Der Fahrer hat
# keine Waffe (gewuenscht); der Beifahrer schiesst mit seiner eigenen.
KRAD = dict(
    FAHRZEUG,
    marke="K",
    name="KRAD",
    motor_klang="krad_motor",
    motor_takt=0.24,
    hoechst=290.0,
    rueckwaerts=125.0,         # seit 0.34.135 schneller (80)
    motor=520.0,
    bremse=560.0,
    traegheit=150.0,          # leichter: dreht sich schneller um sich selbst
    kreis=9.0,                # kleiner als der Buggy (13)
    achse=10.0,
    einsteigen=40.0,
    leben=180.0,
    # Im Gegensatz zu allen anderen Fahrzeugen kein Schutz der Insassen -
    # seit 0.34.143 ein kleines bisschen (gewuenscht: "etwas weniger Schaden
    # als normal"): 85 Prozent statt des vollen Treffers.
    fahrer_geschuetzt=False,
    schaden_anteil=0.85,
    fahrer_anteil=0.85,
    plaetze=1,                # der Beifahrer im Beiwagen
    beifahrer_streuung=2.0,   # so viel mal mehr Streuung seiner Waffe, wenn das Krad rollt
    # Der Beifahrer im Beiwagen (seit 0.34.121) dreht sich nur so weit: von
    # leicht links vorn bis schraeg nach hinten rechts (Grad zur Fahrtrichtung,
    # + = rechts). Ueber den Fahrer hinweg nach links schiesst er nicht.
    beifahrer_bogen=(-35.0, 150.0),
    beifahrer_sitz=(-3.9, 11.2),   # Mitte der Sitzmulde (Pixel, +x vorn, +y rechts)
    beifahrer_tempo=150.0,    # ... ab diesem Tempo (px/s) voll
    explosion_radius=48.0,
    explosion_schaden=40.0,
    fahrer_schaden=40.0,
    wrack_zeit=7.0,
    neu_nach=10.0,
    balken_breite=20,
)

# Der Jagdpanzer: kein Turm, eine starre Kanone im Bug (Schwenk nur wenige
# Grad), dafuer die dickste Front im Spiel und eine Kanone, die weiter reicht
# als die des Panzers. Eine grosse, von vorn gepanzerte Scharfschuetzenwaffe
# gegen Fahrzeuge; gegen Infanterie fast wirkungslos (kein Bug-MG, kleine
# Druckwelle). Rechte Maustaste: Zielfernrohr (wie beim Scharfschuetzen).
JAGDPANZER = dict(
    PANZER,
    marke="J",
    name="JAGDPANZER",
    hoechst=62.0,
    rueckwaerts=48.0,          # seit 0.34.135 schneller (30)
    beschleunigung=60.0,
    leben=800.0,
    vorn=46.0, hinten=-44.0, halb=29.0,
    ketten_abstand=23.1,
    turm_vor=0.0,             # die Kanone schwenkt um die Mitte der Wanne
    muendung=72.8,            # Muendung der Kanone vor der Mitte (Pixel)
    kanone="jagdkanone",      # welche Zeile von FAHRZEUG_WAFFEN
    schwenk=12.0,             # Grad, die die Kanone von der Wanne abweichen darf
    turm_dreh=40.0,           # Grad je Sekunde, mit denen sie schwenkt
    zielfernrohr=True,
    # Das Schussfeld (seit 0.34.207, gemeldet: "man scoped irgendwo hin,
    # schiesst, aber der Jagdpanzer schiesst ganz woanders hin"): der
    # Schwenkbereich als zwei Linien vor der Wanne, das Rohr als Linie, am
    # Zeiger der Zustand. "Ausgerichtet" heisst: das Rohr weicht hoechstens
    # so viele Grad vom Zeiger ab.
    schussfeld=dict(ausgerichtet=1.0, linie=(214, 196, 150), rohr=(255, 230, 170),
                    bereit=(120, 220, 140), richtet=(255, 190, 80), ausserhalb=(235, 80, 60),
                    deckung=130, bogen=150.0),
    # Dicker vorn, duenner hinten als der Panzer (PANZER_SEITEN).
    seiten=dict(vorn=0.5, seite=1.1, hinten=1.6),
    fahrer_anteil=0.15,
    explosion_radius=100.0,
    explosion_schaden=100.0,
    fahrer_schaden=40.0,
    wrack_zeit=14.0,
    neu_nach=40.0,
    einsteigen=60.0,
    balken_breite=42,
)

# Der SCHREITER (seit 0.34.163, gewuenscht: "Mechs, Struktur wie in Helldivers"):
# ein Mech wie die Exosuits aus Helldivers 1 - zwei Beine, ein Rumpf, der wie
# ein Turm zum Zeiger dreht, links ein Zwillings-MG, rechts ein Raketenkasten.
# Faehrt mit der Physik des Panzers (dreht auf der Stelle, rutscht nicht),
# bleibt aber schnell stehen: Beine rollen nicht aus. Die Beine laufen mit dem
# Weg (fahrzeug.Schreiter._ketten); bei jedem Aufsetzen stampft es (Klang,
# Staub, Fussabdruck, Ruckeln) - beim Gast genauso, aus dem gemeldeten Tempo.
SCHREITER = dict(
    PANZER,
    marke="X",
    name="SCHREITER",
    hoechst=62.0,
    rueckwaerts=40.0,
    beschleunigung=130.0,
    bremse=280.0,
    rollen=260.0,             # ohne Gas steht er bald: Beine rollen nicht aus
    drehen=95.0,
    drehen_fahrt=0.7,
    dreh_beschl=600.0,
    # Fussabdruck: so breit wie die Arme, so lang wie die Kabine samt Fuessen.
    vorn=22.0, hinten=-22.0, halb=27.0,
    ketten_abstand=22.2,      # Mitte bis Bein (bein_y * Massstab) - fuers Drehen auf der Stelle
    turm_vor=0.0,             # der Rumpf dreht um die Mitte
    turm_dreh=140.0,          # schneller als jeder Turm
    ruecklauf=1.0,            # MG-Rohre laufen so weit zurueck
    ruecklauf_tempo=10.0,
    ruck=0.0,
    motor_klang=None,         # kein Motor: man hoert die Beine (mech_schritt)
    leben=750.0,              # seit 0.34.166 (650): Mech gegen Mech dauerte fuenf Sekunden
    fahrer_anteil=0.2,
    explosion_radius=80.0,
    explosion_schaden=80.0,
    fahrer_schaden=35.0,
    wrack_zeit=14.0,
    neu_nach=35.0,
    einsteigen=50.0,
    balken_breite=36,
    ramm_schwelle=18.0,       # er zertrampelt, wen er anlaeuft
    # Zeichnen (art_mech.py): Entwurfspixel mal GROESSE mal `bild_faktor`.
    bild_faktor=1.15,
    schritt=12.0,             # halbe Schrittweite in Entwurfspixeln (Fuss vor/zurueck)
    bein_y=13.8,              # Mitte bis Bein quer, Entwurfspixel (unter den Armen)
    phasen=16,                # so viele Bilder je Doppelschritt
    weiten=4,                 # ... und so viele Schrittweiten (0 = Stand)
    rumpf_schatten=60,        # Deckkraft des Rumpfschattens auf den Beinen
    abdruck_deckkraft=64,
    # Gang: Schrittweite 0..1 folgt dem Tempo (mindestens `weite_min`, sobald er
    # sich bewegt), aendert sich hoechstens um `weite_wechsel` je Sekunde; steht
    # er, setzt er den Fuss in der Luft noch ab (`absetzen` Doppelschritte je s).
    weite_min=0.45,
    weite_wechsel=2.5,
    absetzen=1.6,
    # Stampfen: Lautstaerke, Kamera (Anlass "schritt"), Staub.
    stampf_laut=0.75,
    stampf_ruckeln=2.2,
    stampf_staub=8,
    wiegen=1.3,               # so viele Pixel wiegt der Rumpf zum stehenden Bein
    # Waffen: Rohre in Spielpixeln vor und neben der Rumpfmitte. Das MG zielt
    # auf den Zeiger, aber nur so viele Grad neben der Rumpfrichtung; der
    # Raketenkasten ebenso.
    mg_muendung=((28.0, -23.5), (28.0, -20.6)),
    mg_schwenk=10.0,
    raketen_rohre=((12.2, 21.3), (12.2, 24.8), (8.2, 21.3), (8.2, 24.8), (4.2, 21.3), (4.2, 24.8)),
    raketen_schwenk=8.0,
)

# Weitere Mechs (seit 0.34.169, testweise - nur im Testmodus, noch nicht im
# Nachschub). Gewuenscht: "die anderen Mechs aus Helldivers 2 ... die
# Waffensysteme und Konfigurationen ... in exakt demselben Stil, aber mit
# eigenen Akzenten, damit nicht nur die Waffen den Unterschied zeigen".
# Vorbild sind nur die Waffensysteme; Namen, Formen und Farben sind eigene
# (art_mechs.py). Alle laufen wie der SCHREITER (Beine = Wanne, Rumpf =
# Turm), jeder mit eigenem Gang, eigenem Fuss und eigenem Rumpf:
#   BRECHER      zwei Maschinenkanonen (links LMB, rechts RMB), schwer,
#                breitbeinig, Saeulenbeine mit runden Tellerfuessen
#   GLUTSTAMPFER Flammenwerfer (LMB) und Panzerkanone (RMB), schlank,
#                Rueckwaertsknie, zwei Brennstofftanks im Ruecken
#   BOLLWERK     Flak-Zwilling (LMB) und Schild (RMB halten: vor den Rumpf),
#                gedrungen, Kastenfuesse mit Schuerzen, Sensormast
MECH_ARTEN = ("schreiter", "brecher", "glutstampfer", "bollwerk")

BRECHER = dict(
    SCHREITER,
    marke="X",
    name="BRECHER",
    hoechst=52.0,
    rueckwaerts=34.0,
    beschleunigung=110.0,
    drehen=80.0,
    turm_dreh=115.0,
    leben=900.0,
    vorn=24.0, hinten=-24.0, halb=31.0,
    ketten_abstand=26.6,      # bein_y * Massstab
    bild_faktor=1.22,
    schritt=10.0,             # kurze, schwere Schritte
    bein_y=15.6,
    wiegen=0.8,
    stampf_laut=0.95,
    stampf_ruckeln=3.0,
    stampf_staub=11,
    ruecklauf=3.0,            # die Kanonenrohre laufen so weit zurueck
    ruecklauf_tempo=7.0,
    # Rohre (Spielpixel vor/neben der Rumpfmitte): links, rechts.
    kanonen_muendung=((33.0, -27.5), (33.0, 27.5)),
    kanonen_schwenk=7.0,
    farbe=(96, 98, 80), farbe_hell=(128, 130, 108), farbe_dk=(52, 54, 42),
)

GLUTSTAMPFER = dict(
    SCHREITER,
    marke="X",
    name="GLUTSTAMPFER",
    hoechst=70.0,
    rueckwaerts=44.0,
    beschleunigung=150.0,
    drehen=105.0,
    turm_dreh=150.0,
    leben=700.0,
    vorn=22.0, hinten=-24.0, halb=26.0,
    ketten_abstand=19.6,
    bild_faktor=1.12,
    schritt=13.5,             # lange, federnde Schritte
    bein_y=12.5,
    wiegen=1.6,
    stampf_laut=0.6,
    stampf_ruckeln=1.6,
    stampf_staub=6,
    ruecklauf=4.0,
    ruecklauf_tempo=6.0,
    flamme_muendung=(27.0, -21.0),
    kanone_muendung=(38.0, 20.0),
    flamme_schwenk=12.0,
    kanone_schwenk=5.0,
    farbe=(122, 84, 58), farbe_hell=(156, 112, 80), farbe_dk=(64, 42, 30),
)

BOLLWERK = dict(
    SCHREITER,
    marke="X",
    name="BOLLWERK",
    hoechst=46.0,
    rueckwaerts=34.0,
    beschleunigung=100.0,
    drehen=78.0,
    turm_dreh=105.0,
    leben=820.0,
    vorn=24.0, hinten=-22.0, halb=30.0,
    ketten_abstand=21.5,
    bild_faktor=1.18,
    schritt=9.0,
    bein_y=13.0,
    wiegen=0.6,
    stampf_laut=0.85,
    stampf_ruckeln=2.6,
    stampf_staub=10,
    ruecklauf=2.0,
    ruecklauf_tempo=9.0,
    flak_muendung=((34.0, 22.5), (34.0, 26.5)),
    flak_schwenk=9.0,
    # Der Schild (RMB halten): faehrt in `schild_zeit` s vor den Rumpf. Oben
    # haelt er von vorn (Rumpfrichtung) +-`schild_bogen` Grad den Anteil
    # `schild_halt` jedes Treffers ab; dafuer laeuft der Mech nur mit
    # `schild_tempo` und der Flak-Zwilling schwenkt weniger.
    schild_zeit=0.35, schild_bogen=55.0, schild_halt=0.85, schild_tempo=0.55,
    schild_seite=40.0,        # unten deckt er die linke Flanke so weit (Grad um -90)
    farbe=(78, 86, 92), farbe_hell=(112, 122, 128), farbe_dk=(40, 44, 48),
)
MECHS = dict(schreiter=SCHREITER, brecher=BRECHER, glutstampfer=GLUTSTAMPFER,
             bollwerk=BOLLWERK)

# Der Trosswagen (seit 0.34.108): Munition, Medkits und Reparatur fahren mit
# zur Front. Niemand sitzt auf; man stellt sich HINTEN dran und drueckt E
# (einmal Munition und ein Medkit, bis der Vorrat des Wagens leer ist). Auch
# Trosswagen der Gegner lassen sich so plündern. Eigene Fahrzeuge, die hinten
# dranstehen, werden repariert - auch im Stehen, solange der Vorrat reicht.
# Er faehrt wie der Panzerwagen (Einspurmodell), nur langsamer. Nicht per
# Nachschub zu kaufen: an jeder Basis stehen welche (SCHLACHT "fahrzeuge")
# und kommen wieder. Nur fuer Menschen am Steuer.
TROSSWAGEN = dict(
    {k: v for k, v in dict(FAHRZEUG, **PANZERWAGEN).items()
     if k not in ("plaetze", "ring", "ring_dreh", "ring_muendung", "ring_ruecklauf",
                  "ring_ruecklauf_tempo", "vorn", "hinten", "halb", "reifen_abstand",
                  "reifen_teilung", "unscharf_ab", "ramm_schwelle", "ramm_je_px",
                  "ramm_stoss", "ramm_extra")},
    marke="T",
    name="TROSSWAGEN",
    motor_klang="lkw_motor",   # auch Spulen-, Funkwagen und Werfer
    hoechst=210.0,
    rueckwaerts=110.0,         # seit 0.34.135 schneller (70)
    motor=22.0,
    # Seit 0.34.117 ein Fuenftel groesser (gewuenscht): Bild, Kreise, Achsen
    # und die Zone hinten wuchsen mit.
    kreis=21.6,               # zwei Kreise von 21,6 Pixeln, 31 von der Mitte: 106 x 43
    achse=31.0,
    einsteigen=60.0,
    leben=420.0,
    explosion_radius=80.0,
    explosion_schaden=80.0,
    fahrer_schaden=50.0,
    wrack_zeit=10.0,
    neu_nach=45.0,
    balken_breite=34,
    motor_takt=0.4,
    # Hinten dran: Mitte der Zone `abstand` hinter der Mitte des Wagens,
    # Radius `radius`. Wer hier steht und E drueckt, bekommt Munition (wie
    # eine Munitionskiste) und ein Medkit; `entnahmen` Mal je Wagen, ein
    # Spieler hoechstens alle `pause` Sekunden.
    zone=dict(abstand=74.0, radius=40.0),
    entnahmen=10,
    pause=4.0,
    reparatur=dict(vorrat=600.0, je_sekunde=14.0),
)

# Der Spulenwagen (seit 0.34.110): erbeutete Chor-Technik. Linke Maustaste:
# ein schwacher Kettenblitz (der erste im Kegel zum Zeiger, dann von Koerper
# zu Koerper). Rechte Maustaste: das EMP-Feld. Dafuer muss er aufgebaut
# werden (`aufbau` Sekunden, er steht dabei), dann pulsiert es am Ort: alle
# `takt` Sekunden legt ein Puls jedes fremde Fahrzeug im Kreis `radius` fuer
# `emp` Sekunden still. Nur `dauer` Sekunden lang, danach muss er `laden`
# Sekunden laden (fahren geht wieder, ein neues Feld nicht). Eigene Fahrzeuge
# bleiben verschont. Nur fuer Menschen am Steuer.
SPULENWAGEN = dict(
    {k: v for k, v in TROSSWAGEN.items()
     if k not in ("zone", "entnahmen", "pause", "reparatur", "nur_mensch", "name", "marke")},
    marke="S",
    name="SPULENWAGEN",
    hoechst=180.0,
    kreis=22.0,               # zwei Kreise von 22 Pixeln, 26 von der Mitte: 96 x 44
    achse=26.0,
    einsteigen=56.0,
    leben=480.0,
    explosion_radius=84.0,
    explosion_schaden=85.0,
    fahrer_schaden=50.0,
    wrack_zeit=12.0,
    neu_nach=40.0,
    balken_breite=36,
    schiesst=True,
    spule=(-9.0 * 1.4, 0.0),  # Mitte der Spule (Pixel von der Mitte, +x = vorn)
    blitz=dict(schaden=26.0, reichweite=360.0, kegel=14.0, spruenge=4, sprung=110.0,
               abfall=0.7, takt=1.0, schadensart="kugel"),
    feld=dict(aufbau=2.5, dauer=10.0, laden=28.0, takt=1.2, radius=250.0, emp=2.2,
              stillstand=8.0),   # nur im Stand: so langsam (px/s) muss er sein
)

# Der Funkwagen (seit 0.34.111): Mast und Peilrahmen. Rechte Maustaste baut
# ihn auf (er steht dabei, `aufbau` Sekunden), R schaltet die Betriebsart:
#   PEILEN  gegnerische Kaempfer, Gegner und Fahrzeuge im Kreis `peilen`
#           werden fuer die eigene Seite markiert (Raute, Karte, auch im
#           Nebel) - und damit zum Ziel fuer den Werfer.
#   STOEREN im Kreis `stoeren` funken gegnerische Bots nicht, ihre
#           Markierungen verfallen, Spaehdrohnen fallen aus, und kein
#           gegnerischer Nachschub kommt an. Dafuer steht der Funkwagen
#           waehrenddessen auf der Karte der Gegner.
# Aufgebaut hoert er ausserdem die Bots der eigenen Seite im Kreis `funk`
# (nur mit der Regel FUNKSPRUECHE DER BOTS): was sie sehen, steht dann als
# Markierung im Funknetz der Seite. Nur fuer Menschen am Steuer.
FUNKWAGEN = dict(
    {k: v for k, v in TROSSWAGEN.items()
     if k not in ("zone", "entnahmen", "pause", "reparatur", "nur_mensch", "name", "marke")},
    marke="F2",
    name="FUNKWAGEN",
    hoechst=200.0,
    kreis=22.0,
    achse=24.0,
    einsteigen=54.0,
    leben=300.0,
    explosion_radius=70.0,
    explosion_schaden=60.0,
    fahrer_schaden=45.0,
    wrack_zeit=10.0,
    neu_nach=40.0,
    balken_breite=34,
    schiesst=True,
    mast=(-8.0 * 1.4, 0.0),   # Pixel von der Mitte, +x = vorn
    aufbau=3.0,
    stillstand=8.0,           # nur im Stand: so langsam (px/s) muss er sein
    takt=1.0,                 # so oft wirkt er (s)
    peilen=470.0,
    stoeren=420.0,
    funk=900.0,
    # Der Peilkopf auf dem Mast (seit 0.34.124 ein 3D-Modell, art_funkmast.py):
    # aufgebaut dreht er sich so schnell (Grad/s); beim Abbau dreht er erst
    # zurueck in Fahrtrichtung, damit er eingeklappt laengs auf dem Dach liegt.
    kopf_dreh=75.0,
)

# Der Werfer (seit 0.34.112): Steilfeuer ueber die halbe Karte. Rechte
# Maustaste baut ihn auf (im Stand, `aufbau` Sekunden), dann schiesst die
# linke eine SALVE: `raketen` Raketen im Abstand `abstand`, Flugzeit `flug`,
# Streukreis `streu`; jede wirkt im Kreis `radius`. Geschossen wird nur dorthin,
# wo ein gueltiges Ziel der eigenen Seite ist (im Umkreis `umkreis`): ein
# Gegner oder Fahrzeug, das jemand der Seite sieht (`sicht`) oder das markiert
# ist (Drohne, Horchposten, Funkwagen), die Hotzone, spaeter weitere
# Objectives (Gefecht.werfer_ziele). Am Ziel zaehlen rote Kreise herunter, und
# jede Salve verraet ihn `verraten` Sekunden (markiert fuer die Gegner, eigenes
# Zeichen auf Karte und Minikarte). Sehr leicht zu zerstoeren, dann eine
# grosse Explosion, die alle im Umkreis toetet. Nur fuer Menschen am Steuer.
WERFER = dict(
    {k: v for k, v in TROSSWAGEN.items()
     if k not in ("zone", "entnahmen", "pause", "reparatur", "nur_mensch", "name", "marke")},
    marke="W",
    name="WERFER",
    hoechst=170.0,
    kreis=22.0,
    achse=24.0,
    einsteigen=54.0,
    leben=160.0,              # seit 0.34.143 (gewuenscht: "etwas mehr HP"), vorher 120
    schiesst=True,
    # Die groesste Explosion des Spiels (seit 0.34.120): wer bis `explosion_tot`
    # Pixel danebensteht - der Fahrer immer -, stirbt sofort; bis
    # `explosion_radius` reisst es noch Leben (Fahrzeuge `explosion_fahrzeug`).
    # Kein Wrack: `wrack_zeit` ist nur die Zeit, bis der Wagen aus der Welt ist.
    # Seit 0.34.143 ein wenig kleiner (gewuenscht): vorher 330 und 210.
    explosion_radius=300.0,
    explosion_tot=190.0,
    explosion_schaden=400.0,
    explosion_fahrzeug=700.0,
    fahrer_schaden=9999.0,
    wrack_zeit=0.6,
    neu_nach=60.0,
    balken_breite=30,
    aufbau=2.5,
    dreh=110.0,               # so schnell dreht sich das Gestell zum Zeiger (Grad/s)
    stillstand=8.0,
    rohr=(-15.0 * 1.4, 0.0),  # Mitte des Gestells (Pixel von der Mitte, +x = vorn)
    # Das Gestell (seit 0.34.123, art_werfer.py): so steil stehen die Rohre
    # bei einem Ziel ganz nah und ganz weit (Grad), so schnell richten sie sich
    # (Grad/s).
    hub=(56.0, 32.0),
    hub_dreh=28.0,
    # Seit 0.34.135 (gewuenscht: "jede soll was staerker sein und einen groesseren
    # Radius haben", "mehr spread out"): 6 Raketen in einem Ring um die Mitte
    # (`formation` mal streu weit, eine in die Mitte), je `wackeln` px versetzt.
    # Seit 0.34.138 deutlich staerker gegen Fahrzeuge (gewuenscht: "besonders
    # gegen gepanzerte, es ist schwer genug, sie ueberhaupt zu treffen"):
    # 240 statt 165, und ein Volltreffer auf dem Wagen `volltreffer`-fach.
    salve=dict(raketen=6, abstand=0.5, flug=3.6, streu=150.0, radius=66.0, schaden=120.0,
               fahrzeug=240.0, volltreffer=1.7, nachladen=14.0, nah=400.0, weit=3200.0, umkreis=130.0,
               formation=0.72, wackeln=22.0,
        anflug_ton=1.1,      # seit 0.34.143: so viele Sekunden vor dem Einschlag heult sie herunter
        weit_karte=0.5,      # seit 0.34.134: aufgebaut reicht er ueber die halbe Kartenbreite (mindestens weit)
               sicht=420.0, verraten=6.0, hoch=150.0, pruefen=0.4,
               # Die Rohre laden einzeln wieder (seit 0.34.120): das erste `nachladen_ab`
               # Sekunden nach dem letzten Start, dann je `nachladen_je` Sekunden eines.
               nachladen_ab=3.0, nachladen_je=1.75, reihenfolge=(0, 3, 1, 4, 2, 5),
               # Mehrere Werfer einer Seite verteilen sich (seit 0.34.201, gemeldet:
               # "schiessen immer auf die exakt selbe Position"): ein Ziel, das ein
               # anderer Werfer der Seite vor hoechstens `belegt` s gewaehlt hat, zaehlt
               # `belegt_abzug` Gegner weniger; liegt das beste trotzdem dort, schiesst
               # er um `versatz` mal streu daneben, jeder Werfer in seine Richtung.
               belegt=8.0, belegt_abzug=3.0, versatz=1.1),
    # Wohin er schiessen darf (seit 0.34.135, gewuenscht: "ueberall in die
    # aufgedeckten Bereiche des ganzen Teams", etwas ueber die Sicht hinaus):
    # um jeden eigenen Kaempfer SCHLACHT karte_sicht + sicht_rand, um jeden
    # Eroberungspunkt und die Hotzone ihr Kreis + punkt_rand, um jeden
    # markierten Gegner `feind`, und wo Aufklaerung (Drohne, Tragschrauber)
    # vorbeikam, bleibt `spur_dauer` s lang ihr Kreis (alle `spur_takt` s ein
    # Fleck). Auf der Karte des Werfers tuerkis.
    zonen=dict(sicht_rand=220.0, punkt_rand=320.0, feind=420.0, spur_dauer=25.0, spur_takt=0.5),
)

# Der Tragschrauber (seit 0.34.113): fliegt ueber Mauern, Felsen und die Front.
# Am Boden ein kleiner schwacher Wagen; ab `abheben` px/s hebt er ab, fliegt
# mit `flug_min` bis `flug_hoechst` px/s (stehen bleiben geht nicht), E setzt
# zur Landung an. In der Luft treffen ihn nur Schuesse, die auf ihn gezielt
# sind (die Maus ueber seinem Bild, siehe luft.py), und Flak. Er sieht die
# Gegner unter sich (`aufklaerung` px, markiert sie fuer die Seite) und wirft
# `bomben` Bomben; nachgeladen wird nur am Boden. Nur fuer Menschen.
TRAGSCHRAUBER = dict(
    {k: v for k, v in dict(FAHRZEUG, **PANZERWAGEN).items()
     if k not in ("plaetze", "ring", "ring_dreh", "ring_muendung", "ring_ruecklauf",
                  "ring_ruecklauf_tempo", "vorn", "hinten", "halb", "reifen_abstand",
                  "reifen_teilung", "unscharf_ab", "ramm_schwelle", "ramm_je_px",
                  "ramm_stoss", "ramm_extra")},
    marke="H",
    name="TRAGSCHRAUBER",
    motor_klang="rotor",      # am Boden und in der Luft
    motor_takt=0.36,
    hoechst=110.0,            # am Boden
    kreis=14.0,
    achse=16.0,
    einsteigen=48.0,
    leben=160.0,              # seit 0.34.143 (gewuenscht: "etwas mehr Leben"), vorher 140
    schiesst=True,
    explosion_radius=60.0,
    explosion_schaden=60.0,
    fahrer_schaden=70.0,
    wrack_zeit=10.0,
    neu_nach=45.0,
    balken_breite=30,
    # Der Lebensbalken eines Helis (seit 0.34.196) unter seinem Bild in der
    # Luft - oben stehen die Namen der Besatzung.
    balken_hoch=-30,
    abheben=100.0,
    flug_hoechst=260.0,
    flug_reise=190.0,
    flug_min=140.0,
    flug_beschl=120.0,
    drehen=70.0,              # Grad je Sekunde (bei Hoechstfahrt)
    hoehe=64.0,               # so hoch im Bild ueber seinem Schatten
    # Flughoehe in Ebenen (seit 0.34.147): RMB steigt eine Ebene, R sinkt eine.
    # Je Ebene ueber dem Boden darunter so viel hoeher im Bild; zu tief
    # prallt er an einer hoeheren Tafel ab (und verliert so viel Tempo).
    stufe_px=44.0,
    tafel_abprall=0.25,
    steigen=2.0,
    sinken=44.0,              # px/s beim Landen
    landen_tempo=60.0,
    aufklaerung=300.0,
    aufklaerung_takt=1.0,
    # Der Bot jagt (seit 0.34.196, gemeldet: "Tragschrauber-Bots machen nichts
    # Offensives, sie kreisen nur"): ein Gegner am Boden naeher als `bot_jagd`
    # px ist sein Ziel, alle `bot_jagd_takt` s neu gewaehlt, mit Vorhalt
    # `bot_vorhalt` s seines Laufs - er fliegt mit Vollgas darueber weg und
    # wirft. Ohne Gegner wie bisher: zur Front und dort kreisen.
    bot_jagd=1500.0,
    bot_jagd_takt=1.0,
    bot_vorhalt=0.8,
    bomben=2,
    bomben_nachladen=3.0,
    bomben_nachladen_luft=9.0,   # seit 0.34.135: in der Luft laedt er auch nach, langsamer
    # Seit 0.34.123 eine kleine Schrottbombe (Blechdose mit Lunte, art_bombe.py),
    # von Hand neben der Kanzel fallen gelassen (`abwurf`: Spielpixel, +x vorn,
    # +y rechts): senkrecht, ohne sein Tempo, eine nach der anderen; im Fall
    # ueberschlaegt sie sich (`ueberschlag` Grad je Sekunde).
    # volltreffer (seit 0.34.138): landet die Bombe auf einem Fahrzeug, schlaegt
    # sie durch die Panzerung - so viel mal den Fahrzeugschaden; daneben wie bisher.
    bombe=dict(fall=1.1, radius=62.0, schaden=110.0, fahrzeug=140.0, volltreffer=2.2, pause=0.6,
        schwung=0.5,             # seit 0.34.135: so viel vom Tempo des Tragschraubers behaelt die Bombe
               abwurf=(9.0, 8.0), ueberschlag=260.0),
    luft_radius=24.0,         # so gross ist er als Ziel (Pixel um sein Bild)
    # Der Rotor (seit 0.34.196, luft.LuftTeil._rotor_bild): so viele Grad je
    # Sekunde bei voller Drehzahl, so viele Sekunden Anlauf und Auslauf, am
    # Boden mit Fahrer dieser Anteil (der Tragschrauber dreht dort nur mit
    # dem Vorrotor). Ab den `stufen` der Drehzahl die naechste Unschaerfe.
    rotor_blaetter=2,
    rotor_dreh=1100.0,
    rotor_anlauf=2.0,
    rotor_auslauf=5.0,
    rotor_boden=0.5,
    rotor_stufen=(0.22, 0.6),
    # Seit 0.34.196 als Rumpf statt Kreis: von `hinten` bis `vorn` entlang
    # seiner Achse, `halbe Breite` dick (Pixel, wie sein Bild). Schlank, wie
    # der Rumpf ist (mit `treffer_extra` reicht er bis zur Nase und zum
    # Heckausleger): breiter, und einer erfassten Rakete war mit keinem Haken
    # mehr zu entkommen (0.34.193).
    luft_rumpf=(-24.0, 18.0, 10.0),
    # Abschuss in der Luft (seit 0.34.127, gewuenscht): die Insassen sind
    # sofort tot, das Wrack faellt mit seinem Schwung weiter (`bremse`: so
    # viel Tempo verliert es je Sekunde in der Luft, `schwere` in px/s^2),
    # dreht sich und brennt. Prallt es an etwas, das hoeher ist als es selbst
    # gerade (Mauer, Fels), verliert es den Schwung (`abprall`: so viel kommt
    # zurueck) und rutscht dort herunter. Am Boden schlaegt es auf.
    absturz=dict(schwere=230.0, bremse=0.35, drehen=150.0, rauch_takt=0.05, abprall=0.18,
                 zurueck=96.0,        # so weit (px) sucht es rueckwaerts einen Platz zum Liegen
                 # Eine Ebene Unterschied, in der Hoehe des Bildes (seit 0.34.146): ueber
                 # einer Kante faellt das Wrack so viel tiefer; an einer hoeheren Tafel
                 # prallt es ab, ausser es ist noch so hoch darueber.
                 ebene_px=40.0),
)

# Der KAMPFHELI (seit 0.34.187, gewuenscht: "staerker gepanzerter Kampfheli,
# mehrere Waffensysteme, vom Apache inspiriert, im Stil vom Tragschrauber, weit
# groesser"). Er fliegt wie der Tragschrauber (fahrzeug.Kampfheli erbt dessen
# Flug, Hoehe in Ebenen und Absturz), ist aber ein Hubschrauber: er kann in
# der Luft stehen (`flug_reise` 0: ohne Gas bremst er bis zum Schweben),
# langsam rueckwaerts (`flug_min` negativ) und auf der Stelle drehen
# (`dreh_stand`), und er landet senkrecht (`landen_tempo` 0).
# Drei Waffen statt Bomben (luft.LuftTeil.kampfheli_schritt): alles schlaegt
# dort ein, wohin von oben gezielt ist - ueber Mauern hinweg.
# Masse in Spielpixeln (+x vorn, +y rechts), passend zu art_kampfheli.py
# (Entwurfspixel mal 1,4).
KAMPFHELI = dict(
    {k: v for k, v in TRAGSCHRAUBER.items()
     if k != "bombe"},
    marke="KH",
    bomben=0,                 # keine Bomben (Tragschrauber.schritt fragt danach)
    name="KAMPFHELI",
    balken_hoch=-44,
    motor_takt=0.3,
    hoechst=60.0,             # am Boden rollt er nur
    kreis=20.0,
    achse=30.0,
    einsteigen=72.0,
    leben=620.0,              # gepanzert: Kugeln zaehlen weniger (K.PANZERUNG "kampfheli")
    explosion_radius=96.0,
    explosion_schaden=110.0,
    fahrer_schaden=90.0,
    wrack_zeit=14.0,
    neu_nach=90.0,
    balken_breite=56,
    abheben=30.0,
    flug_hoechst=230.0,
    flug_reise=0.0,           # ohne Gas: schweben
    flug_min=-70.0,           # [S]: langsam rueckwaerts
    flug_beschl=150.0,
    drehen=78.0,
    dreh_stand=1.0,           # so viel davon dreht er im Schweben (Tragschrauber 0,45)
    hoehe=80.0,
    landen_tempo=0.0,
    sinken=40.0,
    luft_radius=44.0,
    luft_rumpf=(-84.0, 62.0, 22.0),   # Heck bis Nase, mit Stummelfluegeln (seit 0.34.196)
    aufklaerung=360.0,
    # Wo die Waffen sitzen (Spielpixel), wie im Bild
    kanone_ort=(47.6, 0.0),
    raketen_ort=((20.4, -23.2), (20.4, 23.2)),     # die Kaesten unter den Fluegeln, vorn
    lenk_ort=((4.2, -31.9), (4.2, -36.4), (4.2, 31.9), (4.2, 36.4)),
    rotor_hoehe=8.0,          # so viel ueber dem Rumpf steht der Rotor im Bild
    # Vier Blaetter, langsamer als beim Tragschrauber; am Boden mit Pilot
    # voll (die Turbine laeuft), und er laeuft laenger aus (seit 0.34.196).
    rotor_blaetter=4,
    rotor_dreh=900.0,
    rotor_anlauf=3.0,
    rotor_auslauf=7.0,
    rotor_boden=1.0,
    # [LMB] Die Kettenkanone im Kinnturm: dreht zum Zeiger, aber nur `bogen`
    # Grad neben der Nase. Jede Granate schlaegt nach der Flugzeit dort ein,
    # wohin sie zeigt, gestreut um `streuung` Pixel plus `streuung_je_px`
    # mal die Strecke. Leer laedt sie in `nachladen` s den ganzen Gurt.
    kanone=dict(takt=0.11, reichweite=560.0, tempo=1500.0, bogen=110.0, dreh=280.0,
                streuung=8.0, streuung_je_px=0.035, radius=22.0, schaden=24.0, fahrzeug=30.0,
                magazin=120, nachladen=4.5, lauf=27.0, klang="schuss_panzerbuechse", laut=0.55),
    # [RMB] Ungelenkte Raketen aus den Kaesten: eine Salve geradeaus (`bogen`
    # Grad zum Zeiger hin), sie schlagen auf der Strecke bis zum Zeiger ein
    # (mindestens `min_weite`). Sie laden einzeln nach: in der Luft langsam,
    # am Boden schnell.
    raketen=dict(salve=4, salve_takt=0.09, takt=0.9, reichweite=820.0, min_weite=140.0,
                 tempo=760.0, bogen=8.0, streuung=3.0, weite_streuung=0.06,
                 radius=42.0, schaden=55.0, fahrzeug=45.0, magazin=24,
             # Schadensart am Blech (seit 0.34.212, gemeldet: "deutlich
             # schwaecher gegen Panzerung"): Sprengkoepfe statt Hohlladung -
             # am Panzer ein Drittel, gegen Leute unveraendert (K.PANZERUNG).
             art="spreng",
                 nachladen_luft=2.2, nachladen_boden=0.3),
    # [F] Lenkraketen auf das Fahrzeug unter dem Zeiger (oder nahe daran:
    # `fang` Pixel); ohne Fahrzeug auf den Boden am Zeiger. Sie fliegen
    # einer Kurve nach (`lenken` Grad je s) und schlagen durch die Panzerung
    # (`volltreffer` wie die Bombe).
    lenkraketen=dict(magazin=4, takt=1.0, reichweite=1100.0, fang=110.0, tempo=300.0,
                     tempo_max=620.0, beschl=520.0, lenken=200.0, flugzeit=4.0,
                     # Ein Volltreffer nimmt einem Panzer rund 600 von 950: zwei
                     # Lenkraketen fuer einen Panzer.
                     radius=36.0, schaden=110.0, fahrzeug=300.0, volltreffer=1.5,
                     nachladen_luft=12.0, nachladen_boden=1.5,
                     # [F] halten (seit 0.34.201, gewuenscht: "wie das Targeting vom
                     # Raketenwerfer"): laenger als `tipp` gehalten erfasst er das
                     # Fahrzeug am Zeiger (im Umkreis `fang`) in `dauer` Sekunden; beim
                     # Loslassen fliegt die Rakete ihm nach. Kurz getippt wie bisher.
                     # Ohne Sicht auf den Zeiger haelt die Erfassung noch `halten` s.
                     erfassen=dict(tipp=0.22, dauer=0.8, fang=150.0, halten=0.45),
                     # Abgeworfen faellt sie erst `fall` Sekunden vom Traeger, dann
                     # zuendet der Motor - wie beim Werfer: sauber eindrehen statt
                     # sofort scharf abzuknicken (lenken steigt in `eindrehen` s an).
                     fall=0.12, eindrehen=0.35),
    # Wie gross die Einschlaege aussehen (seit 0.34.188, effekte.rakete_einschlag;
    # 1.0 = eine Rakete der Salve). Nur das Bild, nicht der Schaden.
    einschlag_rakete=1.0,
    einschlag_lenk=1.7,
    # Der Schuetze (seit 0.34.188): ein zweiter Platz, der Kanone, Raketen und
    # Lenkraketen fuehrt - der Pilot fliegt nur. Ist der Platz leer, schiesst
    # der Pilot selbst. Steigt der Pilot aus, rutscht der Schuetze ans Steuer.
    plaetze=1,
    schuetze=True,
)

# Der Flakwagen (seit 0.34.114): ein Laster mit einem Vierling auf der
# Pritsche - ein Panzerwagen, dessen Ring-MG gegen die Luft gebaut ist.
# Seit 0.34.138 duerfen ihn auch Menschen fahren, seit 0.34.143 faellt er
# leer (gewuenscht: "ohne Bot droppen"). Der Vierling schiesst ueber die
# `flak_kanone`-Zeile (FAHRZEUG_WAFFEN) und rastet auf Luftziele ein (luft.py).
FLAKWAGEN = dict(
    {k: v for k, v in PANZERWAGEN.items() if k not in ("plaetze", "marke", "name")},
    marke="FL",
    name="FLAKWAGEN",
    # Seit 0.34.138 auch fuer Menschen (gewuenscht) - vorher nur_bot, und
    # er fiel mit einem Bot darin.
    flak=True,
    hoechst=240.0,
    leben=520.0,
    vorn=46.0, hinten=-44.0,
    # Die Lafette sitzt weiter hinten auf der Pritsche und dreht schneller als
    # der MG-Ring: sie muss einem Flieger folgen.
    ring=(-25.2, 0.0),
    ring_dreh=190.0,
    ring_muendung=38.0,
    explosion_radius=84.0,
    explosion_schaden=85.0,
    fahrer_schaden=50.0,
    neu_nach=40.0,
)

# Der FLAKPANZER (seit 0.34.203, gewuenscht: "einen komplett neuen Flakpanzer,
# inspiriert von den Flakpanzern, die Deutschland im Zweiten Weltkrieg hatte -
# ein Flakwagen, der stark gepanzert ist und deutlich mehr kostet"): die
# Kettenwanne eines Panzers mit einem offenen Turm aus Panzerplatten, darin
# der Vierling des Flakwagens. Faehrt wie der Panzer (dreht auf der Stelle),
# etwas schneller; der Turm dreht langsamer als die Lafette des Flakwagens.
FLAKPANZER = dict(
    {k: v for k, v in PANZER.items()
     if k not in ("marke", "name", "muendung", "bug_mg", "ruecklauf", "ruck", "kanone")},
    marke="FP",
    name="FLAKPANZER",
    flak=True,
    hoechst=50.0,
    leben=880.0,
    # Fussabdruck nach dem Bild (art_flakpanzer: Wanne -33,4 bis 30, Ketten
    # bis 21,7 Entwurfspixel, mal 1,4).
    vorn=42.0, hinten=-46.0, halb=30.4,
    turm_vor=-2.8,            # der Turm sitzt etwas hinter der Mitte
    turm_dreh=120.0,          # Panzer 60, Lafette des Flakwagens 190
    ring_muendung=38.0,       # wie beim Flakwagen: dieselbe Lafette
    ring_ruecklauf=1.5,
    ruecklauf_tempo=20.0,
    explosion_radius=96.0,
    explosion_schaden=95.0,
    fahrer_anteil=0.15,
    neu_nach=40.0,
)

# Huellen genau wie die Bilder (seit 0.34.138, gemeldet: "mit unsichtbaren
# Teilen an Waenden stecken bleiben, durch Fahrzeuge durchlaufen, zum Teil in
# Waenden drin"). Gemessen an den Bildern (deckende Pixel): die Kastenwagen
# bekommen vorn/hinten/halb, die mit zwei Kreisen einen Radius = halbe Breite
# und eine Achse, mit der die Laenge stimmt; `mitte` schiebt beide Kreise
# entlang der Achse, wo das Bild nicht mittig sitzt. Vorher waren die meisten
# kleiner als ihr Bild (Trosswagen 105 x 43 gegen 122 x 62, Krad mit
# Beiwagen 38 x 18 gegen 52 x 45).
for _d, _h in ((PANZER, dict(vorn=48.0, hinten=-46.0, halb=31.0)),
               (PANZERWAGEN, dict(vorn=48.0, hinten=-48.0, halb=25.0)),
               (JAGDPANZER, dict(vorn=46.0, hinten=-48.0, halb=31.0)),
               (FLAKWAGEN, dict(vorn=47.0, hinten=-46.0, halb=26.0)),
               (FAHRZEUG, dict(kreis=18.0, achse=8.0, mitte=1.0)),
               (KRAD, dict(kreis=22.0, achse=4.0, mitte=0.0)),
               (TROSSWAGEN, dict(kreis=31.0, achse=30.0, mitte=-3.0)),
               (SPULENWAGEN, dict(kreis=26.0, achse=21.0, mitte=0.0)),
               (FUNKWAGEN, dict(kreis=25.0, achse=22.0, mitte=-2.0)),
               (WERFER, dict(kreis=26.0, achse=20.5, mitte=2.5)),
               (TRAGSCHRAUBER, dict(kreis=20.0, achse=18.0, mitte=-6.0))):
    _d.update(_h)

# Schieben (seit 0.34.138, gewuenscht: "leichte Fahrzeuge koennen gepusht
# werden, indem man dagegen faehrt, schwere von anderen schweren"): wer Gas
# gibt (mehr als `gas`) und an einen Wagen stoesst, schiebt ihn mit `tempo`
# px/s (mal Gas) - wenn sein `gewicht` mindestens so gross ist und der andere
# leicht (1) ist oder er selbst nicht leicht. Wracks auch.
# Abschleppen mit dem Trosswagen (seit 0.34.138): ein leerer Wagen bis `fang`
# px um die Zone hinten wird mit der rechten Maustaste angehaengt; er haengt
# `abstand` px hinter der Kupplung und reisst ab, wenn er weiter als `reissen`
# px zurueckbleibt (an einer Mauer festgehakt). Ziehen kann er Leichtes und
# Mittleres (K.SCHIEBEN gewicht), keinen Panzer.
ABSCHLEPPEN = dict(fang=30.0, abstand=6.0, reissen=70.0)

# Steckt ein Wagen in einer Mauer (seit 0.34.157, Buggy._mauer_befreien): so
# weit (px) wird ringsum nach einer freien Stelle gesucht, die naechste gilt.
# Stick am Steuer (seit 0.34.157): faehrt er schneller rueckwaerts als das
# (px/s) und zeigt der Stick zur Seite oder nach vorn, haelt er erst an.
FAHRZEUG_STICK = dict(rueck_halten=12.0)

FAHRZEUG_BEFREIEN = dict(ringe=(1.0, 2.0, 3.0, 4.0, 6.0, 8.0, 11.0, 15.0, 20.0))

# vorn_anteil (seit 0.34.157): so weit muss der andere Wagen vorn liegen
# (Kosinus des Winkels zur Fahrtrichtung, 0.5 = 60 Grad), damit geschoben wird.
SCHIEBEN = dict(gas=0.3, tempo=70.0, vorn_anteil=0.5,
                gewicht=dict(buggy=1, krad=1, tragschrauber=1, kampfheli=3, trosswagen=2, funkwagen=2,
                             spulenwagen=2, werfer=2, flakwagen=2, panzerwagen=2,
                             panzer=3, flakpanzer=3, jagdpanzer=3, schreiter=3, brecher=3, glutstampfer=3,
                             bollwerk=3))

# Flak gegen Luftziele: wie viel mehr eine Flak-Kugel dort wiegt, und wie weit
# ein Bot einen Flieger sucht (ein Bot am Steuer; Tragschrauber, Drohnen,
# Abwuerfe, Fallschirmjaeger). `streu` ist der Bot-Fehler beim Vorhalten.
FLAK = dict(bot_reichweite=680.0, bot_winkel=7.0,
            # Die Wolke (seit 0.34.118): platzt eine Flakgranate nahe an einem
            # Luftziel - Zeitzuender am Zielpunkt oder Annaeherung auf `naeher`
            # Pixel -, trifft sie es immer, mit `luft_schaden` in der Mitte und
            # `luft_abfall` weniger am Rand von `luft_radius`. Am Boden ein
            # kleiner Splitterkreis.
            luft_schaden=75.0, luft_radius=64.0, luft_abfall=0.35, naeher=44.0,
            boden_radius=40.0, boden_fahrzeug=14.0,
            # Was an Fallschirmen haengt: Kisten und Medkits platzen mit einem
            # Treffer, Fahrzeuge halten `fahrzeug_leben` aus - dann reisst der
            # Schirm, sie stuerzen mit bis zu `riss_tempo` px/s (Beschleunigung
            # `riss_beschl`) und kommen mit `absturz_leben` ihrer Leben an.
            kiste_leben=60.0, fahrzeug_leben=200.0, riss_beschl=420.0, riss_tempo=620.0,
            absturz_leben=0.04,
            # Der Flakwagen einer Basis (seit 0.34.117) wartet, bis ein anderes
            # Fahrzeug seiner Seite mit Fahrer mehr als `konvoi_los` px von
            # seinem Startort weg ist, und faehrt dann hinter ihm her,
            # `konvoi_abstand` px dahinter. Ohne Vordermann steht er.
            konvoi_los=350.0, konvoi_abstand=240.0)

# Rammen und was danach fliegt (seit 0.34.59). Gilt fuer beide.
RAMMEN = dict(
    sperre=0.4,               # so lange kein zweiter Schaden vom selben Fahrzeug
    # Wer beim Rammen stirbt, fliegt noch ein Stueck mit Drehung weiter
    # und hinterlaesst einen Spritzer in Flugrichtung.
    flug_kurz=0.12,
    flug_lang=0.6,
    flug_je_tempo=1.0 / 500.0,
    flug_bremse=3.5,
    flug_dreh=700.0,
    wackeln=4.0,
)

# Der Einschlag der Panzerkanone (seit 0.34.59, entities.Feuerball). Aus
# dem abgenommenen Video: groesser als Granate und C4, nichts davon rund.
# Zeiten in Sekunden, Masse in Pixeln.
FEUERBALL = dict(
    ballen=9,                     # Glutballen, versetzt und zeitversetzt
    ballen_streuung=11.0,
    ballen_radius=(5.0, 12.0),
    ballen_start=0.09,            # so spaet geht der letzte auf
    ballen_dauer=(0.17, 0.34),
    # Innen hell, aussen dunkel: (Anteil am Radius, Farbe)
    glut=((1.0, (170, 70, 20)), (0.7, (240, 150, 50)), (0.38, (255, 238, 190))),
    wolken=10,                    # dunkler Rauch danach
    wolken_streuung=13.0,
    wolke_klein=(3.0, 6.0),
    wolke_gross=(9.0, 16.0),
    wolke_start=(0.07, 0.24),
    wolke_dauer=(1.15, 1.85),
    wolke_deckkraft=105,
    wind_x=(6.0, 12.0),           # Rauch treibt ab (px/s)
    wind_y=(-6.0, -2.0),
    rauch_farben=((52, 46, 42), (66, 58, 52), (40, 36, 33)),
    dauer=2.2,                    # danach ist alles verflogen
    krater=15.0,                  # Radius des Kraters im Boden
    funken=60,
    kamera=6.0,
    # Seit 0.34.96 mit Tiefe (gewuenscht: "etwas nach 3D"): die Glut steigt
    # als Pilz auf, der Rauch als Saeule, am Boden laeuft eine flache
    # Druckwelle (eine Ellipse wie von schraeg oben) aus, und Brocken
    # fliegen in Boegen hoch - mit Schatten am Boden, damit man sieht, wie
    # hoch sie sind.
    steigen=30.0,                 # so hoch steigt die Glut (px)
    rauch_steigen=26.0,           # so schnell steigt der Rauch (px/s)
    brocken=16,
    brocken_tempo=(50.0, 150.0),  # zur Seite (px/s)
    brocken_hoch=(120.0, 230.0),  # nach oben (px/s)
    schwere=420.0,                # zieht sie wieder herunter (px/s^2)
    brocken_farben=((62, 50, 40), (96, 78, 58), (40, 32, 26), (138, 104, 66)),
)

# Die Waffen der Fahrzeuge. Nicht in WAFFEN: niemand traegt sie in der
# Hotbar, und das Loadout soll sie nicht anbieten. Geschossen wird ueber
# dieselben Geschosse und denselben Knall (Welt.schussknall).
# ── Panzerung und Schadensarten (seit 0.34.65) ─────────────────────
#
# Gemeldet: "verschiedenen Schaden, verschiedene Health Pools,
# verschiedene Panzerungen und die ganzen Waffen und Granaten gegen
# Fahrzeuge". Jeder Treffer an einem Fahrzeug hat eine Art, und jede
# Fahrzeugart nimmt davon ihren Anteil. Figuren kennen keine Arten: an
# ihnen kommt immer alles an.
#
#   kugel           Gewehre, MPs, MGs - zerkratzen Blech
#   panzerbrechend  Panzerbuechse, Kanone - gehen durch
#   spreng          Granaten, Druckwellen - wirken auf Flaeche, nicht durch
#   hohlladung      Raketen, Haftladung, C4 - dafuer gebaut
#   feuer           Molotow, brennender Boden - Blech brennt nicht
#   nahkampf        Brecheisen, Krallen
#   ramm            Rammen
#   flak            die Wolke der Flakgranate an einem Luftziel (seit 0.34.192;
#                   nur die Helis haben eine Zeile, sonst kommt alles an)
#
# Ohne Art (alte Aufrufe, Testmodus, Befehle) kommt alles an.
# Was das eigene Fahrzeug trifft, wenn man selbst darin sitzt (seit 0.34.145,
# gewuenscht: "dass man seinem eigenen Fahrzeug keinen Schaden macht, ausser
# halt mit einer Explosion - zum Beispiel ein Panzer, der direkt in eine Wand
# vor sich schiesst"). Kugeln, Panzerbuechse, Feuer, Rammen nicht; der
# Beifahrer im Krad schiesst sein Krad also nicht an.
EIGENES_FAHRZEUG_TRIFFT = ("spreng", "hohlladung")

PANZERUNG = {
    "buggy": dict(kugel=1.0, panzerbrechend=1.3, spreng=1.0, hohlladung=1.5,
                  feuer=0.6, nahkampf=0.5, ramm=1.0),
    # Seit 0.34.95 gegen Panzerabwehr empfindlicher (gemeldet: "kein so
    # unzerstoerbares Ding"); das Leben bleibt, Kugeln prallen weiter ab.
    "panzerwagen": dict(kugel=0.35, panzerbrechend=1.3, spreng=0.85, hohlladung=1.7,
                        feuer=0.25, nahkampf=0.15, ramm=0.6),
    "panzer": dict(kugel=0.12, panzerbrechend=0.85, spreng=0.45, hohlladung=1.35,
                   feuer=0.1, nahkampf=0.05, ramm=0.4),
    # Seit 0.34.107. Das Krad hat kein Blech (wie der Buggy, nur ohne Bonus
    # gegen Panzerbrechendes); der Jagdpanzer ist ein Panzer, nur noch dicker.
    "krad": dict(kugel=1.0, panzerbrechend=1.2, spreng=1.0, hohlladung=1.3,
                 feuer=0.8, nahkampf=0.7, ramm=1.0),
    # Der Trosswagen: Blech wie ein Laster, leicht gepanzert.
    "trosswagen": dict(kugel=0.7, panzerbrechend=1.2, spreng=1.0, hohlladung=1.4,
                       feuer=0.5, nahkampf=0.4, ramm=0.8),
    # Der Spulenwagen: Keramik und Blech, wie ein Panzerwagen.
    "spulenwagen": dict(kugel=0.4, panzerbrechend=1.2, spreng=0.9, hohlladung=1.5,
                        feuer=0.3, nahkampf=0.2, ramm=0.7),
    "funkwagen": dict(kugel=0.8, panzerbrechend=1.2, spreng=1.0, hohlladung=1.4,
                      feuer=0.5, nahkampf=0.4, ramm=0.9),
    # Der Werfer: ein duenner Laster, jeder Treffer zaehlt.
    "werfer": dict(kugel=1.0, panzerbrechend=1.2, spreng=1.2, hohlladung=1.5,
                   feuer=1.0, nahkampf=0.6, ramm=1.0),
    # Der Tragschrauber: dünnes Blech.
    "tragschrauber": dict(kugel=1.0, panzerbrechend=1.2, spreng=1.5, hohlladung=1.5,
                          feuer=1.2, nahkampf=0.8, ramm=1.0, flak=1.0),
    # Der KAMPFHELI (seit 0.34.187): gepanzerte Kanzel und Triebwerke. Seit
    # 0.34.192 trifft ihn in der Luft jede Waffe mit ihrer Art (luft.py) - bis
    # dahin alles als "kugel", und Panzerabwehr kam oben kaum an.
    "kampfheli": dict(kugel=0.4, panzerbrechend=0.9, spreng=0.8, hohlladung=1.1,
                      feuer=0.5, nahkampf=0.2, ramm=0.6, flak=1.0),
    # Der Flakwagen: Laster mit Schild, etwas weniger Blech als der Panzerwagen.
    "flakwagen": dict(kugel=0.5, panzerbrechend=1.3, spreng=0.95, hohlladung=1.7,
                      feuer=0.35, nahkampf=0.2, ramm=0.7),
    # Der Flakpanzer (seit 0.34.203): Blech fast wie der Panzer; der offene
    # Turm laesst Splitter und Feuer etwas mehr durch.
    "flakpanzer": dict(kugel=0.12, panzerbrechend=0.85, spreng=0.5, hohlladung=1.15,
                       feuer=0.2, nahkampf=0.05, ramm=0.4, flak=1.0),
    "jagdpanzer": dict(kugel=0.1, panzerbrechend=0.8, spreng=0.4, hohlladung=1.25,
                       feuer=0.1, nahkampf=0.05, ramm=0.35),
    # Der SCHREITER (seit 0.34.163): Kugeln kratzen, aber mehr als am Panzer;
    # gegen Hohlladung und Panzerbrecher ist er duenner.
    "schreiter": dict(kugel=0.2, panzerbrechend=1.0, spreng=0.6, hohlladung=1.1,   # 1,35 bis 0.34.165
                      feuer=0.2, nahkampf=0.1, ramm=0.5),
    # Die weiteren Mechs (seit 0.34.169): der BRECHER dicker, der GLUTSTAMPFER
    # duenner und gegen Feuer fast dicht, das BOLLWERK wie der SCHREITER (sein
    # Schild rechnet Fahrzeug.schaden_nehmen dazu).
    "brecher": dict(kugel=0.15, panzerbrechend=0.85, spreng=0.5, hohlladung=0.95,
                    feuer=0.2, nahkampf=0.1, ramm=0.45),
    "glutstampfer": dict(kugel=0.25, panzerbrechend=1.1, spreng=0.7, hohlladung=1.2,
                         feuer=0.05, nahkampf=0.12, ramm=0.55),
    "bollwerk": dict(kugel=0.2, panzerbrechend=1.0, spreng=0.6, hohlladung=1.1,
                     feuer=0.2, nahkampf=0.1, ramm=0.5),
}
# Woher ein Treffer kommt: vorn ist das Blech am dicksten, hinten am
# duennsten. Gilt fuer Treffer, die eine Richtung haben (alles ausser
# Feuer); Grenzen in Grad zwischen Fahrtrichtung und Herkunft.
PANZER_SEITEN = dict(vorn=0.75, seite=1.0, hinten=1.4,
                     vorn_bis=50.0, hinten_ab=130.0,
                     ohne=("feuer",))

# EMP-Granate (seit 0.34.65): legt Motor, Lenkung und Waffen jedes
# Fahrzeugs im Kreis still. Kein Schaden, an Figuren nichts.
EMP = dict(radius=130.0, dauer=4.5, funken_takt=0.09)

# Was ein Fahrzeug hinten heraus werfen kann (seit 0.34.65). Der Fahrer
# loest es mit R (Hecknebel) bzw. F (Nagelstreuer) aus - die Tasten, die
# am Steuer sonst nichts tun. Ladungen je Leben des Fahrzeugs.
FAHRZEUG_HILFE = dict(
    hecknebel=dict(ladungen=2, takt=6.0, wolken=3, abstand=26.0, radius=58.0,
                   dauer=9.0, arten=("buggy", "panzerwagen", "panzer")),
    nagelstreuer=dict(ladungen=2, takt=4.0, arten=("buggy", "panzerwagen")),
)
# Das Nagelfeld hinter dem Wagen: Reifen gehen platt (der Wagen wird
# langsam). Ketten stoert es nicht, Wesen auch nicht (Waffenpaket,
# KRAEHENFUESSE: "kein Effekt bei Wesen").
NAEGEL = dict(radius=34.0, dauer=22.0,
              platt_dauer=6.0, platt_tempo=0.5, platt_schaden=30.0,
              ketten=("panzer",), anzahl=16)

FAHRZEUG_WAFFEN = {
    "kanone": dict(
        name="KANONE",
        schaden=150.0,        # bei einem Treffer, dazu die Druckwelle
        flaeche=95.0,         # Druckwelle in der Mitte
        radius=40.0,          # Flaechenschaden (im Paket 34 px)
        tempo=700.0,          # Granate, mit dicker Leuchtspur
        reichweite=900.0,
        geschosse=1,
        takt=2.6,             # Nachladen
        kamera=4.0,
        muendung=2.4,         # Muendungsblitz so viel groesser
        schub=300.0,
    ),
    # Die Kanone des Jagdpanzers (seit 0.34.107): weiter, haerter, langsamer
    # geladen. Seit 0.34.154 ohne Druckwelle und ohne Explosion (gewuenscht):
    # ein harter Treffer, der durch Figuren und leicht gepanzerte Wagen
    # (Kugelanteil in K.PANZERUNG ab `durch_leicht_ab`) hindurchgeht - je
    # Koerper `durch_faktor` weniger, hoechstens `durchschlag` - und an einer
    # Mauer einmal abprallen kann, wenn er flacher als `abprall_winkel` Grad
    # auftrifft, dann mit nur noch `abprall_faktor` des Schadens.
    "jagdkanone": dict(
        name="JAGDKANONE",
        schaden=190.0,
        flaeche=0.0,
        radius=0.0,
        explosion=False,
        schadensart="panzerbrechend",
        durchschlag=3, durch_faktor=0.75, durch_leicht_ab=0.7,
        # Durch sehr leichtes Gelaende (seit 0.34.169, K.WIDERSTAND Stufe 1:
        # Baum, Kaktus) - gewuenscht "wirklich sehr leichtes". Ohne Bremse;
        # der Schaden sinkt je Stamm um `gelaende_faktor` (seit 0.34.172 die
        # Haelfte, gewuenscht: "nicht nur 10%, sondern die Haelfte"). Den Baum
        # selbst faellt sie nicht.
        durch_gelaende=1, gelaende_faktor=0.5,
        abprall=1, abprall_faktor=0.25, abprall_winkel=40.0, abprall_farbe=(255, 214, 140),
        tempo=1800.0,          # 900 -> 1800 seit 0.34.155 (gewuenscht: "deutlich schneller")
        reichweite=1400.0,
        geschosse=1,
        takt=3.4,
        kamera=4.5,
        muendung=2.6,
        schub=240.0,
    ),
    # Hitze der Fahrzeug-MGs (seit 0.34.154, gewuenscht "bei verschiedenen
    # Fahrzeugen unterschiedlich"): nach `schuesse` Schuss am Stueck ist es heiss
    # und schweigt `sperre` s; ohne Feuer kuehlt es nach `warten` s mit `abbau`
    # je Sekunde ab. Nur Ring-MG (stark, die Hauptwaffe des Panzerwagens) und,
    # milder, das Bug-MG des Panzers. Flak, Spule und Kanonen nicht: die feuern
    # ohnehin langsam, und die Flak braucht gegen Flieger langes Feuer.
    # Der SCHREITER (seit 0.34.163): das Zwillings-MG am linken Arm, die
    # Rohre schiessen abwechselnd; wird heiss wie das Bug-MG, haelt aber laenger.
    "mech_mg": dict(
        name="ZWILLINGS-MG",
        hitze=dict(schuesse=120, sperre=3.0, warten=0.4, abbau=0.35),   # rund 8,5 s Dauerfeuer
        schaden=12.0,
        tempo=560.0,
        reichweite=640.0,
        geschosse=1,
        takt=1.0 / 14.0,
        streuung=2.2,
        kamera=0.5,
        muendung=0.8,
        klang="schuss_mech_mg",
    ),
    # ... und der Raketenkasten am rechten: sechs kleine Raketen je Salve
    # (wie das Raketenbuendel, nur ruhiger im Flug). Begrenzt: `magazin`
    # Raketen, alle `nachladen` Sekunden kommt eine wieder dazu.
    "mech_raketen": dict(
        name="RAKETENKASTEN",
        art="rakete",
        schaden=40.0,
        radius=44.0,
        eigen_anteil=0.5,
        tempo=330.0,
        reichweite=850.0,
        flugzeit=3.0,
        streuung=2.5,
        schlingern=6.0,
        schlinger_takt=9.0,
        kamera=1.6,
        bild="minirakete_flug",
        explosion="klein",
        schadensart="hohlladung",
        # Seit 0.34.166 38 statt 55 gegen Blech: eine volle Ladung (12) nahm
        # einem Panzer fast alles (891 von 950), und zwei Mechs vernichteten
        # sich in fuenf Sekunden gegenseitig. Jetzt eine Ladung gegen einen
        # Mech 502 von 750 - das MG muss den Rest machen.
        fahrzeug_schaden=38.0,
        salve=6,
        salve_takt=0.13,
        takt=1.8,             # von Salve zu Salve
        magazin=12,
        nachladen=6.0,
    ),
    # Die Waffen der weiteren Mechs (seit 0.34.169, testweise):
    # BRECHER: Maschinenkanone je Arm - kleine Sprenggranaten, die Panzerung
    # anknacken; je Arm ein Magazin, leer laedt er von selbst nach.
    "mech_maschinenkanone": dict(
        name="MASCHINENKANONE",
        schaden=42.0, flaeche=26.0, radius=24.0, schub=110.0,
        tempo=1000.0, reichweite=900.0, geschosse=1, takt=0.32, streuung=1.0,
        magazin=16, nachladen=4.5,
        kamera=2.2, muendung=1.7,
        explosion_art="einschlag", explosion_groesse=0.7,
    ),
    # GLUTSTAMPFER: die Panzerkanone (Vollgeschoss wie die Jagdkanone, aber
    # kuerzer) und der Flammenwerfer am Arm (wie der der Figur, weiter).
    "mech_panzerkanone": dict(
        name="PANZERKANONE",
        schaden=165.0, flaeche=0.0, radius=0.0, explosion=False,
        schadensart="panzerbrechend",
        durchschlag=2, durch_faktor=0.7, durch_leicht_ab=0.7,
        durch_gelaende=1, gelaende_faktor=0.5,    # wie die Jagdkanone (0.34.172)
        tempo=1500.0, reichweite=1100.0, geschosse=1, takt=3.0, streuung=0.4,
        kamera=4.0, muendung=2.3, schub=200.0,
    ),
    "mech_flamme": dict(
        name="MECH-FLAMMENWERFER",
        flamme=True, schaden=5.0, reichweite=300.0, winkel=26.0,
        takt=0.06, magazin=200, nachladen=6.0,
        streuung=0.0, geschosse=1, tempo=1.0, kamera=0.5, muendung=0.0,
        streifen_takt=0.13, streifen_radius=25.0, streifen_dauer=4.5, streifen_ab=0.45,
        rauch_fressen=1.0,
    ),
    # BOLLWERK: der Flak-Zwilling - Granaten mit Zeitzuender wie die Flak,
    # gegen Flieger und Gruppen am Boden.
    "mech_flak": dict(
        name="FLAK-ZWILLING",
        schaden=22.0, tempo=800.0, reichweite=850.0, geschosse=1, takt=0.3,
        streuung=1.0, kamera=1.4, muendung=1.6, flak=True,
        magazin=24, nachladen=5.0,
    ),
    "bug_mg": dict(
        name="BUG-MG",
        hitze=dict(schuesse=88, sperre=2.5, warten=0.35, abbau=0.3),   # rund 8 s Dauerfeuer
        schaden=13.0,
        tempo=520.0,
        reichweite=620.0,
        geschosse=1,
        takt=1.0 / 11.0,      # rund 11 Schuss je Sekunde
        streuung=2.5,
        kamera=0.6,
    ),
    # Der Vierling des Flakwagens: seit 0.34.118 keine MG-Kugeln mehr, sondern
    # langsam (gut zwei Schuss je Sekunde) abgefeuerte Granaten mit Zeitzuender,
    # die nach der Strecke bis zum Zielpunkt platzen (fahrzeug.Flakgranate,
    # K.FLAK). `schaden` gilt nur fuer die Splitter am Boden.
    "flak_kanone": dict(
        name="FLAK-VIERLING",
        schaden=26.0,
        tempo=780.0,
        reichweite=900.0,
        geschosse=1,
        takt=0.42,
        streuung=0.8,
        kamera=1.6,
        muendung=1.8,
        flak=True,
    ),
    "ring_mg": dict(
        name="RING-MG",
        hitze=dict(schuesse=66, sperre=3.0, warten=0.35, abbau=0.28),  # rund 5,5 s Dauerfeuer
        schaden=11.7,         # seit 0.34.154 (gewuenscht: 10 % weniger), vorher 13
        tempo=520.0,
        reichweite=620.0,
        geschosse=1,
        takt=1.0 / 12.0,
        streuung=2.0,
        kamera=0.6,
    ),
}

# Bots (seit 0.34.18, dustfront/bots.py). Gemeldet: "optionale schwache
# bots ... die gleichmaessig die teams auffuellen und objectives machen und
# versuchen gegner zu eliminieren ... keinen aimbot bzw unfaire Vorteile".
#
# Ein Bot spielt mit genau dem, was ein Mensch hat: er schickt dieselbe
# Eingabe wie ein Gast (Laufrichtung, Mauszeiger, Feuertaste ...), und der
# Gastgeber rechnet sie wie jede andere. Er sieht nur, was in Sichtweite
# und nicht hinter einer Wand oder im Rauch steht, braucht eine Weile, bis
# er reagiert, schwenkt sein Fadenkreuz nicht schneller als eine Hand die
# Maus und zielt erst ungenau, dann besser - nie vorhaltend. Das Spiel
# streut seine Schuesse wie die aller anderen.
BOTS = dict(
    # Der Kampfheli mit Bot (seit 0.34.187, bots._kampfheli_steuern): so viel
    # Abstand haelt er zum Gegner (naeher: rueckwaerts, weiter: vor), keine
    # Raketen auf Menschen naeher als `raketen_ab`, Lenkraketen hoechstens alle
    # `lenk_pause` s, nichts, wo eigene Leute naeher als `freunde_abstand` am
    # Ziel stehen; unter `heim_unter` Leben zurueck zur Basis.
    kampfheli=dict(abstand=(240.0, 480.0), raketen_ab=220.0, lenk_pause=2.5,
                   freunde_abstand=80.0, heim_unter=0.3, ankommen=260.0),
    # Gestaffeltes Denken (seit 0.34.135, gewuenscht: "die Rechenleistung der
    # Bots aufteilen, muss aber fluessig laufen"): ab `staffel` [i][0] Bots
    # denkt jeder nur jeden [i][1]. Schritt (versetzt, mit der ganzen
    # vergangenen Zeit). Dazwischen gilt seine letzte Eingabe weiter -
    # Laufen, Zielen, Gas und Lenkung bleiben am Kaempfer stehen. Bei 120
    # Schritten je s sind das 60 oder 40 Entscheidungen je s und Bot.
    # Seit 0.34.142 (gewuenscht: "die Performance bei Schlacht deutlich
    # verbessern"): ab 30 Bots jeden 4. Schritt (30 Entscheidungen je s - gut
    # unter der Reaktionszeit eines Menschen), ab 100 jeden 6. Gemessen auf
    # FLUSSTAL mit 24 je Seite dachten die Bots 42 Prozent jedes Schritts.
    staffel=((30, 4), (100, 6)),
    # Und wer weiter als `fern_ab` px von jedem Menschen weg ist (weiter als
    # die Bildecke ganz herausgezoomt), denkt nur jeden `fern_jede`. Schritt - ab
    # `fern_ab_bots` Bots, und nur, wenn Menschen mitspielen (seit 0.34.142).
    fern_ab=1200.0, fern_jede=12, fern_ab_bots=16,
    # ... und die Welt rechnet seine Bewegung nur jeden zweiten Schritt, mit
    # der doppelten Zeit (World.schritt).
    fern_halbtakt=True,
    # Denktakt nach Lage (seit 0.34.208, gewuenscht: "die Performance bei
    # extrem vielen Bots verbessern ... die Bots sollen nicht duemmer,
    # eher schlauer werden"). Gilt, wo gestaffelt gedacht wird (ab
    # `staffel`[0][0] Bots) oder die Fernregel greift - kleine Gefechte
    # bleiben, wie sie sind. Wer in Not ist (eine Granate vor den Fuessen,
    # ein Gegner auf `nah` px, beim Ziehen und Aufhelfen, vor weniger als
    # `getroffen_frisch` s getroffen), denkt `brennt_teiler`-mal so oft wie
    # die anderen; wer weder Gegner kennt noch beschossen wird (RUHIG, im
    # Marsch), denkt nur, wenn er ohnehin hinsehen wuerde (bots.ruhig_takt:
    # gestaffelt jeden 16. oder 18. Schritt, fern jeden 24.) - er sieht und
    # entscheidet so oft wie bisher, nur die Schritte dazwischen entfallen.
    # Am Steuer nicht. Dazu Weckreize: ein Treffer, ein neuer Befehl seines
    # Trupps (andere Art, oder sein Ort springt um mehr als `befehl_sprung`
    # px - die Armee schiebt ihre Orte sonst laufend ein wenig), ein
    # Kamerad, der in `kamerad_weite` px faellt, und neue Gegner, die man
    # ihm zuruft, lassen einen ruhigen Bot im naechsten Schritt denken,
    # hinsehen und neu entscheiden; eine Kugel, die vorbeipfeift, auch.
    # Wer nicht ruhig ist, denkt ohnehin alle paar Schritte: ihn wecken nur
    # die Reize in `weckt_immer`, bei den anderen entscheidet er beim
    # naechsten Denken neu. Hoechstens alle `weck_sperre` s.
    denktakt=dict(an=True, brennt_teiler=2, nah=120.0, getroffen_frisch=0.6,
                  weck_sperre=0.4, kamerad_weite=320.0, befehl_sprung=200.0,
                  weckt_immer=("treffer", "kamerad")),
    # Luftziele (seit 0.34.138): ohne Gegner am Boden schiessen Bots auf
    # Tragschrauber und Drohnen bis `luft_weite` px (und Waffenreichweite),
    # suchen alle `luft_takt` s, reagieren `luft_reaktion` s langsamer als
    # auf Bodenziele, feuern in Stoessen (an, aus in s) und verfehlen im
    # Kreis von `luft_fehler` mal dem Zielradius (nicht zu stark).
    luft_weite=560.0, luft_takt=0.3, luft_reaktion=0.4, luft_stoss=(0.6, 0.9),
    luft_fehler=2.2,
    # Der Fehler wandert (seit 0.34.201): alle `luft_fehler_takt` s ein neuer
    # Punkt im Kreis, dorthin gleitet er in `luft_fehler_gleiten` s. Vorher je
    # Schritt neu gewuerfelt - die Figur drehte sich dabei wild hin und her.
    luft_fehler_takt=0.35, luft_fehler_gleiten=0.2,
    # Zielerfassung mit dem Einwegwerfer (seit 0.34.193): ein Bot haelt die
    # rechte Maustaste wie ein Mensch und schiesst erst, wenn sie steht. Ein
    # Fahrzeug am Boden nimmt er nach `erfassen_geduld` s auch ungelenkt; einen
    # Heli in der Luft nie (ungelenkt trifft die Rakete ihn nicht). Auf Helis
    # in der Luft nimmt er sie bis `erfassen_luft_weite` px.
    erfassen_geduld=2.5, erfassen_luft_weite=620.0,
    # So lange (s) geht ein Bot gegen gesehene Fallschirmjaeger in Deckung,
    # nachdem er sie zuletzt sah (seit 0.34.100).
    springer_merken=4.0,
    nummer_ab=100,            # Spielernummern ab hier sind Bots
    auffuellen=(0, 2, 4, 6, 8, 10, 12),   # Regel "bots": 0 = keine
    je_team_hoechstens=8,     # Regeln "bots_t0" ... und "bots_dazu" (seit 0.34.26)
    # Rufnamen wie die Operators in Militaer-Shootern (seit 0.34.34,
    # gemeldet: "eine LANGE Liste von Namen ... so Tags wie Ghost,
    # Chimera"). Nur allgemeine Woerter - Tiere, Wetter, Waffen, Mythen,
    # das Funkalphabet -, keine Namen bestimmter Spielfiguren. Hoechstens
    # zehn Buchstaben, damit "BOT-" davor ueber den Kopf passt.
    namen=(
           "GHOST", "CHIMERA", "REAPER", "VIPER", "WRAITH", "SPECTRE",
           "PHANTOM", "NOMAD", "RONIN", "HAVOC", "RAVEN", "FALCON", "HAWK",
           "EAGLE", "KESTREL", "HARRIER", "OSPREY", "CONDOR", "VULTURE",
           "SHRIKE", "MERLIN", "TALON", "RAPTOR", "COBRA", "MAMBA", "ADDER",
           "ASP", "PYTHON", "KRAIT", "SIDEWINDER", "RATTLER", "SCORPION",
           "TARANTULA", "HORNET", "WASP", "MANTIS", "LOCUST", "JACKAL",
           "HYENA", "COYOTE", "WOLF", "LOBO", "WARG", "DINGO", "BADGER",
           "WOLVERINE", "GRIZZLY", "KODIAK", "BISON", "RHINO", "MAMMOTH",
           "BULL", "RAM", "STAG", "LYNX", "OCELOT", "JAGUAR", "PANTHER",
           "PUMA", "COUGAR", "LEOPARD", "TIGER", "SABRE", "FANG", "CLAW",
           "ORCA", "SHARK", "MAKO", "BARRACUDA", "PIRANHA", "KRAKEN",
           "LEVIATHAN", "HYDRA", "GORGON", "MEDUSA", "CERBERUS", "MINOTAUR",
           "GRIFFIN", "BASILISK", "MANTICORE", "WYVERN", "DRAKE", "WYRM",
           "GOLEM", "TITAN", "ATLAS", "ARES", "ODIN", "THOR", "LOKI",
           "FENRIR", "VALKYRIE", "BANSHEE", "REVENANT", "SHADE", "SHADOW",
           "SPOOK", "ECHO", "CROW", "ROOK", "MAGPIE", "NIGHTJAR", "OWL",
           "KITE", "HERON", "ALBATROSS", "STORM", "THUNDER", "BLITZ",
           "TEMPEST", "CYCLONE", "TYPHOON", "MONSOON", "BLIZZARD",
           "AVALANCHE", "GLACIER", "FROST", "RIME", "SLEET", "HAIL", "EMBER",
           "CINDER", "ASH", "SOOT", "BLAZE", "INFERNO", "PYRO", "SCORCH",
           "FLARE", "NAPALM", "MAGMA", "FLINT", "STEEL", "IRON", "COBALT",
           "CHROME", "TITANIUM", "TUNGSTEN", "CARBON", "ONYX", "OBSIDIAN",
           "GRANITE", "BASALT", "QUARTZ", "SLATE", "GRAVEL", "RUST", "DUST",
           "SANDSTORM", "MIRAGE", "DUNE", "SIROCCO", "RAMPART", "BASTION",
           "BULWARK", "AEGIS", "SENTRY", "WARDEN", "WATCHMAN", "SENTINEL",
           "VANGUARD", "OUTRIDER", "RANGER", "SCOUT", "TRACKER", "HUNTER",
           "STALKER", "PROWLER", "LURKER", "DEADEYE", "BULLSEYE",
           "CROSSHAIR", "TRIGGER", "HAMMER", "ANVIL", "MALLET", "SLEDGE",
           "HATCHET", "CLEAVER", "MACHETE", "DAGGER", "STILETTO", "KUKRI",
           "BAYONET", "SPEAR", "LANCE", "PIKE", "HALBERD", "ARROW", "BOLT",
           "DART", "JAVELIN", "HARPOON", "GRAPPLE", "ANCHOR", "RUDDER",
           "BALLAST", "TORPEDO", "SONAR", "RADAR", "VECTOR", "NEXUS",
           "CIPHER", "ENIGMA", "RIDDLE", "PARADOX", "ZERO", "NULL", "VOID",
           "NADIR", "ZENITH", "APEX", "PRIME", "OMEGA", "ALPHA", "SIGMA",
           "DELTA", "GAMMA", "KAPPA", "THETA", "ZETA", "TANGO", "FOXTROT",
           "BRAVO", "ROMEO", "SIERRA", "VICTOR", "WHISKEY", "XRAY", "YANKEE",
           "ZULU", "KILO", "LIMA", "OSCAR", "HOTEL", "JULIET", "QUEBEC",
           "NOVEMBER", "CHARLIE", "DOZER", "BULLDOZER", "TANK", "BRICK",
           "BOULDER", "CRATER", "MORTAR", "SHRAPNEL", "CORDITE", "SULFUR",
           "NITRO", "THERMITE", "FUSE", "DETONATOR", "BREACHER", "SAPPER",
           "MEDIC", "PADRE", "DOC", "PATCH", "STITCH", "SPLINT", "MAVERICK",
           "ROGUE", "OUTLAW", "BANDIT", "RENEGADE", "MARAUDER", "RAIDER",
           "CORSAIR", "BUCCANEER", "VIKING", "SPARTAN", "TROJAN",
           "CENTURION", "LEGION", "GLADIATOR", "SAMURAI", "SHOGUN",
           "SHINOBI", "KUNAI", "KATANA", "OUTCAST", "EXILE", "PILGRIM",
           "DRIFTER", "WANDERER", "VAGABOND", "HERMIT", "MONK", "PREACHER",
           "DEACON", "BISHOP", "KNIGHT", "JOKER", "JESTER", "ACE", "DEUCE",
           "SPADE", "CHAOS", "ANARCHY", "MAYHEM", "RIOT", "FURY", "WRATH",
           "RAGE", "SPITE", "MALICE", "VENOM", "TOXIN", "PLAGUE", "BLIGHT",
           "HUSK", "GRIM", "DIRGE", "REQUIEM", "ELEGY", "OMEN", "PROPHET",
           "ORACLE", "SAGE", "WARLOCK", "HEX", "SIGIL", "RUNE", "TOTEM",
           "RELIC", "NEON", "LASER", "PLASMA", "ION", "PHOTON", "QUANTUM",
           "FUSION", "ISOTOPE", "URANIUM", "RADIUM", "XENON", "ARGON",
           "KRYPTON", "OZONE", "STATIC", "GLITCH", "BYTE", "PIXEL", "VERTEX",
           "CIRCUIT", "DIODE", "SPARK", "VOLT", "DYNAMO", "TURBINE",
           "PISTON", "GEAR", "COG", "RIVET", "FORGE", "FOUNDRY", "CRUCIBLE",
           "POLARIS", "SIRIUS", "VEGA", "RIGEL", "ORION", "NOVA", "PULSAR",
           "QUASAR", "COMET", "METEOR", "ECLIPSE", "AURORA", "NEBULA",
           "GRAVITY", "HOLLOW", "WIDOW", "SPIDER", "HOUND", "MASTIFF",
           "MONGOOSE", "SKULL", "BONES"),
    takt=0.1,                 # so oft sieht und entscheidet er neu (s)
    # Seit 0.34.168 450 statt 330 (gewuenscht: "die Range von Bots ist
    # problematisch - sie sehen nicht weit und schiessen erst sehr nah"). Ein
    # Mensch sieht mit Zoom bis 640 weit; 330 war genau die halbe Bildbreite.
    sicht=450.0,              # so weit sieht er
    # Bot-Scharfschuetzen schauen durchs Zielfernrohr (seit 0.34.168): mit einer
    # der `waffen` in der Hand, langsamer als `tempo_bis`, sieht er in einem
    # Kegel von `kegel` Grad um seinen Blick bis `sicht` weit und schiesst bis
    # `reichweite`. Was er dort sieht, meldet er dem Trupp wie jeder andere.
    zielfernrohr=dict(waffen=("scharf",), sicht=1000.0, reichweite=950.0, kegel=24.0,
                      tempo_bis=45.0),
    # Anlegen (seit 0.34.169, gemeldet: "die Sniper von den Bots ... viel zu
    # ungenau, probieren gar nicht wirklich zu zielen ... keiner der Shots hat
    # auch nur ansatzweise getroffen"). Gemessen: aus "aus Deckung feuern",
    # "niederhalten" und "angreifen" schossen sie im Laufen ohne Fokus (20 Grad
    # Streuung) und hielten nie vor. Jetzt gilt fuer jede Waffe mit Fokus
    # (fokus_dauer) auf Weite (ab `weite_ab`): kein Schuss unter `schwelle` Fokus; der Schusswunsch
    # bleibt `halten` s stehen, bis der Fokus da ist - aber nur in den
    # Kampfaktionen `aktionen`: in jeder anderen (zum Kameraden, Rauch werfen,
    # Niederhalten ...) verfaellt er sofort, sonst blieb der Retter stehen und
    # legte erst noch an (Szene bergen). Wer sich traut (nicht unterdrueckt,
    # ohne Panik, Stress hoechstens `stress_bis`, kein Kamerad wird gerade
    # geborgen, und zuversichtlich ab Stufe `stufe_ab`, ganz ruhig bis
    # `ruhig_bis` oder ein Draufgaenger),
    # bleibt im Freien stehen, wartet auf `schwelle_mutig` und zielt um
    # `fehler_mutig` genauer (gewuenscht: "20-30% genauer"). Vorhalt: auf
    # laufende Ziele `vorhalt` der Strecke, die sie in der Flugzeit laufen.
    # Niederhalten auf Weite (seit 0.34.169, gemeldet: "die MG-Leute gehen in
    # die Position, wo sie Feuerschutz auf die Position eines Snipers machen
    # koennten, machen es dann aber doch nicht - sie stehen einfach da").
    # Gemessen: jedes Mal "zu weit" - niederhalten fragte die Reichweite fuer
    # gezielte Schuesse (330), der Schuetze stand 400 bis 1000 px weit. Wer
    # niederhaelt, will nicht treffen, sondern Kugeln in die Naehe bringen:
    # so weit darf er dabei schiessen (hoechstens so weit die Kugel fliegt).
    druck_weite=dict(lmg=900.0, minigun=780.0, sturm=440.0, praezision=600.0,
                     repetierer=480.0),
    anlegen=dict(schwelle=0.8, schwelle_mutig=0.97, halten=2.2, fehler_mutig=0.75,
                 stress_bis=0.45, stufe_ab=3, ruhig_bis=0.15, vorhalt=0.85,
                 aktionen=("angreifen", "aus_deckung_feuern", "dauerfeuer", "abwarten",
                           "sektor_halten", "nachsetzen"),
                 # Nur auf Weite (ab `weite_ab` px, so weit sieht er ohne Glas):
                 # gemeldet war der Schuss durchs Zielfernrohr. Naeher schiesst
                 # er wie bisher - in den Trupp-Szenen (bergen, feuerschutz)
                 # brachte jede Aenderung dort den ganzen Ablauf durcheinander.
                 weite_ab=450.0),
    # Seit 0.34.135 um das neue Lauftempo kuerzer (vorher 0.45-0.85): alle
    # laufen 1,3 mal so schnell, ein Gegner steht also kuerzer offen - mit der
    # alten Zeit kam der Feuerschutz kaum noch zum Schuss (test_verhalten).
    reaktion=(0.35, 0.65),    # bis zum ersten Schuss auf ein neues Ziel (s)
    reaktion_hinten=0.35,     # dazu, wenn es von hinten kommt
    dreh=230.0,               # so schnell schwenkt er das Fadenkreuz (Grad/s)
    fehler_start=48.0,        # Zielfehler beim ersten Sehen, auf 250 px (px)
    fehler_min=13.0,          # bestenfalls, nach langem Verfolgen
    fehler_abbau=1.6,         # Sekunden, bis er sich deutlich gefangen hat
    # Der Zielfehler schwankt (seit 0.34.207, gemeldet: Bots schossen "mehrere
    # Salven lang ... immer um einen perfekten Abstand neben" einem laufenden
    # Gegner - "als wuerden sie extra daneben schiessen"). Vorher lag der
    # Zielpunkt immer genau `fehler` weit neben dem Ziel, nur die Richtung
    # wanderte langsam. Jetzt: alle `fehler_takt` s ein neuer Punkt, gleich
    # verteilt in einer Scheibe von `fehler_scheibe` mal dem Fehler (im Mittel
    # so weit daneben wie vorher), dorthin gleitet er in `fehler_gleiten` s.
    fehler_takt=(0.3, 0.6),
    fehler_scheibe=1.85,
    fehler_gleiten=0.18,
    # Aus der Naehe kleiner (seit 0.34.207, gemeldet: Bots "schwingen ihre
    # Waffe von links nach rechts", auch wenn der Gegner direkt hinter ihnen
    # steht): der Fehler wuchs mit der Weite nur bis hinunter auf die Haelfte
    # (`fehler_nah_mass`, vorher 0.5) - auf 40 px waren das 30 bis 50 Grad
    # Ausschlag. Und nie mehr als `fehler_winkel` Grad neben dem Ziel.
    fehler_nah_mass=0.2,
    fehler_winkel=20.0,
    # Schreck (seit 0.34.207, gemeldet: Bots liefen "mit dem Ruecken zum
    # Gegner um eine Ecke ... an ihn ran, machen also nichts"): taucht ein
    # Gegner naeher als `schreck_weite` seitlich oder hinter ihm auf (mehr als
    # `schreck_winkel` Grad), bleibt er `schreck_dauer` s stehen und dreht
    # sich `schreck_dreh` mal so schnell zu ihm herum.
    schreck_weite=260.0, schreck_winkel=70.0, schreck_dauer=0.6, schreck_dreh=2.2,
    # Blickgedaechtnis (seit 0.34.207): wer einen Gegner aus den Augen
    # verloren hat, schaut noch `blick_gedaechtnis` s lang zu dessen letzter
    # Stelle, solange sie hoechstens `blick_erinnern_weite` px weg ist -
    # statt nach `gedaechtnis_taktik` s nur noch in die Laufrichtung.
    blick_gedaechtnis=12.0, blick_erinnern_weite=650.0,
    # Vorhalt mit jeder Waffe, deren Kugel fliegt (seit 0.34.207): vorher nur
    # mit Zielfernrohr auf Weite - auf einen Laeufer quer lagen die Kugeln so
    # immer gleich weit hinter ihm (auf 250 px gut 35 px). Wie gut er die
    # Strecke schaetzt, wuerfelt er mit jedem neuen Fehlerpunkt: so viel
    # (Anteil) der Strecke, die das Ziel in der Flugzeit laeuft.
    vorhalt_schaetzung=(0.1, 0.9),
    feuerstoss=(0.25, 0.6),   # so lange haelt er den Abzug ...
    feuerpause=(0.3, 0.65),   # ... und so lange laesst er los
    # Je Waffe (seit 0.34.38): (Stoss, Pause, so oft steht er still).
    # Gemeldet: "das MG feuert gerade nie laenger als ein paar Schuesse".
    # Kein Wunder - im Dauerfeuer braucht es 1,15 s Anlauf, der Stoss war
    # hoechstens 0,6 s lang. Jetzt haelt er es, wie man ein MG haelt.
    feuer=dict(lmg=((1.8, 3.4), (0.35, 0.7), 1.0),
               sturm=((0.35, 0.9), (0.25, 0.55), 0.5)),
    dauerfeuer=1.7,           # x Stoss, wenn er auf eine Gruppe haelt
    flaeche_weite=95.0,       # so nah beieinander sind Gegner eine Gruppe (px)
    # Seit 0.34.207 0.7 statt 1.6 (gemeldet: Bots "schwingen" die Waffe hin
    # und her) - und nur ueber Gegner, die er gerade sieht.
    flaeche_schwenk=0.7,      # so schnell schwenkt er beim Flaechenfeuer hin und her (1/s)
    # Seit 0.34.212 (gemeldet: "direkt vor Gegnern diesen Schwenk hin und
    # her"): Flaechenfeuer erst ab flaeche_ab px, und der Schwenk hoechstens
    # flaeche_winkel Grad zu jeder Seite.
    flaeche_ab=180.0, flaeche_winkel=12.0,
    # Flieger ohne Front (seit 0.34.214, bots._luft_suchort): so weit
    # wenigstens zum naechsten Suchort, und so lange bleiben sie ueber einem,
    # an dem keiner ist, bevor sie weiterziehen.
    luft_suchen=dict(weg_mindestens=700.0, warten=3.0),
    # Ein Tragschrauber-Bot im Anlauf, der an einem Wagen feststeckt (seit
    # 0.34.214): die Bahn vor ihm muss `bahn` px frei sein, sonst dreht er -
    # zur Seite, deren Bahn `schraeg` Grad schraeg frei ist, und weg vom
    # naechsten Wagen bis `nachbar` px. Steht er trotz Gas `steht_zeit` s
    # unter `steht_unter` px/s, setzt er zurueck und dreht dabei - bis er
    # `zurueck_weg` px geschafft hat, hoechstens `zurueck` s.
    schrauber_frei=dict(bahn=120.0, schraeg=45.0, nachbar=120.0, steht_unter=8.0,
                        steht_zeit=0.8, zurueck=3.0, zurueck_weg=60.0),
    still_beim_schiessen=0.45,  # so oft bleibt er beim Schiessen stehen
    gehoer=460.0,             # Schuesse in dieser Entfernung hoert er
    gehoer_knall=820.0,       # Explosionen (seit 0.34.38)
    schritte=(150.0, 70.0),   # Schritte eines Gegners hoert er so weit: rennt er / geht er
    schritte_tempo=(95.0 * BEWEGUNG["lauf"], 25.0 * BEWEGUNG["lauf"]),   # ab so viel Tempo rennt / geht einer (px/s)
    schritte_wand=0.6,        # durch eine Wand nur so weit davon
    lagebild=6.0,             # so lange behaelt er einen gehoerten Ort im Kopf (s)
    granate_sieht=260.0,      # eine liegende Granate bemerkt er so weit (seit 0.34.38)
    # Aus der Deckung schiessen (seit 0.34.43): drin warten, herauslehnen,
    # ein Feuerstoss, zurueck.
    lehnen_versatz=(16.0, 22.0, 28.0, 36.0),   # so weit neben der Deckung lehnt er sich heraus
    lehnen_weite=48.0,        # so weit weg von seiner Deckung gilt er noch als darin
    lehnen_warten=(0.6, 1.5),  # so lange bleibt er drin, mal (1 + Stress) (s)
    schutz_warten=0.35,       # x lehnen_warten beim Feuerschutz fuer einen Retter (0.34.54)
    schutz_pause=0.4,         # x Pause zwischen zwei Stoessen dabei
    schutz_fremd=120.0,       # ... und so weit weg von den eigenen Leuten (px)
    schutz_hoeren=2.0,        # so frisch muss ein gehoerter Schuss sein, damit er dorthin niederhaelt (s)
    blick_gefahr_nah=30.0,    # naeher als so viel: nicht zur Gefahr schauen, der Winkel springt sonst (px, 0.34.55)
    # Seit 0.34.212 (gemeldet: "Bots laufen auf Gegner zu, waehrend sie von
    # ihnen weggedreht sind"): ist ein bekannter Gegner naeher als
    # blick_naechster px und naeher als dieser Anteil des zuletzt gesehenen,
    # schaut er zu ihm.
    blick_naechster=450.0, blick_naechster_anteil=0.6,
    lauf_blick_ruhe=0.4,      # so lange muss er in eine Richtung gehen, bevor er dorthin schaut (s, 0.34.55)
    lauf_blick_winkel=35.0,   # ... und so viel darf sie dabei schwanken (Grad)
    kehrt_winkel=150.0,       # weiter herum dreht er sich zurueck, wie er gekommen ist (Grad, 0.34.58)
    drall_zeit=3.0,           # ... gemerkt wird, wohin er sich drehte, so lange (s)
    drall_bremse=160.0,       # ohne Gegner nicht weiter herum als so viel (Drall, Grad; seit 0.34.91)
    blick_linie_weit=110.0,   # ohne Kontakt in Richtung der Linie schauen, solange er nicht weiter davon weg geht (Grad)
    rauch_laufen=3.0,         # so lange geht er hoechstens zu einer Stelle, von der er Rauch werfen kann (s, 0.34.55)
    rauch_pause=8.0,          # ... findet er keine, laesst er den Rauch so lange (s)
    lehnen_raus=2.2,          # laenger bleibt er nicht draussen (s)
    ecke_radien=(14.0, 28.0, 42.0, 56.0, 70.0),   # Panik in Deckung: so weit sucht er eine Ecke
    # Volle Deckung vor halber (seit 0.34.46), in Pixeln Weg, die sie wert ist:
    deckung_wand=70.0,        # eine Mauer statt eines Fasses
    deckung_flanke_winkel=25.0,   # so weit seitlich darf der Gegner stehen ...
    deckung_flanke=80.0,      # ... sonst kostet es das, je Seite
    # Mehr als eine offene Flanke: am Mauerende sitzt er lieber als in der
    # Mitte, von wo aus er nicht schiessen kann.
    deckung_ecke=90.0,        # von hier aus kann er sich herauslehnen (Mauerende)
    deckung_belegt=20.0,      # so nah sitzt schon ein Kamerad ...
    deckung_belegt_strafe=60.0,   # ... und das kostet es
    deckung_trupp_weg=1.5,    # je Pixel weiter weg vom Trupp als K.TRUPP["zusammen"] (0.34.50)
    # Nie von der Flanke (seit 0.34.50):
    schuetze_merken=3.0,      # so lange weiss er, wer ihn getroffen hat (s)
    schuetze_bonus=260.0,     # so viel lieber nimmt er den, der auf ihn schiesst (px)
    flanke_spanne=80.0,       # stehen die Gegner weiter auseinander (Grad), ist er flankiert
    umstell_radien=(40.0, 80.0, 120.0, 160.0),   # so weit sucht er einen Platz, von dem aus alle vor ihm sind
    vorn_frei=56.0,           # so weit vor ihm muss frei sein, sonst kein Schuss, kein Wurf
    kamerad_linie=16.0,       # so nah an der Schusslinie steht ein Kamerad: nicht schiessen (px)
    # Seit 0.34.48: in Deckung ist nur, wer dicht dahinter steht.
    deckung_dicht=40.0,       # so nah vor ihm muss das Hindernis stehen
    deckung_mindest=0.6,      # x Wunschabstand der Waffe: naeher am Gegner ist eine Deckung zu nah ...
    deckung_zu_nah=1.5,       # ... und kostet je Pixel so viel
    wechsel_weg=(60.0, 300.0, 12.0),   # Panik: von - bis - in Schritten sucht er eine bessere Deckung
    wechsel_weiter=40.0,      # ... die so viel weiter vom Gegner weg ist
    granate_abstand=30.0,     # so weit ueber ihren Radius hinaus rennt er
    # So lange gilt ein Gegner als im Kampf bekannt. Seit 0.34.80 ist er
    # danach nicht mehr vergessen (gemeldet: "Bots vergessen Gegner sehr
    # sehr schnell, was absolut unrealistisch ist"), sondern eine Spur,
    # die er vorsichtig prueft (spur_...). Laenger als 4 s hielt er sich
    # beim Bergen zu lange im Freien auf (tests/test_verhalten.py bergen).
    gedaechtnis=4.0,          # so lange sucht er dort, wo er einen zuletzt sah
    # Die letzten Stellen verschwundener Gegner (seit 0.34.80): erst
    # vorsichtig nachsehen, dann vergessen. Geprueft heisst: so nah dran,
    # oder in dieser Weite mit freier Sicht darauf. Was ein Kamerad
    # geprueft hat, gilt fuer alle in dieser Naehe.
    spur_dauer=45.0,          # so lange bleibt eine Spur offen (s)
    spur_nah=50.0,            # so nah heran, dann ist sie geprueft (px)
    spur_blick=160.0,         # ... oder so nah mit freier Sicht darauf
    spur_tempo=0.55,          # vorsichtig: so viel vom Lauftempo (bei Mut 0)
    spur_draufgaenger=0.8,    # ab so viel Mut geht er im vollen Tempo
    spur_zusammen=80.0,       # zwei Spuren so nah: eine
    spur_hoechstens=4,        # so viele merkt er sich
    # Peilung (seit 0.34.164, gemeldet: "Bots finden nicht heraus, wo ein
    # Sniper ist ... sie sollen die ungefaehre Richtung wissen, wo Kugeln
    # herkommen, und Patrouillen dahin schicken"). Trifft eine Kugel einen Bot
    # oder pfeift knapp vorbei, schaetzen er und die Kameraden in `zeugen` px
    # (mit Sicht, oder im selben Trupp), woher sie kam: die Richtung auf
    # `fehler_grad` genau, die Weite auf `weite_fehler` (Anteil). Die Stelle
    # wird eine Spur, die der Trupp vorsichtig untersucht. Solange eine Peilung nicht aelter als `dauer` s ist und der
    # Liegende in `bedrohung` px von ihr liegt, ist das Bergen gefaehrlich -
    # dann suchen sie lieber den Schuetzen. Naeher als `ab` px peilt keiner:
    # den sieht man. Je Opfer hoechstens alle `sperre` s.
    peilung=dict(fehler_grad=9.0, weite_fehler=0.3, zeugen=380.0,
                 dauer=14.0, bedrohung=1500.0, ab=200.0, sperre=1.0, hoechstens=4,
                 # Mehrere Peilungen naeher als `zusammen` px: eine Stelle (ihr
                 # Mittel). Ist dort keiner, geht die Suche in Schritten von
                 # `weiter` px die Linie entlang, bis `weiter_anteil` der
                 # geschaetzten Weite dahinter.
                 zusammen=320.0, weiter=200.0, weiter_anteil=0.7,
                 tempo=0.85,              # so viel vom Lauftempo auf einer Peilspur (mindestens)
                 # Laute Waffen hoert man weiter als `gehoer` - so weit (px). Wer
                 # nur den Knall hoert, kennt die Richtung auf `knall_grad` genau,
                 # die Weite auf `knall_weite` (Anteil).
                 laut=dict(scharf=1600.0, panzerbuechse=1400.0, praezision=900.0),
                 knall_grad=14.0, knall_weite=0.45,
                 # Vorruecken auf einen gepeilten Schuetzen (seit 0.34.168, gewuenscht:
                 # "nicht straight in die Shots"): in Spruengen von Deckung zu Deckung,
                 # je `sprung` px weit (innerhalb `sprung_kegel` Grad der Richtung),
                 # dort `sprung_warten` s. Wer gar keine Deckung findet, rueckt
                 # hoechstens `sprung_offen` px offen vor. Draufgaenger und Uebermuetige
                 # (Zuversicht ab `uebermut_ab`) gehen geradeaus.
                 sprung=(80.0, 190.0), sprung_kegel=60.0, sprung_warten=(0.5, 1.2),
                 sprung_offen=110.0, uebermut_ab=0.75,
                 # Feuer auf einen gepeilten Schuetzen (seit 0.34.168): ab `genau_ab`
                 # Peilungen derselben Linie auf die Stelle, sonst in die Richtung hin
                 # und her (`schwenk_grad`, `schwenk_takt` 1/s). Aus der Deckung, in
                 # Stoessen: raus `stoss` s, drin `warten` s - bei mehreren vermuteten
                 # Schuetzen kuerzer heraus und laenger drin (`*_viele`).
                 genau_ab=2, schwenk_grad=11.0, schwenk_takt=1.4,
                 stoss=(0.45, 0.9), warten=(0.6, 1.2),
                 stoss_viele=(0.2, 0.35), warten_viele=(1.5, 2.6)),
    erinnerung=20.0,          # so lange weiss er noch, wo einer stand - fuers Bergen (0.34.50)
    wunschabstand=dict(repetierer=230.0, sturm=200.0, lmg=240.0,
                       schrot=105.0, scharf=320.0,
                       # Aus dem Waffenpaket (seit 0.34.62) - fuer Bots, denen
                       # der Testmodus eine davon gibt (siehe `waffen`).
                       revolver=230.0, zwillinge=170.0, mp=150.0,
                       praezision=330.0, unterhebel=230.0,
                       # 0.34.143: 300 statt 380 - er hielt sich ausserhalb seiner eigenen
                       # Schussweite (reichweite, 330) und schoss darum kaum.
                       panzerbuechse=300.0,
                       doppelflinte=110.0, autoschrot=130.0, minigun=220.0,
                       # Seit 0.34.70: alle uebrigen Waffen, die ein Bot im
                       # Testmodus (spaeter: in seiner Klasse) bekommen kann.
                       granatwerfer=240.0, einwegwerfer=300.0, raketenbuendel=220.0,
                       bolzer=26.0, nagler=200.0, hammer=24.0, schockstab=22.0,
                       schlagring=16.0, kettensaege=20.0, wurfmesser=18.0, speer=44.0,
                       spule=330.0, kettenblitz=200.0, spiegellaser=260.0,
                       kugelblitz=240.0, flammenwerfer=190.0),   # 0.34.143: Flamme 150 statt 130; 0.34.155: 270
    # Wer ein MG hat, schiesst damit (seit 0.34.38): so viele Pixel
    # Abstand nimmt er hin, bevor er lieber die andere Waffe nimmt. Vorher
    # nahm der MG-Schuetze auf mittlere Weite das Sturmgewehr.
    waffe_vorzug=dict(lmg=90.0),
    # 0.34.168 versucht: mit der Sicht weiter (Gewehre 430 bis 460). Dann hielt
    # die Deckung des Trupps nicht mehr (tests/test_verhalten.py bergen und
    # feuerschutz: am Ende einer Mauer offen, kein Feuerschutz mehr) - die ist
    # auf diese Weiten abgestimmt. Weiter schiessen vorerst nur der
    # Scharfschuetze durchs Glas (zielfernrohr) und das Feuer auf gepeilte
    # Schuetzen (bot_goap.tun_peilfeuer).
    reichweite=dict(repetierer=330.0, sturm=320.0, lmg=330.0,
                    schrot=185.0, scharf=330.0,
                    revolver=330.0, zwillinge=280.0, mp=260.0, praezision=330.0,
                    unterhebel=330.0, panzerbuechse=330.0, doppelflinte=170.0,
                    autoschrot=190.0, minigun=330.0,
                    granatwerfer=300.0, einwegwerfer=330.0, raketenbuendel=300.0,
                    bolzer=44.0, nagler=300.0, hammer=40.0, schockstab=36.0,
                    schlagring=26.0, kettensaege=32.0, wurfmesser=26.0, speer=62.0,
                    spule=330.0, kettenblitz=300.0, spiegellaser=330.0,
                    kugelblitz=330.0, flammenwerfer=255.0),
    # Womit ein Bot kaempfen kann (seit 0.34.70): alles ausser Wurf und C4,
    # die gehen ueber den Wurf (_werfen).
    kampf_arten=("schuss", "werfer", "rakete", "strahl", "kette", "kugel", "flamme",
                 "nahkampf"),
    # Seit 0.34.70: wovor er sich in Acht nimmt, und wie weit.
    gefahr_rand=12.0,         # so weit um Feuer, Gas und Fallen haelt er Abstand
    # Seit 0.34.80: liegt Feuer (Gas, eine Falle ...) auf dem Weg, geht er
    # aussen herum, statt hinein- und rueckwaerts wieder hinauszulaufen
    # (gemeldet). So weit voraus schaut er, so lange bleibt er bei der
    # gewaehlten Seite.
    gefahr_umweg_vor=110.0,
    # Feuerschutz beim Bergen (seit 0.34.80): so viel Pixel "naeher" zaehlt
    # ein Gegner mit freier Linie auf den Retter.
    schutz_retter_linie=250.0,
    gefahr_umweg_seite=2.5,
    gefahr_takt=0.15,         # so oft schaut er nach (s)
    spule_loslassen=0.92,     # bei so viel Ladung laesst er los
    spule_fehler=0.3,         # x Zielfehler, waehrend er die Spule laedt (seit 0.34.91)
    # Ruhig zielen (seit 0.34.143, gemeldet: "Bots mit der Panzerbuechse
    # brauchen extrem lang zum Schiessen, wechseln sehr oft den Punkt, auf
    # den sie bei diesem Fahrzeug zielen"): x Zielfehler fuer langsame
    # Einzelschuesse mit Laser - der wanderte sichtbar ums Ziel. Sitzt der
    # Gegner in einem Fahrzeug, zielt er auf dessen Mitte.
    ruhig_zielen=dict(panzerbuechse=0.35),
    # Bots am Steuer (seit 0.34.71, nur wem der Testmodus es erlaubt -
    # im Gefecht fahren Bots weiter nicht, so gemeldet).
    fahren=dict(
        # Seit 0.34.138: wer in einem Wagen ohne Waffe sitzt (Buggy, Krad), jagt
        # keinen Gegner; kommt einer naeher als `unbewaffnet_aussteigen` px,
        # steigt er aus und sucht `unbewaffnet_pause` s lang keinen Wagen.
        unbewaffnet_aussteigen=300.0, unbewaffnet_pause=25.0,
        # Krad zu zweit (seit 0.34.143, gewuenscht: "Bots mit dem Krad sollen
        # oefter zu zweit umherfahren, wobei das um den Gegner Herumfahren
        # wieder Sinn macht, weil der Beifahrer dann schiesst"). Sitzt einer im
        # Beiwagen, kreist der Fahrer in `krad_kreis` px um den Gegner, den
        # Beiwagen zu ihm hin, und zielt dabei `krad_kreis_schritt` Grad voraus.
        # Allein wartet er nach dem Aufsitzen bis `krad_warten` s auf einen
        # Kameraden ohne Aufgabe, der hoechstens `krad_warten_weite` px weg ist.
        krad_kreis=170.0, krad_kreis_schritt=45.0, krad_warten=4.0, krad_warten_weite=320.0,
        # Vorausschauend ausweichen (seit 0.34.138): ab `ausweichen_ab` px bis
        # zum Wegpunkt prueft er die Spur vor sich - so weit, wie er in
        # `ausweichen_zeit` s faehrt (zwischen min und max px) - und weicht in
        # diesen Winkeln aus; ist alles zu, faehrt er mit `ausweichen_gas`
        # weiter. Je Wagen hoechstens alle `ausweichen_takt` s neu gerechnet.
        # Steht in `ausweichen_nah` px vor der Nase etwas und ist er langsamer als
        # `ausweichen_rueck_tempo`, setzt er `ausweichen_rueck_zeit` s zurueck;
        # eine gewaehlte Seite haelt er `ausweichen_seite_halten` s.
        ausweichen_ab=20.0, ausweichen_zeit=0.9, ausweichen_min=40.0, ausweichen_max=220.0,
        ausweichen_winkel=(20.0, 40.0, 65.0, 90.0), ausweichen_gas=0.35, ausweichen_takt=0.12,
        ausweichen_nah=26.0, ausweichen_rueck_tempo=60.0, ausweichen_rueck_zeit=0.7,
        ausweichen_rueck_gas=0.7, ausweichen_seite_halten=2.0,
        # Wegpunkt dicht daneben (unter `ausweichen_ab`), mehr als `wand_rueck_winkel` Grad neben
        # der Nase, die an einer Wand steht, `wand_zeit` s lang langsamer als `wand_tempo` px/s und
        # um weniger als `wand_drehung` Grad gedreht: zurueck, bis vor der Nase Platz ist
        # (hoechstens `wand_rueck_max` s).
        # Kolonne (seit 0.34.140): faehrt ein besetzter Wagen vor ihm auf seiner Spur (seitlich
        # weniger als beide halben Breiten plus `kolonne_seite`), bleibt er `kolonne_abstand` px
        # dahinter und gibt erst auf `kolonne_auflauf` px mehr wieder Vollgas; steht der
        # Vordermann (unter `kolonne_steht` px/s), wartet er hoechstens `kolonne_warten` s.
        # Kommt er entgegen (mehr als `kolonne_gegen` px/s), halten sich beide `kolonne_rechts` Grad rechts.
        kolonne_abstand=34.0, kolonne_seite=10.0, kolonne_auflauf=70.0, kolonne_steht=12.0,
        kolonne_warten=4.0, kolonne_gegen=25.0, kolonne_rechts=28.0,
        kolonne_bremsweg=0.45,    # so viele Sekunden Annaeherung gehen zusaetzlich auf den Abstand
        kolonne_gleich=0.5,       # cos des Winkels zwischen beiden Nasen: darueber gleiche Richtung, unter minus entgegen
        wand_rueck_winkel=45.0, wand_tempo=20.0, wand_zeit=0.6, wand_drehung=4.0, wand_rueck_max=1.0,
        abstand=dict(panzer=300.0, panzerwagen=200.0, buggy=0.0, krad=0.0, flakwagen=260.0, flakpanzer=280.0,
                     jagdpanzer=520.0, spulenwagen=230.0, schreiter=260.0,  # so weit bleibt er stehen
                     brecher=380.0, glutstampfer=150.0, bollwerk=300.0),
        suchen=700.0,         # so weit sucht ein Fahrer ohne Fahrzeug nach einem
        # Seit 0.34.95 faehrt er nach einem eigenen Wegenetz: nur Kacheln,
        # um die so viele Kacheln frei sind (wege.Fahrwegenetz), und er
        # zielt so viele Kacheln voraus, wie die Strecke gerade frei ist.
        weg_rand=1,
        weg_voraus=4,
        # Der Panzer nimmt ein Fahrzeug so viel lieber als einen Fussgaenger
        # (seit 0.34.96, in Pixeln Abstand).
        panzer_blech_vorzug=900.0,
        nah_rueckwaerts=70.0,     # naeher liegt ein Wegpunkt hinter ihm: rueckwaerts hin
        mg_winkel=10.0,
        steckt_nach=1.2,      # so lange ohne Fahrt, dann setzt er zurueck
        steckt_drehung=15.0,  # Grad: wer weniger dreht (hin und her wackelt), kommt nicht vom Fleck
        zurueck=1.0,          # so lange
        raus_unter=0.15,      # unter so viel Leben ueberlegt er, auszusteigen (seit 0.34.135 nicht immer):
        wrack_bleiben=0.35,   # ... so oft bleibt er drin bis zum Schluss
        wrack_fliehen=0.35,   # ... so oft steigt er aus und laeuft weg (sonst: aus und in Stellung)
        wrack_flucht_zeit=7.0,
        wrack_meiden=0.25,    # einen Wagen mit weniger Leben nimmt kein Bot
        fehler=14.0,          # Zielfehler am Ziel (px)
        # Aus Turm und Ring sieht man weiter als zu Fuss (330): die Kanone
        # reicht 900, und ein Panzer, der seine Gegner nicht sieht, ist nur
        # ein Hindernis (gemessen: Gegner auf 730 px blieben ungesehen).
        # Seit 0.34.212 hoechstens so weit wie ein Spieler im selben Fahrzeug
        # (bots.sicht_wie_spieler: halbe Bildbreite bis zum Nebel, 560 px; im
        # Heli, Tragschrauber und Funkwagen nach K.ZOOM fahrzeug weiter) - gemeldet: "die Sichtweite von
        # Bots in Fahrzeugen scheint extrem gross". Hier gilt das Kleinere.
        sicht=dict(panzer=720.0, panzerwagen=560.0, buggy=380.0, krad=380.0, flakwagen=560.0, flakpanzer=620.0,
                   jagdpanzer=900.0, spulenwagen=440.0, trosswagen=380.0, funkwagen=380.0, schreiter=720.0,
                   brecher=720.0, glutstampfer=640.0, bollwerk=720.0,
                   werfer=380.0, tragschrauber=520.0, kampfheli=620.0),   # seit 0.34.131 fahren Bots alle
        # Seit 0.34.84 (gemeldet nach einer grossen Fahrzeugschlacht):
        # Liegt das Ziel hinter ihm und weiter weg als das, wendet er
        # vorwaerts, statt die ganze Strecke rueckwaerts zu fahren.
        wenden_ab=140.0,
        # Wenden zur freien Seite (seit 0.34.195): ist auf der Seite, zu der er
        # einschlagen will, schraeg und quer voraus auf `wenden_pruef` px (etwa
        # ein Wendekreis) kein Platz, die andere aber frei, wendet er
        # andersherum - und bleibt
        # `wenden_halten` s bei der Seite (gesehen: ein Munitionstross wendete
        # mit der Nase in eine Hauswand und kam nicht mehr los).
        # Auch bei einer scharfen Kurve ab `wenden_scharf` Grad (dort schwenkte
        # die Nase sonst in die Wand).
        wenden_pruef=150.0, wenden_halten=2.5, wenden_scharf=75.0,
        # Gehalten wird die Seite nur, solange das Ziel weiter als das hinter
        # ihm liegt (dort springt `ab` beim Drehen durch 180 Grad) - liegt es
        # klar auf der anderen Seite, entscheidet er neu (seit 0.34.195).
        wenden_halten_ab=135.0,
        panzer_drehen_ab=35.0,    # so schief: der Panzer dreht erst (fast) auf der Stelle
        panzer_drehen_gas=0.3,    # ... und rollt dabei so langsam mit
        # Die Kanone ist explosiv: feuern, wenn der Einschlag so nah am Ziel
        # liegt (x Splash-Radius), statt auf 5 Grad genau zu warten - und
        # auf einen, der eben hinter Deckung verschwand, solange die
        # Granate bis dicht an ihn herankommt.
        splash_anteil=0.6,
        verdeckt_merken=3.0,      # so frisch muss die letzte Sicht sein (s)
        # Zielwechsel im Fahrzeug: je Grad, den Turm/Wanne sich drehen
        # muessten, zaehlt ein Gegner so viel Pixel weiter weg.
        dreh_kosten=2.5,
        # Bug-MG: steht der Panzer, dreht er die Wanne zum Gegner.
        mg_ausrichten=True,
        # Zum Einsteigen geht er an die Seite (beim Panzerwagen reicht die
        # Front ueber den Einstiegsradius hinaus) - und das auch, wenn er
        # einen Gegner sieht, solange der Wagen so nah ist.
        einstieg_seite=10.0,      # so weit neben der Wanne
        einstieg_trotz_feind=320.0,
        einstieg_feind_nah=140.0, # ... ausser ein Gegner steht naeher als das
        # Schutz fuer Liegende (nicht im Buggy): zwischen einen liegenden
        # Kameraden und den Gegner fahren, wenn das nicht weit ist.
        schutz_weite=380.0,       # so weit faehrt er dafuer hoechstens
        schutz_vor=70.0,          # so weit vor dem Liegenden haelt er
        schutz_leben=0.4,         # nur mit mehr als so viel Leben des Wagens
    ),
    # Woraus ein Bot sein Loadout zieht (seit 0.34.62). Nur die alten fuenf:
    # mit Zweithand, Doppellauf, Bogen oder Einwegrohr kann die KI noch
    # nicht umgehen - und ein Bot mit einem Granatwerfer, den er nie
    # benutzt, waere nur ein Bot mit einer Waffe weniger.
    waffen=("repetierer", "sturm", "schrot", "scharf", "lmg"),
    # Wie oft eine davon gezogen wird (seit 0.34.94, Vorgabe 1): das MG nur
    # selten - gewuenscht, ein Trupp voller MGs sah nicht gut aus.
    waffen_gewicht=dict(lmg=0.1),
    # Mehr Vielfalt im Gefecht (seit 0.34.95, gewuenscht): so oft wird eine
    # gezogene Waffe gegen eine verwandte getauscht. Nur in echten Runden -
    # im Testmodus nur, wenn es eingeschaltet ist (BOTS: VIELE WAFFEN):
    # die Szenen in tests/test_verhalten.py rechnen mit den fuenf.
    vielfalt=0.45,
    varianten=dict(
        sturm=("mp", "unterhebel", "zwillinge"),
        repetierer=("unterhebel", "revolver", "praezision"),
        schrot=("autoschrot", "doppelflinte"),
        scharf=("praezision", "bolzer"),
        lmg=("minigun",),
    ),
    # Seltene Waffen (seit 0.34.143, gewuenscht: "hin und wieder selten mal
    # einen Bot mit einem Raketenwerfer oder Flammenwerfer"): so oft wird -
    # wie `vielfalt` nur in echten Runden - die zweite Waffe gegen eine davon
    # getauscht. Das Grundsaetzliche bleibt: die erste ist immer eine der fuenf.
    selten=0.1,
    selten_waffen=("raketenbuendel", "flammenwerfer", "granatwerfer", "einwegwerfer"),
    # Andere Wurfwaffen (seit 0.34.143, gewuenscht: "mehr verschiedene
    # Granaten, nicht immer nur die Standardgranate"): so oft statt der
    # Granate eine aus `wurf_andere` - ebenso nur in echten Runden.
    wurf_vielfalt=0.45,
    wurf_andere=("molotov", "blend", "gas", "kuller", "haftladung"),
    # Panzerjaeger (seit 0.34.95): gibt es in der Runde Fahrzeuge, traegt
    # ein Teil der Bots Panzerbuechse und Raketen. Wer es wird, entscheidet
    # die Zahl, nicht der Zufall: je Mannschaft so viele, wie fehlen.
    # Seit 0.34.96 viel seltener (gemeldet: "viel zu viele mit
    # Panzerbuechse") und meist mit Raketen: eine Panzerabwehrwaffe (der
    # Reihe nach aus `waffen`, nach Spielernummer) und eine gewoehnliche.
    panzerjaeger=dict(waffen=("raketenbuendel", "einwegwerfer", "raketenbuendel", "panzerbuechse"),
                      je_team=1, je_bots=8),
    # Waffenwahl gegen Fahrzeuge (seit 0.34.95, bots._beste_waffe): so viel
    # lieber nimmt er dann eine Panzerabwehrwaffe, und so viel weniger
    # gern die Einwegrakete gegen Figuren (in Pixeln Wunschabstand).
    panzerabwehr=dict(vorzug=400.0, einweg_sparen=500.0),
    nahkampf_ab=34.0,         # so nah, dann schlaegt er mit dem Brecheisen
    wurf_pause=(10.0, 18.0),  # zwischen zwei Wuerfen
    wurf_weite=(90.0, 230.0),
    wurf_winkel=8.0,          # so genau muss er zum Ziel schauen, bevor er wirft (Grad, 0.34.52)
    wurf_warten=1.0,          # ... hoechstens so lange wartet er darauf (s)
    wurf_breite=6.0,          # so viel Platz braucht eine Granate neben ihrer Bahn (px, 0.34.52)
    rauch_vor=18.0,           # Rauch liegt so weit vor dem Liegenden (zum Gegner hin, seit 0.34.46)
    # Seit 0.34.26: eine Granate je Leben, keine Medkits, nichts aufheben,
    # immer begrenzte Munition - ist alles weg, geht er in den Nahkampf.
    wurf_arten=("granate",),  # daraus wird seine eine Wurfwaffe gewuerfelt
    wuerfe_je_leben=1,
    vorrat_anteil=1.0,        # x der Reserve aus MUNITION["vorrat"]
    # Deckung (seit 0.34.26): zum Nachladen immer, angeschlagen kurz.
    deckung_leben=40.0,       # darunter, und gerade getroffen: weg aus der Linie
    deckung_zeit=2.5,         # so lange bleibt er dann versteckt ...
    deckung_pause=7.0,        # ... und so lange danach nicht wieder
    deckung_radien=(40.0, 70.0, 105.0, 150.0, 200.0),  # so weit sucht er, naechste zuerst
    # ── Funk (seit 0.34.27, bottaktik.py). Kurz vor einer Aktion sagt der
    # Bot an, was er vorhat - als Untertitel ueber ihm, mit Mannschaften
    # nur fuer die eigene. Je Anlass mehrere Saetze, damit es nicht wie
    # ein Automat klingt.
    funk=dict(
        kontakt=("KONTAKT!", "FEIND GESICHTET!", "DA VORNE!"),
        flanke=("ICH FLANKIERE!", "GEHE AUSSEN HERUM!", "ICH NEHME DIE FLANKE!"),
        druck=("HALTE IHN UNTEN!", "NIEDERHALTEN!", "BLEIB IN DECKUNG, DU!"),
        peilfeuer=("FEUER AUF DIE STELLE!", "IN DIE RICHTUNG!", "DECKT DIE LINIE!"),
        glas=("ZIEL IM GLAS!", "SEHE EINEN, WEIT DRAUSSEN!", "IM ZIELFERNROHR!"),
        feuerschutz=("FEUERSCHUTZ!", "ICH DECKE DICH!", "GEH, ICH HAB IHN!"),
        nachladen=("NACHLADEN!", "LADE NACH - DECKT MICH!"),
        granate=("GRANATE!", "GRANATE RAUS!"),
        sammeln=("SAMMELN AM EINGANG!", "STAPELN - AUF MEIN ZEICHEN!"),
        bereit=("BEREIT!", "IN POSITION!"),
        rein=("REIN, REIN, REIN!", "LOS, STÜRMEN!"),
        getroffen=("BIN GETROFFEN!", "MUSS IN DECKUNG!"),
        beschuss=("UNTER BESCHUSS!", "KOPF RUNTER!"),
        peilung=("SCHÜTZE DA DRÜBEN!", "DAS KAM VON DORT!", "SCHARFSCHÜTZE!"),
        leer=("KEINE MUNITION!", "NUR NOCH DAS EISEN!"),
        helfen=("ICH HOLE DICH!", "HALT DURCH!"),
        kreis=("ZUM KREIS!", "NEHMT DEN KREIS!"),
        # Seit 0.34.38: was er sagt, wenn das Innenleben ueberhand nimmt.
        granate_weg=("GRANATE! WEG HIER!", "IN DECKUNG!"),
        panik=("ICH BIN RAUS!", "WEG HIER!", "DAS SIND ZU VIELE!"),
        uebermut=("ICH HAB IHN!", "DER IST FÄLLIG!", "HINTERHER!"),
        gruppe=("DA SIND MEHRERE!", "GANZE GRUPPE!", "HALTET DRAUF!"),
        gehoert=("DA WAR WAS!", "HÖRT IHR DAS?"),
        # Seit 0.34.96 aus dem Fahrzeug: daran haengt das Funkgeraet.
        fahrzeug_kontakt=("ZIEL ERFASST!", "FEINDKONTAKT, FEUER FREI!"),
        fahrzeug_getroffen=("WIR WERDEN BESCHOSSEN!", "TREFFER AM BLECH!"),
        fahrzeug_vor=("RÜCKEN VOR!", "FAHREN ZUR FRONT!"),
        absetzen=("ABSITZEN, ABSITZEN!", "ALLE RAUS!"),
    ),
    # Seit 0.34.43 aus (gemeldet: "die Callouts gerade einmal rausnehmen,
    # die brauchen wir gerade nicht"). Gesprochen wird trotzdem - wer im
    # Trupp etwas sagt, teilt sein Wissen -, nur steht es nicht mehr ueber
    # dem Kopf. True holt die Untertitel zurueck.
    callouts=False,
    funk_dauer=1.9,           # so lange steht ein Spruch (s)
    funk_abstand=2.2,         # so lange schweigt er danach mindestens
    funk_wiederholen=7.0,     # derselbe Anlass erst wieder nach so langer Zeit
    funk_fuer_alle=False,     # True: auch die andere Mannschaft liest mit
    funk_laenge=32,           # laengster Spruch, den der Gast annimmt
    # ── Taktik (seit 0.34.27, bottaktik.py)
    flanke_radien=(130.0, 175.0, 220.0),  # so weit vom Gegner sucht er die Flanke
    flanke_zeit=7.0,          # laenger dauert kein Flankieren
    flanke_pause=8.0,         # danach so lange kein neues
    druck_zeit=2.6,           # so lange haelt er einen nieder
    druck_pause=3.5,
    druck_versatz=(14.0, 22.0, 30.0),  # neben der Deckung, auf die er schiesst
    druck_merken=0.25,        # so lange gilt die Stelle, ohne neu zu suchen (s, seit 0.34.52)
    druck_rest=0.35,          # niederhalten nur, solange mehr als so viel Munition bleibt
    gedaechtnis_taktik=3.5,   # so frisch muss ein gesehener Gegner sein
    feuerschutz_weite=230.0,  # so nah an einem Kameraden, der Schutz braucht
    anspruch_weite=60.0,      # eine Deckungsstelle gilt als seine (bot_goap._anspruch), solange er so nah dran ist
    feuerschutz_bonus=150.0,  # so viel lieber nimmt er dann diesen Gegner
    unterdrueckt_weite=26.0,  # so knapp muss eine Kugel an ihm vorbei
    unterdrueckt_zeit=1.4,    # so lange bleibt er dann unten und zielt schlechter
    unterdrueckt_fehler=1.8,  # x Zielfehler, solange er unterdrueckt ist
    sturm_takt=0.5,           # so oft planen die Bots einer Mannschaft gemeinsam
    sturm_weite=320.0,        # so nah muessen die Bots beieinander sein
    sturm_ueberzahl=1.5,      # so viel mehr muessen sie sein als die Gegner, die sie kennen
    sturm_sammel=(70.0, 110.0, 150.0),  # Sammelpunkt so weit vom Ziel, ausser Sicht
    sturm_weg_faktor=1.8,     # ... und zu Fuss hoechstens so viel weiter als die Luftlinie (seit 0.34.207)
    sturm_sammeln_zeit=7.0,   # laenger wird nicht gewartet
    sturm_rein_zeit=4.5,      # so lange stuermen sie
    sturm_pause=9.0,          # danach so lange kein neuer Sturm in der Mannschaft (0.34.207: 12 -> 9, "das moechte ich oefter sehen")
    sturm_leute=4,            # so viele stuermen hoechstens zusammen
    # Die Zange (seit 0.34.207): ab so vielen sammelt sich jeder Zweite auf
    # einer anderen Seite, wenigstens so weit um das Ziel herum (Grad), und
    # dafuer wird so viel laenger gewartet (der Weg dorthin ist weiter).
    # Weiter gesucht als der erste Sammelpunkt: mit (70, 110, 150) und 80
    # Grad fand sich auf STAUBTAL nur fuer ein Viertel der Ziele einer, so
    # fuer gut zwei Drittel.
    sturm_zange_ab=3, sturm_zange_winkel=70.0, sturm_zange_mehr=4.0,
    sturm_zange_radien=(90.0, 130.0, 170.0, 210.0, 250.0),
    stockt_nach=1.2,          # so lange kaum vom Fleck: er weicht aus
    verwalten_takt=1.0,       # so oft wird nachgezaehlt, ob Bots fehlen
)

# Der Testmodus (seit 0.34.28, testmodus.py): aus dem Hauptmenue, zum
# schnellen Ausprobieren neuer Sachen. Man fliegt als Beobachter, den
# nichts in der Welt wahrnimmt, und steuert alles ueber den Ziffernblock.
# Gemeldet: "ein temporaerer Testmodus, wo ich neue Features schneller
# testen kann ... alles mit Fokus auf Effizienz und Kontrolle statt auf
# Verstaendlichkeit und Gefuehl." Nicht auf iOS (kein Ziffernblock).
TESTMODUS = dict(
    port=50620,               # lauscht nur lokal, ab hier der erste freie Port
    flug=(500.0, 1100.0, 2400.0),   # Flugtempo des Beobachters (px/s), waehlbar
    turbo=3.0,                # x Flugtempo mit gehaltener Umschalttaste
    zeitfaktoren=(0.1, 0.25, 0.5, 1.0, 2.0, 4.0),
    # Nachschub am Kartenrand (seit 0.34.77, Testmenue): alle `takt` Sekunden
    # ein Bot fuer die kleinere Seite, bis `hoechstens` Bots leben; `rand`
    # Kacheln vom Kartenrand entfernt.
    nachschub=dict(takt=3.0, hoechstens=24, rand=3, hirn="goap"),
    # Match-Test (seit 0.34.212, Testmenue MATCH): so viele Bots fuellen die
    # Mannschaften; nach einem eigenen Ende (UEBERFALL ... und `auch_ende`)
    # beginnt das Match nach `neustart` Sekunden neu.
    match=dict(bots=12, neustart=6.0, auch_ende=("evakuierung",),
               bot_zahlen=(2, 4, 6, 8, 12, 16, 20, 24, 32, 40)),
    einzelschritt=12,         # so viele Rechenschritte macht EIN SCHRITT (1/10 s)
    hoechstens_schritte=8,    # mehr Rechenschritte je Bild auch im Zeitraffer nicht
    # Testmenue BILDRATE (seit 0.34.58): das Spiel kuenstlich bremsen, um zu
    # hoeren, ob die Klaenge auch bei wenigen Bildern im Takt kommen. 0 = wie
    # in den Einstellungen.
    bildraten=(0, 30, 15, 8, 4),
    anzahlen=(1, 2, 3, 4, 5, 8, 10, 15, 20, 30, 50),
    streuungen=(0, 16, 32, 64, 128, 256),
    leben=(1.0, 0.5, 0.25, 0.1, 2.0, 5.0, 10.0),
    greifen=40.0,             # so nah am Mauszeiger wird eine Figur genommen/geloescht
    figur_ab=300,             # Spielernummern der gespawnten Puppen und Figuren
    aktion_ausweichen=3,      # saubere Ansicht: so oft rueckt eine Aktion hoch, wenn es eng ist
    # Funkwellen (seit 0.34.43, seit 0.34.46 rot, klein und am Boden unter
    # dem Funker - gemeldet: "auf rot und deutlich kleiner ... als Teil des
    # Bots selber erkennbar ... mehr zum Design passend").
    # Seit 0.34.50 etwas groesser (war bis 26): "etwas groesser darf der
    # Funk schon sein".
    welle_takt=0.45,          # so oft geht ein neuer Ring los (s)
    welle_tempo=40.0,         # so schnell laeuft er nach aussen (px/s)
    welle_start=11.0,         # hier beginnt er (knapp ausserhalb der Figur)
    welle_weite=40.0,         # so weit, dann ist er weg
    empfang_zeigen=0.6,       # so lange laeuft beim Empfaenger ein Ring nach innen (s)
    funk_blitz=0.6,           # so lange laeufen die Ringe, wenn ein Spruch durch ist oder abbricht (s, 0.34.58)
    welle_farben=((255, 72, 56), (226, 44, 40), (168, 26, 30)),   # innen hell, aussen tief
    welle_striche=6,          # so viele Striche hat ein Ring (seit 0.34.48)
    welle_dreh=1.6,           # so schnell drehen sie sich (Bogenmass je Sekunde)
    # Auf iPhone und iPad (seit 0.34.63): steuert man eine Figur, liegt der
    # Ziffernblock unter den Knoepfen der Touch-Steuerung. Dann steht dort
    # nur diese eine Taste NUM, die ihn aufklappt (x, y, Breite, Hoehe).
    touch_num=(414, 10, 44, 24),
    # Im Spawner und im Testmenue: wer auf das linke Drittel einer
    # Einstellung tippt, blaettert zurueck (es gibt keine rechte Maustaste).
    touch_zurueck=0.35,
    # Die Fernsicht (seit 0.34.265, fernsicht.py): nur im Testmodus geht das
    # Mausrad ueber K.ZOOM hinaus, bis die ganze Karte im Bild ist.
    fern=dict(
        ab=max(ZOOM["stufen"]),   # bis hierher zeichnet das Gefecht wie in einer Runde
        stufen=(2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0, 16.0, 20.0),   # dazu: ganze Karte
        wechsel=0.16,             # so lange blendet das alte Bild an dieser Grenze aus (s)
        luft=1.02,                # so viel Rand um die ganze Karte
        # (bis zu diesem Zoom, so viele Weltpixel je Leinwandpixel): die
        # Leinwand bleibt so gross wie beim weitesten Zoom des Spiels. Der Zoom
        # durch den Teiler gibt bei jeder Stufe ein Vielfaches von 1/4.
        teiler=((5.5, 2), (11.0, 4), (99.0, 8)),
        ganz_ab=4,                # ab diesem Teiler liegt der Boden der ganzen Karte in einem Bild bereit
        block=256,                # Weltpixel je Block Boden (so gross wie ein Bodenblock des Renderers)
        angleichen=(6, 30, 120),  # nach so vielen Bloecken bekommt der Grundriss ihren Farbton
        klippe=14,                # so breit ist die Felswand am Fuss eines Plateaus
        ansichten=3,              # so viele Blickhoehen (Ebenen) bleiben gemerkt
        boden_merken=48,          # Bodenbloecke des eigenen Renderers (je 256 KB)
        fein_merken=400,          # Bloecke beim kleinsten Teiler (je 64 KB)
        zeit_bloecke=0.007,       # so lange werden je Bild fehlende Bloecke gemalt (s)
        zeit_vorrat=0.002,        # ... und solche, die noch gar nicht im Bild sind
        pruefen=24,               # so viele Bloecke je Bild auf Aenderungen ansehen
        alt_takt=0.04,            # hoechstens so oft einen geaenderten Block neu malen (s)
        alt_viele=10,             # ... ausser so viele auf einmal: ein Krater
        zelle=256,                # Weltpixel je Zelle (was sich bewegt), ein Vielfaches jedes Teilers
        # So lange werden je Bild Zellen neu gemalt (s), nach Teiler: je weiter
        # weg, desto weniger sieht man, ob eine zwei Bilder alt ist.
        zeit_zellen={2: 0.006, 4: 0.004, 8: 0.0025},
        zeit_neue=0.012,          # ... solange welche noch gar kein Bild haben
        zellen_mindestens=2,
        # Grosses, das sich dreht (Atomschlag, Peilkreis), in einem Stueck - bis zu
        # so vielen Zellen; danach so viele Malzeiten Pause, bevor es wieder dran ist.
        stueck_zellen=110, stueck_pause=3.0,
        ruhig_takt=0.3,           # Zellen, in denen nur etwas liegt, so oft neu (s)
        partikel_bis=2,           # Funken und Staub bis zu diesem Teiler
        figuren_ab=4.5,           # ab diesem Zoom Punkte statt Figuren
        wagen_ab=11.0,            # ... und Zeichen statt Fahrzeuge
        texte_bis=4.0,            # Namen und Gedanken ueber den Koepfen nur bis hierher
        punkt=1.5, ich_pfeil=4.0,
        greifen=9.0,              # so viele Bildpunkte neben dem Zeiger wird noch gegriffen
        # Wie weit etwas ueber seinen Ort hinausragt (Weltpixel): in diese
        # Zellen wird es gemalt.
        wesen_rand=60.0, wagen_rand=170.0, feuerball_rand=200.0, zonen_rand=170.0,
        abwurf_rand=180.0, schrift_rand=200.0,
        rundum=400,               # so viel groesser ist die Flaeche, auf der eine Zelle gemalt wird
        rundum_stueck=64,         # ... und die eines grossen Stuecks
    ),
)

# Zielorientierte KI (seit 0.34.29, goap.py, bot_goap.py, Daten in wesen/).
# Was spaeter noch kommt, steht in docs/KI.md.
GOAP = dict(
    tiefe=6,                  # hoechstens so viele Aktionen in einem Plan
    knoten=400,               # hoechstens so viele Zustaende je Planung
    neu_planen=0.6,           # spaetestens nach so vielen Sekunden neu planen (s)
    takt=0.1,                 # so oft denkt ein Wesen (s), dazwischen handelt es
    vorsprung=8.0,            # das laufende Ziel gewinnt bei Gleichstand um so viel
    sperre=2.0,               # eine gescheiterte Aktion so lange nicht einplanen (s)
    protokoll=40,             # so viele Zeilen merkt sich ein Gehirn (Testmodus)
    arten=("klassisch", "goap"),   # die Regeln BOT-KI und GEGNER-KI
    spezies_bot="mp_bot",     # welche Spezies aus wesen/ ein Bot des Mehrspielers ist
    # Gegner (seit 0.34.30, gegner_goap.py)
    gegner_angeschlagen=0.5,  # unter so viel seines Lebens ist ein Gegner angeschlagen
    wandern_weite=160.0,      # so weit schlurft ein Zombie ohne Ziel auf einmal (px)
    wandern_tempo=0.45,       # ... mit so viel seines Tempos
    # Dual Utility (seit 0.34.38): bei voller Unschaerfe kommt noch in die
    # Wahl, was so viel unter dem besten Ziel liegt (0.3 = 30 Prozent).
    unschaerfe_weite=0.3,
)

# Das Innenleben der Bots (seit 0.34.38, innenleben.py): Stress und
# Zuversicht, Panik und Schreck. Was ein Zustand bewirkt, steht als Ziel in
# wesen/bots.txt; hier stehen nur die Zahlen.
MORAL = dict(
    # So viel Stress (0 bis 1) bringt ein Ereignis, bevor Disziplin und
    # Drill daempfen. Negativ: es beruhigt.
    stress=dict(vorbei=0.07,       # eine Kugel knapp vorbei
                getroffen=0.16,    # selbst getroffen
                angeschlagen=0.08,  # ... und dabei schon angeschlagen, dazu
                seite=0.10,        # ... von der Seite oder von hinten, dazu
                kamerad=0.22,      # ein Kamerad faellt in seiner Naehe
                granate=0.30,      # eine Granate liegt neben ihm
                gehoert=0.03,      # ein Gegner ist zu hoeren, den er nicht sieht
                abschuss=-0.14),   # er (oder seine Seite in der Naehe) hat einen erwischt
    # So lange zaehlt dasselbe Ereignis nicht noch einmal (s) - sonst waere
    # eine MG-Garbe, die vorbeigeht, zwanzig Ereignisse.
    sperren=dict(vorbei=0.3, gehoert=1.5, granate=0.8),
    disziplin_daempft=0.45,   # bei Disziplin 1 kommt so viel weniger an
    drill_daempft=0.35,       # bei Drill 1 so viel weniger
    abbau=0.09,               # so viel Stress je Sekunde geht von selbst zurueck
    abbau_deckung=0.2,        # ... in Deckung
    drill_abbau=0.8,          # bei Drill 1 geht er so viel schneller zurueck (x 1,8)
    panik_ab=0.8,             # ab so viel Stress (plus Mut) bricht Panik aus
    panik_mut=0.15,
    panik_verzweifelt=0.2,    # weniger, wenn die eigene Seite klar verliert
    panik_dauer=(2.5, 4.5),   # so lange rennt er (s), vor Drill und Disziplin
    panik_drill=0.6,          # Drill 1 macht sie so viel kuerzer
    schreck_sprung=0.2,       # so viel Stress auf einmal: er erschrickt
    schreck=(0.25, 0.55),     # ... und tut so lange nichts (s)
    bedenkzeit=(0.12, 0.4),   # bevor er ein neues Ziel angeht (s), vor dem Stress
    eingeschossen_ab=1.0,     # so lange feuert er schon: er ist eingeschossen (s)
    eingeschossen_pause=1.2,  # so lange nicht gefeuert, und es ist vorbei
    # Zuversicht wie in Days Gone: Verhaeltnis der Staerken, fuenf Stufen.
    zuversicht_stufen=(0.45, 0.8, 1.45, 2.4),
    zuversicht_namen=("PANISCH", "BESORGT", "NEUTRAL", "ZUVERSICHTLICH", "HELDENHAFT"),
    zuversicht_faktor=(0.45, 0.75, 1.0, 1.2, 1.4),   # so zaehlt er fuer seine Seite
    zuversicht_weite=420.0,   # Kameraden so nah zaehlen mit
    staerke_waffe=dict(lmg=1.35, sturm=1.1, repetierer=1.0, schrot=0.95, scharf=1.1),
    staerke_unterdrueckt=0.6,  # niedergehalten zaehlt er so viel
    verlust_abbau=45.0,       # Abschuesse und Verluste klingen so langsam ab (s)
    # Umschauen (seit 0.34.38): ab und zu schaut er weg vom Ziel - zu einem
    # Geraeusch oder zur Seite. Unter Stress seltener (Tunnelblick).
    umschau=(2.5, 5.5),       # so oft (s)
    umschau_dauer=(0.3, 0.6),
    umschau_winkel=(70.0, 110.0),  # ... so weit neben die Gefahr (Grad; bis 0.34.54: 80 bis 150)
)

# Trupps (seit 0.34.39, trupp.py): was ein Trupp gemeinsam weiss, wo jeder
# steht, und der Funk zwischen den Anfuehrern. Bisher nur im Testmodus
# (Spawner TRUPP).
TRUPP = dict(
    takt=0.25,                # so oft frischt ein Trupp auf, was er weiss (s)
    sprech_weite=260.0,       # so weit hoert man einen, der spricht (px)
    gedaechtnis=12.0,         # so lange behaelt der Trupp einen gemeldeten Gegner (s; 6 bis 0.34.79)
    unterzahl=1.5,            # so viele Gegner je Mann: unterlegen
    zustand_halten=2.0,       # so lange bleibt ein Zustand mindestens (s)
    halten_weite=260.0,       # so nah an der Stellung: sie ist im Ruecken
    niemandsland=130.0,       # so tief ist der Streifen vor dem Gegner, den keiner betritt
    rand=40.0,                # so viel breiter als der Gegner ist die Front je Seite
    # Weit genug, dass eine Granate (Radius 78) nicht drei auf einmal
    # trifft - in den ersten Aufnahmen standen sie zu eng.
    bahn_min=72.0,            # so breit ist eine Bahn mindestens
    # Seit 0.34.206 auch nicht an die Stellung eines anderen Trupps der Seite
    # (in der Armee lagen sonst mehrere an derselben Kiste): so weit schaut er.
    fremd_weite=420.0,
    # Ruhe in der Kampflinie (seit 0.34.206, trupp._ruhig/_bahn_folge): eine
    # Stellung springt nicht bei jedem Takt zur naechstbesten Kiste.
    stellung_ruhe=2.5,        # so lange bleibt eine Stellung mindestens (s) ...
    ruhe_sprung=40.0,         # ... gemeint sind Wechsel ueber so viel (px) ...
    ruhe_weit=220.0,          # ... liegt die neue weiter weg, gleich dorthin
    bahn_neu_winkel=40.0,     # dreht die Front mehr (Grad): Bahnen neu nach der Lage
    bahn_tausch=36.0,         # ... ebenso, wenn zwei sich um mehr als so viel px gekreuzt haben
    # Mehrere Trupps einer Seite teilen sich die Front (seit 0.34.206, trupp._front_teilen):
    teilen_tiefe=260.0,       # Nachbarn, die so weit vor oder hinter ihm stehen, zaehlen
    teilen_mindest=0.5,       # ... so viel von bahn_min je Mann bleibt ihm wenigstens
    staffel=22.0,             # jeder zweite in der Linie so viel tiefer (px) ...
    staffel_eng=50.0,         # ... und so viel, wenn die Bahnen enger als bahn_min sind
    front_schwelle=40.0,      # erst ab so viel Weg ...
    front_winkel=20.0,        # ... oder so viel Drehung bewegt sich die Front
    # Wohin die Front zeigt, ist seit 0.34.168 ein gewichtetes Mittel (gemeldet:
    # "ein Panzerwagen, der durch die Formation faehrt, dreht die ganze Kampflinie,
    # und sie dreht sich nicht wieder um, als die Hauptstreitmacht ankommt"): ein
    # Fahrzeug zaehlt `front_fahrzeug`, ein Mann 1; wer laenger als `front_frisch` s
    # nicht gesehen wurde, zaehlt weniger, bis hinunter auf `front_alt`.
    front_fahrzeug=0.5, front_frisch=2.0, front_alt=0.3,
    # Deckt keine nahe Stelle vor allen Gegnern, rueckt er so weit zurueck (px),
    # bis eine deckt oder er ausser Reichweite ist (seit 0.34.168).
    zurueck_schritte=(40.0, 80.0, 120.0, 160.0),
    fuehrer_tiefe=70.0,       # so viel weiter hinten steht der Anfuehrer
    geschwaecht_tiefe=80.0,   # so viel weiter hinten ein Geschwaechter (0.34.40)
    linie_abstand=68.0,       # ohne Kontakt: so weit auseinander in der Linie
    linie_vor=30.0,           # ... und so weit vor dem Anfuehrer
    linie_ruhe=25.0,          # ... ihre Richtung folgt erst ab so viel Grad Unterschied (0.34.55)
    linie_dreh=20.0,          # ... und dann hoechstens so viel Grad je Takt
    linie_warten=2.6,         # x Abstand: so weit zurueck, und der Anfuehrer wartet
    # Unterwegs ohne Kontakt (seit 0.34.58): ein Keil hinter dem Anfuehrer,
    # wo Platz ist, sonst einer hinter dem anderen auf seiner Spur. Vorher
    # eine breite Linie vor ihm - eine Front ohne Gegner, und wer seitlich
    # zu seinem Platz lief und dabei nach aussen schaute, glitt (gemeldet).
    marsch_abstand=32.0,      # im Keil: so weit hinter dem Vordermann je Reihe
    marsch_breite=28.0,       # ... und so weit zur Seite je Reihe
    spur_abstand=30.0,        # wo es eng ist: so weit hintereinander auf der Spur des Anfuehrers
    marsch_keil=5,            # so viele gehen hoechstens im Keil des Anfuehrers; sind es mehr, ...
    gruppe_abstand=110.0,     # ... folgen weitere kleine Keile (je bis zu 5) so weit dahinter auf seiner Spur
    marsch_kehrt=100.0,       # dreht der Anfuehrer um mehr Grad um, werden die Plaetze neu verteilt
    entfalten_weite=520.0,    # so nah am Angriffsziel (oder an einem Verdacht) entfaltet er sich zur Linie
    fleck=22.0,               # naeher: zwei saessen beim Feuerschutz fuers Bergen auf einem Fleck (px, 0.34.58)
    fleck_strafe=100.0,       # ... das kostet so viel Weg - weniger als ein Platz ohne Schuss (VERWUNDET["schutz_ohne_schuss"])
    spur_laenge=48,           # so viele Punkte seiner Spur werden gemerkt (je Takt einer)
    marsch_tempo=0.75,        # so schnell geht der Anfuehrer - die anderen holen auf, ohne zu rennen
    marsch_dreh=15.0,         # die Marschrichtung dreht hoechstens so viel Grad je Takt
    marsch_mindest=15.0,      # langsamer (px/s) gilt der Anfuehrer als stehend: die Richtung bleibt
    marsch_toleranz=60.0,     # so weit darf einer im Marsch von seinem Platz sein, ohne hinzurennen
    marsch_warten=95.0,       # ist einer weiter zurueck, geht der Anfuehrer langsamer
    folgen_weite=40.0,        # naeher am Platz: weich mitgehen statt hinlaufen (px)
    halt_zeit=(2.5, 4.5),     # am Ziel sichert der Trupp so lange, bevor er weiterzieht (s)
    halt_abstand=(14.0, 26.0),  # ... und unterwegs alle so viele Sekunden einmal
    besuch_zelle=10,          # die Karte absuchen: in Feldern von so vielen Kacheln ...
    besuch_alt=90.0,          # ... und wo der Trupp so lange nicht war, lohnt es wieder (s)
    stellung_weite=28.0,      # so nah an seiner Stellung: er steht, wo er soll
    # Seit 0.34.43: steht eine Stellung im Freien, sucht der Trupp so weit
    # herum Deckung gegen den Gegner ("Bots blieben im Freien stehen").
    deckung_ringe=(20.0, 40.0, 64.0),
    deckung_nah=36.0,         # so nah muss das Hindernis vor ihm sein
    # Seit 0.34.52 rueckt eine gedeckte Stellung bis an das Hindernis heran,
    # in Schritten von `anruecken_schritt` px, und dort steht er genau
    # (`deckung_genau` px) - gemeldet: sie "haben sich wieder in einem
    # gewissen Abstand zu den Deckungen gestellt".
    anruecken_schritt=3.0,
    deckung_genau=6.0,
    flanke_vor=20.0,
    flanke_ab=90.0,           # so nah an der Linie, und die Aeusseren flankieren
    welle_zeit=2.6,           # so lange dauert eine Welle (s)
    welle_weite=85.0,         # so weit zieht eine Welle
    # Seit 0.34.50: wer im Trupp ist, bleibt bei ihm - auch in Panik.
    zusammen=170.0,           # so weit von der Mitte der anderen sucht er Deckung
    abschnitt_luecke=60.0,    # so viele Grad zwischen zwei Gegnern: zwei Gruppen, die Front knickt
    abschnitt_vor=90.0,       # so weit vor der Mitte steht jeder Abschnitt (war 40: man sah den Knick kaum)
    abschnitt_bonus=150.0,    # so viel lieber nimmt einer die Gegner in seinem Abschnitt (px)
    abschnitt_winkel=70.0,    # so weit neben seiner Blickrichtung ist es noch sein Abschnitt (Grad, 0.34.51)
    # Seit 0.34.52 schiesst er aus seinem Abschnitt heraus nur auf den, der
    # ihn beschiesst oder so nah ist (px) - sonst hielten alle auf die
    # naechste Gruppe, und die andere Seite war offen (gemeldet).
    abschnitt_nah=140.0,
    flucht_hinter=60.0,       # in Panik flieht er so weit hinter die Mitte der anderen
    fuehrer_bonus=120.0,      # so viel lieber nimmt man Gegner nahe dem Anfuehrer
    buendeln_bonus=40.0,      # ... und die, auf die ein Kamerad schon schiesst
    bergung_bonus=300.0,      # ... und waehrend einer geborgen wird, wer Retter oder Liegenden treffen kann (0.34.54)
    fuehrer_schutz=230.0,     # so nah am Anfuehrer: ein Gegner bedroht ihn
    # Funk zwischen den Anfuehrern.
    # Seit 0.34.48 viel laenger (war 2,2), und erst zieht er sich dafuer
    # zurueck - gemeldet: "Funken geht viel zu schnell. Der Offizier soll
    # sich eher wirklich zurueckziehen dafuer, so dass es moeglich ist, ein
    # Team zu ueberraschen, sodass es nicht funken kann."
    funk_dauer=6.0,           # so lange dauert ein Spruch (s) - er steht dabei
    # Gestoert (Funkwagen der Gegner, seit 0.34.115): der Spruch geht nicht
    # raus, und der Anfuehrer versucht es so lange nicht noch einmal (s).
    funk_gestoert_pause=8.0,
    funk_abstand=300.0,       # so weit weg von jedem bekannten Gegner funkt er
    funk_weg_radien=(60.0, 110.0, 160.0, 220.0),   # so weit sucht er dafuer einen Platz
    funk_weg_zeit=8.0,        # laenger geht er nicht, dann funkt er, wo er ist
    funk_stoer=150.0,         # sieht er einen Gegner so nah (oder schiesst einer auf ihn), bricht der Spruch ab
    funk_gedaechtnis=12,      # so viele Sprueche zeigt der Testmodus
    funk_zeichen=1.4,         # so lange zeigt der Funker, ob sein Spruch durch ist oder abbrach (s, seit 0.34.58)
    funk_rest_vorrang=2.0,    # waehrend einer geborgen wird, geht ein Spruch nur vor, wenn er so nah am Ende ist (s, 0.34.58)
    melden_pause=8.0,         # so lange nach einer Meldung keine neue (s)
    hilferuf_gilt=20.0,       # so lange gilt ein Hilferuf (s)
    helfen_bis_feinde=2,      # mit hoechstens so vielen eigenen Gegnern hilft man
    helfen_weite=1800.0,      # weiter weg hilft keiner
    hilfe_hoechstens=45.0,    # laenger ist niemand unterwegs zu einem anderen (s)
    angekommen=160.0,         # so nah dran: angekommen
    namen=("ALPHA", "BRAVO", "CHARLIE", "DELTA", "ECHO", "FOXTROT", "GOLF", "HOTEL"),
    groessen=(2, 3, 4, 5, 6, 8),
    # Gemeldet: "Die Squad-Leader sollen nur einen Repetierer und eine
    # Rauchgranate haben."
    fuehrer_loadout=dict(waffen=["repetierer"], wuerfe=["rauch"]),
    # GEMISCHT im Spawner: die ersten Leute bekommen diese Waffen, der Rest
    # das Sturmgewehr - damit jede Rolle (8.4) einmal da ist.
    # Das MG bleibt hier (0.34.94 geprueft): der eine MG-Schuetze haelt
    # nieder, ohne ihn standen grosse Trupps dichter (test_verhalten,
    # grosse_trupps). Sonst ziehen Bots das MG nur noch selten (BOTS
    # waffen_gewicht).
    mischung=("lmg", "schrot", "scharf"),
    # Seit 0.34.41: Rundumverteidigung (Igel) und Engstellen.
    igel_ab=3,                # so viele Gegner muessen es mindestens sein
    igel_luecke=160.0,        # groesste Luecke zwischen ihren Richtungen: darunter umzingelt (Grad)
    igel_luecke_raus=220.0,   # ... und erst ab so viel ist man es nicht mehr
    igel_weite=420.0,         # Gegner so nah zaehlen
    igel_suche=170.0,         # so weit um den Trupp sucht er einen Platz zum Einigeln
    igel_raster=24.0,
    igel_platz_frei=22.0,     # so viel Platz muss dort sein
    igel_deckung=(34.0, 52.0, 70.0),   # so nah muss Deckung um den Platz stehen
    igel_feind_abstand=140.0,  # naeher an einem Gegner kein Platz zum Einigeln
    igel_ring=26.0,           # Ring um den Platz: so viel ...
    igel_ring_je=6.0,         # ... und so viel mehr je Mann
    platz_gilt=6.0,           # so lange gilt ein gefundener Platz, dann neu suchen (s)
    horde_ab=4,               # so viele Nahkaempfer (Zombies): eine Horde
    enge_suche=340.0,         # so weit Richtung Horde sucht er eine Engstelle
    enge_raster=24.0,
    enge_breite=84.0,         # schmaler als das: eine Engstelle (px)
    enge_offen=110.0,         # so weit muss es entlang des Durchgangs offen sein
    enge_abstand=120.0,       # so weit hinter der Engstelle halten sie
    enge_abstand_quer=40.0,   # so weit nebeneinander im Bogen
)

# ══════════════════════════════════════════════════ ARMEEN (experimentell)
#
# Seit 0.34.161 (armee.py, gewuenscht: "die Bots sollen in ganzen Armeen
# zusammenarbeiten koennen, mit teils 50-100 Bots, mit einer
# Kommandostruktur, Funkverkehr und Fallbacks, wenn Dinge schiefgehen").
# Ueber den Trupps (trupp.py): ein Kommandeur mit Stab, Zuege aus Trupps,
# Befehle, die ueber Funk laufen und quittiert werden. Wie die Front in
# SCHLACHT (front.py) sind es Auftraege, keine Ziele - was ein Mann tut,
# sobald er einen Gegner sieht, entscheidet weiter sein eigenes Hirn.
ARMEE = dict(
    takt=0.5,                 # so oft denkt der Stab, jeder Zug (s)
    groessen=(20, 40, 60, 80, 100),   # Testmodus: so viele Mann (mit Stab)
    trupp_groessen=(4, 5, 6),
    trupps_je_zug=3,
    stab=3,                   # Kommandeur und zwei Mann Stab
    zug_namen=("ANTON", "BERTA", "CAESAR", "DORA", "EMIL", "FRIEDRICH",
               "GUSTAV", "HEINRICH", "IDA", "JULIUS", "KAUFMANN", "LUDWIG"),
    armee_namen=("NORDARMEE", "SÜDARMEE", "OSTARMEE", "WESTARMEE"),
    modi=("perfekt", "mensch"),   # PERFEKT: GOAP ohne Gefuehle; MENSCH: mit Seele (seele.py)
    # Wer zuerst Leute bekommt, wenn es mehrere Befehle gibt (kleiner zuerst).
    prio=dict(vip=0, verteidigen=1, kampf=2, raeumen=3, durchqueren=4, ruhe=5),
    # Funk: ein Spruch braucht so lange (s), bis er beim anderen ist - je
    # Zeichen etwas mehr. Ohne Quittung nach `quittung` s wird er wiederholt,
    # nach `versuche` Wiederholungen geht er an den Stellvertreter.
    funk_laufzeit=0.6,
    funk_je_zeichen=0.025,
    quittung=5.0,
    versuche=2,
    funk_gedaechtnis=60,      # so viele Sprueche behaelt das Netz (Anzeige)
    ohne_kontakt=18.0,        # so lange ohne Funk vom Stab: der Zug handelt selbst (Auftragstaktik)
    melden=9.0,               # so oft meldet ein Zug seine Lage (s), dazu bei Ereignissen
    # Raeumen: das Gebiet in Zellen, jede wird betreten und gesichert.
    raeum_zelle=190.0,        # Kantenlaenge einer Zelle (px)
    raeum_nah=80.0,           # so nah muss einer an die Mitte, dann ist sie gesehen
    raeum_sichern=1.2,        # ... und so lange ohne Gegner, dann ist sie sauber (s)
    raeum_je_zug=10,          # so viele Zellen schafft ein Zug (Bedarf)
    raeum_tempo=0.7,          # wer eine Zelle durchsucht, geht (Anteil am Lauftempo)
    # Ruhe: Wachsamkeit 0 bis 3.
    wach_namen=("SORGLOS", "LOCKER", "WACHSAM", "ALARM"),
    wach_faktor=(3.0, 1.8, 1.15, 0.8),   # so viel laenger braucht er, bis er reagiert
    schlaf_faktor=6.0,        # ... und wer schlaeft
    posten_je_trupp=(0, 1, 2, 99),       # je Stufe so viele Posten je Trupp (99: alle)
    lager_radius=34.0,        # so eng sitzen sie um ihren Platz
    posten_radius=1.0,        # Posten am Rand des Gebiets (Anteil am Radius)
    streife_ab=2,             # ab dieser Stufe geht ein Trupp je Zug Streife
    aktivitaet_dauer=(7.0, 18.0),
    alarm_haelt=30.0,         # nach Kontakt bleibt die Stufe so lange auf ALARM (s)
    # Je Stufe, was einer tut, der nicht Posten steht (gewichtet).
    aktivitaeten=(
        (("schlafen", 3), ("reden", 4), ("rauchen", 2), ("essen", 2), ("karten", 2)),
        (("reden", 4), ("rauchen", 3), ("waffe_pflegen", 2), ("essen", 1), ("umhergehen", 2)),
        (("waffe_pflegen", 3), ("umschauen", 4), ("reden", 2), ("umhergehen", 1)),
        (("umschauen", 1),),
    ),
    aktivitaet_namen=dict(schlafen="SCHLÄFT", reden="REDET", rauchen="RAUCHT", essen="ISST",
                          karten="SPIELT KARTEN", waffe_pflegen="PFLEGT DIE WAFFE",
                          umhergehen="GEHT UMHER", umschauen="SCHAUT UMHER", posten="POSTEN",
                          streife="STREIFE"),
    # Verteidigen: der Umfang in Abschnitte, je Trupp einer, eine Reserve.
    verteidigen_je_zug=520.0, # so viel Umfang (px) haelt ein Zug (Bedarf)
    reserve_ab=3,             # ab so vielen Trupps im Zug bleibt einer als Reserve
    innen_anteil=0.45,        # die zweite Linie: so weit innen (Anteil am Radius)
    zurueck_ab=0.5,           # unter diesem Anteil der Staerke: auf die zweite Linie
    rand_anteil=0.85,         # die erste Linie: so weit aussen (Anteil am Radius)
    # VIP: ein Ring um ihn, der mit ihm geht; innen die Leibwache.
    vip_innen=42.0,
    vip_aussen=95.0,
    vip_tempo=0.5,            # so schnell geht ein Bot-VIP (Anteil), damit die Wache mitkommt
    vip_bedroht=260.0,        # so nah ein Gegner: der VIP ist bedroht, die Wache dazwischen
    vip_am_ziel=45.0,         # so nah am Ziel: angekommen
    # Durchqueren: die Kolonne.
    kolonne_abstand=30.0,     # zwischen zwei Mann (px)
    kolonne_trupp=48.0,       # Luecke zwischen zwei Trupps (px)
    kolonne_versatz=9.0,      # versetzte Reihe: abwechselnd so weit links und rechts
    kolonne_tempo=52.0,       # so schnell kommt die Spitze voran (px/s)
    kolonne_warten=70.0,      # ist einer weiter von seinem Platz: die Spitze wartet ...
    nachzuegler=15.0,         # ... aber hoechstens so lange auf denselben (s)
    kolonne_vor=0.85,         # Anteil am Lauftempo, mit dem sie zu ihren Plaetzen gehen
    route_raster=3,           # Route: jeder so vielte Schritt des Wegfelds
    # Kampf an Fronten.
    front_breite=230.0,       # so breit haelt ein Trupp an der Front (px)
    # Seit 0.34.206 keine schnurgerade Linie mehr (Zug._kampf): je Zug zwei
    # Trupps vorn mit einer Luecke, der dritte dahinter; versetzt, an Deckung.
    front_luecke=60.0,        # so viel Luecke zwischen zwei Trupps (px)
    front_zweite=160.0,       # so weit hinter den beiden steht der dritte Trupp
    front_staffel=34.0,       # jeder zweite Mann so viel tiefer
    front_streuung=18.0,      # so weit weicht ein Platz hoechstens ab, fest je Platz
    front_deckung=(28.0, 52.0),   # so weit sucht ein Platz eine Deckung zum Feind hin
    front_feind=400.0,        # dort denkt sich die Front den Feind (vor der Linie)
    front_faecher=12.0,       # so viel Grad schauen die am Rand nach aussen
    front_tiefe=150.0,        # zweite Linie: so weit hinter der Front
    front_druck=1.3,          # so viele Gegner je Mann: der Abschnitt braucht Hilfe
    # Fallbacks.
    abbruch_ab=0.35,          # unter so viel Staerke bricht ein Zug den Befehl ab (zum Stab)
    zusammen_ab=2,            # ein Trupp mit so wenigen schliesst sich einem anderen an
)

# Die Seele (seele.py, seit 0.34.161): Menschen mit Vorgeschichte,
# Beziehungen und Gefuehlen - nur im Modus MENSCH, nie in Runden (dort sind
# Bots loyal, docs/KI.md 2.16).
SEELE = dict(
    takt=0.5,
    gedanke_alle=(4.0, 9.0),  # so oft denkt er etwas (innerer Dialog, s)
    gedanken_merken=8,
    # Grundwerte, zu denen die Gefuehle zurueckgehen (je s).
    abbau=dict(angst=0.012, wut=0.01, trauer=0.004, scham=0.006, hoffnung=0.004),
    # Ereignis -> Aenderungen der Gefuehle (vor Persoenlichkeit).
    ereignisse=dict(
        kamerad_tot=dict(angst=0.09, trauer=0.15, wut=0.06, hoffnung=-0.05),
        freund_tot=dict(angst=0.15, trauer=0.45, wut=0.35, hoffnung=-0.12),
        getroffen=dict(angst=0.2, wut=0.05),
        beschuss=dict(angst=0.035),
        abschuss=dict(angst=-0.06, hoffnung=0.06, scham=-0.02),
        gerettet=dict(angst=-0.1, hoffnung=0.15),
        riskanter_befehl=dict(angst=0.12),
        verluste_befehl=dict(),                  # wirkt ueber das Vertrauen
        fuehrer_tot=dict(angst=0.2, hoffnung=-0.2),
        fuehrer_flieht=dict(angst=0.15, wut=0.15),
        ruhe=dict(angst=-0.08, hoffnung=0.03),
        sieg=dict(angst=-0.2, hoffnung=0.25),
        eigenbeschuss=dict(angst=0.1, wut=0.3),
    ),
    # Der innere Dialog: Gruebeln (Neurotizismus) verstaerkt das Gefuehl, an
    # das er denkt, Zuversicht (Glaube, Stolz) daempft es.
    gruebeln=0.06,
    trost=0.07,
    # Befehle: wie riskant (0 bis 1) jede Art ist.
    risiko=dict(ruhe=0.0, verteidigen=0.35, vip=0.4, durchqueren=0.45, kampf=0.65, raeumen=0.75),
    verweigern_ab=0.62,       # ab so viel "Widerstand" verweigert er
    zoegern_ab=0.42,          # ... ab so viel zoegert er
    zoegern_dauer=(2.5, 6.0),
    verweigern_dauer=(10.0, 25.0),
    panik_angst=0.88,         # ab so viel Angst (plus Mut) die echte Panik
    panik_sperre=25.0,        # danach so lange keine neue (s) - er hat sich gefangen
    panik_dauer=(5.0, 11.0),
    erstarren=0.45,           # Anteil Neurotizismus, ab dem er erstarrt statt rennt
    desertieren_ab=0.75,      # Angst + Misstrauen - Treue, ab dem die Verzweiflung waechst ...
    verzweiflung_tempo=0.35,  # ... so schnell (je s und Ueberschuss); bei 1 geht er
    verzweiflung_abbau=0.05,
    stress_angst=0.75,        # so viel vom Stress des Innenlebens wird Angst ...
    angst_folgt=0.25,         # ... so schnell (je s)
    verrat_vertrauen=0.12,    # Vertrauen in die Fuehrung darunter ...
    verrat_groll=0.55,        # ... Groll darueber, Treue gering: er laeuft ueber
    verrat_treue=0.35,
    rache_bonus=400.0,        # so viel lieber nimmt er den, der seinen Freund erschoss (px)
    freund_chance=0.18,
    rivale_chance=0.1,
    tratsch_weite=70.0,       # so nah reden zwei miteinander (Ruhe)
    tratsch_anteil=0.25,      # so weit naehern sich ihre Meinungen je Gespraech
    vorgeschichte=dict(
        herkunft=("AUS DEM FLUSSTAL", "AUS EINER GRUBENSTADT", "VON DEN SALZEBENEN",
                  "AUS DER HAUPTSTADT", "VON EINEM HOF IM NORDEN", "AUS DEN RUINEN AM HAFEN",
                  "AUS EINEM BERGDORF", "AUS EINEM FLÜCHTLINGSLAGER"),
        beruf=("SCHMIED", "LEHRER", "BAUER", "MECHANIKER", "SCHMUGGLER", "KOCH", "BERGMANN",
               "SANITÄTER", "FUNKER", "FISCHER", "TAGELÖHNER", "STUDENT"),
        familie=("MARA", "JONAS", "LENI", "TIMO", "SEINE MUTTER", "SEINE TOCHTER",
                 "SEINEN BRUDER", "NIEMANDEN MEHR", "SEINE FRAU", "SEINEN SOHN"),
        grund=("GELD", "RACHE", "PFLICHT", "HUNGER", "EIN VERSPRECHEN", "ZWANG",
               "ÜBERZEUGUNG", "ABENTEUER"),
        narbe=("HAT SCHON EINMAL ALLES VERLOREN", "WAR NOCH NIE IM GEFECHT",
               "HAT DIE BELAGERUNG ÜBERLEBT", "TRÄUMT VON DEN TOTEN",
               "IST DREIMAL VERWUNDET WORDEN", "HAT EINEN FREUND ZURÜCKGELASSEN",
               "GLAUBT, DASS IHN NICHTS TRIFFT"),
    ),
    # Innerer Dialog je Thema: {f} Familie, {h} Herkunft, {b} Beruf,
    # {fu} Fuehrer, {fr} Freund.
    gedanken=dict(
        angst=("ICH WILL HIER NICHT STERBEN.", "WENN ICH NUR BEI {f} WÄRE.",
               "DAS GEHT SCHIEF. ICH SPÜRE ES.", "NICHT DER NÄCHSTE SEIN. NICHT DER NÄCHSTE.",
               "MEINE HÄNDE ZITTERN."),
        trauer=("{fr} HAT NOCH VON ZUHAUSE ERZÄHLT. GESTERN.", "WOZU DAS ALLES?",
                "ICH HÄTTE BEI IHM SEIN MÜSSEN."),
        wut=("DAFÜR ZAHLEN DIE.", "{fu} SCHICKT UNS IN DEN TOD.", "DAS VERGESSE ICH NICHT."),
        misstrauen=("{fu} WEISS NICHT, WAS ER TUT.", "AUF WEN KANN ICH MICH HIER VERLASSEN?",
                    "DIE DA OBEN OPFERN UNS."),
        hoffnung=("WIR SCHAFFEN DAS.", "NOCH EIN TAG, DANN BIN ICH BEI {f}.",
                  "{fu} HAT UNS BISHER DURCHGEBRACHT."),
        ruhe=("ALS {b} HATTE ICH ES LEICHTER.", "ICH DENKE AN {h}.", "RUHIG. ATMEN.",
              "WAS {f} WOHL GERADE MACHT?"),
        trost=("REISS DICH ZUSAMMEN.", "ATMEN. EINS NACH DEM ANDEREN.",
               "DU HAST SCHLIMMERES ÜBERLEBT."),
    ),
    # Was er laut sagt (Untertitel).
    saetze=dict(
        verweigern=("NEIN! DAS IST SELBSTMORD!", "OHNE MICH!", "ICH GEH DA NICHT REIN!"),
        zoegern=("JA... JA, GLEICH.", "SIND SIE SICHER?", "MOMENT NOCH..."),
        panik=("ICH BIN RAUS! ICH BIN RAUS!", "WIR STERBEN HIER ALLE!", "WEG HIER!"),
        erstarren=("...", "NEIN NEIN NEIN...", "ICH KANN NICHT..."),
        desertieren=("ICH GEH NACH HAUSE.", "DAS IST NICHT MEIN KRIEG."),
        verrat=("ICH WEISS, WO SIE SIND!", "NICHT SCHIESSEN! ICH BIN AUF EURER SEITE!"),
        rache=("DAS WAR FÜR {fr}!", "DU BIST TOT!"),
        tratsch=("HAST DU GESEHEN, WAS {fu} GEMACHT HAT?", "DEM TRAUE ICH NICHT.",
                 "{fu} WEISS, WAS ER TUT.", "WIE GEHT ES {f}?", "NOCH EINE ZIGARETTE?"),
    ),
)

# AUTOBALL (seit 0.34.232, dustfront/autoball.py): Rocket League von oben.
# Jeder sitzt in seinem eigenen Buggy, zwei Mannschaften, ein grosser Ball,
# zwei Tore. Gespielt wird auf der eigenen Karte ARENA.
#
# Massen sind Verhaeltnisse: der Wagen ist schwerer als der Ball, darum
# fliegt der Ball nach einem Stoss schneller weiter, als der Wagen fuhr
# (bei 2,5 : 1 und Abprall 0,6 etwa 1,15-fach), und der Wagen wird nur
# etwas gebremst. Tempo in Pixel je Sekunde.
AUTOBALL = dict(
    karte="arena",            # die Karte dieser Spielart (karten/arena.txt)
    ball_radius=44.0,         # gross: knapp doppelt so lang wie ein Buggy breit ist
    ball_masse=1.0,
    wagen_masse=2.5,
    ball_hoechst=950.0,       # schneller fliegt er nie
    ball_rollen=38.0,         # so viel langsamer je Sekunde, gleichmaessig
    ball_luft=0.22,           # dazu dieser Anteil des Tempos je Sekunde
    abprall_wand=0.72,        # so viel Tempo bleibt senkrecht zur Wand
    abprall_wagen=0.6,        # Ball an Wagen, senkrecht zur Beruehrung
    abprall_wagen_wagen=0.35,  # Wagen an Wagen
    reibung_wagen=0.15,       # wie sehr ein Wagen den Ball seitlich mitnimmt
    # Der Wagen als Rechteck (halbe Laenge, halbe Breite), wie das Bild:
    # Rammbuegel bis Auspuff 50, Reifen aussen 30.
    wagen_halb=(25.0, 15.0),
    # Wagen an Wagen: drei Kreise entlang der Laengsachse.
    wagen_kreise=(-10.0, 0.0, 10.0),
    wagen_kreis=15.0,
    # Der Ball wird in Teilschritten bewegt, keiner laenger als das. Mit
    # dem grossen Radius kann er so durch nichts hindurch (GRUND fuer die
    # kleine Zahl: siehe autoball.Spielfeld).
    teilschritt=4.0,
    durchgaenge=8,            # so oft je Teilschritt werden die Stoesse geloest
    rest_ueberlapp=0.5,       # mehr Ueberlappung loest die letzte Stufe hart
    # Der Boost (linke Maustaste): ein Raketenschub, unabhaengig von den
    # Reifen - er dreht keine Raeder durch.
    boost_voll=100.0,
    boost_verbrauch=34.0,     # je Sekunde gedrueckt
    boost_laden=11.0,         # je Sekunde ohne
    boost_kraft=620.0,        # Schub im Stand, nimmt bis boost_hoechst ab
    boost_hoechst=470.0,
    boost_mindest=6.0,        # darunter zuendet er nicht neu (kein Flackern)
    boost_takt=0.03,          # so oft fliegen Funken aus dem Auspuff
    # Ablauf
    anstoss=3.0,              # Sekunden Countdown vor jedem Anstoss
    tor_pause=3.0,            # so lange wird nach einem Tor gejubelt
    dauer=300,                # Vorgabe der Spielzeit (Sekunden)
    tore=5,                   # Vorgabe: so viele Tore gewinnen sofort
    tore_werte=(0, 1, 2, 3, 4, 5, 7, 10, 15),   # 0 = nur die Zeit zaehlt
    # Die Kamera schaut ein Stueck zum Ball hin (Ballkamera), hoechstens so
    # weit - der eigene Wagen bleibt im Bild.
    kamera_zug=0.35,
    kamera_max=150.0,
    # Bild
    ball_farbe=(236, 230, 214),
    ball_flecken=(46, 40, 36),
    ball_kante=(40, 32, 26),
    linie=(232, 220, 196, 70),   # Mittellinie, Anstosskreis, Torraum
    linie_dicke=3,
    tor_flaeche=48,           # Deckkraft der Torflaeche in Teamfarbe
    jubel_funken=60,
)

# Die Lobby: wo man beim Aufmachen landet und nach jeder Runde.
#
# Drei Bereiche, in der Kartendatei als Rechtecke im Kopf eingetragen:
# PVP (hier trifft jeder jeden), STAND (der Schiessstand mit Puppen) und
# PVE (das Gehege mit Zombies). Ausserhalb dieser Bereiche tut niemandem
# etwas weh - man soll dort stehen und reden koennen, waehrend der
# Gastgeber die naechste Runde einstellt. Nichts aus der Lobby wird
# gebucht: keine Runde, kein Abschuss, keine Statistik.
# Die Siegtafel (seit 0.34.154): zwei Seiten, Uebersicht und Statistik; sie
# wechseln alle `wechsel` Sekunden von selbst, TAB blaettert.
SIEGTAFEL = dict(wechsel=6.0)

LOBBY = dict(
    karte="lobby",
    wieder_nach=1.5,          # so schnell steht man in der Lobby wieder auf
    puppe_heilt=2.5,          # Sekunden ohne Treffer, dann ist sie wieder voll
    gehege_grund=3,           # so viele Zombies im Gehege, wenn einer drin ist
    gehege_je_spieler=2,      # und so viele mehr je weiterem
    gehege_hoechstens=10,
    gehege_takt=1.4,          # Sekunden zwischen zwei neuen
    gehege_arten=("laeufer", "laeufer", "renner", "brecher", "speier",
                  "blaeher"),
    weiter_nach=16.0,         # so lange steht die Siegtafel vor der naechsten (0.34.154: 12 -> 16, sie hat zwei Seiten)
    plan_hoechstens=12,       # mehr Runden plant niemand
    # Start mit Ladebild (seit 0.34.143): so lange wartet er hoechstens auf
    # Klaenge, die die Werkstatt noch baut - sonst baute sie sie mitten in
    # den ersten Sekunden der Runde (s).
    start_klang_warten=12.0,
)


# Versus: ein Leben je Runde, wie in einem Rundenschuetzen.
# Versus: ein Leben je Runde.
#
# Seit 0.27 stellt der Gastgeber ein, wie viele Runden **gespielt** werden,
# nicht mehr, wie viele gewonnen werden muessen. Das ist die Zahl, die man
# vorher wissen will ("wir spielen fuenf"). Wer nicht mehr einzuholen ist,
# gewinnt vorzeitig; steht es nach allen Runden gleich - bei einer geraden
# Zahl oder nach einer Runde ohne Sieger -, kommt eine Runde dazu, und die
# ist Matchpoint.
VERSUS = dict(
    runden=5,                 # so viele Runden werden gespielt
    runden_grenzen=(1, 15),   # so weit laesst der Gastgeber das verstellen
    pause=5.0,                # Sekunden zwischen zwei Runden
    boden_zeit=20.0,          # kuerzer als in pve: eine Runde soll laufen
    revive_dauer=4.0,         # und das Aufhelfen dauert laenger
)

# Wie eine Runde endet. Bei pvp und pvpve waehlt der Gastgeber; bei pve
# endet sie, wenn alle am Boden liegen.
ENDE_ARTEN = ("zeit", "abschuesse")

GEFECHT = dict(
    # Gelten Loadouts in dieser Runde? "alles" ist die Vorgabe: wer eine
    # Runde aufmacht, um zu spielen, soll nicht erst eine Ausruestung
    # zusammenstellen muessen. "eigenes" ist die Runde, in der die Wahl
    # der Waffe eine Wahl ist.
    # Seit 0.27 gibt es eine dritte: "gleich" - der Gastgeber waehlt eines
    # seiner Loadouts, und alle tragen genau das. Die Runde, in der nicht
    # die Ausruestung entscheidet, sondern wer besser damit umgeht.
    loadouts="alles",
    loadout_arten=("alles", "eigenes", "gleich"),
    # Die Faehigkeiten der Klassen (Taste C) im Gefecht (seit 0.34.79, bis
    # dahin nur im Testmodus). Was sie hinlegen, geht seitdem mit der
    # Weltmeldung an die Gaeste ("geraete").
    faehigkeiten=True,
    # KLASSE PFLICHT (seit 0.34.91): mit Loadouts spielt jeder eine Klasse;
    # wer ohne kommt, spielt KLASSE_PFLICHT_ERSATZ.
    klasse_pflicht=True,
    # So lange gilt eine angeforderte Waffe als gehalten, bis der Gastgeber
    # sie bestaetigt (Gruppen-Hotbar, seit 0.34.87).
    waffe_soll_gilt=0.6,
    # Der Raketenwerfer. Aus, wenn der Gastgeber ihn nicht will - er
    # veraendert eine Runde, und das soll eine Entscheidung sein.
    rpg=False,
    rpg_lenkung=True,     # mit Zielerfassung, oder ungelenkt
    rpg_takt=75.0,        # Sekunden, bis ein neuer auf der Karte liegt
    # Seit 0.31: eine Runde, die vor ihrem Ende abbricht (Fenster zu,
    # Verbindung weg, der Gastgeber beendet), wird trotzdem gebucht - als
    # "abgebrochen", getrennt von den regulaeren. Erst ab so vielen
    # Sekunden: wer eine Runde aufmacht und gleich wieder zu, hat nicht
    # gespielt, und eine Zeile voller Nullen sagt nichts.
    abbruch_ab=5.0,
    # So oft schickt der Gastgeber jedem Gast seine Zahlen. Bricht die
    # Verbindung, bucht der Gast den letzten Stand - hoechstens so viele
    # Sekunden fehlen dann.
    zwischenstand_takt=2.0,
    team_abschuesse=30,       # Teamabschuesse bis zum Sieg in "team"
    rundenzeit=300.0,         # Sekunden je Runde, wenn nach Zeit gespielt wird
    abschuesse_ziel=20,       # Abschuesse bis zum Sieg, wenn danach gespielt wird
    wieder_nach=3.0,          # Sekunden bis zum Wiedereinstieg nach dem Tod
    punkt_abschuss=1,
    punkt_selbst=-1,          # wer sich selbst erledigt, zahlt drauf
    schutz=2.0,               # Sekunden unverwundbar nach dem Einstieg
    schutz_an=True,           # Vorgabe: der Gastgeber kann ihn abschalten
    abstand=160.0,            # so weit weg von anderen wird eingestiegen
    medkit_takt=12.0,         # Sekunden zwischen zwei Medkits
    medkit_hoechstens=4,      # so viele liegen gleichzeitig herum
    medkits_spawnen=True,     # legt der Gastgeber beim Aufmachen fest
    start_medkits=1,          # so viele hat man beim Einstieg dabei
    start_medkits_hoechstens=9,   # mehr laesst der Gastgeber nicht zu
    tafel_oben=74,            # wo der Punktestand anfaengt, unter den Ebenen
    blick_zurueck=4.0,        # so lange bleibt die Ansicht auf einer fremden Ebene
    # So lange geht nach einem Ebenenwechsel keiner mehr. Seit 0.27 haengt
    # die Treppe am Druck, nicht am Halten - die Sperre faengt nur noch
    # einen versehentlichen Doppeldruck ab und darf darum kurz sein.
    treppe_takt=0.5,
    # Einstiegszonen: jede Mannschaft bekommt einmal je Runde eine Seite
    # und behaelt sie. Aus so vielen Proben wird das Paar mit dem groessten
    # Abstand gewaehlt.
    zonen_proben=40,
    zonen_zug=1.0,            # wie stark die eigene Zone den Platz bestimmt
)

# Am Boden liegen und wieder aufgeholfen werden. Nur in pve.
#
# Der Sinn: ein einzelner Fehler soll einen nicht aus der Runde nehmen,
# aber er soll die anderen etwas kosten - naemlich die Zeit, in der sie
# nicht schiessen, sondern helfen.
# Der Weg durch den Router, fuer Runden ueber das Internet. Siehe
# dustfront/upnp.py - dort steht auch, warum es nur diese eine Moeglichkeit
# ohne eigenen Server gibt.
UPNP = dict(
    gruppe="239.255.255.250",   # die Adresse, an die alle UPnP-Geraete hoeren
    port=1900,
    suchzeit=2.0,             # so lange wird auf Antworten gewartet
    wartezeit=3.0,            # Zeitlimit je Anfrage an den Router
    puffer=8192,
    hoechstens=6,             # so viele Antworten werden angesehen
    dauer=7200,               # Sekunden, die die Freigabe gilt
    beschriftung="DUSTFRONT",   # so heisst die Freigabe im Router
)

# Rufen am Boden (E). Der Gefallene kann sonst nichts - aber er kann
# sagen, wo er liegt. Wer ihn nicht im Bild hat, sieht den Randpfeil
# aufleuchten; wer ihn im Bild hat, sieht ueber ihm ein Zeichen und die
# Figur zucken.
RUFEN = dict(
    laut=0.8,                 # Lautstaerke des Rufs (nur die eigene Seite hoert ihn, seit 0.34.164)
    sperre=1.5,               # so oft darf man rufen
    zeigen=1.1,               # so lange leuchtet der Ruf nach
    zucken=2.2,               # Pixel, so weit zuckt die Figur beim Ruf
)

# Einen Gefallenen ziehen. Gleiche Reichweite wie beim Aufhelfen - wer
# ihn aufheben koennte, kann ihn auch wegziehen, und umgekehrt.
ZIEHEN = dict(
    tempo=0.52,               # so viel Lauftempo bleibt dem Ziehenden
    leine=20.0,               # so weit hinter ihm liegt der Gezogene
    reisst=64.0,              # weiter weg, und er laesst los
    # Die Arme (seit 0.34.207, im Bildmass der Figur): von den Schultern
    # (so weit vor und neben der Mitte) bis hoechstens so weit nach vorn, die
    # Haende so weit auseinander - beim Aufhelfen enger, auf dem Verband.
    arm_schulter=(1.0, 5.0), arm_reich=17.0, hand_ziehen=3.5, hand_helfen=2.5,
    # Beim Ziehen fassen sie den Liegenden so weit vor seiner Mitte (an
    # Kragen und Weste), nicht in seiner Mitte.
    griff_vor=4.0,
)

REVIVE = dict(
    boden_leben=0.0,          # damit faengt man am Boden an
    boden_zeit=45.0,          # so lange haelt man durch, dann ist es vorbei
    # Seit 0.34.48 laenger (war 3): gemeldet "dass das Wiederbeleben etwas
    # bis deutlich laenger dauert und klarer sichtbar ist".
    dauer=5.5,                # so lange muss ein Helfer danebenstehen
    takt=5.0,                 # so schnell drueckt er dabei (Bogenmass je Sekunde, _haende_zeichnen)
    reichweite=28.0,          # so nah muss er sein
    halten=4.0,               # wer schon hilft, darf so viel weiter weg sein (0.34.55)
    danach_leben=40.0,        # mit so viel Leben steht man wieder auf
    schutz=2.0,               # Sekunden unverwundbar nach dem Aufstehen
    kriechen=0.35,            # so viel Tempo hat man am Boden noch
    # Aufgeben (seit 0.34.129, gewuenscht): wer am Boden liegt, haelt R so
    # lange gedrueckt, dann ist er tot und kommt neu (wie nach dem Verbluten).
    # RESPAWN im Escape-Menue tut dasselbe sofort, auch im Stehen. Wer kurz
    # davor (`wertung` s) von einem Gegner getroffen wurde, zaehlt fuer den
    # als Abschuss - sonst entzoege man sich so jedem Abschuss.
    aufgeben=2.5,
    wertung=8.0,
)

# Verwundete Bots im Testmodus (seit 0.34.40, Testmenue VERWUNDETE BOTS).
# Gemeldet: "dass immer Leichen von toten Gegnern gedroppt werden, nur bei
# den Bots ... die auch wiederbelebt werden koennen, aber dass die Bots
# priorisieren, sie erst in Sicherheit zu ziehen ... das soll nur einmal
# gehen. Danach eine neue Leiche, die ein bisschen anders aussieht und nach
# ein paar Sekunden despawnt. Und ein reanimierter Bot soll schwaecher sein,
# sich langsamer bewegen."
VERWUNDET = dict(
    boden_zeit=45.0,          # so lange liegt einer, bis er verblutet (s)
    leiche_zeit=6.0,          # so lange liegt die zweite Leiche, dann ist sie weg (s)
    danach_max=0.6,           # x Hoechstleben nach dem Wiederbeleben
    danach_tempo=0.75,        # x Lauftempo
    danach_fehler=1.4,        # x Zielfehler
    danach_abstand=80.0,      # so viel mehr Abstand haelt er (Aufgaben auf Distanz)
    bedrohung=320.0,          # Gegner so nah an einem Liegenden, die ihn sehen, bedrohen die Bergung
    # Einer holt ihn (seit 0.34.52, war 2), die anderen bleiben in Deckung -
    # gemeldet: sonst "wuerden sie ja alle quasi einfach dann gekillt", und
    # das Bergen waere eine Todesfalle.
    retter=1,                 # hoechstens so viele ziehen und helfen
    halten_radien=(36.0, 64.0, 100.0, 140.0, 190.0),   # so weit sucht, wer waehrenddessen in Deckung geht
    halten_richtungen=16,
    schutz_ohne_schuss=150.0,  # so viel Weg (px) ist ihm ein Platz wert, von dem aus er Feuerschutz geben kann (0.34.54)
    schutz_halten=20.0,       # ... und so viel lieber bleibt er bei der vorigen Stelle
    deckung_radien=(60.0, 100.0, 140.0, 190.0, 240.0),   # so weit sucht ein Retter Deckung fuer den Liegenden
    rauch_nah=70.0,           # Rauch so nah am Liegenden: die Bergung ist gedeckt
    dranbleiben=12.0,         # so lange bringen die Retter eine angefangene Bergung zu Ende (0.34.50)
    zu_ende=0.5,              # ab so viel Fortschritt hilft er auf, auch wenn ein Gegner auftaucht (0.34.55)
    deckung_rand=8.0,         # so weit daneben muss die Deckung auch noch halten (px, 0.34.52)
    deckung_richtungen=24,    # in so vielen Richtungen je Ring sucht er (war 12: der Schatten einer Kiste fiel dazwischen)
)

# Wellen im Mehrspieler. Anders als im Einzelspieler waechst die Welle mit
# der Zahl der Spieler - sonst ist dieselbe Welle zu viert ein Spaziergang.
WELLEN_MP = dict(
    pause=6.0,                # Sekunden zwischen zwei Wellen
    grund=4,                  # so viele Gegner in Welle 1 bei einem Spieler
    je_welle=0.35,            # plus 35 Prozent je weiterer Welle
    je_spieler=0.6,           # plus 60 Prozent je weiterem Spieler
    hoechstens=40,            # mehr werden nie gleichzeitig unterwegs
    brecher_ab=3,             # nur noch fuer den Notfall, siehe MISCHUNG
    brecher_anteil=0.22,

    # ── Nachschub statt einer einzigen Lieferung.
    #
    # Bisher stand die ganze Welle auf einmal auf der Karte. Das hatte
    # zwei Folgen, und beide waren schlecht: der Druck kam einmal und war
    # dann vorbei, und bei vierzig Gegnern auf einmal fiel die Bildrate.
    # Jetzt kommt sie in Schueben. Der erste ist sofort da, der naechste,
    # sobald genug vom vorigen liegt - so bleibt der Druck stehen,
    # solange die Welle laeuft.
    schub=6,                  # so viele kommen auf einmal
    schub_pause=3.2,          # Sekunden zwischen zwei Schueben
    schub_ab=10,              # erst ab so vielen Gegnern wird geschoben
    gleichzeitig=22,          # so viele stehen hoechstens zugleich da

    # ── Bosse
    boss_alle=5,              # jede fuenfte Welle bringt einen
    boss_ab=5,                # die erste Bosswelle
    boss_leben_je_spieler=0.55,   # plus 55 Prozent Leben je weiterem Spieler
    boss_leben_je_runde=0.30,     # plus 30 Prozent je durchlaufener Bossrunde
    boss_begleitung=0.45,     # so viel der normalen Welle kommt dazu
)

# Schwierigkeit fuer alles mit Wellen, vom Gastgeber gewaehlt.
#
#   anzahl    so viel mehr Gegner je Welle
#   leben     so viel mehr Leben je Gegner
#   schaden   so viel mehr Schaden - Schlag, Spuck, Platzen, Stampfer
#   tempo     so viel schneller. Leicht bleibt bei 1: sonst waere der
#             Renner langsamer als ein gehender Spieler, und genau das
#             ist sein Sinn.
#   boss      so viel mehr Leben fuer den Boss
#   pause     Sekunden zwischen zwei Wellen
#   frueher   um so viele Wellen kommen neue Gegnerarten frueher
#
# NORMAL ist genau das Spiel bis 0.26 - an ihm ist alles gemessen.
SCHWIERIGKEIT = {
    "leicht":   dict(name="LEICHT",   anzahl=0.70, leben=0.75, schaden=0.60,
                     tempo=1.00, boss=0.70, pause=9.0, frueher=0,
                     bot_fehler=1.35, bot_reaktion=1.30, zeit=1.25, kameraden=1),
    "normal":   dict(name="NORMAL",   anzahl=1.00, leben=1.00, schaden=1.00,
                     tempo=1.00, boss=1.00, pause=6.0, frueher=0,
                     bot_fehler=1.00, bot_reaktion=1.00, zeit=1.00, kameraden=0),
    "schwer":   dict(name="SCHWER",   anzahl=1.30, leben=1.20, schaden=1.30,
                     tempo=1.05, boss=1.35, pause=5.0, frueher=0,
                     bot_fehler=0.80, bot_reaktion=0.80, zeit=0.85, kameraden=-1),
    "albtraum": dict(name="ALBTRAUM", anzahl=1.60, leben=1.45, schaden=1.60,
                     tempo=1.10, boss=1.70, pause=4.0, frueher=1,
                     bot_fehler=0.65, bot_reaktion=0.65, zeit=0.70, kameraden=-2),
}
# Seit 0.34.179 gilt die Schwierigkeit auch fuer die neuen Spielarten (MODI
# stufen=True): wie gut die Bots zielen und wie schnell sie reagieren
# (`bot_fehler`, `bot_reaktion` - in STELLUNG nur die Angreifer), wie viel Zeit
# man hat (`zeit`: Bauzeit, Relais, Tragschrauber, Konvoi) und wie viele
# Kameraden in STELLUNG mitkaempfen (`kameraden`, dazu gezaehlt).
#
# Die Empfehlung, die das Menue neben der Schwierigkeit zeigt: je Spielart
# (sonst "koop", "pve" oder "team"), bis zu wie vielen Menschen welche Stufe passt.
STUFE_EMPFEHLUNG = dict(
    koop=((1, "leicht"), (3, "normal"), (5, "schwer"), (99, "albtraum")),
    pve=((1, "leicht"), (3, "normal"), (5, "schwer"), (99, "albtraum")),
    team=((2, "normal"), (6, "schwer"), (99, "albtraum")),
)


def empfohlene_stufe(modus: str, menschen: int) -> str:
    """Welche Schwierigkeit fuer so viele Menschen in dieser Spielart passt."""
    m = MODI.get(modus, {})
    tabelle = STUFE_EMPFEHLUNG.get(modus) or STUFE_EMPFEHLUNG[
        "koop" if m.get("koop") else "pve" if m.get("gegner") and not m.get("teams") else "team"]
    for bis, stufe in tabelle:
        if max(1, int(menschen)) <= bis:
            return stufe
    return tabelle[-1][1]
SCHWIERIGKEIT_VORGABE = "normal"


def gegner_verstaerkt(daten: dict, stufe: dict) -> dict:
    """Die Werte eines Gegners, mit einer Schwierigkeit verrechnet.

    Eine Kopie: die Tabelle selbst bleibt, wie sie ist, sonst wuerde jede
    Welle auf SCHWER die naechste noch einmal verstaerken. Schaden wird
    ueberall verrechnet, wo er steht - auch im Spuck, im Platzen und in
    der Faehigkeit eines Bosses.
    """
    d = dict(daten)
    d["schaden"] = d.get("schaden", 0.0) * stufe["schaden"]
    d["tempo"] = d.get("tempo", 0.0) * stufe["tempo"]
    for teil in ("fern", "platzt", "faehigkeit"):
        if isinstance(d.get(teil), dict):
            d[teil] = dict(d[teil])
            if "schaden" in d[teil]:
                d[teil]["schaden"] = d[teil]["schaden"] * stufe["schaden"]
    return d


# Woraus eine Welle besteht. Je Eintrag: ab welcher Welle es den Gegner
# gibt, und mit welchem Gewicht er dann gezogen wird.
#
# Gelesen wird das so: in Welle 1 gibt es nur Laeufer. Ab Welle 2 kommen
# Renner dazu, ab 3 Brecher, ab 5 Blaeher, ab 6 Speier. Die Gewichte
# verschieben sich mit der Welle - `steigt` ist der Zuschlag je Welle
# nach dem Auftauchen. Laeufer haben einen negativen: sie bleiben, aber
# sie machen mit der Zeit Platz.
#
# Warum ueberhaupt gestaffelt: weil ein Spieler in Welle 1 nicht fuenf
# Gegnerarten lernen kann. Jede Welle bringt hoechstens eine neue dazu,
# und zwischen zwei neuen liegt immer mindestens eine Welle zum Ueben.
MISCHUNG = (
    dict(art="laeufer", ab=1, gewicht=10.0, steigt=-0.55, mindestens=1.5),
    dict(art="renner",  ab=2, gewicht=2.0,  steigt=0.55),
    dict(art="brecher", ab=3, gewicht=1.2,  steigt=0.40),
    # ab=4 und nicht 5: Welle 5 ist die erste Bosswelle, und die ist
    # schon die neue Sache. Zwei neue Dinge in derselben Welle sind
    # eines zu viel.
    dict(art="blaeher", ab=4, gewicht=1.0,  steigt=0.28),
    dict(art="speier",  ab=6, gewicht=1.0,  steigt=0.30),
)

# ── Wo Gegner auftauchen
#
# Das war der eigentliche Fehler, und er fiel erst mit STAUBTAL auf.
# Gemessen auf 3840 x 2560 Pixeln: ein Gegner landete im Mittel 1477
# Pixel vom naechsten Spieler entfernt, also **zwanzig Sekunden**
# Fussmarsch, der weiteste 27 Sekunden - und vier von sechs auf einer
# Ebene, auf der niemand stand. Eine Welle war damit zwanzig Sekunden
# nichts und danach ein Troepfeln. Auf der kleinen Testkarte fiel das
# nie auf (Median 420 Pixel, sechs Sekunden), weil die Karte so klein
# ist, dass ein zufaelliger Punkt zwangslaeufig nah liegt.
#
# Die Stelle wird jetzt gesucht und nicht gewuerfelt, nach vier Regeln:
SPAWN = dict(
    nah=260.0,          # naeher nicht: sonst steht er im Gesicht
    weit=620.0,         # weiter nicht: sonst laeuft man Welle statt Kampf
    weit_boss=760.0,    # ein Boss darf von weiter kommen, man soll ihn sehen
    eigene_ebene=0.85,  # so oft auf der Ebene eines Spielers
    verdeckt_versuche=14,   # so oft wird eine Stelle ausser Sicht gesucht
    versuche=60,        # danach: irgendeine freie Stelle im Band
    marken="Z",         # Buchstaben in der Karte, die Spawnstellen sind
    marke_band=1.6,     # eine Marke zaehlt bis zum 1,6-fachen von `weit`
    marke_anteil=0.55,  # so oft wird eine passende Marke genommen
)

# Gegner-KI im Mehrspieler: mehrere Ziele statt einem.
GEGNER_MP = dict(
    ziel_haltezeit=2.5,       # so lange bleibt ein Gegner bei seinem Ziel
    gedraenge=0.55,           # Aufschlag je Gegner, der schon an dem Ziel haengt
    ebenen_strafe=420.0,      # so viel "weiter weg" zaehlt eine fremde Ebene
    boden_strafe=900.0,       # wer am Boden liegt, zieht kaum noch Gegner an

    # ── Wer nicht ankommt, wird umgesetzt.
    #
    # Das Ausweichen ist ein Faecher aus Proben und kein Wegesucher. Das
    # reicht fuer eine Kiste und ein Mauerstueck - an einem Plateau von
    # 32 mal 19 Kacheln reicht es nicht. Gemessen auf STAUBTAL: ein
    # Laeufer stand nach 120 Sekunden immer noch 323 Pixel entfernt auf
    # **derselben** Ebene wie die Spieler und kam nicht heran. Weil eine
    # Welle erst endet, wenn alle liegen, stand damit die ganze Runde -
    # in 300 Sekunden wurde Welle 2 nicht fertig.
    #
    # Ein richtiger Wegesucher waere die saubere Antwort und ein eigenes
    # Stueck Arbeit. Das hier ist die ehrliche: wer eine Weile nicht
    # naeher kommt, wird an eine frische Stelle gesetzt. Er ist dabei
    # ohnehin ausser Sicht, und die Welle laeuft weiter.
    stockt_ab=7.0,            # so lange ohne Fortschritt gilt als Haenger
    stockt_schritt=16.0,      # weniger Naeherung als das zaehlt nicht
    stockt_pruefung=1.0,      # so oft wird nachgesehen
    # Umgesetzt wird nur, wen gerade niemand sehen kann - und zwar schon
    # eine Weile nicht (seit 0.32.6, gemeldet: "despawnen in Sicht, auch
    # wenn sie nur ganz kurz ausser Sicht geraten"). "Sehen" heisst: im
    # Bildausschnitt irgendeines Spielers bei groesster Sichtweite, egal
    # auf welcher Ebene - von einem Plateau sieht man auf den Sand.
    unsichtbar_ab=5.0,        # so lange ausser Sicht, dann erst umsetzen
    sicht_halb=(700.0, 400.0),  # halber Bildausschnitt bei Zoom 2, mit Rand
)

# Begrenzte Munition. Der Gastgeber schaltet sie beim Aufmachen an.
MUNITION = dict(
    # Rund drei Nachladungen je Waffe. Vorher war es das Doppelte, und
    # damit war die Begrenzung keine: 279 Schuss im Vorrat merkt in einer
    # Testrunde niemand, und ein Vorrat, der nie sinkt, macht auch jede
    # Munitionskiste nutzlos - man kann nichts aufnehmen, was man nicht
    # braucht.
    vorrat={"repetierer": 42, "sturm": 90, "schrot": 18, "scharf": 10,
            "lmg": 200, "granate": 3, "rauch": 2, "molotov": 2, "blend": 2,
            "c4": 2,
            "brecheisen": 0,
            # Aus dem Waffenpaket (seit 0.34.62), ebenfalls rund drei
            # Nachladungen. Das Einwegrohr hat keinen Vorrat: eines ist eines.
            "revolver": 24, "zwillinge": 72, "mp": 96, "praezision": 30,
            "unterhebel": 28, "panzerbuechse": 6, "doppelflinte": 12,
            "autoschrot": 24, "minigun": 240, "granatwerfer": 6,
            "einwegwerfer": 0, "raketenbuendel": 12,
            # Seit 0.34.155: ein Tank Vorrat, damit Kisten auch ihn fuellen.
            "flammenwerfer": 240,
            # Seit 0.34.237, bis dahin vergessen: ohne Eintrag gab es mit
            # begrenzter Munition ein einziges Magazin und nie Nachschub - Bots
            # (immer knapp) hatten mit dem Bolzer genau einen Schuss. Der
            # Bolzer wie die anderen mit einem Schuss im Lauf.
            "bolzer": 6, "nagler": 108},
    kiste_takt=14.0,          # Sekunden zwischen zwei Munitionskisten
    kiste_hoechstens=4,
    kiste_gibt=0.5,           # so viel vom vollen Vorrat gibt eine Kiste
    # Regel MAGAZINE (seit 0.34.157, gewuenscht: "mit begrenzter Ammo soll die
    # Anzahl der Mags zur Verfuegung einstellbar sein, Standard 3"): `vorrat`
    # oben ist auf rund drei Nachladungen je Waffe abgestimmt - das ist
    # `magazine`. Eine andere Zahl skaliert ihn (vorrat_voll); Wurfwaffen und
    # C4 haben keine Magazine und bleiben.
    magazine=3,
    magazine_hoechstens=9,
)


def vorrat_voll(name: str, magazine: int = 3) -> int:
    """Der volle Vorrat einer Waffe ausserhalb des Magazins bei `magazine`
    Magazinen (Regel MAGAZINE, seit 0.34.157)."""
    basis = MUNITION["vorrat"].get(name, 0)
    if magazine == MUNITION["magazine"] or WAFFEN.get(name, {}).get("art") in ("wurf", "c4"):
        return basis
    return int(round(basis * magazine / float(MUNITION["magazine"])))

# Der Ziellaser der Panzerbuechse (seit 0.34.62), fuer alle sichtbar:
# Farbe und Deckkraft der Linie, der Punkt am Ende, wie weit vor der Figur
# er anfaengt und wie weit er hoechstens reicht.
LASER = dict(farbe=(232, 44, 32), staerke=120, punkt=(255, 96, 70), ab=30.0,
             weite=1600.0)            # 900 bis 0.34.95 - endete vor dem Bildrand

# Kurzer heller Blitz bei jeder Explosion (seit 0.34.64, gemeldet: die
# kleinen Explosionen des Raketenbuendels waren kaum zu erkennen). dauer
# in Sekunden, je_radius: so gross im Verhaeltnis zum Wirkungskreis,
# mindestens/hoechstens in Pixeln.
LICHTBLITZ = dict(dauer=0.11, je_radius=0.9, mindestens=22.0, hoechstens=120.0,
                  farbe=(255, 214, 150), kern=(255, 250, 230))

# Der Feuerball von Granate, C4 und kleiner Rakete (seit 0.34.228,
# effekte.knall): Zahl der Feuer-, Rauch- und Erdballen, der Brocken und der
# gluehenden Stuecke darunter.
KNALL = {
    "spreng": dict(groesse=1.0, feuer=9, rauch=7, erde=8, brocken=9, glut=5),
    "klein": dict(groesse=0.62, feuer=6, rauch=3, erde=4, brocken=4, glut=3),
    "c4": dict(groesse=1.5, feuer=14, rauch=11, erde=14, brocken=16, glut=9),
}

# Was im Bogen fliegt (seit 0.34.64): die Hoehe zeigt sich als Groesse UND
# als Versatz nach oben im Bild - gemeldet: "die Flugkurve geht nach unten
# auf dem Bildschirm, sollte nach oben gehen". `hoch` Pixel je Pixel Hoehe.
BOGEN = dict(bilder=("teil_granate40",), hoch=0.55)

# Das leere Rohr des Einweg-Raketenwerfers (seit 0.34.62): so lange liegt
# es nach dem Ausrutschen, so lange qualmt es hinten, wie oft eine
# Rauchflocke kommt und wie weit hinter der Mitte das offene Ende liegt.
ROHR = dict(liegen=8.0, qualm=2.5, qualm_takt=0.09, hinten=13.0)

# C4 ist ein kurzer Wurf ohne Abprallen. Der Zaehler startet erst, wenn
# der Brick an Boden oder Wand klebt; so ist die Ladezeit sichtbar nutzbar.
# ladezeit: so lange nach dem Kleben, bis der Zuender sie hochgehen laesst
# (seit 0.34.12 drei statt fuenf Sekunden).
C4 = dict(wurfweite=76.0, wurftempo=260.0, ladezeit=3.0,
          radius=158.0, schaden=210.0, schub=420.0)

# ══════════════════════════════════════════════════ HOEHE

# Hoehe jeder Ebene in Welt-Pixeln. Der Abstand zwischen zwei Ebenen
# entscheidet ueber drei Dinge: wie klein die untere gezeichnet wird, wie
# lange ein Sturz dauert und wie weh er tut.
#
#   0 -> 1   Boden hinauf in die erste Mech-Etage, sehr weit
#   1 -> 2   eine Etage im selben Rumpf, deutlich enger
EBENEN_HOEHE = [0, 118, 182, 238, 288]

# Ebenenwechsel ueber Treppe, Luke oder Aufzug (nicht durch einen Sturz).
# Bis 0.32.9 zog die Ansicht in rund einer halben Sekunde zur neuen Hoehe
# nach. Solange sie unterwegs war, galt die eigene Ebene als "darueber"
# oder "darunter": hinauf wurde sie ausgestanzt - die Figur war weg, nur
# der Laser blieb -, hinab war sie abgedunkelt und wurde erst langsam
# hell. Jetzt springt die Ansicht sofort, und das letzte Bild der alten
# Ebene blendet ueber diese Zeit aus.
EBENENWECHSEL = dict(
    ueberblenden=0.22,    # Sekunden, bis das alte Bild ganz weg ist
)

PERSPEKTIVE = dict(
    brennweite=430.0,     # je kleiner, desto staerker schrumpft die Tiefe
    dunkel=128,           # Helligkeit der Ebene darunter (255 = unveraendert)
    dunst=(20, 17, 26),   # kalter Schleier, der mit der Tiefe zunimmt
    dunst_staerke=0.42,
    tiefe_sichtbar=8,     # so viele Ebenen nach unten werden gezeichnet
    ausblenden=150.0,     # so weit ueber der Ansicht verschwindet eine Ebene
    # Hoeher als eine Etage ueber der Ansicht wird nur gezeichnet, was auf
    # einem geschlossenen Felsblock steht und oben so viele begehbare
    # Kacheln hat - eine Tafel, kein Mauerrand (seit 0.34.7).
    turm_flaeche=16,
    # Ein Plateau braucht oben mindestens so viele begehbare Kacheln. Ein
    # kleineres Stueck Etage ueber einer Mauer oder Kiste (die Stege der
    # Testkarte) ist ein Steg und kein Felsblock: es blendet mit der Etage
    # aus, statt als schmale Saeule stehen zu bleiben (seit 0.34.19).
    # Die kleinsten echten Plateaus (SCHNEEFELD) haben ueber 100.
    plateau_flaeche=16,
    massstab_schwelle=0.02,   # ab so viel Abweichung wird ein Wesen im Sturz
                              # ueberhaupt umgerechnet
)

# Die Felswand zwischen einem Plateau und dem Boden darunter (render.py,
# Renderer.klippen). Ein Plateau ist ein Felsblock, kein schwebender
# Deckel - bis 0.31 hing er versetzt und blass ueber seinem Sockel.
# Waende und Barrikaden stehen (seit 0.34.3, render.Renderer.
# _stehende_zeichnen). Bis dahin waren sie flache Kacheln wie der Boden:
# von oben auf dem Plateau sah eine Lehmmauer aus wie ein Weg, und von
# einer hoeheren Ebene aus war eine Wand unten nur ein dunkleres Feld.
# Jetzt hat jede eine Hoehe in Welt-Pixeln und wird wie die Plateaus in
# Perspektive gezeichnet: Oberseite vom Auge weg verschoben, dazwischen die
# Seiten, die dem Auge zugewandt sind. Senkrecht unter dem Auge sieht man
# keine Seite - dort traegt die Oberseite (Bild "<name>_oben") mit Kante.
#
# Schluessel ist der Bildname (Kartensatz beachtet), dann die Kachelart.
#   hoehe    Welt-Pixel ueber dem Boden
#   rahmen   (x, y, b, h) der Grundflaeche in der Kachel; der Rest ist Boden.
#            Seit 0.34.19 haelt nur sie auf (world.Welt.frei): an einen
#            Kaktus kommt man so nah heran, wie er gross ist, nicht bis zur
#            Kachelkante. Ihr Schatten hat dieselbe Form.
#   form     "block" (Kanten) oder "rund" (Fass)
#   fugen    so viele Querlinien auf jeder Seite (Steinlagen, Fassreifen)
STEHEN = {
    "wand":       dict(hoehe=24.0, rahmen=(0, 0, 32, 32), form="block", fugen=2),
    "sand_wand":  dict(hoehe=24.0, rahmen=(0, 0, 32, 32), form="block", fugen=2),
    "schnee_fels": dict(hoehe=24.0, rahmen=(0, 0, 32, 32), form="block", fugen=2),
    "kiste":      dict(hoehe=14.0, rahmen=(4, 4, 24, 24), form="block", fugen=1),
    "sand_kiste": dict(hoehe=14.0, rahmen=(5, 5, 22, 22), form="rund", fugen=2),
    # Seit 0.34.6. Gewachsener Fels ist hoeher als eine Mauer - man sieht
    # an der Hoehe, was gebaut und was gewachsen ist. Varianten (fels_2,
    # schrott_3 ...) finden ihren Eintrag ueber den Namen der Kachelart.
    "fels":       dict(hoehe=30.0, rahmen=(0, 0, 32, 32), form="block", fugen=3),
    "brocken":    dict(hoehe=13.0, rahmen=(4, 4, 24, 24), form="rund", fugen=0),
    "sandsack":   dict(hoehe=12.0, rahmen=(0, 0, 32, 32), form="block", fugen=1),
    "holzkiste":  dict(hoehe=16.0, rahmen=(3, 3, 26, 26), form="block", fugen=2),
    "kaktus":     dict(hoehe=20.0, rahmen=(7, 7, 18, 18), form="rund", fugen=0),
    "schrott":    dict(hoehe=14.0, rahmen=(0, 0, 32, 32), form="block", fugen=1),
    # Seit 0.34.131 (Saetze gruen und stadt): der Baum ist hoeher als jede
    # Mauer, haelt aber nur mit dem Stamm und dem dichten Teil der Krone.
    "feldstein":  dict(hoehe=22.0, rahmen=(0, 0, 32, 32), form="block", fugen=2),
    "moosfels":   dict(hoehe=30.0, rahmen=(0, 0, 32, 32), form="block", fugen=3),
    "baum":       dict(hoehe=28.0, rahmen=(5, 5, 22, 22), form="rund", fugen=0),
    "ziegel":     dict(hoehe=28.0, rahmen=(0, 0, 32, 32), form="block", fugen=2),
    "beton":      dict(hoehe=26.0, rahmen=(0, 0, 32, 32), form="block", fugen=2),
    "truemmer":   dict(hoehe=12.0, rahmen=(3, 3, 26, 26), form="block", fugen=0),
    "wrack":      dict(hoehe=15.0, rahmen=(4, 1, 24, 30), form="block", fugen=1),
    # Seit 0.34.185 (Satz festung, STELLUNG): die HESCO-Wall ist hoeher als
    # eine Feldsteinmauer, der Betonblock eine Deckung in Brusthoehe. Der
    # Panzerigel ist offen ("offen": nur sein Bild, kein Block darunter -
    # zwischen den Traegern sieht man den Boden).
    "hesco":      dict(hoehe=26.0, rahmen=(0, 0, 32, 32), form="block", fugen=3),
    "hesco_2":    dict(hoehe=26.0, rahmen=(0, 0, 32, 32), form="block", fugen=3),
    "hesco_3":    dict(hoehe=26.0, rahmen=(0, 0, 32, 32), form="block", fugen=3),
    "betonblock": dict(hoehe=17.0, rahmen=(2, 2, 28, 28), form="block", fugen=1),
    "betonblock_2": dict(hoehe=17.0, rahmen=(2, 2, 28, 28), form="block", fugen=1),
    "betonblock_3": dict(hoehe=17.0, rahmen=(2, 2, 28, 28), form="block", fugen=1),
    "panzerigel": dict(hoehe=6.0, rahmen=(3, 3, 26, 26), form="offen", fugen=0),
    "panzerigel_2": dict(hoehe=6.0, rahmen=(3, 3, 26, 26), form="offen", fugen=0),
    "panzerigel_3": dict(hoehe=6.0, rahmen=(3, 3, 26, 26), form="offen", fugen=0),
}

# Deckung (seit 0.34.26, world.Welt.schuss_halt / deckung). Jede feste
# Kachel haelt eine Kugel auf, mit ihrer Grundflaeche aus STEHEN - bis
# dahin nur Mauern und Fels. Gemeldet: "Alles, was eine Art Textur hat und
# etwas blocken sollte, sollte auch Schuesse blocken. So etwas wie die
# Explosion einer Granate sollte aber leicht durchgehen. Und eine
# Blendgranate sollte dadurch nur abgeschwaecht werden."
# Anteile dessen, was hinter einem Hindernis (Kiste, Sandsack, Fass) oder
# einer Mauer noch ankommt. Granate, Rakete, C4 und ein platzender Buggy;
# der Stampfer-Boss trifft weiter auch hinter Deckung (mit Absicht).
DECKUNG = dict(
    explosion_frei=1.0,
    explosion_hindernis=0.55,
    explosion_wand=0.2,       # bis 0.34.25 ging die Druckwelle ganz durch
    blend_hindernis=0.6,      # die Mauer haelt den Blitz weiter ganz ab
)

# Kartensaetze: welche Bilder eine Karte statt der gewoehnlichen nimmt
# (Kopf "satz:"). Seit 0.34.19 hier statt im Renderer: auch die Kollision
# braucht sie - eine Kiste ist in der Wueste ein rundes Fass und haelt
# darum rund auf (world.Welt.huelle).
KARTENSAETZE = {
    "": {},
    # "klippe": woraus die Wand zwischen Plateau und Boden ist. Seit
    # 0.35 in der Wueste gewachsener Fels, nicht die Lehmmauer.
    "wueste": {"boden": ("sand", "sand_2", "sand_3", "sand_4"),
               "wand": "sand_wand", "kiste": "sand_kiste", "klippe": "fels"},
    "schnee": {"boden": ("schnee", "schnee_2", "schnee_3", "schnee_4"),
               "wand": "schnee_fels"},
    # Seit 0.34.131: FLUSSTAL - Wiesen, Feldwege, bemooster Granit, Baeume,
    # Feldsteinmauern, Stege ueber das Wasser.
    "gruen": {"boden": ("gras", "gras_2", "gras_3", "gras_4"),
              "wand": "feldstein", "kaktus": "baum", "klippe": "moosfels",
              "bilder": {"fels": ("moosfels", "moosfels_2", "moosfels_3"),
                         "piste": ("feldweg", "feldweg_2", "feldweg_3", "feldweg_4"),
                         "kies": ("ufer", "ufer_2", "ufer_3", "ufer_4"),
                         "gestruepp": ("wiese", "wiese_2", "wiese_3", "wiese_4"),
                         "pflaster": ("gehweg", "gehweg_2", "gehweg_3")}},
    # Seit 0.34.131: KANALSTADT - Asphalt, Ziegelhaeuser, Betontruemmer,
    # Autowracks, Kanaele mit Bruecken, Parks mit Rasen und Baeumen.
    # Seit 0.34.135 ist der Boden der Bloecke heller Kopfstein ("hof") und
    # nicht Asphalt (gemeldet: "nicht erkennbar, was Teil des Gebaeudes und
    # was Teil der Strasse ist") - die dunkle Fahrbahn hebt sich ab.
    "stadt": {"boden": ("hof", "hof_2", "hof_3", "hof_4"),
              "wand": "ziegel", "kaktus": "baum", "klippe": "beton",
              "bilder": {"fels": ("beton", "beton_2", "beton_3"),
                         "brocken": ("truemmer", "truemmer_2", "truemmer_3"),
                         "schrott": ("wrack", "wrack_2", "wrack_3"),
                         "piste": ("strasse", "strasse_2", "strasse_3", "strasse_4"),
                         "kies": ("schutt", "schutt_2", "schutt_3", "schutt_4"),
                         "pflaster": ("gehweg", "gehweg_2", "gehweg_3"),
                         "gestruepp": ("rasen", "rasen_2", "rasen_3", "rasen_4"),
                         "dielen": ("fliesen", "fliesen_2"),
                         "wasser": ("kanal", "kanal_2", "kanal_3"),
                         "seicht": ("kanal_seicht", "kanal_seicht_2", "kanal_seicht_3"),
                         "gitter": ("kasernenplatz", "kasernenplatz_2", "kasernenplatz_3")}},
    # Seit 0.34.185: STELLUNG - FLUSSTAL, aber die Stellung selbst neu
    # (art_festung.py): HESCO-Wall statt Feldsteinmauer, Betonbloecke statt
    # Schrott, Panzerigel statt Findlingen, Betonplatten im Lager.
    "festung": {"boden": ("gras", "gras_2", "gras_3", "gras_4"),
                "wand": "hesco", "kaktus": "baum", "klippe": "moosfels", "schrott": "betonblock",
                "brocken": "panzerigel",
                "bilder": {"wand": ("hesco", "hesco_2", "hesco_3"),
                           "fels": ("moosfels", "moosfels_2", "moosfels_3"),
                           "schrott": ("betonblock", "betonblock_2", "betonblock_3"),
                           "brocken": ("panzerigel", "panzerigel_2", "panzerigel_3"),
                           "piste": ("feldweg", "feldweg_2", "feldweg_3", "feldweg_4"),
                           "kies": ("ufer", "ufer_2", "ufer_3", "ufer_4"),
                           "gestruepp": ("wiese", "wiese_2", "wiese_3", "wiese_4"),
                           "pflaster": ("betonboden", "betonboden_5", "betonboden_6", "betonboden_7",
                                        "betonboden_2", "betonboden", "betonboden_5", "betonboden_6",
                                        "betonboden_7", "betonboden_3", "betonboden_6", "betonboden_5",
                                        "betonboden_7", "betonboden_4", "betonboden")}},
}

# Kachelsaetze mit Varianten (seit 0.34.131): "bilder" ersetzt die
# Abwechslungsbilder einer Kachelart (KACHELN bilder) - in FLUSSTAL ist der
# Fels bemoost und die Piste ein Feldweg, ohne neue Kachelarten. Was ein
# Satz nicht nennt, bleibt, wie es ist.
def satz_bild(satz: dict, daten: dict, variante: int = 0) -> str:
    """Das Bild einer Kachelart in diesem Satz, mit Abwechslung."""
    bilder = satz.get("bilder", {}).get(daten["name"]) or daten.get("bilder")
    if bilder:
        return bilder[variante % len(bilder)]
    return satz.get(daten["bild"], daten["bild"])

# Wie hoch ueber dem Boden etwas in der Welt ist, in Welt-Pixeln (seit
# 0.34.5). Gebraucht nur fuer die Frage, ob eine Mauer es verdeckt
# (render.Renderer.verdeckt): was tiefer ist als die Mauer und vom Auge
# aus dahinter liegt, ist nicht zu sehen; was darueber fliegt, schon.
# Gezeichnet wird alles weiter an seinem Fusspunkt, wie die Figuren -
# sonst saehe ein Treffer am Bildrand aus wie ein Fehlschuss.
# So viele Effekt-Teilchen (effekte.py) gibt es hoechstens auf einmal; die
# aeltesten fallen weg. Die Werfer-Explosion allein braucht gut 3700 - und
# keiner davon darf fehlen, sonst fiele ihr Feuerball zuerst weg.
EFFEKTE_HOECHSTENS = 4500

HOEHEN = dict(
    lauf=12.0,            # Geschosse, Raketen, Muendungsfeuer: Laufhoehe
    funke=10.0,           # Funken fliegen um die Treffer- und Laufhoehe
    funke_dauer=10.0,
    glitzer_dauer=10.0,
    blut=6.0,
    staub=3.0,            # Staub wirbelt knapp ueber dem Boden
    huelse=0.0,           # Huelsen liegen am Boden
    partikel=6.0,         # alles uebrige
)

# Figuren mit Hoehe (seit 0.34.25, render.Renderer.figur_zeichnen): wie die
# stehenden Kacheln (STEHEN) in Perspektive - das Bild der Figur ist ihr
# Deckel und rueckt mit der Hoehe von der Bildmitte weg, darunter liegen
# dunklere Schichten als Seitenwand. Am Bildrand sieht man die Seite, in
# der Mitte steht man genau darueber. Hoehen in Welt-Pixeln wie bei STEHEN
# (Kiste 14, Kaktus 20). Nur das Bild: getroffen wird wie bisher.
# Seit 0.34.34 nur noch fuer Gegenstaende: Figuren (Spieler, Bots, Gegner,
# Bosse) sind wieder flach - gemeldet: "das ist doch nicht so gut".
FIGUREN_3D = dict(
    an=True,
    # Fahrzeuge flach (seit 0.34.94, gewuenscht): kein Aufbau in die Hoehe.
    buggy=0.0,
    beute=4.0,                # Medkit und was sonst am Boden liegt
    seite_unten=0.45,         # Helligkeit der Seitenwand am Boden (x mittlere Farbe)
    seite_oben=0.85,          # ... und unter dem Deckel
    seite_stufen=4,           # so viele Helligkeiten dazwischen
    schichten_max=10,         # Seitenwand aus hoechstens so vielen Schichten (Tempo)
)

KLIPPEN = dict(
    schichten=4,          # so viele Gesteinsbaender von oben nach unten
    abdunkeln=0.42,       # um so viel ist das unterste dunkler als das oberste
    fuge=0.72,            # die Linie zwischen zwei Baendern, so viel dunkler
    kante=1.45,           # die Oberkante faengt Licht, so viel heller
)

# Ein Fahrzeug faellt ueber eine Kante eine Ebene tiefer (seit 0.34.146,
# fahrzeug.Buggy.fahrzeug_sturz_beginnen). Bots fahren nie ueber eine Kante
# (ihre Wege meiden Loecher); Menschen schon, und leere Wagen, die geschoben
# werden. Er fliegt mit seinem Schwung weiter, kippt mit der Nase nach unten
# und schlaegt auf: Schaden am Wagen (Anteil seines vollen Lebens je 100 px
# Fallhoehe), an den Insassen und an jedem, auf den er faellt.
FAHRZEUG_STURZ = dict(
    schwung=0.85,         # so viel seines Tempos nimmt er in den Flug mit
    kippen=50.0,          # so weit (Grad) senkt sich die Nase bis zum Aufschlag
    wagen_je_100=0.16,    # Schaden am Wagen: Anteil des vollen Lebens je 100 px
    insassen_je_100=14.0, # Schaden an Fahrer und Mitfahrern je 100 px
    quetschen=90.0,       # wer darunter steht, bekommt so viel
    nachfedern=0.32,      # Sekunden, in denen er nach dem Aufschlag nachwippt
    ausrollen=0.35,       # so viel Tempo behaelt er nach dem Aufschlag
    suche_weit=140.0,     # so weit (px) sucht er unten einen Platz zum Landen
)

STURZ = dict(
    schwerkraft=980.0,    # Pixel je Sekunde im Quadrat, bestimmt die Falldauer
    luftsteuerung=0.55,   # so viel Bewegung hat man waehrend des Sturzes
    schaden_je_100=9.0,   # Schaden pro 100 Pixel Fallhoehe
    min_schaden=3.0,
    staub=22,             # Partikel beim Aufsetzen
    ruckeln=2.4,          # Grundwert des Kameraschlags, dazu die Hoehe
    staub_weite=46.0,     # so weit treibt der Aufschlag Staub ueber den Boden (px)
    abrutschen=140.0,     # Pixel je Sekunde, mit denen man im Flug an einem
                          # Hindernis unter sich zur Seite rutscht
)

# Zielhilfe: eine Linie von der Waffe zum Mauszeiger, mit Z auch darueber
# hinaus bis zur naechsten Wand.
TRACER = dict(
    # So weit wie der Scharfschuetze schiesst: die verlaengerte Linie soll
    # zeigen, wo der Schuss hingeht, und nicht vorher aufhoeren.
    weite=2200.0,
    farbe=(214, 64, 48),
    punkt=(255, 110, 86),  # der Fleck da, wo die Linie endet
    staerke=150,           # Deckkraft der Linie
)

# ══════════════════════════════════════════════════ INHALTE: Kacheln

# fest      blockiert Bewegung
# sicht     blockiert Schuesse und Sicht
# treppe    Zielebene relativ zur aktuellen, sonst None
# aufzug    Aufzugbild mit Treppenbedienung: E bringt eine Ebene weiter.
# bilder    mehrere Bilder einer Art, je Kachel eins nach ihrer Variante
#           (Ebene.variante) - sonst sieht man ein Muster
# weich     Bodenart ohne feste Kante (Piste, Kies): wo Sand angrenzt,
#           franst der Sand in sie hinein, statt dass eine Kachelkante
#           eine Linie zieht (render.Renderer._weicher_rand)
# seicht    (seit 0.34.131) Wasser bis zum Knie: begehbar und befahrbar,
#           aber so viel langsamer (Faktor auf das Tempo, K.WASSER)
# sperrt    (seit 0.34.131) tiefes Wasser: niemand geht oder faehrt hinein,
#           aber es ist kein Hindernis fuer Kugeln, Sicht und Wuerfe - man
#           schiesst ueber den Fluss, man geht nicht hindurch
LEER, BODEN, GITTER, WAND, KISTE, TREPPE_HOCH, TREPPE_RUNTER, LUKE, \
    AUFZUG_HOCH, AUFZUG_RUNTER, FELS, BROCKEN, SANDSACK, HOLZKISTE, \
    KAKTUS, SCHROTT, PISTE, KIES, PFLASTER, GESTRUEPP, DIELEN, \
    WASSER_SEICHT, WASSER_TIEF, BRUECKE = range(24)

KACHELN = {
    # Ein Loch: man kann darueber hinwegschiessen und hineinfallen, aber es
    # ist kein Boden. Wesen, die nicht fallen sollen, behandeln es als fest.
    LEER:          dict(name="leer",     fest=False, sicht=False, bild="leer",
                        loch=True),
    BODEN:         dict(name="boden",    fest=False, sicht=False, bild="boden"),
    GITTER:        dict(name="gitter",   fest=False, sicht=False, bild="gitter"),
    WAND:          dict(name="wand",     fest=True,  sicht=True,  bild="wand"),
    KISTE:         dict(name="kiste",    fest=True,  sicht=False, bild="kiste"),
    TREPPE_HOCH:   dict(name="treppe",   fest=False, sicht=False, bild="treppe_hoch",
                        treppe=+1),
    TREPPE_RUNTER: dict(name="treppe",   fest=False, sicht=False, bild="treppe_runter",
                        treppe=-1),
    LUKE:          dict(name="luke",     fest=False, sicht=False, bild="luke",
                        treppe=-1),
    # Die alten Aufzugbilder bleiben, die Bedienung nutzt wieder E und
    # wechselt genau eine Ebene wie eine Treppe.
    AUFZUG_HOCH:   dict(name="aufzug",   fest=False, sicht=False, bild="aufzug_tuer",
                        treppe=+1),
    AUFZUG_RUNTER: dict(name="aufzug",   fest=False, sicht=False, bild="aufzug_schacht",
                        treppe=-1),
    # Seit 0.34.6 fuer STAUBTAL: Gelaende und Kleinkram, damit eine Karte
    # nicht nur aus Sand, Mauer und Fass besteht. Gewachsener Fels ist
    # hoch und sichtdicht wie eine Mauer; was niedriger ist als ein
    # Mensch (Brocken, Sandsack, Kiste, Kaktus, Schrott), haelt auf wie
    # das Fass und verdeckt nicht. Bis 0.34.25 schoss man darueber hinweg;
    # seit 0.34.26 haelt es Kugeln auf wie alles Feste (DECKUNG).
    FELS:          dict(name="fels",     fest=True,  sicht=True,  bild="fels",
                        bilder=("fels", "fels_2", "fels_3")),
    BROCKEN:       dict(name="brocken",  fest=True,  sicht=False, bild="brocken",
                        bilder=("brocken", "brocken_2", "brocken_3")),
    SANDSACK:      dict(name="sandsack", fest=True,  sicht=False, bild="sandsack"),
    HOLZKISTE:     dict(name="holzkiste", fest=True, sicht=False, bild="holzkiste"),
    KAKTUS:        dict(name="kaktus",   fest=True,  sicht=False, bild="kaktus"),
    SCHROTT:       dict(name="schrott",  fest=True,  sicht=False, bild="schrott",
                        bilder=("schrott", "schrott_2", "schrott_3")),
    PISTE:         dict(name="piste",    fest=False, sicht=False, bild="piste",
                        bilder=("piste", "piste_2", "piste_3", "piste_4"), weich=True),
    KIES:          dict(name="kies",     fest=False, sicht=False, bild="kies",
                        bilder=("kies", "kies_2", "kies_3", "kies_4"), weich=True),
    PFLASTER:      dict(name="pflaster", fest=False, sicht=False, bild="pflaster",
                        bilder=("pflaster", "pflaster_2", "pflaster_3")),
    GESTRUEPP:     dict(name="gestruepp", fest=False, sicht=False, bild="gestruepp",
                        bilder=("gestruepp", "gestruepp_2", "gestruepp_3", "gestruepp_4")),
    DIELEN:        dict(name="dielen",   fest=False, sicht=False, bild="dielen",
                        bilder=("dielen", "dielen_2")),
    # Seit 0.34.131 fuer FLUSSTAL und KANALSTADT (gewuenscht: "gerne auch
    # seichtes Wasser"). Zeichen + und %.
    WASSER_SEICHT: dict(name="seicht",   fest=False, sicht=False, bild="seicht",
                        bilder=("seicht", "seicht_2", "seicht_3"), weich=True,
                        seicht=True),
    WASSER_TIEF:   dict(name="wasser",   fest=False, sicht=False, bild="wasser",
                        bilder=("wasser", "wasser_2", "wasser_3"), weich=True,
                        sperrt=True),
    # Bohlen einer Bruecke ueber das Wasser (Zeichen |): Boden, aber man
    # sieht durch die Fugen den Fluss darunter.
    BRUECKE:       dict(name="bruecke",  fest=False, sicht=False, bild="steg",
                        bilder=("steg", "steg_2")),
}

# Patronenhuelsen (seit 0.34.169, gemeldet: "die Munition, die an der Seite
# ausgeworfen wird ... beim Mech landet sie komisch auf dem Mech selber
# drauf. Ueberpruef alles, wo sie auf Sachen landen koennte"). Bis dahin
# flog eine Huelse ohne jede Pruefung und blieb liegen, wo sie ausrollte:
# auf dem eigenen Wagen oder Mech, in einer Mauer, auf tiefem Wasser.
# Jetzt (entities.huelse_werfen): liegt der Punkt, an dem sie ausrollt, auf
# einem Fahrzeug, rollt sie in Wurfrichtung herunter, bis `rand` px neben
# dem Blech (hoechstens `abrollen` px weiter); steht eine feste Kachel im
# Weg, prallt sie dort ab und bleibt davor liegen (mit `abprall` des
# Tempos zurueck); faellt sie ins Wasser oder in ein Loch, versinkt sie
# nach `sinken` s. Faehrt ein Wagen ueber eine liegende, zeichnet der
# Renderer sie nicht auf seinem Dach.
HUELSE = dict(rand=3.0, abrollen=90.0, abprall=0.3, sinken=0.3, schritt=3.0)

# Widerstand des Gelaendes (seit 0.34.169). Gewuenscht: "ordne dem Ganzen
# eine Stufe an Widerstand zu, damit wir spaeter direkt wissen, ob Sachen da
# durchschlagen sollten oder nicht". Je feste Kachelart eine Stufe; eine
# Waffe mit `durch_gelaende=n` geht durch alles bis Stufe n (world.Welt.
# schuss_halt, durch_bis). Die Stufe gilt fuer die Kachelart, in jedem
# Kartensatz gleich (der Kaktus der Wueste ist im Gruenen ein Baum).
#   0 frei        kein Hindernis (Boden, Wasser, Gestruepp ...)
#   1 sehr leicht Kaktus / Baum - ein Stamm, den eine Granate durchschlaegt
#   2 leicht      Holzkiste, Kiste / Fass
#   3 mittel      Sandsack, Schrott / Autowrack, Brocken / Truemmer
#   4 schwer      Mauer (Lehm, Ziegel, Feldstein)
#   5 massiv      gewachsener Fels, Beton
# Alles bis 3 ist niedriger als ein Mensch (sicht=False), ab 4 sichtdicht -
# so faellt `nur_hoch` der Panzerbuechse mit "durch bis Stufe 3" zusammen.
# Spaeter (Zerstoerung) haengt daran, was ein Wagen umfaehrt.
WIDERSTAND_NAMEN = ("FREI", "SEHR LEICHT", "LEICHT", "MITTEL", "SCHWER", "MASSIV")
WIDERSTAND = {
    KAKTUS: 1,
    HOLZKISTE: 2, KISTE: 2,
    SANDSACK: 3, SCHROTT: 3, BROCKEN: 3,
    WAND: 4,
    FELS: 5,
}


def widerstand(kachel: int) -> int:
    """Die Widerstandsstufe einer Kachelart (0 frei bis 5 massiv)."""
    if kachel in WIDERSTAND:
        return WIDERSTAND[kachel]
    d = KACHELN.get(kachel, {})
    return 4 if d.get("sicht") else (3 if d.get("fest") else 0)


# Zerstoerung (seit 0.34.170, zerstoerung.py). Gewuenscht: "etwas geht
# entweder gar nicht kaputt oder sofort" - kein Lebens-System (noch nicht:
# siehe docs/ZERSTOERUNG.md, dort steht die Idee fuer spaeter). Was kaputt
# geht, verschwindet ganz (Boden bleibt, kein Stumpf, kein Schutt); Splitter
# fliegen in einem Kegel in die Richtung der Kraft - Fahrtrichtung, Flug-
# richtung des Geschosses oder von der Explosion weg -, je mehr Kraft, desto
# enger, weiter und mehr. Splitter einer Mauer schaden ein wenig und stossen,
# alle anderen stossen nur.
#   material: welche Kachel wie heisst (FELS, BROCKEN, SCHROTT: nie kaputt)
#   explosion: je Ursache so viele px um den Zuendpunkt (bis zum naechsten
#              Punkt der Kachel) geht dieses Material kaputt. C4 klebt an der
#              Mauer und reisst ein grosses Loch (zum Breachen); der Werfer
#              zerstoert viel (er schiesst selten auf Mauern); die Granate nur
#              Baum, Holzkiste und - sehr nah - Sandsack; das Fass (Metall)
#              braucht mehr als eine Granate.
#   fahrzeug:  wer Baeume umfaehrt (nicht Buggy, Krad, Tragschrauber) und ab
#              welchem Tempo (px/s; Panzer und Mechs schon im Anlauf), wer
#              Holzkisten zermalmt und Sandsaecke schiebt (Panzer, Mechs)
#   splitter:  Kegel, Reichweite, Stoss, Schaden der Mauersplitter
ZERSTOERUNG = dict(
    material={KAKTUS: "baum", HOLZKISTE: "holz", KISTE: "fass", SANDSACK: "sandsack",
              WAND: "mauer"},
    explosion=dict(
        granate=dict(baum=72.0, holz=56.0, sandsack=26.0),
        klein=dict(baum=52.0, holz=42.0, sandsack=18.0),
        rakete=dict(baum=76.0, holz=64.0, sandsack=46.0, fass=40.0),
        maschinenkanone=dict(baum=40.0, holz=32.0),
        plasma=dict(baum=44.0, holz=34.0),
        panzer=dict(baum=84.0, holz=72.0, sandsack=60.0, fass=56.0, mauer=12.0),
        c4=dict(baum=110.0, holz=100.0, sandsack=96.0, fass=90.0, mauer=56.0),
        bombe=dict(baum=96.0, holz=84.0, sandsack=74.0, fass=70.0, mauer=34.0),
        werfer=dict(baum=104.0, holz=92.0, sandsack=84.0, fass=80.0, mauer=44.0),
        fahrzeug=dict(baum=72.0, holz=62.0, sandsack=40.0, fass=40.0),
    ),
    # So stark wirkt jede Ursache (0 bis 1): Kegel, Weite und Menge der Splitter.
    kraft=dict(granate=0.55, klein=0.4, rakete=0.7, maschinenkanone=0.35, plasma=0.4,
               panzer=0.85, c4=1.0, bombe=0.9, werfer=0.95, fahrzeug=0.6),
    fahrzeug=dict(
        baum_ab=dict(panzer=0.0, jagdpanzer=0.0, schreiter=0.0, brecher=0.0, glutstampfer=0.0,
                     bollwerk=0.0, panzerwagen=45.0, trosswagen=55.0, spulenwagen=50.0,
                     funkwagen=55.0, werfer=55.0, flakwagen=50.0, flakpanzer=0.0),
        holz=("panzer", "jagdpanzer", "flakpanzer", "schreiter", "brecher", "glutstampfer", "bollwerk"),
        voraus=5.0,               # so weit vor dem Wagen fuehlt er (px)
    ),
    splitter=dict(kegel_weit=70.0, kegel_eng=24.0, weite=(40.0, 140.0), stoss=(60.0, 260.0),
                  mauer_schaden=(6.0, 22.0)),
    # Die sichtbaren Truemmer (seit 0.34.172, gemeldet: "fliegen viel zu weit
    # und bleiben nicht liegen"): Stuecke aus dem Kachelbild, hoechstens so
    # schnell (px/s, bei schwacher und voller Kraft; die meisten viel
    # langsamer), sie bleiben liegen. `reste`: so viele fallen gleich dort,
    # wo die Kachel stand.
    truemmer=dict(tempo=(50.0, 190.0),
                  reste=dict(mauer=10, holz=5, fass=3, sandsack=6, baum=3)),
    # Holzkisten brennen (gewuenscht: "wenn sie laenger mit Feuer in Kontakt
    # kommt ... kontinuierlich, nicht nur einmal kurz"): Feuer an der Kiste
    # waermt sie um 1 je Sekunde, ohne kuehlt sie mit `abkuehlen`; ab `zuenden`
    # brennt sie `brenndauer` s (eine Brandflaeche darauf) und ist dann weg.
    brand=dict(zuenden=0.9, abkuehlen=0.6, brenndauer=6.0, radius=20.0,
               # Seit 0.34.220 (gewuenscht "Feuer zuendet mehr Gegenstaende an")
               # fangen auch Kakteen und Gestruepp Feuer - mit eigener Zeit bis
               # zum Zuenden und eigener Brenndauer. Gestruepp brennt zu Boden ab.
               andere={KAKTUS: dict(zuenden=1.6, brenndauer=5.0),
                       GESTRUEPP: dict(zuenden=0.45, brenndauer=3.0)}),
    # Fass (Metall): so oft prallt eine Kugel ab (mit Klang), statt stecken
    # zu bleiben; der Rest des Schadens nach dem Abprall.
    fass_abprall=0.35, fass_abprall_faktor=0.4,
    fass_winkel=35.0,         # nur flacher als so viele Grad zur Oberflaeche (Streifschuss)
    # Ein Abpraller taumelt und ist bald kraftlos: er fliegt hoechstens noch
    # so weit (px). Weiter flogen sie bis zu den eigenen Schuetzen zurueck und
    # drueckten sie in Deckung (Szene feuerschutz, gemessen).
    fass_abprall_weite=110.0,
    # Seit 0.34.220 (gewuenscht "Kugeln koennen abprallen"): auch an Mauer und
    # Fels prallt ein Streifschuss ab - nur ein sehr flacher (`stein_winkel`),
    # mit `stein_abprall` Anteil, danach so viel Schaden und so weit wie oben.
    stein_abprall=0.55, stein_winkel=22.0,
)

# Wasser (seit 0.34.131): wie sehr seichtes Wasser bremst. Tiefes sperrt
# ganz (KACHELN sperrt) - darum gibt es dort Furten und Bruecken.
WASSER = dict(
    seicht_tempo=0.62,        # zu Fuss
    seicht_fahrzeug=0.72,     # Fahrzeuge (Ketten und Raeder kommen besser durch)
    spritzer_takt=0.22,       # so oft spritzt es um einen, der im Wasser laeuft (s)
    # Schwimmen im tiefen Wasser (seit 0.34.140, gewuenscht): wer zu Fuss ist,
    # kommt hinein (Fahrzeuge weiter nicht), schwimmt langsam, kann dashen,
    # aber nicht schiessen, werfen oder schlagen. Ueber Wasser ist nur der
    # Kopf - nur der wird getroffen (`kopf_radius` statt des Koerpers).
    schwimmen=True,
    schwimm_tempo=0.45,       # Faktor auf das Lauftempo
    kopf_radius=5.0,          # so gross ist, was ueber Wasser getroffen werden kann (px)
    koerper_deck=165,         # wie deutlich der Koerper unter Wasser zu sehen ist (0 bis 255)
    koerper_farbe=(120, 170, 196), # so faerbt das Wasser ihn ein
    platsch=(26.0, 22, 130.0),     # beim Hineingehen: Weite (px), Tropfen, wie hoch sie spritzen (px/s)
)

# Wasser ohne Kachelraster (seit 0.34.209, gewuenscht: "Lass Wasser 10000x
# besser aussehen, entfern diesen Kachel-Look"). Bis dahin war jede
# Wasserkachel ein eigenes 32-px-Bild: man sah das Raster, und seicht und
# tief stiessen in Treppen aneinander. Jetzt malt wasser_bild.py die Flaeche
# je Bodenblock in einem Stueck: die Farbe laeuft mit der Tiefe weich vom
# Ufer zur Mitte, Ufer und Kante zum tiefen Wasser sind runde, leicht
# unregelmaessige Linien (Kanaele bleiben gerade), dazu Schaum am Ufer, ein
# nasser Saum an Land, Kiesel im Seichten, Wellen im Tiefen - alles am Weltort
# festgemacht, nichts wiederholt sich je Kachel - und Lichtfunken, die auf
# der Oberflaeche aufblitzen. Die Spielregeln haengen weiter an den Kacheln.
# Zahlen fuer Ufer und Kanten: Alphastufen (0 bis 255) des weichen Feldes,
# 128 ist die Kachelkante.
WASSER_BILD = dict(
    an=True,
    weich=1.6,            # so rund laufen Ufer und Kante um Ecken (Unschaerfe, in 8-px-Schritten)
    ufer_rauschen=40,     # so unregelmaessig ist das Ufer (0: genau die Kachelkante)
    tief_rauschen=46,     # ... und die Kante zum tiefen Wasser
    # Saeume in Pixeln (hoechstens 9, siehe wasser_bild.SAUM):
    schaum_breite=2,      # Schaum an der Uferlinie, auf der Wasserseite
    schaum_deck=130,      # so deutlich ist er (0 bis 255; in Fetzen, nie als Strich)
    welle_draussen=7,     # so weit draussen laeuft eine blasse Welle ans Ufer
    draussen_deck=40,     # ... so deutlich
    nass_breite=6,        # der dunkle, nasse Saum an Land
    nass_deck=78,         # so dunkel ist er (0 bis 255)
    kante_breite=22,      # die dunkle Abbruchkante vom seichten ins tiefe Wasser
    kante_deck=70,
    bett_deck=200,        # wie deutlich der Grund im seichten Wasser zu sehen ist
    flecken_deck=36,      # grosse, weiche dunklere Flecken: kein Wasser ist ueberall gleich
    wellen_deck=255,      # wie deutlich die Wellenkaemme im tiefen sind
    funkeln=32,           # Lichtfunken je Block voller Wasser (8 x 8 Kacheln)
    funkeln_tempo=(0.8, 2.2),   # so schnell blitzt ein Funke auf (Schwingungen je s)
    funkeln_ab=0.72,      # erst ueber diesem Wert der Schwingung ist er zu sehen
    # Je Kartensatz: eckig (Kanal mit Kaimauer statt Ufer), die Farben vom
    # Ufer ueber das Seichte bis zur tiefsten Stelle, Schaum, Wellen, Glanz.
    saetze=dict(
        gruen=dict(eckig=False, ufer=(104, 146, 132), seicht=(84, 132, 130),
                   tief_rand=(46, 96, 120), tief=(30, 70, 100), tiefst=(22, 54, 82),
                   schaum=(220, 238, 232), welle=(116, 166, 186), glanz=(214, 238, 244),
                   sand=(150, 156, 128), kiesel=((132, 128, 112), (110, 112, 100),
                                                 (148, 140, 118), (96, 100, 92))),
        stadt=dict(eckig=True, ufer=(80, 112, 106), seicht=(72, 106, 100),
                   tief_rand=(42, 72, 78), tief=(30, 56, 64), tiefst=(24, 46, 54),
                   schaum=(150, 168, 156), welle=(82, 116, 116), glanz=(176, 196, 184),
                   sand=(86, 96, 84), kiesel=((90, 84, 72), (70, 72, 66),
                                              (104, 92, 80), (64, 66, 62))),
    ),
)
WASSER_BILD["saetze"]["festung"] = WASSER_BILD["saetze"]["gruen"]

# ══════════════════════════════════════════════════ INHALTE: Waffen

# art: schuss | wurf | nahkampf. Alles Weitere haengt an dieser einen Zeile,
# eine neue Waffe ist ein Eintrag, keine neue Klasse.
WAFFEN = {
    "repetierer": dict(
        art="schuss",
        name="REPETIERER",
        schaden=26.0,
        takt=0.16,            # Sekunden zwischen zwei Schuessen
        magazin=14,
        nachladen=1.35,
        streuung=1.6,         # Grad
        streuung_lauf=3.4,    # Aufschlag, wenn man sich bewegt
        geschosse=1,
        tempo=690.0,
        # 0.32: 430 -> 560. Die genaueste Waffe nach dem Scharfschuetzen
        # reichte weniger weit als das Sturmgewehr (470) - damit hatte
        # sie keine Lage, in der sie die bessere Wahl war.
        reichweite=560.0,
        rueckstoss=38.0,      # Schub auf den Schuetzen
        kamera=1.6,           # Ruckeln
        huelsen=1,
    ),
    "schrot": dict(
        art="schuss",
        name="SCHROT",
        # 13 -> 11,5 je Kugel (seit 0.34.91, gewuenscht): neben den neuen
        # Waffen war sie zu stark - 80 statt 91 mit allen sieben.
        schaden=11.5,
        takt=0.62,
        magazin=6,
        nachladen=2.1,
        # Enger und weiter als frueher (7.5 Grad, 210 px). Sie bleibt die
        # Waffe fuer kurze Wege, trifft jetzt aber auch auf halber
        # Zimmerbreite noch mit mehr als zwei Kuegelchen.
        streuung=5.5,
        streuung_lauf=3.0,
        geschosse=7,
        tempo=560.0,
        reichweite=300.0,
        rueckstoss=150.0,
        kamera=4.2,
        huelsen=1,
    ),
    "sturm": dict(
        art="schuss",
        name="STURMGEWEHR",
        schaden=16.0,
        takt=0.085,           # rund 700 Schuss in der Minute
        magazin=30,
        nachladen=2.05,
        # Mehr Streuung (seit 0.34.91, gewuenscht: 2,2 / 3,6 vorher) - der
        # Allesgut-Griff sollte die neuen Waffen nicht ueberfluessig machen.
        streuung=3.0,
        streuung_lauf=4.6,
        streuung_dauerfeuer=4.5,   # Aufschlag, wenn man den Abzug haelt
        geschosse=1,
        tempo=760.0,
        reichweite=470.0,
        rueckstoss=22.0,
        kamera=1.0,
        huelsen=1,
    ),
    "scharf": dict(
        art="schuss",
        name="SCHARFSCHÜTZE",
        schaden=80.0,                 # seit 0.34.201 (vorher 98, gewuenscht: "80 Schaden reicht")
        takt=1.20,
        magazin=5,
        nachladen=2.7,
        # Aus der Hueffte streut sie wild. Rechte Maustaste halten zieht den
        # Streifen ueber fokus_dauer bis auf fokus_streuung zusammen.
        streuung=14.0,
        fokus_streuung=0.3,
        fokus_dauer=1.5,
        fokus_tempo=0.45,     # so langsam laeuft man im Fokus
        streuung_lauf=6.0,
        geschosse=1,
        tempo=1150.0,
        # Weiter, als man sehen kann: das Bild ist 640 Pixel breit, die
        # Karte diagonal rund 1600. Mit 2200 endet ein Schuss an einer
        # Wand oder am Kartenrand, nie an seiner eigenen Reichweite.
        reichweite=2200.0,
        rueckstoss=190.0,
        kamera=6.5,
        huelsen=1,
        scope=True,           # Zielfernrohr mit der rechten Maustaste (seit 0.34.96)
    ),
    "granate": dict(
        art="wurf",
        name="GRANATE",
        schaden=78.0,
        radius=78.0,          # Wirkungskreis
        takt=0.85,
        magazin=3,
        nachladen=3.2,
        wurf_min=60.0,        # naeher wirft man nicht
        wurf_max=260.0,        # weiter auch nicht
        reibung=1.15,         # wie schnell sie ausrollt
        flugzeit=1.05,        # danach zuendet sie, egal wo sie liegt
        kamera=8.0,
        rueckstoss=0.0,
        huelsen=0,
    ),
    "rauch": dict(
        art="wurf",
        name="RAUCHGRANATE",
        rauch=True,           # zuendet nicht, sondern qualmt
        schaden=0.0,
        radius=0.0,
        takt=0.9,
        magazin=2,
        nachladen=3.4,
        wurf_min=45.0,
        wurf_max=165.0,       # deutlich kuerzer als die Sprenggranate (260)
        reibung=1.8,          # und rollt schneller aus
        flugzeit=1.1,
        kamera=1.2,
        rueckstoss=0.0,
        huelsen=0,
    ),
    # ── MG ───────────────────────────────────────────────────────────
    #
    # Die schwerste Waffe im Spiel, und sie fuehlt sich auch so an. Wer
    # sie abfeuert, steht praktisch: das Lauftempo faellt auf ein Drittel,
    # und drehen laesst sie sich nur noch langsam. Dafuer wird sie, je
    # laenger man haelt, **genauer** - umgekehrt zu allem anderen hier.
    #
    # **Zwei Betriebsarten**, umschaltbar auf einer eigenen Taste. Was in
    # `modi` steht, ueberschreibt die Werte darueber; der Rest des Codes
    # sieht davon nichts und liest wie bisher `takt` und `streuung`.
    #
    #   dauer   Dauerfeuer mit Anlauf wie bei einer Minigun. Der erste
    #           Schuss kommt spaet, dann wird es schneller. Antippen
    #           bringt darum fast nichts - genau so gewollt: dieses Ding
    #           ist keine Waffe fuer einen Schuss.
    #   salve   Kurze Salven, vier Schuss fast gleichzeitig. Dazwischen
    #           kann man warten, im Stehen ist sie enger, und drehen geht
    #           ein Stueck besser. Die Betriebsart fuer den, der eine
    #           Stellung haelt statt einen Gang zu fegen.
    #
    # Abgeschwaecht in 0.29 (gemeldet: "macht teils mehr Schaden als die
    # Sniper"). So war es: 25 je Schuss, die Salve vier davon fast
    # gleichzeitig - 100 auf einen Klick, mehr als ein Scharfschuss (98) -,
    # und im Dauerfeuer 347 Schaden je Sekunde, fast doppelt so viel wie
    # das Sturmgewehr. Jetzt: 17 je Schuss (ein Hauch ueber dem
    # Sturmgewehr), die Salve zu dreien (51, rund ein halber Scharfschuss),
    # Dauerfeuer bei voller Drehzahl knapp unter dem Sturmgewehr. Was das
    # MG behaelt: das Magazin, die Reichweite, die Genauigkeit beim Halten.
    "lmg": dict(
        art="schuss",
        name="MG",
        # Je Schuss mehr als das Sturmgewehr (16) - so gewuenscht ("guter
        # Schaden"). Seine Staerke bezahlt es mit Anlauf, Gewicht und seit
        # 0.32 mit der kuerzeren Reichweite.
        schaden=17.0,
        tempo=1020.0,
        # 0.32: 1450 -> 1000. Mit dem engen Kegel nach dem Einschiessen
        # (0,9 Grad) war es auf 1450 Pixel ein zweiter Scharfschuetze mit
        # hundert Schuss. Jetzt bleibt die Weite dem Scharfschuetzen.
        reichweite=1000.0,
        magazin=100,
        nachladen=6.4,         # das dauert, und das soll es
        geschosse=1,
        huelsen=2,
        kamera=1.0,
        # 0.32: Das MG schiebt den Schuetzen kaum noch. Gemeldet: "dass das
        # MG einen so weit nach hinten drueckt, war so nicht gedacht ...
        # das ist ein sehr starkes Movement Tool". Es soll langsam machen
        # (gewicht_tempo), nicht schieben. Der alte Schub (30 je Schuss)
        # bleibt als erweiterte Rundenregel "MG-RUECKSTOSS SCHIEBT".
        rueckstoss=3.0,
        rueckstoss_voll=30.0,
        takt=0.075,
        streuung=7.0,
        streuung_lauf=5.0,
        # Was das MG ausmacht, unabhaengig von der Betriebsart.
        gewicht_tempo=0.32,    # so viel vom Lauftempo bleibt beim Feuern
        gewicht_drehen=64.0,   # Grad je Sekunde, mehr geht nicht
        modi=("dauer", "salve"),
        modus_daten={
            "dauer": dict(
                kurz="DAUER",
                takt=0.095,            # bei voller Drehzahl
                anlauf_takt=0.30,      # und am Anfang
                anlauf=1.15,           # Sekunden bis zur vollen Drehzahl
                anlauf_abbau=2.4,      # wie schnell sie wieder faellt
                streuung=7.5,
                streuung_ziel=0.9,     # so eng wird sie beim Halten
                streuung_dauer=2.6,    # so lange dauert das
                gewicht_tempo=0.28,
                gewicht_drehen=56.0,
            ),
            "salve": dict(
                kurz="SALVE",
                takt=0.9,              # zwischen zwei Salven
                salve=3,               # Schuesse je Salve
                salve_takt=0.032,      # fast gleichzeitig
                anlauf_takt=0.85,      # kein Anlauf: die erste Salve sitzt
                anlauf=0.01,
                anlauf_abbau=4.0,
                streuung=3.0,
                streuung_ziel=1.4,
                streuung_dauer=1.2,
                streuung_stand=0.55,   # im Stehen so viel davon
                gewicht_tempo=0.52,
                gewicht_drehen=92.0,
            ),
        },
    ),
    # ── Raketenwerfer ────────────────────────────────────────────────
    #
    # Kein Platz in der Hotbar: er liegt **einmal** auf der Karte, und wer
    # ihn aufhebt, traegt nur noch ihn - bis er geschossen hat. Das
    # Brecheisen bleibt auf F, sonst waere man voellig wehrlos.
    #
    # Eigenschaden ja, Mannschaftsschaden nein. Beides mit Absicht: wer
    # aus zwei Metern auf eine Wand schiesst, soll dafuer bezahlen, aber
    # niemand soll seine eigenen Leute mitnehmen koennen - eine Waffe,
    # die einmal in der Runde vorkommt, darf keine Runde ruinieren.
    "rakete": dict(
        art="rakete",
        name="RAKETENWERFER",
        schaden=150.0,
        radius=104.0,         # Wirkungskreis
        eigen_anteil=0.55,    # so viel davon bekommt man selbst ab
        takt=1.2,
        magazin=1,
        nachladen=0.0,        # nachgeladen wird nicht: eine ist eine
        tempo=330.0,          # langsam genug, dass man ausweichen kann
        reichweite=1800.0,
        flugzeit=5.0,
        kamera=8.0,
        rueckstoss=90.0,
        huelsen=0,
        streuung=0.6,
        # Lenkung. Nur, wenn der Gastgeber sie eingeschaltet hat.
        lenk_dreh=120.0,      # Grad je Sekunde, mehr schafft sie nicht
        lenk_ab=40.0,         # ab dieser Entfernung wird ueberhaupt gelenkt
    ),
    "blend": dict(
        art="wurf",
        name="BLENDGRANATE",
        # Sie macht keinen Schaden. Sie nimmt eine Sekunde - und eine
        # Sekunde ist in einem Gefecht sehr lang.
        blend=True,
        schaden=0.0,
        radius=0.0,
        takt=0.9,
        magazin=2,
        nachladen=3.2,
        wurf_min=60.0,
        wurf_max=260.0,
        reibung=1.2,
        flugzeit=1.35,        # laenger als eine Granate: man wirft sie voraus
        kamera=0.0,           # der Knall ruckelt nicht, er blendet
        rueckstoss=0.0,
        huelsen=0,
    ),
    "c4": dict(
        art="c4",
        name="C4",
        magazin=1,
        nachladen=0.0,
        takt=0.25,
        kamera=0.5,
        rueckstoss=0.0,
        huelsen=0,
    ),
    "molotov": dict(
        art="wurf",
        name="MOLOTOW",
        # Kein Sprengschaden. Das ist der ganze Punkt an dieser Waffe:
        # sie toetet niemanden im Wurf, sie **nimmt einen Ort weg**. Wer
        # durchlaeuft, brennt; wer wartet, verliert Zeit. Eine Granate
        # entscheidet einen Zweikampf, ein Molotow entscheidet, wo er
        # stattfindet.
        feuer=True,
        schaden=0.0,          # im Einschlag
        radius=0.0,
        takt=1.0,
        magazin=2,
        nachladen=3.6,
        wurf_min=55.0,
        wurf_max=225.0,
        reibung=1.5,
        flugzeit=0.95,        # zerbricht frueher als eine Granate zuendet
        kamera=1.4,
        rueckstoss=0.0,
        huelsen=0,
    ),
    "brecheisen": dict(
        art="nahkampf",
        name="BRECHEISEN",
        # Zwei Treffer toeten (2 x 60 > 100 Leben). Der Takt liegt knapp
        # ueber SPIELER["unverwundbar"] (0.6 s): mit den frueheren 0.40 s
        # lief jeder zweite Schlag in die Unverwundbarkeit des Getroffenen
        # und war umsonst - drei Schlaege fuer zwei Treffer. Jetzt sitzt
        # jeder Schlag, und ein Mann ist nach 0.62 s erledigt.
        # Seit 0.34.96 deutlich schwaecher (gewuenscht): das Brecheisen ist
        # nur noch der Notbehelf; wer im Nahkampf etwas will, waehlt eine
        # Nahkampfwaffe fuer F (Loadout, NAHKAMPF["waehlbar"]).
        schaden=26.0,
        takt=0.62,
        reichweite=36.0,
        winkel=80.0,          # Oeffnung des Schlags in Grad
        schwung=0.26,         # so lange dauert die Schlagbewegung im Bild
        schub=280.0,          # Rueckstoss auf das Ziel
        kamera=2.6,
        rueckstoss=0.0,
        magazin=0,            # braucht keine Munition
        nachladen=0.0,
        huelsen=0,
    ),

    # ── Aus dem Waffenpaket (seit 0.34.62) ─────────────────────────────
    #
    # Zwoelf Eintraege aus `dustfront_waffen` (Schusswaffen und Werfer).
    # Die Zahlen sind ein erster Vorschlag: das Paket laesst sie bewusst
    # offen ("Werte mit dem Besitzer entscheiden"). Neu gegenueber den
    # alten Waffen sind nur Schalter, die der Code liest:
    #
    #   klang            welcher Schussklang (sonst "schuss_<name>")
    #   zweite_hand      rechte Maustaste feuert die zweite Waffe (eigener Takt)
    #   beide_laeufe     rechte Maustaste feuert beide Laeufe auf einmal
    #   nachladen_einzeln  `nachladen` ist die Zeit je Patrone; ein Schuss
    #                    unterbricht das Laden
    #   abfall_ab, abfall_rest  ab dieser Strecke wird der Schaden kleiner,
    #                    bis auf diesen Anteil am Ende der Reichweite
    #   tempo_faktor     so viel schneller laeuft, wer sie traegt
    #   fokus_schuss     so viel vom Zielen bleibt nach einem Schuss (sonst 0.25)
    #   fokus_mittellinie  die helle Linie in der Mitte des Kegels
    #   durchschlag      durch so viele Koerper geht ein Schuss
    #   durch_deckung    niedrige Deckung (Kisten, Sandsaecke) haelt ihn nicht
    #   gegen_fahrzeug   voller Schaden am Blech statt kugel_anteil
    #   laser            ein Ziellaser, den alle sehen
    #   stoss            so viel staerker schiebt ein Treffer
    #   einweg           ein Schuss, danach liegt das Rohr am Boden
    #   schlingern       so viele Grad pendelt eine Rakete hin und her
    "revolver": dict(
        art="schuss",
        name="REVOLVER",
        # Wenige, schwere Schuesse. Fächern leert die Trommel auf einmal.
        schaden=40.0,
        takt=0.38,
        magazin=6,
        nachladen=2.6,        # das Nachladen dauert
        streuung=1.0,
        streuung_lauf=3.2,
        geschosse=1,
        tempo=740.0,
        reichweite=620.0,
        rueckstoss=55.0,
        kamera=2.6,
        huelsen=0,            # die Huelsen bleiben in der Trommel
        klang="schuss_revolver",
        modi=("gezielt", "faechern"),
        # Seit 0.34.138 faechert die rechte Maustaste immer (gemeldet: "mit der
        # Rechtstaste kann man immer noch nicht das komplette Magazin
        # abfeuern") - ohne erst den Feuermodus umzuschalten.
        zweit="faechern",
        # Seit 0.34.87 deutlicher getrennt (gemeldet: "die zwei Feuermodi
        # beim Revolver funktionieren nicht"): GEZIELT ist praezise,
        # FAECHERN leert die restliche Trommel in einem Zug.
        modus_daten={
            "gezielt": dict(kurz="GEZIELT", streuung=0.4, streuung_lauf=2.2),
            "faechern": dict(kurz="FÄCHERN", takt=0.9, salve=6, salve_trommel=True,
                             salve_takt=0.06, schaden=32.0,
                             streuung=9.0, streuung_lauf=10.0),
        },
    ),
    "zwillinge": dict(
        art="schuss",
        name="ZWILLINGE",
        # Eine Pistole je Maustaste, jede mit eigenem Takt. Wer abwechselnd
        # drueckt, schiesst doppelt so schnell - aber nie genau.
        schaden=17.0,
        takt=0.2,
        magazin=24,           # zwoelf je Pistole
        nachladen=2.2,
        streuung=3.0,
        streuung_lauf=3.6,
        geschosse=1,
        tempo=700.0,
        reichweite=420.0,
        rueckstoss=16.0,
        kamera=1.0,
        huelsen=1,
        klang="schuss",
        zweite_hand=True,
        hand_abstand=4.0,     # so weit liegt jede Muendung neben der Mitte
    ),
    "mp": dict(
        art="schuss",
        name="MASCHINENPISTOLE",
        # Fuer schnelle Vorstoesse: sehr schnell, im Laufen genau, macht
        # flinker - und verliert auf Distanz deutlich.
        schaden=11.0,
        takt=0.065,
        magazin=32,
        nachladen=1.8,
        streuung=3.0,
        streuung_lauf=1.2,
        geschosse=1,
        tempo=640.0,
        reichweite=400.0,
        abfall_ab=160.0,
        abfall_rest=0.45,
        rueckstoss=10.0,
        kamera=0.7,
        huelsen=1,
        klang="schuss_mp",
        tempo_faktor=1.08,
    ),
    "praezision": dict(
        art="schuss",
        name="PRÄZISIONSGEWEHR",
        # Halbautomat zwischen Repetierer und Scharfschuetze. Rechte
        # Maustaste schliesst den Kegel zu einer Linie; jeder Schuss
        # oeffnet ihn nur ein kleines Stueck (gemeldet in Runde 5 und 6).
        # 0.34.73: 38 -> 34, und die Reichweite 1200 -> 900 (siehe unten). Sie soll zwischen Repetierer und Scharfschuetze liegen, nicht neben dem Scharfschuetzen.
        schaden=34.0,
        takt=0.26,
        magazin=10,
        nachladen=2.3,
        streuung=7.0,
        fokus_streuung=0.0,
        fokus_dauer=0.9,
        fokus_tempo=0.6,
        fokus_schuss=0.88,
        fokus_mittellinie=False,
        streuung_lauf=3.0,
        geschosse=1,
        tempo=1000.0,
        reichweite=900.0,
        rueckstoss=45.0,
        kamera=2.2,
        huelsen=1,
        klang="schuss_repetierer",
    ),
    "unterhebel": dict(
        art="schuss",
        name="UNTERHEBELGEWEHR",
        # Patrone fuer Patrone geladen; wer schiesst, unterbricht das Laden.
        schaden=33.0,
        takt=0.48,
        magazin=7,
        nachladen=0.42,       # je Patrone
        nachladen_einzeln=True,
        streuung=1.3,
        streuung_lauf=3.0,
        geschosse=1,
        tempo=720.0,
        reichweite=600.0,
        rueckstoss=45.0,
        kamera=1.8,
        huelsen=1,
        klang="schuss_repetierer",
    ),
    "panzerbuechse": dict(
        art="schuss",
        name="PANZERBÜCHSE",
        # Durch leichte Deckung und mehrere Koerper, stark gegen Fahrzeuge.
        # Der Ziellaser verraet den Schuetzen, nach einem Fehlschuss ist er
        # lange wehrlos.
        # 0.34.73: 120 -> 70 gegen Figuren (zwei Treffer), gegen Fahrzeuge `fahrzeug_schaden`. Sie toetete auf 1600 px mit einem Schuss und war damit besser als der Scharfschuetze; gedacht ist sie gegen Fahrzeuge und grosse Gegner.
        # Seit 0.34.155 nur per Nachschub und dafuer staerker: 70 -> 95 gegen
        # Figuren, gegen Fahrzeuge 220 -> 235, schneller geladen (3,2 -> 2,6 s).
        schaden=95.0,
        takt=0.8,
        magazin=1,
        nachladen=2.6,
        streuung=0.3,
        streuung_lauf=6.0,
        geschosse=1,
        tempo=1500.0,
        reichweite=1600.0,
        rueckstoss=170.0,
        kamera=6.0,
        huelsen=1,
        muendung=1.6,
        klang="schuss_panzerbuechse",
        durchschlag=3,
        durch_deckung=True,
        # Seit 0.34.96: durch Mauern und Panzerung noch so viele Pixel
        # weiter (gewuenscht: "penetriert ein paar Meter"); der Laser endet
        # am ersten Hindernis.
        durchdringen=80.0,
        # 160 -> 220 (seit 0.34.95), 235 seit 0.34.155 - gegen Blech nur wenig mehr:
        # drei Treffer an der Seite fuer einen Panzerwagen (6 Punkte) bleiben.
        fahrzeug_schaden=235.0,
        gegen_fahrzeug=True,
        laser=True,
    ),
    "doppelflinte": dict(
        art="schuss",
        name="DOPPELFLINTE",
        # Linke Maustaste ein Lauf, rechte beide auf einmal. Danach lange laden.
        # 0.34.73: 15 -> 11 je Kugel. Ein Lauf (8 x 15 = 120) toetete aus der Naehe mit einem Schuss; jetzt braucht es beide Laeufe.
        schaden=11.0,
        takt=0.22,
        magazin=2,
        nachladen=2.4,
        streuung=6.0,
        streuung_lauf=3.0,
        geschosse=8,
        tempo=560.0,
        reichweite=250.0,
        rueckstoss=150.0,     # je Lauf
        kamera=4.2,
        huelsen=0,
        muendung=1.3,
        klang="schuss_doppelflinte",
        beide_laeufe=True,
    ),
    "autoschrot": dict(
        art="schuss",
        name="AUTOSCHROT",
        # Halbautomatisch: schwaecher je Schuss als Schrot, dafuer schnell
        # hintereinander - Druck statt Wucht, eine Gruppe wird zurueckgedraengt.
        # 0.34.73: 9 -> 7 je Kugel. 225 je Sekunde aus der Naehe war mehr als jede Waffe ausser der Minigun.
        schaden=7.0,
        takt=0.24,
        magazin=8,
        nachladen=2.8,
        streuung=6.5,
        streuung_lauf=3.2,
        geschosse=6,
        tempo=540.0,
        reichweite=270.0,
        rueckstoss=60.0,
        kamera=2.6,
        huelsen=1,
        klang="schuss_schrot",
        stoss=2.4,
    ),
    "minigun": dict(
        art="schuss",
        name="MINIGUN",
        # Anlauf, dann Dauerfeuer. Der Traeger steht fast und dreht kaum.
        # Das Paket sagt "kein Nachladen": ein Gurt, der so lange haelt
        # wie ein Gefecht, und sein Wechsel dauert.
        # 0.34.73 (Balancing): 12 -> 9. Bei voller Drehzahl 300 Schaden je Sekunde, im Dauerfeuer 173 - fast doppelt so viel wie das Sturmgewehr.
        # Seit 0.34.155 nur per Nachschub und dafuer staerker: 9 -> 11, weiter
        # (700 -> 820), schneller auf Drehzahl (1,5 -> 1,1 s).
        schaden=11.0,
        tempo=950.0,
        reichweite=820.0,
        magazin=240,
        nachladen=7.0,
        geschosse=1,
        huelsen=1,
        kamera=0.9,
        rueckstoss=2.0,
        takt=0.04,            # bei voller Drehzahl
        anlauf_takt=0.32,     # und am Anfang
        anlauf=1.1,
        anlauf_abbau=2.2,
        streuung=6.0,
        streuung_lauf=4.0,
        gewicht_tempo=0.2,
        gewicht_drehen=42.0,
        klang="schuss_minigun",
    ),
    "granatwerfer": dict(
        art="werfer",
        name="GRANATWERFER",
        # Granaten im Bogen bis zum Zeiger, ueber Kisten und Sandsaecke
        # hinweg, nie eine Ebene hinauf. Die Hoehe sieht man nur daran,
        # dass sie groesser wird. Ein Koerper laesst sie sofort zuenden.
        schaden=82.0,
        radius=72.0,
        takt=0.9,
        magazin=1,
        nachladen=2.0,
        wurf_min=70.0,
        wurf_max=430.0,
        reichweite=430.0,
        # 400 -> 340 (seit 0.34.87, gemeldet: "ein kleines bisschen
        # langsamer fliegen" - und dafuer frueher zuenden).
        tempo=340.0,          # Pixel je Sekunde ueber den Boden
        bogen=70.0,           # so hoch steigt sie in der Mitte
        koerper_hoehe=26.0,   # darunter trifft sie einen Koerper
        ueber_rand=2.0,       # so viel hoeher als die Kachel muss sie sein, um darueber zu gehen
        zuender=0.4,          # so lange liegt sie, bevor sie zuendet (0.7 bis 0.34.86)
        ausrollen=0.12,       # so viel vom Tempo bleibt beim Aufsetzen
        reibung=5.0,          # und so schnell rollt sie aus
        streuung=1.5,
        kamera=3.0,
        rueckstoss=70.0,
        huelsen=0,
        muendung=1.4,
        klang="schuss_granatwerfer",
    ),
    "einwegwerfer": dict(
        art="rakete",
        name="EINWEG-RAKETENWERFER",
        # Ungelenkt, ein einziger Schuss, danach liegt das Rohr am Boden.
        einweg=True,
        schaden=140.0,
        # Am Blech (seit 0.34.95): Hohlladung, gegen Fahrzeuge viel
        # staerker als gegen Figuren. Ein Panzerwagen haelt von vorn
        # oder der Seite einen Treffer aus, von hinten keinen; ein
        # Panzer zwei bis drei.
        fahrzeug_schaden=300.0,
        radius=96.0,
        eigen_anteil=0.55,
        takt=1.0,
        magazin=1,
        nachladen=0.0,
        tempo=360.0,
        reichweite=1600.0,
        flugzeit=4.6,
        kamera=8.0,
        rueckstoss=90.0,
        huelsen=0,
        streuung=0.8,
        # Zielerfassung (seit 0.34.192, gewuenscht: "Einwegwerfer kann auf
        # Luftziele einrasten"): rechte Maustaste halten wie beim
        # Raketenwerfer (K.ERFASSUNG), aber nur auf Fahrzeuge - am Boden und
        # in der Luft. Eine erfasste Rakete fliegt einem Heli nach und trifft
        # ihn dort oben; sie dreht traeger als die des Raketenwerfers, wer
        # quer wegfliegt, entkommt ihr. Gilt immer, auch ohne die Regel
        # MIT ZIELERFASSUNG (die gehoert zum Raketenwerfer auf der Karte).
        erfassen="fahrzeuge",
        # Seit 0.34.193 abgestimmt (gewuenscht: "ein Spieler soll das dodgen
        # koennen, wenn er gezielt bestimmte Kurven macht, soll aber recht
        # schwer sein"): gelenkt `lenk_tempo` statt `tempo`, schneller als
        # jeder Heli - davonfliegen geht nicht, auch nicht von ganz hinten
        # (deshalb fliegt sie gelenkt laenger, unten). Sie dreht so eng wie
        # der Tragschrauber; entkommen kann er nur mit dem rechten Manoever
        # (gemessen ohne Mauern, 8 Anflugrichtungen, 420 und 800 px, etwa
        # jeder fuenfte Haken): von vorn im rechten Moment hart abdrehen,
        # von der Seite frueh zu ihr hin, von hinten nur frueh wenden, solange
        # sie noch weit weg ist. Geradeaus, schwebend, weg von ihr oder zu
        # spaet trifft sie. Der Kampfheli ist dafuer zu traege.
        lenk_tempo=340.0,
        lenk_dreh=90.0,
        lenk_ab=20.0,
        # Die letzten so vielen Sekunden vor dem Einschlag fliegt sie
        # geradeaus (in Zeit, nicht in px: von hinten kommt sie langsam
        # naeher, eine Blindzone in px liesse dort jeden Kreis entkommen).
        lenk_ab_zeit=0.2,
        # Suchkopf: liegt das Ziel weiter als so viele Grad neben der
        # Flugrichtung (sie ist vorbeigeflogen), verliert sie es fuer immer.
        lenk_kegel=90.0,
        # Gelenkt fliegt sie laenger und weiter (ungelenkt `flugzeit`,
        # `reichweite`): sie ist nur 80 px/s schneller als der Tragschrauber
        # und muss ihn ueber die ganze Erfassungsweite (900 px) einholen.
        flugzeit_lenk=12.0,
        reichweite_lenk=4200.0,
    ),
    "raketenbuendel": dict(
        art="rakete",
        name="RAKETENBÜNDEL",
        # Sechs kleine, ungelenkte Raketen kurz nacheinander, die unruhig
        # fliegen: nah verheerend, auf Distanz wild gestreut.
        # Seit 0.34.155 nur per Nachschub und dafuer staerker: 38 -> 46, Radius
        # 40 -> 48, gegen Blech 55 -> 60 (eine Salve nimmt einem Panzerwagen das
        # meiste, aber nicht alles), schneller nachgeladen.
        schaden=46.0,
        radius=48.0,
        eigen_anteil=0.5,
        takt=1.4,
        magazin=6,
        nachladen=3.0,
        salve=6,
        salve_takt=0.11,
        tempo=300.0,
        reichweite=900.0,
        flugzeit=3.2,
        kamera=2.5,
        rueckstoss=30.0,
        huelsen=0,
        streuung=6.0,
        schlingern=16.0,      # Grad hin und her
        schlinger_takt=9.0,   # wie schnell (Bogenmass je Sekunde)
        # Im Flug groesser als das Teil im Paket, mit Flossen und Flamme -
        # gemeldet: "nicht wirklich als Raketen erkennbar" (0.34.64).
        bild="minirakete_flug",
        explosion="klein",
        # Seit 0.34.95 kleine Hohlladungen (vorher Spreng, gegen Blech
        # schwach): eine ganze Salve nimmt einem Panzerwagen fast alles.
        schadensart="hohlladung",
        fahrzeug_schaden=60.0,
    ),

    # ── Gegen Fahrzeuge (seit 0.34.65) ─────────────────────────────────
    #
    # `schadensart` sagt, welche Zeile von PANZERUNG gilt (ohne: Granaten
    # "spreng", Raketen "hohlladung", Kugeln "kugel"). `fahrzeug_schaden`
    # ersetzt `schaden`, wenn ein Fahrzeug getroffen wird.
    "haftladung": dict(
        art="wurf",
        name="HAFTLADUNG",
        # Klebt an allem, was sie im Flug beruehrt - Wagen, Figur, Boss -
        # und faehrt mit. Gegen Figuren eine kleine Granate, gegen Blech
        # das Staerkste, was man werfen kann.
        haftet=True,
        schaden=48.0,
        fahrzeug_schaden=190.0,
        schadensart="hohlladung",
        radius=46.0,
        takt=1.0,
        magazin=2,
        nachladen=3.8,
        # Seit 0.34.67 nach dem Paket: "viel laengere Zeit zur Explosion,
        # weiterer Flug ... primaer gegen Fahrzeuge". Sie blinkt immer
        # schneller (render, `blinkt`).
        wurf_min=40.0,
        wurf_max=240.0,
        reibung=2.2,          # und sie rollt kaum
        flugzeit=5.0,
        blinkt=True,
        kamera=5.0,
        rueckstoss=0.0,
        huelsen=0,
        explosion="klein",
    ),
    "emp": dict(
        art="wurf",
        name="EMP-GRANATE",
        # Kein Schaden. Jedes Fahrzeug im Kreis steht still (EMP), ohne
        # Motor, ohne Lenkung, ohne Waffen - Zeit fuer die Haftladung.
        emp=True,
        schaden=0.0,
        radius=0.0,
        takt=0.9,
        magazin=1,
        nachladen=4.5,
        # Paket: "laengerer Wurf, laengere Zeit zur Explosion, groesserer
        # Radius" (seit 0.34.67), mit schneller werdendem Blinken.
        wurf_min=60.0,
        wurf_max=300.0,
        reibung=1.3,
        flugzeit=2.0,
        blinkt=True,
        kamera=1.5,
        rueckstoss=0.0,
        huelsen=0,
    ),

    # ── Nahkampf und Werkzeug (seit 0.34.66) ───────────────────────────
    #
    # Aus dem Waffenpaket. Nahkampfwaffen liegen auf einem Platz der
    # Hotbar wie eine Schusswaffe (das Brecheisen bleibt auf F). Neue
    # Schalter:
    #
    #   zweit            was die rechte Maustaste tut ("bodenschlag")
    #   betaeubt         so lange ist der Getroffene gelaehmt (ZUSTAENDE)
    #   dash_faktor      so viel staerker trifft ein Schlag aus dem Dash
    #   saege            Dauerschaden, solange gehalten (Treibstoff = Magazin)
    #   nagelt           wer vor einer Wand getroffen wird, haengt fest
    #   bild_flug        das Bild im Flug statt der Leuchtspur
    "hammer": dict(
        art="nahkampf",
        name="VORSCHLAGHAMMER",
        # Langsam und schwer. Links ein Schlag, rechts auf den Boden: alles
        # ringsum fliegt weg, wie beim Stampfer des Koloss.
        # Seit 0.34.96 langsamer und stoesst weit weg (gewuenscht).
        schaden=72.0,
        takt=1.35,
        reichweite=44.0,
        winkel=80.0,
        schwung=0.48,
        schub=1100.0,
        kamera=3.5,
        rueckstoss=0.0,
        magazin=0,
        nachladen=0.0,
        huelsen=0,
        tempo_faktor=0.9,
        zweit="bodenschlag",
        boden_schaden=40.0,
        boden_radius=74.0,
        boden_schub=520.0,
        boden_takt=1.8,
    ),
    "schockstab": dict(
        art="nahkampf",
        name="SCHOCKSTAB",
        # Wenig Schaden, aber der Getroffene steht kurz still: kein
        # Schiessen, kein Ausweichen.
        schaden=14.0,
        takt=0.85,
        reichweite=38.0,
        winkel=60.0,
        schwung=0.22,
        schub=60.0,
        kamera=1.5,
        rueckstoss=0.0,
        magazin=0,
        nachladen=0.0,
        huelsen=0,
        betaeubt=1.4,
        tempo_faktor=1.04,
    ),
    "schlagring": dict(
        art="nahkampf",
        name="SCHLAGRING",
        # Sehr schnell und sehr nah. Aus dem Dash heraus trifft er hart.
        schaden=19.0,
        takt=0.28,
        reichweite=26.0,
        winkel=70.0,
        schwung=0.12,
        schub=120.0,
        kamera=1.2,
        rueckstoss=0.0,
        magazin=0,
        nachladen=0.0,
        huelsen=0,
        dash_faktor=2.6,
        dash_fenster=0.3,     # so lange nach dem Dash zaehlt er als "aus dem Dash"
        tempo_faktor=1.1,
    ),
    "kettensaege": dict(
        art="nahkampf",
        name="KETTENSÄGE",
        # Schadet, solange sie das Ziel beruehrt, und haelt es fest. Laut:
        # jeder in der Naehe hoert, wo sie laeuft. Braucht Treibstoff.
        saege=True,
        schaden=11.0,         # je Zug (`takt`)
        takt=0.1,
        reichweite=34.0,
        winkel=50.0,
        schwung=0.1,
        schub=30.0,
        kamera=0.6,
        rueckstoss=0.0,
        magazin=90,           # Treibstoff fuer 9 Sekunden
        nachladen=3.4,
        huelsen=0,
        laerm=620.0,          # so weit hoeren Bots sie
        tempo_faktor=0.92,
        f_schnitt=4.0,        # auf F ein Schnitt mit so viel x Schaden
        f_takt=0.55,
    ),
    "wurfmesser": dict(
        art="nahkampf",
        name="WURFMESSER",
        # Lautlos. Links zustechen, rechts werfen - geworfen bleibt es
        # liegen und muss wieder aufgehoben werden (`aufheben`).
        schaden=46.0,
        takt=0.42,
        reichweite=28.0,
        winkel=50.0,
        schwung=0.14,
        schub=80.0,
        kamera=0.8,
        rueckstoss=0.0,
        magazin=3,            # so viele Messer zum Werfen
        nachladen=0.0,
        huelsen=0,
        tempo_faktor=1.06,
        zweit="werfen",
        aufheben=True,
        wurf_schaden=62.0,
        wurf_tempo=520.0,
        wurf_weite=300.0,
        wurf_takt=0.5,
        bild_flug="wurfmesser_flug",
        lautlos=True,
        f_werfen=True,        # auf F immer geworfen (seit 0.34.96)
    ),
    "speer": dict(
        art="nahkampf",
        name="SPEER",
        # Grosse Reichweite, aber schmal. Geworfen liegt er am Boden, bis
        # man ihn holt.
        schaden=50.0,
        takt=0.75,
        reichweite=96.0,      # seit 0.34.96 grosse Reichweite (66 vorher)
        winkel=22.0,
        schwung=0.25,
        schub=200.0,
        kamera=1.6,
        rueckstoss=0.0,
        magazin=1,
        nachladen=0.0,
        huelsen=0,
        zweit="werfen",
        aufheben=True,
        wurf_schaden=95.0,
        wurf_tempo=470.0,
        wurf_weite=420.0,
        wurf_takt=0.8,
        bild_flug="speer_flug",
    ),
    "bolzer": dict(
        art="schuss",
        name="BOLZENSCHUSSGERÄT",
        # Aus dem Schlachthaus: nur aus allernaechster Naehe, dann sehr
        # stark und ohne Ruecksicht auf Deckung.
        schaden=105.0,
        takt=0.5,
        magazin=1,
        nachladen=1.3,
        streuung=0.0,
        streuung_lauf=0.0,
        geschosse=1,
        tempo=1600.0,
        reichweite=46.0,
        durch_deckung=True,
        rueckstoss=40.0,
        kamera=2.2,
        huelsen=0,
        stoss=2.0,
        klang="schuss_bolzer",
        muendung=0.4,
    ),
    "nagler": dict(
        art="schuss",
        name="NAGLER",
        # Langsame Naegel, denen man ausweichen kann. Wer dicht vor einer
        # Wand getroffen wird, haengt fest; die Naegel bleiben stecken.
        nagelt=True,
        schaden=20.0,
        takt=0.16,
        magazin=36,
        nachladen=2.8,
        streuung=2.2,
        streuung_lauf=3.0,
        geschosse=1,
        tempo=340.0,
        reichweite=520.0,
        rueckstoss=8.0,
        kamera=0.6,
        huelsen=0,
        klang="schuss_nagler",
        muendung=0.3,
        bild_flug="nagel_flug",
    ),
}

# ══════════════════════════════════════════════════ KLASSEN (seit 0.34.73)
#
# Gemeldet: "Klassensystem ... sehr viele Klassen, jede mit auswaehlbaren
# Waffen (nicht alle), Spezialfaehigkeiten/Buffs (Sanitaeter wirft
# Sanitaetstaschen, Supporter schwere stationaere Waffen + Munitionskisten)
# ... nicht jede Klasse nur eine Waffe/Granate."
#
# Jeder Satz der Ausruestung hat eine Klasse. FREI (Kennung "") ist die
# alte Ausruestung ohne Klasse: jede Waffe, kein Vorteil - so bleiben alle
# gespeicherten Saetze gueltig. Je Klasse:
#
#   waffen, wuerfe   woraus gewaehlt werden darf (je mehrere)
#   leben            x Leben          tempo     x Lauftempo
#   nachladen        x Nachladezeit   kuehlen   x Abkuehlzeit (Chor)
#   feuer            x Schaden durch Feuer      fahrzeug  x Schaden an Fahrzeugen
#   aufhelfen        x Zeit zum Aufhelfen       medkits   + Medkits
#   schild           traegt das Schild (SCHILD)
#   nahkampf         Faktor auf den Schaden der Waffe auf F (seit 0.34.99)
#   nahkampf_takt    Faktor auf die Pause zwischen zwei Schlaegen auf F
#   faehigkeit       was die Taste C hinlegt (ausruestung.py) und wie oft
#                    (Sekunden Pause). Seit 0.34.79 auch im Gefecht und in
#                    der Lobby (Regel KLASSEN-FAEHIGKEITEN).
# Seit 0.34.91 traegt jeder Satz eine Hauptwaffe und eine Seitenwaffe -
# gemeldet: "sidearms sind quasi irrelevant, weil man ja quasi auch zwei
# primarys nehmen kann". Manche Klassen haben dazu einen Platz fuer eine
# Spezialwaffe (`plaetze`); wer das Schild traegt, hat nur die
# Seitenwaffe (die zweite Hand haelt das Schild). Woraus je Platz gewaehlt
# wird, steht in `waffen` der Klasse; welcher Platz eine Waffe ist, in
# WAFFEN_PLATZ.
KLASSEN = {
    "schuetze": dict(name="SCHÜTZE", text="Kann alles gut, lädt schneller nach",
                     waffen=("sturm", "unterhebel", "mp", "repetierer", "revolver"),
                     wuerfe=("granate", "rauch", "blend"), nachladen=0.85,
                     faehigkeit=(("munitionskiste", 40.0),)),
    "sanitaeter": dict(name="SANITÄTER", text="Wirft Sanitaschen und hilft schneller auf",
                       waffen=("mp", "autoschrot", "repetierer", "revolver", "zwillinge"),
                       wuerfe=("rauch", "blend", "granate"), aufhelfen=0.6, medkits=1,
                       faehigkeit=(("sanitasche", 20.0),)),
    "unterstuetzer": dict(name="UNTERSTÜTZER", text="Schwere Waffen, Munitionskiste und Selbstschussanlage",
                          # Minigun und Raketenbuendel seit 0.34.155 nur per
                          # Nachschub - fuer den Spezialplatz der Granatwerfer.
                          waffen=("lmg", "sturm", "autoschrot", "repetierer", "minigun",
                                  "raketenbuendel", "granatwerfer"),
                          plaetze=("haupt", "seite", "spezial"),
                          wuerfe=("granate", "rauch", "kuller"), tempo=0.94, leben=1.1,
                          faehigkeit=(("munitionskiste", 30.0), ("geschuetz", 60.0))),
    "scharfschuetze": dict(name="SCHARFSCHÜTZE", text="Trifft weit und genau, markiert Gegner mit dem Fernglas",
                           waffen=("scharf", "praezision", "unterhebel", "repetierer", "revolver"),
                           wuerfe=("rauch", "knaller", "blend"), leben=0.9,
                           faehigkeit=(("horchposten", 45.0),)),
    "pionier": dict(name="PIONIER", text="Sprengt und baut: Fallen, Sandsäcke, mehr Schaden an Fahrzeugen",
                    waffen=("schrot", "autoschrot", "sturm", "nagler", "bolzer", "einwegwerfer"),
                    plaetze=("haupt", "seite", "spezial"),
                    wuerfe=("c4", "haftladung", "granate"), fahrzeug=1.2,
                    faehigkeit=(("sprengfalle", 25.0), ("stolperdraht", 30.0), ("sandsackwand", 30.0))),
    "panzerjaeger": dict(name="PANZERJÄGER", text="Der Albtraum jedes Fahrzeugs",
                         waffen=("mp", "unterhebel", "repetierer", "panzerbuechse",
                                 "einwegwerfer", "raketenbuendel"),
                         plaetze=("haupt", "seite", "spezial"),
                         wuerfe=("haftladung", "emp", "granate"), fahrzeug=1.3, tempo=0.95,
                         faehigkeit=(("kraehenfuesse", 25.0),)),
    "grenadier": dict(name="GRENADIER", text="Granatwerfer und eine Granate mehr",
                      waffen=("sturm", "mp", "doppelflinte", "repetierer", "revolver",
                              "granatwerfer"),
                      plaetze=("haupt", "seite", "spezial"),
                      wuerfe=("granate", "kuller", "gas", "molotov"), granaten=1,
                      faehigkeit=(("sandsackwand", 35.0),)),
    "flammentrupp": dict(name="FLAMMENTRUPP", text="Stark aus der Nähe und kaum zu verbrennen",
                         # Der Flammenwerfer seit 0.34.155 nur per Nachschub -
                         # fuer den Spezialplatz die Einwegrakete.
                         waffen=("doppelflinte", "schrot", "autoschrot", "repetierer",
                                 "flammenwerfer", "einwegwerfer"),
                         plaetze=("haupt", "seite", "spezial"),
                         wuerfe=("molotov", "gas", "rauch"), feuer=0.4, leben=1.1,
                         faehigkeit=(("kanister", 25.0),)),
    "spaeher": dict(name="SPÄHER", text="Schnell und mit Spähdrohne, dafür weniger Leben",
                    waffen=("mp", "praezision", "zwillinge", "revolver"),
                    wuerfe=("blend", "knaller", "emp"), tempo=1.1, leben=0.9,
                    nahkampf_takt=0.85,
                    faehigkeit=(("drohne", 45.0),)),
    "nahkaempfer": dict(name="NAHKÄMPFER", text="Viel Leben, harter Nahkampf auf F, Stacheldraht",
                        # Die Nahkampfwaffen liegen seit 0.34.96 auf F - jede
                        # Klasse waehlt dort frei. Damit der NAHKAEMPFER
                        # trotzdem der fuer den Nahkampf bleibt, schlaegt er
                        # seit 0.34.99 haerter und schneller zu.
                        nahkampf=1.4, nahkampf_takt=0.75,
                        waffen=("schrot", "doppelflinte", "autoschrot", "mp", "revolver",
                                "zwillinge", "flammenwerfer", "einwegwerfer"),
                        plaetze=("haupt", "seite", "spezial"),
                        wuerfe=("rauch", "blend", "schneeball"), leben=1.25, tempo=1.05,
                        faehigkeit=(("stacheldraht", 30.0),)),
    "techniker": dict(name="TECHNIKER", text="Energiewaffen kühlen schneller, mit Horchposten",
                      waffen=("kettenblitz", "spiegellaser", "nagler", "repetierer", "spule",
                              "kugelblitz"),
                      plaetze=("haupt", "seite", "spezial"),
                      wuerfe=("emp", "blend", "haftladung"), kuehlen=0.75,
                      faehigkeit=(("horchposten", 35.0), ("geschuetz", 70.0))),
    "schildtraeger": dict(name="SCHILDTRÄGER", text="Großes Schild vorn, dafür nur eine Seitenwaffe",
                          waffen=("repetierer", "revolver", "bolzer"),
                          plaetze=("seite",), nahkampf=1.15,
                          wuerfe=("blend", "rauch", "granate"), schild=True, leben=1.1,
                          faehigkeit=(("sandsackwand", 30.0),)),
    "fahrer": dict(name="FAHRER", text="Sein Fahrzeug hält mehr aus, streut Krähenfüße",
                   waffen=("mp", "autoschrot", "repetierer", "zwillinge"),
                   wuerfe=("rauch", "emp", "granate"), fahrzeug_schutz=0.85,
                   faehigkeit=(("kraehenfuesse", 20.0),)),
}
KLASSE_FREI = dict(name="FREI", text="Ohne Klasse: jede Haupt- und Seitenwaffe, aber keine Vorteile")

# Welcher Platz im Satz eine Waffe ist (seit 0.34.91): "haupt" (die
# Hauptwaffe), "seite" (Seitenwaffe - Pistolen, Werkzeug, leichter
# Nahkampf) oder "spezial" (nur fuer Klassen mit dem Platz dafuer).
WAFFEN_PLATZ = dict(
    {w: "haupt" for w in ("sturm", "schrot", "scharf", "lmg", "mp", "praezision",
                          "unterhebel", "doppelflinte", "autoschrot",
                          "kettenblitz", "spiegellaser")},
    **{w: "seite" for w in ("repetierer", "revolver", "zwillinge", "bolzer", "nagler")},
    **{w: "spezial" for w in ("minigun", "panzerbuechse", "granatwerfer", "einwegwerfer",
                              "raketenbuendel", "spule", "kugelblitz", "flammenwerfer")})
# Wie die Plaetze im Menue heissen und welche ein Satz ohne Klasse hat.
PLATZ_NAMEN = dict(haupt="HAUPTWAFFE", seite="SEITENWAFFE", spezial="SPEZIALWAFFE")
PLAETZE_VORGABE = ("haupt", "seite")
# KLASSE PFLICHT (Regel, seit 0.34.91): wer ohne Klasse kommt, spielt
# diese - mit den Waffen seines Satzes, soweit sie zu ihr passen.
KLASSE_PFLICHT_ERSATZ = "schuetze"

# Der Schildtraeger (seit 0.34.71, erst im Testmodus): ein grosses Schild
# vorn. Was von vorn kommt (die Richtung zum Schuetzen), haelt es zum
# groessten Teil ab; dafuer ist er langsamer und traegt nur eine Pistole.
# anteil: was durchs Schild noch ankommt - seit 0.34.77 7 % statt 15 %
# (gemeldet: "Schildtraeger sollen auf ihr Schild noch weniger Schaden
# bekommen").
SCHILD = dict(winkel=60.0, anteil=0.07, tempo=0.82, waffe="repetierer",
              # Was durchschlaegt (seit 0.34.86): so viel kommt trotz Schild
              # an, mit eigenem Klang. Gemeldet: "das Schild soll bei high
              # penetration Waffen einen Durchschlags-Sound machen und mehr
              # Damage durchlassen". Panzerbrechend (Kanone, Spule) immer
              # wenigstens `panzerbrechend`.
              durchschlag=dict(scharf=0.45, praezision=0.3, panzerbuechse=0.7,
                               spule=0.75, bolzer=0.5, revolver=0.15, unterhebel=0.15),
              panzerbrechend=0.7,
              # Wogegen es ueberhaupt hilft (seit 0.34.212, gemeldet: "nur
              # gegen Sachen, die wirklich von vorne kommen ... nicht gegen
              # Artillerie, Raketen, Granatwerfer, von oben"): Schadensarten
              # (K.PANZERUNG) von Kugeln, Granaten aus dem Rohr und Schlaegen.
              # Spreng, Hohlladung, Feuer, Gas ... gehen vorbei.
              haelt=("kugel", "panzerbrechend", "nahkampf"),
              # Seit 0.34.213 (gewuenscht: "frontale Hits wie die aus dem
              # Flammenwerfer noch immer abhalten und das Feuer nicht
              # durchlassen, nur das Feuer auf dem Boden nicht"): diese Arten
              # haelt es, wenn sie als Strahl aus einer Duese kommen
              # (schaden_an strahl=True) - der brennende Boden nicht.
              haelt_strahl=("feuer",),
              # So breit (px zu jeder Seite der Strahlmitte) faengt es einen
              # Strahl ab: wer dahinter steht, bekommt nichts, und der Strom
              # endet am Schild (Welt.schild_im_weg).
              schatten=13.0)

# Trupp-Vorlagen fuer den Testmodus (seit 0.34.71). Gemeldet: "Trupp mit
# Panzer oder Armored Truck, Schildtraeger ... Skins fuer jedes
# Truppmitglied ... weiterhin Standard-Trupps". Je Mitglied: (Aussehen,
# Waffe, Wurfwaffe, Schild?); das erste fuehrt den Trupp (mit Funk). Ein
# Fahrzeug bekommt seinen eigenen Fahrer, der nicht zum Trupp gehoert.
TRUPP_VORLAGEN = {
    "PANZERZUG": dict(fahrzeug="panzer", fahrer="panzerfahrer", mitglieder=(
        ("offizier", "repetierer", "rauch", False), ("grenadier", "granatwerfer", "granate", False),
        ("pionier", "sturm", "haftladung", False), ("mg_schuetze", "lmg", "granate", False))),
    "MOT. SCHÜTZEN": dict(fahrzeug="panzerwagen", fahrer="panzerfahrer", mitglieder=(
        ("gefreiter", "sturm", "rauch", False), ("schuetze", "sturm", "granate", False),
        ("sanitaeter", "mp", "rauch", False), ("scharfschuetze", "scharf", "blend", False))),
    "SCHILDWALL": dict(fahrzeug="", fahrer="", mitglieder=(
        ("offizier", "repetierer", "rauch", False), ("schildtraeger", "repetierer", "blend", True),
        ("schildtraeger", "repetierer", "blend", True), ("stadtkaempfer", "schrot", "granate", False),
        ("grenadier", "granatwerfer", "granate", False))),
    "SPÄHTRUPP": dict(fahrzeug="buggy", fahrer="wuestenschuetze", mitglieder=(
        ("funker", "praezision", "rauch", False), ("scharfschuetze", "scharf", "rauch", False),
        ("wachposten", "mp", "emp", False))),
    "STURMTRUPP": dict(fahrzeug="", fahrer="", mitglieder=(
        ("fallschirmjaeger", "sturm", "blend", False), ("stadtkaempfer", "autoschrot", "granate", False),
        ("fallschirmjaeger", "mp", "granate", False), ("pionier", "flammenwerfer", "molotov", False),
        ("gebirgsjaeger", "lmg", "rauch", False))),
}

# Bauen, Fallen, Aufklaerung, Sanitasche, Munitionskiste (seit 0.34.69,
# dustfront/ausruestung.py). Gemeldet: "erstmal nur fuer den Testmodus" -
# darum stehen sie nur im Spawner und gehen nicht ueber das Netz.
AUSRUESTUNG = dict(
    sandsack=dict(leben=320.0, radius=11.0, stuecke=3, abstand=20.0),
    stacheldraht=dict(laenge=64.0, breite=10.0, tempo=0.35, schaden=12.0,
                      # Gelegt wird er seit 0.34.201 am Zeiger (gemeldet: "beim
                      # Placement wird man immer von ihm getroffen", die Reihe lag
                      # laengs vor einem): hoechstens `weite` px weit, mindestens
                      # `nah`, quer zur Linie dorthin - und nie, wo jemand steht.
                      weite=150.0, nah=46.0),
    sprengfalle=dict(radius=14.0, verzoegerung=0.45, spreng_radius=82.0,
                     schaden=95.0, draht=80.0, sehen=70.0,
                     # Seit 0.34.202: der Stolperdraht wird am Zeiger gespannt
                     # (quer zur Linie dorthin, `draht_nah` bis `draht_weite`
                     # px weit), eine frisch gelegte Falle ist `zeigen` s lang
                     # fuer alle zu sehen (man weiss, wo sie liegt), und scharf
                     # blinkt sie alle `blinken` s.
                     draht_weite=130.0, draht_nah=40.0, zeigen=3.0, blinken=0.1),
    # Die Selbstschussanlage. Seit 0.34.201 deutlich schwaecher (gemeldet: "viel
    # zu stark, hat viel zu viele Leben und schiesst zu schnell, zu stark,
    # kann sich zu viel drehen"; vorher leben 220, reichweite 430, dreh 150,
    # takt 0.16, streuung 3, schaden 10, magazin 60, nachladen 4): sie deckt
    # nur noch `bogen` Grad vor sich (wohin sie beim Aufstellen schaute) -
    # von der Seite und von hinten kommt man an sie heran. Bots beschiessen
    # sie wie einen Gegner (bot_ziel).
    geschuetz=dict(leben=110.0, radius=10.0, reichweite=360.0, dreh=70.0,
                   kegel=5.0, takt=0.3, streuung=5.0, schaden=7.0, tempo=640.0,
                   magazin=24, nachladen=5.0, bogen=150.0),
    kanister=dict(leben=18.0, radius=7.0, brand_radius=74.0, schaden=40.0),
    # Seit 0.34.95 ein weiter Kreis und weiter Blick (vorher 90 und 260,
    # gemeldet: "bringt keinen Vorteil"): sie fliegt ueber ein ganzes
    # Viertel und markiert, wen sie unterwegs sieht. Das Tempo ist im
    # Bogenmass je Sekunde, am Rand also etwa 150 px/s.
    drohne=dict(leben=60.0, radius=9.0, kreis=230.0, tempo=0.65, sicht=340.0, fallen=1.2,
                such_takt=0.15, hinaus=110.0),   # px/s hinaus auf den Kreis
    horchposten=dict(leben=80.0, radius=8.0, weite=300.0, takt=1.0, bewegt=20.0),
    fernglas=dict(weite=700.0, kegel=18.0, kamera=0.45),
    markiert=2.5,             # so lange bleibt ein entdeckter Gegner markiert
    sanitasche=dict(radius=40.0, heilt=35.0, dauer=5.0, ladungen=3),
    munitionskiste=dict(radius=26.0, ladungen=4, pause=8.0),
    # Was nicht am Zeiger liegt wie die Drahtsperren, kommt so viele Pixel vor
    # die Fuesse und braucht dort so viel Luft (ausruestung.werkzeug_lage).
    vorn=26.0, vorn_rand=6.0,
)

# Die Faehigkeit in der Hand (seit 0.34.264, dustfront/werkzeug.py): C nimmt
# sie, dann zeigt die Vorschau, wohin sie kommt, Linksklick legt sie hin.
WERKZEUG_HAND = dict(
    passt=(236, 220, 150), wartet=(236, 178, 62), kein_platz=(230, 80, 60),   # der Umriss
    deckung=165, deckung_wartet=80,       # wie dicht das Bild darin steht (0 bis 255)
    kreis=70, bogen=70.0,                 # Deckkraft des Wirkkreises, Laenge der Linien am Bogen der Anlage
    # Von wo ein Gast gelegt hat, sagt er mit (er sieht sich selbst ein Stueck
    # weiter, als der Gastgeber ihn schon hat): hoechstens so weit daneben.
    gast_abstand=48.0,
)

# Wurfwaffen aus dem Paket (seit 0.34.67). Sie stehen in WAFFEN wie die
# Granate (art "wurf"); was sie besonders macht, steht hier.
WUERFE_PAKET = {
    "gas": dict(
        art="wurf", name="GASGRANATE",
        # Eine giftige Wolke, die langsam waechst und schadet, solange man
        # drinsteht. Zombies atmen nicht (Fraktion "feind").
        gas=True, schaden=0.0, radius=0.0, takt=0.9, magazin=1, nachladen=4.0,
        wurf_min=60.0, wurf_max=230.0, reibung=1.4, flugzeit=1.3,
        kamera=0.8, rueckstoss=0.0, huelsen=0, bild_flug="gas_flug"),
    "kuller": dict(
        art="wurf", name="KULLER",
        # Klein und unscheinbar, gerade gerollt. Zuendet, sobald jemand
        # nahe kommt, sonst nach einer Weile.
        # Seit 0.34.87: sie rollt ueber den Zeiger hinaus (`ueber_ziel`, sie
        # rollt eben) und zuendet etwas frueher (flugzeit 9 -> 6,5 s).
        kuller=True, schaden=72.0, radius=70.0, takt=0.9, magazin=2, nachladen=3.6,
        wurf_min=80.0, wurf_max=520.0, reibung=0.35, flugzeit=6.5, ueber_ziel=1.6,
        kamera=6.0, rueckstoss=0.0, huelsen=0, bild_flug="teil_kuller_wurf",
        scharf_nach=0.5, naehe=34.0),
    "knaller": dict(
        art="wurf", name="KNALLER",
        # Macht eine Weile Laerm wie ein Gefecht. Bots hoeren das und sehen
        # nach - so lockt oder taeuscht man sie.
        knaller=True, schaden=0.0, radius=0.0, takt=0.9, magazin=2, nachladen=3.0,
        wurf_min=60.0, wurf_max=260.0, reibung=1.4, flugzeit=1.2,
        kamera=0.3, rueckstoss=0.0, huelsen=0, bild_flug="teil_knaller_wurf",
        klang="knaller", muendung=0.5, knall_dauer=6.0,
        knall_takt=(0.08, 0.35), laerm=900.0),
    "schneeball": dict(
        art="wurf", name="SCHNEEBALL",
        # Harmlos, aber wer oft getroffen wird, friert kurz ein. Fliegt
        # gerade wie ein Messer.
        gerade=True, schaden=3.0, radius=0.0, takt=0.35, magazin=5, nachladen=1.6,
        wurf_min=40.0, wurf_max=330.0, wurf_tempo=430.0, reibung=0.0, flugzeit=2.0,
        kamera=0.2, rueckstoss=0.0, huelsen=0, bild_flug="schneeball_flug",
        kaelte=1, kaelte_bis=3, kaelte_fenster=4.0, gefroren=1.4),
}
WAFFEN.update(WUERFE_PAKET)

# Energiewaffen des Chors und der Flammenwerfer (seit 0.34.68). Statt
# eines Magazins werden die Chor-Waffen heiss (`kuehlt`): jeder Schuss
# macht Hitze (`magazin` Schuss passen hinein), in Ruhe kuehlt alle
# `abkuehlen` Sekunden ein Teil ab - seit 0.34.130 auch weggesteckt. Ist die
# Hitze voll, ueberhitzt sie: gesperrt fuer `ueberhitzt` Sekunden (laenger als
# ein Nachladen, gewuenscht wie die Quasar-Kanone: man nimmt solange eine
# andere Waffe), einmal der Kuehlton, danach ganz kalt. Nachladen gibt es
# fuer sie nicht mehr; `nachladen` bleibt fuer die Bots als Mass.
ENERGIE_PAKET = {
    "spule": dict(
        art="strahl", name="SPULENGEWEHR",
        # Halten laedt auf (die Linie ist fuer alle zu sehen), Loslassen
        # feuert einen Strahl ohne Flugzeit, der durch Waende geht.
        # Seit 0.34.87 abgeschwaecht (gemeldet: "komplett op"): 150 -> 95
        # Schaden, laenger laden, drei statt vier Schuss, und jede Mauer
        # und jeder Koerper auf der Linie kostet Kraft (`wand_verlust`,
        # `koerper_verlust`). Ein voll geladener Treffer ohne Hindernis
        # erledigt noch jeden, aber kaum mehr zwei hintereinander.
        # Seit 0.34.135 noch einmal schwaecher (gemeldet: "die Chor-Waffe, die
        # durch Waende schiesst, ist zu stark"): 95 -> 75 Schaden, jede Mauer
        # kostet 60 statt 40 Prozent, laenger laden.
        # Seit 0.34.155 nur per Nachschub und dafuer wieder stark: 75 -> 115,
        # schneller geladen (2,4 -> 1,7 s), Mauern kosten 45 statt 60 Prozent,
        # vier Schuss, weiter (760 -> 900).
        schaden=115.0, ladezeit=1.7, mindest=0.25, reichweite=900.0,
        wand_verlust=0.45, koerper_verlust=0.3,
        takt=0.9, magazin=4, nachladen=5.5, kuehlt=True, abkuehlen=3.4, ueberhitzt=7.5,
        tempo_beim_laden=0.55, kamera=5.0, rueckstoss=60.0, huelsen=0,
        streuung=0.0, streuung_lauf=0.0, geschosse=1, tempo=1.0,
        klang="schuss_spule", muendung=1.2, schadensart="panzerbrechend"),
    "kettenblitz": dict(
        art="kette", name="KETTENBLITZ",
        # Kurz aufladen, dann springt ein Blitz vom Getroffenen zum
        # naechsten und wird dabei schwaecher. Die Waffe gegen Horden.
        schaden=46.0, ladezeit=0.45, reichweite=320.0, kegel=14.0,
        spruenge=5, sprung=120.0, abfall=0.72,
        takt=0.25, magazin=8, nachladen=4.0, kuehlt=True, abkuehlen=1.2, ueberhitzt=5.5,
        tempo_beim_laden=0.8, kamera=2.0, rueckstoss=0.0, huelsen=0,
        streuung=0.0, streuung_lauf=0.0, geschosse=1, tempo=1.0,
        klang="schuss_kettenblitz", muendung=0.8, schadensart="kugel", tempo_faktor=0.92),
    "spiegellaser": dict(
        art="schuss", name="SPIEGELLASER",
        # Prallt an Waenden ab und wird mit jedem Abprall staerker - die
        # Waffe fuer Schuesse um die Ecke.
        schaden=24.0, takt=0.3, magazin=10, nachladen=3.5, kuehlt=True, abkuehlen=0.7, ueberhitzt=5.0,
        streuung=0.6, streuung_lauf=2.0, geschosse=1, tempo=900.0, reichweite=1300.0,
        rueckstoss=0.0, kamera=0.8, huelsen=0, klang="schuss_spiegellaser", muendung=0.6,
        abprall=3, abprall_faktor=1.4, bild_flug="laser_flug"),
    "kugelblitz": dict(
        art="kugel", name="KUGELBLITZ",
        # Eine langsame Kugel, die unterwegs staendig Blitze in mehrere
        # Richtungen schlaegt (auch ohne Ziel, bis an ihre Reichweite) und
        # am Ende gross platzt. Gut zu sehen, sperrt aber einen Gang.
        # Seit 0.34.130 stark abgeschwaecht (gemeldet: "viel zu OP"): Blitze
        # 18 -> 10 Schaden und 86 -> 58 px weit, 4 -> 3 Strahlen, das Platzen
        # 70 -> 40 Schaden in 96 -> 62 px.
        schaden=10.0, zap_radius=58.0, zap_takt=0.22, zap_strahlen=3,
        platzen_schaden=40.0, platzen_radius=62.0,
        takt=1.6, magazin=2, nachladen=5.0, kuehlt=True, abkuehlen=4.0, ueberhitzt=7.0,
        streuung=0.0, streuung_lauf=0.0, geschosse=1, tempo=120.0, reichweite=760.0,
        rueckstoss=20.0, kamera=2.5, huelsen=0, klang="schuss_kugelblitz", muendung=1.0,
        bild_flug="kugelblitz_flug"),
    "flammenwerfer": dict(
        art="flamme", name="FLAMMENWERFER",
        # Ein Feuerstrom auf kurze Distanz. Laesst brennende Streifen am
        # Boden, frisst Rauch, und wer den Traeger erwischt, bringt
        # vielleicht seinen Tank zur Explosion.
        # 4,5 je Zug, gut 75 je Sekunde, dazu der brennende Boden.
        # Seit 0.34.143 (gewuenscht: "Range ein kleines bisschen erhoeht,
        # ein bisschen mehr vom Boden anzuenden"): 150 statt 130 weit,
        # brennende Flecken doppelt so oft und nicht nur am Ende, sondern
        # entlang der Flamme (ab `streifen_ab` ihrer Laenge), etwas groesser.
        # Seit 0.34.155 nur per Nachschub (gewuenscht: "die Reichweite stark
        # erhoehen"): 150 -> 270 weit, 4,5 -> 5,5 je Zug.
        flamme=True, schaden=5.5, reichweite=270.0, winkel=24.0,
        takt=0.06, magazin=120, nachladen=4.2,
        streuung=0.0, streuung_lauf=0.0, geschosse=1, tempo=1.0,
        rueckstoss=0.0, kamera=0.4, huelsen=0, muendung=0.0,
        streifen_takt=0.15, streifen_radius=23.0, streifen_dauer=4.5, streifen_ab=0.45,
        rauch_fressen=1.0, tank_ab=0.2, tank_radius=64.0, tank_schaden=45.0,
        tempo_faktor=0.9),
}
WAFFEN.update(ENERGIE_PAKET)

# Wie der Flammenstrom aussieht (seit 0.34.95, wie im Waffenpaket,
# code/effekte/anim.js): viele Hitzeflecken, die aus der Duese fliegen,
# bremsen, wachsen und abkuehlen. Gezeichnet wird nicht jeder Fleck,
# sondern die Summe ihrer Hitze in Zellen zu 2 x 2 Pixeln - wo sie sich
# ueberlappen, verschmelzen sie zu einer Feuerzunge: innen fast weiss,
# aussen rot. Vorher flogen Funken, und genau das hatte der Besitzer im
# Paket schon einmal verworfen ("sieht eher aus wie Funken").
FLAMME = dict(
    dichte=180.0 / 170.0,     # Flecken je Sekunde je px/s Tempo (Paket: 180 bei 170)
    streuung=14.0,            # Grad, ganz (im Paket +-7)
    tempo_streuung=0.12,      # +- so viel vom Tempo (im Paket 150 bis 190)
    reibung=2.4,              # je Sekunde, wie im Paket
    weite=0.92,               # die Flecken kommen so weit wie die Reichweite mal das
    r_start=2.0, r_wachsen=16.0, r_max=(7.0, 10.0),
    dauer=(0.42, 0.54),       # so lange glueht ein Fleck
    zelle=2,                  # Pixel je Zelle
    gewicht=0.75,             # Hitze = (1 - d^2/r^2) * hitze^2 * gewicht
    rauschen=0.18,            # so viel zuengelt es, gewuerfelt 24-mal je Sekunde
    rausch_takt=24.0,
    # Ab welcher Hitze welche Farbe (heiss zuerst), wie PAL.flamme im Paket.
    stufen=((1.0, (255, 246, 204)), (0.74, (252, 214, 120)), (0.5, (240, 150, 44)),
            (0.3, (200, 82, 24)), (0.15, (120, 36, 14))),
    hoechstens=1500,          # mehr Flecken haelt die Welt nicht
)

# Wie Strahl, Blitz und Plasma aussehen (seit 0.34.68, render).
ENTLADUNG = dict(dauer={"spule": 0.22, "blitz": 0.16, "plasma": 0.3},
                 tuerkis=(90, 230, 220), kern=(230, 255, 252))

# Was gerade geworfen wird und liegen bleibt (seit 0.34.67): nach so
# vielen Sekunden kommt es von selbst zum Werfer zurueck.
WURFKOERPER = dict(zurueck=45.0)

# Die Gaswolke der Gasgranate (seit 0.34.67).
GAS = dict(radius=86.0, anfang=22.0, wachsen=3.0, dauer=13.0, schaden=9.0,
           farbe=(196, 214, 92), dunkel=(150, 170, 60), verschont="feind")

# Zustaende (seit 0.34.66, entities.zustand_setzen).
ZUSTAENDE = dict(
    boss_anteil=0.5,          # Bosse halten nur so viel davon aus
    genagelt=1.1,             # so lange haengt fest, wen der Nagler an die Wand naegelt
    nagel_wand=14.0,          # so nah muss die Wand hinter ihm sein
    saege_fest=0.25,          # so lange haelt die Kettensaege fest (je Zug erneuert)
)

# Wie eine Waffe in der Hand der Figur aussieht, von oben gesehen.
#
# In der Draufsicht sieht man von einer Waffe fast nur ihren Umriss, also
# zaehlen Laenge und Dicke. Genau das soll reichen, um auf einen Blick zu
# erkennen, was man gerade traegt - ohne in die Hotbar zu schauen.
#
#   lauf     wie weit sie ueber die Hand hinausragt, in Pixeln
#   dicke    Dicke des Laufs
#   schaft   wie weit sie hinter der Hand liegt
#   s_dicke  Dicke des Schafts
#   holz     True = brauner Schaft, False = Stahl
#   aufbau   ein Merkmal obendrauf, siehe art.py:
#            kammer | magazin | doppel | fernrohr | kugel | haken
# Seit 0.34.43: jedes Geschoss fliegt mit BEWEGUNG["geschoss"] (siehe dort).
for _w in WAFFEN.values():
    if _w.get("art") == "schuss":
        _w["tempo"] = _w["tempo"] * BEWEGUNG["geschoss"]

WAFFEN_HAND = {
    "repetierer": dict(lauf=17, dicke=3, schaft=9, s_dicke=4, holz=True,
                       aufbau="kammer"),
    "sturm":      dict(lauf=14, dicke=4, schaft=8, s_dicke=5, holz=False,
                       aufbau="magazin"),
    "schrot":     dict(lauf=14, dicke=5, schaft=9, s_dicke=6, holz=True,
                       aufbau="doppel"),
    "scharf":     dict(lauf=22, dicke=3, schaft=9, s_dicke=4, holz=True,
                       aufbau="fernrohr"),
    # Lang wie der Scharfschuetze, aber viel dicker, mit Kastenmagazin
    # und Zweibein. Man soll an der Hand sehen, was jemand traegt.
    "lmg":        dict(lauf=21, dicke=6, schaft=11, s_dicke=7, holz=False,
                       aufbau="zweibein"),
    # Ein Rohr, dick und stumpf, mit dem Sprengkopf vorn. Die
    # unverwechselbarste Silhouette im ganzen Spiel - und das soll sie
    # sein: wer eine Rakete traegt, ist von weitem zu erkennen.
    "rakete":     dict(lauf=24, dicke=8, schaft=6, s_dicke=5, holz=False,
                       aufbau="rohr"),
    "granate":    dict(lauf=0,  dicke=0, schaft=0, s_dicke=0, holz=False,
                       aufbau="kugel"),
    "rauch":      dict(lauf=0,  dicke=0, schaft=0, s_dicke=0, holz=False,
                       aufbau="buechse"),
    "molotov":    dict(lauf=0,  dicke=0, schaft=0, s_dicke=0, holz=False,
                       aufbau="flasche"),
    "blend":      dict(lauf=0,  dicke=0, schaft=0, s_dicke=0, holz=False,
                       aufbau="walze"),
    "brecheisen": dict(lauf=15, dicke=2, schaft=5, s_dicke=2, holz=False,
                       aufbau="haken"),
    # Keine Waffe, aber etwas in der Hand: waehrend ein Medkit angelegt
    # wird, haelt die Figur es statt der Waffe. Steht hier, damit es wie
    # jede Waffe eine Figur je Mannschaft bekommt.
    "medkit":     dict(lauf=0,  dicke=0, schaft=0, s_dicke=0, holz=False,
                       aufbau="koffer"),
}

# Die Waffen aus dem Waffenpaket (seit 0.34.61, `dustfront_waffen`, sechs
# Runden mit dem Besitzer abgestimmt). Gezeichnet in art_waffen.py. Jede
# bekommt eine Figur, die sie haelt (auch je Mannschaft und je Skin), und
# ein Zeichen fuer die Hotbar - auch die, die noch nicht spielbar sind:
# was davon schon schiesst, steht in WAFFEN. Die Hand zeichnet das Paket
# selbst (aufbau "paket"), darum stehen hier keine Masse, nur der Name
# (aus dem Paket; die drei Fraktionswaffen nach ihrer Fraktion).
PAKET_HAND = {
    "revolver": "REVOLVER", "zwillinge": "ZWILLINGE", "mp": "MASCHINENPISTOLE",
    "bolzer": "BOLZENSCHUSSGERÄT", "praezision": "PRÄZISIONSGEWEHR",
    "unterhebel": "UNTERHEBELGEWEHR", "nagler": "NAGLER", "doppelflinte": "DOPPELFLINTE",
    "autoschrot": "AUTOSCHROT", "panzerbuechse": "PANZERBÜCHSE", "minigun": "MINIGUN",
    "granatwerfer": "GRANATWERFER", "einwegwerfer": "EINWEG-RAKETENWERFER",
    "raketenbuendel": "RAKETENBÜNDEL",
    "spule": "SPULENGEWEHR", "kettenblitz": "KETTENBLITZ", "spiegellaser": "SPIEGELLASER",
    "kugelblitz": "KUGELBLITZ", "flammenwerfer": "FLAMMENWERFER",
    "gas": "GASGRANATE", "kuller": "KULLER", "haftladung": "HAFTLADUNG", "emp": "EMP-GRANATE",
    "knaller": "KNALLER", "wurfmesser": "WURFMESSER", "schneeball": "SCHNEEBALL",
    "hammer": "VORSCHLAGHAMMER", "speer": "SPEER", "kettensaege": "KETTENSÄGE",
    "schockstab": "SCHOCKSTAB", "schlagring": "SCHLAGRING",
    "sprengfalle": "SPRENGFALLE", "kraehenfuss": "KRÄHENFÜSSE", "geschuetz": "SELBSTSCHUSSANLAGE",
    "kanister": "BENZINKANISTER", "sandsack": "SANDSACKWAND", "stacheldraht": "STACHELDRAHT",
    "fernglas": "FERNGLAS", "spaehdrohne": "SPÄHDROHNE", "horcher": "HORCHPOSTEN",
    "sanitasche": "SANITASCHE", "munbeutel": "MUNITIONSKISTE",
    "auf_daempfer": "SCHALLDÄMPFER", "auf_fernrohr": "FERNROHR", "auf_trommel": "TROMMELMAGAZIN",
    "auf_zweibein": "ZWEIBEIN", "auf_laser": "LASER", "auf_unterlauf": "UNTERLAUF-GRANATWERFER",
    "goldene": "GOLDENE PISTOLE", "fraktion_k": "KOLONNE", "fraktion_c": "CHOR",
    "fraktion_w": "FREIE WERFTEN",
}
# Zeichen fuer die Hotbar gibt es auch fuer Munition, Fahrzeugteile und
# die Fundwaffen, die man nicht in der Hand haelt.
PAKET_SYMBOLE = tuple(PAKET_HAND) + (
    "mun_panzer", "mun_brand", "mun_hohl", "mun_leucht", "mun_leucht_rot",
    "mun_leucht_gruen", "mun_leucht_gelb", "mun_unterschall",
    "hecknebel", "nagelstreuer", "kartenwaffen",
)
# Was fliegt oder liegt: (Name, Mass). Nur, was schon gebraucht wird.
PAKET_TEILE = {
    "minirakete": (9, 5),       # Raketenbuendel
    "granate40": (7, 7),        # Granatwerfer
    "rohr_leer": (30, 9),       # das weggelegte Rohr des Einweg-Raketenwerfers
    "kuller_wurf": (8, 8),      # Kuller (seit 0.34.67)
    "knaller_wurf": (12, 12),   # Knaller (seit 0.34.67)
    # Bauen, Fallen, Aufklaerung (seit 0.34.69, erst im Testmodus)
    "horcher_k": (16, 16),
    "sackwand": (14, 34),
    "drohne_a": (22, 22),
    "drohne_b": (22, 22),
}
for _w in PAKET_HAND:
    WAFFEN_HAND[_w] = dict(aufbau="paket")
    BILD_MASS["spieler_" + _w] = BILD_MASS["spieler_sturm"]
for _w in PAKET_SYMBOLE:
    BILD_MASS["waffe_" + _w] = BILD_MASS["waffe_sturm"]
for _w, _m in PAKET_TEILE.items():
    BILD_MASS["teil_" + _w] = _m

# Jede Mannschaft bekommt ihre eigene Fassung jeder Spielerfigur. Sie sind
# damit einzeln durch eine Datei ersetzbar - wer `assets/spieler_rot_sturm.png`
# hinlegt, bekommt genau die eine Figur ausgetauscht, und der Rest bleibt.
for _team in TEAMS["kombi"]:
    _kurz = _team["name"].lower()
    BILD_MASS["spieler_%s" % _kurz] = BILD_MASS["spieler"]
    BILD_MASS["spieler_%s_boden" % _kurz] = BILD_MASS["spieler_boden"]
    BILD_MASS["leiche_%s" % _kurz] = BILD_MASS["spieler_boden"]
    for _w in WAFFEN_HAND:
        BILD_MASS["spieler_%s_%s" % (_kurz, _w)] = BILD_MASS["spieler_" + _w]

# Ziehen und Aufhelfen (seit 0.34.207, gemeldet: "die Arme ... passen
# ueberhaupt nicht zum Stil und haben nichts mit den Charakteren zu tun.
# Ausserdem sieht man dann auch noch die normalen Arme der Figur"): die
# Figur ohne Arme, die Waffe umgehaengt auf dem Ruecken. Die Arme zeichnet
# das Gefecht zum Liegenden hin, in den Farben der Figur
# (mehrspieler._haende_zeichnen, ZIEHEN arm_*).
BILD_MASS["spieler_greifen"] = BILD_MASS["spieler"]
for _team in TEAMS["kombi"]:
    BILD_MASS["spieler_%s_greifen" % _team["name"].lower()] = BILD_MASS["spieler"]

# Der Schlag mit dem Brecheisen als Figur (seit 0.32.8): die Gestalt haelt
# das Eisen mit beiden Haenden und schwingt es - je ein Bild fuer einen
# Winkel des Schwungs. Groesser als die gewoehnliche Figur, weil das Eisen
# ueber sie hinausragt; gezeichnet wird mittig wie jede Figur.
SCHWUNG_BILDER = 9
for _i in range(SCHWUNG_BILDER):
    BILD_MASS["spieler_schwung_%d" % _i] = (64, 64)
    for _team in TEAMS["kombi"]:
        BILD_MASS["spieler_%s_schwung_%d" % (_team["name"].lower(), _i)] = (64, 64)

# Der Buggy (seit 0.34.9, siehe FAHRZEUG): leer, mit Fahrer und mit einem
# Fahrer im Helm seiner Mannschaft. Schaut wie jede Figur nach +x.
BILD_MASS["buggy"] = (64, 64)
BILD_MASS["buggy_fahrer"] = (64, 64)
BILD_MASS["buggy_schatten"] = (64, 64)
BILD_MASS["buggy_wrack"] = (64, 64)
for _team in TEAMS["kombi"]:
    BILD_MASS["buggy_%s_fahrer" % _team["name"].lower()] = (64, 64)

# Panzer und Panzerwagen (seit 0.34.59, art_fahrzeuge.py). Wanne und Turm
# bzw. MG-Ring sind getrennte Bilder: der Aufbau dreht sich fuer sich.
# Leer, mit Insasse und mit einem Insassen je Mannschaft.
_fz_n = FAHRZEUG_BILD["flaeche"]
_fz_r = FAHRZEUG_BILD["ring_flaeche"]
for _name in ("panzer", "panzer_turm", "panzer_turm_fahrer", "panzer_wrack",
              "panzer_schatten", "panzerwagen", "panzerwagen_wrack",
              "panzerwagen_schatten"):
    BILD_MASS[_name] = (_fz_n, _fz_n)
BILD_MASS["panzerwagen_ring"] = (_fz_r, _fz_r)
BILD_MASS["panzerwagen_ring_fahrer"] = (_fz_r, _fz_r)
for _team in TEAMS["kombi"]:
    BILD_MASS["panzer_turm_%s_fahrer" % _team["name"].lower()] = (_fz_n, _fz_n)
    BILD_MASS["panzerwagen_ring_%s_fahrer" % _team["name"].lower()] = (_fz_r, _fz_r)
# Die Granate der Kanone, mit dicker Leuchtspur gezeichnet.
BILD_MASS["panzergranate"] = (12, 6)
BILD_MASS["flak_leer"] = (2, 2)          # die Flakgranate ist unsichtbar (Leuchtspur: effekte.py)
# Der Flakwagen (seit 0.34.114, art_neue_fahrzeuge.py): Wanne wie der Panzerwagen,
# die Lafette 128 gross (die Rohre ragen weit hinaus).
for _name in ("flakwagen", "flakwagen_wrack", "flakwagen_schatten"):
    BILD_MASS[_name] = (_fz_n, _fz_n)
for _name in ("flak_lafette", "flak_lafette_fahrer"):
    BILD_MASS[_name] = (128, 128)
for _team in TEAMS["kombi"]:
    BILD_MASS["flak_lafette_%s_fahrer" % _team["name"].lower()] = (128, 128)
# Der Flakpanzer (seit 0.34.203, art_flakpanzer.py): Wanne mit Ketten, der
# offene Turm mit dem Vierling so gross wie die Lafette.
for _name in ("flakpanzer", "flakpanzer_wrack", "flakpanzer_schatten"):
    BILD_MASS[_name] = (_fz_n, _fz_n)
for _name in ("flakpanzer_turm", "flakpanzer_turm_fahrer"):
    BILD_MASS[_name] = (128, 128)
for _team in TEAMS["kombi"]:
    BILD_MASS["flakpanzer_turm_%s_fahrer" % _team["name"].lower()] = (128, 128)
# Dekale des Effektsystems (seit 0.34.122, effekte.py).
for _i, _n in enumerate((28, 44, 64, 96)):
    BILD_MASS["fx_brand_%d" % _i] = (_n, _n)
for _i in range(8):
    BILD_MASS["fx_teil_%d" % _i] = (24, 24)
# Rotoren (seit 0.34.196): 3 Drehzahlstufen zu je 12 Stellungen.
for _i in range(36):
    BILD_MASS["rotor_schatten_%d" % _i] = (192, 192)
for _name in ("tragschrauber", "tragschrauber_fahrer", "tragschrauber_wrack", "tragschrauber_schatten"):
    BILD_MASS[_name] = (160, 160)
for _team in TEAMS["kombi"]:
    BILD_MASS["tragschrauber_%s_fahrer" % _team["name"].lower()] = (160, 160)
for _i in range(36):
    BILD_MASS["rotor_%d" % _i] = (192, 192)
# Der Kampfhubschrauber (seit 0.34.187, art_kampfheli.py): gut doppelt so lang
# wie der Tragschrauber, Rotor mit vier Blaettern.
for _name in ("kampfheli", "kampfheli_fahrer", "kampfheli_wrack", "kampfheli_schatten"):
    BILD_MASS[_name] = (224, 224)
for _team in TEAMS["kombi"]:
    BILD_MASS["kampfheli_%s_fahrer" % _team["name"].lower()] = (224, 224)
    # Der Schuetze vorn (seit 0.34.188): eine Auflage auf den Rumpf.
    BILD_MASS["kampfheli_schuetze_%s_fahrer" % _team["name"].lower()] = (224, 224)
BILD_MASS["kampfheli_schuetze_fahrer"] = (224, 224)
for _i in range(36):
    BILD_MASS["kampfheli_rotor_%d" % _i] = (192, 192)
    BILD_MASS["kampfheli_rotor_schatten_%d" % _i] = (192, 192)
BILD_MASS["kampfheli_rotor_still"] = (192, 192)
BILD_MASS["kampfheli_kanone"] = (64, 64)
BILD_MASS["kampfheli_lenkrakete"] = (32, 32)
for _name in ("werfer", "werfer_wrack", "werfer_schatten"):
    BILD_MASS[_name] = (FAHRZEUG_BILD["flaeche"], FAHRZEUG_BILD["flaeche"])
for _i in range(1, 17):
    BILD_MASS["werfer_stuetze_%d" % _i] = (FAHRZEUG_BILD["flaeche"], FAHRZEUG_BILD["flaeche"])
for _name in ("funkwagen", "funkwagen_wrack"):
    BILD_MASS[_name] = (160, 160)
BILD_MASS["funkwagen_schatten"] = (FAHRZEUG_BILD["flaeche"], FAHRZEUG_BILD["flaeche"])
for _name in ("spulenwagen", "spulenwagen_aktiv", "spulenwagen_wrack", "spulenwagen_schatten"):
    BILD_MASS[_name] = (FAHRZEUG_BILD["flaeche"], FAHRZEUG_BILD["flaeche"])
for _name in ("trosswagen", "trosswagen_wrack", "trosswagen_schatten"):
    BILD_MASS[_name] = (FAHRZEUG_BILD["flaeche"], FAHRZEUG_BILD["flaeche"])

# Krad und Jagdpanzer (seit 0.34.107, art_neue_fahrzeuge.py). Das Krad in
# vier Fassungen: leer, mit Fahrer, mit Fahrer und Beifahrer - je neutral
# und je Mannschaft. Beim Jagdpanzer ist die Kanone samt Kommandant der
# drehende Teil (`jagdpanzer_rohr`, groesser: das Rohr ragt weit hinaus).
for _name in ("krad", "krad_fahrer", "krad_beiwagen", "krad_beiwagen_fahrer", "krad_wrack",
              "krad_schatten"):
    BILD_MASS[_name] = (96, 96)
for _team in TEAMS["kombi"]:
    for _grund in ("krad", "krad_beiwagen"):
        BILD_MASS["%s_%s_fahrer" % (_grund, _team["name"].lower())] = (96, 96)
    BILD_MASS["jagdpanzer_rohr_%s_fahrer" % _team["name"].lower()] = (160, 160)
for _name in ("jagdpanzer", "jagdpanzer_wrack", "jagdpanzer_schatten"):
    BILD_MASS[_name] = (FAHRZEUG_BILD["flaeche"], FAHRZEUG_BILD["flaeche"])
for _name in ("jagdpanzer_rohr", "jagdpanzer_rohr_fahrer"):
    BILD_MASS[_name] = (160, 160)

# Der SCHREITER (seit 0.34.163, art_mech.py): Beine ("schreiter") und Rumpf
# samt Pilot, je neutral und je Mannschaft.
# Seit 0.34.169 ebenso die weiteren Mechs (art_mechs.py), dazu der Schild
# des BOLLWERKS als eigenes Bild (er faehrt vor und zurueck).
for _mech in MECH_ARTEN:
    for _name in ("%s", "%s_wrack", "%s_schatten", "%s_rumpf", "%s_rumpf_fahrer"):
        BILD_MASS[_name % _mech] = (FAHRZEUG_BILD["flaeche"], FAHRZEUG_BILD["flaeche"])
    for _team in TEAMS["kombi"]:
        BILD_MASS["%s_rumpf_%s_fahrer" % (_mech, _team["name"].lower())] = (
            FAHRZEUG_BILD["flaeche"], FAHRZEUG_BILD["flaeche"])
BILD_MASS["bollwerk_schild"] = (FAHRZEUG_BILD["flaeche"], FAHRZEUG_BILD["flaeche"])

# Was der Spieler zu Beginn auf den Plaetzen 1 bis 6 traegt.
#
# Das Brecheisen steht **nicht** mehr darin. Es liegt auf einer eigenen
# Taste und ist damit immer da, ohne einen Platz zu belegen - siehe
# NAHKAMPF. Ein Werkzeug, das man im Gedraenge braucht, sollte keinen
# Waffenwechsel kosten.
HOTBAR = ["repetierer", "sturm", "schrot", "scharf", "lmg", "granate",
          "rauch", "molotov", "blend", "c4"]

# "Jeder hat alles" als Kategorien-Hotbar (seit 0.34.85). Gemeldet: in
# JEDER HAT ALLES waren "bei weitem nicht alle Waffen oder Utilities
# drinnen" - es waren die zehn alten aus HOTBAR. Jetzt traegt man alle; die
# Tasten 1 bis 9 waehlen eine Gruppe, noch einmal gedrueckt die naechste
# Waffe darin (wie in alten Shootern). Das Brecheisen bleibt auf F, der
# Raketenwerfer kommt weiter nur von der Karte (Regel RAKETENWERFER).
ALLES_GRUPPEN = (
    ("GEWEHRE", ("sturm", "repetierer", "scharf", "praezision", "unterhebel", "panzerbuechse")),
    ("PISTOLEN, MP", ("mp", "revolver", "zwillinge")),
    ("SCHROT", ("schrot", "doppelflinte", "autoschrot")),
    ("MG", ("lmg", "minigun")),
    ("SCHWER", ("granatwerfer", "einwegwerfer", "raketenbuendel", "flammenwerfer")),
    ("ENERGIE", ("spule", "kettenblitz", "spiegellaser", "kugelblitz", "nagler", "bolzer")),
    ("GRANATEN", ("granate", "rauch", "blend", "molotov", "gas", "kuller", "knaller", "schneeball")),
    ("SPRENGSTOFF", ("c4", "haftladung", "emp")),
)


# Die Anzeige (seit 0.34.90).
ANZEIGE = dict(
    # GRAFIKKARTE SKALIERT auch dann, wenn SDL nur einen Ersatz ohne
    # Grafikkarte findet ("no fast renderer")? Nein: der waere langsamer
    # als das Vergroessern im Spiel. Die Tests schalten es ein, weil es im
    # Fenster ohne Bildschirm nur den Ersatz gibt.
    gpu_ohne_grafikkarte=False,
)

# Zeichnen auf der Grafikkarte (gl_flaeche.py, docs/GRAFIKKARTE.md).
#   bogen: Seite des Bogens, auf dem alle Bilder liegen (Pixel); lagen: so viele
#   davon am Anfang und hoechstens - je Lage 16 MB auf der Grafikkarte.
#   einzeln_ab: groessere Bilder bekommen eine Textur fuer sich; nach
#   einzeln_frist Bildern ohne Gebrauch faellt sie weg.
#   kreis_als_bild: Kreise bis zu diesem Radius Pixel fuer Pixel wie pygame.
#   stichprobe: so viele gemerkte Bilder je Bild gegen ihr Original halten.
#   hoch_takt: so oft je s malt der Prozessor neu, was in Fensteraufloesung
#   obenauf liegt (die Minikarte).
#   nochmal: so viele s zeichnet der Prozessor, wenn die Schicht etwas nicht
#   konnte; dann versucht sie es wieder.
#   ohne_grafikkarte: auch mit einem Treiber, der auf dem Prozessor rechnet?
#   Nein, das waere langsamer als pygame. Die Tests schalten es ein; `ersatz`
#   sind die Namen solcher Treiber.
OPENGL = dict(bogen=2048, lagen=(4, 16), einzeln_ab=512, einzeln_frist=600, kreis_als_bild=64,
              stichprobe=12, hoch_takt=30.0, nochmal=2.0, ohne_grafikkarte=False,
              ersatz=("llvmpipe", "softpipe", "swrast", "swiftshader", "gdi generic", "basic render"))

# Waffe -> Nummer ihrer Gruppe (seit 0.34.89; gefragt in jedem Bild).
ALLES_GRUPPE_VON = {w: i for i, (_n, waffen) in enumerate(ALLES_GRUPPEN) for w in waffen}

# So weit ausserhalb des Bildes wird ein Wesen noch gezeichnet (Pixel,
# seit 0.34.89): mehr, als das groesste Bild (Panzer samt Rohr) und seine
# Schichten hineinragen koennen - weiter draussen kostet es nur Zeit.
ZEICHNEN_RAND = 200


def alles_waffen() -> list:
    """Alle Waffen von "jeder hat alles", Gruppe fuer Gruppe - seit 0.34.155
    ohne die, die es nur per Nachschub gibt (LOADOUT nur_nachschub)."""
    return [w for _name, waffen in ALLES_GRUPPEN for w in waffen
            if w in WAFFEN and w not in LOADOUT["nur_nachschub"]]


# Werkzeuge auf C fuer alle (seit 0.34.85): in "jeder hat alles" legt jeder
# jedes Werkzeug, das sonst nur eine Klasse hat - X schaltet weiter. Je
# Werkzeug die Pause bis zum naechsten (s), wie bei den Klassen.
WERKZEUGE = (
    ("sandsackwand", 30.0), ("munitionskiste", 40.0), ("sanitasche", 25.0),
    ("stacheldraht", 30.0), ("sprengfalle", 25.0), ("stolperdraht", 30.0), ("kraehenfuesse", 25.0),
    ("kanister", 25.0), ("horchposten", 45.0), ("drohne", 45.0), ("geschuetz", 70.0),
)

# So viele Plaetze kann die Hotbar hoechstens haben. Es sind die Tasten 1
# bis 9 - mehr Plaetze sind keine Auswahl mehr, sondern eine Suche. Wer
# mehr Waffen will, als hier hineinpassen, spielt mit Loadouts: zwei
# Waffen und eine Wurfwaffe, und die Entscheidung faellt vor der Runde.
HOTBAR_PLAETZE = 10

# ══════════════════════════════════════════════════ AUSRUESTUNG
#
# Ein Loadout ist zwei Waffen und eine Wurfwaffe. Das Brecheisen steht
# bewusst nicht drin: es liegt auf F und ist immer da. Wer sich also
# ausruestet, entscheidet ueber drei Plaetze, nicht ueber sechs - das ist
# eine Entscheidung, die man noch ueberblickt, und sie kostet etwas.
#
# Der Gastgeber entscheidet, ob Loadouts ueberhaupt gelten:
#
#   "eigenes"   jeder traegt sein gewaehltes Loadout
#   "alles"     jeder hat alles, wie bisher
#
# Beides muss es geben. "Alles" ist die Runde, in der man einfach spielt;
# "eigenes" ist die, in der die Wahl der Waffe eine Wahl ist.
LOADOUT = dict(
    # Mit so vielen Saetzen faengt ein Konto an. Seit 0.34.94 kann man
    # beliebig viele dazu anlegen (gewuenscht) - `hoechstens` ist nur eine
    # Grenze gegen ein Profil, das ins Unendliche waechst.
    plaetze=3,
    hoechstens=999,
    waffen=2,                 # Waffen eines Satzes ohne Klasse (Haupt + Seite, seit 0.34.91 je Klasse: KLASSEN plaetze)
    wuerfe=1,                 # so viele Wurfwaffen je Loadout
    # Woraus gewaehlt werden darf. Bewusst als eigene Listen und nicht
    # aus WAFFEN abgeleitet: was waehlbar ist, ist eine Spielentscheidung
    # und nicht dasselbe wie das, was es gibt.
    # Seit 0.34.155 ohne Minigun, Panzerbuechse, Raketenbuendel, Spulengewehr
    # und Flammenwerfer: die gibt es nur noch aus dem Nachschub (`nur_nachschub`).
    auswahl_waffen=("repetierer", "sturm", "schrot", "scharf", "lmg",
                    # Aus dem Waffenpaket (seit 0.34.62)
                    "revolver", "zwillinge", "mp", "praezision", "unterhebel",
                    "doppelflinte", "autoschrot",
                    "granatwerfer", "einwegwerfer",
                    # Nahkampf und Werkzeug (seit 0.34.66)
                    "bolzer", "nagler",
                    # Hammer, Schockstab, Schlagring, Kettensaege, Wurfmesser
                    # und Speer liegen seit 0.34.96 auf F (NAHKAMPF waehlbar).
                    # Energie (seit 0.34.68)
                    "kettenblitz", "spiegellaser", "kugelblitz"),
    # Nur per Nachschub (seit 0.34.155, gewuenscht: "welche Waffen so stark
    # sind, dass man sie ueber das Stratagem-Menue callen kann"): in keinem
    # Loadout und nicht in JEDER HAT ALLES. Ein gespeicherter Satz, der eine
    # davon hatte, bekommt beim Laden einfach die naechste Waffe der Klasse
    # fuer diesen Platz (konto.loadout_saeubern) - ohne weitere Folgen.
    nur_nachschub=("minigun", "panzerbuechse", "raketenbuendel", "spule", "flammenwerfer"),
    auswahl_wuerfe=("granate", "rauch", "molotov", "blend", "c4",
                    # Gegen Fahrzeuge (seit 0.34.65)
                    "haftladung", "emp",
                    # Aus dem Waffenpaket (seit 0.34.67)
                    "gas", "kuller", "knaller", "schneeball"),
    # Womit ein neues Loadout vorbelegt wird. Drei Stueck, damit man nach
    # dem ersten Anmelden gleich drei brauchbare Saetze hat und nicht vor
    # drei leeren Plaetzen sitzt.
    # Seit 0.34.91 mit Klasse (KLASSE PFLICHT ist die Vorgabe) und mit
    # Haupt- und Seitenwaffe.
    vorlagen=(
        dict(name="STURM", klasse="schuetze", waffen=("sturm", "repetierer"),
             wuerfe=("granate",)),
        dict(name="JÄGER", klasse="scharfschuetze", waffen=("scharf", "revolver"),
             wuerfe=("rauch",)),
        dict(name="NAHKAMPF", klasse="pionier", waffen=("schrot", "nagler", "einwegwerfer"),
             wuerfe=("granate",)),
    ),
    namenslaenge=16,          # seit 0.34.94 16 statt 12, Zeichen frei (was die Schrift kann)
)

# ══════════════════════════════════════════════════ ZAHLEN, DIE MITLAUFEN
#
# Was von einer Runde festgehalten wird. Eine Liste an genau einer Stelle,
# damit die Statistik, die Siegtafel und der Abgleich mit dem Server
# dieselben Namen benutzen - drei Stellen mit je eigener Schreibweise
# waeren der sichere Weg in Zahlen, die nicht zueinander passen.
#
# **Nur harmlose Zahlen.** Was hier steht, entsteht im Spiel und sagt
# nichts ueber den Menschen davor: keine Adressen, keine Geraete, keine
# Zeiten, an denen jemand am Rechner sass. Ein Name, den man sich selbst
# gibt, und was die Figur getan hat.
WERTE = (
    # (Schluessel, Aufschrift, Art)
    #   "summe"   wird ueber Runden addiert
    #   "bestes"  nur der Hoechstwert zaehlt
    ("abschuesse",    "ABSCHÜSSE",        "summe"),     # Spieler
    ("gegner_abschuesse", "ZOMBIES",      "summe"),     # seit 0.31
    ("boss_abschuesse", "BOSSE",          "summe"),
    ("tode",          "TODE",             "summe"),
    ("hilfen",        "AUFGEHOLFEN",      "summe"),
    ("schaden",       "SCHADEN",          "summe"),
    ("schaden_ein",   "EINGESTECKT",      "summe"),
    ("schuesse",      "SCHÜSSE",          "summe"),
    ("treffer",       "TREFFER",          "summe"),
    # Getrennt nach Ziel (seit 0.31): ein Treffer auf einen Spieler oder
    # auf einen Zombie. Das geht in jeder Spielart, auch in PVPVE.
    ("treffer_spieler", "TREFFER SPIELER", "summe"),
    ("treffer_gegner", "TREFFER ZOMBIES",  "summe"),
    # Und nach der Art der Runde (MODUS_ART): Schuesse und Treffer in
    # PVP-Runden und in PVE-Runden. PVPVE steht in keinem von beiden -
    # dort laesst sich ein Schuss keiner Seite zuordnen; dafuer gibt es
    # die Trennung nach Ziel oben.
    ("schuesse_pvp",  "SCHÜSSE PVP",      "summe"),
    ("treffer_pvp",   "TREFFER PVP",      "summe"),
    ("schuesse_pve",  "SCHÜSSE PVE",      "summe"),
    ("treffer_pve",   "TREFFER PVE",      "summe"),
    ("kopftreffer",   "NAHKAMPFTREFFER",  "summe"),
    ("granaten",      "GRANATEN",         "summe"),
    ("rauchwolken",   "RAUCHWOLKEN",      "summe"),
    ("medkits",       "MEDKITS",          "summe"),
    ("beute",         "AUFGESAMMELT",     "summe"),
    ("strecke",       "GELAUFEN",         "summe"),
    ("stuerze",       "STÜRZE",           "summe"),
    ("zonenzeit",     "IM KREIS",         "summe"),
    ("runden",        "RUNDEN",           "summe"),
    # Runden, die vor ihrem Ende abbrachen (Fenster zu, Verbindung weg,
    # Gastgeber beendet). Sie werden hochgeladen, zaehlen aber nirgends
    # sonst mit - sonst stimmte "Abschuesse je Runde" nicht mehr.
    ("abgebrochen",   "ABGEBROCHEN",      "summe"),
    ("siege",         "SIEGE",            "summe"),
    ("spielzeit",     "SPIELZEIT",        "summe"),
    ("serie",         "BESTE SERIE",      "bestes"),
    ("abschuesse_r",  "BESTE RUNDE",      "bestes"),
    ("mvp_punkte",    "MVP-PUNKTE",       "summe"),
    ("mvp_auszeichnungen", "MVP-RUNDEN",   "summe"),
)

# Welche Spielart zu welcher Seite der Statistik gehoert (WERTE, *_pvp
# und *_pve). PVPVE ist beides und darum keines. Seit 0.34.207 jede
# Spielart (gewuenscht: "die Statistik wieder vervollstaendigen" - die
# neueren standen in keinem von beiden): Seite gegen Seite ist PVP, auch
# wenn Bots die Reihen fuellen (wie TEAM schon immer); alle Menschen gegen
# Bots oder Zombies ist PVE; BEUTEZUG (Teams gegeneinander und dazu
# Zombies) ist wie PVPVE. Aeltere Runden dieser Spielarten ergaenzen
# konto.werte_mit_art und die Kontoseite (Auswertung.werte) beim Rechnen.
MODUS_ART = {"pvp": "pvp", "team": "pvp", "versus": "pvp", "huegel": "pvp",
             "pve": "pve", "pvpve": "pvpve",
             "schlacht": "pvp", "mechkoenig": "pvp", "konvoi": "pvp", "sturmlandung": "pvp",
             "stellung": "pve", "evakuierung": "pve", "ueberfall": "pve",
             "beutezug": "pvpve", "autoball": "pvp"}

# Je Waffe wird getrennt gezaehlt, sonst laesst sich nie sagen, womit
# jemand wirklich spielt. Genau das braucht die Siegtafel spaeter fuer
# das Zeichen der meistbenutzten Waffe.
WAFFEN_WERTE = ("schuesse", "treffer", "abschuesse")

KONTO = dict(
    # So oft versucht das Spiel, sein Journal loszuwerden. Nicht oefter:
    # ein Abgleich, der nichts zu tun hat, kostet trotzdem eine Anfrage.
    abgleich_takt=45.0,
    journal_hoechstens=400,   # so viele Runden warten hoechstens
    # Wie lange ein fehlgeschlagener Versuch Ruhe gibt, damit ein Server,
    # der gerade nicht mag, nicht jede Sekunde neu gefragt wird.
    ruhe_nach_fehler=30.0,
    # Eine Anmeldung gilt auf dem Server nur kurz (meist eine Stunde). So viele
    # Sekunden vor dem Ende holt das Spiel eine neue Marke (seit 0.34.253).
    erneuern_vor=300.0,
)

# Der Schlag mit dem Brecheisen, jederzeit auf einer eigenen Taste.
#
# Die Waffe selbst bleibt in WAFFEN stehen: von dort kommen Schaden,
# Reichweite, Kegel und Schwungdauer. Was sich aendert, ist nur, wie man
# sie einsetzt - man waehlt sie nicht mehr aus, man schlaegt.
#
# **Gehalten wird sie nie sichtbar.** Waehrend des Schlags verschwindet
# die gewaehlte Waffe aus der Hand, und man sieht allein die Bewegung des
# Eisens; danach ist sie wieder da. Eine Figur, die dauerhaft ein
# Brecheisen traegt, waere eine Luege - sie traegt ein Gewehr.
NAHKAMPF = dict(
    waffe="brecheisen",       # welcher Eintrag aus WAFFEN den Schlag macht
    # Seit 0.34.96: was man im Loadout fuer F waehlen kann. Nahkampfwaffen
    # belegen keinen Waffenplatz mehr, sie ersetzen das Brecheisen.
    waehlbar=("brecheisen", "hammer", "speer", "wurfmesser", "schockstab",
              "schlagring", "kettensaege"),
    sperrt_feuer=True,        # waehrend des Schwungs wird nicht geschossen
    # So lange bleibt das Eisen nach dem Schwung noch in der Hand (seit
    # 0.32.8, gemeldet: "die Waffe soll frueher versteckt werden - gerade
    # sieht es aus, als haette man sie noch"). Der Schwung allein dauert
    # 0.26 s; mit dem Nachhalten sieht man ihn auch, wenn man nicht
    # gerade hinschaut.
    nachhalten=0.14,
)

# Der Schwung mit der gewaehlten Nahkampfwaffe in der Hand (seit 0.34.140,
# gemeldet: "bei F wird immer das Brecheisen angezeigt"): je Waffe eigene
# Bilder spieler[_<team>]_schwung_<i>_<waffe>; das Brecheisen bleibt ohne Zusatz.
for _nk in NAHKAMPF["waehlbar"]:
    if _nk == NAHKAMPF["waffe"]:
        continue
    for _i in range(SCHWUNG_BILDER):
        BILD_MASS["spieler_schwung_%d_%s" % (_i, _nk)] = (64, 64)
        for _team in TEAMS["kombi"]:
            BILD_MASS["spieler_%s_schwung_%d_%s" % (_team["name"].lower(), _i, _nk)] = (64, 64)

# Rauchgranate: eine Wand, durch die niemand durchsieht - auch nicht von
# der Ebene darueber. Sie macht keinen Schaden, sie nimmt nur die Sicht.
#
# **Wie sie entsteht.** Nicht Block fuer Block gewuerfelt - das ergibt
# Rauschen, keine Wolke. Statt dessen ein glattes Dichtefeld: ein grobes
# Zufallsgitter, dazwischen weich ueberblendet, mal abfallend zum Rand hin.
# Das Feld wird dann in wenige Tonstufen zerlegt, und die Kanten liegen auf
# dem Pixelraster des Spiels. Dadurch bleibt es Pixel-Art und sieht
# trotzdem nach Rauch aus statt nach Konfetti.
#
# **Volumen** kommt aus dem Gefaelle des Feldes: wo die Wolke zum Licht hin
# dichter wird, ist sie hell, auf der Gegenseite dunkel. Licht von oben
# links, wie ueberall sonst im Spiel.
# Die Brandflaeche eines Molotow.
#
# Sie liegt auf **einer** Ebene und wirkt nur dort. Das ist keine
# Vereinfachung, sondern die Regel: Feuer auf Deck 2 brennt nicht durch
# den Boden auf Deck 1, und wer eine Etage tiefer steht, ist in
# Sicherheit. Faellt der Molotow selbst durch ein Loch, zerbricht er
# unten - dann brennt es eben dort.
#
# Der Schaden laeuft je Sekunde und nicht in Stufen: wer hindurchhechtet,
# soll dafuer bezahlen, aber weiterleben; wer stehenbleibt, nicht.
FEUER = dict(
    radius=62.0,              # so weit reicht die Flaeche
    dauer=7.5,                # so lange brennt sie
    aufbau=0.35,              # Sekunden, bis sie voll brennt
    abbau=1.6,                # Sekunden, in denen sie herunterbrennt
    schaden=34.0,             # Schaden je Sekunde in der Mitte
    rand_anteil=0.45,         # so viel davon ganz aussen
    korn=3,                   # Kantenlaenge eines Bildpunkts
    gitter=13.0,              # Maschenweite des Zufallsgitters
    schwelle=0.34,            # ab dieser Dichte brennt ueberhaupt etwas
    zunge=1.9,                # wie schnell die Flammen zuengeln
    # Von aussen nach innen: dunkles Glimmen, Rot, Orange, heller Kern.
    toene=((84, 22, 10), (172, 54, 16), (230, 122, 26), (250, 192, 92)),
    funken=2.0,               # Funken je Sekunde und Flaeche
    brandfleck=True,          # hinterlaesst einen Fleck, wenn es aus ist
    # Napalm (seit 0.34.130, gewuenscht "aggressiver"): klebriges Feuer -
    # dunkler, roeter, mit schwarzem, oeligem Russ am Rand, einem gelbweissen
    # Kern, zuengelt schneller, mehr Funken und schwarzer Rauch steigt auf.
    napalm_toene=((52, 14, 8), (150, 26, 10), (220, 64, 14), (252, 150, 34), (255, 236, 150)),
    napalm_russ=(22, 14, 10),
    napalm_schwelle=0.27,     # brennt dichter als gewoehnliches Feuer
    napalm_zunge=2.8,         # und zuengelt schneller
    napalm_funken=6.0,
    napalm_rauch=1.6,         # schwarze Rauchwolken je Sekunde
    # Das Bild des Napalms (seit 0.34.213, art_napalm.py; gewuenscht: "eine
    # wirklich hochwertige Textur fuer Napalm, die zum restlichen Spiel
    # passt"). Statt eines Feuerflecks eine Lache aus klebrigem Gel: aussen
    # schwarzer Teer mit oeligem Glanz (Licht von oben links wie ueberall),
    # Spritzer und Tropfenspuren, innen brennendes Gel, das in Wellen
    # aufwallt, Blasen, die aufgehen, und Flammenzungen, die nach oben
    # schlagen; dazu ein warmer Schein auf dem Boden ringsum.
    napalm_bild=dict(
        korn=3,                       # Kantenlaenge eines Bildpunkts (wie das Feuer)
        spanne=1.4,                   # so weit (x Radius) reicht das Bild samt Spritzern
        gitter=(18.0, 11.0, 24.0),    # Maschen (px): Form, Hitze, Wellen
        streckung=(1.0, 1.4),         # in eine Richtung gezogen, wie hingeklatscht
        rand=0.3,                     # bis zu dieser Dichte nur Teer, kein Feuer
        teer=(26, 16, 12), teer_rand=(12, 8, 6), teer_deckung=236,
        glanz=(92, 54, 30), glanz_hell=(176, 112, 56), glanz_ab=0.74,
        russ=(40, 29, 21), russ_deckung=120, russ_weite=0.14,
        # Dunkle Glut im Gel, wo es gerade nicht lodert: kalt, warm.
        glut=((46, 15, 10), (82, 22, 11)),
        # Von kalt nach heiss: (bis zu dieser Hitze, Farbe).
        rampe=((0.10, (104, 22, 9)), (0.25, (160, 34, 11)), (0.40, (212, 64, 15)),
               (0.56, (241, 112, 23)), (0.72, (252, 166, 40)), (0.86, (255, 214, 98)),
               (9.0, (255, 245, 196))),
        stufen=24, phasen=8,          # Hitzestufen x Wellenlagen (<= 255 Farben)
        wellen=0.30,                  # so stark wallt es auf
        wellen_tempo=0.85,            # Wellen je Sekunde
        schwelle=(0.16, 0.28),        # ab dieser Hitze lodert es (wandert)
        spritzer=(16, 28), spritzer_weite=(0.72, 1.38), spritzer_gross=(0.6, 2.4),
        blasen=0.012,                 # Blasen je Bildpunkt Gel
        blasen_takt=(1.1, 2.4),       # so lange waechst eine, bis sie aufgeht (s)
        zungen=0.03,                  # Flammenzungen je heissem Bildpunkt
        zungen_abstand=5,             # wenigstens so viele Bildpunkte auseinander
        zungen_hoehe=(4, 11),         # Bildpunkte hoch
        zungen_toene=((255, 246, 204), (255, 214, 98), (252, 152, 36), (226, 70, 16),
                      (156, 30, 10)),
        zungen_rand=(92, 18, 8),      # dunkler Saum links und rechts
        schein=(54, 24, 7),           # Licht auf dem Boden (addiert), in der Mitte
        schein_weite=1.75,            # x Radius
        schein_stufen=5,
        takt=1.0 / 14.0,              # so oft ein neues Bild (s)
    ),
)

# Wer brennt, brennt nach (seit 0.34.220, brennen.py; gewuenscht "Feuer soll
# Bots/Spieler anzuenden"). Wer Feuer abbekommt, brennt `dauer` s weiter, auch
# ausserhalb der Flammen, mit `schaden` je Sekunde. Wasser und Einsteigen
# loeschen. `waermen`: so stark (x Brandflaeche) waermt er Kisten, an denen er
# vorbeilaeuft. `flammen`: Flammenteilchen je Sekunde an der Figur.
BRENNEN = dict(
    dauer=3.0,
    schaden=9.0,
    waermen=0.6,
    flammen=34.0,
    feuerfest=("brandstifter", "boss_brandstifter", "blaeher"),
)

# Heilfeld und Atomschlag (seit 0.34.220, schlaege.py; Liste "Neue Sachen":
# "Heil feld?", "eine Nuke"). Beides ueber den Nachschub.
#   Heilfeld:   nach `vorlauf` s leuchtet `dauer` s ein Kreis `radius`; wer von
#               der eigenen Seite darin steht, bekommt `heilung` Leben je s.
#   Atomschlag: `vorlauf` s Warnung (roter Kreis, Sirene, Rueckzaehlung), dann
#               stirbt alles im Kreis `radius` - jede Seite -, bis `rand` nimmt
#               der Schaden nach aussen ab. Fahrzeuge `fahrzeug`. Zerstoerbares
#               im Kreis `zerstoeren` ist weg.
#               `blitz`: so lange ist das Bild weiss; `nach`: so lange bleibt
#               der Eintrag nach der Explosion (fuer Gast und Karte).
#               `zaehlen_ab`: ab so vielen Sekunden zaehlt die Ansage mit -
#               vorher steht dort, was zu tun ist. `gesperrt`: Regelwerke, in
#               denen es ihn nicht gibt (seit 0.34.223): im UEBERFALL beendete
#               ein einziger die Runde (12 von 16 Fahrzeugen weg, gemessen).
HEILFELD = dict(vorlauf=1.5, dauer=18.0, radius=95.0, heilung=16.0)
#               Seit 0.34.228 reicht er weiter (700 statt 430), und `zerstoeren`
#               ist der ganze Kreis: jede Mauer, dazu alles in `verdampft`, was
#               sonst nie kaputt geht. Vorher war es auch weit ausserhalb des
#               roten Kreises noch toedlich, obwohl die Ansage "raus aus dem
#               roten Kreis" lautet. Jetzt gilt der Kreis: draussen bekommt man
#               an seiner Kante `rand_schaden` (Leute, Fahrzeuge), bis `rand`
#               immer weniger.
ATOMSCHLAG = dict(vorlauf=12.0, radius=700.0, rand=1000.0, schaden=2500.0, fahrzeug=4000.0,
                  rand_schaden=(70.0, 900.0), zerstoeren=700.0, verdampft=("brocken", "schrott", "gestruepp"),
                  blitz=1.1, nach=2.0,
                  zaehlen_ab=9, gesperrt=("ueberfall",))

# Die fallende Atombombe (seit 0.34.234, atombombe.py; gewuenscht: "das
# flugzeug soll man nicht sehen ... nur eine NEUE HOCHWERTIGE bombe ... schnell
# runter fallen ... der abwurf soll erst kurz vor ende des countdowns").
#   fall: so viele s vor der Explosion faellt sie; hoehe: von so weit oben
#   (Bildpixel ueber ihrem Schatten, also ausserhalb des Bildes); anfangs: so
#   schnell (px/s) ist sie dabei schon, der Rest ist Beschleunigung. schwung: so
#   weit (px) neben dem Ziel faellt sie los. radius: halbe Dicke des Rumpfs am
#   Boden (px), nah: so viel groesser ist sie ganz oben, naeher am Auge.
#   neigung: Grad gegen die Senkrechte beim Abwurf und beim Aufschlag; dreht:
#   Umdrehungen um ihre Achse im Fall; blick: so viele Grad von oben sieht man
#   sie an; bilder: so viele Bilder hat der Fall; streifen: Laenge (px) der
#   Luftstreifen am Leitwerk.
#   hoeren: so viele s vor dem Abwurf hoert man das Flugzeug kommen (man sieht
#   es nie); flug_laut / fall_laut: Lautstaerken. Ueber 1: weiter zu hoeren.
ATOMBOMBE = dict(fall=1.6, hoehe=640.0, anfangs=210.0, schwung=95.0, radius=17.0, nah=1.7,
                 neigung=(52.0, 9.0), dreht=0.42, blick=30.0, bilder=28, streifen=80.0,
                 hoeren=2.6, flug_laut=1.7, fall_laut=1.4)

# Die Warnung am Boden (seit 0.34.231, schlaege.py; gemeldet: "dieses Rote ...
# zu simpel, zu low quality"). Statt einer roten Flaeche: ein Muster aus
# Warnzeichen, durch das Wellen nach innen laufen, ein Lichtstrahl, der wie ein
# Radar umlaeuft, und am Rand Warnstreifen. Wer drin steht, sieht dazu den Rand
# des Bildes gluehen (so weiss man es, auch ohne die Kante zu sehen).
#   zeichen_abstand: so weit (px) stehen die Warnzeichen auseinander.
#   welle: Wellenlaenge (px) und Wellen je s zu Beginn und zum Schluss.
#   strahl: Umlaeufe je s zu Beginn und zum Schluss, Breite (Bogenmass).
#   rand_glut: Deckkraft des Bildrands innen (0..255), kleinste und groesste.
ATOMWARNUNG = dict(zeichen_abstand=78.0, welle=(260.0, 0.35, 1.6), strahl=(0.18, 0.6, 0.85),
                   band=14, rand_glut=(70, 150))

# Der Atompilz (seit 0.34.228, atompilz.py; gewuenscht: "ein richtig fetter,
# dreidimensionaler Atompilz aus extrem vielen Partikeln").
#   je_radius: fuer diesen Wirkkreis gelten die Masse darunter (Weltpixel).
#   hoehe, ring, dick: Mitte der Kappe ueber dem Boden, Weite und Dicke des
#   Rings, aus dem sie besteht; stiel: Radius der Saeule, kragen: so viel
#   breiter ist sie, wo sie in die Kappe uebergeht; fuss: so weit rollt der Staub; flach: Kreise in der Luft sieht man so flach.
#   steigt: Zeitmass des Aufstiegs (s); waelzt/zieht: wie schnell die Kappe
#   umlaeuft und es im Stiel hinaufgeht; rollt: Zeitmass des Staubs.
#   gluht: so lange leuchtet es von innen; steht: ab dann zerfaellt er bis
#   `dauer`; fuss_steht/fuss_legt: der Staub am Boden legt sich frueher.
#   ballen: wie viele Rauchballen je Teil (jeder aus Dutzenden Teilchen),
#   koerner/asche: einzelne Teilchen dazu, nester: glimmende Stellen am Boden. grollt: so lange bebt es nach.
#   fuss_hoehe / fuss_walze: so hoch (px) stehen die Huegel aus Staub, so dick
#   ist die Walze an ihrem Rand; fuss_dreht: wie schnell sie sich ueberschlaegt;
#   fuss_dunkel: Deckkraft des Schattens darunter, hoechstens (seit 0.34.234).
#   schauen: so lange darf das Bild weiter hinaus (`zoom`, bis `zoom_weite` px
#   vom Einschlag), damit man den Pilz auch von ausserhalb des Kreises sieht.
ATOMPILZ = dict(je_radius=700.0, hoehe=318.0, ring=122.0, dick=92.0, stiel=56.0, kragen=74.0, fuss=300.0, flach=0.46,
                steigt=2.1, waelzt=0.95, zieht=0.34, rollt=1.5, gluht=6.5, steht=11.0, dauer=17.0,
                fuss_steht=4.0, fuss_legt=5.5, fuss_hoehe=62.0, fuss_walze=27.0, fuss_dreht=1.5, fuss_dunkel=150,
                wind=(1.2, 2.6),
                ballen=dict(kappe=520, kuppel=250, stiel=360, fuss=580), koerner=900, asche=420, nester=170,
                film=8.0,                # so viele s stehen schon vor der Explosion fest (seit 0.34.249): solange
                # das Bild weit draussen ist; danach kostet der Pilz wenig
                film_reserve=0.8,        # so viele s vor der Explosion soll das fertig sein
                grollt=4.5, schauen=8.0, zoom=2.0, zoom_weite=1500.0,
                # So weit (px) rueckt das Bild dabei zum Pilz hin, in der Hoehe zu seiner Kappe:
                # genau so viel, dass man noch alles sieht, was man ohne Zoom auch saehe.
                rueckt=(300.0, 180.0), rueckt_tempo=3.0)

# Die Minikarte oben links (minikarte.py), ein Versuch. Groesse in
# Spielpixeln: hoechstens so breit und hoch, die Seiten wie die Karte.
# Die Anzeige im Gefecht (seit 0.34.92, nach der Skizze): unten links die
# runde Karte mit der Panzerung als Bogen darum, daneben der Kreis der
# Faehigkeit mit den Dashes als Bogen. Pixel im 640x360-Bild.
# Die Konsole im Fahrzeug (seit 0.34.196, fahrzeug_konsole.py): links der
# Zustand, rechts je Waffe ein Modul. Breiten und Oberkante in Spielpixeln;
# `einfahren` s gleiten sie nach dem Einsteigen vom Rand herein; nach einem
# Treffer blinkt der Zustand `treffer_blitz` s rot, nach einem Schuss das
# Modul `schuss_blitz` s. Die Fahrhilfe unten blendet die letzten
# `hilfe_aus` s aus.
KONSOLE = dict(links_breite=72, rechts_breite=96, oben=86, luecke=4,
               einfahren=0.35, treffer_blitz=0.25, schuss_blitz=0.12,
               hilfe_aus=0.6,
               # Seit 0.34.221 (gewuenscht "bessere Overlays in Fahrzeugen"):
               # unter dem Zustand eine Tempoleiste - voll bei `tempo_skala`
               # px/s - und ab `kritisch` Anteil Leben die Warnung RAUS.
               # `tempo_fenster`: ueber so viele s misst der Gast die Bewegung,
               # `tempo_halb`: Halbwertszeit der Glaettung.
               tempo_skala=280.0, kritisch=0.25, tempo_fenster=0.12, tempo_halb=0.08)

HUD = dict(
    karte_d=84,               # Durchmesser der runden Karte (seit 0.34.100 groesser, vorher 72)
    karte_x=10,               # ihr linker Rand
    unten=6,                  # Abstand der Kreise vom unteren Bildrand
    karte_zoom=1.5,           # so viel groesser als die alte Karte oben links
    karte_ganz=1.0,           # die laengere Kartenseite = so viel vom Durchmesser (seit 0.34.96)
    bogen_abstand=0,          # der Ring liegt direkt am Kreis an (seit 0.34.93)
    bogen_dicke=5,
    bogen_von=200.0,          # Grad (0 = rechts, 90 = oben): von links unten ...
    bogen_bis=-20.0,          # ... ueber oben bis rechts unten
    segmente=18,              # die Platten der Panzerung, wie vorher
    faeh_d=30,                # Durchmesser des Kreises der Faehigkeit
    faeh_luft=14,             # Abstand zwischen Karte und Faehigkeit
    tafel_breite=300,         # die Tafel auf TAB
    extra_feld=28,            # Kantenlaenge der Felder BRECHEISEN und MEDKIT (seit 0.34.94)
    extra_rand=4,             # so viel Rand bleibt um ihr Symbol mindestens
    extra_abstand=10,         # Abstand der Felder BRECHEISEN und MEDKIT zur Hotbar (seit 0.34.93)
    waffe_zeigen=1.4,         # so lange steht nach dem Wechsel der Name am Zeiger (s)
)

# Das Kartenbild (kartenbild.py, seit 0.34.100): der Grundriss fuer die runde
# Karte und die Nachschubkarte, gross gemalt und weich verkleinert.
# ziel_pixel: so lang wird die laengere Seite ungefaehr (zwischen mindest
# und hoechstens Pixel je Kachel). rauschen: so viel heller oder dunkler
# ist eine Kachel als die naechste.
KARTENBILD = dict(
    ziel_pixel=2400, mindest=2, hoechstens=16, rauschen=5,   # seit 0.34.138 feiner (vorher 1500)
    sand=(92, 74, 52), piste=(118, 96, 66), kies=(86, 80, 70), gestruepp=(80, 82, 50),
    pflaster=(104, 98, 88), dielen=(108, 82, 56), gitter=(72, 72, 74),
    schatten=(44, 34, 24), treppe=(72, 170, 158),
    wand=(196, 170, 128), fels=(150, 128, 98), wand_licht=(214, 192, 150), wand_dunkel=(122, 100, 72),
    deckung=(176, 148, 104), deckung_rand=(52, 38, 26),
    seicht=(84, 116, 118), wasser=(40, 72, 96),
    # Seit 0.34.131: je Kachelsatz andere Farben (kartenbild._farben).
    saetze={
        "gruen": dict(sand=(66, 92, 48), piste=(108, 90, 62), kies=(100, 98, 84),
                      gestruepp=(80, 106, 54), pflaster=(108, 106, 100), dielen=(112, 84, 54),
                      seicht=(76, 118, 126), wasser=(38, 74, 104), schatten=(34, 50, 28),
                      wand=(178, 172, 156), fels=(122, 132, 110), wand_licht=(206, 202, 186),
                      wand_dunkel=(96, 100, 86), deckung=(150, 136, 104),
                      deckung_rand=(36, 44, 28), baum=(38, 70, 34)),
        # Seit 0.34.185: STELLUNG - die HESCO-Wall sandfarben, Platten grau.
        "festung": dict(sand=(66, 92, 48), piste=(108, 90, 62), kies=(100, 98, 84),
                        gestruepp=(80, 106, 54), pflaster=(124, 122, 114), dielen=(112, 84, 54),
                        seicht=(76, 118, 126), wasser=(38, 74, 104), schatten=(34, 50, 28),
                        wand=(186, 166, 120), fels=(122, 132, 110), wand_licht=(214, 196, 150),
                        wand_dunkel=(112, 96, 66), deckung=(162, 160, 152),
                        deckung_rand=(36, 44, 28), baum=(38, 70, 34)),
        "stadt": dict(sand=(118, 108, 94), piste=(44, 44, 48), kies=(100, 94, 88),
                      gestruepp=(74, 102, 56), pflaster=(122, 120, 116), dielen=(140, 136, 128),
                      seicht=(70, 100, 110), wasser=(34, 60, 76), schatten=(30, 30, 34),
                      wand=(176, 104, 80), fels=(156, 156, 150), wand_licht=(206, 140, 110),
                      wand_dunkel=(112, 64, 50), deckung=(150, 146, 140),
                      deckung_rand=(30, 30, 34), baum=(46, 82, 40)),
    },
)

MINIKARTE = dict(
    an=True,
    breite=84,
    hoehe=56,
    oben=8,
    links=8,
    # Seit 0.34.10: der Kreis steht immer darauf, auch auf einer anderen
    # Ebene, und nie kleiner als dieser Radius in Pixeln - auf STAUBTAL
    # waere er sonst ein einzelner Punkt.
    kreis_mindest=3,
    # Die Buggys, als laengliches Zeichen in Fahrtrichtung (Pixel).
    buggy_laenge=5,
    buggy_breite=2.5,
    schwer_mass=1.6,          # Panzer und Panzerwagen so viel groesser (seit 0.34.59)
    # Fahrzeugzeichen (seit 0.34.138): das eigene Bild, so viel mal so lang wie
    # der Wagen auf der Karte waere, aber mindestens/hoechstens so viele Pixel
    # (mal dem Massstab der Karte). Gegner im Wagen nur, wenn ein Eigener
    # naeher als `sicht` px steht (oder er markiert ist).
    symbol_mass=2.2, symbol_mindest=5, symbol_hoechstens=16, sicht=650.0,
    # Die Zeichen der Fahrzeuge (seit 0.34.147, kartensymbole.py): so breit wie
    # der Wagen auf der Karte, aber nie kleiner als so viele Spielpixel - deutlich
    # groesser als der Marker eines Spielers (gewuenscht).
    zeichen_mindest=8.0,
    # Die Marker der Leute (seit 0.34.147 kleiner): Radius eigener Leute und
    # markierter Gegner, Groesse des eigenen Pfeils (Spielpixel).
    leute_punkt=1.0, feind_raute=1.6, ich_pfeil=2.0,
    # Im Stoerkreis eines gegnerischen Funkwagens (seit 0.34.115): Rauschen
    # statt Punkte - dicht, das Bild wechselt `takt` mal je Sekunde unter
    # `bilder` Stellungen; ein heller Streifen wandert `streifen_tempo` mal
    # je Sekunde ueber die Karte. Je Funkwagen im Kreis ein Ping (zwei Ringe,
    # `ping_dauer` Sekunden je Welle).
    gestoert=dict(dichte=0.42, bilder=6, takt=14.0, streifen_tempo=0.7, streifen_hoehe=0.12,
                  ping_dauer=1.4),
)

# Spielerkosmetik: eigener Ton und eigenes Bild fuer die Blendgranate.
#
# Ein erster Versuch, wie Spieler selbst etwas ins Spiel bringen. Gemacht
# wird es in der Kontoseite (KONTO.html, Reiter KOSMETIK), abgelegt im
# Konto auf dem Server (Tabelle `kosmetik`, docs/KONTO.md 5.6), verteilt
# in der Lobby an alle Mitspieler (spielerkosmetik.py). Was hier steht,
# prueft das Spiel bei **jedem** Paket - auch bei dem, das ein anderer
# Rechner schickt. Eine veraenderte Kontoseite kommt damit nicht weiter
# als die echte.
SPIELERKOSMETIK = dict(
    ton_min=1.0,            # Sekunden. Kuerzer geht nicht: ein Klick ist kein Knall
    ton_max=4.0,            # Sekunden. Laenger blockiert es den Ton der Runde
    ton_bytes=400_000,      # so gross darf die WAV-Datei hoechstens sein
    ton_raten=(11025, 16000, 22050, 32000, 44100, 48000),
    # Der Ton muss immer leiser werden. Die Kontoseite rechnet es vor; das
    # Spiel sorgt trotzdem selbst dafuer, damit kein Paket daran vorbei
    # kommt. Gefuehrt wird eine Obergrenze, die nie steigt und am Ende
    # null ist (spielerkosmetik.ton_ausklingen).
    ton_abschnitt=0.02,     # Sekunden je Abschnitt beim Pruefen
    ton_anlauf=0.12,        # so lange darf es am Anfang noch anschwellen
    ton_ausklang=1.0,       # ueber diesen Anteil faellt die Grenze auf null
    ton_abfall=0.95,        # so weit folgt die Grenze je Abschnitt nach unten
    bild_bytes=150_000,     # so gross darf das PNG hoechstens sein
    bild_max=320,           # so breit und hoch hoechstens
    # Wo und wie gross es im Weiss steht, steht im PNG selbst (ein
    # tEXt-Abschnitt "dustfront", gesetzt von der Kontoseite): Mitte x, y
    # als Anteil am Bild, Hoehe h als Anteil an der Bildhoehe. Fehlt er,
    # fuellt das Bild den ganzen Schirm. Was darin steht, wird auf diese
    # Bereiche gekappt.
    lage_xy=(-0.5, 1.5),
    lage_h=(0.05, 4.0),
    teil=8000,              # Zeichen je Netzmeldung
    teile_je_schritt=2,     # so viele Teile gehen je Schritt hinaus
    teile_max=100,          # mehr Teile hat kein gueltiges Paket (groesstes: 92)
)

# Kosmetik im Spiel bearbeiten (seit 0.34.135, kosmetik_bearbeiten.py).
# Dateien liegen im Ordner `ordner` neben den Einstellungen oder werden ins
# Fenster gezogen; groesser als `datei_max` Bytes wird nichts gelesen, von
# einem Ton hoechstens `ton_quelle_max` s. Heraus kommt eine WAV mit `rate`.
# LAUTER geht von lauter[0] bis lauter[1] (mal), BASS mischt bis `bass` mal
# den Tiefpass unter `bass_grenze` Hz dazu, GROESSE ist die Hoehe des Bildes
# als Anteil am Schirm.
KOSMETIK_EDITOR = dict(
    ordner="kosmetik",
    datei_max=40_000_000,
    ton_quelle_max=600,
    rate=22050,
    lauter=(0.5, 3.0),
    bass=2.0,
    bass_grenze=160.0,
    groesse=(0.1, 2.0),
    vorschau_laut=0.8,
)

# Die Blendgranate.
#
# **Sie unterscheidet keine Mannschaften.** Wer hinsieht, ist geblendet -
# die eigenen Leute, man selbst, jeder. Das ist ausdruecklich so gewollt
# und nicht vergessen: eine Blendgranate, die nur Gegner trifft, ist
# keine Entscheidung mehr, sondern ein Knopf.
#
# Wie stark es trifft, rechnet **jeder Rechner fuer sich** aus der Lage
# des Blitzes. Nichts davon wird uebertragen, und darum kann auch nichts
# auseinanderlaufen: gleiche Lage, gleiche Rechnung, gleiches Ergebnis.
# Der Gastgeber entscheidet hier nichts - es ist eine Frage des Bildes
# und nicht des Spiels.
#
# Drei Dinge zaehlen, und alle drei kann man im Gefecht lernen:
#
#   Ebene       Ein Blitz auf einer anderen Etage blendet nicht.
#   Sicht       Steht eine Wand dazwischen, passiert nichts. Wegdrehen
#               hilft nicht ganz, aber deutlich (siehe `abgewandt`).
#   Entfernung  Nah voll, ab `weite` gar nicht.
BLENDEN = dict(
    # Seit 0.32 eine Waffe fuer die kurze Distanz (gemeldet: "soll wirklich
    # eher fuer Nahdistanz nutzbar sein"). Vorher reichte das Weiss bis
    # rund 250 Pixel, jetzt bis rund 150 - etwa fuenf Kacheln.
    weite=200.0,          # ab hier blendet sie nicht mehr (vorher 360)
    nah=70.0,             # bis hierhin blendet sie voll (vorher 90)
    # Ganz nah blendet sie auch den, der wegschaut. Man dreht sich im
    # Gefecht staendig; ob ein Blitz direkt neben einem wirkt, hing sonst
    # davon ab, wohin die Maus gerade zeigte - Glueck statt Spiel.
    rundum=64.0,          # so nah wirkt sie in jede Richtung (zwei Kacheln)
    dauer=2.6,            # so lange dauert die volle Blendung
    mindest=0.55,         # so lange mindestens, wenn sie ueberhaupt trifft
    # Ganz weiss und deckend: wer voll getroffen ist, sieht nichts mehr -
    # keine Welt, keine Anzeige. Gemeldet war, dass die alte Fassung
    # (90 % Deckkraft, leicht gelblich) zu durchsichtig und zu matt war.
    # Erst wenn die Blendung unter `deckend_ab` faellt, scheint das Bild
    # wieder durch. Ein schwacher Blitz (weit weg, weggedreht) kommt gar
    # nicht so hoch und bleibt darum durchsichtig.
    weiss=1.0,            # wie weiss das Bild wird, 0 bis 1
    deckend_ab=0.55,      # ab dieser Staerke ist nichts mehr zu sehen
    abklingen=1.8,        # je hoeher, desto schneller wird wieder klar
    abgewandt=0.35,       # so viel bleibt uebrig, wenn man weggedreht steht
    # Darunter kein Weiss, nur die Explosion in der Welt. Hoeher als
    # `abgewandt`: wer wegschaut, wird nicht geblendet - ausser innerhalb
    # von `rundum`. Bei Blick auf den Blitz endet das Weiss bei rund 150
    # Pixeln (nah + (1 - schwelle) * (weite - nah)).
    schwelle=0.4,
    glitzer_dauer=1.1,    # so lange leuchtet der Glitzer nach
    staub=1.3,            # Wucht des Staubs, den sie aufwirbelt
    kamera=2.5,           # Kameraschlag - weniger als bei der Granate
    blickwinkel=100.0,    # innerhalb dieses Kegels gilt man als hinsehend
    # Der Funke in der Welt: klein, hell, kurz. Aus der Entfernung soll
    # man ein Blitzen sehen und nicht eine Explosion.
    funke_dauer=0.22,
    funke_gross=13.0,
    ton_dauer=2.2,        # so lange klingt das Pfeifen im Ohr nach
    # Wie laut der Knall ist (seit 0.32.7, gemeldet: "deutlich leiser, wenn
    # man weiter weg ist oder nicht hinschaut - aber immer noch hoerbar").
    # Zur gewoehnlichen Entfernungsdaempfung (AUDIO) kommen zwei Faktoren:
    # bis `rundum` ist er voll; bis `ton_weite` sinkt er auf `ton_fern`,
    # und wer wegschaut, hoert ihn mit `ton_abgewandt`. Nie leiser als
    # `ton_mindest` - wer ihn ueberhaupt hoeren kann, soll ihn erkennen.
    ton_weite=500.0,
    ton_fern=0.45,
    ton_abgewandt=0.5,
    ton_mindest=0.12,
)

# ══════════════════════════════════════════════════ SKINS
#
# Vorbereitung fuer das, was spaeter kommt: austauschbare Bilder und
# Klaenge je Gegenstand, ohne dass eine Zeile Code sich aendert.
#
# Der Griff dazu ist eine **Rolle**. Der Code fragt nie nach einem
# Dateinamen, sondern nach einer Rolle - "das Bild, das fliegt", "der
# Knall" -, und diese Tabelle sagt, welcher Name gerade dahintersteht.
# Eine Skin aendert nur die Tabelle.
#
# Warum nicht einfach die Datei austauschen? Weil dann alle dieselbe
# Blendgranate haetten. Eine Skin gehoert einem Spieler, und zwei Spieler
# in derselben Runde sollen verschiedene tragen koennen - genau dafuer
# muss der Name zur Laufzeit umschaltbar sein und nicht im Ordner liegen.
SKIN_ROLLEN = {
    "blend_flug": "blendgranate",      # das Bild, das durch die Luft geht
    "blend_hand": "spieler_blend",     # die Figur, die sie traegt
    "blend_symbol": "waffe_blend",     # das Zeichen in der Hotbar
    "blend_knall": "blend",            # Klang beim Zuenden
    "blend_pfeifen": "blend_pfeifen",  # Klang danach im Ohr
    "molotov_flug": "molotov",
    "molotov_hand": "spieler_molotov",
    "molotov_symbol": "waffe_molotov",
    "molotov_knall": "molotov",
    # Die Figur selbst. `figur` ist die Gestalt ohne Waffe, `boden` die
    # liegende. Die Figuren mit Waffe entstehen daraus und aus der
    # Waffenrolle - deshalb steht hier nicht jede Kombination einzeln.
    "figur": "spieler",
    "figur_boden": "spieler_boden",
}

# Und je Schusswaffe dieselben drei Rollen. Als Schleife und nicht von
# Hand, damit eine neue Waffe nicht drei vergessene Zeilen bedeutet.
for _w in ("repetierer", "sturm", "schrot", "scharf", "lmg", "granate",
           "rauch", "brecheisen", "rakete"):
    SKIN_ROLLEN["%s_hand" % _w] = "spieler_%s" % _w
    SKIN_ROLLEN["%s_symbol" % _w] = "waffe_%s" % _w
    SKIN_ROLLEN["%s_knall" % _w] = ("schuss_%s" % _w
                                    if "schuss_%s" % _w in KLANG_NAMEN
                                    else "schuss")
# Das Zeichen jeder anderen Waffe (seit 0.34.135, gemeldet: auf der
# Kontoseite und in der Kosmetik standen neue Waffen lila): dasselbe Bild
# wie in der Hotbar (inventar.symbol).
for _w in WAFFEN:
    SKIN_ROLLEN.setdefault("%s_symbol" % _w, "waffe_%s" % _w)

# ══════════════════════════════════════════════════ FIGUREN (seit 0.34.60)
#
# Die Figuren aus dem Paket `dustfront_figuren` (vier Runden mit dem
# Besitzer abgestimmt, alle auf "Behalten"): 14 Operators und 17 Soldaten
# als Aussehen fuer Spieler und Bots, 8 NPCs und 3 Tiere fuer die Welt.
# Gezeichnet in dustfront/art_figuren.py, im Stil von art._figur: 28 x 28,
# Blick nach +x, Schultern 14 x 16, Kopf r 5. Hier stehen nur die Daten -
# genau die Werte aus `designs.json` des Pakets.
#
#   rumpf, kante, akzent   wie bei art._figur
#   kopf                   Helm, Kappe, Kapuze ... (art_figuren._kopf)
#   kopffarbe, haut        Farben des Kopfes
#   weste, westenfarbe     platten, schwer, kreuz, bandelier, granaten
#   ruecken                Funkgeraet, Rucksack, Fallschirm ...
#   arme                   waffe (Vorgabe): haelt, was er traegt. Sonst
#                          etwas Festes (Schild, Pistole, Klemmbrett ...)
#   tarn                   Farben der Tarnflecken
#   ghillie, breit, rang, armbinde, offizier, brille, ausweis, nvg_an
#   gemerkt                was abgelegt ist, aber nicht verloren (seit 0.34.210,
#                          gewuenscht: "Ruecken auf Groesse der Standardfigur,
#                          Objekt am Ruecken entfernen und fuer spaeter speichern").
#                          Gezeichnet wird es nicht; der Testmodus zeigt es (Zeile
#                          SKINS: RUECKEN), damit es spaeter z. B. als Ausruestung
#                          wiederkommen kann. Kein Skin ragt hinten ueber die
#                          Standardfigur hinaus.
#
# Gestaltungsregeln des Besitzers: Groesse wie die bestehenden Figuren,
# keine Pflichtwaffe, keine Maentel, Soldaten bleiben gruen - die
# Mannschaft zeigen helle Neon-Markierungen (FIGUREN_NEON), NPC-Haende
# vorn, Gegenstaende nicht fest an der Figur.
FIGUREN = {
    # OPERATOR
    "ghost": dict(name='GHOST', text='Man sieht nur den Totenkopf. Meistens zu spät.', rumpf=(52, 54, 56), kante=(18, 18, 20), akzent=(226, 60, 44), kopf='totenkopf', weste='platten', westenfarbe=(36, 38, 40), gemerkt=dict(ruecken='funk')),
    "spectre": dict(name='SPECTRE', text='Drei Röhren Nachtsicht. Die Nacht gehört ihm.', rumpf=(44, 50, 66), kante=(16, 18, 26), akzent=(120, 255, 140), kopf='nvg', kopffarbe=(58, 64, 78), nvg_an=True, tarn=((40, 44, 56), (28, 30, 38), (60, 64, 78)), weste='platten', westenfarbe=(30, 34, 44)),
    "reaper": dict(name='REAPER', text='Rote Augen unter der Kapuze. Redet nicht viel.', rumpf=(72, 62, 58), kante=(22, 18, 18), akzent=(236, 50, 40), kopf='kapuze_augen', kopffarbe=(64, 54, 50), umhang=(54, 46, 44), weste='platten', westenfarbe=(46, 40, 38)),
    "viper": dict(name='VIPER', text='Waldtarn in einem Land ohne Wald.', rumpf=(76, 88, 52), kante=(28, 34, 20), akzent=(200, 230, 90), kopf='shemagh', kopffarbe=(140, 132, 96), tarn=((70, 84, 48), (52, 60, 36), (110, 100, 64)), weste='kreuz'),
    "nomad": dict(name='NOMAD', text='Kennt jede Düne. Behauptet er.', rumpf=(168, 144, 102), kante=(66, 52, 32), akzent=(110, 170, 120), kopf='boonie', kopffarbe=(150, 128, 88), tarn=((170, 146, 102), (130, 106, 70), (186, 166, 124)), gemerkt=dict(pack=(118, 104, 70), ruecken='rucksack')),
    "ronin": dict(name='RONIN', text='Rotes Stirnband, ruhige Hand.', rumpf=(78, 74, 76), kante=(24, 22, 24), akzent=(206, 52, 40), haut=(164, 118, 82), kopf='stirnband', kopffarbe=(30, 26, 24), gemerkt=dict(ruecken='schwert')),
    "havoc": dict(name='HAVOC', text='Kommt nicht schnell. Aber kommt an.', rumpf=(78, 80, 74), kante=(24, 26, 24), akzent=(240, 160, 50), kopf='visier', kopffarbe=(60, 62, 58), weste='schwer', westenfarbe=(46, 48, 44), gemerkt=dict(breit=True)),
    "raven": dict(name='RAVEN', text='Schwarz wie die Nacht, durch die er sieht.', rumpf=(64, 60, 72), kante=(18, 16, 22), akzent=(170, 120, 230), kopf='nvg2', kopffarbe=(58, 54, 66), umhang=(46, 42, 54), weste='platten', westenfarbe=(40, 38, 46)),
    "falcon": dict(name='FALCON', text='Den Helm hat er noch. Das Flugzeug nicht.', rumpf=(104, 108, 92), kante=(38, 40, 32), akzent=(240, 190, 60), kopf='pilot', kopffarbe=(196, 196, 186), gemerkt=dict(ruecken='fallschirm')),
    "cobra": dict(name='COBRA', text='Das Barett sitzt. Immer.', rumpf=(88, 96, 58), kante=(32, 36, 20), akzent=(240, 210, 90), haut=(122, 84, 58), kopf='barett', kopffarbe=(40, 70, 40), weste='kreuz', gemerkt=dict(ruecken='funk')),
    "mantis": dict(name='MANTIS', text='Wartet stundenlang. Trifft einmal.', rumpf=(78, 90, 50), kante=(30, 36, 18), akzent=(200, 240, 120), kopf='boonie', kopffarbe=(84, 92, 54), tarn=((70, 84, 48), (52, 60, 36), (110, 100, 64)), gemerkt=dict(ghillie=True)),
    "jackal": dict(name='JACKAL', text='Kappe verkehrt herum, Plan auch.', rumpf=(176, 150, 106), kante=(70, 56, 36), akzent=(230, 120, 60), kopf='kappe_rueck', kopffarbe=(110, 94, 70), tarn=((170, 146, 102), (130, 106, 70), (186, 166, 124)), weste='platten', westenfarbe=(132, 112, 78)),
    "wolf": dict(name='WOLF', text='Wartet noch immer auf den ersten Schnee.', rumpf=(196, 200, 202), kante=(70, 74, 78), akzent=(90, 170, 230), kopf='headset_maske', kopffarbe=(214, 218, 220), tarn=((200, 204, 206), (150, 156, 160), (220, 222, 224)), weste='platten', westenfarbe=(150, 156, 160)),
    "kestrel": dict(name='KESTREL', text='Alles wird gefilmt. Auch das Stolpern.', rumpf=(100, 102, 104), kante=(32, 34, 36), akzent=(255, 120, 60), kopf='kamera_helm', kopffarbe=(78, 80, 82), tarn=((96, 98, 100), (60, 62, 66), (130, 132, 132)), weste='platten', westenfarbe=(56, 58, 60)),
    # SOLDAT
    "rekrut": dict(name='REKRUT', text='Ein Helm, ein Gewehr, viel Hoffnung.', rumpf=(112, 114, 76), kante=(40, 42, 24), akzent=(210, 200, 150), kopf='helm', kopffarbe=(96, 100, 64)),
    "schuetze": dict(name='SCHÜTZE', text='Das Rückgrat jedes Trupps.', rumpf=(104, 110, 70), kante=(38, 40, 22), akzent=(210, 200, 150), kopf='helm', kopffarbe=(90, 96, 60), tarn=((70, 84, 48), (52, 60, 36), (110, 100, 64)), weste='platten', gemerkt=dict(ruecken='rucksack')),
    "gefreiter": dict(name='GEFREITER', text='Zwei Winkel auf der Schulter, und stolz darauf.', rumpf=(104, 110, 70), kante=(38, 40, 22), akzent=(210, 200, 150), kopf='helm', kopffarbe=(90, 96, 60), rang=2, tarn=((70, 84, 48), (52, 60, 36), (110, 100, 64)), weste='platten'),
    "mg_schuetze": dict(name='MG-SCHÜTZE', text='Trägt die Munition für alle. Und verbraucht sie.', rumpf=(98, 104, 66), kante=(34, 36, 20), akzent=(210, 200, 150), kopf='helm', kopffarbe=(84, 90, 56), tarn=((70, 84, 48), (52, 60, 36), (110, 100, 64)), weste='bandelier', gemerkt=dict(breit=True)),
    "funker": dict(name='FUNKER', text='Hört alles. Vor allem Rauschen.', rumpf=(104, 110, 70), kante=(38, 40, 22), akzent=(210, 200, 150), kopf='kopfhoerer', kopffarbe=(70, 52, 34), tarn=((70, 84, 48), (52, 60, 36), (110, 100, 64)), gemerkt=dict(ruecken='funk')),
    "sanitaeter": dict(name='SANITÄTER', text='Flickt zusammen, was noch atmet.', rumpf=(110, 112, 80), kante=(40, 42, 26), akzent=(230, 230, 220), armbinde=True, kopf='helm', kopffarbe=(96, 100, 66), gemerkt=dict(ruecken='sani')),
    "pionier": dict(name='PIONIER', text='Baut erst auf. Sprengt es dann.', rumpf=(104, 100, 70), kante=(38, 36, 22), akzent=(230, 160, 50), arme='waffe', kopf='helm', kopffarbe=(88, 86, 58), weste='platten', gemerkt=dict(ruecken='sprengpack')),
    "grenadier": dict(name='GRENADIER', text='Klopft nicht an.', rumpf=(100, 106, 68), kante=(36, 38, 22), akzent=(220, 160, 60), kopf='helm', kopffarbe=(86, 92, 58), tarn=((70, 84, 48), (52, 60, 36), (110, 100, 64)), weste='granaten'),
    "scharfschuetze": dict(name='SCHARFSCHÜTZE', text='Du siehst ihn nicht. Das ist der Sinn.', rumpf=(92, 100, 60), kante=(32, 36, 20), akzent=(200, 220, 140), kopf='boonie', kopffarbe=(100, 104, 66), gemerkt=dict(ghillie=True)),
    "offizier": dict(name='OFFIZIER', text='Zeigt gern auf Karten.', rumpf=(104, 110, 70), kante=(38, 40, 22), akzent=(196, 196, 150), kopf='feldmuetze_offizier', kopffarbe=(84, 92, 58), offizier=True, tarn=((70, 84, 48), (52, 60, 36), (110, 100, 64)), weste='platten', westenfarbe=(76, 82, 52), gemerkt=dict(ruecken='fernglas')),
    "schildtraeger": dict(name='SCHILDTRÄGER', text='Die Welt durch ein kleines Fenster.', rumpf=(104, 110, 70), kante=(38, 40, 22), akzent=(150, 200, 200), alt_id='rhino', arme='schild', kopf='visier', kopffarbe=(90, 96, 60), schildfarbe=(78, 86, 64), tarn=((70, 84, 48), (52, 60, 36), (110, 100, 64)), weste='schwer', westenfarbe=(70, 76, 46), gemerkt=dict(breit=True)),
    "panzerfahrer": dict(name='PANZERFAHRER', text='Hat sich oft genug den Kopf gestoßen.', rumpf=(78, 76, 66), kante=(26, 24, 20), akzent=(140, 200, 220), arme='pistole', kopf='haube', kopffarbe=(84, 66, 46)),
    "fallschirmjaeger": dict(name='FALLSCHIRMJÄGER', text='Der Schirm ging auf. Diesmal.', rumpf=(118, 108, 78), kante=(42, 38, 24), akzent=(200, 200, 150), kopf='helm', kopffarbe=(80, 84, 60), tarn=((96, 90, 60), (140, 128, 92)), gemerkt=dict(ruecken='fallschirm')),
    "gebirgsjaeger": dict(name='GEBIRGSJÄGER', text='Weiß wie der Schnee, den hier keiner kennt.', rumpf=(200, 202, 200), kante=(72, 76, 78), akzent=(90, 140, 200), kopf='muetze', kopffarbe=(170, 172, 170), tarn=((200, 204, 206), (150, 156, 160), (220, 222, 224)), gemerkt=dict(pack=(150, 150, 140), ruecken='rolle')),
    "wuestenschuetze": dict(name='WÜSTENSCHÜTZE', text='Hat Sand an Stellen, von denen er nicht spricht.', rumpf=(172, 146, 104), kante=(68, 54, 34), akzent=(220, 120, 60), kopf='shemagh', kopffarbe=(196, 180, 140), tarn=((170, 146, 102), (130, 106, 70), (186, 166, 124)), weste='platten', westenfarbe=(140, 118, 80)),
    "stadtkaempfer": dict(name='STADTKÄMPFER', text='Fühlt sich zwischen Mauern am wohlsten.', rumpf=(100, 102, 104), kante=(34, 36, 38), akzent=(120, 200, 230), kopf='visier', kopffarbe=(70, 72, 76), tarn=((96, 98, 100), (60, 62, 66), (130, 132, 132)), weste='platten', westenfarbe=(60, 62, 66)),
    "wachposten": dict(name='WACHPOSTEN', text='Schläft nie. Fast nie.', rumpf=(104, 110, 70), kante=(38, 40, 22), akzent=(230, 200, 120), arme='waffe', kopf='muetze', kopffarbe=(70, 76, 50), mantel=(80, 84, 62), ruecken='schulterlampe', tarn=((70, 84, 48), (52, 60, 36), (110, 100, 64))),
    # LADEN (seit 0.34.224): was es nur im Demo-Shop gibt (dustfront/laden.py).
    # Nur Aussehen: dieselbe Groesse und dieselbe Markierung der Mannschaft wie
    # jede andere Figur.
    "aschekoenig": dict(name='ASCHEKÖNIG', text='Eine Krone aus Schrott. Regiert über alles, was nicht mehr brennt.', rumpf=(58, 44, 62), kante=(20, 14, 24), akzent=(236, 64, 60), kopf='krone', kopffarbe=(44, 36, 48), weste='platten', westenfarbe=(78, 58, 86)),
    "sternenfahrer": dict(name='STERNENFAHRER', text='Falscher Planet, richtiger Anzug.', rumpf=(214, 216, 214), kante=(78, 82, 90), akzent=(240, 188, 74), kopf='astro', kopffarbe=(232, 234, 232), weste='platten', westenfarbe=(150, 156, 164)),
    "tieftaucher": dict(name='TIEFTAUCHER', text='Sucht seit Jahren das Meer. Fand bisher nur Sand.', rumpf=(96, 78, 54), kante=(34, 26, 16), akzent=(96, 214, 220), kopf='taucher', kopffarbe=(186, 132, 62), weste='kreuz'),
    "schweisser": dict(name='SCHWEISSER', text='Repariert alles. Auch Dinge, die noch ganz waren.', rumpf=(92, 78, 62), kante=(30, 24, 18), akzent=(120, 255, 120), kopf='schweisser', kopffarbe=(66, 68, 70), weste='schwer', westenfarbe=(122, 84, 46)),
    "kabuto": dict(name='KABUTO', text='Roter Lack, goldene Hörner, sehr gute Haltung.', rumpf=(122, 30, 30), kante=(38, 10, 12), akzent=(240, 196, 84), kopf='kabuto', kopffarbe=(156, 36, 34), weste='schwer', westenfarbe=(64, 22, 24)),
    "ritter": dict(name='RITTER', text='Die Rüstung hält Pfeile ab. Pfeile gibt es hier keine.', rumpf=(150, 156, 164), kante=(48, 52, 60), akzent=(214, 52, 52), kopf='ritter', kopffarbe=(178, 184, 192), weste='schwer', westenfarbe=(118, 124, 134)),
    "seuchentrupp": dict(name='SEUCHENTRUPP', text='Gelb ist die Farbe der Vorsicht. Und dieses Anzugs.', rumpf=(214, 184, 54), kante=(74, 60, 14), akzent=(130, 255, 130), kopf='gasmaske', kopffarbe=(226, 196, 66), weste='kreuz'),
    "marshal": dict(name='MARSHAL', text='Im Staubtal gilt sein Gesetz. Meistens bis Mittag.', rumpf=(110, 74, 46), kante=(38, 24, 14), akzent=(246, 206, 92), haut=(196, 150, 112), kopf='cowboy', kopffarbe=(134, 92, 54), weste='bandelier'),
    "einheit_7": dict(name='EINHEIT 7', text='Einheit 1 bis 6 haben gekündigt.', rumpf=(112, 122, 130), kante=(34, 38, 44), akzent=(90, 240, 220), kopf='robo', kopffarbe=(142, 152, 160), weste='platten', westenfarbe=(76, 84, 92)),
    "sandhai": dict(name='SANDHAI', text='Man sieht erst die Flosse. Dann nichts mehr.', rumpf=(84, 104, 124), kante=(26, 34, 44), akzent=(236, 240, 240), kopf='hai', kopffarbe=(98, 120, 142), weste='platten', westenfarbe=(206, 212, 214)),
    "vogelscheuche": dict(name='VOGELSCHEUCHE', text='Steht gern still. Die Vögel sind trotzdem weg.', rumpf=(126, 92, 58), kante=(42, 30, 18), akzent=(236, 190, 90), haut=(204, 176, 120), kopf='stroh', kopffarbe=(214, 180, 92), tarn=((150, 60, 44), (92, 104, 62), (180, 140, 78)), weste='kreuz'),
    "discofieber": dict(name='DISCOFIEBER', text='Gute Tarnung, solange überall Lichter blinken.', rumpf=(108, 44, 128), kante=(36, 14, 44), akzent=(255, 120, 220), kopf='disko', kopffarbe=(190, 196, 210), weste='bandelier', patronen=(255, 150, 230)),
    "kuerbiskopf": dict(name='KÜRBISKOPF', text='Selbst geschnitzt. Das ganze Jahr über passend.', rumpf=(50, 46, 48), kante=(16, 14, 16), akzent=(255, 214, 90), kopf='kuerbis', kopffarbe=(222, 118, 36), weste='kreuz'),
    "aschefuchs": dict(name='ASCHEFUCHS', text='Schlau, schnell und hat dein Medkit.', rumpf=(150, 82, 40), kante=(50, 26, 12), akzent=(240, 236, 226), kopf='fuchs', kopffarbe=(206, 112, 48), tarn=((168, 92, 44), (120, 62, 30), (224, 214, 196))),
    "sendeschluss": dict(name='SENDESCHLUSS', text='Auf allen Kanälen läuft nur noch Rauschen.', rumpf=(84, 80, 72), kante=(28, 26, 22), akzent=(130, 230, 255), kopf='monitor', kopffarbe=(120, 104, 82), weste='platten', westenfarbe=(56, 54, 50)),
    "bambusbaer": dict(name='BAMBUSBÄR', text='Kuschelig, bis jemand den Bambus anfasst.', rumpf=(44, 44, 46), kante=(14, 14, 16), akzent=(120, 200, 90), kopf='panda', kopffarbe=(232, 232, 226), weste='platten', westenfarbe=(222, 222, 216)),
    # NPC
    "haendler": dict(name='HÄNDLER', text='Hat alles. Fragt nicht, woher.', rumpf=(150, 92, 54), kante=(56, 32, 18), akzent=(60, 140, 160), arme='vorne', haut=(122, 84, 58), kopf='turban', kopffarbe=(196, 180, 140), gemerkt=dict(ruecken='riesen')),
    "aerztin": dict(name='ÄRZTIN', text='Erst die Akte, dann der Arm.', rumpf=(92, 140, 132), kante=(30, 56, 52), akzent=(120, 180, 220), armbinde=True, arme='klemmbrett', kopf='zopf', kopffarbe=(110, 70, 40), mantel=(206, 202, 190), gemerkt=dict(ruecken='sanitasche_klein')),
    "wissenschaftler": dict(name='WISSENSCHAFTLER', text='Das Gerät tickt. Das ist normal, sagt er.', rumpf=(196, 198, 196), kante=(84, 84, 80), akzent=(120, 200, 160), arme='geigerzaehler', ausweis=True, brille=True, haut=(214, 176, 140), kopf='glatze', mantel=(214, 214, 208)),
    "fluechtling": dict(name='FLÜCHTLING', text='Alles, was geblieben ist, in einem Bündel.', rumpf=(128, 102, 80), kante=(48, 36, 26), akzent=(200, 160, 110), arme='vorne', haut=(122, 84, 58), kopf='kopftuch', kopffarbe=(140, 70, 60), umhang=(110, 86, 66), gemerkt=dict(ruecken='buendel')),
    "pilger": dict(name='PILGER', text='Folgt dem Licht. Trägt es selbst.', rumpf=(140, 116, 86), kante=(52, 40, 28), akzent=(250, 200, 90), arme='laterne', kopf='kapuze_offen', kopffarbe=(124, 100, 72), mantel=(130, 106, 78), gemerkt=dict(pack=(110, 92, 64), ruecken='rolle')),
    "schmuggler": dict(name='SCHMUGGLER', text='In der Kiste? Nur Kartoffeln.', rumpf=(84, 62, 48), kante=(28, 20, 16), akzent=(200, 160, 80), arme='vorne', haut=(122, 84, 58), kopf='kappe', kopffarbe=(44, 40, 38), mantel=(60, 52, 46), weste='kreuz'),
    "hirte": dict(name='HIRTE', text='Die Herde ist weg. Er sucht noch.', rumpf=(150, 128, 96), kante=(56, 46, 30), akzent=(150, 60, 50), arme='halb_vorne', haut=(122, 84, 58), kopf='kopftuch', kopffarbe=(200, 186, 150), umhang=(120, 96, 70), gemerkt=dict(ruecken='tasche')),
    "ueberlebende": dict(name='ÜBERLEBENDE', text='Hat schon Schlimmeres gesehen.', rumpf=(120, 96, 72), kante=(44, 34, 24), akzent=(206, 170, 64), arme='vorne', haut=(164, 118, 82), kopf='stirnband', kopffarbe=(70, 46, 30), gemerkt=dict(ruecken='kanister')),
}

# Gruppen, in der Reihenfolge, in der das Paket sie zeigt.
FIGUREN_GRUPPEN = {
    "OPERATOR": ("ghost", "spectre", "reaper", "viper", "nomad", "ronin", "havoc", "raven",
                 "falcon", "cobra", "mantis", "jackal", "wolf", "kestrel"),
    "SOLDAT": ("rekrut", "schuetze", "gefreiter", "mg_schuetze", "funker", "sanitaeter",
               "pionier", "grenadier", "scharfschuetze", "offizier", "schildtraeger",
               "panzerfahrer", "fallschirmjaeger", "gebirgsjaeger", "wuestenschuetze",
               "stadtkaempfer", "wachposten"),
    "NPC": ("haendler", "aerztin", "wissenschaftler", "fluechtling", "pilger", "schmuggler",
            "hirte", "ueberlebende"),
    # Nur im Demo-Shop (seit 0.34.224, LADEN weiter unten).
    "LADEN": ("aschekoenig", "sternenfahrer", "tieftaucher", "schweisser", "kabuto", "ritter",
              "seuchentrupp", "marshal", "einheit_7", "sandhai", "vogelscheuche", "discofieber",
              "kuerbiskopf", "aschefuchs", "sendeschluss", "bambusbaer"),
}

# Die Mannschaft an der Figur: zwei Neon-Streifen auf den Schultern und ein
# Leuchtfleck am Hinterkopf, (Kern, Licht). Gemeldet: "Soldaten behalten
# ihren gruenen Look" - umgefaerbt wird nichts.
FIGUREN_NEON = {
    "ROT": ((255, 70, 52), (255, 186, 160)),
    "BLAU": ((52, 226, 255), (196, 250, 255)),
}

# Der Ghillie-Anzug (art_figuren._ghillie, seit 0.34.210 ueber der ganzen
# Figur, nur Kopf und Markierung liegen darauf). grund die Grundfarbe des
# Ueberwurfs, farben das Laub, ueber wie viele Pixel er groesser ist als die
# Schultern, flecken und zotteln wie viele, vorn_frei ab wie vielen Pixeln vor
# der Mitte nichts mehr liegt (Hand und Waffe).
GHILLIE = dict(grund=(58, 64, 36), farben=((74, 84, 46), (98, 96, 58), (62, 58, 36), (84, 98, 52)),
               ueber=2, flecken=46, zotteln=40, vorn_frei=5)

# Die UEBERLEBENDE bekommt ein zufaelliges Stirnband aus diesen Farben.
STIRNBAND_FARBEN = (("SENF", (206, 170, 64)), ("OLIV", (110, 124, 66)),
                    ("TÜRKIS", (64, 150, 150)), ("WEINROT", (140, 46, 56)),
                    ("SCHWARZ", (40, 38, 38)), ("WEISS", (222, 218, 204)))

# Die Tiere, je in drei Farben (die erste ist die Vorgabe). Eigene Masse:
# das Huhn ist bewusst klein, etwa so lang, wie eine Figur breit ist.
TIERE = {
    "schaf": dict(name="SCHAF", mass=(26, 20), leben=30.0, radius=8.0, farben=(
        ("WEISS", dict()),
        ("DUNKEL", dict(wolle=(96, 84, 74), gesicht=(30, 26, 24), seed=3)),
        ("GRAU", dict(wolle=(176, 172, 160), gesicht=(70, 62, 58), seed=5)))),
    "ziege": dict(name="ZIEGE", mass=(28, 18), leben=26.0, radius=7.0, farben=(
        ("BRAUN", dict()),
        ("SCHWARZ", dict(fell=(54, 48, 44), fleck=(210, 200, 182), seed=4)),
        ("SANDFARBEN", dict(fell=(196, 168, 120), fleck=(240, 232, 214), seed=6)))),
    "huhn": dict(name="HUHN", mass=(14, 11), leben=6.0, radius=4.0, farben=(
        ("BRAUN", dict()),
        ("WEISS", dict(gefieder=(232, 228, 216), fluegel=(196, 190, 176),
                       schwanz=(170, 164, 150))),
        ("SCHWARZ", dict(gefieder=(52, 54, 56), fluegel=(34, 36, 40),
                         schwanz=(24, 40, 36))))),
}

# NPCs in der Welt (Testmodus, seit 0.34.60): wie viel sie aushalten. Ihr
# Verhalten kommt mit der Kampagne (docs/KI.md).
NPC = dict(leben=60.0, radius=9.0)
# Wie die Tiere herumlaufen (Testmodus): ein Stueck in eine Richtung, dann
# eine Weile stehen. tempo in Pixeln je Sekunde, weite der Schritt, pause
# (von, bis) in Sekunden. reibung bremst einen Stoss (Treffer, Explosion).
TIER_LAUFEN = dict(tempo=(18.0, 30.0), weite=(16.0, 52.0), pause=(1.2, 4.5),
                   reibung=7.0)


def bild_kennung(text: str) -> str:
    """Ein angezeigter Name als Teil eines Bildnamens: klein, ohne Umlaute
    ("TÜRKIS" -> "tuerkis")."""
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.lower().replace(a, b)
    return text.replace(" ", "_").replace("-", "_")


# Die NPCs und Tiere sind feste Bilder (art_figuren.py). Die Skins der
# Spieler dagegen stehen nicht hier: sie kommen aus einem Muster
# (core.platzhalter_muster), sonst waeren es ueber tausend Eintraege.
for _skin in FIGUREN_GRUPPEN["NPC"]:
    BILD_MASS["npc_" + _skin] = BILD_MASS["spieler"]
for _band, _f in STIRNBAND_FARBEN:
    BILD_MASS["npc_ueberlebende_" + bild_kennung(_band)] = BILD_MASS["spieler"]
for _art, _t in TIERE.items():
    for _i, (_fn, _w) in enumerate(_t["farben"]):
        BILD_MASS["tier_%s" % _art if _i == 0
                  else "tier_%s_%s" % (_art, bild_kennung(_fn))] = _t["mass"]


# Seltenheitsstufen: Name und Farbe der Waren im Demo-Shop (LADEN, seit
# 0.34.224).
#
# Die Reihenfolge ist die Reihenfolge: je weiter hinten, desto seltener.
# `anteil` gehoert nur zum alten Kistenentwurf (kosmetik.py) - ausgelost
# wird im Spiel nichts.
SELTENHEIT = (
    dict(name="GEBRAUCHT",  farbe=(132, 124, 110), anteil=0.60),
    dict(name="INSTAND",    farbe=(96, 150, 196),  anteil=0.25),
    dict(name="SELTEN",     farbe=(140, 108, 208), anteil=0.10),
    dict(name="RAR",        farbe=(206, 84, 168),  anteil=0.04),
    dict(name="LEGENDE",    farbe=(232, 168, 56),  anteil=0.01),
)

# ── Der Demo-Shop (seit 0.34.224, dustfront/laden.py) ──────────────
#
# Gewuenscht: "wie in Spielen, wo man wirklich mit Echtgeld was kaufen kann" -
# aber nur als Demo. Darum: eine Kasse - und nirgends ein Feld fuer eine Karte
# oder ein Konto, keine Verbindung nach draussen, auf jeder Seite der Hinweis.
# Verkauft wird nur Aussehen, nie ein Vorteil; nichts wird ausgelost, und
# nichts laeuft ab.
#
# Bezahlt wird mit COINS (seit 0.34.236, vorher Dollar; ein Cent von damals ist
# ein Coin). Die gibt es fuer zu Ende gespielte Runden (`verdienst`).
#
# Eine Ware: art (figur | spur | kapsel | auftritt | titel), name, text, preis
# in Coins, stufe (K.SELTENHEIT). Eine Figur heisst wie in K.FIGUREN.
LADEN = dict(
    waehrung="$",
    guthaben_max=999999,              # Coins - mehr passt nicht in die Anzeige
    # Der Gutscheincode auf der Seite nach der Kasse (seit 0.34.236): er
    # schreibt das ausgesuchte Coin-Paket gut, zum Testen, so oft man will.
    # Hier steht nur seine Pruefsumme (laden.code_passt).
    code_hash="375dd2a46555744ccbc234c54c757811b936902e61d25a649674929ade53e7ad",
    code_laenge=24,
    # Was eine zu Ende gespielte Runde bringt (seit 0.34.236, laden.verdienst).
    # Gewuenscht: nach ein, zwei Runden eine Sache, fuer die Pakete "richtig
    # grinden". Eine ordentliche Runde von zehn Minuten bringt so um 220, eine
    # schwache um 100; Waren kosten 99 bis 1.499, Pakete 1.119 bis 2.089.
    # Alles waechst mit der Zeit: viele kurze Runden bringen nicht mehr als
    # eine lange.
    verdienst=dict(
        zeit_je_min=7.5, zeit_max=110,
        # Kampf und Hilfe in MVP-Punkten (bestenliste.mvp_punkte, ohne Sieg).
        leistung_je_punkt=0.08, leistung_je_min=13.0, leistung_max=130,
        # Fuers Team: zerstoerte Fahrzeuge, Eroberungen, Tore.
        fahrzeug=8, erobert=8, tor=15, team_je_min=5.0, team_max=40,
        welle=3, wellen_max=30,       # ueberstandene Wellen (EINZELSPIELER, PVE)
        sieg=45, sieg_voll_ab=240.0,  # so viele Sekunden, dann zaehlt er ganz
    ),
    # Was die Seite COINS HOLEN anbietet: (Coins = Preis in Cent, Coins obendrauf).
    aufladen=((499, 0), (999, 50), (1999, 150), (4999, 500), (9999, 1500)),
    # Leuchtspur: (dunkel, Farbe, hell). Alle hell: schlechter zu sehen als die
    # gewoehnliche ist keine - das waere ein Vorteil.
    spuren=dict(
        smaragd=((24, 96, 50), (70, 230, 110), (214, 255, 220)),
        amethyst=((74, 36, 128), (176, 96, 255), (238, 218, 255)),
        polarlicht=((20, 100, 110), (80, 240, 220), (224, 255, 250)),
        zuckerwatte=((130, 40, 96), (255, 120, 200), (255, 226, 244)),
        lava=((120, 26, 14), (255, 84, 40), (255, 220, 170)),
        weissglut=((120, 116, 104), (246, 244, 232), (255, 255, 255)),
        goldregen=((128, 88, 16), (255, 210, 60), (255, 248, 200)),
        regenbogen=None,              # jeder Schuss eine andere von oben
    ),
    # Der Lack der Hoellenkapsel: zwei Farben und ein Muster (art_kapsel._lack).
    # Das Band und das Licht der Mannschaft bleiben, wie sie sind.
    lacke=dict(
        rennstreifen=dict(grund=(196, 190, 176), zweit=(40, 42, 46), muster="streifen"),
        flammenmeer=dict(grund=(44, 40, 42), zweit=(236, 120, 36), muster="flammen"),
        schachmatt=dict(grund=(206, 202, 190), zweit=(46, 46, 50), muster="schach"),
        bonbon=dict(grund=(232, 150, 190), zweit=(250, 240, 244), muster="ringe"),
        froschteich=dict(grund=(86, 148, 70), zweit=(196, 224, 110), muster="punkte"),
        sternennacht=dict(grund=(40, 38, 78), zweit=(250, 236, 180), muster="sterne"),
        kupferkessel=dict(grund=(178, 106, 60), zweit=(214, 150, 96), muster="ringe"),
        eiszeit=dict(grund=(164, 206, 220), zweit=(236, 250, 255), muster="flammen"),
    ),
    # Der Auftritt auf dem Podest nach der Runde (sequenz_ende.py).
    auftritte=("konfetti", "feuerwerk", "funkenfontaene", "rauchzeichen", "blitzlicht",
               "goldschauer", "huehnerparade", "seifenblasen"),
    waren=dict(
        # Figuren
        aschekoenig=dict(art="figur", preis=1499, stufe=4),
        sternenfahrer=dict(art="figur", preis=1499, stufe=4),
        kabuto=dict(art="figur", preis=1299, stufe=4),
        discofieber=dict(art="figur", preis=1299, stufe=4),
        ritter=dict(art="figur", preis=999, stufe=3),
        tieftaucher=dict(art="figur", preis=999, stufe=3),
        einheit_7=dict(art="figur", preis=999, stufe=3),
        sendeschluss=dict(art="figur", preis=999, stufe=3),
        kuerbiskopf=dict(art="figur", preis=799, stufe=3),
        sandhai=dict(art="figur", preis=799, stufe=2),
        aschefuchs=dict(art="figur", preis=799, stufe=2),
        bambusbaer=dict(art="figur", preis=799, stufe=2),
        seuchentrupp=dict(art="figur", preis=599, stufe=2),
        marshal=dict(art="figur", preis=599, stufe=2),
        schweisser=dict(art="figur", preis=499, stufe=1),
        vogelscheuche=dict(art="figur", preis=499, stufe=1),
        # Leuchtspuren
        regenbogen=dict(art="spur", name="REGENBOGEN", preis=799, stufe=4, text="Jeder Schuss in einer anderen Farbe."),
        goldregen=dict(art="spur", name="GOLDREGEN", preis=499, stufe=3, text="Verschwendung kann so schön aussehen."),
        polarlicht=dict(art="spur", name="POLARLICHT", preis=399, stufe=2, text="Kühles Licht für heiße Läufe."),
        amethyst=dict(art="spur", name="AMETHYST", preis=399, stufe=2, text="Violett. Wie der Himmel nach dem Sturm."),
        zuckerwatte=dict(art="spur", name="ZUCKERWATTE", preis=299, stufe=2, text="Rosa. Die Wirkung bleibt dieselbe."),
        smaragd=dict(art="spur", name="SMARAGD", preis=299, stufe=1, text="Grün wie die Pflanzen, die es hier nicht gibt."),
        lava=dict(art="spur", name="LAVA", preis=299, stufe=1, text="Glüht dunkelrot nach."),
        weissglut=dict(art="spur", name="WEISSGLUT", preis=199, stufe=0, text="Schlicht, hell, sauber."),
        # Kapseln
        sternennacht=dict(art="kapsel", name="STERNENNACHT", preis=799, stufe=4, text="Nachthimmel mit Aufprall."),
        flammenmeer=dict(art="kapsel", name="FLAMMENMEER", preis=599, stufe=3, text="Gemalte Flammen für den Weg durch die echten."),
        bonbon=dict(art="kapsel", name="BONBON", preis=499, stufe=2, text="Süß bis zur Bodenberührung."),
        froschteich=dict(art="kapsel", name="FROSCHTEICH", preis=499, stufe=2, text="Quakt nicht. Landet trotzdem platschend."),
        eiszeit=dict(art="kapsel", name="EISZEIT", preis=499, stufe=2, text="Schmilzt beim Eintritt nur ein bisschen."),
        schachmatt=dict(art="kapsel", name="SCHACHMATT", preis=399, stufe=1, text="Der letzte Zug geht nach unten."),
        rennstreifen=dict(art="kapsel", name="RENNSTREIFEN", preis=399, stufe=1, text="Fällt gefühlt ein Drittel schneller."),
        kupferkessel=dict(art="kapsel", name="KUPFERKESSEL", preis=299, stufe=0, text="Handgeschlagen, mit Beulen ab Werk."),
        # Auftritte
        feuerwerk=dict(art="auftritt", name="FEUERWERK", preis=699, stufe=4, text="Der Himmel feiert mit."),
        huehnerparade=dict(art="auftritt", name="HÜHNERPARADE", preis=699, stufe=4, text="Niemand weiß, wem die Hühner gehören."),
        goldschauer=dict(art="auftritt", name="GOLDSCHAUER", preis=499, stufe=3, text="Es regnet Münzen. Leider aus Blech."),
        blitzlicht=dict(art="auftritt", name="BLITZLICHT", preis=399, stufe=2, text="Die Presse ist auch da."),
        funkenfontaene=dict(art="auftritt", name="FUNKENFONTÄNE", preis=399, stufe=2, text="Zwei Fontänen, eine davon genehmigt."),
        seifenblasen=dict(art="auftritt", name="SEIFENBLASEN", preis=299, stufe=1, text="Ein sanfter Abschluss."),
        rauchzeichen=dict(art="auftritt", name="RAUCHZEICHEN", preis=299, stufe=1, text="Heißt übersetzt: gewonnen."),
        konfetti=dict(art="auftritt", name="KONFETTI", preis=199, stufe=0, text="Der Klassiker. Findet man noch Wochen später."),
        # Titel
        t_schrottbaron=dict(art="titel", name="SCHROTTBARON", preis=299, stufe=3, text="Alter Adel aus Altmetall."),
        t_letzter_mann=dict(art="titel", name="LETZTER IM TRUPP", preis=199, stufe=2, text="Einer muss das Licht ausmachen."),
        t_staubfresser=dict(art="titel", name="STAUBFRESSER", preis=199, stufe=2, text="Lag schon überall einmal."),
        t_kapselpilot=dict(art="titel", name="KAPSELPILOT", preis=199, stufe=2, text="Lenken ist möglich. Bremsen nicht."),
        t_nur_kurz=dict(art="titel", name="NUR NOCH EINE RUNDE", preis=99, stufe=1, text="Das war vor vier Stunden."),
        t_medkit=dict(art="titel", name="MEDKIT-SAMMLER", preis=99, stufe=1, text="Für schlechte Zeiten. Und gute."),
        t_ping=dict(art="titel", name="ES WAR DER PING", preis=99, stufe=1, text="Immer."),
        t_zielscheibe=dict(art="titel", name="LAUFENDE ZIELSCHEIBE", preis=99, stufe=0, text="Lenkt ab. Freiwillig oder nicht."),
        t_plan=dict(art="titel", name="HAT EINEN PLAN", preis=99, stufe=0, text="Er ist nur noch nicht fertig."),
        t_probe=dict(art="titel", name="PROFI AUF PROBE", preis=99, stufe=0, text="Die Probezeit läuft seit Jahren."),
        t_huhn=dict(art="titel", name="FREUND DER HÜHNER", preis=99, stufe=1, text="Eine Ehre. Fragt die Hühner."),
        t_falsch=dict(art="titel", name="FALSCH ABGEBOGEN", preis=99, stufe=0, text="Und trotzdem angekommen."),
    ),
    # Pakete: was darin ist, und wie viel Prozent man spart. Was man schon hat,
    # zieht die Kasse ab (laden.preis).
    pakete=dict(
        p_orbit=dict(name="ORBIT-PAKET", text="Alles für den Sturz aus großer Höhe.", stufe=4, rabatt=30,
                     inhalt=("sternenfahrer", "polarlicht", "sternennacht", "t_kapselpilot")),
        p_hofstaat=dict(name="HOFSTAAT", text="König, Gold und ein Feuerwerk dazu.", stufe=4, rabatt=30,
                        inhalt=("aschekoenig", "goldregen", "feuerwerk", "t_schrottbaron")),
        p_tanzboden=dict(name="TANZBODEN", text="Für alle, die im Gefecht ihren eigenen Takt haben.", stufe=4, rabatt=30,
                         inhalt=("discofieber", "regenbogen", "konfetti", "bonbon")),
        p_tierheim=dict(name="TIERHEIM", text="Fuchs, Bär, Hai und eine sehr stolze Hühnerschar.", stufe=3, rabatt=35,
                        inhalt=("aschefuchs", "bambusbaer", "sandhai", "huehnerparade", "t_huhn")),
        p_werkstatt=dict(name="WERKSTATT", text="Funken, Kupfer und ein ehrlicher Beruf.", stufe=2, rabatt=25,
                         inhalt=("schweisser", "lava", "kupferkessel", "funkenfontaene")),
        p_wilder_westen=dict(name="HOHER MITTAG", text="Stern, Strohhut und Rauch am Horizont.", stufe=2, rabatt=25,
                             inhalt=("marshal", "vogelscheuche", "rauchzeichen", "t_staubfresser")),
    ),
)
# Name und Text der Figuren stehen schon in FIGUREN - an einer Stelle.
for _id, _w in LADEN["waren"].items():
    if _w["art"] == "figur":
        _w.update(name=FIGUREN[_id]["name"], text=FIGUREN[_id]["text"])
# Jede Leuchtspur ist ein eigenes Geschossbild (art.py): der Name geht mit der
# Weltmeldung an die Gaeste, wie jedes andere Bild auch.
for _id in LADEN["spuren"]:
    BILD_MASS["geschoss_" + _id] = BILD_MASS["geschoss"]


# Was gerade gewaehlt ist. Leer heisst: die Vorgabe aus SKIN_ROLLEN.
SKIN_WAHL: dict[str, str] = {}


def skin(rolle: str) -> str:
    """Welcher Name gerade hinter einer Rolle steht."""
    return SKIN_WAHL.get(rolle) or SKIN_ROLLEN.get(rolle, rolle)


def skin_setzen(rolle: str, name: str) -> bool:
    """Eine Rolle auf einen anderen Namen legen. False, wenn unbekannt."""
    if rolle not in SKIN_ROLLEN:
        return False
    if name:
        SKIN_WAHL[rolle] = str(name)
    else:
        SKIN_WAHL.pop(rolle, None)
    return True


def skin_zuruecksetzen() -> None:
    SKIN_WAHL.clear()


# Die Zielerfassung des Raketenwerfers.
#
# Rechte Maustaste halten, waehrend man auf jemanden zeigt. Ein Kreis
# zieht sich um ihn zusammen; ist er ganz zu, wechselt er die Farbe und
# die Erfassung steht. Danach lenkt die Rakete - aber sie kann keine
# engen Kurven, und daran scheitert sie an jeder Ecke.
#
# **Nach unten nur ueber einem Abgrund.** Wer eine Etage tiefer steht,
# laesst sich nur dann erfassen, wenn zwischen ihm und einem selbst ein
# Loch im Boden ist - man muss ihn ja sehen koennen. Die Rakete wechselt
# dann im Flug sauber die Ebene. Ohne Erfassung fliegt sie schlicht
# darueber hinweg, wie alles andere auch.
#
# Und: **der Erfasste merkt es.** Erst ein Zeichen, dass da jemand zielt,
# dann ein anderes, wenn die Rakete unterwegs ist. Eine Waffe, die ohne
# Vorwarnung um die Ecke kommt, waere keine Entscheidung mehr.
ERFASSUNG = dict(
    dauer=1.0,            # so lange muss man halten
    weite=900.0,          # weiter geht es nicht
    winkel=14.0,          # so nah muss der Zeiger am Ziel sein, in Grad
    halten=0.45,          # so lange haelt die Erfassung ohne Sicht
    ring_gross=34.0,      # Durchmesser des Kreises am Anfang
    ring_klein=13.0,      # und am Ende
    farbe=(236, 178, 62),
    farbe_fest=(96, 232, 150),
    warnung=(236, 96, 62),        # Rand beim Erfassten
    warnung_scharf=(255, 64, 40),  # und wenn die Rakete fliegt
    # Fliegt eine erfasste Rakete auf einen (seit 0.34.193, gewuenscht):
    # der Rand pulst staerker und schneller, je naeher die naechste ist,
    # und beruhigt sich, wenn sie sich entfernt. Zwischen `warn_weit` und
    # `warn_nah` (px) geht es von der einen Stufe zur anderen.
    warn_nah=90.0,
    warn_weit=1000.0,
    warn_takt_weit=0.9,           # Pulse je Sekunde, weit weg
    warn_takt_nah=7.0,            # ... und kurz vor dem Einschlag
    warn_takt_mehr=0.8,           # jede weitere Rakete legt so viel drauf
    warn_staerke_weit=0.28,
    warn_staerke_nah=0.95,
    warn_staerke_mehr=0.08,       # ... und so viel an Staerke
    warn_folgen=7.0,              # wie schnell die Anzeige der Naehe folgt (je s)
    # Ist keine Rakete mehr unterwegs (vorbei, Ziel verloren, eingeschlagen),
    # klingt die Warnung ab statt auszugehen (seit 0.34.194, gewuenscht:
    # "nicht sofort weg, sondern erstmal weniger werden"): in `warn_abklang`
    # Sekunden auf null, der Puls wird dabei mit `warn_abklang_takt` (je s)
    # ruhiger.
    warn_abklang=3.0,
    warn_abklang_takt=0.6,
    warn_breite=(42.0, 84.0),     # Breite des Rands (px), weit und nah
    warn_deckung=(70.0, 170.0),   # Deckkraft des innersten Rahmens, weit und nah
)

# Rauchfahne hinter Raketen (seit 0.34.193, gewuenscht "wie in War Thunder"):
# eine dichte, lange stehende Spur, die breiter wird, verblasst und
# langsam verweht. Gastgeber und Gast bauen sie selbst aus den Raketen,
# die sie sehen (rauchspur.py) - es geht nichts dafuer uebers Netz.
RAUCHSPUR = dict(
    abstand=5.0,              # alle so viele px ein Rauchpunkt
    dauer=3.2,                # so lange steht ein Punkt (s)
    r_start=2.0,              # Radius frisch hinter der Duese
    r_ende=15.0,              # ... und am Ende
    quellen=7.0,              # so weit quillt ein Punkt seitlich auf (px je Wurzel-Sekunde)
    deckung=180,              # Alpha frisch
    farbe_frisch=(236, 232, 222),
    farbe_alt=(150, 148, 142),
    glut=(255, 200, 120),     # der Schein direkt an der Duese
    aufstieg=6.0,             # px/s, so treibt der Rauch nach oben
    wind=(5.0, -2.0),         # px/s Drift
    hoechstens=420,           # Punkte je Spur
)

RAUCH = dict(
    radius=78.0,              # so weit reicht die Wand in Weltpixeln
    dauer=14.0,               # so lange steht sie
    aufbau=0.9,               # Sekunden, bis sie dicht ist
    abbau=2.4,                # Sekunden, in denen sie sich wieder aufloest
    korn=3,                   # Kantenlaenge eines Bildpunkts der Wolke
    gitter=17.0,              # Maschenweite des Zufallsgitters in Pixeln
    lagen=2,                  # so viele Gitter uebereinander (grob bis fein)
    kern=0.70,                # bis hierhin deckt sie voll und verbirgt
    schwelle=0.30,            # ab dieser Dichte steht ueberhaupt Rauch
    licht=(-1.0, -1.0),       # woher das Licht kommt, wie im ganzen Spiel
    licht_weite=5.0,          # ueber so viele Pixel wird das Gefaelle gemessen
    # Helligkeit aus zwei Anteilen: wo die Wolke dick ist, streut sie
    # mehr Licht und ist heller - das gibt ihr den Koerper. Das Gefaelle
    # zum Licht hin kommt nur als leichte Kante dazu. Umgekehrt sah es
    # aus wie Gestein: harte Adern mit viel Kontrast.
    grund=0.20,               # Helligkeit am duennsten Rand
    dicke_hell=0.70,          # wie viel Helligkeit die Dicke dazugibt
    licht_staerke=1.1,        # wie stark das Gefaelle die Tonstufe verschiebt
    # Gedeckte Grautoene mit einem Stich ins Warme: reines Weiss steht in
    # einer Karte aus Rost und Braun wie ein Loch im Bild.
    toene=((206, 202, 195), (186, 182, 175), (166, 162, 156),
           (146, 143, 137), (126, 123, 118), (106, 104, 100),
           (88, 86, 83)),
    # Drei Stufen statt einer: eine einzige Kante zwischen deckend und
    # durchsichtig sieht man als gezeichneten Kreis, und das ist genau
    # das, was hier nicht sein soll.
    schichten=((0.70, 255), (0.86, 205), (1.30, 150)),
    # Rauch einer anderen Ebene muss anders aussehen, sonst weiss man im
    # Gefecht nicht, ob die Wand vor einem liegt oder eine Etage hoeher.
    fremde_ebene=0.55,        # so viel Deckkraft behaelt er dort
    puffer=24,                # so viele fertige Wolkenbilder werden gehalten
)

# Kurze Aufschrift ueber aufgesammelter Beute. Ohne sie verschwindet eine
# Munitionskiste im Vorbeilaufen einfach, und man weiss nicht, ob sie
# ueberhaupt gewirkt hat.
BEUTE_TEXTE = {
    "medkit":   ("+ MEDKIT", C_TEAL),
    "munition": ("+ MUNITION", C_AMBER),
}

BEUTE_ZEIGEN = dict(
    dauer=0.95,               # so lange steht die Aufschrift
    steigt=22.0,              # so weit steigt sie in dieser Zeit
    funken=14,                # Partikel beim Aufheben
)

MEDKIT = dict(
    name="MEDKIT",
    heilt=45.0,
    je_welle=2,           # so viele werden pro Welle abgeworfen
    hoechstens=3,         # so viele kann man tragen
    dauer=0.8,            # Sekunden, die das Anlegen braucht
    # Waehrend des Anlegens hat man das Medkit in der Hand und nicht die
    # Waffe - also geht man langsamer und schiesst nicht. Das ist der
    # Preis dafuer, dass es mitten im Gefecht geht.
    tempo=0.55,
)

# ══════════════════════════════════════════════════ INHALTE: Gegner

# Alle Gegnertempi seit 0.27 mit 0,85 malgenommen - im selben Verhaeltnis,
# in dem der Spieler langsamer wurde. So bleibt, was vorher galt: der
# Laeufer holt einen gehenden Spieler nicht ein, der Renner schon.
GEGNER = {
    "laeufer": dict(
        name="LÄUFER",
        leben=44.0,
        radius=9.0,
        tempo=63.0,
        beschleunigung=560.0,
        schaden=9.0,
        schlagtakt=0.85,
        reichweite=17.0,      # Nahkampf
        sicht=300.0,
        bild="gegner_laeufer",
        punkte=10,
    ),
    "brecher": dict(
        name="BRECHER",
        leben=95.0,
        # 0.34.1: 17 -> 15. Das Bild bleibt gross (44 px), aber der Koerper
        # muss unter einer halben Kachel bleiben: mit 17 (34 px breit) passte
        # der Brecher durch keine einzige Tuer und keinen Aufzug (32 px) und
        # kam auf STAUBTAL nie auf ein Plateau.
        radius=15.0,
        tempo=44.0,
        beschleunigung=380.0,
        schaden=22.0,
        schlagtakt=1.3,
        reichweite=22.0,
        sicht=340.0,
        bild="gegner_brecher",
        punkte=30,
    ),
    # ── Die drei neuen. Jeder stellt eine andere Frage.
    #
    # Laeufer und Brecher fragen dieselbe: "kannst du treffen, bevor er
    # da ist?" Zwei Gegner, eine Frage - darum wurde eine Welle ab der
    # dritten Minute langweilig. Die folgenden fragen etwas anderes, und
    # darum aendert sich das Spiel, wenn sie dazukommen.
    "renner": dict(
        name="RENNER",
        leben=26.0,              # ein Schrotschuss, ein Treffer mit dem Gewehr
        radius=8.0,
        tempo=118.0 * 1.3,       # schneller als ein laufender Spieler (seit 0.34.135 mit ihm 1,3 mal so schnell)
        beschleunigung=900.0,
        schaden=7.0,
        schlagtakt=0.55,
        reichweite=16.0,
        sicht=420.0,
        bild="gegner_renner",
        punkte=15,
        # Frage: "kannst du dich noch umdrehen?" Stehenbleiben ist bei
        # ihm keine Stellung mehr, sondern ein Fehler.
    ),
    "speier": dict(
        name="SPEIER",
        leben=58.0,
        radius=10.0,
        tempo=34.0,              # langsam: er will gar nicht heran
        beschleunigung=300.0,
        schaden=14.0,            # Schaden des Spucks
        schlagtakt=2.4,
        reichweite=17.0,
        sicht=360.0,
        bild="gegner_speier",
        punkte=25,
        # Frage: "kommst du an ihn heran?" Er haelt Abstand und spuckt.
        # Wer in Deckung wartet, wartet vergeblich - er muss geholt werden.
        fern=dict(reichweite=230.0, halten=150.0, takt=2.4, tempo=250.0,
                  streuung=5.0, bild="speichel"),
    ),
    "blaeher": dict(
        name="BLÄHER",
        leben=90.0,
        radius=13.0,
        tempo=39.0,
        beschleunigung=300.0,
        schaden=0.0,             # Er schlaegt nicht. Er kommt nur naeher.
        schlagtakt=1.0,
        reichweite=20.0,
        sicht=340.0,
        bild="gegner_blaeher",
        punkte=25,
        # Frage: "wo steht ihr gerade?" Er platzt, wenn er stirbt - also
        # auch dann, wenn man ihn rechtzeitig erledigt, nur eben weiter
        # weg. Zusammenstehen wird dadurch teuer.
        platzt=dict(radius=76.0, schaden=46.0, zuendet=True),
    ),
}

# ══════════════════════════════════════════════════ INHALTE: Bosse
#
# Ein Boss ist ein Gegner mit drei Unterschieden: er hat sehr viel mehr
# Leben, er hat **eine** Faehigkeit, die man verstehen muss, und er steht
# oben im Bild mit Namen und Balken.
#
# Drei Stueck, und jeder zwingt zu etwas anderem:
#
#   KOLOSS        zwingt weg von ihm      (Nahkampf wird toedlich)
#   MUTTER        zwingt zu ihm hin       (Warten macht es schlimmer)
#   BRANDSTIFTER  zwingt in Bewegung      (Stehenbleiben wird toedlich)
#
# Mehr als einer davon zugleich waere Krach statt Druck - darum kommt
# je Bosswelle genau einer, reihum.
BOSSE = {
    "koloss": dict(
        name="KOLOSS",
        leben=1400.0,
        radius=22.0,
        tempo=38.0,               # langsamer als jeder Spieler. Mit Absicht.
        beschleunigung=260.0,
        schaden=40.0,
        schlagtakt=1.8,
        reichweite=30.0,
        sicht=600.0,
        bild="boss_koloss",
        punkte=400,
        # Der Stampfer: im Umkreis trifft es jeden, auch hinter Deckung.
        # Darum ist Weglaufen die Antwort und nicht eine Ecke.
        faehigkeit=dict(art="stampfer", takt=4.5, vorlauf=0.9,
                        radius=104.0, schaden=34.0, ruckeln=2.6),
        # Er faellt nicht um, wenn man ihn trifft - sonst schoebe ihn ein
        # Sturmgewehr durch die halbe Karte.
        unverschiebbar=True,
    ),
    "mutter": dict(
        name="MUTTER",
        leben=900.0,
        radius=18.0,
        tempo=50.0,
        beschleunigung=340.0,
        schaden=18.0,
        schlagtakt=1.2,
        reichweite=24.0,
        sicht=520.0,
        bild="boss_mutter",
        punkte=400,
        # Sie ruft nach. Wer sie stehenlaesst und die Brut abarbeitet,
        # arbeitet gegen einen Hahn, den er nicht zudreht.
        faehigkeit=dict(art="brut", takt=5.0, vorlauf=0.6,
                        anzahl=3, was="renner", hoechstens=14, streuung=40.0),
        unverschiebbar=False,
    ),
    "brandstifter": dict(
        name="BRANDSTIFTER",
        leben=1050.0,
        radius=17.0,
        tempo=54.0,
        beschleunigung=380.0,
        schaden=16.0,
        schlagtakt=1.4,
        reichweite=22.0,
        sicht=560.0,
        bild="boss_brandstifter",
        punkte=400,
        # Er wirft Feuer dorthin, wo jemand steht. Das nimmt Stellungen
        # weg, statt Leben - und genau deshalb wirkt es.
        faehigkeit=dict(art="brand", takt=3.6, vorlauf=0.7,
                        radius=58.0, wurfweite=300.0, vorhalt=0.55),
        unverschiebbar=False,
    ),
}

# ── Zwischensequenzen (seit 0.34.225, sequenz.py) ──────────────────
SEQUENZ = dict(
    balken=38,                # schwarze Balken oben und unten (Pixel)
    titel_y=262,              # Mitte des Titels: unteres Drittel (seit 0.34.228)
    # Ein Treffer blitzt in den Szenen nur kurz und nicht dauernd (s).
    blitz_lang=0.07,
    blitz_pause=0.45, blitz_gross=20.0,
    blende=0.35,              # Schwarzblende beim Ueberspringen (s)
    # So lange wartet der Gastgeber vor einer Runde hoechstens auf den
    # Vorspann der anderen; haben alle uebersprungen, geht es sofort los. Laenger
    # als die laengste Szene (17 s), sonst fehlt ihr das Ende (bis 0.34.228).
    auftakt_hoechstens=18.5,
    # Und so viel laenger steht die Siegtafel, wenn vorher eine Szene laeuft.
    ende_hoechstens=20.0,
    # Zwischen dem letzten Schuss und der Schlussszene steht so lange das
    # grosse Wort (SIEG, NIEDERLAGE ...).
    schluss_wort=1.7,
    # Das Podest kommt in Team- und Koop-Runden erst ab dieser Rundenlaenge (s).
    podest_ab=150.0,
    # Im Hauptmenue: so lange ruehrt niemand etwas an, dann laufen Postkarten.
    leerlauf=75.0,
    # Funkbild im Gefecht (Boss, Atomschlag ...): Groesse, Oberkante, Breite
    # des Bildfelds, Dauer, Einfahren (s) und wie schnell sich der Text schreibt.
    fenster=dict(breite=190, hoehe=60, oben=88, bild=54, dauer=5.2, rein=0.28, zeichen_je_s=38.0),
    # Wo Szenen ohne eigene Karte im KINO spielen (reihum je Kennung).
    karten=("staubtal_offen", "flusstal", "kanalstadt", "heerstrasse", "stellung"),
    # Wer in den Szenen als Kamerad auftritt (reihum, je Seite versetzt).
    trupp=("gefreiter", "sanitaeter", "pionier", "funker", "grenadier", "nomad", "viper", "wolf",
           "rekrut", "mg_schuetze", "ronin", "jackal"),
    wetter=dict(
        schnee=dict(zahl=150, zug=(-26.0, 46.0), schlinger=18.0, farbe=(236, 242, 248)),
        sturm=dict(zahl=170, zug=(-420.0, 60.0), lang=0.035, farbe=(214, 176, 122), dunst=(168, 122, 74, 84)),
        regen=dict(zahl=170, zug=(-70.0, 460.0), lang=0.024, farbe=(140, 160, 178), dunst=(24, 32, 44, 34)),
        asche=dict(zahl=90, zug=(-14.0, 24.0), schlinger=24.0, farbe=(176, 168, 160)),
        glut=dict(zahl=70, zug=(26.0, -64.0), schlinger=30.0, farbe=(255, 156, 62)),
        staub=dict(zahl=60, zug=(-60.0, 8.0), schlinger=10.0, farbe=(206, 176, 132)),
    ),
)

# ── Das Lagerfeuer in den Szenen (seit 0.34.260, lagerfeuer.py) ───────────────────
LAGERFEUER = dict(
    gross=0.74,               # Groesse von Steinring, Holz, Flammen und Funken (1: so breit wie zwei Figuren)
    nacht=(82, 92, 132),      # so dunkel ist es ringsum (Bild mal Farbe)
    licht=(214, 142, 62),     # was am Feuer dazukommt: warm, nicht weiss
    weit=205.0,               # so weit reicht es (Weltpixel)
    schatten=105.0, schatten_tief=0.8,       # Schatten der Leute: Laenge, wie dunkel am Fuss
    hof=46.0, hof_farbe=(120, 52, 14),       # Schein direkt um die Flammen
    ballen=44, steigt=1.25, hoehe=46.0,      # Flammen: Zahl, Umlaeufe je s, Hoehe
    hitze=46, takt=20,        # Hitze je Ballen, neue Flammenbilder je s
    # Ab dieser Hitze (0 bis 255) diese Farbe, von aussen nach innen.
    stufen=((26, (138, 34, 18)), (46, (208, 68, 22)), (76, (246, 124, 32)), (118, (255, 186, 66)),
            (172, (255, 236, 150))),
    funken=22,
)


# Die Reihenfolge, in der die Bosse kommen. Reihum, damit man den
# naechsten kennt und sich darauf einrichten kann - eine Ueberraschung
# ist beim ersten Mal gut und beim fuenften Mal nur noch Zufall.
BOSS_FOLGE = ("koloss", "mutter", "brandstifter")


def gegner_daten(art: str) -> dict:
    """Die Werte eines Gegners, egal ob normaler oder Boss.

    Es gibt zwei Tabellen, weil ein Boss etwas anderes ist als ein
    Laeufer und das auch beim Lesen so aussehen soll. Fuer alles, was
    danach kommt - Klasse, Netz, Anzeige -, ist es aber ein Gegner wie
    jeder andere, und darum fragt dort niemand, aus welcher Tabelle er
    stammt.
    """
    if art in GEGNER:
        return GEGNER[art]
    if art in BOSSE:
        return BOSSE[art]
    if art in UEBUNG:
        return UEBUNG[art]
    return GEGNER["laeufer"]


def ist_boss(art: str) -> bool:
    return art in BOSSE

# Was nur im Schiessstand der Lobby steht. Eine eigene Tabelle und nicht
# GEGNER, damit sie nie in eine Welle geraet und keine Pruefung, die ueber
# "alle Gegner" geht, eine Puppe mitzaehlt, die sich nicht bewegt.
# Seit 0.34.43: alle Gegner und Bosse laufen mit BEWEGUNG["lauf"] (siehe dort).
for _g in list(GEGNER.values()) + list(BOSSE.values()):
    _g["tempo"] = _g["tempo"] * BEWEGUNG["lauf"]

UEBUNG = {
    "puppe": dict(
        name="PUPPE",
        leben=500.0,
        radius=11.0,
        tempo=0.0,
        beschleunigung=0.0,
        schaden=0.0,
        schlagtakt=99.0,
        reichweite=0.0,
        sicht=0.0,
        bild="puppe",
        punkte=0,
        unverschiebbar=True,
    ),
}


# Wellen: (Anzahl, Typ) je Welle, danach wird hochskaliert
WELLEN = [
    [(4, "laeufer")],
    [(6, "laeufer")],
    [(7, "laeufer"), (1, "brecher")],
    [(9, "laeufer"), (2, "brecher")],
]
WELLE_PAUSE = 4.0             # Sekunden zwischen zwei Wellen
WELLE_WACHSTUM = 0.22         # plus 22 Prozent Gegner je Welle nach der Liste


# ══════════════════════════════════════════════════════════════════
# Eigene Musik (seit 0.34.230, musiklagen.py, musikspieler.py, musikstudio.py)
# ══════════════════════════════════════════════════════════════════
#
# Gewuenscht: eigene Stuecke je Situation hineinlegen und im MUSIK-STUDIO
# hoeren, wie sie im Spiel wirken. Jede Situation ("Lage") hat einen Rang:
# von allen, die gerade gelten und Musik haben, spielt die mit dem hoechsten.
# Hat eine keine Stuecke, spielt einfach die naechste darunter - so reicht
# es, nur fuer ein paar Lagen Musik zu haben.
#
# Felder: kennung, titel, gruppe, wann (fuer das Studio), rang, und die
# Vorgaben zum Ueberblenden (im Studio je Lage einstellbar):
#   ein / aus   so lange blendet sie ein und aus (s)
#   halten      so lange gilt sie noch, nachdem ihr Anlass vorbei ist (s) -
#               damit ein einzelner Schuss nicht die Musik hin- und herwirft
#   beginn      "vorn": jedes Mal von vorn; "weiter": wo sie zuletzt war
#   vorschau    Szenen (sequenz*.py), die das Studio als Clip zeigt
MUSIK_GRUPPEN = (
    ("menue", "MENÜ"),
    ("runde", "LOBBY & START"),
    ("gefecht", "IM GEFECHT"),
    ("ereignis", "EREIGNISSE"),
    ("ende", "RUNDENENDE"),
)


def _lage(kennung, titel, gruppe, wann, rang, ein=2.0, aus=2.5, halten=0.0, beginn="vorn", vorschau=()):
    return dict(kennung=kennung, titel=titel, gruppe=gruppe, wann=wann, rang=rang,
                ein=ein, aus=aus, halten=halten, beginn=beginn, vorschau=tuple(vorschau))


MUSIK_LAGEN = (
    # ── Menue ──
    _lage("hauptmenue", "HAUPTMENÜ", "menue", "Im Hauptmenü des Spiels.", 5,
          beginn="weiter", vorschau=("pk_sterne", "pk_warten")),
    _lage("einstellungen", "EINSTELLUNGEN", "menue", "Einstellungen, Ausrüstung und Konto, aus dem Hauptmenü.", 10,
          ein=1.5, aus=1.5, beginn="weiter", vorschau=("pk_warten",)),
    _lage("shop", "SHOP", "menue", "Im Demo-Shop.", 11, ein=1.5, aus=1.5, beginn="weiter",
          vorschau=("pk_haendler",)),
    _lage("kino", "KINO", "menue", "Auf der KINO-Seite, wo man die Zwischensequenzen ansieht.", 12,
          vorschau=("pk_konzert",)),
    _lage("leerlauf", "POSTKARTEN", "menue", "Postkarten aus dem Lager - laufen, wenn im Hauptmenü 75 s nichts passiert.", 13,
          ein=3.0, aus=2.0, vorschau=("pk_angeln", "pk_schafe", "pk_fussball")),
    _lage("vorspann", "VORSPANN", "menue", "Der Vorspann beim allerersten Start.", 14, ein=1.0,
          vorschau=("vorspann",)),
    # ── Lobby und Start ──
    _lage("lobby", "LOBBY", "runde", "In der Lobby, bevor die Runde beginnt (Leute warten, Regeln werden gewählt).", 15,
          beginn="weiter", vorschau=("o_lager", "pk_warten")),
    _lage("auftakt", "RUNDENSTART", "runde", "Die Szene direkt vor der Runde (Flug über die Karte, Spielart).", 60,
          ein=1.0, aus=2.0, vorschau=("k_flusstal", "m_team", "k_staubtal")),
    _lage("pause", "PAUSENMENÜ", "runde", "Esc im Gefecht: das Pausenmenü liegt über dem Spiel.", 99,
          ein=0.8, aus=0.8, beginn="weiter", vorschau=("pk_warten",)),
    # ── Im Gefecht: die Grundstimmung, je nachdem wie viel los ist ──
    _lage("erkunden", "ERKUNDEN", "gefecht", "Im Gefecht, aber gerade ist nichts los: laufen, suchen, warten.", 20,
          ein=3.0, aus=3.0, beginn="weiter", vorschau=("k_offen", "o_lager")),
    _lage("spannung", "SPANNUNG", "gefecht", "Feinde sind in der Nähe, aber noch wird kaum geschossen.", 25,
          ein=2.0, aus=3.0, halten=6.0, beginn="weiter", vorschau=("pk_nachtwache", "m_versus")),
    _lage("fahrzeug", "IM FAHRZEUG", "gefecht", "Du sitzt in einem Wagen, Panzer oder Mech (am Boden).", 30,
          ein=2.0, aus=2.0, halten=3.0, beginn="weiter", vorschau=("e_kolonne", "o_furt")),
    _lage("luft", "IN DER LUFT", "gefecht", "Du fliegst: Kampfheli oder Tragschrauber.", 35,
          ein=2.0, aus=2.0, halten=3.0, beginn="weiter", vorschau=("e_heli",)),
    _lage("kampf", "KAMPF", "gefecht", "Es wird geschossen: du schießt oder wirst getroffen.", 40,
          ein=1.0, aus=3.0, halten=10.0, beginn="weiter", vorschau=("m_team", "m_pvpve")),
    _lage("heftig", "HEFTIGER KAMPF", "gefecht", "Sehr viel los: viele Feinde ganz nah, Dauerfeuer, viel Schaden.", 45,
          ein=0.8, aus=3.0, halten=8.0, beginn="weiter", vorschau=("m_schlacht", "e_artillerie")),
    # ── Ereignisse ──
    _lage("kolonne", "ÜBERFALL", "ereignis", "Spielart ÜBERFALL: die Kolonne rollt (ersetzt ERKUNDEN, solange sie fährt).", 22,
          ein=2.0, aus=3.0, vorschau=("m_ueberfall",)),
    _lage("schlussphase", "SCHLUSSPHASE", "ereignis", "Die letzten 30 Sekunden einer Runde auf Zeit.", 64,
          ein=1.5, aus=2.0, vorschau=("m_huegel",)),
    _lage("mech", "MECH GELANDET", "ereignis", "Ein Mech ist gelandet - wer zuerst drinsitzt, hat ihn.", 66,
          ein=0.8, aus=2.5, vorschau=("e_mech", "m_mechkoenig")),
    _lage("letzte_welle", "LETZTE WELLE", "ereignis", "Die letzte Welle der Runde ist angekündigt.", 68,
          ein=1.0, aus=3.0, vorschau=("e_welle",)),
    _lage("durchbruch", "DURCHBRUCH", "ereignis", "STELLUNG: Feinde sind ins Lager eingedrungen.", 70,
          ein=0.6, aus=3.0, vorschau=("m_stellung",)),
    _lage("evakuierung", "EVAKUIERUNG", "ereignis", "Der Tragschrauber ist gerufen oder steht bereit - alle zur Landezone.", 72,
          ein=1.0, aus=3.0, vorschau=("m_evakuierung",)),
    _lage("boss", "BOSS", "ereignis", "Ein Boss ist im Spiel (Koloss, Mutter, Brandstifter).", 75,
          ein=1.0, aus=3.0, halten=4.0, vorschau=("e_koloss", "e_mutter", "e_brandstifter")),
    _lage("letzter", "LETZTER, DER STEHT", "ereignis", "Alle aus deinem Team liegen oder sind weg - nur du stehst noch.", 80,
          ein=1.5, aus=3.0, halten=3.0, vorschau=("e_letzter",)),
    _lage("atomschlag", "ATOMSCHLAG", "ereignis", "Ein Atomschlag ist angekündigt: 12 s bis zum Blitz.", 85,
          ein=0.5, aus=2.0, halten=2.0, vorschau=("e_atom",)),
    _lage("am_boden", "AM BODEN", "ereignis", "Du liegst am Boden und wartest, dass dir jemand aufhilft.", 88,
          ein=1.0, aus=1.5, vorschau=("e_letzter",)),
    _lage("tot", "AUSGESCHIEDEN", "ereignis", "Du bist raus und wartest auf den Wiedereinstieg oder schaust zu.", 90,
          ein=1.5, aus=2.0, vorschau=("n_horde",)),
    # ── Rundenende ──
    _lage("sieg", "SIEG", "ende", "Die Runde ist aus, und du (oder dein Team) hast gewonnen.", 95,
          ein=0.5, aus=3.0, vorschau=("s_salut", "s_parade", "s_tanz")),
    _lage("niederlage", "NIEDERLAGE", "ende", "Die Runde ist aus, und du (oder dein Team) hast verloren.", 95,
          ein=0.5, aus=3.0, vorschau=("n_rueckzug", "n_panne", "n_regen")),
    _lage("unentschieden", "UNENTSCHIEDEN", "ende", "Die Runde ist aus, und kein Team liegt vorn.", 95,
          ein=0.5, aus=3.0, vorschau=("u_muenze", "u_feuer")),
    _lage("rundenende", "RUNDE VORBEI", "ende", "Jeder gegen jeden: die Runde ist aus, gewonnen hat ein anderer.", 95,
          ein=0.5, aus=3.0, vorschau=("p_marsch",)),
    _lage("podest", "SIEGERPODEST", "ende", "Die besten drei auf dem Podest (nach längeren Runden).", 96,
          ein=0.8, aus=3.0, vorschau=("p_marsch", "p_kapseln", "p_panzer")),
)

MUSIK_EIGEN = dict(
    ordner="eigene_musik",       # im Datenordner (pfade.py): uebersteht Aktualisieren und Pruefen
    repo_ordner="assets/musik",  # spaeter, wenn sie ins Repo darf: dieselben Unterordner
    einstellungen="musik.json",  # im eigenen Ordner: Regler je Lage und je Stueck
    # Was das Spiel ohne Umweg abspielt; der Rest geht nur mit ffmpeg (das
    # beim Abspielen in den Speicher dekodiert, die Datei bleibt, wie sie ist).
    direkt=(".mp3", ".ogg", ".oga", ".wav", ".flac", ".opus", ".aif", ".aiff"),
    mit_ffmpeg=(".m4a", ".aac", ".wma", ".webm", ".mka", ".mp4", ".ac3", ".amr", ".3gp"),
    ffmpeg_suche_alle=30.0,      # so lange gilt, ob ffmpeg da ist (s; gesucht wird im ganzen PATH)
    kanaele=4,                   # so viele Stuecke koennen zugleich klingen (Ueberblenden)
    takt=0.02,                   # so oft regelt der Faden die Lautstaerke (s)
    speicher_mb=700,             # so viel duerfen fertig geladene Stuecke belegen
    # Grundstimmung aus Gefecht.musik_staerke (0 ruhig .. 1 heftig).
    spannung_ab=0.2, kampf_ab=0.45, heftig_ab=0.8,
    schluss_s=30.0,              # SCHLUSSPHASE: so viele Sekunden vor Rundenende
    # So lange gilt ein Ereignis, nachdem seine Ansage kam (s); None: bis zum Rundenende.
    ereignis_dauer=dict(letzte_welle=None, kolonne=None, durchbruch=25.0, evakuierung=40.0, mech=15.0),
    funk_leiser=0.6,             # Musik bei Funkbild und Ansage auf diesen Anteil (1: gar nicht)
    funk_blende=0.4,             # so schnell geht sie dafuer runter und wieder hoch (s)
    fueller_blende=2.0,          # so schnell weicht die eingebaute Musik der eigenen (s)
    filter_taps=4097,            # Laenge der Klangfilter (mehr: genauer im Bass, langsamer)
    vorgabe_stueck=dict(laut=0.0, bass=0.0, hoehen=0.0, dumpf=0, breite=100, beginn=0.0, ende=0.0),
    vorgabe_lage=dict(laut=100, wechsel="blenden", wiedergabe="schleife", reihe="nacheinander", takt=0),
)

MUSIK_STUDIO = dict(
    hin_her_s=8.0,               # WECHSEL TESTEN: so lange jede Seite (s)
)

# Fertige Ablaeufe fuers Studio: (Lagen, die gelten, mit "+" verbunden; Sekunden).
# Zuerst die Lage, nach der der Clip ausgesucht wird.
MUSIK_ABLAEUFE = (
    ("GANZE RUNDE - SIEG", (("lobby", 8), ("auftakt", 7), ("erkunden", 10), ("spannung+erkunden", 7),
                            ("kampf+erkunden", 10), ("erkunden", 7), ("heftig+kampf+erkunden", 8),
                            ("boss+heftig+erkunden", 12), ("letzter+kampf+erkunden", 8), ("sieg", 12),
                            ("podest", 10))),
    ("GANZE RUNDE - NIEDERLAGE", (("lobby", 6), ("auftakt", 7), ("erkunden", 8), ("kampf+erkunden", 8),
                                  ("atomschlag+kampf+erkunden", 10), ("am_boden+erkunden", 7),
                                  ("tot+erkunden", 7), ("niederlage", 12))),
    ("HIN UND HER (KURZE GEFECHTE)", (("erkunden", 7), ("kampf+erkunden", 3), ("erkunden", 4),
                                      ("kampf+erkunden", 3), ("erkunden", 14))),
    ("UNTERWEGS", (("erkunden", 6), ("fahrzeug+erkunden", 10), ("kampf+fahrzeug+erkunden", 7),
                   ("luft+erkunden", 10), ("erkunden", 6))),
    ("MENÜ-RUNDGANG", (("vorspann", 10), ("hauptmenue", 10), ("einstellungen", 6), ("shop", 6),
                       ("hauptmenue", 6), ("leerlauf", 12))),
)

# ══════════════════════════════════════════════════════════════════
# Version
# ══════════════════════════════════════════════════════════════════
#
# Die eine Quelle der Wahrheit sind VERSION und PHASE in
# `rustfront_menu.py`, so wie es im README steht. Hier wird die Zeile
# ausgelesen statt das Modul zu importieren: ein Import wuerde das ganze
# Hauptmenue starten, und das Spiel soll auch ohne Menue laufen.
#
# Faellt das Auslesen aus, steht hier eine Notnummer. Die ist absichtlich
# als solche erkennbar, damit niemand eine falsche Version fuer echt haelt.

def _version_lesen() -> tuple[str, str]:
    import re
    from pathlib import Path
    quelle = Path(__file__).resolve().parent.parent / "rustfront_menu.py"
    werte = {}
    try:
        text = quelle.read_text(encoding="utf-8")
        for schluessel in ("VERSION", "PHASE"):
            treffer = re.search(r'^%s\s*=\s*"([^"]+)"' % schluessel, text, re.M)
            if treffer:
                werte[schluessel] = treffer.group(1)
    except OSError:
        pass
    return werte.get("VERSION", "0.0.0"), werte.get("PHASE", "UNBEKANNT")


VERSION, PHASE = _version_lesen()
