"""
DUSTFRONT - Einstieg
====================

    python -m dustfront                Spiel starten
    python -m dustfront --lobby        in die eigene Lobby (Mehrspieler)
    python -m dustfront --testmodus    der Testmodus (testmodus.py), auch
                                       mit --karte NAME und --match SPIELART
                                       (seit 0.34.212: ein endloses Match)
    python -m dustfront --host ...     LAN-Runde aufmachen, siehe README
                                       (startet in der Lobby; --sofort
                                       ueberspringt sie)
    python -m dustfront --join WOHIN   einer LAN-Runde beitreten
    python -m dustfront --vorlagen     jedes Bild als Vorlage herausschreiben
    python -m dustfront --assets       zeigen, was aus Dateien kommt
    python -m dustfront --konto ...    Konten anlegen und ansehen
    python -m dustfront --karten       zeigen, welche Karten es gibt
    python -m dustfront --kino [NAME]  alle Zwischensequenzen ansehen, oder
                                       gleich eine (seit 0.34.225)
    python -m dustfront --kosmetik     Vorschaubilder fuer Kisten und Skins
    python -m dustfront --kontoseite   KONTO.html neu erzeugen
    python -m dustfront --musikstudio  eigene Musik je Situation hineinlegen
                                       und hoeren (seit 0.34.230)

Bilder werden, falls vorhanden, aus dem Ordner `assets` neben dem Paket
geladen, Klaenge aus `assets/sfx`. Fehlt etwas, zeichnet und rechnet sich das
Spiel seine Platzhalter selbst.
"""

from __future__ import annotations

from pathlib import Path

from . import config as K
from .core import App
from .pfade import spielordner
from .play import Spiel


def asset_ordner() -> Path | None:
    p = spielordner() / K.ASSETS["ordner"]
    return p if p.is_dir() else None


def starten(headless: bool = False, beenden: bool = True,
            auftrag: dict | None = None) -> int:
    """Startet das Spiel.

    beenden=False laesst pygame stehen, wenn das Spiel endet - so ruft das
    Hauptmenue uns auf und macht danach weiter.

    auftrag ist das, was das Menue ausgewaehlt hat (Region, Schwierigkeit,
    Rufzeichen). Das Spiel legt es ab, ohne es heute schon auszuwerten:
    daran haengen spaeter die Sektoren, siehe docs/KARTE.md, M5 und M7.
    """
    app = App("DUSTFRONT", asset_ordner(), headless=headless)
    app.auftrag = dict(auftrag) if auftrag else {}
    # Vom Hauptmenue aus: "Spiel beenden" fuehrt dorthin zurueck, nicht
    # auf den Desktop. Das Gefecht schreibt es so an.
    app.hauptmenue = not beenden
    if app.auftrag.get("action") == "mehrspieler":
        from . import sitzung
        if sitzung.eigene_lobby(app) is None:
            print("Keine Lobby moeglich: die Ports ab %d sind alle belegt."
                  % K.NETZ["port"])
            return 1
    elif app.auftrag.get("action") == "mehrspieler_beitreten":
        from . import sitzung
        lobby = sitzung.eigene_lobby(app)
        if lobby is None:
            print("Keine Lobby moeglich: die Ports ab %d sind alle belegt."
                  % K.NETZ["port"])
            return 1
        # Die eigene Lobby, nicht app.oben (seit 0.34.156): beim ersten
        # Online-Spiel liegt dort das Ladebild fuer cloudflared, und die
        # Suche stuerzte damit ab. Das Ladebild gehoert ueber die Suche -
        # es raeumt sich nur selbst weg, wenn es oben liegt.
        from .ladebild import Ladebild, zeigen_wenn_noetig
        if isinstance(app.oben, Ladebild):
            app.werfen()
        app.schieben(sitzung.LobbySuche(app, lobby))
        zeigen_wenn_noetig(app)
    elif app.auftrag.get("action") == "testmodus":
        from . import testmodus
        if not testmodus.verfuegbar():
            print("Den Testmodus gibt es nur mit Tastatur (nicht auf iOS).")
            return 1
        match = app.auftrag.get("match") or ""
        karte = app.auftrag.get("karte") or (testmodus.match_karte(match) if match else "staubtal")
        app.schieben(testmodus.Testmodus(app, karte=karte, zustand={"match": match} if match else None))
    elif app.auftrag.get("action") in ("vorspann", "postkarten"):
        # Zwischensequenzen aus dem Hauptmenue (seit 0.34.225): der Vorspann
        # beim ersten Start, Postkarten, wenn dort lange nichts passiert.
        from . import sequenz
        from .kinoseite import eigene_lage
        if app.auftrag["action"] == "vorspann":
            app.schieben(sequenz.Kino(app, ["vorspann"], eigene_lage(app)))
        else:
            app.schieben(sequenz.Kino(app, sequenz.postkarten(app.opt), eigene_lage(app), taste_beendet=True))
    elif app.auftrag.get("action") in ("einstellungen", "ausruestung", "konto", "shop", "kino"):
        # Seit 0.34.79 oeffnet das Hauptmenue die Menues des Spiels selbst,
        # statt eigene, kleinere zu haben: so gibt es jede Einstellung
        # genau einmal. Ist das Menue zu, ist der Stapel leer, und es geht
        # zurueck ins Hauptmenue.
        from . import menues
        art = app.auftrag["action"]
        if art == "einstellungen":
            app.schieben(menues.Einstellungen(app))
        elif art == "ausruestung":
            app.schieben(menues.Ausruestung(app))
        elif art == "shop":
            from .ladenseite import Shop
            app.schieben(Shop(app))
        elif art == "kino":
            from .kinoseite import KinoSeite
            app.schieben(KinoSeite(app))
        else:
            app.schieben(menues.Anmeldung(app))
    else:
        app.schieben(Spiel(app, karte=app.auftrag.get("karte")))
    app.laufen(beenden=beenden)
    return 0


