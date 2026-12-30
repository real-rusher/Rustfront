"""
DUSTFRONT - Pruefungen fuer Konto, Loadouts und Journal
=======================================================

Gemessen wird das, worauf es bei diesem Teil ankommt: dass **keine Zahl
verschwindet und keine doppelt zaehlt**, auch dann nicht, wenn das Netz
mitten im Satz aufhoert. Dafuer gibt es hier eine Steckdose, die genau
das tut - sie bestaetigt und antwortet dann nicht.

Nichts davon braucht ein Netz oder einen Server. Die Netzablage wird
gegen eine nachgebaute HTTP-Schicht geprueft, die lokale gegen einen
Ordner in `tempfile`.
"""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dustfront import ablage
from dustfront import config as K
from dustfront import konto as konto_modul

fails = []


def pruef(text, bedingung, zusatz=""):
    if bedingung:
        print("  ok  %s%s" % (text, "   " + zusatz if zusatz else ""))
    else:
        print("FAIL  %s%s" % (text, "   " + zusatz if zusatz else ""))
        fails.append(text)


arbeitsordner = Path(tempfile.mkdtemp(prefix="dustfront-konto-"))


def frischer_ordner(name):
    ziel = arbeitsordner / name
    ziel.mkdir(parents=True, exist_ok=True)
    return ziel


# ══════════════════════════════════════════════════ Namen und Kennwoerter
print("\n-- Namen und Kennwoerter --")
pruef("Ein Name wird auf Erlaubtes zusammengestrichen",
      ablage.name_saeubern("  Der Meister!! <3 ") == "DerMeister3",
      ablage.name_saeubern("  Der Meister!! <3 "))
pruef("Zu kurze Namen werden abgelehnt",
      ablage.name_pruefen("ab") != "" and ablage.name_pruefen("abc") == "")
pruef("Ein Name muss mit Buchstabe oder Ziffer anfangen",
      ablage.name_pruefen("-abc") != "")
pruef("Zu kurze Kennwoerter werden abgelehnt",
      ablage.wort_pruefen("kurz") != "" and ablage.wort_pruefen("langgenug") == "")
pruef("Kennwortlaenge ist die einzige Regel",
      "SONDERZEICHEN" not in ablage.wort_pruefen("kurz").upper())
kennungen = {ablage.kennung() for _ in range(2000)}
pruef("Kennungen kommen nicht zweimal vor", len(kennungen) == 2000,
      "%d von 2000" % len(kennungen))

# ══════════════════════════════════════════════════ Lokale Ablage
print("\n-- Lokale Ablage --")
lok = ablage.LokaleAblage(ordner=frischer_ordner("lokal"))
pruef("Ein Konto laesst sich anlegen", bool(lok.anlegen("Meister", "geheim12345")))
pruef("Derselbe Name nicht zweimal",
      not lok.anlegen("meister", "anderes12345"),
      lok.anlegen("meister", "anderes12345").fehler)
pruef("Ein zu kurzes Kennwort kommt nicht durch",
      not lok.anlegen("Zweiter", "kurz"))
an = lok.anmelden("MEISTER", "geheim12345")
pruef("Anmelden klappt, Gross- und Kleinschreibung egal", bool(an), an.fehler)
pruef("Mit falschem Kennwort nicht",
      not lok.anmelden("Meister", "falsch12345"))
pruef("Und die Auskunft verraet nicht, welche Namen es gibt",
      lok.anmelden("Meister", "falsch12345").fehler
      == lok.anmelden("GibtEsNicht", "falsch12345").fehler)

# Das Kennwort darf nirgends im Klartext stehen. Das ist keine Formalie:
# eine Datei im Benutzerordner liest jeder, der am Rechner sitzt.
roh = (arbeitsordner / "lokal" / ablage.KONTEN_DATEI).read_text(encoding="utf-8")
pruef("Kein Kennwort liegt im Klartext auf der Platte",
      "geheim12345" not in roh)
eintrag = json.loads(roh)["konten"]["meister"]
pruef("Stattdessen ein Hash mit eigenem Salz",
      len(eintrag["hash"]) > 20 and len(eintrag["salz"]) > 10)
zweiter = ablage.LokaleAblage(ordner=frischer_ordner("lokal2"))
zweiter.anlegen("Meister", "geheim12345")
zweit_hash = json.loads(
    (arbeitsordner / "lokal2" / ablage.KONTEN_DATEI).read_text(
        encoding="utf-8"))["konten"]["meister"]["hash"]
pruef("Gleiches Kennwort ergibt zwei verschiedene Hashes",
      zweit_hash != eintrag["hash"])

sitzung = an.daten["sitzung"]
pruef("Eine Sitzung laesst sich pruefen", bool(lok.sitzung_pruefen(sitzung)))
pruef("Eine erfundene Sitzung nicht", not lok.sitzung_pruefen("lokal:niemand"))

# ══════════════════════════════════════════════════ Profil und Fassungen
print("\n-- Profil: zwei Rechner ueberschreiben sich nicht --")
p = lok.profil_lesen(sitzung)
pruef("Ein neues Profil ist leer und hat Fassung 0",
      p and p.daten["fassung"] == 0 and p.daten["loadouts"] == [])
erst = lok.profil_schreiben(sitzung, {"fassung": 0, "werte": {"a": 1},
                                      "loadouts": [{"name": "EINS"}]})
pruef("Schreiben erhoeht die Fassung",
      erst and erst.daten["fassung"] == 1, str(erst.daten.get("fassung")))
# Jetzt kommt ein zweiter Rechner mit einem veralteten Stand.
alt = lok.profil_schreiben(sitzung, {"fassung": 0, "werte": {"a": 999},
                                     "loadouts": [{"name": "FALSCH"}]})
pruef("Ein veralteter Stand wird abgelehnt", not alt, alt.fehler)
pruef("Und die Ablehnung bringt den neuen Stand mit",
      alt.daten.get("fassung") == 1 and alt.daten["werte"] == {"a": 1},
      str(alt.daten))
jetzt = lok.profil_lesen(sitzung)
pruef("Der erste Stand steht unveraendert da",
      jetzt.daten["werte"] == {"a": 1}, str(jetzt.daten["werte"]))

# ══════════════════════════════════════════════════ Loadouts
print("\n-- Loadouts --")
lo = K.LOADOUT
pruef("Ein leeres Loadout wird auf volle Laenge gebrac",
      len(konto_modul.loadouts_saeubern([])) == lo["plaetze"])
sauber = konto_modul.loadout_saeubern(
    {"name": "  mein satz!! ", "waffen": ["sturm", "sturm", "gibtsnicht",
                                          "schrot", "scharf"],
     "wuerfe": ["rauch", "granate", "unsinn"]})
# Seit 0.34.91 je Platz eine: Haupt- und Seitenwaffe. Die zweite
# Hauptwaffe faellt heraus, die Seitenwaffe wird aufgefuellt.
pruef("Doppelte, unbekannte und zu viele Waffen fliegen raus, je Platz eine",
      sauber["waffen"] == ["sturm", "repetierer"]
      and sauber["wuerfe"] == ["rauch"], str(sauber))
# Seit 0.34.94 sind die Zeichen frei, soweit die Schrift sie zeigen kann.
pruef("Der Name wird gesaeubert (gross, ohne Rand) und gekuerzt",
      sauber["name"] == "MEIN SATZ!!" and len(sauber["name"]) <= lo["namenslaenge"],
      sauber["name"])
_lang = konto_modul.loadout_saeubern({"name": "x" * 40 + "\u2603", "waffen": [], "wuerfe": []})
pruef("... ein zu langer Name wird gekuerzt, was die Schrift nicht kann, faellt heraus",
      _lang["name"] == "X" * lo["namenslaenge"], _lang["name"])
leer = konto_modul.loadout_saeubern({"name": "", "waffen": [], "wuerfe": []})
pruef("Ein leeres wird aufgefuellt statt abgelehnt",
      len(leer["waffen"]) == lo["waffen"] and len(leer["wuerfe"]) == lo["wuerfe"],
      str(leer))
pruef("Unsinn ergibt None", konto_modul.loadout_saeubern("kein dict") is None)
from dustfront import klassen as _kl_t
pruef("Jede Vorlage ist gueltig (ein Platz je Waffe ihrer Klasse)",
      all(len(v["waffen"]) == len(_kl_t.plaetze_von(v.get("klasse", "")))
          and len(v["wuerfe"]) == lo["wuerfe"]
          for v in konto_modul.loadout_vorlagen()))
hb = konto_modul.hotbar_aus_loadout({"waffen": ["scharf", "revolver"],
                                     "wuerfe": ["rauch"]})
