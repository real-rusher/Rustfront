"""
DUSTFRONT - Dateien pruefen
===========================

Prueft, ob jede Datei des Spiels noch so ist, wie sie auf GitHub liegt, und
holt fehlende oder beschaedigte Dateien neu - wie "Integritaet der
Spieldateien ueberpruefen" bei Steam (seit 0.34.219, gewuenscht: "file
verification wie bei Steam, als eigene Datei, die man ausfuehren kann").
Gestartet wird es mit `DATEIEN_PRUEFEN.bat` (Windows) oder
`DATEIEN_PRUEFEN.command` (macOS, Linux), oder von Hand:

    python dateien_pruefen.py               # pruefen, dann fragen, ob reparieren
    python dateien_pruefen.py --ja          # ohne Frage reparieren
    python dateien_pruefen.py --nur-pruefen # nur sagen, was nicht stimmt
    python dateien_pruefen.py --mit-assets  # auch geaenderte Dateien in assets/ zuruecksetzen

Was es tut:

1. Es sucht den Stand, gegen den es vergleicht: den Commit, den das letzte
   AKTUALISIEREN eingespielt hat (`.aktualisieren_liste.json`), sonst den
   neuesten auf GitHub - aber nur, wenn dessen Version die eigene ist. Ist
   die eigene aelter, bietet es AKTUALISIEREN an (das ersetzt ohnehin jede
   Datei, die nicht stimmt).
2. Es holt von GitHub die Liste aller Dateien dieses Stands mit ihren
   Pruefsummen (eine Anfrage) und rechnet fuer jede Datei hier dieselbe
   Pruefsumme aus (die von git: SHA-1 ueber "blob <Laenge>\\0<Inhalt>").
3. Fehlende und beschaedigte Dateien laedt es einzeln neu, prueft die
   Pruefsumme des Geladenen und legt sie erst dann an ihren Platz.

Was bleibt, wie es ist:

* Einstellungen, Konten, Spielstaende, `daten/`, `portable.txt` - wie beim
  Aktualisieren (die Liste `GESCHUETZT` in aktualisieren.py).
* Dateien, die nicht zum Spiel gehoeren (selbst hinzugefuegte): die zaehlt
  es nicht einmal, wie Steam.
* Geaenderte Dateien in `assets/`: die sind vielleicht mit Absicht eigene
  (assets/LIESMICH.md). Sie werden nur genannt; zurueckgesetzt nur mit
  `--mit-assets`. Fehlt eine, kommt sie wieder.
* Ein Ordner mit `.git`: dort sagt `git status` dasselbe, genauer.

Es braucht nur Python und aktualisieren.py daneben.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# Bewusst nicht in dustfront/config.py, aus demselben Grund wie bei
# aktualisieren.py: es muss auch laufen, wenn das Spiel kaputt ist.
PRUEFEN = dict(
    commit_url="https://api.github.com/repos/{repo}/commits/{zweig}",
    baum_url="https://api.github.com/repos/{repo}/git/trees/{stand}?recursive=1",
    roh_url="https://raw.githubusercontent.com/{repo}/{stand}/{pfad}",
    # Diese Dateien liegen bei GitHub mit LF, im Download mit CRLF
    # (.gitattributes: *.bat eol=crlf). Beim Vergleichen zaehlt beides, beim
    # Neuholen bekommen sie wieder CRLF - eine .bat mit LF versteht cmd nicht.
    crlf=(".bat", ".cmd"),
    zeigen=12,          # so viele Namen je Liste, der Rest als "..."
)
ZWISCHEN = ".dateien_pruefen.tmp"   # hier landet eine geholte Datei zuerst

try:
    import aktualisieren as A
except Exception as _grund:     # kaputt oder fehlt: dann geht hier nichts
    A = None
    _A_FEHLER = _grund


# ---- Pruefsummen ---------------------------------------------------------------
def git_summe(daten: bytes) -> str:
    """Die Pruefsumme, die git (und damit GitHub) fuer eine Datei nennt."""
    h = hashlib.sha1()
    h.update(b"blob %d\0" % len(daten))
    h.update(daten)
    return h.hexdigest()


def datei_stimmt(daten: bytes, soll: str) -> bool:
    """Stimmt der Inhalt? Auch mit CRLF statt LF: so liefert GitHub die
    .bat-Dateien im ZIP aus, und manche Editoren und Entpacker machen es
    mit anderen Textdateien genauso. Python und das Spiel lesen beides."""
    if git_summe(daten) == soll:
        return True
    return b"\r\n" in daten and git_summe(daten.replace(b"\r\n", b"\n")) == soll


def _crlf(rel: str) -> bool:
    return rel.lower().endswith(PRUEFEN["crlf"])


def _url(art: str, **teile) -> str:
    return PRUEFEN[art].format(repo=A.QUELLE["repo"], **teile)


def standard_laden(ordner: Path):
    """`laden(url, kopf=None)` wie in aktualisieren.py, aber mit weiteren
    Kopfzeilen (die GitHub-API will ein Accept). Eigenes, damit es auch mit
    einer aelteren aktualisieren.py daneben geht - etwa wenn diese Pruefung
    sie gerade selbst auf einen aelteren Stand zurueckgesetzt hat."""
    oeffnen = A._oeffnen_mit_spiel(ordner)

    def laden(url: str, kopf=None):
        felder = {"User-Agent": "dustfront-dateien-pruefen"}
        felder.update(kopf or {})
        anfrage = urllib.request.Request(url, headers=felder)
        if oeffnen is not None:
            try:
                return oeffnen(anfrage, url, wartezeit=A.QUELLE["wartezeit"])
            except TypeError:
                pass
        return urllib.request.urlopen(anfrage, timeout=A.QUELLE["wartezeit"])
    return laden


def _lesen(laden, url: str, kopf=None) -> bytes:
    with (laden(url, kopf) if kopf else laden(url)) as antwort:
        return antwort.read()


# ---- Der Stand, gegen den verglichen wird -----------------------------------------
def _liste(ordner: Path) -> dict:
    try:
        daten = json.loads((ordner / A.LISTE).read_text(encoding="utf-8"))
        return daten if isinstance(daten, dict) else {}
    except (OSError, ValueError):
        return {}


def stand_finden(ordner: Path, laden, zweig: str, meine: str) -> tuple:
    """(Commit, Version dort). Der Commit ist "" mit der Version auf GitHub,
    wenn sich der eigene Stand nicht bestimmen laesst (die eigene ist
    aelter oder neuer als die neueste)."""
    liste = _liste(ordner)
    commit = str(liste.get("commit") or "")
    if commit and liste.get("version") == meine:
        return commit, meine
    kopf = {"Accept": "application/vnd.github.sha"}
    commit = _lesen(laden, _url("commit_url", zweig=zweig), kopf).decode("ascii", "replace").strip()
    if len(commit) != 40:
        raise A.Fehler("GitHub nennt keinen Stand fuer %s." % zweig)
    text = _lesen(laden, _url("roh_url", stand=commit, pfad="rustfront_menu.py")).decode("utf-8", "replace")
    dort = A.version_lesen(text)
    return (commit if dort == meine else ""), dort


def baum_holen(laden, commit: str) -> dict:
    """{rel: (git-Pruefsumme, ausfuehrbar)} fuer jede Datei des Stands."""
    roh = _lesen(laden, _url("baum_url", stand=commit), {"Accept": "application/vnd.github+json"})
    daten = json.loads(roh.decode("utf-8"))
    if daten.get("truncated"):
        raise A.Fehler("Die Dateiliste von GitHub ist unvollstaendig.")
    baum = {}
    for e in daten.get("tree") or []:
        # Nur Dateien: keine Ordner ("tree"), keine Verweise (120000) und
        # keine eingebetteten Repos ("commit").
        if e.get("type") != "blob" or e.get("mode") == "120000":
            continue
        baum[e["path"]] = (e["sha"], e.get("mode") == "100755")
    if "rustfront_menu.py" not in baum:
        raise A.Fehler("Die Dateiliste von GitHub ist nicht die des Spiels.")
    return baum


# ---- Pruefen ---------------------------------------------------------------------
def pruefen(ordner: Path, baum: dict, sagen) -> dict:
    """Vergleicht jede Datei. Gibt {"fehlt": [], "kaputt": [], "eigen": [],
    "rechte": [], "gut": n} zurueck."""
    bericht = {"fehlt": [], "kaputt": [], "eigen": [], "rechte": [], "gut": 0}
    namen = sorted(r for r in baum if not A._geschuetzt(r))
    zuletzt = 0.0
    for i, rel in enumerate(namen, 1):
        jetzt = time.monotonic()
        if jetzt - zuletzt > 0.2 or i == len(namen):
            zuletzt = jetzt
            sagen("\r  Pruefe Dateien ... %d von %d" % (i, len(namen)), ende="")
        soll, ausfuehrbar = baum[rel]
        pfad = ordner.joinpath(*rel.split("/"))
        if not pfad.is_file():
            bericht["fehlt"].append(rel)
            continue
        try:
            daten = pfad.read_bytes()
        except OSError:
            bericht["kaputt"].append(rel)
            continue
        if not datei_stimmt(daten, soll):
            bericht["eigen" if A._eigen(rel) else "kaputt"].append(rel)
            continue
        if ausfuehrbar and os.name != "nt" and not os.access(str(pfad), os.X_OK):
            bericht["rechte"].append(rel)
        bericht["gut"] += 1
    sagen("")
    return bericht


def reparieren(ordner: Path, laden, commit: str, baum: dict, namen: list, sagen) -> tuple:
    """Holt jede Datei aus `namen` neu. Gibt (repariert, ging_nicht) zurueck."""
    gut, schlecht = [], []
    zwischen = ordner / ZWISCHEN
    for i, rel in enumerate(namen, 1):
        sagen("\r  Hole %d von %d: %s" % (i, len(namen), rel[-50:].ljust(50)), ende="")
        soll, ausfuehrbar = baum[rel]
        try:
            daten = _lesen(laden, _url("roh_url", stand=commit, pfad=urllib.parse.quote(rel)))
            if git_summe(daten) != soll:
                # Unterwegs veraendert oder abgeschnitten: nicht hinlegen.
                schlecht.append(rel)
                continue
            if _crlf(rel):
                daten = daten.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            zwischen.write_bytes(daten)
            A._ersetzen(zwischen, ordner.joinpath(*rel.split("/")), ausfuehrbar)
            gut.append(rel)
        except OSError:
            schlecht.append(rel)
        finally:
            try:
                zwischen.unlink()
            except OSError:
                pass
    sagen("")
    return gut, schlecht


def _rechte_setzen(ordner: Path, namen: list) -> None:
    for rel in namen:
        pfad = ordner.joinpath(*rel.split("/"))
        try:
            os.chmod(str(pfad), os.stat(str(pfad)).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        except OSError:
            pass


def _namen(sagen, titel: str, namen: list) -> None:
    if not namen:
        return
    sagen("  %s (%d):" % (titel, len(namen)))
    for rel in namen[:PRUEFEN["zeigen"]]:
        sagen("    %s" % rel)
    if len(namen) > PRUEFEN["zeigen"]:
        sagen("    ... und %d weitere" % (len(namen) - PRUEFEN["zeigen"]))


def _fragen_standard(text: str) -> bool:
    try:
        antwort = input(text)
    except EOFError:
        return False
    return antwort.strip().lower() in ("", "j", "ja", "y", "yes")


# ---- Ablauf ----------------------------------------------------------------------
def dateien_pruefen(ordner, laden=None, zweig: str = "", ja: bool = False, nur_pruefen: bool = False,
                    mit_assets: bool = False, fragen=None, sagen=None) -> int:
    """Der ganze Ablauf. 0: alles in Ordnung (oder repariert), 1: Fehler oder
    noch nicht alles heil, 2: nicht zustaendig (git-Ordner)."""
    if sagen is None:
        def sagen(text, ende="\n"):
            print(text, end=ende, flush=True)
    if A is None:
        sagen("  aktualisieren.py fehlt oder ist kaputt (%s)." % _A_FEHLER)
        sagen("  Das Spiel bitte neu herunterladen.")
        return 1
    ordner = Path(ordner).resolve()
    zweig = zweig or A.QUELLE["zweig"]
    fragen = fragen or _fragen_standard
    menue = ordner / "rustfront_menu.py"
    sagen("  DUSTFRONT - Dateien pruefen")
    if not menue.is_file() or not (ordner / "dustfront").is_dir():
        sagen("  Hier liegt kein DUSTFRONT (rustfront_menu.py fehlt): %s" % ordner)
        sagen("  Das Spiel bitte neu herunterladen.")
        return 1
    meine = A.version_lesen(menue.read_text(encoding="utf-8", errors="replace"))
    sagen("  Deine Version:    %s" % (meine or "unbekannt"))
    if (ordner / ".git").exists():
        sagen("")
        sagen("  Dieser Ordner ist ein git-Arbeitsordner. Was sich geaendert hat,")
        sagen("  sagt dort:  git status   (zuruecksetzen:  git checkout -- <Datei>)")
        return 2
    laden = laden or standard_laden(ordner)
    try:
        commit, dort = stand_finden(ordner, laden, zweig, meine)
        if not commit:
            sagen("  Neueste Version:  %s" % dort)
            sagen("")
            if meine and dort and A.version_zahlen(dort) > A.version_zahlen(meine):
                sagen("  Deine Version ist aelter. Pruefen geht nur gegen einen bekannten")
                sagen("  Stand - AKTUALISIEREN holt die neueste und ersetzt dabei jede")
                sagen("  Datei, die nicht stimmt.")
                if nur_pruefen or not (ja or fragen("  Jetzt aktualisieren? [J/n] ")):
                    return 1
                sagen("")
                return A.aktualisieren(ordner, laden=laden, zweig=zweig, sagen=sagen)
            sagen("  Zu deiner Version (%s) kennt GitHub keinen Stand auf %s." % (meine or "?", zweig))
            return 1
        sagen("  Vergleiche mit:   %s (Stand %s)" % (meine, commit[:10]))
        baum = baum_holen(laden, commit)
        bericht = pruefen(ordner, baum, sagen)
    except A.Fehler as e:
        sagen("")
        sagen("  Das ging nicht: %s" % e)
        return 1
    except urllib.error.HTTPError as e:
        sagen("")
        if e.code in (403, 429):
            sagen("  GitHub laesst gerade keine Anfragen mehr zu (ohne Anmeldung")
            sagen("  etwa 60 pro Stunde). Spaeter noch einmal starten.")
        else:
            sagen("  Das ging nicht: GitHub antwortet %s." % e.code)
        return 1
    except OSError as e:
        sagen("")
        sagen("  Das ging nicht: %s" % (getattr(e, "reason", None) or e))
        sagen("  Keine Verbindung zu GitHub? Internet pruefen und noch einmal starten.")
        return 1

    _rechte_setzen(ordner, bericht["rechte"])
    holen = bericht["fehlt"] + bericht["kaputt"] + (bericht["eigen"] if mit_assets else [])
    sagen("")
    if not holen and not bericht["eigen"]:
        sagen("  Alles in Ordnung: %d Dateien geprueft." % bericht["gut"])
        return 0
    _namen(sagen, "Fehlen", bericht["fehlt"])
    _namen(sagen, "Beschaedigt oder veraendert", bericht["kaputt"])
    if bericht["eigen"]:
        _namen(sagen, "In assets/ anders als im Spiel" + (" - werden zurueckgesetzt" if mit_assets
                                                          else " - vielleicht deine eigenen, bleiben"),
               bericht["eigen"])
    if not holen:
        sagen("")
        sagen("  Sonst alles in Ordnung (%d Dateien). Zuruecksetzen mit --mit-assets." % bericht["gut"])
        return 0
    sagen("")
    if nur_pruefen:
        sagen("  %d Dateien muessten neu geholt werden (ohne --nur-pruefen starten)." % len(holen))
        return 1
    if not (ja or fragen("  %d Dateien jetzt neu holen? Vorher das Spiel schliessen. [J/n] " % len(holen))):
        sagen("  Nichts geaendert.")
        return 1
    gut, schlecht = reparieren(ordner, laden, commit, baum, holen, sagen)
    sagen("")
    sagen("  Repariert: %d Dateien." % len(gut))
    if schlecht:
        _namen(sagen, "Ging nicht (laeuft das Spiel noch? Netz weg?)", schlecht)
        sagen("  Noch einmal starten.")
        return 1
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    zweig = ""
    if "--zweig" in argv:
        i = argv.index("--zweig")
        zweig = argv[i + 1] if i + 1 < len(argv) else ""
    return dateien_pruefen(Path(__file__).resolve().parent, zweig=zweig, ja="--ja" in argv,
                           nur_pruefen="--nur-pruefen" in argv, mit_assets="--mit-assets" in argv)


if __name__ == "__main__":
    sys.exit(main())
