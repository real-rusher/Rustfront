"""
DUSTFRONT - aktualisieren
=========================

Bringt den Spielordner auf den neuesten Stand (seit 0.34.218, gewuenscht:
"eine ausfuehrbare Datei, die im Download immer dabei ist und das Spiel bei
Ausfuehrung auf den neuesten Stand bringt"). Gestartet wird es mit
`AKTUALISIEREN.bat` (Windows) oder `AKTUALISIEREN.command` (macOS, Linux),
oder von Hand:

    python aktualisieren.py              # aktualisieren, wenn es etwas Neues gibt
    python aktualisieren.py --pruefen    # nur nachsehen, nichts aendern
    python aktualisieren.py --erzwingen  # auch bei gleicher Version neu holen

Was es tut:

1. Es liest die eigene Version (`VERSION` in `rustfront_menu.py`) und die
   neueste auf GitHub. Ist nichts Neues da, ist es fertig.
2. Es laedt den ganzen Spielordner als ZIP und packt ihn **neben** das Spiel
   aus (`.aktualisieren_neu`). Bis hierhin ist am Spiel nichts geaendert -
   bricht das Laden ab, laeuft die alte Version weiter.
3. Es legt jede Datei der neuen Version an ihren Platz.
4. Es entfernt Dateien, die es selbst beim letzten Mal hingelegt hat und die
   es in der neuen Version nicht mehr gibt - aber nur, wenn niemand sie
   seitdem geaendert hat. Was es nicht selbst hingelegt hat, bleibt immer.
   Die Liste dafuer steht in `.aktualisieren_liste.json`.

Was bleibt, wie es ist:

* Einstellungen, Konten, Spielstaende: die liegen ohnehin nicht im
  Spielordner (dustfront/pfade.py), im tragbaren Betrieb in `daten/` - der
  Ordner und `portable.txt` werden nie angefasst.
* Eigene Bilder und Klaenge in `assets/`: was man selbst hinlegt, ist nie
  im Download und bleibt. Eine Datei des Spiels, die man seit dem letzten
  Aktualisieren selbst geaendert hat, wird nicht ueberschrieben (sie ersetzt
  ja mit Absicht etwas, assets/LIESMICH.md).
* Ein Ordner mit `.git`: dort wird nichts ueberschrieben - wer mit git
  arbeitet, holt sich Neues mit `git pull`.

Es braucht nur Python (keine Pakete), damit es auch dann laeuft, wenn das
Spiel selbst nicht mehr startet.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

# Bewusst hier und nicht in dustfront/config.py: das Aktualisieren muss auch
# laufen, wenn das Spiel nicht startet (eine kaputte Datei, pygame fehlt) -
# es darf also nichts aus dem Spiel brauchen.
QUELLE = dict(
    repo="real-rusher/Rustfront",
    # Auf diesem Zweig landen die Spielversionen (AGENTS.md); main ist alt.
    zweig="multiplayer-test",
    version_url="https://raw.githubusercontent.com/{repo}/{zweig}/rustfront_menu.py",
    zip_url="https://codeload.github.com/{repo}/zip/refs/heads/{zweig}",
    wartezeit=30.0,             # so lange darf eine Antwort ausbleiben (s)
    block=64 * 1024,            # so viel wird je Lesen geholt (Bytes)
    versuche=6,                 # so oft wird eine besetzte Datei noch einmal versucht
    versuch_pause=0.4,          # so lange wird dazwischen gewartet (s)
)

LISTE = ".aktualisieren_liste.json"     # was das letzte Aktualisieren hinlegte
NEU = ".aktualisieren_neu"              # hier wird ausgepackt
LADUNG = ".aktualisieren_laden.zip"     # hier landet der Download
# Nie angefasst: Spielstaende im tragbaren Betrieb, git, die eigenen Ablagen.
GESCHUETZT = ("daten/", "portable.txt", ".git/", LISTE, NEU + "/", LADUNG)
# Eigene Dateien dort ersetzen mit Absicht etwas (assets/LIESMICH.md).
EIGENE = ("assets/",)


class Fehler(Exception):
    """Ein Grund, warum es nicht ging - in Worten fuer den Spieler."""


# ---- Kleinigkeiten ------------------------------------------------------------
def version_lesen(text: str) -> str:
    """Die Version aus dem Text von rustfront_menu.py, oder ""."""
    treffer = re.search(r'^VERSION\s*=\s*"([0-9][0-9.]*)"', text, re.M)
    return treffer.group(1) if treffer else ""


def version_zahlen(version: str) -> tuple:
    """"0.34.9" -> (0, 34, 9): so ist 0.34.10 neuer als 0.34.9."""
    return tuple(int(t) for t in re.findall(r"\d+", version))


def summe(pfad: Path) -> str:
    h = hashlib.sha256()
    with open(str(pfad), "rb") as f:
        for stueck in iter(lambda: f.read(QUELLE["block"]), b""):
            h.update(stueck)
    return h.hexdigest()


def _geschuetzt(rel: str) -> bool:
    return any(rel == g.rstrip("/") or rel.startswith(g) for g in GESCHUETZT)


def _eigen(rel: str) -> bool:
    return any(rel.startswith(g) for g in EIGENE)


def _url(art: str, zweig: str) -> str:
    return QUELLE[art].format(repo=QUELLE["repo"], zweig=zweig)


def _mb(n: int) -> str:
    return "%.1f MB" % (n / 1048576.0)


# ---- Laden ------------------------------------------------------------------
def _oeffnen_mit_spiel(ordner: Path):
    """Das Oeffnen des Spiels (dustfront/ablage.py), wenn es geht: es kennt
    die Zertifikate des Spiels und unter Windows den Weg ueber die Zertifikate
    von Windows (Schulnetze, die HTTPS mitlesen). Sonst None."""
    import importlib
    import types
    try:
        if "dustfront" not in sys.modules:
            # Nur das Paket anmelden, ohne dustfront/__init__.py auszufuehren:
            # das holte das ganze Spiel samt pygame herein, und ablage.py
            # braucht davon nichts (nur pfade.py).
            paket = types.ModuleType("dustfront")
            paket.__path__ = [str(ordner / "dustfront")]
            sys.modules["dustfront"] = paket
        return importlib.import_module("dustfront.ablage").oeffnen
    except Exception:           # alte oder kaputte Version ...
        return None


def standard_laden(ordner: Path):
    """`laden(url)`: eine Antwort mit read() und headers."""
    oeffnen = _oeffnen_mit_spiel(ordner)

    def laden(url: str):
        anfrage = urllib.request.Request(url, headers={"User-Agent": "dustfront-aktualisieren"})
        if oeffnen is not None:
            try:
                return oeffnen(anfrage, url, wartezeit=QUELLE["wartezeit"])
            except TypeError:
                pass            # eine Version, deren oeffnen() anders heisst
        return urllib.request.urlopen(anfrage, timeout=QUELLE["wartezeit"])
    return laden


def _neueste_version(laden, zweig: str) -> str:
    with laden(_url("version_url", zweig)) as antwort:
        text = antwort.read().decode("utf-8", "replace")
    version = version_lesen(text)
    if not version:
        raise Fehler("Auf GitHub steht keine Versionsnummer - spaeter noch einmal versuchen.")
    return version


def _herunterladen(laden, zweig: str, ziel: Path, sagen) -> None:
    """Das ZIP nach `ziel`, mit einer Zeile, die mitzaehlt."""
    geladen = 0
    zuletzt = 0.0
    with laden(_url("zip_url", zweig)) as antwort, open(str(ziel), "wb") as raus:
        gesamt = int((getattr(antwort, "headers", None) or {}).get("Content-Length") or 0)
        while True:
            stueck = antwort.read(QUELLE["block"])
            if not stueck:
                break
            raus.write(stueck)
            geladen += len(stueck)
            jetzt = time.monotonic()
            if jetzt - zuletzt > 0.25:
                zuletzt = jetzt
                if gesamt:
                    sagen("\r  Lade ... %3d %%  (%s von %s)" % (geladen * 100 // gesamt, _mb(geladen), _mb(gesamt)),
                          ende="")
                else:
                    sagen("\r  Lade ... %s" % _mb(geladen), ende="")
    sagen("\r  Geladen: %s                    " % _mb(geladen))


# ---- Auspacken und Ersetzen ----------------------------------------------------
def _auspacken(zip_pfad: Path, ziel: Path) -> tuple:
    """Das ZIP nach `ziel`. Gibt (Version, {rel: ausfuehrbar}, Commit) zurueck.
    GitHub legt alles in einen Ordner "<Repo>-<Zweig>/" - der faellt weg.
    Den Commit schreibt GitHub als Kommentar ins ZIP; DATEIEN_PRUEFEN
    vergleicht spaeter gegen genau diesen Stand (seit 0.34.219)."""
    if ziel.exists():
        shutil.rmtree(str(ziel), ignore_errors=True)
    ziel.mkdir(parents=True)
    try:
        zf = zipfile.ZipFile(str(zip_pfad))
    except zipfile.BadZipFile:
        raise Fehler("Der Download ist kaputt - noch einmal versuchen.")
    dateien = {}
    with zf:
        commit = zf.comment.decode("ascii", "replace").strip()
        if not re.match(r"^[0-9a-f]{40}$", commit):
            commit = ""
        namen = [i for i in zf.infolist() if not i.is_dir()]
        if not namen:
            raise Fehler("Der Download ist leer - noch einmal versuchen.")
        wurzel = namen[0].filename.split("/", 1)[0] + "/"
        if not all(i.filename.startswith(wurzel) for i in namen):
            wurzel = ""
        for info in namen:
            rel = info.filename[len(wurzel):]
            teile = rel.split("/")
            # Nichts ausserhalb des Ordners (ein ".." oder ein absoluter Pfad
            # im ZIP schriebe sonst sonstwohin).
            if not rel or rel.startswith("/") or ".." in teile or ":" in teile[0]:
                continue
            if _geschuetzt(rel):
                continue
            pfad = ziel.joinpath(*teile)
            pfad.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as rein, open(str(pfad), "wb") as raus:
                shutil.copyfileobj(rein, raus)
            dateien[rel] = bool((info.external_attr >> 16) & 0o111)
    for muss in ("rustfront_menu.py", "dustfront/__init__.py"):
        if muss not in dateien:
            raise Fehler("Im Download fehlt %s - das ist nicht das Spiel." % muss)
    version = version_lesen((ziel / "rustfront_menu.py").read_text(encoding="utf-8", errors="replace"))
    return version, dateien, commit


def _ersetzen(quelle: Path, ziel: Path, ausfuehrbar: bool) -> None:
    """Eine Datei an ihren Platz. Unter Windows kann eine Datei kurz besetzt
    sein (ein Virenscanner liest sie gerade) - dann noch ein paar Mal."""
    ziel.parent.mkdir(parents=True, exist_ok=True)
    for versuch in range(QUELLE["versuche"]):
        try:
            os.replace(str(quelle), str(ziel))
            break
        except PermissionError:
            if versuch == QUELLE["versuche"] - 1:
                raise
            time.sleep(QUELLE["versuch_pause"])
    if ausfuehrbar and os.name != "nt":
        modus = os.stat(str(ziel)).st_mode
        os.chmod(str(ziel), modus | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _liste_lesen(ordner: Path) -> dict:
    try:
        daten = json.loads((ordner / LISTE).read_text(encoding="utf-8"))
        return dict(daten.get("dateien") or {})
    except (OSError, ValueError, AttributeError):
        return {}


def _liste_schreiben(ordner: Path, version: str, zweig: str, dateien: dict, commit: str = "") -> None:
    neu = ordner / (LISTE + ".neu")
    neu.write_text(json.dumps({"version": version, "zweig": zweig, "commit": commit,
                               "zeit": time.strftime("%Y-%m-%d %H:%M"),
                               "dateien": dateien}, indent=0, sort_keys=True), encoding="utf-8")
    os.replace(str(neu), str(ordner / LISTE))


def einspielen(ordner: Path, neu: Path, dateien: dict, version: str, zweig: str,
               commit: str = "") -> dict:
    """Die ausgepackte Version aus `neu` in den Spielordner. Gibt zurueck,
    was geschah: ersetzt, behalten (eigene Assets), entfernt, besetzt."""
    alt = _liste_lesen(ordner)
    bericht = {"ersetzt": 0, "neu": 0, "behalten": [], "entfernt": [], "besetzt": []}
    stand = {}
    for rel in sorted(dateien):
        quelle = neu.joinpath(*rel.split("/"))
        ziel = ordner.joinpath(*rel.split("/"))
        s_neu = summe(quelle)
        if ziel.is_file():
            s_da = summe(ziel)
            if s_da == s_neu:
                stand[rel] = s_neu
                if dateien[rel] and os.name != "nt":
                    _ersetzen(quelle, ziel, True)       # nur das Recht, auszufuehren
                continue
            if _eigen(rel) and rel in alt and alt[rel] != s_da:
                # Seit dem letzten Aktualisieren selbst geaendert: bleibt. In
                # der Liste bleibt die Summe von damals stehen - so gilt sie
                # beim naechsten Mal wieder als eigene. (Ohne Eintrag, beim
                # ersten Mal, laesst sich das nicht sagen: dann gilt die neue.
                # Selbst hinzugefuegte Dateien sind nie im Download und
                # bleiben ohnehin.)
                bericht["behalten"].append(rel)
                stand[rel] = alt[rel]
                continue
            bericht["ersetzt"] += 1
        else:
            bericht["neu"] += 1
        try:
            _ersetzen(quelle, ziel, dateien[rel])
            stand[rel] = s_neu
        except OSError:
            bericht["besetzt"].append(rel)
    # Was es selbst hinlegte, das es nicht mehr gibt - und nur unveraendert.
    for rel, s_alt in sorted(alt.items()):
        if rel in dateien or _geschuetzt(rel):
            continue
        pfad = ordner.joinpath(*rel.split("/"))
        try:
            if pfad.is_file() and summe(pfad) == s_alt:
                pfad.unlink()
                bericht["entfernt"].append(rel)
                # Leere Ordner dahinter gleich mit.
                eltern = pfad.parent
                while eltern != ordner and eltern.is_dir() and not any(eltern.iterdir()):
                    eltern.rmdir()
                    eltern = eltern.parent
        except OSError:
            pass
    _liste_schreiben(ordner, version, zweig, stand, commit)
    return bericht


# ---- Ablauf -----------------------------------------------------------------
def aktualisieren(ordner, laden=None, zweig: str = "", erzwingen: bool = False,
                  nur_pruefen: bool = False, sagen=None) -> int:
    """Der ganze Ablauf. 0: aktuell oder aktualisiert, 1: Fehler, 2: nicht
    zustaendig (git-Ordner)."""
    ordner = Path(ordner).resolve()
    zweig = zweig or QUELLE["zweig"]
    if sagen is None:
        def sagen(text, ende="\n"):
            print(text, end=ende, flush=True)
    menue = ordner / "rustfront_menu.py"
    if not menue.is_file() or not (ordner / "dustfront").is_dir():
        sagen("  Hier liegt kein DUSTFRONT (rustfront_menu.py fehlt): %s" % ordner)
        return 1
    meine = version_lesen(menue.read_text(encoding="utf-8", errors="replace"))
    sagen("  DUSTFRONT aktualisieren")
    sagen("  Deine Version:    %s" % (meine or "unbekannt"))
    if (ordner / ".git").exists():
        sagen("")
        sagen("  Dieser Ordner ist ein git-Arbeitsordner. Hier wird nichts")
        sagen("  ueberschrieben - hol dir Neues mit:  git pull")
        return 2
    laden = laden or standard_laden(ordner)
    ladung = ordner / LADUNG
    neu = ordner / NEU
    try:
        neueste = _neueste_version(laden, zweig)
        sagen("  Neueste Version:  %s" % neueste)
        if meine and version_zahlen(neueste) <= version_zahlen(meine) and not erzwingen:
            sagen("")
            sagen("  Du hast schon die neueste Version. Nichts zu tun.")
            return 0
        if nur_pruefen:
            sagen("")
            sagen("  Es gibt eine neuere Version. Zum Holen ohne --pruefen starten.")
            return 0
        sagen("")
        _herunterladen(laden, zweig, ladung, sagen)
        version, dateien, commit = _auspacken(ladung, neu)
        sagen("  Spiele %d Dateien ein ..." % len(dateien))
        bericht = einspielen(ordner, neu, dateien, version or neueste, zweig, commit)
    except Fehler as e:
        sagen("")
        sagen("  Das ging nicht: %s" % e)
        sagen("  Am Spiel wurde nichts geaendert.")
        return 1
    except OSError as e:
        grund = getattr(e, "reason", None) or e
        sagen("")
        sagen("  Das ging nicht: %s" % grund)
        sagen("  Keine Verbindung zu GitHub? Internet pruefen und noch einmal starten.")
        return 1
    finally:
        for rest in (ladung,):
            try:
                rest.unlink()
            except OSError:
                pass
        shutil.rmtree(str(neu), ignore_errors=True)
    sagen("")
    sagen("  Fertig: %s -> %s  (%d ersetzt, %d neu, %d entfernt)" % (
        meine or "?", version or neueste, bericht["ersetzt"], bericht["neu"], len(bericht["entfernt"])))
    if bericht["behalten"]:
        sagen("  Deine eigenen Dateien in assets/ sind geblieben: %s" % ", ".join(bericht["behalten"][:6])
              + (" ..." if len(bericht["behalten"]) > 6 else ""))
    if bericht["besetzt"]:
        sagen("")
        sagen("  %d Dateien waren besetzt und sind noch alt (laeuft das Spiel noch?):" % len(bericht["besetzt"]))
        sagen("  " + ", ".join(bericht["besetzt"][:6]))
        sagen("  Spiel schliessen und noch einmal aktualisieren.")
        return 1
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    zweig = ""
    if "--zweig" in argv:
        i = argv.index("--zweig")
        zweig = argv[i + 1] if i + 1 < len(argv) else ""
    return aktualisieren(Path(__file__).resolve().parent, zweig=zweig,
                         erzwingen="--erzwingen" in argv, nur_pruefen="--pruefen" in argv)


if __name__ == "__main__":
    sys.exit(main())