pruef("Die Hotbar folgt den Plaetzen: 1 Haupt-, 2 Seitenwaffe, dann Wurfwaffen",
      hb == ["scharf", "revolver", "rauch"], str(hb))
pruef("Und traegt genau die gewaehlten Plaetze",
      len(hb) == lo["waffen"] + lo["wuerfe"])

# ══════════════════════════════════════════════════ Journal
print("\n-- Journal: keine Runde verloren, keine doppelt --")
jo = konto_modul.Journal(ordner=frischer_ordner("journal"))
jo.dazu({"partie": "a", "werte": {"abschuesse": 3, "tode": 1}})
jo.dazu({"partie": "b", "werte": {"abschuesse": 5, "tode": 2}})
pruef("Zwei Runden liegen im Journal", len(jo.eintraege) == 2)
pruef("Und beide sind offen", len(jo.offen()) == 2)
jo.dazu({"partie": "a", "werte": {"abschuesse": 3, "tode": 1}})
pruef("Dieselbe Partie zweimal bleibt eine", len(jo.eintraege) == 2)
summe = jo.summe()
pruef("Die Uebersicht rechnet zusammen",
      summe["abschuesse"] == 8 and summe["tode"] == 3,
      "%s Abschuesse, %s Tode" % (summe["abschuesse"], summe["tode"]))
pruef("Ganze Zahlen bleiben ganz", isinstance(summe["abschuesse"], int))
jo.dazu({"partie": "c", "werte": {"abschuesse_r": 7}})
jo.dazu({"partie": "d", "werte": {"abschuesse_r": 4}})
pruef("Ein Bestwert wird nicht addiert, sondern verglichen",
      jo.summe()["abschuesse_r"] == 7, str(jo.summe()["abschuesse_r"]))
jo.abhaken(["a", "b"])
pruef("Bestaetigte Runden sind abgehakt", len(jo.offen()) == 2)
pruef("Und bleiben trotzdem in der Uebersicht",
      jo.summe()["abschuesse"] == 8)
jo.dazu({"partie": "a", "werte": {"abschuesse": 3}})
pruef("Eine abgehakte Runde wird durch eine zweite Meldung nicht wieder offen",
      len([e for e in jo.eintraege
           if e["partie"] == "a" and not e["abgeglichen"]]) == 0)
# Und der Neustart: was auf der Platte liegt, muss wieder hochkommen.
noch = konto_modul.Journal(ordner=arbeitsordner / "journal")
pruef("Nach einem Neustart steht alles wieder da",
      len(noch.eintraege) == 4 and noch.summe()["abschuesse"] == 8,
      "%d Eintraege" % len(noch.eintraege))
pruef("Auch die Haken",
      len(noch.offen()) == 2, "%d offen" % len(noch.offen()))

# Eine kaputte Datei darf nichts umwerfen.
(arbeitsordner / "journal" / konto_modul.JOURNAL_DATEI).write_text(
    "{kein json", encoding="utf-8")
kaputt = konto_modul.Journal(ordner=arbeitsordner / "journal")
pruef("Eine beschaedigte Journaldatei kostet nur das Journal",
      kaputt.eintraege == [])

# ══════════════════════════════════════════════════ Konto im Ganzen
print("\n-- Konto: anmelden, spielen, abgleichen --")
ordner_k = frischer_ordner("konto")
abl = ablage.LokaleAblage(ordner=ordner_k)
# mit_faden=False: die Pruefungen sollen nicht auf einen Thread warten.
kt = konto_modul.Konto(ablage_=abl, ordner=ordner_k, mit_faden=False)
pruef("Ohne Anmeldung ist niemand angemeldet", not kt.angemeldet)
pruef("Trotzdem stehen drei Loadouts bereit",
      len(kt.loadouts) == lo["plaetze"])
# Seit 0.34.94 beliebig viele: dazu, wegnehmen, der letzte bleibt.
_n94 = kt.loadout_neu()
pruef("Ein neuer Satz kommt dazu und ist gleich gewaehlt",
      len(kt.loadouts) == lo["plaetze"] + 1 and kt.gewaehlt == _n94 == lo["plaetze"], str(len(kt.loadouts)))
for _ in range(10):
    kt.loadout_neu()
pruef("... und es gehen mehr als die drei vom Anfang (hier 14)", len(kt.loadouts) == 14, str(len(kt.loadouts)))
pruef("Sie bleiben beim Saeubern alle erhalten (ein Profil mit 14 Saetzen)",
      len(konto_modul.loadouts_saeubern(list(kt.loadouts))) == 14)
while len(kt.loadouts) > 1:
    kt.loadout_loeschen(len(kt.loadouts) - 1)
pruef("Saetze lassen sich loeschen, der letzte bleibt",
      not kt.loadout_loeschen(0) and len(kt.loadouts) == 1 and kt.gewaehlt == 0)
kt.loadouts = konto_modul.loadouts_saeubern([])
kt.gewaehlt = 0
pruef("Und die Anmeldemaske sagt, wo das Konto gilt",
      "RECHNER" in kt.beschreibung(), kt.beschreibung())

# Ohne Anmeldung gespielt: die Runde muss trotzdem gezaehlt werden.
kt.runde_eintragen({"modus": "pvp", "werte": {"abschuesse": 4, "tode": 1}})
pruef("Eine Runde ohne Anmeldung landet trotzdem im Journal",
      kt.uebersicht()["abschuesse"] == 4)

kt.anlegen("Meister", "geheim12345")
pruef("Anlegen meldet gleich an", kt.angemeldet and kt.name == "Meister",
      kt.fehler or kt.name)
pruef("Die frueher gespielte Runde gehoert jetzt zum Konto",
      all(e.get("konto") == kt.kennung for e in kt.journal.eintraege))
pruef("Und zaehlt nur einmal", kt.uebersicht()["abschuesse"] == 4)

kt.loadout_setzen(0, {"name": "MEIN", "waffen": ["scharf", "revolver"],
                      "wuerfe": ["rauch"]})
pruef("Ein Loadout laesst sich aendern",
      kt.loadouts[0]["name"] == "MEIN"
      and kt.loadouts[0]["waffen"] == ["scharf", "revolver"])
pruef("Das Profil steht danach in Fassung 1 oder hoeher",
      kt.profil_fassung >= 1, str(kt.profil_fassung))
kt.loadout_waehlen(2)
pruef("Und eines laesst sich waehlen", kt.loadout is kt.loadouts[2])
pruef("Beim ersten Mal wird nach einem Loadout gefragt",
      not kt.loadout_gewaehlt_je)
kt.loadout_bestaetigen()
pruef("Danach nicht mehr", kt.loadout_gewaehlt_je)

kt.abgleichen()
pruef("Der Abgleich hakt die Runde ab", len(kt.journal.offen()) == 0,
      "%d offen" % len(kt.journal.offen()))
kt.runde_eintragen({"modus": "pvp", "werte": {"abschuesse": 2}})
kt.abgleichen()
kt.abgleichen()
kt.abgleichen()
beim_server = abl.gefechte_lesen(kt.sitzung).daten["gefechte"]
pruef("Dreimal abgleichen speichert nicht dreimal",
      len(beim_server) == 2, "%d Zeilen beim Server" % len(beim_server))
pruef("Die Summe stimmt weiterhin", kt.uebersicht()["abschuesse"] == 6,
      str(kt.uebersicht()["abschuesse"]))

# Neustart: Sitzung, Loadouts und Journal muessen wieder da sein.
kt.schliessen()
neu = konto_modul.Konto(ablage_=abl, ordner=ordner_k, mit_faden=False)
pruef("Nach einem Neustart ist man noch angemeldet",
      neu.angemeldet and neu.name == "Meister")
pruef("Die Loadouts sind noch da", neu.loadouts[0]["name"] == "MEIN",
      neu.loadouts[0]["name"])
pruef("Das gewaehlte auch", neu.gewaehlt == 2, str(neu.gewaehlt))
pruef("Und die Runden", neu.uebersicht()["abschuesse"] == 6)
neu.abmelden()
pruef("Abmelden loest die Sitzung", not neu.angemeldet)
pruef("Laesst die Runden aber stehen", neu.uebersicht()["abschuesse"] == 6)

# ══════════════════════════════════════════════════ Netz, ohne Netz
print("\n-- Netzablage gegen eine nachgebaute Leitung --")