def lobby(headless: bool = False) -> int:
    """Seit 0.32 der einzige Weg in den Mehrspieler: die eigene Lobby.

    Kein Terminal, keine Fragen. Der Name kommt aus dem Konto oder aus der
    Lobbysuche, beitreten geht im Spiel (Esc -> ANDERER LOBBY BEITRETEN).
    """
    return starten(headless=headless, auftrag={"action": "mehrspieler"})


def aus_menue(auftrag: dict | None = None) -> int:
    """Einstieg fuer das Hauptmenue: spielen und danach zurueckkehren."""
    return starten(headless=False, beenden=False, auftrag=auftrag)


def gefecht(gastgeber: bool, wohin: str = "", name: str = "",
            port: int = 0, headless: bool = False,
            modus: str = K.MODUS_VORGABE, ende_art: str = "zeit",
            ende_wert: float = 0.0, knapp: bool = False,
            schutz: bool | None = None, medkits: int | None = None,
            medkit_spawn: bool | None = None, runden: int | None = None,
            team: int | None = None, online: bool = False,
            passwort: str = "", loadouts: str | None = None,
            karte: str = "", lobby: bool = True) -> int:
    """LAN-Test: als Gastgeber aufmachen oder als Gast verbinden.

    Die Spielart bestimmt allein der Gastgeber. Ein Gast bekommt sie mit
    dem Willkommen zugeschickt - sonst spielen zwei Leute mit verschiedenen
    Regeln auf derselben Karte.
    """
    from . import netz
    from .mehrspieler import Gefecht

    app = App("DUSTFRONT - GEFECHT", asset_ordner(), headless=headless)
    wirt = gast = None
    try:
        if gastgeber:
            wirt = netz.Gastgeber(port or None, online=online)
            regeln = K.MODI.get(modus, K.MODI[K.MODUS_VORGABE])
            if lobby:
                # Seit 0.27 stellt man die Runde im Spiel ein, nicht hier.
                # Was auf der Kommandozeile stand, ist die erste geplante.
                print("Gastgeber laeuft. Es geht in die Lobby: dort stellst")
                print("du die Runden ein (Taste P) und startest sie.")
                print("Vorbelegt: %s - %s" % (regeln["name"], regeln["hinweis"]))
            else:
                print("Gastgeber laeuft: %s - %s"
                      % (regeln["name"], regeln["hinweis"]))
                if regeln["teams"]:
                    print("Teams: %s gegen %s, neue Leute kommen ins "
                          "kleinere." % K.TEAMS["namen"])
                if regeln["zone"]:
                    print("Der Kreis liegt in der Kartenmitte, Ebene %d. Wer dort "
                          "die Mehrheit hat, laedt bis %d."
                          % (K.ZONE["ebene"], int(K.ZONE["bis"])))
                elif regeln["runden"]:
                    print("Ein Leben je Runde, %d Runden werden gespielt, bei "
                          "Gleichstand eine mehr als Matchpoint. Aufhelfen geht "
                          "nur im eigenen Team."
                          % (K.VERSUS["runden"] if runden is None else runden))
                elif not regeln["revive"]:
                    print("Endet nach %s" % ("Zeit" if ende_art == "zeit"
                                             else "Abschuessen"))
                if knapp:
                    print("Munition ist knapp, es gibt Nachschubkisten.")
                print("Einstiegsschutz: %s"
                      % ("%.0f Sekunden" % K.GEFECHT["schutz"]
                         if (K.GEFECHT["schutz_an"] if schutz is None else schutz)
                         else "aus"))
                wieviele = (K.GEFECHT["start_medkits"] if medkits is None
                            else medkits)
                print("Medkits beim Einstieg: %d" % wieviele)
                print("Medkits auf der Karte: %s"
                      % ("alle %.0f Sekunden" % K.GEFECHT["medkit_takt"]
                         if (K.GEFECHT["medkits_spawnen"] if medkit_spawn is None
                             else medkit_spawn) else "keine"))
                if karte:
                    from . import world as W
                    print("Karte: %s" % karte)
                    if W.karte_lesen(karte)[0] is None:
                        print("  gibt es nicht - moeglich: %s"
                              % (", ".join(W.karten_liste()) or "keine"))
                print("Ausruestung: %s"
                      % ("jeder traegt sein eigenes Loadout"
                         if (loadouts or K.GEFECHT["loadouts"]) == "eigenes"
                         else "jeder hat alles"))
            if passwort:
                print("Kennwort: %s" % netz.passwort_saeubern(passwort))
            print("Im eigenen Netz verbinden sich Mitspieler mit:")
            print("   %s" % wirt.adresse)
            if online and wirt.freigabe is not None:
                print()
                for zeile in wirt.freigabe.bericht():
                    print(zeile)
                print()
                print("Ueber das Internet ist die Verzoegerung so gross wie")
                print("die Leitung: der Gastgeber rechnet alles, ein Gast")
                print("sieht seine Figur erst nach einem Hin- und Rueckweg.")
                if not passwort:
                    print("Ohne Kennwort (--passwort) kann jeder mitspielen,")
                    print("der die Adresse kennt.")
        else:
            from . import online
            code = online.code_lesen(wohin)
            if code:
                # Ein Online-Code (seit 0.34.13): erst den Zugang abwarten.
                import time
                zugang = online.Zugang(code)
                if getattr(zugang, "laedt", False):
                    print("Lade cloudflared (nur beim ersten Mal) ...")
                print("Verbinde ueber Cloudflare mit %s ..." % code)
                while not zugang.bereit and not zugang.fehler:
                    zugang.schritt()
                    time.sleep(0.1)
                if zugang.fehler:
                    print("Kein Zugang: %s" % zugang.fehler)
                    zugang.schliessen()
                    return 1
                gast = netz.Gast(zugang.adresse, zugang=zugang)
            else:
                gast = netz.Gast(wohin)
            if not gast.offen:
                print("Keine Verbindung zu %s: %s" % (wohin, gast.fehler))
                return 1
            print("Verbunden mit %s" % wohin)
    except OSError as grund:
        print("Konnte nicht aufmachen: %s" % grund)
        return 1

    app.schieben(Gefecht(app, name or "GAST", gastgeber=wirt, gast=gast,
                         ansagen=gastgeber and lobby, heimkehr=True,
                         modus=modus, ende_art=ende_art,
                         ende_wert=ende_wert, knapp=knapp, schutz=schutz,
                         medkits=medkits, medkit_spawn=medkit_spawn,
                         runden=runden, team=team, passwort=passwort,
                         loadouts=loadouts, karte=karte,
                         lobby=lobby and gastgeber))
    app.laufen()
    return 0


