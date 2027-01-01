# Babierlos v1.14.1

Dokumentenarchiv („papierloses Büro“) für Windows – Einzelplatz, lokal, offene Formate (PDF + JSON).
Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic) · © 2027 · Nutzung auf eigene Gefahr, keine Haftung.  
Symbol und Logo: © 2026 Bernhard Lickert (Hinweise in THIRD-PARTY-NOTICES.txt, Abschnitt F).  
Lizenz: GPL-3.0-or-later, Text in der Datei `LICENSE`.  
Der Code wurde von der KI Claude (Anthropic) geschrieben. Idee, Anforderungen und Praxistests: Bernhard Lickert. Die urheberrechtliche Einordnung ist nicht abschließend geklärt.

> **Bitte vorab lesen – was Babierlos nicht ist:** Ein privates Archiv für den Einzelplatz, **kein zertifiziertes System**. Die abgelegte PDF sind durchsuchbare PDF und standardmäßig **kein PDF/A**; PDF/A-2b gibt es nur auf Wunsch und nur mit Ghostscript (eigene Teilprüfung, kein PDF/A-Validator). Das Programm erfüllt **nicht die GoBD-Anforderungen** an eine revisionssichere Archivierung; für steuerrelevante, aufbewahrungspflichtige Unterlagen ersetzt es die dafür vorgesehenen Verfahren nicht. Originale erst vernichten, wenn die digitale Fassung geprüft und gesichert ist.
> **Teststand und Grenzen:** (1) Babierlos erfüllt nicht die GoBD-Anforderungen. Es ist für die private Nutzung gedacht, nicht für Vereine und nicht für steuerlich aufbewahrungspflichtige Buchhaltung. (2) Geprüft wurde nur auf dem Rechner des Autors und in einer frischen Windows-Sandbox: Zusatzprogramme installieren, Sicherung auf einen Ordner mit Wiederherstellung, deutsche Texterkennung und Scannen. Am 10.11.2026 kamen auf dem Rechner des Autors hinzu: Sicherung, Prüfen und Zurückspielen auf USB-Platte, USB-Stick und ein NAS-Netzlaufwerk (UNC-Pfad); beim abgezogenen Stick erschien eine klare Fehlermeldung, nach dem Wiederanstecken wurden nur neue Dateien kopiert. Auf einem fremden Rechner ist Babierlos nicht geprüft. (3) HEIC-Fotos von echten Handys sind ungeprüft (geprüft nur mit einer erzeugten Testdatei). (4) Die EXE ist nicht signiert; Windows kann beim ersten Start SmartScreen oder Smart App Control zeigen (Hilfe: `LIES-MICH-ZUERST.txt` und Handbuch, Abschnitt „Das Programm startet nicht?“). (5) Der Ausweg `start_babierlos.bat` für den Fall, dass Smart App Control die EXE sperrt, wurde nicht auf einem Rechner mit aktivem Smart App Control geprüft. (6) Ebenfalls ungeprüft: ein echter Netzausfall während der Sicherung, ein Abbruch mitten im Kopieren, ein USB-Stick mit anderem Laufwerksbuchstaben, ein als Laufwerksbuchstabe verbundenes Netzlaufwerk und andere Windows-Editionen. Bitte vor dem Einsatz mit echten Unterlagen eine Datensicherung außerhalb des Programms anlegen.

## Schnellstart
**Debian 13 (64 Bit):** die Datei `babierlos_….deb` doppelklicken und „Installieren“ wählen (ab 1.12.0). Die folgenden Schritte gelten für Windows.