class FalscherServer:
    """Ein Supabase, das es nicht gibt. Nur so viel, wie geprueft wird.

    Der Sinn: die Netzablage muss vollstaendig geprueft werden koennen,
    ohne dass irgendwo ein Projekt laeuft. Und der Aussetzer weiter unten
    - bestaetigen und dann die Verbindung fallen lassen - ist der Fall,
    auf den es bei "keine Zahl doppelt" wirklich ankommt.
    """

    def __init__(self):
        self.konten = {}
        self.profile = {}
        self.gefechte = {}          # (partie, konto) -> Zeile
        self.aussetzen = 0          # so viele Antworten fallen noch aus
        self.anfragen = []

    def __call__(self, anfrage, timeout=None, context=None):
        import io
        import urllib.error
        weg = anfrage.full_url
        koerper = json.loads(anfrage.data.decode()) if anfrage.data else None
        token = (anfrage.get_header("Authorization") or "")[7:]
        self.anfragen.append((anfrage.get_method(), weg))
        antwort, code = self._bearbeiten(anfrage.get_method(), weg, koerper, token)
        if self.aussetzen > 0:
            # Geschrieben ist geschrieben - nur die Antwort kommt nicht
            # an. Genau so verliert ein Klient die Gewissheit.
            self.aussetzen -= 1
            raise urllib.error.URLError("Leitung weg")
        if code >= 400:
            raise urllib.error.HTTPError(
                weg, code, "Fehler", {},
                io.BytesIO(json.dumps(antwort).encode()))

        class Fenster:
            def __enter__(self_inner):
                return self_inner

            def __exit__(self_inner, *a):
                return False

            def read(self_inner):
                return json.dumps(antwort).encode()

        return Fenster()

    def _bearbeiten(self, methode, weg, koerper, token):
        if "/auth/v1/signup" in weg:
            post = koerper["email"]
            if post in self.konten:
                return {"msg": "User already registered"}, 400
            wer = "id-%d" % (len(self.konten) + 1)
            self.konten[post] = (wer, koerper["password"])
            self.profile[wer] = {"fassung": 0, "werte": {}, "loadouts": []}
            return {"access_token": "tok-" + wer, "refresh_token": "ern",
                    "user": {"id": wer,
                             "user_metadata": {"name": koerper["data"]["name"]}}}, 200
        if "grant_type=password" in weg:
            eintrag = self.konten.get(koerper["email"])
            if eintrag is None or eintrag[1] != koerper["password"]:
                return {"msg": "Invalid login credentials"}, 400
            return {"access_token": "tok-" + eintrag[0], "refresh_token": "ern",
                    "user": {"id": eintrag[0]}}, 200
        if "/auth/v1/user" in weg:
            wer = token[4:]
            if wer not in self.profile:
                return {"msg": "bad jwt"}, 401
            return {"id": wer, "user_metadata": {"name": "Meister"}}, 200
        if "/auth/v1/logout" in weg:
            return {}, 200
        wer = token[4:]
        if "/rest/v1/profil" in weg:
            if methode == "GET":
                p = self.profile.get(wer)
                return ([dict(p)] if p else []), 200
            if methode == "POST":
                self.profile.setdefault(wer, {"fassung": 0, "werte": {},
                                              "loadouts": []})
                return {}, 201
            if methode == "PATCH":
                erwartet = int(weg.split("fassung=eq.")[1].split("&")[0])
                p = self.profile.get(wer) or {"fassung": 0}
                if int(p["fassung"]) != erwartet:
                    return [], 200          # nichts getroffen
                p = {"fassung": erwartet + 1,
                     "werte": koerper["werte"], "loadouts": koerper["loadouts"]}
                self.profile[wer] = p
                return [dict(p)], 200
        if "/rest/v1/gefecht" in weg:
            if methode == "GET":
                return [z for (p, k), z in self.gefechte.items() if k == wer], 200
            for zeile in koerper:
                # Der Zeilenschutz, nachgebaut: `with check (auth.uid() =
                # konto)`. Wer eine Zeile auf fremden Namen schickt,
                # bekommt sie zurueck. Ohne das hier haette der
                # nachgebaute Server eine Luecke, die der echte nicht
                # hat - und dann prueft der Test etwas Schwaecheres.
                if str(zeile.get("konto") or wer) != wer:
                    return {"message": "new row violates row-level security"
                                       " policy for table \"gefecht\""}, 403
                schluessel = (str(zeile.get("partie")), wer)
                # ignore-duplicates: was schon da ist, bleibt, wie es ist.
                self.gefechte.setdefault(schluessel, zeile)
            return {}, 201
        return {"msg": "unbekannt"}, 404


import urllib.request

server = FalscherServer()
echt_urlopen = urllib.request.urlopen
urllib.request.urlopen = server

netz = ablage.NetzAblage(url="https://test.supabase.co", schluessel="anon")
pruef("Eine Netzablage mit Zugang gilt als eingerichtet", netz.eingerichtet)
# Leere Angaben heissen "nimm den eingetragenen Zugang", nicht "keiner".
# Solange in SERVER nichts stand, war das dasselbe; seit dort ein echtes
# Projekt steht, ist es das nicht mehr. Fuer "kein Zugang" muss also der
# eingetragene weg - so, wie es bei jemandem aussieht, der das Spiel ohne
# Server benutzt.
_zugang_vorher = dict(ablage.SERVER)
ablage.SERVER.update(url="", schluessel="")
pruef("Ohne Zugang gilt eine Netzablage als nicht eingerichtet",
      not ablage.NetzAblage(url="", schluessel="").eingerichtet)
pruef("Und antwortet dann sauber statt zu werfen",
      not ablage.NetzAblage(url="", schluessel="").anmelden("a", "b"))
ablage.SERVER.clear()
ablage.SERVER.update(_zugang_vorher)
pruef("Leere Angaben nehmen sonst den eingetragenen Zugang",
      ablage.NetzAblage(url="", schluessel="").url == ablage.SERVER["url"])

an = netz.anlegen("Meister", "geheim12345")
pruef("Ein Konto laesst sich auf dem Server anlegen", bool(an), an.fehler)
pruef("Zweimal derselbe Name nicht",
      not netz.anlegen("Meister", "geheim12345"))
pruef("Das Kennwort geht nur an den Anmeldedienst",
      all("/auth/" in weg for methode, weg in server.anfragen
          if methode == "POST" and "signup" in weg))
tok = an.daten["sitzung"]
wer = an.daten["kennung"]          # die Kennung des Kontos, wie im Spiel
pruef("Anmelden klappt", bool(netz.anmelden("Meister", "geheim12345")))
pruef("Mit falschem Kennwort nicht",
      not netz.anmelden("Meister", "falsch12345"))
pruef("Die Auskunft nennt keinen Grund",
      netz.anmelden("Meister", "falsch12345").fehler == "NAME ODER KENNWORT FALSCH")
pruef("Eine Sitzung laesst sich pruefen", bool(netz.sitzung_pruefen(tok)))
pruef("Eine erfundene nicht", not netz.sitzung_pruefen("tok-niemand"))

erst = netz.profil_schreiben(tok, {"fassung": 0, "werte": {"a": 1},
                                   "loadouts": [{"name": "EINS"}]})
pruef("Ein Profil laesst sich schreiben",
      erst and erst.daten["fassung"] == 1, str(erst.daten.get("fassung")))
alt = netz.profil_schreiben(tok, {"fassung": 0, "werte": {"a": 9},
                                  "loadouts": []})
pruef("Ein veralteter Stand wird auch hier abgelehnt", not alt, alt.fehler)
pruef("Und der neue Stand kommt mit",
      alt.daten.get("fassung") == 1, str(alt.daten))

# Der eigentliche Punkt: ein Aussetzer nach dem Schreiben.
# `konto` ist die eigene Kennung, nicht irgendein Platzhalter: der
# Server laesst seit dem Zeilenschutz nichts anderes durch, und der
# Spielcode setzt es in konto.py genauso.
zeile = {"partie": "p1", "konto": wer, "gespielt": 1,
         "modus": "pvp", "werte": {"abschuesse": 3}}
server.aussetzen = 1
erster = netz.gefechte_senden(tok, [zeile])
pruef("Ein Aussetzer wird als Fehler gemeldet, nicht verschluckt",
      not erster, erster.fehler)
pruef("Geschrieben hat der Server trotzdem", len(server.gefechte) == 1)
zweiter = netz.gefechte_senden(tok, [zeile])
pruef("Der Wiederholungsversuch geht durch", bool(zweiter), zweiter.fehler)
pruef("Und die Runde steht genau einmal da", len(server.gefechte) == 1,
      "%d Zeilen" % len(server.gefechte))
gelesen = netz.gefechte_lesen(tok)
pruef("Sie laesst sich wieder lesen",
      gelesen and len(gelesen.daten["gefechte"]) == 1)

