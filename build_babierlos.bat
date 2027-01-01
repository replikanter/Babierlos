@echo off
:: Babierlos 1.14.1 - Bau-Skript (PyInstaller)
:: Baut in %LOCALAPPDATA%\Babierlos-Build (kein Cloud-Sync, kurze Pfade)
:: und kopiert nur die fertige EXE in den Unterordner EXE\ dieses Ordners.
:: Erzeugt mit fehlstart_vorlage.py 0.1. Nur ASCII.
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title Babierlos 1.14.1 - Bau

set "NAME=Babierlos"
set "OUTNAME=babierlos_v1_14_1"
set "SPEC=babierlos_v1_14_1.spec"
REM  PyInstaller 6.22 oder neuer: erst ab 6.22.0 (08.08.2026) laufen EXEs mit Tcl/Tk 9
REM  (Python 3.14). Ein fester Pin 6.21.0 setzte die auf dem PC gemeinsam genutzte
REM  PyInstaller-Version bei jedem Bau zurueck. "<7" sperrt nur den Sprung auf 7.x.
set "PYINSTALLER_SPEC=pyinstaller>=6.22,<7"
set "BAUORDNER=%LOCALAPPDATA%\Babierlos-Build"

echo.
echo  %NAME% 1.14.1 - EXE bauen
echo  ----------------------------------------
echo.

if not exist "%~dp0%SPEC%" goto :fehlt_spec
set "FD="
for %%F in (babierlos_kern.py babierlos.py babierlos_sicherung.py babierlos_erechnung.py babierlos_msg.py babierlos_gsinstall.py babierlos_tray.py babierlos_plattform.py babierlos_sprache.py sprachen\de.json sprachen\en.json babierlos_update.py babierlos_scan.py babierlos_scandienst.py babierlos_handy.py babierlos_handyserver.py babierlos_qr.py babierlos_zert.py babierlos.ico Handbuch.html Handbuch.en.html babierlos_v1_14_1.spec version_info.txt THIRD-PARTY-NOTICES.txt THIRD-PARTY-LICENSES.txt LICENSE werkzeuge\lizenztexte_erzeugen.py web\index.html web\handy.js web\handy_seite.html) do (
    if not exist "%~dp0%%F" (set "FD=%%F" & goto :fehlt_datei)
)

set "PYEXE="
set "PYARG="
py -3 -c "import sys; sys.exit(0 if sys.version_info[:2] >= (3, 11) else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PYEXE=py"
    set "PYARG=-3"
)
if not defined PYEXE (
    python -c "import sys; sys.exit(0 if sys.version_info[:2] >= (3, 11) else 1)" >nul 2>&1
    if not errorlevel 1 set "PYEXE=python"
)
if not defined PYEXE goto :kein_python

echo  [1/4] Installiere PyInstaller 6.22 oder neuer und die Zusatzpakete ...
"%PYEXE%" %PYARG% -m pip install --user --quiet --disable-pip-version-check "%PYINSTALLER_SPEC%"
if errorlevel 1 goto :pip_fehler
"%PYEXE%" %PYARG% -m pip install --user --quiet --disable-pip-version-check -r "%~dp0requirements.txt"
if errorlevel 1 goto :pip_fehler

echo  Zusatz: pi-heif fuer iPhone-Fotos im HEIC-Format wird mit eingebaut, wenn es sich installieren laesst.
"%PYEXE%" %PYARG% -m pip install --user --quiet --disable-pip-version-check --upgrade "pi-heif>=0.16"
if errorlevel 1 echo  Hinweis: pi-heif liess sich nicht installieren. Die EXE wird ohne HEIC-Unterstuetzung gebaut.
"%PYEXE%" %PYARG% -c "import certifi, os; assert os.path.isfile(certifi.where())" >nul 2>&1
if errorlevel 1 goto :certifi_fehlt
set "HEIF=NEIN"
"%PYEXE%" %PYARG% -c "import pi_heif" >nul 2>&1 && set "HEIF=JA"