def konten(argumente: list[str], wert) -> int:
    """Konten im Terminal anlegen und ansehen.

        python -m dustfront --konto liste
        python -m dustfront --konto neu   --name MEISTER [--wort GEHEIM123]
        python -m dustfront --konto pruef --name MEISTER --wort GEHEIM123

    Damit kann der Gastgeber einer LAN-Runde seinen Gaesten Konten
    anlegen, ohne dass irgendwo ein Server laufen muss. Das war
    ausdruecklich gewuenscht: im Keller mit vier Leuten und ohne
    Internet soll jeder trotzdem seine Zahlen und seine Loadouts haben.

    Das Kennwort laesst sich weglassen; dann wird es abgefragt und
    dabei nicht angezeigt. Auf der Kommandozeile stuende es sonst
    hinterher in der Verlaufsdatei der Shell.
    """
    import getpass

    from . import ablage as A

    was = wert("--konto", "liste").strip().lower()
    lokal = A.LokaleAblage()
    if was in ("liste", "zeigen", ""):
        namen = lokal.namen()
        print("Konten auf diesem Rechner: %s" % (pfade_text() or "nirgends"))
        if not namen:
            print("  noch keines - anlegen mit --konto neu --name <name>")
        for n in namen:
            print("  %s" % n)
        netz_ablage = A.NetzAblage()
        print("Server: %s" % (netz_ablage.url if netz_ablage.eingerichtet
                              else "keiner eingetragen, siehe docs/KONTO.md"))
        if netz_ablage.eingerichtet:
            print("  ob er wirklich geht, sagt --konto server")
        return 0
    if was in ("server", "pruefserver", "selbsttest"):
        return konto_server_pruefen(A, wert)

    name = A.name_saeubern(wert("--name", ""))
    fehler = A.name_pruefen(name)
    if fehler:
        print(fehler.capitalize())
        return 1
    wort = wert("--wort", "")
    if not wort:
        try:
            wort = getpass.getpass("Kennwort fuer %s: " % name)
        except (EOFError, KeyboardInterrupt):
            print()
            return 1

    if was == "neu":
        antwort = lokal.anlegen(name, wort)
        if not antwort:
            print(antwort.fehler.capitalize())
            return 1
        print("Konto %s angelegt." % name)
        print("Es gilt auf diesem Rechner. Mit einem eingetragenen Server")
        print("gilt es ueberall - siehe docs/KONTO.md.")
        return 0
    if was in ("pruef", "pruefen", "test"):
        antwort = lokal.anmelden(name, wort)
        print("In Ordnung." if antwort else antwort.fehler.capitalize())
        return 0 if antwort else 1
    print("Unbekannt: --konto %s. Moeglich: liste, neu, pruef, server" % was)
    return 1