# Und dasselbe durch das ganze Konto hindurch, mit Aussetzer in der Mitte.
print("\n-- Konto gegen den Server, mit Aussetzer --")
ordner_n = frischer_ordner("netzkonto")
kn = konto_modul.Konto(ablage_=netz, ordner=ordner_n, mit_faden=False)
kn.anmelden("Meister", "geheim12345")
pruef("Angemeldet ueber den Server", kn.angemeldet, kn.fehler)
pruef("Das Konto weiss, dass es am Server haengt", kn.mit_server)
kn.runde_eintragen({"modus": "pvp", "werte": {"abschuesse": 7, "tode": 2}})
server.aussetzen = 1
kn._ruhe = 0.0
kn.abgleichen()
pruef("Nach einem Aussetzer bleibt die Runde offen",
      len(kn.journal.offen()) == 1)
pruef("Und die Anzeige stimmt trotzdem sofort",
      kn.uebersicht()["abschuesse"] == 7)
kn._ruhe = 0.0
kn.abgleichen()
pruef("Der naechste Versuch hakt sie ab", len(kn.journal.offen()) == 0)
# Nur die Partien dieses Kontos zaehlen - die Zeile "p1" weiter oben
# wurde von Hand geschickt und gehoert nicht zum Journal.
meine = {str(e["partie"]) for e in kn.journal.eintraege}
eigene = [z for (p, k), z in server.gefechte.items()
          if k == kn.kennung and p in meine]
pruef("Beim Server steht sie einmal", len(eigene) == 1,
      "%d Zeilen" % len(eigene))
pruef("Und mit den richtigen Zahlen",
      eigene and eigene[0]["werte"]["abschuesse"] == 7)
pruef("Das Merkzeichen des Journals geht nicht mit hoch",
      eigene and "abgeglichen" not in eigene[0])

# Nach einem Fehler wird nicht im Sekundentakt weitergefragt.
server.aussetzen = 1
kn.runde_eintragen({"modus": "pvp", "werte": {"abschuesse": 1}})
kn._ruhe = 0.0
kn.abgleichen()
pruef("Nach einem Fehler gibt es kurz Ruhe", kn._ruhe > 0.0)
pruef("Und in dieser Ruhe wird nicht gefragt", not kn.abgleichen())
kn.schritt(K.KONTO["ruhe_nach_fehler"] + 1.0)
pruef("Danach wieder", len(kn.journal.offen()) == 0,
      "%d offen" % len(kn.journal.offen()))
kn.schliessen()

# ── Seit 0.31: Version, Ende, Opfer ─────────────────────────────────
print("\n-- Version, Abbruch und Opfer (0.31) --")
kn2 = konto_modul.Konto(ablage_=netz, ordner=frischer_ordner("netzkonto31"),
                        mit_faden=False)
kn2.anmelden("Meister", "geheim12345")
kn2.runde_eintragen({"partie": "v31-a", "modus": "pvp", "version": K.VERSION,
                     "ende": "regulaer", "werte": {"abschuesse": 4, "runden": 1},
                     "opfer": [{"name": "ZWEI", "konto": "id-2", "anzahl": 4}]})
kn2.runde_eintragen({"partie": "v31-b", "modus": "pvp", "version": K.VERSION,
                     "ende": "abgebrochen",
                     "werte": {"abschuesse": 2, "runden": 0, "abgebrochen": 1}})
# Eine Zeile wie vor 0.31: ohne die neuen Felder. Im selben Paket.
kn2.runde_eintragen({"partie": "v31-alt", "modus": "pve",
                     "werte": {"abschuesse": 1, "runden": 1}})
kn2._ruhe = 0.0
kn2.abgleichen()
pruef("Alle drei gehen hoch, auch die alte im selben Paket",
      len(kn2.journal.offen()) == 0, kn2.fehler)
z31 = server.gefechte.get(("v31-a", kn2.kennung), {})
pruef("Mit Version, Ende und Opfern",
      z31.get("version") == K.VERSION and z31.get("ende") == "regulaer"
      and z31.get("opfer") == [{"name": "ZWEI", "konto": "id-2", "anzahl": 4}],
      str(z31))
z_alt = server.gefechte.get(("v31-alt", kn2.kennung), {})
pruef("Die alte bekommt leere Version und 'regulaer'",
      z_alt.get("version") == "" and z_alt.get("ende") == "regulaer"
      and z_alt.get("opfer") == [], str(z_alt))
u31 = kn2.uebersicht()
pruef("Die Uebersicht laesst den Abbruch weg und zaehlt ihn",
      u31["abschuesse"] == 5 and u31["runden"] == 2 and u31["abgebrochen"] == 1,
      str({k: u31[k] for k in ("abschuesse", "runden", "abgebrochen")}))
pruef("Mit Abbruechen auf Wunsch",
      kn2.journal.summe(abgebrochene=True)["abschuesse"] == 7)
pruef("Nur eine Version: die alte Zeile ohne Version faellt heraus",
      kn2.journal.summe(version=K.VERSION)["abschuesse"] == 4)
alt_abbruch = {"partie": "x", "werte": {"abgebrochen": 1}}
pruef("Ein Abbruch ohne Spalte 'ende' wird an den Werten erkannt",
      konto_modul.Journal.abgebrochen(alt_abbruch)
      and not konto_modul.Journal.abgebrochen({"partie": "y", "werte": {}}))
pruef("Die Versionen, neueste vorn",
      kn2.journal.versionen() == [K.VERSION])


class ServerVor031(FalscherServer):
    """Ein Server, auf dem 5.7 noch nicht lief: die Spalten fehlen.

    Antwortet genau so, wie PostgREST es tut - mit PGRST204 und dem
    Namen der Spalte.
    """

    def _bearbeiten(self, methode, weg, koerper, token):
        if "/rest/v1/gefecht" in weg and methode == "POST":
            for zeile in koerper:
                for spalte in ("version", "ende", "opfer"):
                    if spalte in zeile:
                        return {"code": "PGRST204",
                                "message": "Could not find the '%s' column of "
                                           "'gefecht' in the schema cache" % spalte}, 400
        return super()._bearbeiten(methode, weg, koerper, token)


alt_server = ServerVor031()
urllib.request.urlopen = alt_server
netz_alt = ablage.NetzAblage(url="https://test.supabase.co", schluessel="anon")
a31 = netz_alt.anlegen("Altserver", "geheim12345")
tok31 = a31.daten["sitzung"]
r31 = netz_alt.gefechte_senden(tok31, [{
    "partie": "alt-1", "konto": a31.daten["kennung"], "modus": "pvp",
    "version": K.VERSION, "ende": "abgebrochen",
    "werte": {"abschuesse": 2, "abgebrochen": 1}, "opfer": []}])
pruef("Ohne die neuen Spalten geht die Runde trotzdem hoch", bool(r31),
      r31.fehler)
z_a = alt_server.gefechte.get(("alt-1", a31.daten["kennung"]), {})
pruef("... ohne sie, aber der Abbruch steht noch in den Werten",
      "version" not in z_a and z_a.get("werte", {}).get("abgebrochen") == 1, str(z_a))
pruef("Und die Ablage merkt es sich fuer den Selbsttest", netz_alt.alte_tabelle)
pruef("Ein anderer Fehler loest den Rueckzug nicht aus",
      not ablage.NetzAblage._spalte_fehlt("NEW ROW VIOLATES ROW-LEVEL SECURITY")
      and ablage.NetzAblage._spalte_fehlt(
          "COULD NOT FIND THE 'OPFER' COLUMN OF 'GEFECHT' IN THE SCHEMA CACHE"))
urllib.request.urlopen = server

# Beim Schliessen des Fensters: was offen ist, sofort hoch (core._fenster_zu).
kn2.runde_eintragen({"partie": "v31-zu", "modus": "pvp", "version": K.VERSION,
                     "ende": "abgebrochen", "werte": {"abgebrochen": 1}})
server.aussetzen = 1
pruef("Klappt es beim Schliessen nicht, bleibt die Runde im Journal",
      not kn2.hochladen_vor_ende() and len(kn2.journal.offen()) == 1)
pruef("Sonst geht sie sofort hoch, ohne Faden und ohne Takt",
      kn2.hochladen_vor_ende() and len(kn2.journal.offen()) == 0
      and ("v31-zu", kn2.kennung) in server.gefechte)
pruef("Den Namen ADMIN bekommt kein Spieler (KONTO.md 5.8)",
      ablage.name_pruefen("Admin") == "NAME VORBEHALTEN"
      and ablage.name_pruefen("Admiral") == ""
      and not ablage.LokaleAblage(ordner=frischer_ordner("admin31")).anlegen("admin", "geheim12345"))