echo  [2/4] Raeume den Bauordner auf ...
if exist "%BAUORDNER%" rmdir /s /q "%BAUORDNER%"
mkdir "%BAUORDNER%"

echo  [3/4] Baue die EXE. Das dauert einige Minuten ...
"%PYEXE%" %PYARG% -m PyInstaller "%~dp0%SPEC%" --noconfirm --clean --distpath "%BAUORDNER%\dist" --workpath "%BAUORDNER%\work"
if errorlevel 1 goto :bau_fehler
if not exist "%BAUORDNER%\dist\%OUTNAME%.exe" goto :bau_fehler

for %%A in ("%BAUORDNER%\dist\%OUTNAME%.exe") do set "SIZE=%%~zA"
if !SIZE! LSS 5000000 goto :zu_klein

echo  [4/4] Kopiere die EXE nach EXE\ ...
if not exist "%~dp0EXE" mkdir "%~dp0EXE"
copy /y "%BAUORDNER%\dist\%OUTNAME%.exe" "%~dp0EXE\%OUTNAME%.exe" >nul
if errorlevel 1 goto :kopier_fehler
rmdir /s /q "%BAUORDNER%" >nul 2>&1

echo.
echo  ============================================================
echo   BAU ERFOLGREICH
echo   Fertig: %~dp0EXE\%OUTNAME%.exe
echo   HEIC-Fotos ^(pi-heif^) eingebaut: !HEIF!
echo   Hinweis: Die EXE enthaelt NICHT Tesseract-OCR und NICHT LibreOffice. Beides muss auf jedem Rechner separat installiert sein:
echo     Tesseract-OCR ^(Texterkennung, Sprache German mitwaehlen^): https://github.com/UB-Mannheim/tesseract/wiki
echo     LibreOffice ^(nur fuer Word-, Excel- und OpenDocument-Dateien^): https://de.libreoffice.org/download/download-libreoffice/
echo   Das Programm zeigt unter Einstellungen - Versionen pruefen / aktualisieren, was fehlt, samt Download-Links.
echo.
echo   Wichtig: Eine EXE auf einem anderen Rechner mit Smart App Control
echo   kann trotzdem blockiert werden. Hilfe: LIES-MICH-ZUERST.txt
echo  ============================================================
echo.
pause
endlocal
exit /b 0

:fehlt_spec
echo  FEHLER: %SPEC% liegt nicht im selben Ordner wie diese Datei.
goto :ende_fehler
:kein_python
echo  FEHLER: Python 3.11 oder neuer wurde nicht gefunden.
echo  Starte erst start_babierlos.bat, es kann Python fuer dich installieren.
goto :ende_fehler
:pip_fehler
echo  FEHLER: Pakete konnten nicht installiert werden. Pruefe die Internetverbindung.
goto :ende_fehler
:certifi_fehlt
echo  FEHLER: Das Paket certifi fehlt. Ohne dieses Paket koennte die EXE keine sicheren Downloads pruefen.
echo  Installiere es mit: py -m pip install --user certifi
goto :ende_fehler
:bau_fehler
echo  FEHLER: Der Bau ist fehlgeschlagen. Meldungen siehe oben.
goto :ende_fehler
:fehlt_datei
echo  FEHLER: Die Projektdatei %FD% fehlt. Entpacke die ZIP-Datei ganz in einen eigenen Ordner.
goto :ende_fehler
:zu_klein
echo  FEHLER: Die EXE ist verdaechtig klein, %SIZE% Bytes. Der Bau ist nicht in Ordnung. Meldungen siehe oben.
goto :ende_fehler
:kopier_fehler
echo  FEHLER: Die EXE konnte nicht nach EXE\ kopiert werden. Die fertige Datei liegt in
echo  %BAUORDNER%\dist
:ende_fehler
echo.
pause
endlocal
exit /b 1