def konto_server_pruefen(A, wert) -> int:
    """Der Selbsttest gegen den eingetragenen Supabase-Zugang.

    Er beantwortet die einzige Frage, die zaehlt: **geht es wirklich?**
    Ein eingetragener Server ist noch kein funktionierender Server - die
    Tabellen koennen fehlen, der Zeilenschutz kann falschherum stehen,
    die Bestaetigung per Post kann noch anstehen, und die Adresse
    `<name>@spieler.dustfront` kann abgelehnt werden. Jedes davon faellt
    erst beim ersten echten Spieler auf, wenn man es nicht vorher prueft.

    Darum wird hier nicht "angepingt", sondern der ganze Weg gegangen,
    den ein Spieler auch geht: Konto anlegen, anmelden, Profil lesen,
    Profil schreiben, eine Runde buchen, **dieselbe Runde noch einmal
    buchen** und nachsehen, dass sie nur einmal dasteht. Der vorletzte
    Schritt ist der wichtigste - er prueft die Regel, an der die ganze
    Statistik haengt (`docs/KONTO.md`, Abschnitt 3).

    Angelegt wird dabei ein Wegwerfkonto mit gewuerfeltem Namen. Es
    bleibt stehen; loeschen kann nur, wer die Datenbank aufmacht, und
    dafuer ist ein Selbsttest der falsche Ort.
    """
    import time

    netz = A.NetzAblage()
    if not netz.eingerichtet:
        print("Kein Server eingetragen.")
        print("Was einzutragen ist und wo es steht: docs/KONTO.md, 5.4.")
        return 1
    print("Server: %s" % netz.url)
    print("Schluessel: %s...%s (%d Zeichen)"
          % (netz.schluessel[:12], netz.schluessel[-4:], len(netz.schluessel)))
    print()

    name = A.name_saeubern(wert("--name", "")) or ("PRUEF" + A.kennung()[:7])
    wort = wert("--wort", "") or ("P" + A.kennung()[:16])
    schritte, fehler = [], []

    def schritt(titel, antwort, zusatz=""):
        ok = bool(antwort)
        schritte.append(ok)
        print(("  ok    " if ok else "FEHLER  ") + titel
              + (("   " + zusatz) if zusatz else "")
              + ("" if ok else "   " + antwort.fehler))
        if not ok:
            fehler.append((titel, antwort.fehler))
        return ok

    angelegt = netz.anlegen(name, wort)
    if not schritt("Konto anlegen", angelegt, name):
        # Ohne Konto hat der Rest keinen Sinn. Der haeufigste Grund
        # steht dann gleich dabei, statt dass jemand danach sucht.
        grund = angelegt.fehler
        print()
        # Die Reihenfolge ist Absicht. Mehrere dieser Meldungen enthalten
        # das Wort EMAIL, und die Ursachen dahinter sind voellig
        # verschieden - wer zuerst auf EMAIL prueft, schickt jeden in die
        # falsche Ecke. Vom Engsten zum Weitesten also.
        if "DISABLED" in grund or "NOT ALLOWED" in grund or "SIGNUP" in grund:
            print("Der Anmeldedienst nimmt gar keine neuen Konten an.")
            print("Das ist nicht die Bestaetigung per Post, sondern ein")
            print("Schalter davor - einer von zweien:")
            print("  Authentication -> Sign In / Providers -> Email")
            print("  muss ueberhaupt eingeschaltet sein (der Schalter am")
            print("  Anbieter selbst, nicht 'Confirm email' darin), und")
            print("  'Allow new users to sign up' muss an sein.")
            print("Siehe docs/KONTO.md, 5.3.")
        elif "CONFIRM" in grund or "BESTÄT" in grund or "BESTAET" in grund:
            print("Die Bestaetigung per Post steht noch an.")
            print("Authentication -> Sign In / Providers -> Email:")
            print("'Confirm email' ausschalten. Siehe docs/KONTO.md, 5.3.")
        elif "ZERTIFIKAT" in grund:
            # Vor dem Schluessel: hier kam die Anfrage gar nicht erst an.
            aussteller = A.zertifikat_aussteller(netz.url)
            print("Die Verbindung kommt zustande, aber das Zertifikat des")
            print("Servers laesst sich nicht pruefen - es fehlt eine Wurzel,")
            print("der dieser Rechner vertraut.")
            if aussteller:
                print("Ausgestellt von: %s" % aussteller)
                print("Steht da nicht Google Trust Services, Let's Encrypt oder")
                print("eine andere bekannte Stelle, liest das Netz HTTPS mit")
                print("(Firewall einer Firma, Schule, Klinik).")
            print("Abhilfe: die Wurzel dieses Netzes als zertifikate.pem in")
            print("den Benutzerordner legen:")
            print("  %s" % (A.pfade.datei(A.ZERTIFIKAT_DATEI) or "?"))
            print("Wie, steht in docs/KONTO.md, Abschnitt 9.")
        elif "API KEY" in grund or "JWT" in grund or "401" in grund:
            print("Der Schluessel stimmt nicht.")
            print("Settings -> API Keys, der 'publishable key'.")
        elif "DATABASE ERROR" in grund:
            print("Der Anmeldedienst kommt bis zur Datenbank und scheitert")
            print("dort. Das ist fast immer der Ausloeser, der beim Anlegen")
            print("eines Kontos das Profil dazulegt: ohne 'set search_path'")
            print("und den vollen Namen 'public.profil' findet er die")
            print("Tabelle nicht, und mehr als diese Meldung kommt nicht")
            print("zurueck. Das Stueck ab 'Beim Anlegen eines Kontos' aus")
            print("docs/KONTO.md 5.2 noch einmal ausfuehren.")
        elif "INVALID" in grund and "EMAIL" in grund:
            print("Der Anmeldedienst lehnt die Adresse ab.")
            print("Das Spiel meldet sich als <name>@spieler.dustfront an.")
            print("Abhilfe: in SERVER eine Domaene eintragen, die er")
            print("annimmt - siehe docs/KONTO.md, 5.4.")
        else:
            print("Weder Tabellen noch Zeilenschutz sind bis hierhin im")
            print("Spiel - das ist noch der Anmeldedienst allein.")
        return 1
    sitzung = str(angelegt.daten.get("sitzung", ""))
    kennung = str(angelegt.daten.get("kennung", ""))

    schritt("Anmelden", netz.anmelden(name, wort))
    gelesen = netz.profil_lesen(sitzung)
    schritt("Profil lesen", gelesen,
            "Fassung %s" % (gelesen.daten.get("fassung") if gelesen else "-"))
    if gelesen:
        profil = dict(gelesen.daten)
        profil["werte"] = {"selbsttest": 1}
        geschrieben = netz.profil_schreiben(sitzung, profil)
        schritt("Profil schreiben", geschrieben,
                "Fassung %s" % (geschrieben.daten.get("fassung")
                                if geschrieben else "-"))

    # Die Zeile muss genauso aussehen wie die, die das Spiel schickt -
    # `konto` eingeschlossen (konto.py setzt es beim Abgleich). Ein
    # Selbsttest, der eine andere Zeile schickt als der Spielcode,
    # prueft etwas, das es nicht gibt.
    partie = "selbsttest-" + A.kennung()
    runde = [{"partie": partie, "konto": kennung, "gespielt": int(time.time()),
              "modus": "pruef", "team": 0, "gewonnen": True,
              "gastgeber": True, "werte": {"abschuesse": 1}, "waffen": {},
              "version": K.VERSION, "ende": "regulaer", "opfer": []}]
    gebucht = schritt("Runde buchen", netz.gefechte_senden(sitzung, runde),
                      partie[:20])
    schritt("Dieselbe Runde noch einmal buchen",
            netz.gefechte_senden(sitzung, runde))

    # Und dieselbe Runde auf fremden Namen. Das ist der Versuch, den ein
    # veraenderter Klient machen wuerde: Zahlen fuer ein anderes Konto
    # schreiben. Er muss scheitern, und zwar am Server.
    fremd = [dict(runde[0], partie=partie + "-fremd",
                  konto="00000000-0000-0000-0000-000000000001")]
    abgelehnt = not netz.gefechte_senden(sitzung, fremd)
    schritte.append(abgelehnt)
    print(("  ok    " if abgelehnt else "FEHLER  ")
          + "Eine Runde auf fremden Namen wird abgelehnt")
    if not abgelehnt:
        fehler.append(("Zeilenschutz", "fremde Zeile angenommen"))
        print()
        print("Der Server nimmt Zahlen fuer ein fremdes Konto an. Damit")
        print("kann jeder jedem alles anschreiben. Die Regel 'eigene")
        print("gefechte anlegen' aus docs/KONTO.md 5.2 fehlt oder passt")
        print("nicht.")

    zurueck = netz.gefechte_lesen(sitzung)
    if schritt("Runden zurueklesen", zurueck) and gebucht:
        # Nur pruefen, wenn das Buchen ueberhaupt durchkam. Sonst steht
        # dort 0x, und die Meldung schoebe es auf den fehlenden Index -
        # also auf etwas, das gar nicht dran war.
        wie_oft = sum(1 for z in zurueck.daten.get("gefechte", [])
                      if z.get("partie") == partie)
        doppelt = (wie_oft == 1)
        schritte.append(doppelt)
        print(("  ok    " if doppelt else "FEHLER  ")
              + "Sie steht genau einmal da   %dx" % wie_oft)
        if not doppelt:
            fehler.append(("Doppelschutz", "%dx statt 1x" % wie_oft))
            print()
            print("Der eindeutige Index auf (partie, konto) fehlt. Ohne ihn")
            print("zaehlt jeder Wiederholungsversuch noch einmal. Das SQL")
            print("aus docs/KONTO.md 5.2 noch einmal ausfuehren.")

    # Der Zeilenschutz. Er ist die einzige Zusage in docs/KONTO.md, die
    # nicht davon abhaengt, dass sich der Klient benimmt - und genau
    # darum muss sie geprueft werden. Gelesen wird hier mit dem
    # oeffentlichen Schluessel allein, ohne Sitzung: so weit kommt jeder,
    # der das Spiel herunterlaedt. Was dabei zu sehen ist, ist das, was
    # ein veraenderter Klient sehen koennte.
    ohne = netz.gefechte_lesen("")
    sichtbar = len(ohne.daten.get("gefechte", [])) if ohne else -1
    dicht = (sichtbar == 0)
    schritte.append(dicht)
    print(("  ok    " if dicht else "FEHLER  ")
          + "Ohne Anmeldung ist nichts zu sehen   %s"
          % ("nichts" if dicht else "%d Zeilen" % sichtbar))
    if not dicht:
        fehler.append(("Zeilenschutz", "%d Zeilen ohne Anmeldung" % sichtbar))
        print()
        print("Der Zeilenschutz steht nicht. Ohne ihn kann jeder, der das")
        print("Spiel herunterlaedt, alle Zahlen aller Spieler lesen - der")
        print("Schluessel liegt ja im Quelltext. Das SQL aus docs/KONTO.md")
        print("5.2 ab 'alter table ... enable row level security' noch")
        print("einmal ausfuehren.")

    # Die Spielerkosmetik (0.28) ist eine Zugabe: ohne ihre Tabelle laeuft
    # alles andere weiter. Darum zaehlt sie nicht als Schritt, der den
    # Test scheitern laesst - aber wer den Server betreut, soll es hier
    # erfahren und nicht erst, wenn ein Spieler fragt.
    # Die Spalten von 0.31 (Version, Ende, Opfer) ebenso: ohne sie geht
    # jede Runde trotzdem hoch, nur ohne diese drei (ablage.py).
    if netz.alte_tabelle:
        print("  --    Tabelle gefecht ohne die Spalten von 0.31 (version, ende,")
        print("        opfer) - Runden gehen hoch, aber ohne Version und Opfer.")
        print("        Nachruesten: docs/KONTO.md, 5.7.")
    elif gebucht:
        print("  ok    Tabelle gefecht hat die Spalten von 0.31")

    kos = netz.kosmetik_lesen(sitzung)
    if kos:
        print("  ok    Tabelle kosmetik ist da (Spielerkosmetik)")
    else:
        print("  --    Tabelle kosmetik fehlt - ohne sie keine Spielerkosmetik,")
        print("        alles andere geht. Anlegen: docs/KONTO.md, 5.6.")

    print()
    if fehler:
        print("FEHLER: %d von %d Schritten" % (len(fehler), len(schritte)))
        return 1
    print("Alle %d Schritte in Ordnung. Der Server traegt." % len(schritte))
    print("Das Wegwerfkonto %s bleibt stehen." % name)
    return 0