# Jemand anders hat das Profil zwischendurch geschrieben (der ADMIN, ein
# zweiter Rechner). Dann gilt dessen Stand, und die eigenen Werte werden
# darueber gelegt. Dieser Zweig stuerzte unter Python 3.8 ab - `dict | dict`
# gibt es dort nicht - und war bis dahin nie durchlaufen worden.
kn2.werte = {"bildschirm_ruckeln": 40}
kn2.profil_sichern()
fremd31 = server.profile[kn2.kennung]
server.profile[kn2.kennung] = {"fassung": int(fremd31["fassung"]) + 1,
                               "werte": {"aufloesung": "2x", "bildschirm_ruckeln": 99},
                               "loadouts": fremd31["loadouts"]}
kn2.werte = {"bildschirm_ruckeln": 10}
try:
    kn2.profil_sichern()
    zusammen = kn2.werte
except TypeError as fehler:
    zusammen = {"fehler": str(fehler)}
pruef("Ein neuerer Stand auf dem Server wird zusammengefuehrt, ohne Absturz",
      zusammen.get("aufloesung") == "2x", str(zusammen))
pruef("... und die eigenen Werte gewinnen dabei",
      zusammen.get("bildschirm_ruckeln") == 10, str(zusammen))

# Das Spiel laeuft auch unter Python 3.8 (gemeldet: 3.8.8 unter Windows).
# Syntax, die es dort nicht gibt, faellt hier auf; was erst beim Laufen
# scheitert (wie `dict | dict`), finden nur die Tests selbst unter 3.8.
import ast as _ast
WURZEL = Path(__file__).resolve().parent.parent
_zu_neu = []
for _datei in sorted((WURZEL / "dustfront").glob("*.py")) + sorted(WURZEL.glob("*.py")):
    try:
        _ast.parse(_datei.read_text(encoding="utf-8"), feature_version=(3, 8))
    except SyntaxError as fehler:
        _zu_neu.append("%s:%s" % (_datei.name, fehler.lineno))
pruef("Aller Quelltext ist gueltiges Python 3.8", not _zu_neu, ", ".join(_zu_neu))

lokal31 = konto_modul.Konto(ordner=frischer_ordner("lokal31"), mit_faden=False)
pruef("Ohne Server gibt es nichts hochzuladen", not lokal31.hochladen_vor_ende())
kn2.schliessen()

# ─────────────────────────────────────────────────────────────────────
# Der Selbsttest --konto server.
#
# Er ist das Werkzeug, mit dem ein frisch aufgesetztes Supabase-Projekt
# abgenommen wird. Also muss er selbst geprueft sein, und zwar in beide
# Richtungen: er muss ein gutes Projekt durchwinken **und** ein kaputtes
# durchfallen lassen. Ein Selbsttest, der immer "in Ordnung" sagt, ist
# schlimmer als keiner.
print("\n-- Der Selbsttest fuer den Server --")
from dustfront import main as main_modul

def _wert_aus(paare):
    return lambda name, vorgabe="": paare.get(name, vorgabe)

class GuterZugang(ablage.NetzAblage):
    def __init__(self, *a, **k):
        super().__init__(url="https://test.supabase.co", schluessel="anon")

_echte_netzablage = ablage.NetzAblage
ablage.NetzAblage = GuterZugang
_rueck = main_modul.konto_server_pruefen(ablage, _wert_aus({}))
pruef("Der Selbsttest winkt ein heiles Projekt durch", _rueck == 0,
      "Rueckgabe %d" % _rueck)

# Und jetzt dasselbe mit einem Server, dem der eindeutige Index fehlt -
# der eine Fehler, der im Betrieb niemandem auffaellt und trotzdem alle
# Zahlen verdirbt. Der Selbsttest muss ihn finden.
class ServerOhneIndex(FalscherServer):
    """Genau ein Mangel: kein eindeutiger Index. Alles andere heil.

    Das ist Absicht. Wer hier mehr kaputtmacht, prueft nicht mehr, ob
    der Selbsttest *diesen* Mangel findet, sondern nur noch, ob er
    irgendetwas findet.
    """

    def _bearbeiten(self, methode, weg, koerper, token):
        if "/rest/v1/gefecht" in weg and methode == "POST":
            for zeile in koerper:
                if str(zeile.get("konto") or token[4:]) != token[4:]:
                    return {"message": "new row violates row-level security"
                                       " policy for table \"gefecht\""}, 403
                # kein setdefault: jede Sendung haengt eine Zeile an
                self.gefechte[(str(zeile.get("partie")),
                               token[4:], len(self.gefechte))] = zeile
            return {}, 201
        if "/rest/v1/gefecht" in weg and methode == "GET":
            return [z for s, z in self.gefechte.items()
                    if s[1] == token[4:]], 200
        return super()._bearbeiten(methode, weg, koerper, token)

urllib.request.urlopen = ServerOhneIndex()
_rueck = main_modul.konto_server_pruefen(ablage, _wert_aus({}))
pruef("Und laesst ein Projekt ohne Doppelschutz durchfallen", _rueck == 1,
      "Rueckgabe %d" % _rueck)

ablage.NetzAblage = _echte_netzablage
urllib.request.urlopen = echt_urlopen

# Ohne eingetragenen Server sagt er das und faellt nicht um.
#
# **Der Zugang muss dafuer wirklich weg.** Seit in SERVER ein echtes
# Projekt steht, wuerde dieser Aufruf sonst hinausgehen und dort ein
# Wegwerfkonto anlegen - eine Testreihe, die das Netz anfasst, ist keine
# Testreihe mehr. Genau das ist hier einmal passiert.
_zugang_vorher = dict(ablage.SERVER)
ablage.SERVER.update(url="", schluessel="")
pruef("Ohne Zugang sagt der Selbsttest das",
      main_modul.konto_server_pruefen(ablage, _wert_aus({})) == 1)
ablage.SERVER.clear()
ablage.SERVER.update(_zugang_vorher)

# ══════════════════════════════════════════════════ Die Kontoseite
#
# KONTO.html wird erzeugt, nicht getippt. Geprueft wird darum zweierlei:
# dass das Erzeugen geht, und dass die **eingecheckte** Datei noch zu
# dem passt, woraus sie erzeugt wurde. Ohne das Zweite faellt niemandem
# auf, wenn jemand eine Waffe hinzufuegt und die Seite sie nicht kennt -
# bis sich jemand wundert, warum sie fehlt.
print("\n-- Die Kontoseite --")
import werkzeug_kontoseite as WKS

_seite = Path(arbeitsordner) / "KONTO.html"
WKS.schreiben(_seite)
_text = _seite.read_text(encoding="utf-8")
pruef("Die Kontoseite laesst sich erzeugen", _seite.stat().st_size > 20000,
      "%d Bytes" % _seite.stat().st_size)
pruef("Der Platzhalter ist ersetzt", "/*DATEN*/" not in _text)

# Die Daten aus der Seite herausschneiden und wirklich lesen. Ein Test,
# der nur nach Zeichenketten sucht, uebersieht genau die Faelle, um die
# es geht - etwa ein Feld, das statt eines Namens ein ganzes Objekt
# enthaelt (so geschehen bei den Spielarten).
_roh = _text.split("const DATEN =\n", 1)[1].split("\n;", 1)[0]
_d = json.loads(_roh)

pruef("Der Zugang steht in der Seite",
      _d["server"]["url"] == ablage.SERVER["url"]
      and _d["server"]["schluessel"] == ablage.SERVER["schluessel"])
pruef("Jeder Wert aus K.WERTE ist darin",
      [w["schluessel"] for w in _d["werte"]] == [s for s, _n, _a in K.WERTE])
pruef("Jede Waffe ist darin, mit Namen und Bild",
      set(_d["waffen"]) == set(K.WAFFEN)
      and all(v["name"] and v["bild"].startswith("data:image/png;base64,")
              for v in _d["waffen"].values()))
# Seit 0.34.135 (gemeldet: neue Waffen lila, andere mit altem Bild): jedes
# Bild ist genau das der Hotbar, keines der lila Ersatz fuer "fehlt".
import base64 as _b64, io as _io
import pygame
from dustfront import art as _art  # noqa: F401
from dustfront.core import Bilder as _Bilder
from dustfront.main import asset_ordner as _asset
_bl = _Bilder(_asset())
def _gleich(uri, name):
    roh = pygame.image.load(_io.BytesIO(_b64.b64decode(uri.split(",", 1)[1])), "x.png")
    soll = _bl.bild(name).convert_alpha()
    return (roh.get_size() == soll.get_size()
            and pygame.image.tobytes(roh.convert_alpha(), "RGBA") == pygame.image.tobytes(soll, "RGBA"))
