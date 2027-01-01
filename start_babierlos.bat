@echo off
:: Babierlos v1.14.1
:: Babierlos 1.14.1 - Startdatei (Retter, falls die EXE nicht startet)
:: Erzeugt mit fehlstart_vorlage.py 0.1. Nur ASCII, damit jede Windows-Codepage passt.
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title Babierlos 1.14.1 - Start

set "NAME=Babierlos"
set "SKRIPT=babierlos.py"
set "IMPORTS=PIL pypdfium2 pypdf certifi"
set "PYEXE="
set "PYARG="

echo.
echo  %NAME% 1.14.1 - Startdatei
echo  ----------------------------------------
echo.

if not exist "%~dp0%SKRIPT%" goto :fehlt_skript

:: --- 1. Python suchen -------------------------------------------------
call :suche_python
if defined PYEXE goto :python_da

echo  Python wurde auf diesem Computer nicht gefunden.
echo  %NAME% braucht Python ab Version 3.11 .
echo.
goto :frage_python

:python_da
echo  Python gefunden.
goto :pakete

:: --- 2. Python nachladen, nur nach Zustimmung -----------------------------
:frage_python
if /i not "%PROCESSOR_ARCHITECTURE%"=="AMD64" goto :python_manuell
echo  Ich kann Python fuer Sie herunterladen und installieren.
echo  Das passiert, wenn Sie J eingeben:
echo.
echo    Was:       Python 3.13.16 (64 Bit), das kostenlose Programm von python.org
echo    Woher:     https://www.python.org/ftp/python/3.13.16/python-3.13.16-amd64.exe
echo    Groesse:   28,5 MB
echo    Wohin:     nur in Ihr Benutzerkonto, Ordner AppData\Local\Programs\Python
echo    Rechte:    keine Administratorrechte noetig
echo    Pruefung:  Signatur der Python Software Foundation und SHA-256-Pruefsumme
echo    Zwischenspeicher: Ordner %TEMP%, danach wird die Datei geloescht
echo.
echo  Nichts wird ohne Ihre Zustimmung geladen oder installiert.
echo.
set "ANTW="
set /p "ANTW=Python jetzt herunterladen und installieren? J = ja, N = nein: "
if /i not "!ANTW!"=="J" goto :python_manuell

echo.
echo  Lade herunter. Das dauert je nach Leitung einige Minuten ...
set "INSTALLER=%TEMP%\python-3.13.16-amd64.exe"
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; try { Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.13.16/python-3.13.16-amd64.exe' -OutFile '%INSTALLER%' -UseBasicParsing } catch { exit 10 }; if ((Get-FileHash -Path '%INSTALLER%' -Algorithm SHA256).Hash -ne 'fb4f9f5d438b2396da0086dc70b935c530cb578e37adc6d354f7ad2037fee83b') { exit 11 }; $s = Get-AuthenticodeSignature -FilePath '%INSTALLER%'; if (($s.Status -ne 'Valid') -or ($s.SignerCertificate.Subject -notlike '*Python Software Foundation*')) { exit 12 }; exit 0"
set "RC=!errorlevel!"
if "!RC!"=="10" goto :dl_offline
if "!RC!"=="11" goto :dl_hash
if "!RC!"=="12" goto :dl_signatur
if not "!RC!"=="0" goto :dl_sonst

echo  Download geprueft. Installiere Python fuer Ihr Benutzerkonto ...
echo  Ein Installationsfenster zeigt den Fortschritt.
"%INSTALLER%" /passive InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_tcltk=1 Include_test=0 Include_doc=0
set "RC=!errorlevel!"
del "%INSTALLER%" >nul 2>&1
if not "!RC!"=="0" goto :inst_fehler

:: PATH der laufenden Sitzung kennt Python noch nicht: Standardort direkt pruefen
if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" (
    set "PYEXE=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
    set "PYARG="
)
if not defined PYEXE goto :inst_nichtgefunden
"%PYEXE%" -c "import sys; sys.exit(0 if sys.version_info[:2] >= (3, 11) else 1)" >nul 2>&1
if errorlevel 1 goto :inst_nichtgefunden
echo  Python ist installiert.
goto :pakete