def pfade_text() -> str:
    from . import pfade
    return pfade.beschreibung()


def team_lesen(text: str) -> int | None:
    """"rot", "blau" oder "auto" in eine Mannschaftsnummer uebersetzen."""
    text = (text or "").strip().lower()
    if not text or text in ("auto", "egal", "-"):
        return None
    for i, name in enumerate(K.TEAMS["namen"]):
        if text == name.lower() or text == str(i + 1):
            return i
    return None


def aus_argumenten(argumente: list[str]) -> int:
    """Wertet die Kommandozeile aus. Ohne Schalter startet das Spiel."""
    def wert(schalter, vorgabe=""):
        if schalter in argumente:
            i = argumente.index(schalter)
            if i + 1 < len(argumente):
                return argumente[i + 1]
        return vorgabe

    if "--lobby" in argumente:
        return lobby()
    if "--testmodus" in argumente:
        return starten(auftrag={"action": "testmodus",
                                "karte": wert("--karte", ""),
                                "match": wert("--match", "").strip().lower()})
    if "--host" in argumente:
        modus = wert("--modus", K.MODUS_VORGABE).strip().lower()
        waehlbar = [m for m in K.MODI if not K.MODI[m].get("lobby")]
        if modus not in waehlbar:
            print("Unbekannte Spielart %r. Moeglich: %s"
                  % (modus, ", ".join(waehlbar)))
            return 1
        ende_art = wert("--ende", "zeit").strip().lower()
        if ende_art not in K.ENDE_ARTEN:
            print("Unbekanntes Ende %r. Moeglich: %s"
                  % (ende_art, ", ".join(K.ENDE_ARTEN)))
            return 1
        try:
            ende_wert = float(wert("--wert", "0") or 0)
        except ValueError:
            print("--wert braucht eine Zahl.")
            return 1
        try:
            medkits = int(wert("--medkits", str(K.GEFECHT["start_medkits"])))
        except ValueError:
            print("--medkits braucht eine ganze Zahl.")
            return 1
        try:
            runden = int(wert("--runden", str(K.VERSUS["runden"])))
        except ValueError:
            print("--runden braucht eine ganze Zahl.")
            return 1
        return gefecht(True, name=wert("--name", "GASTGEBER"),
                       port=int(wert("--port", "0") or 0),
                       modus=modus, ende_art=ende_art, ende_wert=ende_wert,
                       knapp="--knapp" in argumente,
                       schutz="--kein-schutz" not in argumente,
                       medkits=medkits, runden=runden,
                       team=team_lesen(wert("--team", "")),
                       online="--online" in argumente,
                       passwort=wert("--passwort", ""),
                       loadouts=("eigenes" if "--loadouts" in argumente
                                 else None),
                       karte=wert("--karte", ""),
                       medkit_spawn="--keine-medkits" not in argumente,
                       lobby="--sofort" not in argumente)
    if "--join" in argumente:
        return gefecht(False, wohin=wert("--join"),
                       name=wert("--name", "GAST"),
                       passwort=wert("--passwort", ""),
                       team=team_lesen(wert("--team", "")))
    if "--bestenliste" in argumente:
        from . import bestenliste
        daten = bestenliste.laden()
        print("Bestenliste: %s" % bestenliste.beschreibung())
        if not daten["eintraege"]:
            print("  noch leer")
        for platz, e in enumerate(daten["eintraege"], 1):
            print("  %2d. %-12s %6.1f MVP-Punkte  %3d MVP-Titel  %4d Abschuesse"
                  % (platz, e["name"], e["mvp_punkte"], e["mvp_auszeichnungen"],
                     e["abschuesse"]))
        return 0
    if "--kosmetik" in argumente:
        from .core import Bilder
        from .kosmetik import schreiben
        import pygame
        pygame.init()
        pygame.display.set_mode((64, 64))
        pfade = schreiben(Bilder(asset_ordner()))
        print("Vorschau geschrieben - eingebaut ist davon nichts:")
        for p in pfade:
            print("  %s" % p)
        pygame.quit()
        return 0
    if "--kontoseite" in argumente:
        # Das Werkzeug liegt im Wurzelverzeichnis, nicht im Paket: es
        # gehoert nicht zum Spiel, es baut nur eine Datei daneben.
        import sys as _sys
        from pathlib import Path as _Path
        _sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
        import werkzeug_kontoseite
        ziel = werkzeug_kontoseite.schreiben(wert("--kontoseite", "")
                                             or werkzeug_kontoseite.ZIEL)
        print("Kontoseite geschrieben: %s (%.0f KB)"
              % (ziel, ziel.stat().st_size / 1024.0))
        print("Zum Ansehen die Datei doppelklicken.")
        return 0
    if "--karten" in argumente:
        from . import world as W
        namen = W.karten_liste()
        print("Karten in %s:" % W.kartenordner())
        if not namen:
            print("  keine - das Spiel nimmt dann seine Testkarte")
        for n in namen:
            welt, kopf = W.karte_lesen(n)
            if welt is None:
                print("  %-14s KAPUTT" % n)
                continue
            e = welt.ebene(0)
            print("  %-14s %s, %d Ebenen, %d x %d Kacheln"
                  % (n, kopf.get("name", n), len(welt.ebenen), e.breite, e.hoehe))
        return 0
    if "--konto" in argumente:
        return konten(argumente, wert)
    if "--musikstudio" in argumente:
        from . import musikstudio
        return musikstudio.starten()
    if "--kino" in argumente:
        # Alle Zwischensequenzen, oder gleich eine: --kino s_salut
        from . import sequenz
        from .kinoseite import KinoSeite, eigene_lage
        name = wert("--kino", "")
        app = App("DUSTFRONT - KINO", asset_ordner())
        if name in sequenz.laden():
            app.schieben(sequenz.Kino(app, [name], eigene_lage(app)))
        else:
            app.schieben(KinoSeite(app))
        app.laufen()
        return 0
    if "--guthaben" in argumente:
        # Fuer Entwickler (seit 0.34.224): Guthaben fuer den Demo-Shop, kein
        # echtes Geld. Ohne das richtige Wort geschieht nichts (laden.befehl).
        from . import laden
        from .einstellungen import Einstellungen
        i = argumente.index("--guthaben")
        rest = [a for a in argumente[i + 1:i + 4] if not a.startswith("--")] + ["", "", ""]
        if not laden.wort_passt(rest[0]) and laden.wort_passt(rest[0] + rest[1]):
            rest = [rest[0] + rest[1], rest[2]]      # mit Leerzeichen, ohne Anfuehrungszeichen
        ok, text = laden.befehl(Einstellungen(), rest[0], rest[1])
        print(text)
        return 0 if ok else 1
    if "--vorlagen" in argumente:
        from .vorlagen import schreiben
        schreiben()
        return 0
    if "--assets" in argumente:
        from .vorlagen import bestand
        return bestand()
    return starten()