_anders = [w for w, v in _d["waffen"].items() if not _gleich(v["bild"], "waffe_" + w)]
pruef("Jedes Waffenbild ist das aus der Hotbar (keine lila Platzhalter, keine alten Bilder)",
      not _anders and not _bl.fehler, ", ".join(_anders[:8]))
# Genau der Fehler, der im Browser als "[object Object]" auffiel.
pruef("Die Spielarten sind Namen und keine ganzen Regelwerke",
      all(isinstance(v, str) and v for v in _d["modi"].values()),
      str(list(_d["modi"].values())[:3]))
pruef("Die Schrift ist vollstaendig mitgegangen",
      len(_d["schrift"]["zeichen"]) > 40 and _d["schrift"]["breite"] == 5)
pruef("Die Loadout-Regeln stimmen mit dem Spiel ueberein",
      _d["loadout"]["plaetze"] == K.LOADOUT["plaetze"]
      and _d["loadout"]["auswahl_waffen"] == list(K.LOADOUT["auswahl_waffen"]))
pruef("Nichts aus der Seite laedt eine Nachbardatei",
      "<script src" not in _text and "<link " not in _text
      and 'url("' not in _text)

# Und die Datei, die wirklich im Zweig liegt.
_echte = Path(__file__).resolve().parent.parent / "KONTO.html"
if _echte.is_file():
    pruef("Die eingecheckte KONTO.html ist auf dem Stand",
          _echte.read_text(encoding="utf-8") == _text,
          "sonst: python -m dustfront --kontoseite")
else:
    pruef("Die eingecheckte KONTO.html ist da", False, str(_echte))

# ══════════════════════════════════════════════════ Der Faden
print("\n-- Der Faden fuer das Netz --")
werk = konto_modul.Werk()
werk.auftrag("a", lambda: ablage.gut({"x": 1}))


def krachen():
    raise RuntimeError("absichtlich")


werk.auftrag("b", krachen)
import time as _t
for _ in range(200):
    fertig = werk.fertig()
    if len(fertig) >= 1:
        break
    _t.sleep(0.01)
gesammelt = list(fertig)
for _ in range(200):
    if len(gesammelt) >= 2:
        break
    gesammelt += werk.fertig()
    _t.sleep(0.01)
marken = {m for m, _e in gesammelt}
pruef("Ein Auftrag kommt zurueck", "a" in marken, str(marken))
pruef("Ein Auftrag, der kracht, auch - als Fehlantwort",
      any(m == "b" and not e for m, e in gesammelt), str(gesammelt))
werk.auftrag("c", lambda: ablage.gut({"x": 2}))
for _ in range(200):
    weiter = werk.fertig()
    if weiter:
        break
    _t.sleep(0.01)
pruef("Und der Faden lebt danach weiter", bool(weiter), str(weiter))
werk.schliessen()

# ══════════════════════════════════════════════════ Nichts Persoenliches
print("\n-- Was gespeichert wird --")
verboten = ("adresse", "ip", "email", "mail", "geraet", "hostname", "pfad",
            "benutzer", "uhrzeit")
schluessel = [s for s, _t, _a in K.WERTE]
pruef("Die Werteliste enthaelt nichts Persoenliches",
      not any(v in s for s in schluessel for v in verboten),
      ", ".join(schluessel[:4]) + " ...")
pruef("Jeder Wert hat eine Aufschrift und eine Art",
      all(len(e) == 3 and e[2] in ("summe", "bestes") for e in K.WERTE))
pruef("Die Schluessel kommen nicht doppelt vor",
      len(set(schluessel)) == len(schluessel))

# ══════════════════════════════════════════════════ Eine echte Runde
#
# Der Weg von Anfang bis Ende, ueber richtige Steckdosen: zwei Spieler,
# eine Runde, und danach genau **ein** Eintrag je Rechner - mit
# derselben Partiekennung. Das ist der Punkt, an dem sich entscheidet,
# ob die Zahlen zueinander passen.
print("\n-- Eine gespielte Runde, Gastgeber und Gast --")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame
pygame.init()
pygame.display.set_mode((64, 64))

from dustfront import netz
from dustfront.core import App
from dustfront.mehrspieler import Gefecht

app_w = App("W", headless=True)
app_g = App("G", headless=True)
abl_w = ablage.LokaleAblage(ordner=frischer_ordner("runde_w"))
abl_g = ablage.LokaleAblage(ordner=frischer_ordner("runde_g"))
app_w._konto = konto_modul.Konto(ablage_=abl_w,
                                 ordner=arbeitsordner / "runde_w",
                                 mit_faden=False)
app_g._konto = konto_modul.Konto(ablage_=abl_g,
                                 ordner=arbeitsordner / "runde_g",
                                 mit_faden=False)
app_w.konto.anlegen("Wirt", "geheim12345")
app_g.konto.anlegen("Gast", "geheim12345")

wirt_n = netz.Gastgeber(53901)
w = Gefecht(app_w, "WIRT", gastgeber=wirt_n, modus="pvp",
            ende_art="abschuesse", ende_wert=1, seed=99)
g = Gefecht(app_g, "BESUCH", gast=netz.Gast("127.0.0.1:53901"))
for _ in range(60):
    w.schritt(K.FIXED_DT)
    g.schritt(K.FIXED_DT)

wk = w.kaempfer[0]
gk = w.kaempfer[g.meine_nummer]
wk.pos.update(300, 300); wk.vorher.update(wk.pos)
gk.pos.update(360, 300); gk.vorher.update(gk.pos)
gk.unverwundbar = 0.0
# Geschossen wird von der Figur des Gastes: der Gastgeber ueberschreibt
# seine eigene Eingabe in jedem Schritt selbst, ein Gast kommt dagegen
# ueber _anwenden herein - genau wie im Spiel.
gk.waffe_waehlen(gk.waffen.index("sturm"))
wk.unverwundbar = 0.0
for _ in range(int(12.0 / K.FIXED_DT)):
    if w.vorbei:
        break
    w._anwenden(gk, {"will": [0, 0], "ziel": [wk.pos.x, wk.pos.y],
                     "feuert": True})
    gk.magazin["sturm"] = 999
    wk.unverwundbar = 0.0
    w.schritt(K.FIXED_DT)
    g.schritt(K.FIXED_DT)
for _ in range(20):
    w.schritt(K.FIXED_DT)
    g.schritt(K.FIXED_DT)

pruef("Die Runde ist zu Ende", w.vorbei and g.vorbei)
pruef("Der Gastgeber hat eine Partiekennung vergeben", bool(w.partie), w.partie)
pruef("Und der Gast hat dieselbe", g.partie == w.partie,
      "%r gegen %r" % (g.partie, w.partie))
wj = app_w.konto.journal.eintraege
gj = app_g.konto.journal.eintraege
pruef("Beim Gastgeber steht genau ein Eintrag", len(wj) == 1,
      "%d Eintraege" % len(wj))
pruef("Beim Gast auch", len(gj) == 1, "%d Eintraege" % len(gj))
if wj and gj:
    pruef("Und beide unter derselben Partie",
          wj[0]["partie"] == gj[0]["partie"] == w.partie)
    pruef("Der Gast hat die Abschuesse",
          gj[0]["werte"]["abschuesse"] >= 1,
          str(gj[0]["werte"]["abschuesse"]))
    pruef("Der Gastgeber die Tode", wj[0]["werte"]["tode"] >= 1,
          str(wj[0]["werte"]["tode"]))
    pruef("Schuesse und Treffer wurden gezaehlt",
          gj[0]["werte"].get("schuesse", 0) > 0
          and gj[0]["werte"].get("treffer", 0) > 0,
          "%s Schuesse, %s Treffer" % (gj[0]["werte"].get("schuesse"),
                                       gj[0]["werte"].get("treffer")))
    pruef("Und getrennt je Waffe",
          gj[0]["waffen"].get("sturm", {}).get("schuesse", 0) > 0,
          str(gj[0]["waffen"]))
    pruef("Der Schaden auch",
          gj[0]["werte"].get("schaden", 0) > 0
          and wj[0]["werte"].get("schaden_ein", 0) > 0,
          "%s gemacht, %s eingesteckt" % (gj[0]["werte"].get("schaden"),
                                          wj[0]["werte"].get("schaden_ein")))
    pruef("Die Runde selbst zaehlt einmal",
          wj[0]["werte"]["runden"] == 1 and wj[0]["werte"]["spielzeit"] > 0,
          "%.1f s" % wj[0]["werte"]["spielzeit"])
    pruef("Jeder hat nur seine eigenen Zahlen",
          wj[0]["werte"].get("schuesse", 0) == 0,
          str(wj[0]["werte"].get("schuesse")))

