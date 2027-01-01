@echo off
rem Babierlos v1.14.1 - automatische Tests (laufen in temporaeren Ordnern, das echte Archiv bleibt unberuehrt)
cd /d "%~dp0"
py -m pip install -r requirements.txt
if errorlevel 1 (echo Paketinstallation fehlgeschlagen - Internet pruefen. & pause & exit /b 1)
rem 0.10.0: dazu die Tests des Scan-Moduls (test_babierlos_scan, test_babierlos_scandienst test_babierlos_msg)
rem 0.9.26: ab Python 3.12 zeigt unittest am Ende die 25 langsamsten Tests (Ursachensuche: Testlauf dauert lange)
rem Ergebnis in Datei (Ordner "Testergebnisse" neben dem Programmordner, nicht im Programmordner - sonst landet es im ZIP)
if not exist "..\Testergebnisse" mkdir "..\Testergebnisse"
set "ERG=..\Testergebnisse\testergebnis.txt"
set "OPT="
py -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)"
if not errorlevel 1 set "OPT=--durations 25"
echo Die Tests laufen (ca. 5 bis 10 Minuten). Ausgabe wird in die Datei geschrieben ...
py -m unittest -v %OPT% test_babierlos test_babierlos_scan test_babierlos_scandienst test_babierlos_msg test_babierlos_sprache test_babierlos_format test_babierlos_linux test_babierlos_handy test_babierlos_qr test_babierlos_zert test_babierlos_handyserver test_babierlos_handyapp > "%ERG%" 2>&1
echo.
echo ===== Ende der Ausgabe (letzte 15 Zeilen) =====
powershell -NoProfile -Command "Get-Content -Tail 15 -LiteralPath '%ERG%'"
echo.
echo Vollstaendiges Ergebnis: %~dp0..\Testergebnisse\testergebnis.txt
echo.
echo Ergebnis: "OK" = alles bestanden. "skipped" = uebersprungen, z. B. Tests nur fuer Linux, Testattrappen oder fehlendes Tesseract - kein Fehler.
pause