:dl_offline
echo.
echo  Der Download ging nicht. Vermutlich ist kein Internet da oder python.org nicht erreichbar.
goto :python_manuell
:dl_hash
del "%INSTALLER%" >nul 2>&1
echo.
echo  ABBRUCH: Die Pruefsumme der heruntergeladenen Datei stimmt nicht.
echo  Die Datei wurde geloescht und nicht ausgefuehrt.
goto :python_manuell
:dl_signatur
del "%INSTALLER%" >nul 2>&1
echo.
echo  ABBRUCH: Die digitale Signatur der heruntergeladenen Datei ist nicht in Ordnung.
echo  Die Datei wurde geloescht und nicht ausgefuehrt.
goto :python_manuell
:dl_sonst
del "%INSTALLER%" >nul 2>&1
echo.
echo  Die Pruefung des Downloads ist fehlgeschlagen. Fehlercode !RC!.
goto :python_manuell
:inst_fehler
echo.
echo  Die Installation von Python wurde mit Fehlercode !RC! beendet.
goto :python_manuell
:inst_nichtgefunden
echo.
echo  Python wurde installiert, ich finde es aber nicht. Schliessen Sie dieses Fenster
echo  und starten Sie diese Datei noch einmal.
echo.
pause
exit /b 1

:python_manuell
echo.
echo  So geht es von Hand:
echo    1. Python 3 von https://www.python.org/downloads/ herunterladen und installieren.
echo       Beim Setup unten "Add python.exe to PATH" ankreuzen.
echo    2. Diese Startdatei danach noch einmal doppelt anklicken.
echo.
echo  Ausserdem empfohlen ^(Texterkennung, Sprache "German" mitwaehlen^):
echo      Tesseract-OCR: https://github.com/UB-Mannheim/tesseract/wiki
echo  Optional ^(nur fuer Word-, Excel- und OpenDocument-Dateien, wandelt sie beim Import in PDF um^):
echo      LibreOffice: https://de.libreoffice.org/download/download-libreoffice/
echo  Python 3 fuer Windows: https://www.python.org/downloads/windows/
echo.
echo  Oder starten Sie das Programm ueber die EXE. Hilfe steht in LIES-MICH-ZUERST.txt.
echo.
pause
exit /b 1

:: --- 3. Zusatzpakete pruefen, nur nach Zustimmung installieren --------------
:pakete
set "FEHLT="
for %%M in (%IMPORTS%) do (
    "%PYEXE%" %PYARG% -c "import %%M" >nul 2>&1
    if errorlevel 1 set "FEHLT=!FEHLT! %%M"
)
if not defined FEHLT goto :pakete_ok
echo.
echo  Es fehlen Zusatzpakete:!FEHLT!
echo  Das Programm braucht sie. Sie stehen in der Datei requirements.txt.
echo.
echo  Das passiert, wenn Sie J eingeben:
echo    Was:     pip installiert die Pakete aus requirements.txt
echo    Woher:   pypi.org, das offizielle Paketverzeichnis fuer Python
echo    Wohin:   nur in Ihr Benutzerkonto, keine Administratorrechte noetig
echo.
set "ANTW="
set /p "ANTW=Pakete jetzt installieren? J = ja, N = nein: "
if /i not "!ANTW!"=="J" goto :pakete_nein
"%PYEXE%" %PYARG% -m pip install --user --disable-pip-version-check -r "%~dp0requirements.txt"
if errorlevel 1 goto :pakete_fehler
:pakete_ok
goto :pakete_ende
:pakete_nein
echo.
echo  Ohne diese Pakete startet das Programm nicht. Installieren Sie sie spaeter von Hand:
echo    "%PYEXE%" %PYARG% -m pip install --user -r requirements.txt
echo.
pause
exit /b 1
:pakete_fehler
echo.
echo  Die Installation der Pakete ging nicht. Vermutlich fehlt das Internet.
echo  Pruefen Sie die Verbindung und starten Sie diese Datei noch einmal.
echo.
pause
exit /b 1
:pakete_ende
rem weiter
goto :tk_pruefen

