@echo off
rem ============================================================
rem  DUSTFRONT Dateien pruefen - einfach doppelklicken.
rem
rem  Wie "Integritaet der Spieldateien ueberpruefen" bei Steam:
rem  vergleicht jede Datei mit GitHub und holt fehlende oder
rem  beschaedigte neu. Einstellungen, Konten und Spielstaende
rem  bleiben (sie liegen gar nicht hier), eigene Bilder auch.
rem  Was genau passiert, steht oben in dateien_pruefen.py.
rem
rem  Vorher das Spiel schliessen.
rem ============================================================
setlocal
title DUSTFRONT Dateien pruefen
cd /d "%~dp0"

rem --- Python suchen (wie DUSTFRONT.bat) -----------------------
set "PY="
py -3 --version >nul 2>&1
if not errorlevel 1 set "PY=py -3"
if defined PY goto habe_python

python --version >nul 2>&1
if not errorlevel 1 set "PY=python"
if defined PY goto habe_python

echo.
echo   Python wurde nicht gefunden.
echo.
echo   Hol es dir von https://www.python.org/downloads/
echo   Beim Installieren den Haken bei "Add Python to PATH"
echo   setzen, sonst findet Windows es spaeter nicht.
echo.
pause
exit /b 1

:habe_python
rem Der Rest steht in einem Block, und das mit Absicht: cmd liest
rem eine Batchdatei Zeile fuer Zeile, waehrend sie laeuft. Ersetzt
rem die Pruefung diese Datei, laese cmd sonst mitten in der
rem neuen weiter. Einen Block hat cmd vorher ganz gelesen.
(
    %PY% dateien_pruefen.py %*
    echo.
    pause
    exit /b
)