# ── Loadouts im Gefecht ──────────────────────────────────────────────
print("\n-- Loadouts im Gefecht --")
app_w.konto.loadout_setzen(0, {"name": "SCHARF", "klasse": "scharfschuetze",
                               "waffen": ["scharf", "revolver"], "wuerfe": ["rauch"]})
app_w.konto.loadout_waehlen(0)
app_g.konto.loadout_setzen(0, {"name": "STURM", "waffen": ["sturm", "repetierer"],
                               "wuerfe": ["granate"]})
app_g.konto.loadout_waehlen(0)

wirt2 = netz.Gastgeber(53902)
w2 = Gefecht(app_w, "WIRT", gastgeber=wirt2, modus="pvp", seed=7,
             loadouts="eigenes")
g2 = Gefecht(app_g, "BESUCH", gast=netz.Gast("127.0.0.1:53902"))
for _ in range(60):
    w2.schritt(K.FIXED_DT)
    g2.schritt(K.FIXED_DT)
pruef("Der Gastgeber spielt mit Loadouts", w2.mit_loadouts)
pruef("Und der Gast erfaehrt es", g2.mit_loadouts)
pruef("Der Gastgeber traegt sein eigenes",
      w2.kaempfer[0].waffen == ["scharf", "revolver", "rauch"],
      str(w2.kaempfer[0].waffen))
gast_k2 = w2.kaempfer.get(g2.meine_nummer)
pruef("Und der Gast das, das er angemeldet hat",
      gast_k2 is not None
      and gast_k2.waffen == ["sturm", "repetierer", "granate"],
      str(gast_k2.waffen if gast_k2 else None))
pruef("Munition und Magazin gelten fuer genau diese Waffen",
      gast_k2 is not None
      and set(gast_k2.magazin) == set(gast_k2.waffen)
      and set(gast_k2.vorrat) == set(gast_k2.waffen))
pruef("Das Brecheisen bleibt ausserhalb und damit immer da",
      K.NAHKAMPF["waffe"] not in w2.kaempfer[0].waffen
      and bool(w2.kaempfer[0].nahkampf()))
w2.verlassen(); g2.verlassen()

wirt3 = netz.Gastgeber(53903)
w3 = Gefecht(app_w, "WIRT", gastgeber=wirt3, modus="pvp", seed=7)
# Seit 0.34.85 wirklich alles (K.ALLES_GRUPPEN), nicht mehr die zehn aus HOTBAR.
pruef("Ohne Loadout-Regel hat jeder alles",
      w3.kaempfer[0].waffen == K.alles_waffen(), str(w3.kaempfer[0].waffen))
w3.verlassen()

# Und nochmal: eine zweite Endmeldung darf nichts verdoppeln.
w._runde_buchen()
g._runde_buchen()
pruef("Eine zweite Endmeldung traegt nichts nach",
      len(app_w.konto.journal.eintraege) == 1
      and len(app_g.konto.journal.eintraege) == 1)
app_w.konto.abgleichen()
app_g.konto.abgleichen()
pruef("Beide Journale sind abgeglichen",
      not app_w.konto.journal.offen() and not app_g.konto.journal.offen())
w.verlassen(); g.verlassen()
app_w.konto.schliessen(); app_g.konto.schliessen()
pygame.quit()

# ══════════════════════════════════════════════════ Zertifikate
# Gemeldet aus einem Kliniknetz: CERTIFICATE_VERIFY_FAILED beim Anmelden,
# waehrend Firefox dieselbe Adresse oeffnete. Nachgestellt mit einem
# eigenen HTTPS-Server, dessen Zertifikat von einer eigenen Wurzel
# unterschrieben ist - genau wie bei einer Firewall, die mitliest.
print("\n-- Zertifikate --")
import ssl as _ssl
import subprocess as _sp
import threading as _th
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from dustfront.font import Schrift as _Schrift

pruef("Runde Klammern werden eckig - die Schrift hat keine runden",
      _Schrift.vorbereiten("(SSL)") == "[SSL]")
k_tls = ablage.tls_kontext(neu=True)
pruef("Die strenge Pruefung von Python 3.13 ist zurueckgenommen",
      not (k_tls.verify_flags & getattr(_ssl, "VERIFY_X509_STRICT", 0)))
pruef("Geprueft wird trotzdem, und zwar mit Namen",
      k_tls.verify_mode == _ssl.CERT_REQUIRED and k_tls.check_hostname)
pruef("Die mitgelieferten Wurzeln werden geladen",
      any(p.name == "zertifikate.pem" and p.parent.name == "dustfront"
          for p in ablage.zertifikat_dateien()))
mitgeliefert = _ssl.create_default_context(
    cafile=str(Path(ablage.__file__).with_name("zertifikate.pem")))
pruef("Und es sind die erwarteten", mitgeliefert.cert_store_stats()["x509_ca"] >= 15,
      str(mitgeliefert.cert_store_stats()))

zert = frischer_ordner("zertifikate")
def openssl(*argumente):
    return _sp.run(["openssl", *argumente], cwd=zert, capture_output=True).returncode == 0
hat_openssl = shutil.which("openssl") is not None and openssl(
    "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2",
    "-keyout", "wurzel.key", "-out", "wurzel.pem",
    "-subj", "/O=Testnetz/CN=DUSTFRONT TESTNETZ WURZEL",
    "-addext", "basicConstraints=critical,CA:TRUE",
    "-addext", "keyUsage=critical,keyCertSign,cRLSign")
if hat_openssl:
    (zert / "san.ext").write_text("subjectAltName=IP:127.0.0.1\n")
    hat_openssl = (openssl("req", "-newkey", "rsa:2048", "-nodes", "-keyout", "server.key",
                           "-out", "server.csr", "-subj", "/CN=127.0.0.1")
                   and openssl("x509", "-req", "-in", "server.csr", "-CA", "wurzel.pem",
                               "-CAkey", "wurzel.key", "-CAcreateserial", "-days", "2",
                               "-extfile", "san.ext", "-out", "server.pem"))
if not hat_openssl:
    print("  --  openssl fehlt - der Teil mit dem eigenen Server wird uebersprungen")
