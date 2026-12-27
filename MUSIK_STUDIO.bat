@echo off
rem ============================================================
rem  DUSTFRONT MUSIK-STUDIO - einfach doppelklicken.
rem
rem  Eigene Musik je Situation ins Spiel legen und hoeren, wie
rem  sie wirkt (mit Clip, Spielgeraeuschen und Ueberblenden).
rem  Die Dateien werden nur kopiert, nie veraendert. Sie liegen
rem  im Datenordner, nicht im Spielordner: AKTUALISIEREN und
rem  DATEIEN_PRUEFEN lassen sie in Ruhe.
rem
rem  Fuer die Klangfilter (Bass, Hoehen ...) braucht es numpy;
rem  fehlt es, wird es hier einmal nachinstalliert.
rem ============================================================
setlocal
title DUSTFRONT Musik-Studio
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
rem Ein Block, wie in DATEIEN_PRUEFEN.bat: aendert sich die Datei
rem waehrend sie laeuft (Aktualisieren), liest cmd nicht in der
rem neuen weiter.
(
    %PY% -c "import pygame" >nul 2>&1
    if errorlevel 1 (
        echo   pygame-ce fehlt. Wird jetzt installiert ...
        %PY% -m pip install pygame-ce
    )
    %PY% -c "import numpy" >nul 2>&1
    if errorlevel 1 (
        echo   numpy fehlt ^(fuer die Klangfilter^). Wird jetzt installiert ...
        %PY% -m pip install numpy
    )
    %PY% -m dustfront --musikstudio %*
    if errorlevel 1 (
        echo.
        pause
    )
    exit /b
)