:tk_pruefen
rem Kein Tkinter noetig.
goto :starten

:: --- 4. Programm starten -----------------------------------------------
:starten
if /i "%~1"=="--check" goto :systempruefung

:: Mindestversion der Pakete (Sicherheitsstand) pruefen
"%PYEXE%" %PYARG% "%~dp0%SKRIPT%" --pakete >nul 2>&1
if not errorlevel 1 goto :stiller_start
echo.
echo  Pillow, pypdfium2 oder pypdf sind aelter als die geforderte Mindestversion (Sicherheitsstand).
echo  certifi (Zertifikate fuer sichere Internetverbindungen) wird bei Bedarf mit installiert.
echo  Aeltere Fassungen haben bekannte Luecken beim Oeffnen praeparierter Dateien.
echo.
echo  Das passiert, wenn Sie J eingeben:
echo    Was:     pip aktualisiert die Pakete aus requirements.txt
echo    Woher:   pypi.org, das offizielle Paketverzeichnis fuer Python
echo    Wohin:   nur in Ihr Benutzerkonto, keine Administratorrechte noetig
echo.
set "ANTW="
set /p "ANTW=Jetzt aktualisieren? J = ja, N = nein: "
if /i not "!ANTW!"=="J" goto :pakete_nein
"%PYEXE%" %PYARG% -m pip install --user --disable-pip-version-check --upgrade -r "%~dp0requirements.txt"
if errorlevel 1 goto :pakete_fehler

:stiller_start
echo.
echo  Starte %NAME% ...
echo  Dieses Fenster schliesst sich gleich. %NAME% oeffnet sich in einem Browserfenster.
set "PYWEXE="
if /i "%PYEXE%"=="py" set "PYWEXE=pyw"
if /i "%PYEXE%"=="python" set "PYWEXE=pythonw"
if /i "%PYEXE%"=="python3" set "PYWEXE=pythonw"
if not defined PYWEXE set "PYWEXE=%PYEXE:python.exe=pythonw.exe%"
where "%PYWEXE%" >nul 2>&1
if errorlevel 1 if not exist "%PYWEXE%" goto :start_mit_konsole
start "" "%PYWEXE%" %PYARG% "%~dp0start_babierlos.pyw" %*
exit /b 0

:start_mit_konsole
"%PYEXE%" %PYARG% "%~dp0%SKRIPT%" %*
set "RC=!errorlevel!"
if not "!RC!"=="0" (
    echo.
    echo  Das Programm wurde mit einem Fehler beendet. Code: !RC!
    echo  Machen Sie ein Foto oder kopieren Sie den Text oben, falls Sie Hilfe brauchen.
    echo.
    pause
)
exit /b %RC%

:systempruefung
"%PYEXE%" %PYARG% "%~dp0%SKRIPT%" --check
pause
exit /b 0

:fehlt_skript
echo  FEHLER: %SKRIPT% liegt nicht im selben Ordner wie diese Startdatei.
echo  Entpacken Sie die ZIP-Datei ganz, bevor Sie die Startdatei anklicken.
echo.
pause
exit /b 1

:: --- Unterprogramm: Python suchen ---------------------------------------
:: Gesucht wird nur eine Python-Version ab 3.11, die auch wirklich laeuft.
:: Der Platzhalter aus dem Microsoft Store zaehlt nicht: er liefert beim Aufruf
:: mit Parametern einen Fehlercode und wird so ausgesondert.
:suche_python
set "PYEXE="
set "PYARG="
py -3 -c "import sys; sys.exit(0 if sys.version_info[:2] >= (3, 11) else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PYEXE=py"
    set "PYARG=-3"
    exit /b 0
)
python -c "import sys; sys.exit(0 if sys.version_info[:2] >= (3, 11) else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PYEXE=python"
    exit /b 0
)
python3 -c "import sys; sys.exit(0 if sys.version_info[:2] >= (3, 11) else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PYEXE=python3"
    exit /b 0
)
if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" (
    "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" -c "import sys" >nul 2>&1
    if not errorlevel 1 (
        set "PYEXE=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
        exit /b 0
    )
)
exit /b 1