else:
    anfragen = []

    class _Antwort(BaseHTTPRequestHandler):
        def do_GET(self):
            anfragen.append(self.path)
            roh = b'[{"name":"","fassung":0,"werte":{},"loadouts":[]}]'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(roh)))
            self.end_headers()
            self.wfile.write(roh)
        def log_message(self, *a):
            pass
    https = ThreadingHTTPServer(("127.0.0.1", 0), _Antwort)
    sk = _ssl.SSLContext(_ssl.PROTOCOL_TLS_SERVER)
    sk.load_cert_chain(str(zert / "server.pem"), str(zert / "server.key"))
    https.socket = sk.wrap_socket(https.socket, server_side=True)
    _th.Thread(target=https.serve_forever, daemon=True).start()
    adresse = "https://127.0.0.1:%d" % https.server_address[1]
    fremd = ablage.NetzAblage(url=adresse, schluessel="test")

    a = fremd.profil_lesen("marke")
    pruef("Eine unbekannte Wurzel wird abgelehnt - nicht stillschweigend angenommen",
          not a and a.fehler.startswith("ZERTIFIKAT UNBEKANNT"), a.fehler)
    pruef("Die Meldung passt in die Anzeige und sagt, wo es weitergeht",
          len(a.fehler) <= 40 and "KONTO.MD 9" in a.fehler, "%d Zeichen" % len(a.fehler))
    aussteller = ablage.zertifikat_aussteller(adresse)
    pruef("Der Selbsttest kann sagen, wer das Zertifikat ausgestellt hat",
          "DUSTFRONT TESTNETZ WURZEL" in aussteller, aussteller)

    pruef("Die Anmeldetafel erfaehrt Grund und Aussteller",
          "DUSTFRONT TESTNETZ WURZEL" in ablage.TLS_STAND.get("aussteller", "")
          and ablage.TLS_STAND.get("grund"), str(ablage.TLS_STAND))
    pruef("Und nichts ist beim Server angekommen", not anfragen, str(anfragen))

    # Unter Windows fragt das Spiel Windows, wenn OpenSSL ablehnt
    # (windows_tls.py). Windows selbst gibt es hier nicht - ersetzt wird
    # nur seine Antwort; Handschlag, Kette, Ablehnen laufen echt.
    from dustfront import windows_tls as WT
    pruef("Ohne Windows heisst die Antwort nein", WT.pruefen([b"x"], "a") != 0)
    import ctypes as _ct
    pruef("Die Strukturen haben die Groessen aus wincrypt.h (64 Bit)",
          _ct.sizeof(_ct.c_void_p) != 8 or
          [_ct.sizeof(s) for s in (WT.CERT_CHAIN_PARA, WT.SSL_EXTRA_CERT_CHAIN_POLICY_PARA,
                                   WT.CERT_CHAIN_POLICY_PARA, WT.CERT_CHAIN_POLICY_STATUS)]
          == [32, 24, 16, 24])
    gefragt = []
    alt_v, alt_p = WT.verfuegbar, WT.pruefen
    WT.verfuegbar = lambda: True
    try:
        WT.pruefen = lambda kette, name: (gefragt.append((kette, name)), 0x800B0109)[1]
        d = fremd.profil_lesen("marke")
        pruef("Sagt Windows nein, bleibt es nein",
              not d and d.fehler == "ZERTIFIKAT WINDOWS LEHNT AB [KONTO.MD 9]", d.fehler)
        pruef("Mit dem Grund von Windows", ablage.TLS_STAND.get("grund") == "WURZEL UNBEKANNT",
              str(ablage.TLS_STAND))
        pruef("Und auch dann ist nichts beim Server angekommen", not anfragen, str(anfragen))
        server_der = _ssl.PEM_cert_to_DER_cert((zert / "server.pem").read_text())
        pruef("Windows bekommt das Zertifikat des Servers und seinen Namen",
              gefragt and gefragt[-1][0][0] == server_der and gefragt[-1][1] == "127.0.0.1")
        WT.pruefen = lambda kette, name: 0
        e = fremd.profil_lesen("marke")
        pruef("Sagt Windows ja, geht die Anmeldung durch", bool(e), e.fehler)
        pruef("Danach wird gleich Windows gefragt", ablage._windows_zuerst)
        WT.pruefen = lambda kette, name: -1
        f = fremd.profil_lesen("marke")
        pruef("Kann Windows nicht antworten, heisst das nein", not f, f.fehler)
    finally:
        WT.verfuegbar, WT.pruefen = alt_v, alt_p
        ablage._windows_zuerst = False

    # Die Wurzel des Netzes in den Benutzerordner - und es geht.
    eigene = zert / "benutzer"
    eigene.mkdir()
    shutil.copy(zert / "wurzel.pem", eigene / ablage.ZERTIFIKAT_DATEI)
    alt_datei = ablage.pfade.datei
    ablage.pfade.datei = lambda name: eigene / name
    try:
        ablage.tls_kontext(neu=True)
        b = fremd.profil_lesen("marke")
        pruef("Mit zertifikate.pem im Benutzerordner geht die Verbindung",
              bool(b), b.fehler)
        # Und nur fuer den Namen, fuer den das Zertifikat ausgestellt ist.
        anders = ablage.NetzAblage(url=adresse.replace("127.0.0.1", "localhost"),
                                   schluessel="test")
        c = anders.profil_lesen("marke")
        pruef("Der Name wird trotzdem geprueft", not c and "ZERTIFIKAT" in c.fehler,
              c.fehler)
        (eigene / ablage.ZERTIFIKAT_DATEI).write_text("kaputt")
        ablage.tls_kontext(neu=True)
        pruef("Eine kaputte zertifikate.pem haelt nichts auf",
              not fremd.profil_lesen("marke"))
    finally:
        ablage.pfade.datei = alt_datei
        ablage.tls_kontext(neu=True)
        https.shutdown()

# ══════════════════════════════════════════════════════════════════
print("\n-- 0.34.253: Die Anmeldung laeuft nicht mehr nach einer Stunde ab --")
import base64 as _b64
import time


def marke_bauen(ab, bis, wer="id-1"):
    teil = _b64.urlsafe_b64encode(json.dumps({"iat": ab, "exp": bis, "sub": wer}).encode()).decode().rstrip("=")
    return "kopf.%s.siegel" % teil


class Erneuerer:
    """Nur, was fuer das Erneuern zaehlt: jede Marke geht genau einmal."""
    art = "netz"

    def __init__(self):
        self.gueltig, self.rufe, self.netz_weg, self.dauer = "ern-0", [], False, 3600

    def erneuern(self, marke):
        self.rufe.append(marke)
        if self.netz_weg:
            return ablage.schlecht("SERVER NICHT ERREICHBAR (WEG)")
        if marke != self.gueltig:
            return ablage.schlecht("INVALID REFRESH TOKEN: ALREADY USED")
        self.gueltig = "ern-%d" % len(self.rufe)
        jetzt = int(time.time())
        return ablage.gut({"kennung": "id-1", "name": "", "erneuern": self.gueltig,
                           "sitzung": marke_bauen(jetzt, jetzt + self.dauer)})

    def kosmetik_lesen(self, sitzung):
        return ablage.gut({"ton": "", "bild": ""})


def erneuer_konto(ordner, ab=-7200, bis=-3600, server=None):
    ordner.mkdir(parents=True, exist_ok=True)
    jetzt = int(time.time())
    (ordner / konto_modul.SITZUNG_DATEI).write_text(json.dumps({
        "art": "netz", "kennung": "id-1", "name": "MEISTER",
        "sitzung": marke_bauen(jetzt + ab, jetzt + bis), "erneuern": "ern-0"}), encoding="utf-8")
    server = server or Erneuerer()
    return konto_modul.Konto(ablage_=server, ordner=ordner, mit_faden=False), server


k_, s_ = erneuer_konto(arbeitsordner / "ern1")
alt_ = k_.sitzung
k_.schritt(0.1)
pruef("Eine abgelaufene Anmeldung von der Platte wird erneuert, der Name bleibt",
      k_.sitzung != alt_ and k_.erneuern_marke == "ern-1" and k_.name == "MEISTER" and not k_.fehler, k_.fehler)
pruef("... und steht gleich auf der Platte",
      json.loads((arbeitsordner / "ern1" / konto_modul.SITZUNG_DATEI).read_text())["erneuern"] == "ern-1")
for _ in range(100):
    k_.schritt(1.0)
pruef("... und danach ist Ruhe", len(s_.rufe) == 1, str(s_.rufe))
k_.abgelaufen("JWT EXPIRED")
k_.schritt(0.1)
pruef("Sagt der Server JWT EXPIRED, wird auch vor der Zeit erneuert", len(s_.rufe) == 2 and not k_.marke_kommt)
k_, s_ = erneuer_konto(arbeitsordner / "ern2", 0, 3600)
k_.schritt(0.1)
pruef("Eine frische Marke bleibt", s_.rufe == [])
k_, s_ = erneuer_konto(arbeitsordner / "ern3")
s_.netz_weg = True
k_.schritt(0.1)
k_.schritt(0.1)
pruef("Ohne Netz: ein Versuch, dann Pause, angemeldet bleibt man", len(s_.rufe) == 1 and k_.angemeldet)
s_.netz_weg = False
k_.schritt(K.KONTO["ruhe_nach_fehler"] + 1)
pruef("... und spaeter klappt es", k_.erneuern_marke == "ern-2", k_.erneuern_marke)
# Zwei Spiele auf einem Rechner teilen sich die Datei.
k_, s_ = erneuer_konto(arbeitsordner / "ern4")
zwei_ = konto_modul.Konto(ablage_=s_, ordner=arbeitsordner / "ern4", mit_faden=False)
k_.schritt(0.1)
zwei_.schritt(0.1)
pruef("Zwei Spiele zugleich: das zweite nimmt die neue Marke, statt die alte noch einmal zu schicken",
      len(s_.rufe) == 1 and zwei_.sitzung == k_.sitzung, str(s_.rufe))
k_, s_ = erneuer_konto(arbeitsordner / "ern5")
zwei_ = konto_modul.Konto(ablage_=s_, ordner=arbeitsordner / "ern5", mit_faden=False)
k_.schritt(0.1)
zwei_.sitzung_speichern()
pruef("... und schreibt die alte nicht ueber die neue",
      json.loads((arbeitsordner / "ern5" / konto_modul.SITZUNG_DATEI).read_text())["erneuern"] == "ern-1")
k_, s_ = erneuer_konto(arbeitsordner / "ern6")
s_.gueltig = "eine andere"
k_.schritt(0.1)
k_.schritt(100.0)
pruef("Nimmt der Server sie nicht mehr: einmal fragen, dann ein klarer Satz",
      len(s_.rufe) == 1 and "MELDE DICH NEU AN" in k_.fehler and k_.angemeldet, k_.fehler)

shutil.rmtree(arbeitsordner, ignore_errors=True)
print()
print("FEHLER:", fails or "keine")