1. Python 3.11+ installieren (mit „py launcher“): https://www.python.org/downloads/windows/
2. Tesseract-OCR installieren – Sprachpaket **German** mitinstallieren:
   Installer https://github.com/tesseract-ocr/tesseract/releases/download/5.5.3/tesseract-ocr-w64-setup-5.5.3.20260724.exe
   (Download-Seite, immer aktuell: https://github.com/UB-Mannheim/tesseract/wiki)
   Deutsche Sprachdatei nachträglich: https://github.com/tesseract-ocr/tessdata_fast/raw/main/deu.traineddata
   → nach `C:\Program Files\Tesseract-OCR\tessdata` kopieren (Administratorrechte).
   Optional HEIC-Fotos: `py -m pip install pi-heif` (Python-Version; ein bereits installiertes pillow-heif wird weiter erkannt). **Für die EXE wirkt pip nicht** – `build_babierlos.bat` baut seit 0.7.2 pi-heif (nur Lesen, LGPL/BSD) statt pillow-heif mit ein.
   **Optional – nur für Word-, Excel-, OpenDocument-Dateien (.docx, .doc, .odt, .xlsx …):** LibreOffice installieren, es wandelt sie beim Import im Hintergrund in PDF um. Ohne LibreOffice werden solche Dateien mit einer Meldung abgelehnt; PDF, Bilder, E-Mails gehen auch ohne.
   Download: https://de.libreoffice.org/download/download-libreoffice/
   Gilt auch für die EXE: **LibreOffice und Tesseract sind nicht in der EXE enthalten** und müssen separat installiert werden (Stand: Einstellungen → Versionen prüfen / aktualisieren).
3. `start_babierlos.bat` doppelklicken (sucht Python und fragt, bevor sie fehlende Pakete oder Python installiert). Dokumentenordner wählen. Fertig.
   Systemprüfung mit Statusanzeige und Download-Links: `start_babierlos.bat --check` bzw. im Programm unter Einstellungen → Versionen prüfen / aktualisieren.
4. **Empfohlene Startart im Alltag: die EXE.** `build_babierlos.bat` baut `EXE\babierlos_v1_14_1.exe`; die EXE darf dort bleiben oder an einen festen Ort kopiert werden und startet per Doppelklick – zum Laufen ist kein Python nötig. Blockiert Windows die EXE (Smart App Control), hilft Schritt 3 mit `start_babierlos.bat`, siehe `LIES-MICH-ZUERST.txt`. Für „Mit Windows starten“ die EXE vor dem Einschalten an ihren endgültigen Ort legen.

Ausführliche Anleitung: `Handbuch.html` (auch im Programm unter Hilfe → Handbuch öffnen).

## Lizenz
Babierlos steht unter der GNU General Public License, Version 3 oder – nach Ihrer Wahl – jeder späteren Version (GPL-3.0-or-later). Den Lizenztext enthält die Datei `LICENSE`. Sie dürfen das Programm nutzen, ändern und weitergeben. Wer eine geänderte Fassung weitergibt, muss sie ebenfalls unter der GPL anbieten und den Quellcode mitliefern. Es gibt keine Gewährleistung; Nutzung auf eigene Gefahr. Die eingebauten Fremdbestandteile behalten ihre eigenen Lizenzen (`THIRD-PARTY-NOTICES.txt`).

## Wie das Programm geprüft wird
- **Automatische Tests:** Zu Babierlos gehören automatische Tests (`run_test.bat`). Sie laufen vor jeder Auslieferung unter Windows. Wie viele Tests liefen und mit welchem Ergebnis, steht je Version im `CHANGELOG.md`.
- **Übersprungene Tests:** Manche Tests laufen nur, wenn eine Voraussetzung da ist (Linux oder macOS, Node.js, Chromium, Outlook-Beispieldateien). Fehlt sie, meldet der Lauf „übersprungen“. Das ist kein Fehler, aber dieser Teil ist dann nicht geprüft.
- **Prüfung des Quelltexts:** Der Quelltext wird mit dem Werkzeug CodePruefer-BL geprüft. Meldungen, die Claude geprüft und als harmlos eingestuft hat, stehen mit Begründung in `codepruefer_geprueft.json`. Neue Meldungen erscheinen weiterhin.
- **Von Hand geprüft:** Auf dem Rechner des Autors unter Windows und unter Debian 13 mit KDE Plasma (Wayland). Für Linux ist belegt: Einrichtung, Scannen über eSCL, Volltextsuche, Symbol im Infobereich. Nicht belegt: überwachter Ordner unter Linux.
- **Nicht geprüft:** Fremde Rechner, andere Windows-Fassungen und das Verhalten der EXE mit Smart App Control auf anderen Geräten.

## Neu in 1.14.1 – Überarbeitete Beispiele
- „Über Babierlos“ zeigt jetzt die Lizenztexte der eingebauten Pakete. Sonst ändert sich am Programm nichts. Dokumente und Einstellungen bleiben unverändert.
- Beispiele in Handbuch, Regel-Hilfe und Tests sind überarbeitet.
- Der Quelltext ist für die Veröffentlichung auf GitHub vorbereitet, mit Startseite und Formularen für Fehlermeldungen.

## Neu in 1.14.0 – Schneller bei großen Beständen
- **Importieren und Öffnen warten nicht mehr auf das Lernen.** Bei mehreren tausend Dokumenten hielt Babierlos nach dem Speichern oft sekundenlang an, weil es Typen, Themen und Korrespondenten neu lernte. Jetzt lernt es im Hintergrund weiter, während Sie arbeiten.
- Vorschläge für Typ, Thema und Korrespondent erscheinen bei großen Beständen kurz nach dem Öffnen des ersten Dokuments. Bis das Neulernen fertig ist, gilt der bisherige Stand.
- `Inhaltsverzeichnis.html` wird bei sehr großen Beständen seltener geschrieben. Beim Öffnen der Seite und beim Beenden ist sie immer aktuell.
- **Windows: „Im System-Viewer“ kommt nach vorn.** Bisher blinkte der Viewer nur in der Taskleiste, wenn er schon offen war (zum Beispiel Edge).

## Neu in 1.13.1 – Posteingang und Liste berichtigt
- **Jedes Dokument steht nur an einer Stelle:** im Posteingang oder unter „Alle Dokumente“. Speichern bringt es zu „Alle Dokumente“, „Rückgängig“ zurück in den Posteingang. Die Suche findet beide.
- **Speichern heißt erledigt:** Ein Dokument verlässt beim Speichern immer den Posteingang, auch wenn Sie nichts geändert haben. Setzen Sie den Haken „Zu prüfen“ selbst, bleibt es dort.
- Die Liste zeigt kein Dokument mehr doppelt, wenn Sie ein Datum ändern und danach weitere Dokumente laden.
- Geteilte E-Mails: Die Anhänge stehen nur noch unter dem ersten Teil.
- Windows: „Inhaltsverzeichnis öffnen“ nutzt jetzt den Browser, in dem Babierlos läuft, wie unter Linux.
- Ein Geburtsdatum im Text wird nicht mehr zum Dokumentdatum.

## Neu in 1.13.0 – Importierte Ordner in der Seitenleiste
- **Neu: Abschnitt „Importierte Ordner“** in der Seitenleiste. Ein Klick zeigt die Dokumente aus diesem Ordner samt Unterordnern. Der Ordner selbst wird dabei weder gelesen noch geändert.
- **Neu: Kennzeichnung in der Liste.** Ein farbiger Streifen und der Ordnername zeigen, welche Dokumente aus einem importierten Ordner stammen. Ins Fenster gezogene Dateien bleiben ohne Zeichen, weil ihr Ordner nicht bekannt ist.
- Das gilt auch für Dokumente, die Sie früher über den Ordnerimport geholt haben. Beim ersten Start baut Babierlos dafür den Suchindex einmal neu auf.
- Der Filter lässt sich mit Suche und anderen Filtern kombinieren und in einer Ansicht speichern.
- Die Statusleiste nennt Tesseract nur noch, wenn die Texterkennung fehlt. Fahren Sie mit der Maus über die gelbe Warnung, erscheint der Grund. Version und Sprachen stehen weiter in der Systemprüfung.
- Linux: Das Inhaltsverzeichnis öffnet sich in einem weiteren Fenster des Babierlos-Browsers. Bisher kam es unbemerkt als Tab im Standardbrowser hinzu.

## Neu in 1.12.0 – Debian-Paket, Linux-Ansicht, schmale Seitenleiste
- **Neu: Debian-Paket (.deb) für Debian 13** (64 Bit): herunterladen, doppelklicken, „Installieren“. Start aus dem Anwendungsmenü; eine Installation durch `install.sh` kann beim ersten Start abgelöst werden. Handbuch, Abschnitt „Unter Linux“.
- Unter Linux zeigt das Programm keine Windows-Installer, Windows-Downloads oder Windows-Begriffe mehr.
- Schmale Seitenleiste: Lange Überschriften wie „Korrespondenten“ überdecken den Stift nicht mehr; der waagrechte Rollbalken entfällt.
- Kasten „Fälligkeiten“: Bei schmaler Liste rücken beide Knöpfe zusammen in eine neue Zeile.
- Datumsfelder haben rechts ein Kalendersymbol: Ein Klick öffnet den Kalender.
- „Freier Platz“ in der Systemprüfung steht im eingestellten Zahlenformat (deutsch mit Komma), „App-Fenster“ ist richtig geschrieben.
- Debian-Paket: Beim Programmstart steht „Paket-Installation“; der Text zum Update-Ordner sagt, dass mit der `.deb` installiert wird.
- Dateigrößen erscheinen im eingestellten Zahlenformat (deutsch „1,4 MB“).
- Hinweistexte nennen den Menüpunkt richtig: *Hilfe → Babierlos beenden*.
- Eingangsordner: Bleiben die Dateien dort liegen („verschieben“ aus), prüft Babierlos sie nicht mehr alle paar Sekunden erneut.
- Einstellungen → Import: Die Ordnerliste „Bisherige Dokumente“ heißt „Bereits importierte Ordner“. Sie sagt jetzt deutlich, dass ein Eintrag nichts importiert, und führt mit einem Knopf zum Import.

## Neu in 1.11.3 – Fehlerkorrektur
- Wer das Fenster schloss und es gleich wieder öffnete (innerhalb von etwa 8 Sekunden), sah „127.0.0.1 refused to connect“, und Babierlos war beendet. Jetzt wartet das Programm auf das neue Fenster. Dasselbe gilt für das Handbuch und für das Anklicken einer Meldung.

## Neu in 1.11.2 – Fehlerkorrekturen
- **Öffnen** (Symbol im Infobereich oder zweiter Start) holt nur noch das Programmfenster nach vorn. Vorher galt jedes Browserfenster, dessen Titel mit „Babierlos“ beginnt, als Programmfenster; dann geschah scheinbar nichts.
- Das Menü **Original** wird nicht mehr abgeschnitten, auch nicht, wenn das Fenster bei offenem Menü schmaler wird.
- Im Suchfeld steht nur noch ein Löschkreuz.
- Handbuch: Neue Anleitung **Einzelne Seite löschen (entfernen)**; der Satz zu den englischen Fassungen ist berichtigt.

## Neu in 1.11.1 – Kleine Korrekturen
- Im Suchfeld steht nur noch ein Löschkreuz.
- Das Menü **Original** wird rechts nicht mehr abgeschnitten.
- Handbuch: Neue Anleitung **Einzelne Seite löschen (entfernen)**; der Hinweistext am Knopf „Seiten bearbeiten“ sagt jetzt „löschen“.
- Handbuch: Der Satz, es gebe Handbuch und README nur auf Deutsch, ist berichtigt.

## Neu in 1.11.0 – Vom Handy übergeben (erster Versuch)
- **Neu, optional, standardmäßig aus:** Mit dem Knopf **Vom Handy** in der Kopfleiste öffnet Babierlos für wenige Minuten eine verschlüsselte Verbindung im Heimnetz. Handy-Kamera auf den QR-Code richten, Seite öffnen, Dokument fotografieren oder PDF wählen, am Ende **Fertig**. Mehrere Fotos werden zu **einem** PDF; es landet im Unterordner `handy` des Eingangsordners und wird von dort mit der Herkunft „Foto“ importiert.
- Das Handy bedient Babierlos nicht; es kann nur Fotos (JPEG, PNG, HEIC), PDF und E-Mail-Dateien (.eml) abliefern (höchstens 30 Dateien, 25 MB je Datei, 150 MB je Übergabe). Nur im Heimnetz, nicht von außerhalb. Der Anschluss ist nur während der Übergabe offen (5, 10, 15 oder 30 Minuten einstellbar, Standard 15; jede Aktivität startet die Zeit neu).
- **Warnseite im Handy-Browser:** Die Verbindung ist verschlüsselt, das Zertifikat stammt aber vom eigenen PC (je Übergabe neu). Darum warnt der Browser; das Handbuch (Abschnitt „Vom Handy übergeben“) erklärt Schritt für Schritt, wie es für Android (Chrome) und iPhone (Safari) weitergeht.
- Voraussetzungen: Eingangsordner wird überwacht (*Einstellungen → Import*); Python-Paket `cryptography` (neu in `requirements.txt`, in der EXE eingebaut). Einschalten: *Einstellungen → Import → Handy-Übergabe (optional)* oder über den Knopf selbst.
- **Teststand:** Vom Autor mit der Windows-EXE und einem Android-Handy (Chrome) im Heimnetz geprüft, auch mit eingeschaltetem VPN: Foto und PDF übergeben und importiert. Ebenso unter Debian 13 mit KDE (Update mit `install.sh`). **Nicht** geprüft: iPhone, weitere Android-Geräte, andere Linux-Systeme, E-Mail-Dateien (.eml) von einem echten Handy. Es ist ein erster Versuch.

## Neu in 1.10.0 – Ein Knopf „Original“ mit Menü
- Im geöffneten Dokument stehen statt der drei Knöpfe je Original (öffnen, im Ordner, speichern; bei zwei Originalen sechs) ein Knopf **Original** mit Menü. Bei mehreren Originalen zeigt das Menü je Original eine Gruppe mit Nummer und Dateiname. Sonst ändert sich nichts.

## Neu in 1.9.1 – Rückfrage vor neuem Dokumentenordner, Linux: Umstieg und Installer
- **Nur wenn Sie unter Linux von Babierlos-BL (1.8.1 und älter) umgestiegen sind:** Der alte Menüeintrag „Babierlos-BL“ und der Ordner `~/.local/share/Babierlos-BL` der alten Fassung bleiben bestehen. Der alte Menüeintrag startet weiter die alte Version (vom Autor beobachtet).
- Vor dem Entfernen sichern: Notieren Sie in der alten Fassung unter *Einstellungen* den Dokumentenordner, die Programmpfade und den Scanner, und exportieren Sie die Einstellungen (*Einstellungen übertragen*). Den Dokumentenordner können Sie zusätzlich vorübergehend woanders hin kopieren. Die Deinstallation berührt ihn nicht; die Kopie braucht so viel Platz wie er selbst.
- Entfernen: Starten Sie im Ordner der alten Fassung `./install.sh --deinstallieren` (fehlt der Ordner, entpacken Sie deren ZIP erneut). Das entfernt Programm, Menüeintrag und Autostart-Eintrag der alten Fassung. Die Frage, ob auch die alten Einstellungen gelöscht werden sollen, beantworten Sie mit „Nein“, bis die Sicherung abgeschlossen ist.
- `install.sh`: Brechen Sie ab (Strg+C, Fenster schließen), schreibt der Installer einen Eintrag ins Protokoll (`installer.log`) und sagt, wie weit er war. Vor Ihrer Zustimmung heißt das: Es wurde nichts installiert. Außerdem steht im Protokoll, welche Zusatzprogramme Sie gewählt haben.
- Dokumentenordner: Tragen Sie einen Pfad ein, den es nicht gibt (etwa durch einen Tippfehler), fragt das Programm erst nach, ob dort ein neuer, leerer Dokumentenordner angelegt werden soll. Vorher wurde er still angelegt. Ohne Frage bleiben ein vorhandener Ordner und der unveränderte Vorschlag im Willkommensfenster.

## Neu in 1.9.0 – Name „Babierlos“, klarere Hinweise im Handbuch
- Das Programm heißt jetzt **Babierlos** (vorher Babierlos-BL): in Fenstern, Meldungen, Dateinamen und Ordnern.
- **Nur wenn Sie eine frühere Fassung benutzt haben (Babierlos-BL, 1.8.1 und älter):** Wegen der Namensänderung gelten die drei folgenden Punkte zum Umstieg. Wer Babierlos neu einrichtet, überspringt sie.
- Umstieg, Ordner: Der Ordner für Einstellungen und Suchindex heißt jetzt `Babierlos`. Beim ersten Start wählen Sie Ihren bisherigen **Dokumentenordner** aus; er wird nicht verändert. Der Suchindex wird neu aufgebaut.
- Umstieg, Einstellungen: Möchten Sie sie behalten, exportieren Sie sie in der alten Fassung (*Einstellungen → Einstellungen übertragen*) und importieren Sie sie in der neuen. Dokumentenordner, Programmpfade und Scanner richten Sie neu ein. Pfade mit „Babierlos-BL“ im Namen werden unverändert übernommen.
- Umstieg, Autostart: Prüfen Sie Ihren Autostart. Ein Eintrag „Babierlos-BL“ der alten Fassung bleibt gegebenenfalls bestehen und kann von Hand entfernt werden.
- „Belege prüfen“ sagt jetzt, was geprüft wurde: „Bei m stimmt die PDF mit der gespeicherten Prüfsumme überein.“
- Handbuch: neue Kästen „Drei Orte“, „Welcher Weg passt zu meinem Scanner?“ (auch für Scanner-Programme, die den Zielordner selbst festlegen) und „Was ist eine E-Rechnung, und kann Babierlos damit umgehen?“.
- Neu in dieser Datei: Abschnitt „Wie das Programm geprüft wird“, ein Satz zur KI-Unterstützung beim Quelltext. Die Fremdlizenzen stehen aktualisiert in `THIRD-PARTY-NOTICES.txt`.

## Neu in 1.8.1 – Lizenz GPL-3.0-or-later
- Babierlos-BL steht jetzt unter der GPL (Version 3 oder später). Die Datei `LICENSE` liegt im Programmordner und in der EXE; der Dialog „Über Babierlos-BL“ zeigt die Lizenz und verweist auf den Lizenztext.
- Die Aussage zu den Kosten einer Signatur in `LIES-MICH-ZUERST.txt` und im Handbuch war falsch und ist berichtigt: Eine Signatur ist nur von einer anerkannten Stelle nach einer Prüfung und zu bestimmten Bedingungen zu bekommen. Diese EXE ist weiterhin nicht signiert; **Smart App Control** (Windows 11) kann sie deshalb sperren – Hinweise dazu stehen in `LIES-MICH-ZUERST.txt` und im Handbuch unter „Das Programm startet nicht?“.
- Am Verhalten des Programms ändert sich sonst nichts.

## Neu in 1.8.0 – Prüfsumme der PDF und „Belege prüfen“
- Beim Ablegen berechnet das Programm eine Prüfsumme (SHA-256) der PDF und speichert sie in der Metadaten-Datei (`pdf_sha256`); ändert das Programm die PDF selbst, wird sie neu berechnet.
- Neu im Dialog „Dokumentenordner prüfen und reparieren“: **Belege prüfen**. Vergleicht PDF und Originale mit den gespeicherten Prüfsummen, **verändert nichts**, ist abbrechbar. „Weicht ab“ heißt nicht „falsch“ (siehe Handbuch, Abschnitt „Belege prüfen“).
- Dokumente aus früheren Versionen haben noch keine Prüfsumme; sie werden nur gemeldet. Erst der Knopf „Fehlende Prüfsummen nachtragen und prüfen“ schreibt sie (hält nur den heutigen Stand fest).
- **Kein Zertifikat, keine Zusicherung nach GoBD.** Der Dokumentenordner bleibt frei änderbar; die Prüfsumme bemerkt Änderungen, sie verhindert keine. Neues Feld in der JSON-Datei, Format-Version bleibt 1.

## Neu in 1.7.4 – Englisches Handbuch vollständig
- Nur Texte. `Handbuch.en.html` ist jetzt das vollständige englische Handbuch (Entwurf von Claude, die deutsche Fassung bleibt die Referenz); bis 1.7.3 lag nur eine Kurzfassung bei. Am Programm ändert sich nichts.

## Neu in 1.7.3 – Linux: E-Mail-Import als geprüft vermerkt
- Nur Texte. `LIES-MICH-LINUX.txt` und Handbuch nennen den E-Mail-Import unter Linux als geprüft (Debian 13/KDE Plasma, Wayland, Version 1.7.2). Am Programm ändert sich nichts.

## Neu in 1.7.2 – Linux: keine falsche Meldung „läuft bereits“
- Nach dem Schließen des Fensters mit dem Kreuz öffnete ein Doppelklick auf das Symbol das Fenster und meldete trotzdem „läuft bereits – in der Taskleiste anklicken“. Die Meldung unterbleibt jetzt, solange das Fenster erst startet. Gleichzeitige Anfragen an KWin laufen außerdem nacheinander. Unter Linux nach dem Entpacken einmal `chmod +x install.sh start_babierlos_bl.sh` ausführen (Ausführrecht).

## Neu in 1.7.1 – Linux: keine Übersetzungsleiste mehr
- Unter Linux (Chromium-Fenster) bot das Programmfenster bei englischer Oberfläche eine Übersetzung an; danach fand das Programm sein Fenster nicht mehr und meldete „läuft bereits – in der Taskleiste anklicken“. Die Seite verbietet die Übersetzung jetzt, die Seitensprache folgt der Oberfläche, und die Fenstersuche erkennt das Programmfenster auch an seiner Fensterklasse.

## Neu in 1.7.0 – Filter auf das Dokumentdatum
- Im Filter-Fenster gibt es unter „Eigene Felder“ die neue Zeile „Dokumentdatum“: hat einen Wert, ohne Wert, heute, gestern, in den letzten 7 oder 30 Tagen, in diesem Monat oder „von – bis …“. Ein einzelner Tag: dasselbe Datum bei „von“ und „bis“ eintragen.
- „von“ und „bis“ bei eigenen Datumsfeldern sind jetzt ebenfalls Textfelder im Programmformat mit Kalender (Doppelklick); in 1.6.0 war es dort noch das Datumsfeld des Browsers.
- Der Filter wirkt wie jeder Filter: Chip in der Liste, „Alle Filter entfernen“, gespeicherte Ansichten (relative Angaben rechnen sich jeden Tag neu).

## Neu in 1.6.0 – Format und Währung je Programm
- Neue Einstellungen „Datums- und Zahlenformat“ (wie die Oberfläche, Deutsch, English UK, English US) und „Standardwährung“ (Euro, Dollar, Pfund, Franken u. a.): wirken auf Anzeige und Eingabe; Datumsfelder sind Textfelder im gewählten Format mit Kalender per Doppelklick.
- Beträge in einer anderen als der Standardwährung werden nicht vorgeschlagen und nicht umgerechnet.
- Erkennung englischer Daten, Beträge und Zahlungsfristen im Dokumenttext; bei mehrdeutigen Daten (03/04/2026) entscheidet das Format.
- Englische Ordner: Platzhalter in Dateinamen `no-date`, `Unknown`, `Document`; die lesbare PDF einer E-Rechnung mit englischem Datum und englischen Zahlen. Deutsche Ordner und bestehende Dateien bleiben unverändert.

## Neu in 1.5.0 – Englische Oberfläche vollständig
- Die Meldungen, die das Programm beim Import und bei Prüfungen selbst erzeugt (Hinweise, Fehlertexte, Gründe der Erkennung, Warnungen zu Quellen und Bildern), erscheinen in der englischen Oberfläche jetzt auf Englisch.
- Die lesbare PDF zu einer E-Rechnung und Notizen, die im Dokument gespeichert werden, folgen der Sprache des Dokumentenordners; angezeigte Meldungen folgen der Sprache der Oberfläche.
- Das Protokoll, die Erkennungsmuster für deutsche Belege und gespeicherte Werte bleiben deutsch. Zahlen und Datum in der E-Rechnungs-PDF eines englischen Ordners sind noch deutsch geschrieben.
- Die englischen Texte hat niemand mit Englisch als Muttersprache gelesen.

## Neu in 1.4.2 – Englische Oberfläche bereinigt
- In der englischen Oberfläche erschienen „erledigt“ (bei einer Fälligkeit) und die Status-Wörter der Systemprüfung noch auf Deutsch; jetzt sind sie übersetzt. Dasselbe gilt für einige Angaben in der Systemprüfung (benötigte Mindestversion, Hinweis zum deutschen Sprachpaket von Tesseract) und eine Fehlermeldung zu Tags. Deutsch bleibt wortgleich.
- Bekannte Lücke: Einzelne Meldungen, die das Programm beim Import und bei Prüfungen selbst erzeugt, erscheinen auch in der englischen Oberfläche noch auf Deutsch.

## Neu in 1.4.1 – Hinweis nach dem Wechsel der Sprache
- Wer die Sprache der Oberfläche ändert, bekommt nach dem Speichern einen Hinweis: Die Wahl gilt erst nach einem Neustart. Läuft das Programm im Infobereich weiter, genügt es nicht, das Fenster zu schließen; das Symbol im Infobereich per Rechtsklick → Beenden schließen und Babierlos-BL danach wieder öffnen. Der Satz unter der Einstellung sagt dasselbe. Der Hinweis erscheint nur, wenn die Sprache wirklich geändert wurde.

## Neu in 1.4.0 – Linux und Sprachen
- Linux: Babierlos-BL läuft jetzt auch unter Linux (Debian/Ubuntu mit KDE Plasma). `install.sh` richtet Programm, eigene Python-Umgebung und Menüeintrag ein; dazu Autostart und ein Symbol im Infobereich. Vom Autor auf einem Rechner mit Debian 13 und KDE Plasma (Wayland) geprüft, andere Systeme nicht. Windows bleibt die Hauptplattform, die EXE gibt es nur dafür.
- Das Programmfenster nutzt mit Chromium, Chrome oder Edge ein eigenes Browserprofil (Ordner `browser-profil` im Datenordner); Fenstergröße und Zoom beginnen einmal neu, und im Profil ist nichts angemeldet. Mit Firefox gibt es keinen App-Modus; das Programm weist darauf hin.
- Oberflächensprache wählbar (Einstellungen → Sprache der Oberfläche: Wie das System, Deutsch, English; wirkt nach dem Neustart). Das Englisch ist ein Entwurf und von niemandem mit Englisch als Muttersprache gelesen.
- Die Sprache des Dokumentenordners (Typen, Themen, Standardfelder, Regeln) wird beim Anlegen gewählt und ändert sich danach nie; ein Ordner aus einer älteren Version gilt als deutsch. Texte im Ordner selbst (`LIES_MICH.txt`, `Inhaltsverzeichnis.html`, Hinweiszeilen in `konfig`) folgen dieser Sprache.
- Datum und Zahlen in der englischen Oberfläche: `15 Oct 2026`, `€1,234.56`. Gespeichert wird unverändert; Deutsch bleibt wie bisher.
- Scanner: Geräte, die sich nur über IPv6 melden, werden gefunden. Ist das Gerät nicht erreichbar, nennt das Programm das in verständlichen Worten. Beim Wechsel auf einen anderen Scanner verwirft es das alte Zertifikat selbst.
- Das Handbuch aus dem Menü am Symbol im Infobereich öffnet sich im Programmfenster.
- Sicherheit: Das Python-Paket pypdf muss mindestens in Fassung 7.3.1 vorliegen (bisher 6.21.4).
- Korrigiert: Die Marke im Inhaltsverzeichnis heißt jetzt „E-Mail mit 2 Anhängen“ (vorher „Anhangänge“).
- Englische Fassungen (von Claude geschrieben, ungeprüft): `Handbuch.en.html` ist das vollständige englische Handbuch (seit 1.7.4 im ZIP; die deutsche Fassung bleibt die Referenz), `README.en.md` eine Kurzfassung des README; in der englischen Oberfläche öffnet „Handbuch öffnen“ das englische Handbuch.

## Neu in 1.3.0 – Suche, Kopfleiste, Systemprüfung
- Suche: links im Suchfeld wählen, wo gesucht wird (Alles, Titel, Korrespondent, Tags, Notiz). Das Suchfeld ist hervorgehoben, solange gesucht wird; die Liste zeigt „12 von 357 Dokumenten“.
- Kopfleiste in zwei Zeilen: Importieren und Scannen als Gruppe neben dem Suchfeld; „Regeln“ im Menü Verwalten, Erscheinungsbild im Menü Ansicht.
- Systemprüfung: Download-Knöpfe sind nur dunkel, wenn etwas zu tun ist.
- Die Änderungen aus 1.2.0 (E-Mails als Dokumentgruppe) und 1.2.1 (verständlichere Ordner-Einstellungen) sind enthalten; beide Versionen wurden nicht veröffentlicht.

## Neu in 1.2.1 – Verständlichere Ordner-Einstellungen (nicht veröffentlicht, in 1.3.0 enthalten)
- Einstellungen → Import: Der Eingangsordner ist jetzt als Ordner „für neue Dokumente“ beschriftet.
- Die Ordnerliste, die bisher „Quellordner“ hieß, heißt „Bisherige Dokumente“. Sie zeigt die Pfade, erklärt, dass Sie diese Einträge nach dem Import nicht mehr brauchen und dass Entfernen weder die Ordner noch Ihr Archiv löscht.
- „Quelle abgleichen“ heißt „Gelöschte Originale suchen“ (Menü Verwalten und Einstellungen). Die Funktion selbst ist unverändert.
- Das Handbuch erklärt den Unterschied zwischen Eingangsordner und bisherigen Dokumenten in einer Tabelle.
- Im Papierkorb haben Mail und Anhänge jetzt denselben bordeaux-roten Rand wie die übrigen Papierkorb-Zeilen (vorher blau).
- Die Rückfrage beim Löschen einer Mail nennt einen einzelnen Anhang in der Einzahl („gehört ein Anhang …“).
- Der Titel eines Anhangs wird in der Liste nicht mehr abgeschnitten.
- Der Knopf „In den Papierkorb“ bzw. „Wiederherstellen“ steht jetzt auch oben im Dokument.

## Neu in 1.2.0 – E-Mails als Dokumentgruppe, Originalnamen, keine Leerseiten bei HTML-Mails
- E-Mails (.eml): Die Mail ist ein eigenes Dokument (Kopfzeilen und Mailtext, Original = die .eml). Bild-Anhänge werden Seiten dieses Dokuments; PDF-, Office- und sonstige Anhänge werden eigene Dokumente mit Querverweis („Anhänge: …“ bzw. „Gehört zur E-Mail: …“). Bisher wurde bei einer Mail mit PDF-Anhang nur der Anhang archiviert.
- Im Inhaltsverzeichnis stehen die Anhänge eingerückt unter ihrer Mail; Suche, Filter und Sortierung behandeln die Gruppe gemeinsam.
- In der Dokumentliste trägt die Mail die Marke „E-Mail mit N Anhängen“, ihre Anhänge stehen eingerückt darunter („Anhang einer E-Mail“); der Titel eines Anhangs lautet „Betreff – Anhang: Dateiname“. Im Dokument steht ein Kasten mit dem Knopf „Alles zusammenfügen“ (ein Dokument aus Mail und Anhängen; die einzelnen kommen in den Papierkorb).
- Der Suchindex wird beim ersten Start von 1.2.0 einmal neu aufgebaut.
- Beim Löschen einer Mail fragt das Programm, ob die Anhänge auch in den Papierkorb sollen; bei „Nein“ bleiben sie als eigene Dokumente. Die Frage kommt auch in der Sammelleiste („In den Papierkorb“), wenn eine Mail markiert ist, ihre Anhänge aber nicht.
- Früher importierte Anhänge lassen sich nachholen: dieselbe .eml noch einmal importieren (die Anhänge werden zugeordnet, nicht doppelt angelegt). Bilder aus Mails, die vor 1.2.0 importiert wurden, bleiben eigene Dokumente und kommen beim erneuten Import zusätzlich als Seiten des Mail-Dokuments.
- HTML-Mails ergeben keine Leerseiten mehr: Zeilenumbrüche im Quelltext zählen nicht mehr als Absätze (eine PayPal-Beleg-Mail: 2 statt 11 Seiten).
- Im Dokument zeigt der Knopf „Original im Ordner“ die Originaldatei im Explorer, im richtigen Jahresordner und markiert.
- Originalnamen: Im Inhaltsverzeichnis ist der ursprüngliche Dateiname ein Link auf die Datei in „originale“; neuer Abschnitt „Originale“ (Name → Datei); Starthilfe LIES_MICH.txt im Ordner „originale“; im Menü Verwalten die Einträge „Inhaltsverzeichnis öffnen“ und „Originale öffnen“.
- Das Fenster „Systemprüfung“ heißt „Systemprüfung – Versionen und Downloads“; der Hinweis bei fehlendem LibreOffice nennt „Einstellungen → Import → Office-Dateien“.
- Dokumentenordner aus früheren Versionen bleiben lesbar (nur neue Felder in „herkunft“).

## Neu in 1.1.0 – Fassungen von LibreOffice und Tesseract in den Einstellungen
- Einstellungen → Import zeigt die Fassung von LibreOffice („Version 26.8.3“) und Tesseract. Ist LibreOffice zu alt, wird die Box gelb („Veraltet: mindestens … nötig“) mit Download-Link und „Schritte anzeigen“. Bisher stand dort nur der Pfad.
- Der Knopf „Systemprüfung“ heißt in den Einstellungen und im Import-Fenster „Versionen prüfen / aktualisieren“ und ist hervorgehoben, solange ein Zusatzprogramm veraltet ist.
- Das Import-Fenster zeigt bei veraltetem LibreOffice denselben Hinweis (der Import funktioniert weiter).
- Enthält die Änderungen aus 1.0.2 (neue Mindeststände); Dokumentenordner und Einstellungs-Export bleiben unverändert lesbar.

## Neu in 1.0.2 – Fehlerbehebung: neue Mindeststände für LibreOffice und pypdf
- LibreOffice gilt in der Reihe 26.8 jetzt erst ab 26.8.3 als aktuell genug (bisher 26.8.2): The Document Foundation hat am 30.11.2026 eine weitere Sicherheitslücke behoben (eingebettete Datenbank). Für die Reihe 26.2 bleibt der Mindeststand 26.2.7. Ein älteres LibreOffice meldet die Systemprüfung als „veraltet“ (nur Hinweis, keine Sperre).
- Das Python-Paket pypdf muss jetzt mindestens in Fassung 6.21.4 vorliegen (bisher 6.21.2): Frühere Fassungen konnten durch präparierte PDF-Dateien in eine Endlosschleife geraten oder viel Speicher belegen. Die Systemprüfung und die Startdatei bieten das Aktualisieren an.
- Keine neue Funktion; Dokumentenordner und Einstellungs-Export bleiben unverändert lesbar.

## Neu in 1.0.1 – Fehlerbehebung: neuer LibreOffice-Mindeststand
- LibreOffice gilt jetzt erst ab 26.2.7 bzw. 26.8.2 als aktuell genug (bisher 26.2.6 bzw. 26.8.1): The Document Foundation hat am 16.11.2026 weitere Sicherheitslücken veröffentlicht, die erst in diesen Fassungen behoben sind. Ein älteres LibreOffice meldet die Systemprüfung als „veraltet“ (nur Hinweis, keine Sperre).
- Das Handbuch weist darauf hin, dass die LibreOffice-Reihe 26.2 nach Presseberichten am 30.11.2026 ausläuft; empfohlen ist die Reihe 26.8.
- Keine neue Funktion; Dokumentenordner und Einstellungs-Export bleiben unverändert lesbar.

## Neu in 1.0.0 – keine neue Funktion, Teststand und Grenzen, Zusage zum Format
- Version 1.0.0 ist eingefroren: Gegenüber 0.15.2 kommt keine neue Funktion hinzu.
- Der bisherige Stand-Hinweis heißt jetzt „Teststand und Grenzen“ (README und Handbuch) und nennt sechs Grenzen: kein GoBD und nicht für Vereine, nur der Rechner des Autors und eine Windows-Sandbox geprüft, HEIC von echten Handys ungeprüft, EXE nicht signiert, Ausweg über die Startdatei bei Smart App Control ungeprüft, weitere ungeprüfte Fälle bei der Sicherung.
- Zusage zum Format: Ein Dokumentenordner und ein Einstellungs-Export aus 1.0.0 – einschließlich der früheren Stände – bleiben mit späteren Versionen lesbar. Ein Muster-Dokumentenordner (`testdaten\archiv_1.0`, nur erfundene Dokumente) und ein automatischer Test halten das fest.
- Die Liste der Fremdbestandteile (`THIRD-PARTY-NOTICES.txt`) nennt jetzt auch certifi und die Python-Laufzeit in der EXE.

## Neu in 0.15.2 – nur Aufräumen im Testcode
- Keine Änderung am Verhalten des Programms. Gegenüber 0.15.1 wurden nur drei Stellen im Testcode bereinigt, die das Prüfwerkzeug als Stilmeldung gezeigt hatte.

## Neu in 0.15.1 – Knopf „Inhaltsverzeichnis öffnen“, richtige Sprache bei nicht übernommenen Scans
- Neu: Der Knopf „Inhaltsverzeichnis öffnen“ steht unter Einstellungen → Dokumentenordner (neben „Anleitung: Umziehen“ und „Wo liegt was?“) und in der Systemprüfung. Das Programm öffnet die Seite selbst in Ihrem Browser. Fehlt die Datei, schreibt das Programm sie zuerst; eine Fehlermeldung gibt es dann nicht.
- Darunter steht der Satz: „Diese Seite liegt in Ihrem Dokumentenordner und funktioniert auch ohne das Programm.“
- Behoben: Der Balken zu nicht übernommenen Scans schrieb bei einem Scan „Ein Scan mit 1 Seite liegen … Sie wurden nicht gelöscht.“ Jetzt heißt es „Ein Scan mit einer Seite liegt … Er wurde nicht gelöscht.“ Bei mehreren Scans lautet er „3 Scans mit 7 Seiten liegen … Sie wurden nicht gelöscht.“ Die Systemprüfung nennt dieselben Angaben ohne „Scan(s)“ und „Seite(n)“.

## Neu in 0.15.0 – Inhaltsverzeichnis im Dokumentenordner, Hinweise, die bleiben
- Neu im Dokumentenordner: `Inhaltsverzeichnis.html`. Ein Doppelklick zeigt im Browser alle Dokumente nach Jahren, mit Suche (auch im erkannten Text), Korrespondenten von A bis Z, Sortieren und einem eigenen Abschnitt für den Papierkorb. Ein Klick auf den Titel öffnet die PDF. Das Programm hält die Seite selbst aktuell; sie funktioniert auch ohne das Programm und in jeder Kopie des Ordners.
- Nicht übernommene Scans meldet jetzt ein roter Balken oben, bis der Ordner „Scans-nicht-importiert“ leer ist. „Ausblenden“ gilt, bis neue Scans dazukommen. Auch die Systemprüfung zeigt sie.
- Der Hinweis zum Umziehen unter Einstellungen → Dokumentenordner steht deutlicher da, mit den Knöpfen „Anleitung: Umziehen“ und „Wo liegt was?“.
- Haben Sie den Dokumentenordner umbenannt, findet das Programm ihn beim Start wieder und bietet ihn an.
- Der Balken beim Einlesen des Suchindex zählt nur noch Dokumente, keine Löschmarken (vorher zum Beispiel „733“ statt 331).

## Neu in 0.14.9 – Dokumentenordner fehlt: nichts wird angelegt, klare Hinweise
- Fehlt der Dokumentenordner (zum Beispiel weil er im laufenden Betrieb umbenannt wurde), legt die Sicherung beim Beenden am alten Ort keinen neuen Ordner und keine neue Kennung mehr an. Die Meldung sagt jetzt, dass der Dokumentenordner nicht gefunden wurde, und schickt Sie nicht mehr zum Ziel der Sicherungskopie.
- Öffnen Sie einen Dokumentenordner, für den das Programm den Suchindex erst aufbauen muss (neuer Ort, neuer PC), steht „Ihr Dokumentenordner wird eingelesen …“ mit Fortschritt statt „Noch keine Dokumente“. Die Liste lädt danach von selbst neu.
- Ein Satz im Fenster „Sicherungskopie“ ist sprachlich berichtigt („Diesen Ordner gibt es noch nicht – er wird angelegt.“).
- Handbuch: Die Löschmarken (`.geloescht.json`) sind erklärt, und „Umziehen“ warnt deutlich davor, den Dokumentenordner im Explorer umzubenennen, solange das Programm läuft.

## Neu in 0.14.8 – Scannen ohne Verlust, Umziehen, Wo liegt was?
- Ein Klick neben das Scan-Fenster schließt es während des Scans nicht mehr. Schließen Sie es ausdrücklich, läuft der Scan im Hintergrund weiter; danach öffnet sich die Vorschau von selbst.
- Scans, die beim Beenden des Programms noch nicht übernommen waren, werden nicht mehr gelöscht. Beim nächsten Start liegen sie im Ordner „Scans-nicht-importiert“, und das Programm sagt Bescheid.
- Haben Sie den Dokumentenordner verschoben oder umbenannt, legt das Programm am alten Ort keinen leeren Ordner mehr an. Es meldet „Dokumentenordner nicht gefunden“ und lässt Sie den neuen Ort wählen.
- „Kopie zurückspielen“ funktioniert jetzt auch auf einem neuen PC oder nach dem Verlust des Dokumentenordners. Bisher lehnte das Programm die Sicherungskopie dann als „anderen Dokumentenordner“ ab.
- Im Fenster „Kopie zurückspielen“ zeigt „1. Woher?“ den eingetragenen Ordner – dieselbe Angabe wie die Zusammenfassung.
- Unter „Mit Windows starten“ steht kein Hinweis mehr auf einen Knopf, der gar nicht angezeigt wird.
- Handbuch: neue Abschnitte „Wo liegt was?“ (Dokumentenordner und Eingangsordner mit _verarbeitet, _duplikate, _fehler), „Ohne das Programm an Ihre Dokumente kommen“ und „Umziehen: neuer Dokumentenordner oder neuer PC“; Hinweise dazu in den Einstellungen und in LIES_MICH.txt.

## Neu in 0.14.7 – einheitliche Anrede, Autostart abgesichert
- Das Programm spricht Sie überall mit „Sie“ an – auch im Willkommensfenster, im Fenster „Sicherungskopie“ und in den Starthilfen (start_babierlos_bl.bat, LIES-MICH-ZUERST.txt). Bisher stand dort teils „du“.
- Läuft Babierlos-BL aus einem vorübergehenden Ordner (z. B. direkt aus dem ZIP), lässt sich „Mit Windows starten“ nicht mehr auf diese Kopie eintragen. Der Knopf „Das laufende Programm eintragen“ fehlt dann, und das Programm erklärt, dass es zuerst entpackt werden muss.

## Neu in 0.14.6 – Prüfbericht abgearbeitet
- Keine sichtbare Änderung: Hinweise des Prüfwerkzeugs zu Version 0.14.5 behoben oder als harmlos vermerkt. Das Programm verhält sich wie 0.14.5.

## Neu in 0.14.5 – sicherer bei Updates und beschädigten Dateien (Prüfung für Version 1.0)
- Eine einzelne beschädigte Dokument-Datei (falscher Datentyp) legt nicht mehr den ganzen Suchindex lahm. Das Programm nimmt Standardwerte, meldet die Datei in der Systemprüfung und ändert sie nicht.
- Ist eine Einstellungsdatei im Ordner „konfig“ unlesbar (Themen, eigene Felder, Ansichten, Kennzeichen), erscheint oben ein roter Hinweis. Vor dem nächsten Speichern legt das Programm eine Kopie „….json.unlesbar-<Zeit>“ an; bisher ging der Inhalt still verloren.
- Wurde Ihr Dokumentenordner zuletzt mit einer neueren Version geöffnet, fragt eine ältere Version vor dem Öffnen nach. Angaben, die nur die neuere Version kennt, könnten sonst verloren gehen.
- Eine Sicherungskopie aus einer neueren Version wird mit klarer Meldung abgelehnt, statt mit eigener Bedeutung fortgeschrieben zu werden.
- Die Datei LIES_MICH.txt im Dokumentenordner beschreibt das Format vollständig (auch die Korrespondenten-Kennzeichen) und wird beim Öffnen erneuert, wenn sie veraltet ist.
- Beim Beenden stoppt das Programm zuerst Eingangsordner und Update-Prüfung und nimmt keine Änderungen mehr an; erst dann sichert es. Eine neu gestartete Version wartet, bis die Sicherung fertig ist, und sagt das an.
- Starten Sie versehentlich eine ältere Version, während eine neuere läuft, bleibt die neuere in Betrieb; Sie bekommen einen Hinweis.
- Gestartet direkt aus dem ZIP oder dem Bau-Ordner, stellt das Programm „Mit Windows starten“ nicht mehr auf diesen vorübergehenden Ordner um und bittet ums Entpacken.

## Neu in 0.14.4 – Prüfbericht abgearbeitet
- Meldungen der Code-Prüfung zu 0.14.3 behoben oder begründet. Das Programm verhält sich wie 0.14.3.

## Neu in 0.14.3 – mehr Schutz vor präparierten Dateien (Prüfung für Version 1.0)
- „Original öffnen“ und „Im System-Viewer“ öffnen jetzt eine Kopie mit der Windows-Markierung „aus dem Internet“. Word, Excel und Adobe Reader zeigen sie in der geschützten Ansicht; Makros bleiben gesperrt. Das Original im Dokumentenordner bleibt unverändert.
- Ist LibreOffice oder Tesseract veraltet, erscheint ein ruhiger Hinweis. „Schritte anzeigen“ führt in die Systemprüfung: Download-Seite öffnen, installieren, „Jetzt prüfen“.
- Die Startadresse enthält nur noch einen Einmal-Code; der Zugangsschlüssel steht nicht mehr im Browserverlauf.
- Windows-Hilfsprogramme startet Babierlos-BL nur noch aus dem Windows-Ordner, nie eine gleichnamige Datei aus dem Downloads-Ordner.
- Der Ghostscript-Installer wird strenger geprüft (Herausgeber und Herkunft).
- Die Auftragszeile nach Texterkennung oder PDF/A zeigt den Titel statt „undefined S.“; das Feld „Dokumentenordner“ zeigt nach einer Ablehnung wieder den eingestellten Ordner.

## Neu in 0.14.2 – nur Testcode
- Die Prüfung mit CodePruefer-BL (Prüfbericht zu 0.14.1) meldete in der Testdatei einen doppelten Import; behoben. Das Programm selbst ist gegenüber 0.14.1 unverändert.

## Neu in 0.14.1 – mehr Schutz vor Datenverlust (Prüfung für Version 1.0)
- Eingangsordner und Dokumentenordner dürfen nicht ineinander liegen. Das prüft das Programm jetzt auch, wenn Sie den Dokumentenordner wechseln (etwa nach dem Zurückspielen der Sicherungskopie) und beim ersten Einrichten. Liegen sie trotzdem ineinander, setzt die Überwachung aus und meldet es, statt Dateien des Dokumentenordners zu importieren und zu verschieben. Dasselbe gilt für den Ordner der Sicherungskopie.
- Scheitert der Import gescannter Seiten (Fehler oder Abbruch), werden die Seiten nicht mehr gelöscht. Sie liegen im Ordner „Scans-nicht-importiert“; der Auftrag zeigt den Knopf „Ordner öffnen“.
- Vor „Texterkennung neu“ und „Nach PDF/A umwandeln“ bleibt die bisherige PDF als früherer Stand erhalten. Passt Ihre Seitenbearbeitung nicht zur neu erkannten PDF, meldet der Auftrag das jetzt.
- Scheitert das Speichern beim Bearbeiten der Seiten (z. B. volle Festplatte), bleibt das Dokument im alten Zustand.
- Nach einem Absturz beim Umbenennen findet das Programm die richtige Metadaten-Datei und die PDF unter ihrem neuen Namen selbst.
- Die Rückfrage „Endgültig löschen“ nennt jetzt auch die früheren Stände. Im Import-Fenster zählen csv-, tsv- und Office-Dateien nicht mehr als „Bilder/PDF“.

## Neu in 0.14.0 – frühere Stände von Dokumenten, csv/tsv im Import-Fenster
- Ändern Sie die Angaben oder die Seiten eines Dokuments, bleibt der Stand davor erhalten. Im Dokument zeigt der Knopf „Frühere Stände“ die Liste; dort sehen Sie die PDF von damals an oder setzen das Dokument zurück. Der heutige Stand bleibt dabei als früherer Stand erhalten.
- Bei Angaben wird nur eine kleine Datei gespeichert, bei Seitenänderungen zusätzlich eine Kopie der PDF. Die Originaldatei bleibt immer unverändert.
- Je Dokument bleiben standardmäßig 10 Stände (Einstellungen → Allgemein, 1 bis 99). Sicherungskopie und Zurückspielen nehmen sie mit, „Endgültig löschen“ löscht sie mit dem Dokument.
- csv- und tsv-Dateien lassen sich jetzt im Import-Fenster auswählen und hineinziehen (bisher wurden sie dort abgelehnt, obwohl der Hinweistext sie nannte).
- Zusage ab Version 1.0.0: Ein Dokumentenordner und ein Einstellungs-Export aus Version 1.0 – einschließlich der früheren Stände – bleiben mit späteren Versionen lesbar.

## Neu in 0.13.6 – keine falschen Betragsvorschläge mehr bei E-Rechnungen
- Bei E-Rechnungen gibt es für Betrag und Fälligkeit nur noch den Vorschlag aus den Rechnungsdaten. Steht dieser Wert schon im Feld, erscheint gar kein Vorschlag.
- In 0.13.5 blieb in diesem Fall der falsche Vorschlag aus dem Text sichtbar (etwa „10.000,00 €“ aus einer Zuschlagszeile).
- Enthält die E-Rechnung keine Fälligkeit, kommen die Vorschläge für die Fälligkeit wie bisher aus dem Text.

## Neu in 0.13.5 – richtige Vorschläge bei E-Rechnungen
- Bei E-Rechnungen (reine XML-Datei oder PDF mit eingebetteten Rechnungsdaten) steht unter „Aus dem Text vorgeschlagen“ jetzt zuerst der Betrag und die Fälligkeit aus den Rechnungsdaten, gekennzeichnet „aus der E-Rechnung“.
- Bisher konnte dort ein falscher Betrag erscheinen, etwa ein Zuschlag statt des Zahlbetrags; sehr große Beträge erkennt die Texterkennung gar nicht.
- Die Vorschläge aus dem Text stehen weiter dahinter; bei Dokumenten ohne E-Rechnung ändert sich nichts.

## Neu in 0.13.4 – Prüfliste berichtigt
- Keine neuen Funktionen und keine geänderte Bedienung. Ein Eintrag in der Liste geprüfter Meldungen war unvollständig und wurde berichtigt.

## Neu in 0.13.3 – Prüfbericht abgearbeitet
- Keine neuen Funktionen und keine geänderte Bedienung. Der Prüfbericht zu 0.13.2 betraf nur Testcode; er ist bereinigt.

## Neu in 0.13.2 – Seitenleiste merkt sich den Zustand, mehr Filter im Filter-Fenster
- Zugeklappte Abschnitte der Seitenleiste (Ansichten, Jahre, Korrespondenten, Dokumenttypen, Tags) bleiben nach einem Neustart zugeklappt. Das Programm merkt sich das auf diesem Rechner.
- Der Knopf über der Liste heißt jetzt „Filter“ und ist immer da. Das Fenster dahinter filtert nach Jahr, Korrespondent, Dokumenttyp und Tag – zusätzlich zu Betrag, Fälligkeit und den übrigen eigenen Feldern. Die Auswahl wirkt wie ein Klick in der Seitenleiste; alle Filter gelten zusammen.
- „Alle Filter entfernen“ im selben Fenster löst alle diese Filter auf einmal.

## Neu in 0.13.1 – Prüfbericht abgearbeitet
- Keine neuen Funktionen und keine geänderte Bedienung. Der Prüfbericht zu 0.13.0 ist abgearbeitet: zwei Schreibweisen im Code vereinheitlicht, alle übrigen Meldungen geprüft und als harmlos begründet.

## Neu in 0.13.0 – E-Rechnung als reine XML-Datei
- E-Rechnungen als reine XML-Datei (XRechnung oder ZUGFeRD-XML) lassen sich importieren – über das Import-Fenster, den Eingangsordner, den Ordnerimport und als Mail-Anhang.
- Die XML-Datei bleibt unverändert als Original im Dokumentenordner. Sie ist der Beleg.
- Dazu legt das Programm eine lesbare, durchsuchbare PDF an: Aussteller und Empfänger, alle Positionen mit Menge, Einzelpreis und Steuersatz, Summen, Umsatzsteuer, Zahlungsangaben (IBAN, Verwendungszweck) und Hinweise.
- Betrag, Fälligkeit, Rechnungsdatum, Aussteller und Rechnungsnummer werden eingetragen wie bei einer PDF mit E-Rechnung, markiert „automatisch – bitte prüfen“.
- Andere XML-Dateien werden nicht importiert, sondern als „übersprungen“ gemeldet; im Ordnerimport und im Eingangsordner bleiben sie unbeachtet. Gutschriften im UBL-Format werden noch nicht gelesen. Eingebettete Anlagen werden in der PDF nur mit Namen genannt.

## Neu in 0.12.4 – Betrag unter einem Spaltenkopf mit „MwSt“
- Steht über dem Betrag ein Spaltenkopf wie „+ MwSt.Betrag … Endbetrag“, wird der Endbetrag beim Import eingetragen und nicht mehr nur vorgeschlagen. „Endbetrag netto“ bleibt ein Vorschlag. Markiert wie immer „automatisch – bitte prüfen“.

## Neu in 0.12.3 – „Gesamt-Brutto“ wird erkannt
- Eine Zeile „Gesamt-Brutto 119,00 EUR“ (mit Bindestrich) zählt wie „Gesamt brutto“. Der Betrag wird dann beim Import eingetragen, statt nur vorgeschlagen zu werden. Er ist wie immer „automatisch – bitte prüfen“ markiert.

## Neu in 0.12.2 – Duplikat-Meldung mit Namen
- Wird eine Datei aus dem Eingangsordner als Duplikat erkannt, nennt die Meldung (im offenen Fenster und am Symbol) die Datei und das vorhandene Dokument, z. B. „Datei.pdf – Bereits vorhanden: Titel“; ist es im Papierkorb, steht das dabei. Das Fenster „Aufträge“ zeigte das schon vorher. Die Prüfung vergleicht den Inhalt (Prüfsumme), nicht den Dateinamen; eine umbenannte Kopie ist ein Duplikat.

## Neu in 0.12.1 – Datum und Betrag bei Rechnungen ohne „Gesamtbetrag“
- **Datum mit Bindestrichen:** `15-10-2025` (Tag-Monat-Jahr, vierstelliges Jahr) wird als Datum erkannt; vorher blieb das Datum leer.
- **Betrag aus der Summe der Positionen:** Ein Betrag, der der Summe der Positionszeilen darüber entspricht, wird als Endsumme vorgeschlagen, auch wenn nur „Zwischensumme“ oder „Netto“ davorsteht. Eingetragen wird er beim Import nur, wenn kein gleich starker anderer Betrag da ist; er ist dann „automatisch – bitte prüfen“ markiert.

## Neu in 0.12.0 – Regeln mit Augenkontrolle
- **Herkunft als Bedingung:** Im Regeldialog hat jede Regel eine Auswahl „Herkunft“ (alle, Scanner, Handy-Foto, E-Mail, Datei, Ordner). Eine Regel mit Herkunft gilt nur für Dokumente dieser Herkunft, zum Beispiel nur für den Scanner-Eingang. Die Trefferzahl im Dialog zählt dann nur Dokumente dieser Herkunft.
- **Marke für Regel-Tags:** Tags, die eine Regel gesetzt hat, sind im Dokument als „automatisch – bitte prüfen“ markiert, bis Sie speichern. Bis dahin lernt das Programm aus diesen Tags nichts (Themen-Vorschläge).
- **„Regeln beim Import“:** Im Dokument steht, welche Regeln gegriffen haben (Stand zur Importzeit).
- Es bleibt dabei: Regeln laufen nur beim Import und auf Klick, nie im Hintergrund, und überschreiben nichts. Eine Version vor 0.12.0 liest die Herkunft nicht und würde die Regel breiter machen.

## Vorher: 0.11.3 – eingebettete Nachricht wird gemeldet
- Ist in einer `.eml`- oder `.msg`-Datei eine ganze Nachricht als Datei eingebettet (zum Beispiel eine weitergeleitete Mail „als Anhang“), wurde sie bisher still übergangen; nur ihre Anhänge kamen mit. Jetzt erscheint sie im Ergebnis als „übersprungen“, mit dem Hinweis, sie im Mailprogramm als eigene Datei zu speichern und einzeln zu importieren. Ein sonst erfolgreicher Import gilt dadurch nicht als Fehler.
- Besteht die Mail nur aus einer eingebetteten Nachricht ohne eigenen Text, meldet der Import einen Fehler mit diesem Grund (vorher: „weder Anhänge noch Text“).
- Weiter offen: Der Text der eingebetteten Nachricht wird nicht selbst archiviert (bewusst, siehe Handbuch); Die Meldung selbst ist nur an selbst erzeugten Dateien geprüft, nicht an einer echten Mail mit eingebetteter Nachricht. Der `.msg`-Import allgemein ist an echten Outlook-Mails bestätigt (Antwort mit Verlauf, Rich-Text-Mail).

## Vorher: 0.11.2 – Beta-Hinweis aktualisiert
- Nur Text, das Programmverhalten bleibt gleich: Der Beta-Hinweis (README und Handbuch) nennt jetzt den Praxistest des Autors vom 10.11.2026. Sicherung, Prüfen und Zurückspielen auf USB-Platte, USB-Stick und ein NAS-Netzlaufwerk (UNC-Pfad) sind auf dem Rechner des Autors bestanden.
- Weiter ungeprüft: echter Netzausfall während der Sicherung, Abbruch mitten im Kopieren, USB-Stick mit anderem Laufwerksbuchstaben, als Laufwerksbuchstabe verbundenes Netzlaufwerk, fremde Rechner, HEIC-Fotos von echten Handys und andere Windows-Editionen.

## Vorher: 0.11.1 – Aufräumen nach Prüfbericht
- Nur interne Aufräumarbeiten am Outlook-`.msg`-Leser nach dem Prüfbericht zu 0.11.0; das Verhalten bleibt gleich.
- Der Autor hat den `.msg`-Import an echten Outlook-Mails bestätigt: Antwort mit zitiertem Verlauf und Rich-Text-Mail. Nicht an echten Outlook-Mails geprüft: Mail mit Anhang und Mail mit als Datei eingebetteter Nachricht (von deren Inhalt werden nur Anhänge archiviert, nicht der Text; ab 0.11.3 wird das gemeldet).

## Vorher: 0.11.0 – Outlook-Nachrichten (.msg) importieren
- Outlook-Nachrichten im Format `.msg` lassen sich wie `.eml`-Dateien importieren: Anhänge werden einzeln archiviert, hat die Mail keinen verwertbaren Anhang, wird der Mailtext als durchsuchbare PDF abgelegt. Das Original (`.msg`) bleibt unverändert im Archiv.
- Verschlüsselte oder signierte Mails sowie Termine und Aufgaben im `.msg`-Format werden mit einer klaren Meldung abgewiesen; dann in Outlook die Anhänge speichern oder die Mail als PDF drucken.
- Ein Zusatzpaket ist nicht nötig. Geprüft mit selbst erzeugten und sieben fremden Beispieldateien, aber noch nicht an Mails aus dem eigenen Outlook des Autors.

## Vorher: 0.10.32 – Sicherungsfenster klarer
- „Sicherungskopie prüfen“ und „Kopie zurückspielen“ benutzen den Ordner, der im Feld „Ordner“ steht, und speichern ihn nicht mehr unbemerkt. Nur „Speichern“ und „Speichern und jetzt sichern“ ändern das gespeicherte Ziel.
- Wer ein anderes Ziel einträgt, liest jetzt „Für dieses Ziel wurde noch nicht gesichert“ und sieht, wann und wohin zuletzt gesichert wurde. Das rote „Bisher keine erfolgreiche Sicherung“ erscheint nur noch, wenn wirklich noch nie gesichert wurde.
- Im Fenster „Sicherungskopie“ steht jetzt ein Satz, der erklärt, welchen Ordner Prüfen und Zurückspielen benutzen.

## Vorher: 0.10.31 – Ghostscript-Hinweis berichtigt
Nur Text, Programmverhalten unverändert. Frühere Fassungen schrieben, die Korrekturen zur Ghostscript-Lücke CVE-2026-101258 lägen erst in 10.09.0. Das war nicht belegt: Der Debian-Sicherheitstracker nennt sie im Quelltext von 10.08.0 (die Artifex-Liste führt die Kennung nicht; selbst nicht am Quelltext geprüft). Die Mindestfassung bleibt 10.08.0. Neuer Hinweis: Eine Vorabfassung (Release Candidate) meldet ebenfalls „10.08.0“ – nur die fertige Fassung installieren. Einzelheiten: Handbuch (Abschnitt Ghostscript) und `CHANGELOG.md`.

## Vorher: 0.10.30 – EXE im ZIP als Update-Download
Die Website liefert die EXE nur als `…exe.zip`. Deshalb darf `download_exe` in der Versionsdatei jetzt auch auf `.zip` enden. Der Update-Dialog zeigt dann fünf Schritte: laden, ZIP entpacken, EXE in den Ordner der alten EXE kopieren, starten, aufräumen. Bei einer nackten `.exe` bleibt es bei vier Schritten. `download_zip` (Quellcode) verlangt weiter `.zip`; fremde Server, andere Endungen und über 500 Zeichen werden weiter verworfen.

## Vorher: 0.10.29 – Prüfbericht zu 0.10.28
Nur Aufräumen nach dem Prüfbericht (0 hoch, 5 mittel, 1 niedrig): Typangabe, überflüssige Lambda und Hinweise für pylint im neuen Test sowie ein überflüssiger Kommentar beim Öffnen des Explorers. Programmverhalten unverändert.

## Vorher: 0.10.28 – Hinweis „Wichtiges Update“ in schmalen Fenstern
Im schmalen Fenster wurde der Text des roten Hinweises „Wichtiges Update“ zu einer Spalte gequetscht, und die Knöpfe überdeckten ihn. Der Hinweis bricht jetzt um: Text oben, Knöpfe darunter.

## Vorher: 0.10.27 – Ordner öffnen im neuen Explorer-Fenster
Die Knöpfe „Downloads öffnen“, „Programmordner öffnen“ und die übrigen Ordner-Knöpfe öffnen den Ordner jetzt in einem **neuen** Explorer-Fenster. Bisher ging er bei einem Explorer mit Reitern oft nur als Hintergrund-Reiter auf, sodass der Nutzer nichts sah.

## Vorher: 0.10.26 – Ordner-Knöpfe im Update-Dialog melden sich
Die Knöpfe „Downloads öffnen“ und „Programmordner öffnen“ zeigen jetzt eine Meldung mit dem geöffneten Ordner und dem Hinweis, in der Taskleiste nachzusehen, falls der Explorer im Hintergrund aufgeht. Bisher geschah für den Nutzer scheinbar nichts, wenn Windows das Fenster nicht nach vorn holte.

## Vorher: 0.10.25 – Prüfbericht zu 0.10.24
Nur Testcode: eine Typangabe in einem Test ergänzt (mypy var-annotated). Programmverhalten unverändert.

## Vorher: 0.10.24 – Prüfbericht zu 0.10.23
Nur Testcode: eine überflüssige Lambda-Funktion in einem Test entfernt (pylint W0108). Programmverhalten unverändert.

## Vorher: 0.10.23 – Update-Dialog führt Schritt für Schritt
Der Dialog „Neue Version verfügbar“ zeigt jetzt nur noch den Weg, der zur laufenden Version passt (EXE oder Python-Variante), als nummerierte Schritte mit je einem Knopf und dem Hinweis, was danach kommt: herunterladen, „Downloads“ und Programmordner per Knopf öffnen, Datei verschieben, neue Datei starten, alte löschen. Das Bauen steht nur noch unter „Für Fortgeschrittene“.

## Vorher: 0.10.22 – Update-Anleitung genauer
Nur Text: Der Dialog „Neue Version verfügbar“ sagt jetzt, dass die neue EXE in denselben Ordner wie die bisherige gehört, die alte automatisch beendet wird und danach gelöscht werden kann (Ersetzen ist nicht nötig, der Dateiname enthält die Version).

## Vorher: 0.10.21 – Wichtiges Update im Programm melden, Download-Knöpfe
Gibt es eine neue Version, die man nicht liegen lassen sollte (z. B. wegen einer Sicherheitslücke in Python oder einem eingebauten Paket), zeigt das Programm oben einen roten Hinweis „Wichtiges Update“. Er lässt sich nur bis zum nächsten Start ausblenden, nicht dauerhaft. Im Fenster „Neue Version verfügbar“ gibt es die Knöpfe „Neue EXE herunterladen“ und „ZIP herunterladen“. Das Programm lädt und installiert nie selbst. Außerdem erscheinen beim Bauen und beim Start keine pip-Hinweise („A new release of pip …“) mehr.

## Vorher: 0.10.20 – Prüfbericht zu 0.10.19 abgearbeitet
Nur Aufräumen nach dem Prüfbericht (0 hoch, 8 mittel, 5 niedrig): ein überflüssiger Vergleich in der Prüfung der Leerseiten-Schwelle entfällt (Verhalten gleich, auch bei „NaN“), und ein Test der Ordnerauswahl importiert nichts mehr doppelt. Das Programm verhält sich wie 0.10.19.

## Vorher: 0.10.19 – Update-Prüfung unter Python 3.11/3.12
Beim Beenden brach der Hintergrunddienst der Update-Prüfung unter Python 3.10 bis 3.12 mit „'Event' object is not callable“ ab, weil ein eigenes Attribut `_stop` eine interne Funktion von Python überdeckte. Es heißt jetzt `_halt`. Unter Python 3.13 und in der EXE trat der Fehler nicht auf. Sonst unverändert.

## Vorher: 0.10.18 – Themen-Chips alphabetisch
Die Themen unter dem Tag-Feld erscheinen jetzt alphabetisch (deutsche Sortierung) statt nach Häufigkeit. Sonst unverändert.

## Vorher: 0.10.17 – Ordner per Klick auswählen
An allen Stellen, an denen ein Ordner einzutragen ist (Dokumentenordner, Eingangsordner, Quellordner, Update-Ordner, Ordner-Import, „Quelle abgleichen“, Ersteinrichtung), gibt es neben dem Textfeld einen Knopf „Durchsuchen …“ bzw. „Ordner hinzufügen …“. Er öffnet eine Ordnerauswahl: durch Laufwerke und Ordner klicken, bei Bedarf einen neuen Ordner anlegen, „Diesen Ordner verwenden“. Tippen und Einfügen bleiben möglich. Es ist die Auswahl des Programms (wie bei der Sicherungskopie), kein Windows-Dialog. Zusätzlich: **Muster-Themen** (21 Standardthemen) für neue Dokumentenordner, nachholbar über Verwalten → Themen → „Muster-Themen ergänzen“; **Tooltip** am Feld „Korrespondent“.

## Vorher: 0.10.16 – Beta-Hinweis genauer
Der Beta-Hinweis nennt jetzt, was geprüft wurde (Rechner des Autors und eine frische Windows-Sandbox) und was nicht (fremde Rechner, Sicherung auf USB-Platte und Netzlaufwerk, HEIC-Fotos von Handys, andere Windows-Editionen). Das Programm selbst ist unverändert.

## Vorher: 0.10.15 – Leerseiten-Schwelle gesenkt und einstellbar
Eine Seite gilt jetzt erst unter **0,085 %** Tinte als leer (bisher 0,12 %); sehr blasse Bleistiftseiten, besonders Rückseiten, wurden sonst zu Unrecht markiert. In der Scanner-Einrichtung lässt sich der Wert im Feld „Leerseiten: Schwelle in % Tinte“ ändern.

## Vorher: 0.10.14 – Tinten-Anteil in der Scan-Vorschau
Jede Seite zeigt den gemessenen Tinten-Anteil („Tinte 0,076 %“), im Hinweis steht die Schwelle (0,12 %), und das Protokoll nennt die Werte. Die Erkennung selbst ist unverändert. Anlass: blasse Bleistiftstriche auf Rückseiten wurden öfter als leer erkannt.

## Vorher: 0.10.13 – Hinweis zu A5/A6
Nur der Hinweistext: Am Epson ET-4950 ging A5/A6 allein auf der Glasplatte (sein Einzug nimmt nur A4-Breite). Das Gerät meldet diese Grenze nicht, deshalb sperrt das Programm nichts.

## Vorher: 0.10.12 – Bildanpassung auch je Seite
In der Scan-Vorschau lassen sich Helligkeit, Kontrast und Gamma jetzt für eine einzelne Seite einstellen: Auge öffnen, dort die Regler. Die Regler über den Seiten gelten weiter für alle Seiten gemeinsam. Angepasste Seiten tragen die Marke „angepasst“.

## Vorher: 0.10.11 – Helligkeit, Kontrast, Gamma in der Scan-Vorschau
Die Regler stehen nicht mehr im Fenster „Scannen“, sondern in der Vorschau nach dem Scan („Bild anpassen“, für alle Seiten, wirkt beim Import). Bei Schwarzweiß gibt es einen Schwellwert-Regler.

## Vorher: 0.10.10 – Helligkeit und Kontrast am Epson erkannt
Der Epson meldet Helligkeit und Kontrast mit dem Bereich −100 bis +100. Das Programm hat diesen Bereich bisher verworfen, deshalb fehlten die Regler. Jetzt erscheinen sie unter „Weitere Optionen“, bei allen Farbarten. Gamma meldet der Epson nicht und wird deshalb nicht angeboten.

## Vorher: 0.10.9 – Schwarzweiß-Scan
Der Epson lehnte Schwarzweiß mit HTTP 409 ab; jetzt scannt er in Graustufen und das Programm macht Schwarzweiß daraus.

## Vorher: 0.10.8 – nur Kleinigkeiten aus dem Prüfbericht
Kein sichtbarer Unterschied.

## Vorher: 0.10.7 – Symbol im sichtbaren Bereich des Infobereichs
Einstellung „Symbol im sichtbaren Bereich des Infobereichs zeigen (Windows 11)“, standardmäßig an.

## Vorher: 0.10.6 – Scanner suchen
Im Einrichten-Fenster sucht „Scanner suchen“ AirScan-Scanner im eigenen Netz (mDNS, nur auf Klick).

## Vorher: 0.10.5 – Scan-Modul: Warnung beim Ausschalten, Scanner-Eintrag löschen
Der Eintrag liegt in der Einstellungsdatei und bleibt über Versionen hinweg; jetzt löschbar.

## Vorher: 0.10.4 – nur Kleinigkeiten aus dem Prüfbericht
Kein sichtbarer Unterschied.

## Vorher: 0.10.3 – Dokument-Link in Fenstern
In Listen innerhalb von Fenstern (z. B. Korrespondent-Erkennung) öffnet der Dokument-Link in einem neuen Tab; das Fenster bleibt offen.

## Vorher: 0.10.2 – Korrektur zum Eingangsordner
- Eine Angabe aus 0.10.1 war falsch: E-Mails aus dem Eingangsordner hatten schon immer die Herkunft „E-Mail“. Behoben: Die Meldung nach dem Import führt auch dann in den Posteingang, wenn dort nur „E-Mail“ (nicht „Scanner“) angehakt ist. Einzelheiten: `CHANGELOG.md`.

## Neu in 0.10.1 – Eingangsordner nicht mehr nur für Scanner
- In den Einstellungen heißt der Abschnitt jetzt „Eingangsordner“ (vorher „Eingangsordner (Scanner)“). Der Ordner nimmt alles auf, was importiert werden kann: Scans, E-Mails (.eml), Anhänge, Office-Dateien. Nur die Beschriftung ändert sich, nicht das Verhalten. Einzelheiten: `CHANGELOG.md`.

## Neu in 0.10.0 – Scannen vom Netzwerkscanner
- **Scanner direkt anbinden (optional, standardmäßig aus):** Einstellungen → Import → „Scanner einrichten …“. Für Netzwerkscanner mit AirScan/eSCL (getestet mit einem Epson ET-4950). Danach holt der Knopf „Scannen“ die Seiten ab, zeigt eine **Vorschau** (drehen, entfernen) und importiert sie als ein Dokument.
- **Leerseiten** werden erkannt und in der Vorschau vorab zum Entfernen markiert. **Rückseiten** beim beidseitigen Scan lassen sich automatisch um 180° drehen.
- **Wählbar** (nur, was das Gerät meldet): Quelle, beidseitig, Farbe, Auflösung, Seitengröße, Foto/Dokument, Helligkeit, Kontrast, Gamma.
- Ohne Einschalten wird nichts geladen und nichts im Netz angesprochen. Verschlüsselung nur gegen ein von Ihnen bestätigtes Zertifikat. Einzelheiten: `Handbuch.html` (Abschnitt „Scannen“) und `CHANGELOG.md`.

## Neu in 0.9.26 – kompakt zweizeilig, schnellere Tests
- Titel brechen auch in der Dichte „kompakt“ auf höchstens 2 Zeilen um. Der Testlauf (`run_test.bat`) ist um rund 160 s kürzer (ein Test wartete unnötig). Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.25 – Titel auf zwei Zeilen, ruhige Seitenleiste
- **Titel** in der Dokumentenliste brechen auf höchstens 2 Zeilen um; der volle Titel erscheint beim Darüberfahren mit der Maus.
- **Kein Springen mehr:** Der Platz für den Scrollbalken bleibt immer frei (Seitenleiste, Liste, Dokumentbereich).
- **Word-Diagnose** heißt jetzt `werkzeuge/doc_diagnose.py` (ohne Versionsnummer). `run_test.bat` nennt am Ende die 25 langsamsten Tests. Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.24 – Spalten wachsen mit dem Fenster
- Gezogene Breiten von Dokumentbereich und Vorschau werden als **Anteil** gespeichert statt in festen Pixeln. Beim Verbreitern des Fensters wachsen Liste, Vorschau und Angaben gemeinsam mit (vorher nur die Liste). Alte Werte werden einmal umgerechnet. Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.23 – mehr Platz für den Titel in der Liste
- **Datum über dem Titel** in der Dokumentenliste (bei normaler Zeilendichte immer), **Seitenleiste 200 statt 250 px**. Der Titel bekommt rund 150 px mehr Breite. Zeilen sind etwas höher. Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.22 – Korrekturen aus dem Prüfbericht
- Am Programm ändert sich nichts. Behoben sind Hinweise der Code-Prüfung im Testcode (Meldungsliste im Sicherungs-Test, Klassenattribute, Importe) und in der Prüfliste (Word-Diagnose unter neuem Dateinamen). Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.21 – Vier Spalten bei schmalem Fenster
- **Ansicht „Vier Spalten“: Die Spalte „Angaben“ bleibt auch bei schmalem Fenster sichtbar.** Liste (bis 200 px) und Vorschau (bis 160 px) geben nach. Unter 930 px Fensterbreite werden die Bereiche untereinander angeordnet wie bei „Standard“. Einzelheiten: `CHANGELOG.md`.
- **Dokumentenliste bei schmaler Breite:** Bis 420 px Listenbreite steht das Datum über dem Titel statt links daneben, der Titel bekommt mehr Platz.

## Neu in 0.9.20 – Fenster im Hintergrund, Seitenleiste alphabetisch
- **Zweiter Start öffnet kein zweites Fenster, auch wenn das erste lange im Hintergrund war.** Der Start sucht jetzt das Fenster „Babierlos-BL“ selbst (Windows); die Meldungen des Fensters an den Server zählen nur noch nachrangig. Das Protokoll (`babierlos.log`) nennt beim zweiten Start, was gefunden wurde.
- **Dokumenttypen und Tags alphabetisch** in der Seitenleiste (deutsche Reihenfolge); eingeklappt sind die 12 häufigsten sichtbar, aber alphabetisch geordnet. Korrespondenten bleiben nach Häufigkeit.
- Korrekturen aus dem Prüfbericht zu 0.9.19 (`raise … from …`, Testcode). Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.19 – einheitliche Begriffe
- **Dokumentenordner** statt „Archiv“, **Sicherungskopie** statt „Sicherung“ (als Sache), **Kopie zurückspielen** statt „Wiederherstellen“ (bei der Sicherungskopie; im Papierkorb bleibt „Wiederherstellen“). Oberfläche, Meldungen, Handbuch einheitlich. Neu: Handbuchabschnitt „Begriffe“ und ein Erklärkasten oben im Fenster „Sicherungskopie“ (was ist der Dokumentenordner, was die Sicherungskopie, was ist nicht enthalten).
- Unverändert: Einstellungsnamen (`archiv_pfad` …), Dateiformat, Ordnername „Babierlos-Sicherung“, Programmname. Bestehende Einstellungen und Sicherungskopien bleiben gültig.

## Neu in 0.9.18 – nur ein Programmfenster
- **Zweiter Start öffnet kein zweites Fenster mehr.** Mehrfaches Klicken auf die Verknüpfung, „Öffnen“ am Symbol im Infobereich oder ein Klick auf eine Meldung holt das vorhandene Fenster nach vorn (und wechselt bei Meldungen zum Ziel). - **Sicherung wiederherstellen geführt:** Erst „Was ist passiert?“ (nur nachsehen/testen oder Dokumentenordner kaputt), dann Woher/Wohin mit sofortiger Prüfung des Zielordners und einer Zusammenfassung. Immer in einen neuen oder leeren Ordner – Ihr laufender Dokumentenordner wird nie überschrieben.
- Einzelheiten und Grenzen: `CHANGELOG.md`. Nicht unter Windows geprüft.

## Neu in 0.9.17 – Korrespondenten alphabetisch, Aufräumen der Tests
- **Auswahlliste „Korrespondent“:** Der Pfeil ▾ im Feld (und die Vorschläge beim Tippen sowie bei „Korrespondent setzen“ für mehrere Dokumente) zeigt die Namen alphabetisch statt nach Häufigkeit. Die Seitenleiste bleibt nach Häufigkeit geordnet.
- Testcode bereinigt (Meldungen des Code-Prüfers zu 0.9.16). Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.16 – Pfadprüfung bei der Sicherung, Hinweis beim Eingangsimport
- **Sicherung:** Die Dateinamen in `sicherung.json` werden geprüft. Namen mit `..`, Laufwerksangabe oder absolutem Pfad lehnt das Programm ab (Meldung „Verzeichnis der Sicherung beschädigt/unzulässiger Dateiname“); beim Wiederherstellen wird nichts außerhalb des neuen Ordners geschrieben. Normale Sicherungen sind nicht betroffen.
- **Eingangsordner:** Ist das Fenster offen, erscheint nach dem Import ein Hinweis („1 Dokument importiert (Eingangsordner)“) mit dem Knopf „Anzeigen“. Vorher blieb der Import bei offenem Fenster unbemerkt. Abschaltbar mit dem Haken „Nach dem Import melden“.
- Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.15 – Hinweis zur Ghostscript-Lücke CVE-2026-101258
- Nur Text, Verhalten unverändert. Für die Lücke (Umgehung von `-dSAFER` über PostScript) ist 10.07.1 und älter bestätigt betroffen; Korrekturen stehen im noch nicht erschienenen 10.09.0. Die Mindestfassung bleibt 10.08.0 (neueste erschienene). Einzelheiten im Handbuch und in `CHANGELOG.md`.

## Neu in 0.9.14 – Korrekturen aus dem Prüfbericht zu 0.9.12
- Nur Testcode (5 Meldungen von pylint und ruff; dazu zwei lokale Importe im neuen Wächter von 0.9.13 vorsorglich entfernt); das Programm ist unverändert. 0.9.13 (Tests starten keinen Installer und keinen Download mehr) wurde nicht ausgeliefert und ist in 0.9.14 enthalten. Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.13 – Tests starten keinen Installer und keinen Download mehr
- **Anlass:** Nach `run_test.bat` erschien das Fenster „GPL Ghostscript Setup“. Ursache: Ein Test rief bei zu altem, installiertem Ghostscript (10.06.0) die echte Installation auf.
- **Jetzt:** Ein Wächter in den Tests verbietet Zugriffe ins Internet und den Start eines Installers; Tests mit echtem Ghostscript werden übersprungen, wenn es unter der Mindestfassung 10.08.0 liegt. Das Programm selbst ist unverändert. Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.12 – keine Windows-Fehlermeldung mehr bei beschädigtem Ghostscript
- **Anlass:** `run_test.bat` zeigte unter Windows „Nicht unterstützte 16 Bit-Anwendung“ für `gswin64c.exe`. Ursache: Ein Test legt eine Attrappe dieses Namens an; seit 0.9.9 fragt die Ghostscript-Suche bei mehreren Fundstellen (hier: Attrappe und Ihr echtes Ghostscript) die Version ab und startete dabei auch die Attrappe.
- **Jetzt:** Unter Windows startet Babierlos-BL eine Ghostscript-**.exe nur noch, wenn sie einen gültigen Programmkopf hat**. Eine beschädigte oder falsch benannte Datei gilt als „nicht gefunden“ (Hinweis zur Neuinstallation) und löst keine Windows-Meldung mehr aus. Das schützt auch Sie im Alltag, falls unter „Einstellungen → PDF/A“ ein falscher Pfad steht.
- Der betroffene Test startet nichts Echtes mehr. Nicht unter Windows geprüft: Bitte `run_test.bat` erneut ausführen. Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.11 – Korrekturen aus dem Prüfbericht zu 0.9.10
- Keine Änderung am Verhalten. Der Prüfbericht zu 0.9.10 (0 hoch, 23 mittel, alle mypy) betraf nur neuen Code von 0.9.10: eine Listenbildung in `babierlos_kern.py` mit uneinheitlichem Typ (jetzt zwei getrennte Listen) und 22 Meldungen in den Tests, weil eine Testklasse Hilfsmethoden einer anderen entlehnte (jetzt gemeinsame Basisklasse `_ERechnungBasis`). Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.10 – Rechnungsnummer, Aussteller und Rechnungsdatum aus E-Rechnungen
- **Aussteller → Korrespondent:** Enthält die PDF eine E-Rechnung (ZUGFeRD, Factur-X, XRechnung), trägt der Import den Verkäufer der Rechnung als Korrespondent ein (Marke „automatisch“). Vorrang haben Ihre Regeln und die sichere Erkennung über bekannte Namen; gibt es den Namen schon (auch in anderer Groß-/Kleinschreibung), gilt Ihre Schreibweise. Ist „Korrespondent erkennen“ ausgeschaltet, bleibt das Feld leer.
- **Rechnungsdatum:** Das Datum aus den Rechnungsdaten ersetzt das aus dem Text erratene (Quelle „Rechnungsdaten der E-Rechnung“). Ein Datum in der Zukunft oder ein unlesbares Datum wird nicht übernommen.
- **Rechnungsnummer:** wird in ein **vorhandenes Textfeld „Rechnungsnummer“** eingetragen. Das Feld legt das Programm nicht selbst an – einmal unter Verwalten → Felder anlegen (Art „Text“). Ohne dieses Feld wird die Nummer nicht gespeichert.
- Gilt auch für Gutschriften und andere Währungen (Nummer, Aussteller, Datum sind dort ebenso eindeutig); der Betrag bleibt dort wie bisher leer. Alles hängt am Schalter „Betrag und Fälligkeit … eintragen“.
- Noch nicht: reine XML-Dateien ohne PDF importieren.
- Behoben: vier Hinweise des Code-Prüfers aus dem Bericht zu 0.9.9 (verschachtelte `with`-Blöcke in den neuen Tests). Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.9 – zu altes Ghostscript wird gesperrt, mit Erklärung und Knopf zum Aktualisieren
- **Ghostscript muss jetzt mindestens 10.08.0 sein** (bisher 10.05.0). Ältere Fassungen haben bekannte Sicherheitslücken; eine präparierte PDF kann sie im ungünstigen Fall ausnutzen. Ghostscript wird nur für die optionale PDF/A-Umwandlung gebraucht.
- **Die Sperre gilt jetzt überall.** Bisher hielt nur die Oberfläche eine zu alte Fassung auf; der Import (auch aus dem überwachten Eingangsordner) hätte sie trotzdem benutzt. Jetzt wandelt Babierlos-BL mit einer zu alten Fassung keine PDF um. Die Dokumente bleiben unverändert und werden weiter normal importiert, nur ohne PDF/A; das Importergebnis nennt den Grund.
- **Erklärung und Knopf:** Ist Ghostscript zu alt oder fehlt es, erklärt ein Fenster, warum die Aktualisierung wichtig ist, und bietet „Jetzt aktualisieren“ gleich an (Windows: Installer laden, Signatur prüfen, starten – Sie bestätigen die Installation selbst). Daneben steht die Download-Seite für den Weg von Hand.
- **Die neueste passende Fassung gewinnt:** Gibt es mehrere Ghostscript-Installationen, nimmt Babierlos-BL die erste taugliche statt des ersten Treffers. Ein alter Eintrag im Suchpfad verdeckt eine frisch installierte neue Fassung nicht mehr.
- **Der Schalter „Beim Import in PDF/A umwandeln“** lässt sich erst einschalten, wenn Ghostscript in Ordnung ist. Ein schon eingeschalteter Schalter bleibt bedienbar, damit Sie ihn ausschalten können; die Systemprüfung weist darauf hin.
- Nicht unter Windows geprüft: der Weg „Jetzt aktualisieren“ bis zum Start des Installers und die Wahl bei mehreren echten Installationen. Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.8 – Ghostscript-Installation verständlicher und robuster
- Das Setup von Ghostscript öffnet sich manchmal **hinter** den anderen Fenstern. Die Meldung nach dem Start weist darauf hin (Taskleiste oder Alt+Tab). Ein zweiter Klick auf „Herunterladen und installieren“ lädt nicht mehr ein zweites Mal, solange das Setup noch läuft; stattdessen erklärt eine Meldung, wo das Fenster zu finden ist.
- Scheitert das Speichern des Installers (z. B. weil ein Virenscanner die Datei kurz festhält), versucht Babierlos-BL es mehrfach und nutzt notfalls einen anderen Dateinamen. Bleibt es bei einem Fehler, nennt die Meldung jetzt Schritt und Ursache. Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.7 – Versionsabfrage über https
- Die Abfrage nach neuen Versionen auf replikant.net läuft jetzt über **https** (verschlüsselt, mit Zertifikatsprüfung). Wer noch die bisherige http-Standardadresse gespeichert hatte, bekommt automatisch die https-Adresse; eine selbst eingetragene Adresse bleibt unverändert. Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.6 – sichere Downloads auch auf frischem Windows
- Der Download von Ghostscript (und die Abfrage nach neuen Versionen) scheiterte auf einem frisch eingerichteten Windows mit „CERTIFICATE_VERIFY_FAILED“. Babierlos-BL bringt jetzt eigene Wurzelzertifikate (certifi) mit und prüft damit zusätzlich zu Windows. Die Prüfung bleibt immer eingeschaltet.
- Bei einem Zertifikatsfehler nennt die Meldung die häufigsten Ursachen (falsches Datum, Virenscanner, Firmen-Proxy). Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.5 – Fehler der Oberfläche im Protokoll
- **Mehr Sicht auf Fehler der Bedienoberfläche.** Wirft die Seite im Browser einen unbehandelten JavaScript-Fehler, trägt das Programm ihn mit der Kennzeichnung „[Oberfläche]“ in `babierlos.log` ein (Ordner: `%LOCALAPPDATA%\Babierlos-BL\`, Pfad auch unter Hilfe → Systemprüfung). Entfernt werden Pfade, Adressen, der Sitzungs-Schlüssel und Textstücke aus JSON- und Suchmuster-Fehlern; begrenzt sind Menge (höchstens 30 je Minute), Wiederholungen (dieselbe Meldung einmal je Minute) und Größe. Sonst Verhalten unverändert. Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.4 – eigene Lizenzangabe entfernt
- **Keine eigene Lizenz mehr im Programm.** Die Datei `LICENSE` und alle Hinweise auf die frühere Lizenzangabe sind entfernt (Programm, Dialog „Über Babierlos-BL“, Handbuch, README, EXE-Eigenschaften, Bau-Skript). **Geblieben:** Urheber, Copyright, Haftungsausschluss (Nutzung auf eigene Gefahr) und alle Lizenzen der eingebetteten Fremdbestandteile in `THIRD-PARTY-NOTICES.txt`. Bereits weitergegebene Fassungen 0.7.2 bis 0.9.3 behalten ihre Lizenz. Sonst Verhalten unverändert. Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.3 – Auswertung des Prüfberichts
- **Kleine Härtungen, Verhalten unverändert:** Bild-Konstanten in der neuen Schreibweise (`Image.Resampling.LANCZOS`), SHA-1 nur noch ausdrücklich als Kennung (`usedforsecurity=False`), und die Wiederherstellung aus dem PDF-Namen stürzt bei unpassendem Namen nicht mehr mit einem Programmfehler ab.
- **Prüfliste `codepruefer_geprueft.json`:** Alle übrigen Funde des Berichts (CodePruefer-BL, Stufe „gründlich“) sind mit Begründung als harmlos eingetragen. Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.2 – nur Testkorrekturen
- **Nur Tests korrigiert, Programm unverändert.** Drei Tests setzten voraus, dass weder pillow-heif noch Ghostscript installiert ist, und schlugen auf einem Rechner mit beidem fehl; sie sperren beides jetzt ausdrücklich.
- Unter Windows erstmals bestätigt: Pillow 13.0.0, pypdf 6.21.2 und pypdfium2 5.14.0 laufen mit dem Programm durch alle Tests. Einzelheiten: `CHANGELOG.md`.

## Neu in 0.9.1 – Fehlerkorrektur, Lizenz, Sicherheitsstand
- **Behoben: „nullnull“ oben im Hilfe-Menü.** Wenn keine neue Version bekannt war, setzte das Menü zwei leere Einträge direkt in die Seite, und der Browser machte daraus den Text „null“. Derselbe Fehler stand im Dialog „Auf Themen umstellen“ (Text „null“ unter der Vorschau, wenn kein Tag entfällt). Ein neuer Test sucht solche Stellen im gesamten Oberflächencode.
- **Wieder da: Lizenz und ehrliche Selbstbeschreibung.** 0.8.0 bis 0.9.0 waren aus 0.7.1 weitergebaut worden; dadurch fehlten die Änderungen aus 0.7.2: die Lizenzhinweise, `THIRD-PARTY-NOTICES.txt`, `testpaket/` für Fremdrechner, pi-heif statt pillow-heif in der EXE und der Hinweis „kein GoBD, Beta“ (README, Handbuch, Dialog „Über Babierlos-BL“). Alles zurückgeholt und an den Stand 0.9.0 angepasst (PDF/A auf Wunsch).
- **Mindestversionen angehoben:** Pillow ab 13.0.0, pypdf ab 6.21.2 (Stand 26.10.2026). **Python ab 3.11 nötig**, weil Pillow 13 Python 3.10 nicht mehr unterstützt; `start_babierlos_bl.bat` bietet bei älterem Python die Installation einer neueren Fassung an. Das Bau-Skript und die Systemprüfung nennen jetzt 3.11.
- Unter Windows noch nicht gebaut oder geprüft (siehe CHANGELOG).

## Neu in 0.9.0 – PDF/A (optional, mit Ghostscript)
- abgelegte PDFs lassen sich in **PDF/A-2b** umwandeln (Langzeitlesbarkeit): einzeln, für mehrere Dokumente oder – abschaltbar, Standard aus – beim Import. Das Original bleibt immer erhalten; E-Rechnungen (PDF mit XML-Anhang) bleiben unverändert.
- Dafür braucht es **Ghostscript** (nicht in der EXE enthalten). Das Programm sucht es bei jedem Aufruf neu (auch eine vorhandene Installation, kein Neustart). Fehlt es, **fragt** es, ob es den offiziellen Installer laden und – nach Prüfung der Signatur – starten soll (Windows). Ohne Ihr Ja geschieht nichts.
- Ehrlich: eigene Teilprüfung, kein PDF/A-Validator, keine GoBD-Zusage. Unter Windows noch nicht geprüft. Einzelheiten: CHANGELOG und Handbuch.

## Neu in 0.8.1 – E-Rechnung an echten Dateien geprüft
- ZUGFeRD 1.x wird jetzt auch gelesen; der Leser wurde an echten Beispieldateien (Mustang, KoSIT) geprüft. Einzelheiten: CHANGELOG.

## Neu in 0.8.0 – E-Rechnung lesen
- Enthält eine PDF eine elektronische Rechnung (**ZUGFeRD 1.x/2.x, Factur-X, XRechnung** als PDF mit XML-Anhang), trägt der Import **Betrag und Fälligkeit** aus den Rechnungsdaten ein – exakt statt geschätzt. Nur Euro, keine Gutschriften; die Werte tragen die Marke „automatisch – bitte prüfen“. Abschaltbar mit der bisherigen Einstellung.
- Das XML wird als fremde Datei vorsichtig gelesen (Größenlimit, keine Entitäten). Keine neue Abhängigkeit, keine Netzverbindung. Nicht enthalten: reine XML-Dateien importieren, Prüfung auf Gültigkeit.

## Neu in 0.7.2 – Fremdlizenzen und ehrliche Selbstbeschreibung
- **Fremdbestandteile:** Die Lizenzen der eingebauten Bestandteile stehen in `THIRD-PARTY-NOTICES.txt`; die Datei liegt auch in der EXE und wird im Programm unter „Über Babierlos-BL“ genannt. (Eine eigene Lizenzangabe des Programms gibt es seit 0.9.4 nicht mehr.)
- **HEIC in der EXE mit pi-heif statt pillow-heif:** Die Räder von pillow-heif enthalten nach Angabe des Projekts GPL-Code (x265), den das Programm nicht braucht (es liest HEIC nur). pi-heif liest nur und steht unter LGPL/BSD. Das Bau-Skript baut pillow-heif ausdrücklich **nicht** mehr in die EXE ein. In der Python-Variante funktioniert ein selbst installiertes pillow-heif weiterhin.
- **Ehrliche Selbstbeschreibung:** Hinweis „kein PDF/A, nicht GoBD-konform, Beta“ im Kopf dieser Datei und im Dialog „Über Babierlos-BL“ (Abschnitt „Was das Programm nicht ist“). Seit 0.9.0 ist PDF/A auf Wunsch möglich; die Hinweise sind entsprechend formuliert.

## Neu in 0.7.1 – Hilfe, wenn Windows die EXE blockiert
- **`start_babierlos_bl.bat`** sucht Python, erklärt und fragt, bevor sie Python oder Pakete installiert; **`LIES-MICH-ZUERST.txt`** und das Handbuch (Abschnitt „Das Programm startet nicht?“) helfen bei SmartScreen, Smart App Control und Virenwarnungen.
- Die EXE liegt jetzt in **`EXE\`**; `build_babierlos_bl.bat` baut außerhalb des Ordners mit festgelegter PyInstaller-Fassung. Die Daten bleiben in `%LOCALAPPDATA%\Babierlos-BL`. Sonst unverändert gegenüber 0.7.0.

## Neu in 0.7.0 – Meldungen am Symbol im Infobereich
- **Nach dem Import aus dem Eingangsordner:** Läuft Babierlos-BL nur im Infobereich (kein Fenster offen), meldet es sich nach dem Import mit dem Ergebnis, z. B. „3 Dokumente importiert“ oder „1 Datei konnte nicht importiert werden“. Mehrere Scans kurz hintereinander ergeben eine Meldung. Klick auf die Meldung öffnet den Posteingang. Abschaltbar unter Einstellungen → Import → Eingangsordner.
- **Wenn eine automatische Sicherung scheitert** (beim Start, stündlich, nach Änderungen), z. B. weil die USB-Platte abgezogen oder voll ist: Warnung am Symbol, Klick öffnet das Sicherungsfenster. Gemeldet wird einmal je Störung, erneut erst nach einer erfolgreichen Sicherung oder nach 24 Stunden.
- Neue Versionsreihe nach 0.6.x „stabil“; noch ohne Beinamen, bis sie unter Windows geprüft ist. Korrekturen dazu heißen 0.7.1, 0.7.2 …

## Neu in 0.6.3 – Handbuch genauer
- Das Handbuch nennt jetzt die damals einzige Internetverbindung des Programms (seit 0.9.0 gibt es auf Ihr Ja eine zweite, siehe oben): die Abfrage, ob es eine neue Version gibt (höchstens einmal täglich, abschaltbar unter Einstellungen → Updates). Dokumente und Einstellungen verlassen den Rechner nie. Das Programm arbeitet unverändert.

## Neu in 0.6.2 – Dokumentation für die Veröffentlichung
- Handbuch, Beispiele in der Oberfläche und Änderungsliste enthalten keine persönlichen Angaben mehr (Beispielpfade, Ortsnamen, Notizen aus der Entwicklung). Das Programm arbeitet unverändert.

## Neu in 0.6.1 – Korrekturen zu „stabil“
- **HEIC-Fotos in der EXE:** `build_babierlos_bl.bat` installiert pillow-heif mit und baut es in die EXE ein. Bisher half eine Installation mit pip der EXE nicht, und die Systemprüfung schlug trotzdem den pip-Befehl vor. Die EXE zeigt jetzt stattdessen, was zu tun ist: die EXE neu bauen. Administratorrechte sind dafür nicht nötig.
- **Beenden über das Symbol im Infobereich:** Das noch offene Programmfenster schließt sich jetzt selbst bzw. zeigt „Babierlos-BL wurde beendet“. Bisher blieb es stehen, und jeder Klick endete mit „Failed to fetch“.

## Neu in 0.6.0 „stabil“
- **Stabile Version:** Inhalt wie 0.5.4, jetzt unter Windows vollständig bestätigt (alle 700 Tests und der Praxistest „Mit Windows starten“ mit Ab- und Anmelden). Ab hier gibt es nur noch Fehlerkorrekturen (0.6.1, 0.6.2 …).
- Seit der letzten stabilen Version 0.3.0 dazugekommen: Symbol im Infobereich und „Mit Windows starten“, Hinweis auf neue Versionen (Update-Ordner und Website), Einstellungen in Reitern mit der Sicherung an einer Stelle, verständliche Anzeige des Programmstarts, Korrekturen aus fünf Testläufen unter Windows.

## Neu in 0.5.4 – Korrektur nach dem vierten Testlauf unter Windows
- Lehnt das Programm einen Upload oder eine Anfrage ab (z. B. ungültige Datei, nicht angemeldet), kommt unter Windows jetzt die Fehlermeldung an. Vorher konnte der Browser stattdessen nur einen Verbindungsabbruch sehen.

## Neu in 0.5.3 – Einstellungen in Reitern, Programmstart verständlich
- **Einstellungen in fünf Reitern:** Allgemein · Import · Erkennung · Sicherung · Darstellung, statt einer langen, unsortierten Liste. „Speichern“ gilt für alle Reiter.
- **Sicherung nur noch an einer Stelle:** Einstellungen → Reiter „Sicherung“ zeigt Ziel, Zeitpunkte und letzte Sicherung und öffnet das Sicherungsfenster. Der doppelte Eintrag unter „Verwalten“ entfällt.
- **Einstellungen → Programmstart zeigt in Klartext, was Windows beim Anmelden startet und was gerade läuft**, zum Beispiel „Eingetragen: Python-Version – …\start_babierlos_bl.pyw“ und „Läuft gerade: EXE 0.5.3 – …\babierlos_bl_v0_5_3.exe“. Bisher stand dort nur die rohe Befehlszeile. Der Knopf heißt jetzt „Das laufende Programm eintragen“.
- Liegt die EXE noch im Bau-Ordner, weist das Programm darauf hin, sie vor dem Eintragen an einen festen Ort zu legen.
- run_test.bat: Der Schlusstext erklärt übersprungene Tests richtig. Bisher hieß es pauschal „Tesseract nicht installiert“.

## Neu in 0.5.2 – Korrektur nach dem zweiten Testlauf unter Windows
- **Sicherung → „Ziel prüfen“ verlangt einen vollständigen Pfad** (z. B. E:\Sicherung oder \\NAS\Backup), wie schon beim Speichern. Vorher hätte ein nur eingetippter Name wie „Sicherung“ einen Testordner im aktuellen Ordner des Programms angelegt. Lange Fehlermeldungen werden gekürzt.
- Tests öffnen unter Windows kein echtes Meldungsfenster mehr (bisher erschien „Sicherung beim Beenden …“ und wartete auf OK).

## Neu in 0.5.1 – Korrektur nach dem ersten Testlauf unter Windows
- **Groß-/Kleinschreibung in Dateinamen wird jetzt wirklich angeglichen.** Unter Windows behielten PDF-Dateien bisher ihren alten Namen, wenn sich nur die Schreibweise eines Korrespondenten oder Typs änderte (z. B. „Amazon“ → „AMAZON“). Daten gingen dabei nicht verloren. Beim ersten Start von 0.5.1 werden betroffene Dateinamen automatisch angeglichen; zu sehen unter *Verwalten → Dokumentenordner prüfen und reparieren*.
- Meldung bei sehr langen, nicht vorhandenen Ordnerpfaden gekürzt.
- Tests laufen jetzt auch unter Windows durch: Sie öffnen keine echten Explorer-Fenster mehr und hängen nicht mehr vom Standardbrowser oder einer Tesseract-Installation des Test-PCs ab.

## Neu in 0.5.0 – Hinweis auf neue Versionen
- **Babierlos-BL meldet neue Versionen** – im Fenster (Meldung, Statusleiste, Menü *Hilfe*) und am Symbol im Infobereich, einmal je Version. Es installiert nie selbst.
- **Zwei Quellen:** ein **Update-Ordner** (z. B. ein synchronisierter Cloud-Ordner; gesucht wird `Babierlos-BL_vX.Y.Z.zip`, die Neuerungen kommen aus dem Abschnitt „Neu in …“ der README im ZIP) und die **Versionsdatei der Website** `https://replikant.net/babierlos_bl_version.json` (höchstens einmal täglich, nur Abruf).
- **Fenster „Neue Version verfügbar“** mit den Neuerungen seit der installierten Version, „Update-Ordner öffnen“, „Website öffnen“, „Diese Version nicht mehr melden“.
- **Einstellungen → Updates:** an/aus, Update-Ordner, Website an/aus und Adresse, Stand beider Quellen, „Jetzt prüfen“.
- **Gemeinsames Format „replikant-version“** für alle Programme auf replikant.net (`<key>_version.json`); `py babierlos_bl.py --versionsdatei <Ordner>` erzeugt die Datei aus README und CHANGELOG.

## Neu in 0.4.0 – Mit Windows starten, Symbol im Infobereich
- **Symbol im Infobereich** (unten rechts neben der Uhr), solange Babierlos-BL läuft: Klick öffnet das Fenster, Rechtsklick → *Babierlos-BL öffnen · Handbuch · Beenden*. Der Tooltip zeigt, was gerade läuft (Import, Sicherung, Überwachung). Ohne Zusatzpaket, direkt über die Windows-Schnittstelle.
- **Einstellungen → Programmstart → „Mit Windows starten“** (wirkt sofort, nur für Ihr Benutzerkonto): Beim Anmelden startet Babierlos-BL ohne Fenster im Infobereich und überwacht den Eingangsordner. Dabei wird „Programm beenden, wenn das Fenster geschlossen wird“ ausgeschaltet; das Schließen des Fensters lässt das Programm weiterlaufen (einmal je Sitzung eine Benachrichtigung).
- **Herunterfahren/Abmelden:** Windows meldet es dem Programm, es beendet sich geordnet – ohne Sicherung „beim Beenden“ (dafür lässt Windows keine Zeit). Deshalb Hinweis mit Knopf „„Stündlich“ einschalten“, wenn die Sicherung nur beim Start/Beenden läuft.
- **Nach einem Update** genügt ein Start der neuen Version: Ein Autostart-Eintrag auf eine ältere oder nicht mehr vorhandene Version wird umgestellt. Im Task-Manager abgeschaltete Einträge werden angezeigt.
- **Einstellungs-Export mit Programmversion im Dateinamen:** `Babierlos-BL_Einstellungen_v0.4.0_<Rechner>_<Datum>.json`.
- Startparameter `--tray` (ohne Fenster, nur Symbol); lässt sich kein Symbol anlegen, öffnet sich das Fenster – das Programm läuft nie unbemerkt.
- Archivformat 1, Index-Schema 4 und Einstellungsformat unverändert.

## Neu in 0.3.0 „stabil“ (Sicherheits-Review)
Keine neuen Funktionen. Der gesamte Code wurde auf Angriffsflächen und Fehler geprüft; „stabil“ heißt: ab hier nur Korrekturen (0.3.1, 0.3.2 …). Der Abgleich zwischen PC und Laptop kommt mit **0.4**.
- **LibreOffice gehärtet:** eigenes Profil mit abgeschalteten Makros, externe Verknüpfungen werden nie aktualisiert. Die eigene LibreOffice-Installation bleibt unberührt.
- **Schutz vor Zip-Bomben** bei `.docx .xlsx .pptx .odt .ods .odp` (über 500 MB entpackt bzw. auffällig stark gepackt → Ablehnung vor dem Öffnen).
- **Bildformate beschränkt** auf JPEG, PNG, TIFF, BMP, WebP, GIF, HEIC: eine getarnte Datei landet nicht mehr in einem der rund 40 übrigen Leser.
- **Python-Pakete auf sicherem Stand:** Pillow ≥ 12.3.0, pypdf ≥ 6.14.2, pypdfium2 ≥ 5.13.0 (bekannte Lücken in älteren Fassungen). `start_babierlos_bl.bat` prüft und aktualisiert bei jedem Start. Die Systemprüfung zeigt „Veraltet“ mit „Jetzt aktualisieren“. **EXE neu bauen.**
- **Server robuster:** Falsche Anfragen (negative Länge, falsche Datentypen, Unsinn in Zahlen, überlange Pfade) ergeben eine klare Meldung statt „Interner Fehler“ oder einer hängenden Anfrage. Erneut geprüft mit 30 703 absichtlich fehlerhaften Anfragen: kein Fehler mehr.
- **Datensicherheit bei Stromausfall:** Kopien werden vor dem Umbenennen auf den Datenträger geschrieben.
- „Texterkennung neu“ bei zusammengefügten Dokumenten mit Office-/Text-/Mail-Teil: klare Meldung.

## Neu in 0.2.43
- **Korrespondent wird erkannt – über Namen und Kennzeichen, nicht gelernt.** Beim Import sucht das Programm die schon vergebenen Korrespondenten (und frei ergänzbare *Kennzeichen* wie „heise online“, „ZEIT ONLINE“) als ganzes Wort im **Dateinamen, Titel und Kopf** des Dokuments. Eingetragen wird nur bei genau einem Treffer der höchsten Stufe; sonst Vorschläge zum Anklicken im Dokument. Kurze Namen („ct“, „SZ“) nur im Dateinamen/Titel, Platzhalter („divers“, „Unbekannt“) nie. Selbstkontrolle an Ihren gespeicherten Dokumenten: Ein Name, der ab 3 Treffern unter 90 % richtig liegt, wird nur noch vorgeschlagen. Messung am echten Dokumentenordner: **61 richtig, 0 falsch**, 17 bisher leere Dokumente eindeutig erkennbar.
- **Verwalten → „Korrespondent-Erkennung (Kennzeichen, nachtragen) …“:** Kennzeichen und „nie automatisch“ je Korrespondent, Prüfwerte, und „Dokumente ohne Korrespondent prüfen …“ mit Liste zum Bestätigen (überschreibt nie, rückgängig machbar). Kennzeichen liegen im Dokumentenordner (`konfig\korrespondenten.json`) und ziehen beim Umbenennen/Zusammenführen mit.
- **Themen-Vorschläge:** bis zu drei gelernte Themen im Dokument („Passt vermutlich:“), nie automatisch (Messung: mindestens ein richtiges unter den Vorschlägen in rund 81 %).
- **Betrag und Fälligkeit vorbelegen** (Ihre Entscheidung): nur bei Typ Rechnung/Mahnung und **eindeutigem** Ergebnis (bester Betrag ≥ 100 Punkte und ≥ 25 vor dem zweiten); Fälligkeit nur mit Betrag, nur bei ausdrücklicher Angabe („zahlbar bis …“) und nur, wenn sie noch nicht vorbei ist (sonst würden alte Rechnungen als überfällig gemeldet). Messung: greift bei 14 von 26 Rechnungen, bei allen 7 mit von Ihnen eingetragenem Betrag richtig.
- **„automatisch – bitte prüfen“:** automatisch erkannter Korrespondent, gelernter Typ und vorbelegte Felder sind im Dokument markiert, bis Sie es speichern.
- **Dateinamen an die Schreibweise angleichen:** z. B. `…_AMAZON_Rechnung_…pdf` bei Korrespondent „amazon“ (Rest aus 0.2.41/0.2.42) – automatisch beim Start, sichtbar unter *Verwalten → Dokumentenordner prüfen und reparieren*.
- Einstellungen (je Rechner): „Korrespondent … erkennen“, „Betrag und Fälligkeit … eintragen“ (beide Standard an). Archivformat 1 und Index-Schema 4 unverändert (neue optionale Marken `korr_auto`, `felder_auto`).

## Neu in 0.2.42 (Fehlerbehebung – bitte installieren)
- **Behoben: „Metadaten-Datei des Dokuments fehlt im Dokumentenordner“.** Bis 0.2.41 löschte eine Änderung **nur der Groß-/Kleinschreibung** eines Korrespondenten oder Typs (z. B. „Amazon“ → „AMAZON“, auch über *Verwalten → Korrespondenten*) unter Windows die Metadaten-Datei der betroffenen Dokumente – Windows behandelt „Amazon.json“ und „AMAZON.json“ als dieselbe Datei; das Programm schrieb die neue und löschte danach die „alte“. Jetzt wird bei reiner Änderung der Schreibweise über einen Zwischennamen umbenannt, und eine Datei wird nur gelöscht, wenn sie nachweislich eine andere ist. Gleiches gilt für „Rückgängig“ und die Sicherung (die die neue Fassung sonst nach `_alt` verschoben hätte).
- **Automatische Wiederherstellung beim Start:** Fehlt eine Metadaten-Datei, obwohl die PDF da ist, wird sie aus dem Suchindex wiederhergestellt (Titel, Datum, Korrespondent, Typ, Tags, Notiz, Felder, Text), statt den Eintrag zu verwerfen; ohne Indexeintrag aus PDF und Dateiname (Dokument kommt in den Posteingang). Auch „Index neu anlegen“ rettet zuerst.
- **Verwalten → „Dokumentenordner prüfen und reparieren …“** und in der Fehlermeldung der Knopf **„Prüfen und reparieren …“** samt Link ins Handbuch.
- **Suchbegriff sichtbar:** Ein eingetragener Suchbegriff gilt auch in Posteingang, Neu importiert, Fällig und Papierkorb. Er steht jetzt als Kästchen über der Liste; ist die Ansicht dadurch leer, erklärt ein Hinweis das und bietet „Suchbegriff entfernen“.

## Neu in 0.2.41
- **Scanner-Text wird geprüft** (Anlass: Rechnung von EPSON Scan ohne Betragsvorschlag, Titel aus Strichcode-Resten). Manche Scanner (beobachtet: EPSON Scan, Canon IJ Scan Utility) legen eine eigene, oft unbrauchbare Textebene in die PDF; bis 0.2.40 lief Tesseract dann nicht. Jetzt wird jede Seite bewertet (**Textqualität** = Anteil der Zeichen in echten Wörtern, Zahlen, Beträgen, Adressen; geeicht am echten Dokumentenordner): unter 50 % erkennt Tesseract die Seite neu; gescannte Seiten mit mäßigem Text (unter 85 %) ebenfalls, aber der neue Text gilt nur, wenn er deutlich besser ist. PDFs mit echtem Text bleiben unverändert. Meldung im Auftrag, Original bleibt.
- **Verkehrt herum oder quer eingelegte Blätter** werden erkannt (Ausrichtungserkennung von Tesseract, sonst Ausprobieren) und gedreht – nur, wenn der Text dadurch deutlich besser wird. **Scans werden nicht mehr hochgerechnet** (200-dpi-Schwarzweiß-Scan: „30,95“ statt „3 0,95“).
- **„Texterkennung“ erkennt wirklich neu:** Der Knopf (im Dokument jetzt immer als „Texterkennung neu“, wenn Tesseract da ist und das Original Scan/Bild/PDF ist; ebenso in der Auswahlleiste) ruft Tesseract für jede Seite und übernimmt die vorhandene Textebene nur noch dort, wo sie nachweislich besser ist. Ein automatischer Titel aus Zeichensalat wird ersetzt, eigene Angaben bleiben.
- **Kein Müll als Titel:** Zeilen ohne echte Wörter werden nicht mehr als Titel verwendet.
- **Verwalten → „Schlechte Texterkennung finden (Scanner-Text) …“:** listet ältere Dokumente mit unbrauchbarer („Zeichensalat“, vorausgewählt) oder mäßiger Scanner-Textebene und plant die Neu-Erkennung als Auftrag ein. Im Dokument selbst erscheint bei Zeichensalat ein roter Hinweis mit „Text neu erkennen“. Am echten Dokumentenordner (Stand 06.10.2026) fallen neben der EPSON-Rechnung mindestens zwei weitere Scans (Canon) als Zeichensalat auf, darunter ein verkehrt herum gescanntes Blatt.
- **Einstellungen übertragen (anderer PC)** (Beschluss C): *Einstellungen → Exportieren …* in eine Datei Ihrer Wahl, *Importieren …* mit Vorschau (bisher → neu, fehlende Ordner, nicht Übernommenes). Dokumentenordner und Programmpfade werden nie übernommen, Ansicht und Fenster nur mit Haken. Regeln, Themen, Felder und Ansichten reisen weiter mit dem Dokumentenordner.
- Index-Schema 4 und Archivformat 1 unverändert (kein Neuaufbau).

## Neu in 0.2.40
- **Dokumenttyp wird gelernt – und nur bei Sicherheit automatisch gesetzt** (Auswertung der Messung mit *Erkennung-Messung* v1.1 am echten Dokumentenordner: Regel-Typen waren zu rund 40 % falsch, ein Lernverfahren erreichte bei den sichersten 70 % der Dokumente etwa 96 %). Das Programm lernt aus den Dokumenten, deren Typ **Sie bestätigt** haben (selbst gesetzt oder beim Speichern stehen gelassen), und bestimmt die **Sicherheitsschwelle selbst** per Kreuzvalidierung (Ziel: mindestens 95 % der automatisch gesetzten Typen richtig). Darunter bleibt der Typ leer.
- **Vorschläge zum Anklicken** im Dokument unter „Dokumenttyp“, solange das Feld leer ist (grün = sicher, violett = nicht sicher genug); gespeichert wird erst mit „Speichern“.
- **Regel-Typen gelten nur noch, wenn das Gelernte sie bestätigt** (ab 30 bestätigten Dokumenten). Sicher abweichendes Gelerntes gewinnt, unsicher abweichendes lässt den Typ leer. Korrespondent und Tags der Regeln unverändert. Regeln, die den Typ oft falsch setzen, werden dadurch wirkungslos.
- **Kein Lernen aus eigenen Entscheidungen:** Automatisch gesetzte Typen tragen die Marke `typ_auto` in der JSON-Datei (optionales Feld, Archivformat 1 unverändert) und zählen erst, wenn Sie das Dokument speichern oder den Typ setzen; Umbenennen, Tags, Papierkorb, Zusammenfügen ändern daran nichts.
- **Einstellungen → Dokumenttyp beim Import:** Haken zum Abschalten (Standard: an, je Rechner) und Klartext-Zustand (Anzahl gelernter Dokumente, Anteil sicher gesetzter Typen, erwartete Trefferquote, Typen mit zu wenigen Beispielen). Gleiche Kurzinfo im Regeldialog. „Regeln anwenden“ füllt leere Typen nach denselben Grundsätzen.
- Ohne genug Lernmaterial (unter 30 bestätigte Dokumente oder weniger als zwei Typen mit je 3 Dokumenten) ändert sich nichts gegenüber 0.2.39. Index-Schema 4 und Archivformat 1 unverändert (kein Neuaufbau).

## Neu in 0.2.39
- **Haken „Papierkorb mitsuchen“ in der Suche** (Wunsch): Bisher fand die Suche nur aktive Dokumente; wer ein weggeworfenes Dokument suchte, musste erst in den Papierkorb wechseln. Sobald ein Suchbegriff eingegeben ist, erscheint über der Liste der Haken **„Papierkorb mitsuchen“** (auch im Menü *Ansicht* → „Papierkorb mitsuchen (bei der Suche)“, Standard: aus, je Rechner gespeichert).
- **Treffer aus dem Papierkorb sind nicht zu übersehen:** roter Chip „Papierkorb“, rötlich hinterlegte Zeile, und der Zähler nennt sie: „4 Dokumente (davon 2 im Papierkorb)“. Ein Klick öffnet das Dokument; dort steht **Wiederherstellen**.
- **Gilt nur, solange ein Suchbegriff eingegeben ist** und nicht in den Sonderansichten Papierkorb, Posteingang, Neu importiert, Fällig und „Ohne Text“ (dort zählt der Papierkorb bewusst nie mit). Summen von Betragsfeldern zählen Papierkorb-Dokumente weiterhin nicht mit.
- **Sammelaktionen in der gemischten Liste:** Wiederherstellen und „In den Papierkorb“ wirken jeweils nur auf die passenden Dokumente (z. B. „Wiederherstellen (1)“, „In den Papierkorb (2)“); *Zusammenfügen*, *Erledigt* und *Zu prüfen* fehlen, sobald ein Papierkorb-Dokument angehakt ist; *Endgültig löschen* gibt es nur in der Papierkorb-Ansicht bzw. im Dokument (mit der bekannten Rückfrage).
- **Leeres Ergebnis:** Ohne Haken weist die Liste darauf hin, dass der Papierkorb nicht durchsucht wurde (mit Knopf „Papierkorb mitsuchen“). Die Suche verändert nichts; Quelldateien sind nie betroffen.
- Archivformat 1 und Index-Schema 4 unverändert (kein Neuaufbau).

## Neu in 0.2.38
- **Rückfrage „Endgültig löschen“ unmissverständlich** (Rückmeldung mit Bildschirmfoto: „… samt PDF und Originaldateien“ weckte den Verdacht, auch die Quelldatei werde gelöscht). Der Dialog heißt jetzt „Endgültig aus dem Dokumentenordner löschen?“ und sagt in zwei Kästen, was **gelöscht** wird (PDF, die beim Import angelegte Kopie der Originaldatei, Titel/Tags/Notiz/erkannter Text) und was **unberührt bleibt** (Ihre ursprüngliche Datei am Herkunftsort, „_verarbeitet“ im Eingangsordner, bereits angelegte Sicherungen). Gleiche Klarstellung im Knopf-Hinweis, als **dauerhafte Hinweiszeile oben im Papierkorb** und im Handbuch. **Das Verhalten selbst ist unverändert und gewollt:** Quelldateien werden nie gelöscht.

## Neu in 0.2.37
- **Betrag auslesen deutlich zuverlässiger** (Rückmeldung: Bei einer Rechnung wurde der Betrag nicht erkannt). Die Vorschläge im Feld *Betrag* verstehen jetzt auch: **Tabellen mit getrennten Spalten** (Bezeichnungen „Netto / MwSt / Gesamtbetrag“ in einem Block, die Beträge darunter), **Tausenderleerzeichen** („1 234,56“ wurde bisher fälschlich als 234,56 vorgeschlagen), **Beträge in der Zeile unter der Bezeichnung** (auch nach Leerzeilen), **Punktformat ohne €** („Gesamtbetrag 119.00“), **OCR-Leerzeichen** („119, 00“) und **ganze Euro-Beträge** („119 €“, „119,-“). Stehen mehrere Beträge in einer Zeile, zählt die Bezeichnung direkt vor dem Betrag („Netto 100,00  MwSt 19,00  Gesamtbetrag 119,00“ → 119,00). Schwache Schreibweisen gelten nur bei eindeutigem Schlüsselwort und nie vor Einheiten („3.50 Stk“).
- **Ursache an der echten Rechnung:** Heißt der Nettobetrag „Gesamtbetrag“ und der Zahlbetrag „Gesamtbetrag incl. MwSt“, stand bisher der **Nettobetrag vorn**. Jetzt gilt „incl./inkl. MwSt“ als Brutto-Hinweis, und ein Betrag, der einem anderen plus 19 % bzw. 7 % entspricht, bekommt Vorrang (Chip-Hinweis „netto + MwSt“).
- Bleibt: Es wird nie automatisch gespeichert; die Vorschläge erscheinen beim Öffnen eines Dokuments mit erkanntem Text (auch bei bereits eingelesenen Rechnungen).
- Handbuch: veralteter EXE-Name (v0_2_31) korrigiert; EXE als empfohlene Startart ausgewiesen.

## Neu in 0.2.36
- **Datum aus dem Dateinamen** (Auswertung der ersten echten Messung): Steht im Text kein Datum, gilt jetzt zuerst das Datum im **Dateinamen** – z. B. `IMG_20220415_0009.pdf`, `PXL_20220415_123456789.jpg`, `Scan_2022-04-15.pdf`, `IMG-20220415-WA0001.jpg` oder `Rechnung 15.04.2022.pdf` –, erst danach das Änderungsdatum der Datei. Reihenfolge: Text → E-Mail/Dokumenteigenschaften → **Dateiname** → Änderungsdatum. Quelle im Dokument: „Datum im Dateinamen“. Nur eindeutige Formen (JJJJMMTT, JJJJ-MM-TT, JJJJ_MM_TT, JJJJ.MM.TT, TT.MM.JJJJ); Zukunftsdaten (mehr als 7 Tage), Jahre vor 1990 und ungültige Daten werden ignoriert. Gilt für neue Importe; bereits importierte Dokumente bleiben unverändert.
- **Quelle „manuell eingegeben“ nur noch bei geändertem Datum**: Bisher stand nach *jedem* Speichern „manuell“, auch wenn das Datum gar nicht angefasst wurde – die Herkunft (Text, Dateiname, Dateidatum …) ging dabei verloren. Bereits gespeicherte Dokumente behalten ihr „manuell“.

## Neu in 0.2.35
- **Fehler behoben: Neu importierte Dokumente erschienen erst spät in „Alle Dokumente“.** Der erste Import (Auftrag) nach dem Programmstart aktualisierte die Dokumentliste nicht – das Dokument tauchte erst auf, wenn etwas anderes die Liste neu lud. Jetzt erscheint es innerhalb weniger Sekunden.
- **Neu: Eintrag „Neu importiert“ in der Seitenleiste** (über den Jahren, mit Zähler): zeigt die Dokumente der letzten 7 Tage, zuletzt importierte zuerst; auch in gespeicherten Ansichten verwendbar.

## Neu in 0.2.34
- **Nicht erkannte E-Mail-Anhänge werden nie mehr still übergangen** (Wunsch): Die Meldung „Anhang nicht erkannt bzw. nicht unterstützt (Typ …)“ erscheint unter *Aufträge*; eine solche Mail wandert im Eingangsordner zur Kontrolle nach `_fehler`, auch wenn andere Teile (PDF, Mailtext) importiert wurden. Signaturdateien (.p7s, .asc, .sig) sind ausgenommen.

## Neu in 0.2.33
- **E-Mails (.eml) im Eingangsordner landeten in `_fehler`**, wenn sie keinen PDF-/Bild-/Office-Anhang hatten (Rückmeldung: Anhang war eine CSV-Datei). Jetzt: **CSV-/TSV-/Text-Anhänge** werden importiert (als PDF gesetzt, Original unverändert), **Anhänge ohne Dateinamen oder Endung** werden am Inhaltstyp bzw. Dateikopf erkannt, und eine **Mail ohne verwertbaren Anhang** wird als Mailtext archiviert (durchsuchbare PDF, Original = die .eml). **.csv/.tsv** lassen sich auch direkt importieren.
- **Kopfleiste**: Einstellung „immer zweizeilig“ und Ausblenden des Knopfs „Design“ (Einstellungen → Darstellung & Fenster).

## Neu in 0.2.32
- **Suchfeld** oben war bei mittleren Fensterbreiten so schmal, dass der Text nicht sichtbar war: jetzt mindestens 240 Pixel; die Knöpfe zeigen unter ca. 1560 Pixel nur Symbole (Hinweistext beim Darüberfahren), die Kopfleiste bricht bei Bedarf um.
- **Tags in der Liste abschaltbar** (Menü *Ansicht* → „Tags in der Liste anzeigen“, Standard: an): ruhigere Liste; Tags bleiben im Dokument, in der Suche und im Filter erhalten.

## Neu in 0.2.31
- **RegEx-Hilfe im Regeldialog** (Wunsch): Hinweiszeile „Was ist RegEx?“ mit Beispielmuster und Handbuch-Link, Tooltip am RegEx-Feld, **sechs Beispiele zum Anklicken** (Datum, Betrag, Rechnungsnummer, Kundennummer, IBAN, E-Mail), **Testfeld** mit sofortiger Markierung der Treffer und Fehlermeldungen auf Deutsch (mit Stelle im Muster), **„Auf meinen Dokumentenordner anwenden“** (auf wie viele Dokumente passt die Regel, nichts wird verändert).
- **Handbuch**: neuer Abschnitt „RegEx kurz erklärt“ (Zeichentabelle, Beispiele, Stolperstellen), Abschnitt Regeln überarbeitet.
- Fehlerhafte Muster werden auch beim Speichern der Regeln auf Deutsch gemeldet. Archivformat und Index-Schema unverändert (kein Neuaufbau).

## Neu in 0.2.30
- **Erinnerungen / Überfällig** (Auftrag): Dokumente mit Fälligkeitsdatum werden farbig markiert – **rot = überfällig**, **orange = bald fällig** (heute bis in 7 Tagen, einstellbar), nach Erledigung grün. Seitenleiste **„Fällig“** (mit Zähler), Hinweisleiste beim Start (abschaltbar), Chips in der Liste, Kontrollkästchen **„Fälligkeit erledigt“** im Dokument, Sammelaktion für markierte Dokumente. Alles rückgängig machbar. Einstellungen → *Fälligkeit & Erinnerung*.
- **Vorschläge aus dem Text** (Auftrag): Im Dokument schlägt das Programm **Betrag** (z. B. „Gesamtbetrag 1.234,56 €“) und **Fälligkeit** („zahlbar bis …“, „14 Tage netto“) als anklickbare Chips vor. Nichts wird von selbst gespeichert; Skonto-Fristen, Rechnungs-/Lieferdaten und Zeiträume werden nicht als Fälligkeit vorgeschlagen.
- **Projektdateien auf Stand gebracht** (Mängel aus 0.2.29): Handbuch, README, CHANGELOG, Dateiliste und EXE-Name stimmen mit der Version überein; die Verweise auf die Menüs („Verwalten“ statt „Hilfe“) sind korrigiert.
- Index-Schema 4 (einmaliger Neuaufbau beim ersten Start); Archivformat bleibt 1 (neues optionales Feld `faellig_erledigt` in der JSON-Datei).

## Neu in 0.2.29
- Fenster *Sicherung*: Beschriftung der Aufbewahrung jetzt „Ersetzte und gelöschte Dateien im Unterordner „**_alt**“ aufbewahrt für … Tage (0 = nie entfernen)“, das Wort **„Tage“ steht direkt neben dem Zahlenfeld**, dazu der Hinweis „Die Sicherung selbst wird nie nach Zeit gelöscht“ (auch nicht nach langer Zeit ohne Sicherung). Handbuch entsprechend ergänzt. Keine Änderung am Verhalten.

## Neu in 0.2.28
- **Sicherungsziel per Klick wählen und anlegen:** „Ordner wählen oder anlegen …“ im Fenster *Sicherung* zeigt Laufwerke, USB-Sticks und Netzlaufwerke; man klickt sich zum gewünschten Ordner durch und kann dort direkt einen **neuen Ordner anlegen**. Netzwerkpfade lassen sich eintippen. Gleiche Auswahl beim Wiederherstellen. (Ersetzt „Laufwerke anzeigen“.)
- **Deutliche Meldung, wenn eine Sicherung scheitert** (z. B. USB-Stick nicht eingesteckt, Netzwerk weg): im Programm als rote Meldung mit „Sicherung öffnen“; bei der **Sicherung beim Beenden** – wenn das Fenster schon zu ist – als **Windows-Meldungsfenster**. Hinweis beim Öffnen, wenn die letzte Sicherung älter als 3 Tage ist.
- **Klarere Beschriftung der Aufbewahrung:** „30“ sind **Tage**, nicht 30 Kopien. Die Sicherung ist ein Spiegel, jede Datei liegt dort einmal; nur Ersetztes und Gelöschtes kommt zusätzlich nach `_alt`. Erklärung zum Platzbedarf im Fenster und im Handbuch.

## Neu in 0.2.27
- **Sicherung** (ab 0.5.3: *Einstellungen → Reiter Sicherung*; bis 0.5.2 Menü *Verwalten → Sicherung …*): Dokumentenordner automatisch als Sicherungskopie auf einen frei wählbaren Ordner sichern – **lokal, Netzwerkordner (UNC) oder USB-Stick**. Zeitpunkte einzeln wählbar: *nach jeder Änderung, stündlich, beim Start, beim Beenden* (Mehrfachauswahl). Nur Neues und Geändertes wird kopiert, mit Prüfsummen; Alt-Versionen und Gelöschtes bleiben im Ziel zunächst in `_alt` erhalten (Aufbewahrung einstellbar). USB-Stick mit wechselndem Laufwerksbuchstaben wird wiedergefunden, ein fremder Datenträger wird nicht beschrieben. Sicherheitsbremse bei plötzlich fast leerem Dokumentenordner. Dazu **Sicherungskopie prüfen** und **Kopie zurückspielen** (immer in einen neuen Ordner).
- **Neues Menü „Verwalten“** neben „Einstellungen“: Sicherung, Tags/Korrespondenten/Typen, Eigene Felder, Gespeicherte Ansichten, Dokumentenordner aufräumen, Quelle abgleichen, Index neu anlegen. Diese Aktionen standen bisher unter „Hilfe“ (dort bleiben Handbuch, Systemprüfung, Info, Beenden).
- Statusleiste zeigt „Gesichert vor …“ bzw. „Sicherung einrichten“.
- Neue Datei `konfig\archiv_id.json` im Dokumentenordner (Kennung für die Sicherung; Archivformat bleibt 1). Neues Modul `babierlos_sicherung.py`.

## Neu in 0.2.26
- **Behoben (Befund aus der Praxis, 0.2.25)**: Das Datumsfeld einer alten Word-Datei blieb im PDF falsch – die Diagnose zeigte: **Word 95-Format**, das bisher übersprungen wurde. Jetzt werden auch Word 6.0/95-Dateien bearbeitet (Text, Kopf-/Fußzeilen, Fußnoten, Endnoten, Kommentare, Textfelder). Geprüft mit einer echten Word-6-Datei von 1997: vorher „heute“, jetzt das gespeicherte Datum.
- Diagnose-Werkzeug zeigt Word 6/95-Dateien vollständig an. Neuer Ordner `testdaten` (Testdatei für die automatischen Tests, Herkunft und Lizenz in `HERKUNFT.txt`).

## Neu in 0.2.25
- **Behoben (Befund aus der Praxis, 0.2.24)**: Datumsfeld im Briefkopf einer `.doc` zeigte im PDF weiter den Importtag. Ursache: Das Feld stand in einem **Textfeld** – Word legt diese Felder in eigenen Tabellen ab, die 0.2.24 nicht durchsuchte. Jetzt auch Textfelder (im Text und in Kopf-/Fußzeilen) und Endnoten.
- **Neu: `werkzeuge\doc_diagnose.bat`** – .doc-Datei darauf ziehen: zeigt Word-Version und welche Feldtypen wo stehen, **ohne Text und ohne Dateinamen**; verändert nichts.

## Neu in 0.2.24
- **Datum im PDF auch bei alten Office-Formaten**: `.doc` (Word 97–2003) – Datums-/Zeitfelder in Text, Kopf-/Fußzeilen, Fußnoten und Kommentaren zeigen den gespeicherten Wert statt des Importtags. `.xls` – Zellen mit genau `=HEUTE()` behalten ihren gespeicherten Wert (Formeln wie `=HEUTE()+30` nicht). `.ppt` – nicht möglich, PowerPoint speichert dort kein Datum. Original bleibt unverändert, kein Zusatzpaket nötig.
- **Dokumentdatum aus den Eigenschaften** jetzt auch bei `.doc .xls .ppt` („zuletzt gespeichert“, sonst „erstellt“).

## Neu in 0.2.23
- **Datum im PDF behoben**: Automatische Datumsfelder in Office-Dateien (`.odt .ods .odp .docx .xlsx .pptx .rtf`) werden vor der Umwandlung in einer Arbeitskopie durch den gespeicherten Wert ersetzt – das archivierte PDF zeigt das ursprüngliche Datum statt des Importtags. Das Original bleibt unverändert; `.doc/.xls/.ppt` sind nicht betroffen. Bereits importierte Dokumente: endgültig löschen und neu importieren.
- **Papierkorb**: Aktionsleiste mit **„Endgültig löschen“** für alle angehakten Dokumente (mit Rückfrage); „Zusammenfügen“ wird dort nicht mehr angeboten.
- **Behoben**: In der Aktionsleiste stand zwischen den Schaltflächen der Text „null“.

## Neu in 0.2.22
- **Datum behoben**: Hochgeladene Dateien (Ziehen & Ablegen, „Dateien wählen“) trugen bisher das *heutige* Datum, wenn im Text keins stand – jetzt gilt ihr Änderungsdatum. Office-Dateien: Datum im Text → „zuletzt gespeichert“ aus den Dokumenteigenschaften → Dateidatum. Ein automatisches Datumsfeld im Brief (zeigt beim Umwandeln das heutige Datum) wird erkannt und nicht als Dokumentdatum genommen. Frühere Importe bitte von Hand korrigieren.

## Neu in 0.2.21
- **Office-Dateien importieren**: Word, Excel, PowerPoint, OpenDocument (`.doc .docx .odt .rtf .xls .xlsx .ods .ppt .pptx .odp`) werden per **LibreOffice** (ohne Fenster, im Hintergrund) in PDF umgewandelt; das Original bleibt als `…original.docx` usw. im Dokumentenordner, Text ist sofort durchsuchbar (kein OCR), Schlüsselwörter werden zu Tags. Auch E-Mail-Anhänge.
- **LibreOffice muss installiert sein** (Download: https://de.libreoffice.org/download/download-libreoffice/) – bei Python-Version und EXE. Ohne LibreOffice klare Meldung samt Link; Hinweis im Importfenster, Eintrag in Systemprüfung und Willkommensfenster, Einstellungen → Office-Dateien (optionaler Pfad zu `soffice.exe`).
- Einstellung `libreoffice_pfad`; nichts am Archivformat oder Index geändert (kein Neuaufbau).

## Neu in 0.2.20
- **Posteingang**: neue Dokumente (Scanner, Fotos, Dateien, E-Mails; Ordnerimport nur nach Einstellung) sind „zu prüfen“ und stehen in der Seitenleiste unter **Posteingang**. Haken „Zu prüfen“ im Dokument (fällt beim Bearbeiten von selbst weg), „Erledigt & weiter“ öffnet das nächste, Sammelaktionen „Erledigt“ / „Zu prüfen“. Eigener Status statt „ohne Tags“; Altbestand gilt als erledigt. Einstellungen → Posteingang wählt die Herkünfte.
- **Tag-Vorschläge**: Chips in voller Breite, höchstens zwei Zeilen, **kein Bildlauf**; „Alle Themen (n)“ und „Vorschläge aus dem Text“ stehen links unter „Dokumenttyp“.
- Index-Schema 3 (einmaliger Neuaufbau beim ersten Start); Archivformat bleibt 1 (neues optionales Feld `pruefen`).

## Neu in 0.2.19
- **Index**: Fortschritt „Index: 120 von 566“, Zeitmessung im Protokoll, klare Meldung „Index-Datei gesperrt, bitte andere Instanz beenden.“ nach höchstens 15 s statt stillem Hängen, Hinweis bei ungewöhnlich langem Neuaufbau mit Schaltfläche **„Index neu anlegen“** (auch im Menü Hilfe).
- **Start** wartet, bis eine ältere Instanz wirklich beendet ist (Prozess, nicht nur Server).
- **Übersicht**: Tag-Vorschläge eingeklappt (erscheinen beim Tippen), Menü Ansicht → **Liste: kompakt** und **Größe 80–125 %**, ziehbarer Trenner zwischen Vorschau und Angaben (Vier-Spalten-Ansicht).
- Behoben: Trenner konnten über der PDF-Vorschau hängen bleiben.

## Neu in 0.2.18
- **Eigene Felder** (Standard: Betrag, Fälligkeit; weitere: Zahl, Datum, Ja/Nein, Text): Anzeige in Liste und Dokument, Filter (auch relative Datumsbereiche), Sortierung, Summen über alle Treffer, Sammelaktion „Feld setzen“, Verwaltung, rückgängig machbar.
- **Gespeicherte Ansichten** (Suche + Filter + Feldfilter + Sortierung) in der Seitenleiste.
- Index-Schema 2: wird beim ersten Start automatisch neu aufgebaut; Archivformat bleibt 1.

## Neu in 0.2.17
- **Themen**: feste, erweiterbare Tag-Liste (im Dokumentenordner gespeichert); Vorschläge im Tag-Feld, Hinweis bei Tags ohne Thema und bei Beschreibungen, „als Thema aufnehmen“.
- **Auf Themen umstellen** mit Zuordnungsdatei (CSV) und Vorschau, rückgängig machbar; Filter „nur an 1 Dokument“ in Verwalten.
- Behoben: lange Tags wurden still bei 40 Zeichen gekürzt; Sicherungen von „Rückgängig“ blieben nach Programmende liegen.

## Neu in 0.2.16
- **Seiten bearbeiten**: zusätzlich drehen, entfernen und Dokument teilen (alles rückgängig machbar).
- **Verwalten** von Tags, Korrespondenten, Typen: umbenennen, zusammenführen, löschen – in allen Dokumenten und Regeln.

## Neu in 0.2.15
- **Rückgängig** (Kopfleiste, Strg+Z): Angaben, Papierkorb, Zusammenfügen, Seiten ordnen, Sammelaktionen – bis zum Programmende, 30 Schritte.
- **Seiten ordnen** im Dokument (Vorschaubilder, Ziehen, Umkehren).
- Dokumenttyp: meistvergebene Typen stehen oben.
- Behoben: Texterkennung bei zusammengefügten PDFs nutzte nur das erste Original.

## Neu in 0.2.14
- Der **Eingangsordner** wird automatisch als Quellordner eingetragen (Scans in `_verarbeitet` werden beim Abgleich mit gelesen).

## Neu in 0.2.13
- **Quellpfad wird gespeichert** (Ordnerimport, Eingangsordner ohne Verschieben, .eml); ein erneuter Ordnerimport trägt ihn bei vorhandenen Dokumenten nach.
- **Verwalten → Quelle abgleichen …**: zeigt Archivdokumente, deren Originaldatei in der Quelle nicht mehr existiert (Abgleich nach Dateiinhalt). Nichts vorausgewählt, Löschen nur nach Bestätigung, nur in den Papierkorb (wiederherstellbar).

## Dateien
| Datei | Zweck |
|---|---|
| `babierlos_kern.py` | Dokumentenordner, Import, OCR, Suche (ohne Oberfläche) |
| `babierlos_bl.py` | Lokaler Server + Programmstart |
| `babierlos_sicherung.py` | Sicherung des Dokumentenordners (Ziel, Zeitplan, Prüfen, Wiederherstellen) |
| `babierlos_erechnung.py` | E-Rechnung (ZUGFeRD/Factur-X/XRechnung) im PDF lesen: Betrag und Fälligkeit (ab 0.8.0); reine XML-Rechnung: Positionen, Steuern, Zahlung und lesbare Darstellung (ab 0.13.0) |
| `babierlos_msg.py` | Outlook-`.msg` lesen (eigener Leser, nur Standardbibliothek; ab 0.11.0) |
| `babierlos_gsinstall.py` | Ghostscript nach Zustimmung laden, Signatur prüfen, Installer starten (ab 0.9.0) |
| `babierlos_scan.py`, `babierlos_scandienst.py`, `web/scan.js` | Scannen vom Netzwerkscanner (eSCL): Modul, Anbindung, Oberfläche (ab 0.10.0, optional) |
| `babierlos_update.py` | Hinweis auf neue Versionen: Update-Ordner, Versionsdatei der Website (ab 0.5.0) |
| `babierlos_tray.py` | Symbol im Infobereich und „Mit Windows starten“ (ab 0.4.0, Windows-Schnittstelle ohne Zusatzpaket), Meldungen am Symbol (ab 0.7.0) |
| `web/` | Oberfläche (HTML/CSS/JS, Symbole, Logo) |
| `start_babierlos_bl.bat` / `.pyw` | Start (mit / ohne Konsole) |
| `build_babierlos_bl.bat`, `babierlos_bl_v0_14_0.spec`, `version_info.txt` | EXE bauen (PyInstaller), Ergebnis in `EXE\` |
| `LIES-MICH-ZUERST.txt` | Hilfe bei Windows-Warnungen und Fehlstart |
| `testpaket/TESTPLAN.md`, `testpaket/FRAGEBOGEN.md` | Testplan und Rückmeldebogen für Tests auf fremden Rechnern (Sicherung, Wiederherstellung, Texterkennung, HEIC; ab 0.7.2) |
| `THIRD-PARTY-NOTICES.txt` | Lizenzen der Fremdbestandteile (ab 0.7.2) |
| `babierlos_bl.ico`, `babierlos_bl.png`, `werkzeuge/icon_erzeugen.py`, `werkzeuge/icon_band.py`, `werkzeuge/icon_basis.png`, `werkzeuge/icon_quelle.png`, `werkzeuge/icon_original.png` | Programm-Icon (Quellen und Erzeugung) |
| `werkzeuge/doc_diagnose.bat`, `werkzeuge/doc_diagnose.py` | Word-Diagnose (.doc-Aufbau ohne Text) |
| `testdaten/word6_datumsfeld_poi_Bug60942.doc`, `testdaten/HERKUNFT.txt` | Testdatei Word 6 mit Datumsfeld (Apache POI, Apache-Lizenz 2.0) – nur für `run_test.bat` |
| `Handbuch.html`, `README.md`, `CHANGELOG.md` | Handbuch (auch im Programm), Kurzanleitung, Änderungsverlauf |
| `test_babierlos_bl.py`, `run_test.bat` | Automatische Tests |
| `requirements.txt` | Python-Pakete |

## Grenzen (Kurzfassung)
Durchsuchbare PDF (PDF/A-2b nur auf Wunsch und nur mit Ghostscript, ohne Validator), **nicht GoBD-konform**, keine revisionssichere Archivierung · kein Abgleich des Dokumentenordners zwischen PCs (nicht umgesetzt; Einstellungen übertragbar) · Sicherung nur Dokumentenordner → Ziel, unter Windows noch ungetestet (Laufwerke, USB, Netzwerk) ·
Outlook-`.msg` (ab 0.11.0) vom Autor nur an einer Antwort mit Verlauf und einer Rich-Text-Mail geprüft, Anhang und eingebettete Mails nur mit Beispieldateien · deutsche OCR und HEIC waren in der Entwicklungsumgebung nicht testbar · Infobereich/Autostart (0.4.0) nur mit nachgebildeter Windows-Schnittstelle geprüft – echter Test unter Windows: `run_test.bat`.
