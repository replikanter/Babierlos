# Änderungen

## 1.14.1 (01.01.2027) – Überarbeitete Beispiele, Vorbereitung für GitHub
Neu im Programm ist nur der Link „Fremdlizenzen lesen“; sonst ändert sich am Verhalten nichts.
### Neu
- „Über Babierlos“: Link „Fremdlizenzen lesen“ zeigt `THIRD-PARTY-NOTICES.txt` und die vollständigen Lizenztexte der eingebauten Pakete (`THIRD-PARTY-LICENSES.txt`, erzeugt von `werkzeuge/lizenztexte_erzeugen.py`). Für die EXE erzeugt die .spec-Datei sie beim Bau aus den wirklich eingebauten Paketen. Bisher lagen die vollen Texte nur im Debian-Paket bei.
- `.github/`: Startseite, `SECURITY.md`, `CONTRIBUTING.md` und Formulare für Fehlermeldungen und Testberichte. `.gitattributes` hält Zeilenenden und Testdaten bytegenau.
### Geändert
- Beispielwerte (Telefonnummern, Beträge) in Regel-Hilfe, Handbuch, README, Änderungsliste und Tests ersetzt. Die Regel-Hilfe ist die einzige Stelle im Programm.
- `test_keine_echten_namen_in_den_ausgelieferten_dateien` liest seine Suchmuster aus der Datei, die `BABIERLOS_DATENSCHUTZ_MUSTER` nennt. Ohne sie wird der Test übersprungen.
- README (de/en): Der Code wurde von der KI Claude geschrieben; Idee, Anforderungen und Praxistests stammen vom Autor. Bisher hieß es „Teile des Quelltexts“.
- `THIRD-PARTY-NOTICES.txt`: Testdaten von Mustangproject und KoSIT ergänzt (mit NOTICE-Datei) und Hinweis auf die QR-Code-Bibliothek von Project Nayuki.
- `testpaket/`: Rückmeldung als Issue auf GitHub.
- Copyright-Jahr 2027 in Programm, Handbuch und README.
### Behoben
- README (de/en): Die als harmlos eingestuften Prüfmeldungen hat Claude beurteilt, nicht ein Mensch.
- `.gitignore`: Die Zeile `Werkzeuge/` hätte unter Windows auch den Programmordner `werkzeuge/` ausgeschlossen. ZIP, .deb und EXE ergänzt.
### Tests
- Neu, 2 Tests: `test_fremdlizenzen_mit_vollem_text_1141`, `test_exe_lizenztexte_aus_eingebauten_paketen_1141`.
- Linux: 2161 Tests ohne Fehler, 27 übersprungen (auf sechs Prozesse verteilt); `deb/tests` (3 + 18) grün.
- Windows: 2161 Tests ohne Fehler, 147 übersprungen (Browsertests nur unter Linux). Die EXE hat der Nutzer geprüft (rc3, 01.01.2027): Start, Version, „Fremdlizenzen lesen“, Dokument öffnen. Seitdem ist nur diese Datei geändert.

## 1.14.0 (31.12.2026) – Schneller bei großen Beständen
### Behoben
- Import-Bremse: Die Korrespondent-Erkennung prüfte nach fast jedem Import alle bestätigten Dokumente neu. `KorrPruefung` merkt sich die Ergebnisse, liest nur geänderte Dokumente und prüft nur neue Namen an allen; das Ergebnis ist dasselbe. Vor jedem Muster steht jetzt eine einfache Wortsuche.
- Hänger beim Öffnen nach dem Speichern: Je geöffnetem Dokument warteten drei Vorschlagsanfragen auf das Neulernen; der Browser hat nur sechs Verbindungen, das dritte Dokument blieb hängen. Jetzt antwortet der Server sofort: mit dem bisherigen Modell oder, wenn es noch keins gibt, nach höchstens 0,4 s mit `laeuft`; die Oberfläche fragt dann später erneut (`_lern_modell`, `holeGelernt`).
- Windows, „Im System-Viewer“, „Original öffnen“ und Ordner: War das Zielprogramm schon offen (z. B. Edge), blinkte es nur in der Taskleiste. Ursache: Babierlos läuft im Hintergrund und darf den Vordergrund nicht weitergeben. `vordergrund_erlauben` sendet ein leeres Mausereignis (keine Bewegung, keine Taste) und erlaubt danach den Wechsel. Gemessen unter Windows 11 mit Edge: vorher 0 von 2, nur mit Erlaubnis 0 von 2, so 2 von 2.
### Geändert
- Typ- und Themen-Lernen: Dauert ein Aufbau länger als 0,5 s, läuft er im Hintergrund, frühestens nach dem 20-Fachen seiner Dauer erneut. Bis dahin gilt das bisherige Modell, auch beim Import. Kleine Bestände lernen wie bisher sofort und genau. Ab 1.000 Dokumenten beginnt das Lernen nach dem Öffnen des Dokumentenordners; nur ein Import in dieser Zeit wartet.
- `Inhaltsverzeichnis.html`: Die Sperre gilt nur noch beim Lesen der Dokumente, nicht beim Aufbau und Schreiben der Seite. Von selbst schreibt das Programm sie frühestens nach dem 20-Fachen der letzten Dauer neu (höchstens 10 Minuten); beim Öffnen der Seite und beim Beenden wie bisher sofort.
### Tests
- Neu, 15 Tests: `TestLernenHintergrund1140` (5), `TestKorrPruefung1140` (3), `TestInhaltsverzeichnisAbstand1140` (2), `TestViewerVordergrund1140` (4, davon 1 nur unter Windows), `TestOeffnenOhneHaenger1140` (1, Browser). Mit 1.13.1 schlagen der Browsertest „drittes Dokument“ und die Tests zu Viewer und Inhaltsverzeichnis fehl.
- Gemessen (Linux, künstliche Dokumente). 5.000 Dokumente: Vorschläge nach dem Speichern 9 s vorher, 0,03 s jetzt; Import danach 8 s vorher, 0,03 s jetzt. 20.000 Dokumente: erste Vorschläge 37 s vorher, 1,2 s jetzt; Import nach dem Speichern jetzt 0,13 s.
- Linux: 2159 Tests ohne Fehler, 26 übersprungen (auf vier Prozesse verteilt); `deb/tests` (3 + 18) grün.
- Windows: 2159 Tests ohne Fehler, 146 übersprungen (Browsertests nur unter Linux). Die EXE hat der Nutzer geprüft (rc1, 31.12.2026): „Im System-Viewer“ holt Edge nach vorn, nach dem Speichern öffnet das nächste Dokument sofort. Die Programmdateien sind seitdem unverändert.
- `test_menue_bleibt_im_dokumentbereich` rollt jetzt erst zum Knopf und wartet kurz; mit neuerem Chrome schloss ein verspätetes Rollereignis das Menü, auch bei 1.13.1.
### Nicht geprüft
- „Im System-Viewer“ mit anderen Programmen als Edge.
- Große Bestände unter Windows und in einem Cloud-Ordner.
- Ein Import, der beginnt, bevor das erste Lernen nach dem Start fertig ist, wartet weiter darauf (bei 5.000 Dokumenten etwa 6 s, bei 20.000 etwa 30 s, einmal je Start).

## 1.13.1 (30.12.2026) – Posteingang und Liste berichtigt
### Behoben
- Posteingang (Meldung Nutzer, Linux; Windows nutzt denselben Quelltext): „Speichern“ ohne Änderung meldete „Gespeichert“, ließ das Dokument aber im Posteingang, auch nach „Rückgängig“. Jetzt ist es erledigt, außer der Haken „Zu prüfen“ wurde selbst gesetzt (`saveMeta`).
- Dokumentenliste: Nach einer Datumsänderung zeigte „weitere laden“ ein Dokument doppelt und ließ ein anderes aus (mehr als 100 Dokumente). Beim Nachladen holt `loadDocs` die Liste jetzt vollständig neu; gleichrangige Dokumente haben eine feste Folge (`d.id`).
- Geteilte E-Mail: Die Anhänge standen unter jedem Teil. Neue Teile übernehmen die Rolle der Mail nicht mehr; bei früher geteilten E-Mails zeigen Liste und `Inhaltsverzeichnis.html` die Anhänge einmal. Doppelte Dateien gab es nicht.
- Windows: „Inhaltsverzeichnis öffnen“ nahm über `os.startfile` den Standardbrowser. Jetzt öffnet `seite_im_browser` wie unter Linux ein weiteres Fenster des Browsers, in dem Babierlos läuft, und `T.seite_nach_vorn` fordert den Vordergrund an. Ist „Standardbrowser“ gewählt oder startet kein Browser, bleibt es bei `os.startfile`.
- Dokumentdatum: Ein Geburtsdatum („geboren am“, „geb.“, „Geburtsdatum“, „date of birth“, „born“; auch „am … in … geboren“) wird beim Import nicht mehr übernommen (`find_date`). Nicht erkannt: das Wort nur als Überschrift einer Tabellenspalte. Vorhandene Dokumente bleiben unverändert.
### Geändert
- Ein Dokument steht nur noch an einer Stelle (Entscheidung vom 30.12.2026): „Alle Dokumente“ und die Zahl daneben lassen aus, was im Posteingang steht (`/api/docs?ohne_posteingang=1`). Speichern bringt es dorthin, „Rückgängig“ zurück. Über der Liste steht, wie viele Dokumente noch im Posteingang sind, mit dem Knopf „Anzeigen“. Suche, Filter, „Neu importiert“, „Fällig“ und „Ohne Text“ finden weiter alle Dokumente; die aus dem Posteingang tragen die Marke „Posteingang“.
- Folge beim Update: Dokumente, die noch im Posteingang stehen, fehlen in „Alle Dokumente“, bis sie gespeichert oder als „Erledigt“ markiert sind. Dateien und JSON bleiben unverändert.
### Tests
- Neu: `TestPosteingangSpeichern1131` (9, davon 5 in Chromium). Ohne die Änderungen schlagen alle neun fehl. Dazu `TestInhaltsverzeichnisWindows1131` (3) und `TestGeburtsdatum1131` (3). Linux: 2144 Tests ohne Fehler, 25 übersprungen (auf mehrere Prozesse verteilt); `deb/tests` (3 + 18) grün. Sechs ältere Browsertests legen ihr Dokument jetzt gleich unter „Alle Dokumente“ ab.
- Windows: 2144 Tests ohne Fehler, 145 übersprungen (Browsertests nur unter Linux). Die Programmdateien sind seit der vom Nutzer unter Debian und Windows geprüften Testfassung rc3 unverändert.
### Nicht geprüft
- Geburtsdatum an einer echten Urkunde; geprüft sind Beispieltexte.
- Dauer des Nachladens bei sehr langen Listen: Es holt jetzt alle schon gezeigten Zeilen erneut (je 500 in einer Anfrage).

## 1.13.0 (26.12.2026) – Importierte Ordner in der Seitenleiste
### Neu
- Seitenleiste: Abschnitt „Importierte Ordner“ (ganz unten) mit den Ordnern aus Einstellungen → Import und der Zahl ihrer Dokumente. Ein Klick filtert (samt Unterordnern), auch zusammen mit Suche und anderen Filtern, im Fenster „Filtern“ und in gespeicherten Ansichten. Grundlage ist der beim Import gemerkte Quellpfad (`originale[].quell_pfad`, seit 0.2.12); die Ordner selbst werden nicht gelesen. Der Eingangsordner fehlt, solange kein Dokument auf ihn verweist.
- Dokumentenliste: Dokumente aus importierten Ordnern tragen einen farbigen Streifen (`.row.ord`, derselbe an den Ordnern in der Seitenleiste) und eine Marke mit Ordnersymbol und Ordnernamen; `/api/docs` liefert dazu je Eintrag `ordner` (`Archive.ordner_je_dokument`). Ohne Zeichen bleiben Dokumente ohne gemerkten Quellpfad, auch ins Fenster gezogene Dateien.
- Suchindex: neue Tabelle `doc_ordner`, Schema 6. Beim ersten Start wird der Index einmal neu aufgebaut; die JSON-Dateien bleiben unverändert.
### Geändert
- Statusleiste: Tesseract-Fassung und -Sprache entfallen. Fehlt die Texterkennung, steht dort weiter die gelbe Warnung, jetzt mit dem Grund im Hinweistext. Fassung und Sprachen stehen in der Systemprüfung.
### Behoben
- Linux (auch 1.12.0): „Inhaltsverzeichnis öffnen“ übergab die Seite über `xdg-open` dem Standardbrowser; war der schon offen, kam unbemerkt ein Tab hinzu. Jetzt öffnet `seite_im_browser` ein weiteres Fenster des Browsers, in dem Babierlos läuft (Chromium: eigenes Profil, Firefox: `-new-window`), und `T.seite_nach_vorn` holt es unter KDE über KWin nach vorn. Startet kein Browser oder ist „Standardbrowser“ gewählt, bleibt es bei `xdg-open`. Windows unverändert.
- Debian-Paket: `build_deb.sh` nimmt Neubauten derselben Programmversion als `1.13.0+2` usw. an. Mit unveränderter Paketfassung ließ apt das ältere Paket stehen („is already the newest version“).
### Verworfen
- Knopf „Inhaltsverzeichnis“ in der oberen Kopfzeile (nur in den nicht veröffentlichten Vorabfassungen rc1 und rc2): Die Seite ist für den Notfall gedacht und bleibt im Menü „Verwalten“.
### Tests
- Neu: `TestImportierteOrdner1130` (9, davon 1 in Chromium), `TestInhaltsverzeichnisLinux1130` (4), `TestInhaltsverzeichnisKwin1130` (1) und `TestTesseractStatusleiste1130` (Chromium). Linux: 2129 Tests ohne Fehler, 25 übersprungen. Ein mit 1.12.0 angelegter Dokumentenordner wurde mit 1.13.0 geöffnet: Dokumente erscheinen ohne neuen Import unter ihrem Ordner, die JSON-Dateien bleiben byte-gleich.
### Nicht geprüft
- Nach-vorn-Holen des Inhaltsverzeichnisses auf einem echten KDE-Desktop.
- Dauer des einmaligen Indexaufbaus bei großen Beständen.


## 1.12.0 (23.12.2026) – Debian-Paket
Stand: Endfassung vom 25.12.2026. Gegenüber der Vorabfassung rc4 ist nur der Abschnitt „Bereits importierte Ordner“ geändert (rc1 bis rc4 wurden nicht veröffentlicht). Ein Windows-Installer ist nicht enthalten.
### Neu
- Debian-Paket (.deb) für Debian 13 amd64: Bauskript `deb/build_deb.sh`, Python-Pakete mit festen Prüfsummen (`deb/requirements-deb.txt`) unter `/usr/lib/babierlos`; Start `babierlos`, Menüeintrag, AppStream-Angaben, Handbuchseite, `copyright`.
- Ablösen einer Installation durch `install.sh` beim ersten Start (`deb/dateien/uebernahme.py`), nur nach Zustimmung; `babierlos --alte-installation-entfernen`.
- Unsichtbarer Menüeintrag `chrome-127.0.0.1__-Default.desktop`, damit das Programmfenster unter KDE das Babierlos-Symbol statt „W“ zeigt.
- Versionsdatei: Feld `download_deb`, Schalter `--download-deb`; Update-Dialog der Paket-Fassung mit drei Schritten zur .deb.
- THIRD-PARTY-NOTICES: Abschnitt G für die Bestandteile der .deb.
- Handbuch (de/en): Autostart der Paket-Fassung („Paket-Installation“) beschrieben; Name der .deb ohne Architektur-Zusatz, passend zum Download auf der Website.
- Datumsfelder: Kalendersymbol rechts im Feld, ein Klick öffnet den Kalender; Doppelklick und Alt+Pfeil nach unten bleiben (rc2).
### Geändert
- Dateigrößen folgen dem eingestellten Zahlenformat (deutsch „1,4 MB“): Dokumentangaben, Import-Fenster, Sicherung, Meldung zu übergroßen Office-Dateien (rc3).
- Unter Linux: Systemprüfung, Einstellungen und Hinweise ohne Windows-Installer, -Downloads und -Begriffe. In der Paket-Fassung kein Nachinstallieren mit pip.
- Paket-Fassung: Der Autostart-Eintrag heißt „Paket-Installation“ statt „Python-Version“; der Text zum Update-Ordner nennt die Installation per .deb (rc2).
- Einstellungen → Import: „Bisherige Dokumente“ heißt „Bereits importierte Ordner“. Über dem Feld steht „Ein Eintrag hier importiert nichts.“; der neue Knopf „Ordner importieren …“ öffnet das Import-Fenster und nimmt einen gerade eingetragenen Ordner mit (nach rc4). Der Einstellungsschlüssel `quellabgleich_ordner` bleibt.
- Englische Oberfläche: Verweise auf diese Liste vereinheitlicht („Previous“/„Existing documents“ gab es dort nicht).
### Behoben
- Schmale Seitenleiste: Lange Überschriften (Korrespondenten) überdeckten den Stift und erzeugten einen waagrechten Rollbalken.
- Kasten „Fälligkeiten“: Bei schmaler Liste wurde der Text von den Knöpfen gequetscht; sie brechen jetzt um.
- Hinweistexte nannten „Hilfe → Beenden“; der Menüpunkt heißt „Babierlos beenden“ (de/en).
- Handbuch (de/en): veralteter Satz, die Website laufe ohne HTTPS, entfernt.
- Systemprüfung: „Freier Platz“ folgt dem eingestellten Zahlenformat; „app-fenster“ heißt „App-Fenster“ (rc2).
- Eingangsordner mit ausgeschaltetem „verschieben“: Liegende Dateien wurden etwa alle 10 s erneut als Auftrag eingereicht, ein endgültig gelöschtes Dokument kam so sofort zurück. Jetzt wird jede Datei einmal eingereicht, erneut nur nach einer Änderung, nach dem Speichern der Einstellungen und nach einem Neustart (rc4; Fehler schon in 1.11.3).
- `build_babierlos.bat`, `start_babierlos.bat` und `werkzeuge/doc_diagnose.bat` haben Windows-Zeilenenden (CRLF) wie `run_test.bat` (rc4).
- Handbuch (de/en): „Meldungen am Symbol: nur unter Windows“ war seit 1.4.0 falsch (rc4).
- Englisches Handbuch: Hinweis zum Update-Dialog der Paket-Fassung ergänzt (rc2).
### Bekannt
- Discover zeigt bei einer lokalen .deb Lizenz und Autor als unbekannt und kein Symbol.
- Der Fenstereintrag gilt für alle Chromium-App-Fenster auf 127.0.0.1 im Standardprofil.
- `test_komponenten_api` schlägt einzeln ausgeführt fehl (schon in 1.11.3), in der vollen Testreihe nicht.
### Tests
- Volle Testreihe unter Linux (rc2, 23.12.2026): 2103 Tests, 28 übersprungen, 1 Fehlschlag (`TestOffice021`, LibreOffice erzeugte die Testdatei nicht; allein ausgeführt bestehen alle 16 Tests der Klasse). Dazu `deb/tests/test_uebernahme.py` (18) und `deb/tests/test_paket.py` (3); `lintian` ohne Warnung.
- Volle Testreihe unter Linux (rc3, 23.12.2026, deutsche Systemsprache, außerhalb von `/tmp`): 2106 Tests, 23 übersprungen, keine Fehler. `deb/tests` erneut grün, `lintian` ohne Warnung.
- Bei nicht deutscher Systemsprache schlagen fünf Tests in `test_babierlos_linux` fehl (erwarten deutsche Texte), aus `/tmp` gestartet drei Autostart-Tests; einzeln ausgeführt scheitern vier Tests in `test_babierlos_linux` auch mit rc2.
- Volle Testreihe unter Linux (rc4, 25.12.2026, deutsche Systemsprache): 2113 Tests, keine Fehler, 47 übersprungen; die Oberflächentests in Chromium danach getrennt ausgeführt, alle bestanden. `deb/tests` (3 + 18) grün, `lintian` ohne Warnung. Überwachter Ordner ohne „verschieben“ zusätzlich im laufenden Programm: ein Auftrag in 28 s.
- Windows (rc4, 25.12.2026): 2113 Tests, keine Fehler, 133 übersprungen; CodePruefer ohne Funde; EXE gebaut, gestartet und Kalender geöffnet.
- Debian 13 mit KDE (rc4, 25.12.2026): Paket gestartet, Kalender öffnet sich am Feld.
- Endfassung (25.12.2026, Linux, deutsche Systemsprache): 2114 Tests, keine Fehler, 25 übersprungen. Abschnitt „Bereits importierte Ordner“ in Chromium geprüft (de/en, breit und schmal); der Knopf übernahm den eingetragenen Ordner, der Import lief, das Original blieb liegen.
- Neu nach rc4: ein Test, drei angepasst (vorher rot).
- Neu in rc4: sieben Tests (sechs zum Eingangsordner, einer zu den Zeilenenden der .bat; vorher rot, soweit sie den Fehler betreffen).
- Neu in rc3: drei Tests (Dateigrößen, Handbuch „Paket-Installation“).
- Neu in rc2: sechs Tests zu den Punkten der rc2 (vorher rot, jetzt grün); Kalendersymbol zusätzlich in Chromium ausprobiert.
### Nicht geprüft
- Abschnitt „Bereits importierte Ordner“ unter Windows.
- Update-Dialog der Paket-Fassung am Gerät (geht erst mit einer höheren veröffentlichten Version); Ubuntu, GNOME, X11; fremde Rechner.

## 1.11.3 (22.12.2026) – Fehlerkorrektur
### Behoben
- Fenster schließen und innerhalb von etwa 8 s neu öffnen (Symbol im Infobereich, zweiter Start, Meldung, Handbuch) beendete das Programm trotzdem; das neue Fenster zeigte „refused to connect“. Betraf auch 1.11.0. Fund im Debian-Test.
- Python-Warnung „invalid escape sequence“ in `babierlos_tray.py` (kam mit 1.11.2; Verhalten unverändert).
- 1.11.2 wurde nicht veröffentlicht; 1.11.3 enthält ihre Änderungen.

## 1.11.2 (22.12.2026) – Fehlerkorrekturen
### Behoben
- „Öffnen“ tat nichts, wenn ein fremdes Fenster der Klasse Chrome/Firefox mit dem Titelanfang „Babierlos“ offen war (Nutzer: Claude-App; ebenso Handbuch, Browser-Tabs). Gezählt wird nur noch der genaue Titel, gegebenenfalls mit Browsername (Windows und KDE). Steckte seit 0.9.18 im Programm.
- Menü „Original“: links abgeschnitten, wenn sich die Breite bei offenem Menü änderte; es wird jetzt neu eingepasst.
### Bekannt
- Bei Browserwahl „Standard“ wird ein Edge-Tab mit selbst benanntem Profil nicht wiedererkannt; dann öffnet sich ein weiterer Tab.
- 1.11.1 wurde nicht veröffentlicht; 1.11.2 enthält ihre Änderungen.

## 1.11.1 (22.12.2026) – Kleine Korrekturen
### Behoben
- Im Suchfeld standen zwei Löschkreuze; das eingebaute des Browsers ist jetzt ausgeblendet.
- Das Menü „Original“ war rechts abgeschnitten; es richtet sich jetzt am Dokumentbereich aus.
- Handbuch.html: Der Satz, Handbuch und README gebe es nur auf Deutsch, war falsch.
### Geändert
- Handbuch (de/en): neue Anleitung „Einzelne Seite löschen (entfernen)“; Tooltip „Seiten bearbeiten“ sagt „löschen“.
- Handbuch (de/en): berichtigt – die Office-Umwandlung ist auch unter Windows automatisch getestet; Testumfang „über 2000“.

## 1.11.0 (21.12.2026) – Vom Handy übergeben (erster Versuch)
Nachtrag 22.12.2026 (nur Text): Handbuch (de/en) berichtigt – die Office-Umwandlung ist auch unter Windows automatisch getestet (Lauf 21.12.2026); Testumfang „über 2000“ statt „über 700“.
Anlass: Wunsch vom 21.12.2026 nach einem sehr einfachen Weg, Dokumente vom Handy zu übergeben; nur Dokumente, nur Heimnetz, verschlüsselt (https).
### Neu
- Handy-Übergabe (optional, Standard aus): Knopf **Vom Handy** in der Kopfleiste (`web/handy.js`, erst bei Bedarf geladen), Einstellungsabschnitt „Handy-Übergabe (optional)“ im Reiter Import (`handy_aktiv`, `handy_minuten` 5/10/15, Standard 10; gehören zum Rechner, nicht im Einstellungsaustausch). Dialog mit QR-Code (eigener kleiner Encoder), Adresse als Text, Restzeit, Zähler, Anleitung zur Warnseite (Android/Chrome, iPhone/Safari), Hilfe bei Problemen, Fingerabdruck unter „Für Fortgeschrittene“, Auswahl bei mehreren Heimnetz-Adressen.
- Module: `babierlos_handy.py` (Sitzung: geheimer Code, Typprüfung nach Inhalt, Grenzen 30 Dateien/25 MB/150 MB/50 Mio. Bildpunkte, Fotos → **ein** PDF, PDFs und E-Mail-Dateien je eigene Datei), `babierlos_handyserver.py` (eigener HTTPS-Zuhörer, nur private Gegenstellen, nur während der Übergabe, Zeitgrenzen, Sperre nach 5 Fehlversuchen), `babierlos_zert.py` (Zertifikat je Übergabe, EC P-256, nur private Adressen, danach gelöscht), `babierlos_qr.py` (QR-Code, Byte-Modus, Fehlerkorrektur M, Version 1–10), `web/handy_seite.html` (Seite fürs Handy, Texte Deutsch/Englisch nach Handy-Sprache).
- Programmanbindung: Schnittstellen `/api/handy/vorab|start|status|stop`; Ablage im Unterordner `handy` des Eingangsordners; Dateien dort bekommen die Herkunft „Foto“ (bisher „Scanner“); Beenden des Programms und Ausschalten der Funktion, des Eingangsordners oder Ändern seines Pfads beenden eine laufende Übergabe. Ist der Eingangsordner nicht überwacht, startet die Übergabe nicht und sagt warum.
- Auch **E-Mail-Dateien (`.eml`)** nimmt die Handy-Seite an (Wunsch des Nutzers, 21.12.2026): Typ am Inhalt (`erkenne_typ` → `'eml'`: reiner Text ohne NUL-Bytes, Kopfzeilenblock mit mindestens zwei Kopfzeilen und einer üblichen wie From/To/Subject/Date/Message-ID), je Mail eine eigene Datei `Handy_<Kennung>_eml<n>.eml` im Unterordner `handy` (nicht mit den Fotos zusammengefasst); der Import macht daraus ein Mail-Dokument mit Herkunft „E-Mail“ (nicht „Foto“). Dateiauswahl der Seite erlaubt `.eml`, Vorschau „E-Mail“, Fehlertext `handyseite.f_typ` nennt `.eml`. Babierlos holt weiter keine Mails aus einem Postfach.
- Neue Abhängigkeit **`cryptography`** (`requirements.txt` ab 46.0.0, `THIRD-PARTY-NOTICES.txt`, EXE-Bau: `.spec`/Bau-Skript; nicht in `PAKET_MINDEST`, weil nur diese Funktion sie braucht). Ohne das Paket läuft alles außer der Handy-Übergabe, die einen verständlichen Hinweis zeigt.
- Handbuch (de/en): neuer Abschnitt „Vom Handy übergeben“, Einstellungen, Fehlersuche, Sicherheit (der Server lauscht sonst nur auf 127.0.0.1), Grenzen, Ausblick; README (de/en).
### Behoben (vor der Auslieferung gefunden)
- **Linux, Update von einer älteren Fassung: `cryptography` wurde nicht geladen** (Befund auf Debian, 21.12.2026: Meldung „Für die Handy-Übergabe fehlt das Python-Paket cryptography“). `install.sh` lud Pakete nur, wenn die vorhandene Umgebung die Mindestpakete nicht erfüllte; `cryptography` gehört bewusst nicht dazu. Jetzt lädt der Installer bei vorhandener Umgebung fehlende Pakete aus `requirements.txt` nach (ohne vorhandene anzuheben, ohne Abbruch, wenn offline). Test `TestInstallerLaedtNeuePakete1110`.
- **Dateien gingen nach „Fertig“ verloren** (Fund im Protokoll des Nutzers, Windows, 21.12.2026: 2 Dateien angenommen, 0 im Eingangsordner, `FileNotFoundError`; am PC stand „Abgeschlossen. Es wurde nichts übergeben.“): Nach „Fertig“ beendete die Wache des Dienstes die Sitzung und löschte den Zwischenordner, während die Fotos noch zur PDF wurden. Jetzt wartet die Wache, bis das Ablegen fertig ist, und `Sitzung.beenden()` wartet auf ein laufendes `fertig()`. Tests mit absichtlich langsamem Zusammenfassen (Sitzung und Dienst); ohne die Korrektur rot.
- Windows-Testlauf 21.12.2026 (2070 Tests): (1) Sprach-Ratsche zählte die neuen Protokolltexte des Handy-Servers als Oberflächentexte, weil die Methode `_melde` hieß; heißt jetzt `_log` (wird als Protokoll erkannt). (2) `test_alles_andere_ist_404_auch_mit_marke` endete unter Windows mit einem Verbindungsfehler; vermutete Ursache: Antwort 404/501 ohne den mitgeschickten Inhalt zu lesen, Windows bricht dann hart ab (RST). Der Zuhörer liest kleine Inhalte jetzt vorher (`_inhalt_verwerfen`) und beantwortet PUT/DELETE/PATCH selbst mit 501. Unter Linux nicht nachstellbar.
- `HandyDienst.beenden()` wartete nicht auf eine gerade laufende Abschaltung (Zeit um, „Fertig“); ein sofortiger Neustart bekam den sterbenden Dienst zurück. Jetzt wartet `beenden()`, bis der Port zu ist. Test und Gegenprobe (Ausbau des Wartens) vorhanden.
- Fenster „Vom Handy übergeben“: Am Ende einer Übergabe stand neben „Schließen“ das Wort „null“ (und bei einer einzigen Netzadresse mitten im Fenster), weil `replaceChildren(null)` „null“ als Text einfügt. Gefunden beim EXE-Test (Bildschirmfoto des Nutzers). Jetzt nur noch über die Hilfsfunktion `ersetze` in `web/handy.js`, die leere Stellen aussortiert; Test `test_leere_stellen_werden_nicht_als_null_angezeigt`.
### Geändert
- Handy-Fenster: Der Hinweis auf die Warnseite des Handys („Gleich warnt das Handy …, auf Erweitert und dann Weiter tippen“, iPhone-Bezeichnungen in Klammern) steht jetzt als Kasten direkt unter QR-Code und Adressauswahl (`handy.vorwarnung`), nicht erst im Kasten weiter unten (Wunsch des Nutzers, 21.12.2026: Laien brechen an der Warnseite ab).
- Gültigkeit der Übergabe: Standard 15 statt 10 Minuten, wählbar 5/10/15/30 (`handy_minuten`); `Sitzung.belebe()` startet die Restzeit neu, wenn die Seite mit gültigem Code geöffnet wird und bei jeder angenommenen Datei (Anlass: Nutzer, 21.12.2026: beim ersten Mal lief die Zeit ab, bevor er senden konnte). Eine schon beendete oder abgelaufene Sitzung wird nicht wiederbelebt.
- Start der Übergabe dauerte unter Windows mit VPN rund 5 s: `HTTPServer.server_bind` fragt per `socket.getfqdn()` den Netznamen der eigenen Adresse ab (Protokoll des Nutzers: „Zuhörer 4.98 s“). `_Server.server_bind` lässt das weg (Test: `getfqdn` wird nicht aufgerufen; Gegenprobe rot).
- Protokoll der Übergabe: Seite geöffnet, Datei angenommen/abgelehnt (Grund, Größe), „Fertig“ vom Handy, Ende mit Grund und Zählern, Fehler mit Ablauf (Anlass: am PC stand „Abgeschlossen. Es wurde nichts übergeben.“, das Protokoll zeigte nichts dazu). Scheitert das Zusammenfassen der Fotos zu einer PDF, werden die Fotos einzeln im Eingangsordner abgelegt statt verworfen.
- Handy-Fenster öffnet sofort mit drehendem Symbol und „Verbindung wird vorbereitet …“ (auch beim Adresswechsel); vorher erschien es erst nach Vorprüfung und Start (Nutzer, 21.12.2026: etwa 4 s unter Windows mit VPN, ohne Rückmeldung). Wird das Fenster währenddessen geschlossen, startet nichts bzw. der Start wird sofort beendet. Die Netzadressen werden 30 s gemerkt (`lan_adressen_gemerkt`), Vorprüfung und Start suchen sie nicht mehr doppelt. Das Protokoll nennt beim Start die Dauer von Adresssuche, Zertifikat, Zuhörer und QR-Code. Ursache der 4 s unter Windows ist nicht gemessen (Vermutung: Namensauflösung des Rechnernamens).
- Handy-Fenster: Kasten „Das Handy kann übergeben: …“ mit Dateiarten und Grenzen, mit Hinweis „Mail drucken → Als PDF speichern“ für Mail-Apps ohne .eml (Wunsch des Nutzers; Thunderbird für Android kann keine .eml speichern, Druck als PDF vom Nutzer erprobt). Handbuch (de/en) entsprechend.
- Adressauswahl (`babierlos_handyserver.lan_adressen`, `_rang`): zuerst `192.168.…` (ohne das VirtualBox-Host-only-Netz `192.168.56.…`), dann `10.…`, dann `172.…`, zuletzt `192.168.56.…`; innerhalb eines Rangs bleibt die Adresse der Standardroute vorn. Anlass: Bei VPN war die Adresse des Tunnels (`10.2.0.2`) vorausgewählt, die das Handy nicht erreicht. Nur eine Vorauswahl, jede Adresse bleibt wählbar; bei 10.…-Heimnetzen steht die richtige Adresse nicht zuerst (ungeprüft mit VirtualBox/WSL/Hyper-V).
- Handy-Fenster, Handbuch (de/en): Schritt 2 sagt „Erscheint ein Link, antippen“, neuer Schritt für den Ausweg (Adresse eintippen oder Link kopieren), Hinweis zur Adressauswahl bei VPN (Anlass: Nutzer, 21.12.2026, Android: der QR-Leser öffnete den Link nicht von selbst; das VPN bot zuerst die VPN-Adresse an). Neu: `handy.schritt_ausweg`; geändert: `handy.schritt2`, `handy.adresse_waehlen`.
- Versionsnummer 1.11.0 in Code, Skripten, Handbuch (de/en), README, `version_info.txt`; `.spec` heißt `babierlos_v1_11_0.spec`.
### Tests
- Neu: `test_babierlos_handy.py` (45), `test_babierlos_qr.py` (13; 4 brauchen die Vergleichsbibliotheken und werden sonst übersprungen), `test_babierlos_zert.py` (18), `test_babierlos_handyserver.py` (44), `test_babierlos_handyapp.py` (39), in `run_test.bat` aufgenommen. Zusätzlich lief die Handy-Seite in der Entwicklungsumgebung mit jsdom gegen den echten HTTPS-Zuhörer (Deutsch und Englisch; Werkzeug `Werkzeuge\Claude-Pruefskripte\Handy_E2E_1.11.0`, nicht im Paket).
### Nicht geprüft
- Eine `.eml` vom echten Handy (Mail-App speichern/teilen, Dateiauswahl des Handys; Mail-Apps liefern teils andere Formate wie `.msg` oder Webseiten, die abgelehnt werden) ist nicht geprüft; nur Test mit synthetischen Dateien und jsdom (de/en).
- Mit iPhone (Safari) und weiteren Android-Geräten (geprüft vom Nutzer am 21.12.2026 mit der Windows-EXE und einem Android-Handy mit Chrome, VPN an: Foto und PDF übergeben und importiert), unter anderen Linux-Systemen als Debian 13/KDE (dort vom Nutzer am 21.12.2026 geprüft: Update mit install.sh, Foto und PDF übergeben und importiert), mit Python ab 3.11 und mit `cryptography` unterhalb 50.0.2 (Mindeststand 46.0.0 ist nicht gegen bekannte Lücken geprüft; Windows lief mit 51.0.1, die VM mit 50.0.2). Die Auswahl der Netzadresse bei aktivem VPN ist ungeprüft (Standardroute wird zuerst angeboten).

## 1.10.0 (21.12.2026) – Ein Knopf „Original“ mit Menü
Anlass: Nutzer, 20.12.2026 (Bildschirmfoto): Im Dokument standen je Original drei Knöpfe („Original öffnen“, „Original im Ordner“, „Original speichern“), bei zwei Originalen sechs. Der Nutzer wählte Variante A: ein Knopf mit Menü.
### Geändert
- Dokument-Ansicht: ein Knopf „Original“ mit Menü (`originalMenue` in `web/app.js`, ersetzt `m.originale.flatMap(…)` in der Aktionsleiste). Das Menü hat je Original drei Einträge (öffnen, im Ordner, speichern); bei mehreren Originalen davor eine Kopfzeile „n · Dateiname“. Auch bei genau einem Original ein Menü. Es öffnet linksbündig (`.menu.links`) und schließt beim Klick daneben oder wenn ein anderes Menü aufgeht (`menuEl`). Die Aufrufe an den Server sind unverändert (`openExtern('original', i)`, `originalZeigen(i)`, `/doc/<id>/original/<i>`).
- Sprachdateien (de/en): neu `det.orig_knopf`, `det.orig_knopf_titel`, `det.orig_kopf`; entfernt `det.orig_oeffnen_n`, `det.orig_ordner_n`, `det.orig_speichern_n` (nur an dieser Stelle benutzt). Die Beschriftungen der Einträge bleiben `det.89`, `det.92`, `det.96`.
- Handbuch (de/en), README (de/en): Beschreibung des Menüs; Versionsliste.
- Versionsnummer 1.10.0 in Code, Skripten, Handbuch (de/en), README, `version_info.txt`; `.spec` heißt `babierlos_v1_10_0.spec`.
### Tests
- Neu: `TestOriginalMenue1100` (7 Tests: keine Einzelknöpfe mehr, drei Aktionen je Original, Kopfzeile nur bei mehreren, Menü schließt andere Menüs, linksbündig, Schlüssel in beiden Sprachen, Beschriftung aus den neuen Schlüsseln). Zuerst rot, dann grün.
### Nicht geprüft
- Die Darstellung des Menüs im Browser (in der Prüfumgebung gibt es keinen Browser); die Tests prüfen den Quelltext der Oberfläche. Der Nutzer prüft sie in der EXE.

## 1.9.1 (20.12.2026) – Rückfrage vor neuem Dokumentenordner, Linux: Umstieg und Installer
Anlass: Nutzer, Debian 13/KDE, 20.12.2026: Nach dem Umstieg auf 1.9.0 blieben der alte Menüeintrag `babierlos-bl.desktop` und der Ordner `~/.local/share/Babierlos-BL` bestehen; der alte Menüeintrag startet weiter die alte Version. Der Umstiegstext von 1.9.0 nannte das nur für den Autostart.
### Neu
- README (de/en) und `LIES-MICH-LINUX.txt`: Hinweise zum Umstieg unter Linux: alter Menüeintrag und alter Programmordner bleiben bestehen; vor dem Entfernen sichern (Dokumentenordner, Programmpfade, Scanner notieren, Einstellungen exportieren, Dokumentenordner optional vorübergehend kopieren); entfernen mit `./install.sh --deinstallieren` aus dem Ordner der alten Fassung (entfernt Programm, Umgebung, Menüeintrag und Autostart-Eintrag der alten Fassung; die Frage nach den alten Einstellungen mit „Nein“ beantworten, bis die Sicherung steht).
- `install.sh`: Bei Strg+C, Schließen des Fensters oder Beenden (Signale INT, TERM, HUP) ruft `bei_abbruch` auf: Protokolleintrag „Abbruch durch den Nutzer“ mit Stand (vor der Zustimmung, Systempakete, Programm kopieren, Python-Umgebung, Menüeintrag, Deinstallation), Meldung auf dem Terminal, Rückgabewert 130. Vor der Zustimmung heißt die Meldung: nichts installiert oder entfernt; danach: Schritt genannt, Erledigtes bleibt bestehen. Neu im Protokoll: die gewählten Zusatzprogramme. Anlass: Erster Lauf des Nutzers brach an der Auswahl ab, Ursache blieb unbelegt.
- Rückfrage vor einem neuen Dokumentenordner: Gibt es den eingetragenen Pfad nicht, wirft `App._neuer_ordner_pruefen` (in `archiv_einrichten` und `update_settings`) `OrdnerNeuAnlegen`; die Schnittstelle antwortet 400 mit `neu: true`, die Oberfläche (`neuBestaetigen` in `web/app.js`) fragt „Neuen Dokumentenordner anlegen?“ und sendet erneut mit `neu_bestaetigt` (`/api/setup`) bzw. `archiv_neu_ok` (`/api/settings`). Ohne Frage: vorhandener Ordner (auch leer), unveränderter Vorschlag des Willkommensfensters, Befehlszeile `--archiv`, Wechsel über „Zurückgespielte Kopie verwenden“ (Ordner existiert). Texte `ordner.neu_titel`, `ordner.neu_text`, `ordner.neu_ok` in `sprachen/de.json` und `en.json`. Anlass: Der Nutzer legte durch einen falschen Pfad versehentlich einen leeren Ordner an (20.12.2026).
### Behoben (vor der Auslieferung gefunden)
- Rückfrage „Neuen Dokumentenordner anlegen?“: Nach „Abbrechen“ erschien dieselbe Frage zusätzlich als rote Fehlermeldung (Einstellungen) bzw. als Fehlerzeile (Willkommensfenster). Fund des Autors beim ersten Blick auf die EXE, 20.12.2026. Jetzt kehrt „Abbrechen“ still zurück; in den Einstellungen zeigt das Feld wieder den eingestellten Ordner. Hilfsfunktion `neuAbgelehnt`; Test `test_abbrechen_ist_keine_fehlermeldung` (rot ohne, grün mit der Änderung; prüft den Quelltext von `web/app.js`).
### Geändert
- Versionsnummer 1.9.1 in Code, Skripten, Handbuch (de/en), README, `version_info.txt`; `.spec` heißt `babierlos_v1_9_1.spec`.
### Tests
- `TestVersion190` heißt `TestVersion191` und prüft die neue Fassung; neu `test_umstieg_linux_alte_eintraege_191` und `test_installer_abbruch_in_den_texten_191`, `test_neuer_ordner_rueckfrage_in_den_texten_191` und `TestNeuerOrdnerRueckfrage191` (9 Tests); angepasst, weil sie neue Ordner anlegen: `TestOrdnerKonflikt0141.test_einrichten_im_eingang_abgelehnt` und zwei Tests in `test_babierlos_sprache.py` (Kennzeichen `neu_bestaetigt` bzw. `archiv_neu_ok`), außerdem die Erwartung zum englischen Handbuch (Datum 20 December 2026); in `test_babierlos_linux.py` neu `TestInstallerAbbruch191` (4 Tests: Strg+C und Fenster schließen an der Auswahl, nichts installiert, Stand-Text). Alle erst rot, dann grün.
### Nicht geprüft / bekannte Lücken
- `./install.sh --deinstallieren` der alten Fassung 1.8.1 wurde nicht ausgeführt; die Aussage, was es entfernt, stammt aus dem Lesen des Skripts im Archiv.
- Der Satz, der alte Menüeintrag starte die alte Version, beruht auf der Beobachtung des Autors vom 20.12.2026 und wurde nicht eigens nachgestellt.
- Die Rückfrage selbst (Fenster, Text, Knöpfe) hat der Autor in der EXE gesehen; die Korrektur „Abbrechen ohne Fehlermeldung“ ist nur am Quelltext getestet und in der Oberfläche noch nicht gesehen.
- Abbruch nach der Zustimmung (während Systempakete, Kopieren, Umgebung) wurde nicht nachgestellt, nur der Text je Schritt geprüft; ob ein erneuter Start danach sauber fortsetzt, ist nicht belegt. Abbruch über ein Fenster (kdialog/zenity „Abbrechen“) bleibt wie bisher: Bei der Auswahl der Zusatzprogramme zählt es als „nichts gewählt“.
- Windows-Lauf, EXE-Bau und CodePruefer-BL für 1.9.1 stehen noch aus.

## 1.9.0 (19.12.2026) – Name „Babierlos“, klarere Hinweise im Handbuch
Anlass: Entscheidung des Nutzers vom 19.12.2026: „-BL“ entfällt bei diesem Programm (andere Programme behalten es). Der Umfang der nie ausgelieferten Fassung 1.8.2 (`Werkzeuge/Plan_1.8.2/PLAN_1.8.2.md`) ist in 1.9.0 enthalten; 1.8.1 bleibt unverändert. Das Datum ist das des Entwurfs und beim Ausliefern zu prüfen.
### Neu
- README: Abschnitt „Wie das Programm geprüft wird“ (automatische Tests, übersprungene Tests, CodePruefer-BL-Prüfung, von Hand Geprüftes, nicht Geprüftes); Satz zur KI-Unterstützung beim Quelltext.
- Handbuch (de/en): Kasten „Drei Orte“ (Programm, Dokumentenordner, Einstellungen und Suchindex); Kasten „Welcher Weg passt zu meinem Scanner?“ (AirScan/eSCL oder „Scan to Folder“ über den Eingangsordner, auch der Fall, dass ein Scanner-Programm den Zielordner selbst festlegt; der Ordnerweg ist mit einem echten Scanner nicht geprüft); Kasten „Was ist eine E-Rechnung, und kann Babierlos damit umgehen?“ (reine XML-Datei oder PDF mit XML; keine Gültigkeitsprüfung, keine Rechts- oder Steuerberatung).
- `THIRD-PARTY-NOTICES.txt`: Pillow „MIT-CMU“, pypdfium2 mit den Lizenzen seiner Abhängigkeiten, libheif/libde265 „LGPL-3.0“ mit Fassungen und Quell-Adressen (Stand 19.12.2026, nicht mit der gebauten EXE abgeglichen).
### Geändert
- Programmname **Babierlos** statt Babierlos-BL (Fenster, Meldungen, Dateinamen, Ordner, Texte in den Archivordnern, Handbuch, README). `babierlos_bl.py` heißt `babierlos.py`.
- Der Ordner für Einstellungen und Suchindex heißt `Babierlos` (Windows `%LOCALAPPDATA%\Babierlos`, Linux `~/.local/share/Babierlos`). Der Autostart-Eintrag heißt `Babierlos`. Einstellungen werden **nicht** übernommen (Entscheidung des Nutzers).
- Unverändert bleiben die Kennung des Austauschformats für Einstellungen (`Babierlos-BL-Einstellungen`, damit Exportdateien alter Fassungen importierbar bleiben) und der Dateiname der Versionsdatei auf der Webseite (`babierlos_bl_version.json`, bis zur Übergabe der Webseite).
- Versionsdatei der Webseite: Das Feld `"programm"` lautet jetzt `"Babierlos"`. Eine alte Datei mit „Babierlos-BL“ weist diese Fassung ab (`babierlos_update.py`, Prüfung auf `K.APP_NAME`). Die neue Datei erzeugt die Fassung 1.9.0 selbst (`--versionsdatei`) und muss bei der Webseiten-Übergabe hochgeladen werden.
- „Belege prüfen“ (`bel.fertig`, de/en): Die Schlusszeile sagt, was geprüft wurde („Bei m stimmt die PDF mit der gespeicherten Prüfsumme überein“) statt „in Ordnung“.
- Handbuch: veraltete Namen und das Beispiel der Versionsdatei (`"programm": "Babierlos"`) berichtigt; `README.en.md`: Schnellstart, Linux und Lizenz mit den neuen Dateinamen.
### Umstieg von einer früheren Fassung (nur für Nutzer von Babierlos-BL 1.8.1 und älter, wegen der Namensänderung)
- Beim ersten Start wählen Sie Ihren bisherigen Dokumentenordner aus; er wird nicht verändert. Der Suchindex wird neu aufgebaut.
- Einstellungen behalten: in der alten Fassung exportieren (*Einstellungen → Einstellungen übertragen*), in der neuen importieren. Der Import überspringt gerätebezogene Werte: Dokumentenordner, Pfade zu Tesseract, LibreOffice, Ghostscript und Browser, Scanner. Pfade mit „Babierlos-BL“ im Namen werden unverändert übernommen.
- Autostart prüfen: Ein Eintrag „Babierlos-BL“ der alten Fassung bleibt gegebenenfalls bestehen und kann von Hand entfernt werden (nicht getestet).
- Ein Übernahme-Skript gibt es bewusst nicht (Entscheidung des Nutzers 20.12.2026).
### Tests
- Neu in `TestVersion190`: Kästen „Drei Orte“, „Welcher Weg passt zu meinem Scanner?“ (mit dem Fall des festen Zielordners) und „Was ist eine E-Rechnung …“ in Handbuch de/en; Prüfsummenzeile von „Belege prüfen“; README-Abschnitt „Wie das Programm geprüft wird“; KI-Hinweis; keine Platzhalter und Umstiegshinweis.
- `test_babierlos_sprache.py` (Sprach-Ratsche) und die TLS-Tests (`TestSslKontext096`) erfassen jetzt auch `babierlos.py`; der Modulname passte nicht mehr auf `babierlos_*` und diese Prüfungen hätten die Hauptdatei sonst stillschweigend übersprungen.
- Testerwartungen auf die unveränderten Kennungen zurückgesetzt (`babierlos_bl` als Schlüssel der Versionsdatei, `Babierlos-BL 1.0.0` als alte Beispieldatei).
- Gesamtlauf Linux-VM (Python 3.10, 20.12.2026): 1885 Tests, 33 übersprungen, 10 nicht bestanden. Davon 9 nur in der Prüfumgebung (dieselben wie in der Fassung 1.8.2): `TestServer.test_komponenten_api` (kein Tesseract), `TestAutostartVorlaeufig0145` (3, Windows-Pfade), `TestProgrammstartKlartext053.test_info_enthaelt_beide` (Windows-Pfad), `TestSchreibweise042` (3) und `TestReparatur042.test_fehler_bis_0241_wird_beim_start_repariert` (Groß-/Kleinschreibung der Dateinamen). Der zehnte (`TestPruefbericht0146.test_harmlose_funde_sind_abgehakt`, CodePruefer-Liste) bestand nach dem Umschlüsseln der Liste am selben Tag; dieser Einzeltest wurde danach allein wiederholt, nicht der Gesamtlauf (siehe unten). Windows-Lauf (`run_test.bat`, 20.12.2026 14:19, 669 s): 1885 Tests, OK, 115 übersprungen, 0 Fehler (auch die 9 Umgebungsfälle bestehen unter Windows).
### Nicht geprüft / bekannte Lücken
- EXE-Bau, Start der EXE und Smart App Control: nicht ausgeführt. Autostart-Eintrag unter Windows (Registry) und Linux: nicht getestet.
- `codepruefer_geprueft.json`: Die Einträge hängen an Dateinamen und Zeilentexten. Nach der Umbenennung wurden sie am 20.12.2026 mit einem Hilfsskript umgeschlüsselt: 1931 Einträge, Begründungen unverändert (1481 nur wegen des Namens umgeschlüsselt, 450 unverändert, 384 entfallen, weil die Zeile schon in 1.8.1 nicht mehr vorhanden war; 0 ungeklärt). `TestPruefbericht0146` besteht wieder. Noch nicht geschehen: ein neuer Prüflauf von CodePruefer-BL über 1.9.0; neue Funde in den in 1.9.0 geänderten Zeilen (z. B. neue Tests) sind deshalb nicht bewertet.
- Linux-Checkliste C1–C6 gilt nur für die dort geprüfte Fassung und ist für 1.9.0 neu durchzugehen.
- Die Darstellung der neuen Handbuch-Kästen und der „Belege prüfen“-Zeile in der Oberfläche wurde nicht angesehen.
- Der Weg „Scan to Folder → Eingangsordner“ ist mit einem echten Scanner nicht geprüft.

## 1.8.1 (19.12.2026) – Lizenz GPL-3.0-or-later und Vorbereitung für GitHub
Anlass: Entscheidung des Nutzers vom 18.12.2026 (Lizenz GPL-3.0-or-later; Symbol wird unter der GPL mitgeliefert). Grundlage: `Werkzeuge/Lizenz-GPL-Vorbereitung/AENDERUNGSPLAN_GPL-3.0.md` (Punkte 1 bis 10) und `KRITERIEN_GitHub-Reife.md` (B3, B4, D5). Am Verhalten des Programms ändert sich nichts außer der neuen Zeile „Lizenz“ im Dialog „Über Babierlos-BL“. Die Fassungen 0.7.2 bis 0.9.3 wurden unter der MIT-Lizenz weitergegeben; daran ändert sich nichts. Seit 0.9.4 (29.10.2026) trug das Programm keine eigene Lizenzangabe.
### Neu
- `LICENSE`: GNU General Public License, Version 3, unveränderter Text der FSF (Kopie aus Debian, `/usr/share/common-licenses/GPL-3`; gegen die SPDX-Fassung abgeglichen, es weichen nur „http“ statt „https“ und „(C)“ statt „©“ ab). Liegt im Programmordner und in der EXE (`.spec`, Pflichtliste im Bau-Skript).
- Kopfzeile `SPDX-License-Identifier: GPL-3.0-or-later` in 17 Programmdateien; Autor-/Copyright-Kopf in den fünf Dateien, die ihn nicht hatten (`babierlos_plattform.py`, `babierlos_sprache.py`, `start_babierlos_bl.pyw`, `werkzeuge/icon_band.py`, `werkzeuge/icon_erzeugen.py`).
- `babierlos_kern.LICENSE_NAME` und `LICENSE_URL`; Schnittstelle (`state`) liefert `lizenz` und `lizenz_url`; Dialog „Über Babierlos-BL“ zeigt „Lizenz“ mit dem Link „Lizenztext lesen“ (Texte `in.12`, `in.13`, deutsch und englisch).
- `.gitignore` für ein späteres Repository (Arbeitsdateien, `__pycache__/`, `EXE/`, `build/`, `dist/`).
### Geändert
- `THIRD-PARTY-NOTICES.txt`: Abschnitt „Babierlos-BL selbst“; das Symbol (Abschnitt F) steht unter GPL-3.0-or-later. Die Angaben zu den Fremdlizenzen sind unverändert (Stand 18.11.2026, Abgleich mit den Lizenzdateien der Pakete bleibt offen).
- `README.md`, `README.en.md`, `Handbuch.html`, `Handbuch.en.html`, `LIES-MICH-ZUERST.txt`, `LIES-MICH-LINUX.txt`, `version_info.txt` (`LegalCopyright`): Lizenz genannt.
- Berichtigt: Der Satz „Eine Signatur würde laufende Kosten verursachen“ (`LIES-MICH-ZUERST.txt`, Handbuch deutsch und englisch) war so nicht richtig. Neu: Eine Signatur gibt es nur von einer anerkannten Stelle nach einer Prüfung und zu bestimmten Bedingungen; diese EXE ist nicht signiert (Smart App Control kann sie sperren, Hinweise stehen unverändert in `LIES-MICH-ZUERST.txt` und im Handbuch).
- `codepruefer_geprueft.json`: Eintrag für den mypy-Fund `TestBelegeApi180 has no attribute "app"` (Falschmeldung: `cls.app` entsteht in `setUpClass`).
### Tests
- `TestKeineEigeneLizenz094` ersetzt durch `TestLizenzGpl181`; `TestVersion180` heißt `TestVersion181`.
- `test_signatursatz_im_konjunktiv` prüft den neuen Satz zur Signatur; `TestEnglischesHandbuchVollstaendig174` erwartet den Eintrag 1.8.1 (19 December 2026).
- Gesamtlauf Linux (Python 3.13, 1877 Tests, 22 übersprungen): 9 Fehlschläge, davon 1 Test selbst (behoben) und 8 nur in der Prüfumgebung (Sprache/Temp-Ordner); dieselben Tests laufen in der Linux-VM (Python 3.10) grün. Windows-Lauf steht aus.
### Nicht geprüft / bekannte Lücken
- Windows-Lauf (`run_test.bat`), EXE-Bau und Fehlstart-Pfad konnte Claude nicht ausführen; Smart App Control blockiert die unsignierte EXE weiterhin.
- Der Dialog „Über“ nennt noch keinen Quellcode-Link, weil es kein Repository gibt.
- Offen: rechtliche Prüfung der Lizenzwahl, Urheberrechtsfrage der KI-Anteile, Abgleich von `THIRD-PARTY-NOTICES.txt` mit den installierten Paketen.

## 1.8.0 (17.12.2026) – Prüfsumme der PDF und „Belege prüfen“ (nur lesend)
Anlass: Der Nutzer will kein GoBD-Zertifikat (Kosten), aber Funktionen, die ein GoBD-gerechtes Arbeiten unterstützen. Stufe 1 von 3: Plan `Planung_GoBD/Plan_1.8.0_Pruefsummen.md`. Kein Schutz vor Änderungen, keine Zusicherung nach GoBD.
### Neu
- Die PDF eines Dokuments bekommt beim Ablegen (Import, Zusammenfügen, Teilen) eine Prüfsumme: Felder `pdf_sha256` (64 Hexzeichen) und `pdf_sha256_stand` (`import`, `geaendert`, `nachtrag`) in der Metadaten-Datei. Neu berechnet nach Seiten bearbeiten, „Texterkennung neu“, PDF/A, Frühere Stände zurückholen und Rückgängig.
- „Belege prüfen“ im Dialog „Dokumentenordner prüfen und reparieren“: vergleicht jede PDF und jedes Original mit der gespeicherten Prüfsumme, verändert nichts, läuft im Hintergrund und ist abbrechbar. Befunde: Prüfsumme weicht ab, PDF fehlt, PDF nicht lesbar, Original weicht ab, Original fehlt, Angaben-Datei nicht lesbar, ohne Prüfsumme.
- Knopf „Fehlende Prüfsummen nachtragen und prüfen“: nur auf Knopfdruck; schreibt die Prüfsumme der jetzigen PDF (Stand `nachtrag`), ohne „zuletzt geändert“ zu verändern.
- Schnittstelle: `GET /api/archiv/belege-pruefen`, `POST /api/archiv/belege-pruefen/start` (`nachtragen`), `POST /api/archiv/belege-pruefen/abbrechen`.
- Handbuch (deutsch und englisch): neuer Abschnitt „Belege prüfen“, Grenzen, Format der JSON-Datei, Ausblick.
### Geändert
- `_fingerabdruck` (Rückgängig-Konfliktprüfung) ignoriert die beiden neuen Felder, damit ein Nachtrag „Rückgängig“ nicht blockiert.
- Format-Version bleibt 1 (zusätzliches Feld); eine ältere Programmversion ignoriert es und passt es bei einer PDF-Änderung nicht an – dann meldet „Belege prüfen“ „weicht ab“.
### Tests
- `TestBelegePruefsumme180` (13 Tests, u. a. Wächtertest über alle PDF-Schreibstellen) `TestBelegeApi180` (2 Tests) und `TestBelegeDialogChromium180` (1 Test im echten Chromium: Dialog, Prüfen, Nachtragen). Jede der fünf Schreibstellen wurde einzeln abgeschaltet; je Fall schlug mindestens ein Test fehl.
### Nicht geprüft / bekannte Lücken
- Windows-Lauf (`run_test.bat`), EXE-Bau und Fehlstart-Pfad konnte Claude nicht ausführen. Die PDF/A-Schreibstelle ist nur durch den Wächtertest abgedeckt (Ghostscript fehlt in der Prüfumgebung).
- Die englischen Texte hat kein Muttersprachler gelesen. „Frühere Stände“ und „Rückgängig“ wurden nur mit kleinen Test-PDFs geprüft.

## 1.7.4 (16.12.2026) – nur Texte: vollständiges englisches Handbuch im ZIP
Anlass: Der Nutzer hat das englische Handbuch (44 Abschnitte, Stand 1.7.2) über das Homepage-Paket `2026-12-16_babierlos_handbuch_en` online gestellt; das ZIP 1.7.3 enthielt noch die englische Kurzfassung (etwa 18 KB). Beim Packen von 1.7.3 hätte das Release-Werkzeug das vollständige Handbuch durch die Kurzfassung ersetzt. 1.7.3 war teils schon online, daher eine neue Fassung statt Neupacken.
### Geändert
- `Handbuch.en.html` ist das vollständige englische Handbuch (Entwurf von Claude, nicht von einem Muttersprachler gelesen), auf 1.7.4 gebracht; Linux-Hinweise wie im deutschen Handbuch (E-Mail-Import geprüft mit 1.7.2, `chmod`-Schritt). `README.en.md` bleibt eine Kurzfassung. README und Handbuch beschreiben das.
- Am Programmcode ändert sich nichts außer der Versionsnummer. Tests: `TestEnglischeKurzfassung` erwartet in der englischen Oberfläche „Manual (version“ statt „Quick guide“.
### Nicht geprüft / bekannte Lücke
- Die englischen Texte hat kein Muttersprachler gelesen.

## 1.7.3 (16.12.2026) – nur Texte: E-Mail-Import unter Linux geprüft
Anlass: Meldung des Nutzers am 15.12.2026: Der E-Mail-Import ist unter Linux mit Version 1.7.2 gelungen (Debian 13, KDE Plasma, Wayland, dem Rechner der Prüfungen F1–F6).
### Geändert
- `LIES-MICH-LINUX.txt` und Handbuch (Abschnitt Linux, „Stand“): E-Mail-Import als geprüft genannt. Das Scannen über die verschlüsselte Verbindung bleibt „nicht geprüft“.
- Am Programmcode ändert sich nichts außer der Versionsnummer.
### Nicht geprüft / bekannte Lücke
- Welche Mail (Anhangsart) und welcher Weg (Drag & Drop oder Ordner) geprüft wurden, ist nicht festgehalten. Der überwachte Ordner (A6 der Prüfliste 1.7.0) ist ohne Meldung geblieben und gilt als nicht geprüft.

## 1.7.2 (15.12.2026) – Linux: falsche Meldung „läuft bereits“ beim Öffnen aus dem Infobereich
Anlass: Nutzer, Debian 13/KDE, 15.12.2026 (Prüfpunkt E3/E4 zu 1.7.1): Ein Doppelklick auf das Symbol im Infobereich öffnete das Fenster und meldete zusätzlich „Babierlos-BL läuft bereits – bitte in der Taskleiste anklicken“. Es trat auf, wenn das Fenster zuvor mit dem Kreuz geschlossen war (ins Symbol im Infobereich); war es nur minimiert, blieb die Meldung aus. Ein Einfachklick war nie betroffen.
Ursache (am Code hergeleitet, durch Test belegt): Der erste Klick fordert ein neues Fenster an. Der zweite Klick sieht „Fenster kommt gleich“ (`fenster_aktiv`), findet es in der Fensterliste von KWin aber noch nicht (Chromium startet noch) und meldete dann „läuft bereits“. Ein minimiertes Fenster ist in der Liste, deshalb dort keine Meldung.
### Behoben
- `App.fenster_startet_gerade`: Solange ein angefordertes Fenster noch kein Lebenszeichen geschickt hat (höchstens 20 s), unterbleibt die Meldung „läuft bereits“. Sie bleibt, wenn das Fenster lebt und sich nur nicht nach vorn holen lässt.
- Zusätzlich (Absicherung, am Rechner nicht beobachtet): `babierlos_tray._fenster_nach_vorn_kwin` schaltet gleichzeitige Aufrufe hintereinander (Sperre `_KWIN_SPERRE`; das KWin-Skript trägt immer denselben Namen, zwei Läufe zugleich konnten sich stören). Der eigentliche Ablauf steht in `_kwin_lauf`.
- `LIES-MICH-LINUX.txt` und Handbuch: nach dem Entpacken einmal `chmod +x install.sh start_babierlos_bl.sh` (Entpackprogramme verwerfen das Ausführrecht; „Keine Berechtigung“).
### Tests
- Neu `TestZweitstartMeldung172` (4 Tests; `test_keine_meldung_waehrend_das_fenster_startet` vorher rot) und `TestKwinGleichzeitig172` (2 Tests; ohne die Sperre rot mit „3 != 1“). Versionstests auf 1.7.2.
### Nicht geprüft / bekannte Lücke
- Auf Debian/KDE nicht geprüft, ob nach Kreuz-Schließen und Doppelklick die Meldung jetzt ausbleibt. Eine frühere Vermutung (Überschneidung zweier KWin-Läufe als Hauptursache) war nach der Beobachtung „nach Minimieren keine Meldung“ nicht haltbar; die Sperre bleibt als Absicherung.
- Der zweite Klick wartet durch die Sperre, bis der erste fertig ist (bis ca. 2,5 s).

## 1.7.1 (15.12.2026) – Linux: keine Übersetzungsleiste, Fenster wird wieder gefunden
Anlass: Nutzer, Debian 13/KDE, 15.12.2026: Das Programmfenster (Chromium) bot beim englischen Betrieb die Übersetzung „German → English“ an. Wurde sie benutzt, stand im Fenster „Babyless BL“; das Programm erkannte sein eigenes Fenster nicht mehr (die KWin-Suche verlangt einen Titel, der mit „Babierlos-BL“ beginnt) und meldete bei jedem zweiten Start und bei jedem Klick auf das Symbol im Infobereich „Babierlos-BL läuft bereits – bitte in der Taskleiste anklicken“, obwohl das Fenster offen war. Mit ausgeschalteter Übersetzung funktionierte es wieder.
### Behoben
- Seite verbietet die Übersetzung: `translate="no"` am `<html>`-Element und `<meta name="google" content="notranslate">` (`web/index.html`).
- Die Seitensprache (`lang`) folgt jetzt der gewählten Oberflächensprache (vorher fest „de“, auch bei englischer Oberfläche; deshalb bot Chromium die Übersetzung an) (`web/app.js`).
- Chromium-Start: ein einziger Schalter `--disable-features=Translate,TranslateUI` (mehrere solche Schalter wären nicht addiert worden; `Translate` allein hatte die Leiste auf dem Debian-Rechner nicht verhindert).
- KWin-Fenstersuche (Linux, `babierlos_tray.kwin_skript`): findet das Programmfenster zusätzlich über die Fensterklasse des Programmfensters (`chrome-127.0.0.1__…`), nicht mehr allein über den Titel. Browserfenster ohne diese Klasse und ohne passenden Titel bleiben unberührt.
### Tests
- Neu `TestUebersetzungsschutz171` in `test_babierlos_linux.py` (6 Tests, vier davon vorher rot: Seite, Seitensprache, Chromium-Schalter, Fensterklasse; zwei sichern das bisherige Verhalten). Das KWin-Skript läuft dabei in node gegen eine Fensterliste. Angepasst: Erwartung des Chromium-Schalters in `TestChromiumEigenesProfil`, Versionstests.
### Nicht geprüft / bekannte Lücke
- Auf Debian/KDE nicht geprüft: ob die Übersetzungsleiste bei englischer Oberfläche jetzt wegbleibt und ob die Fensterklasse des Programmfensters wirklich `chrome-127.0.0.1__…` bzw. `chromium-127.0.0.1__…` lautet. Die Klasse ist eine Annahme aus dem Chromium-Verhalten für `--app=`; geprüft wurde nur die Logik gegen eine Fensterliste.
- Ein bereits laufendes Programmfenster übernimmt die neuen Schalter erst nach dem Beenden und neuen Start.

## 1.7.0 (13.12.2026) – Filter auf das Dokumentdatum
Anlass: Befund 13.12.2026 (EXE von 1.6.0): Im Filter-Fenster ließ sich kein Filter auf einen einzelnen Tag einstellen. Das Programm kannte nur das Jahr als Datumsfilter für das Dokumentdatum; „von … bis …“ gab es nur für eigene Datumsfelder. Beschluss des Nutzers: Option „Filter Datum von … bis … für das Dokumentdatum“.
### Hinzugefügt
- Filter-Fenster („Filtern“): neue Zeile **Dokumentdatum** unter „Eigene Felder“ mit `hat einen Wert`, `ohne Wert`, Zeiträumen (heute, gestern, in den letzten 7 Tagen, in den letzten 30 Tagen, in diesem Monat) und `von – bis …`. Ein einzelner Tag: bei „von“ und „bis“ dasselbe Datum eintragen. Dokumente ohne Datum fallen aus jedem Bereich heraus.
- Technisch eine Bedingung der Feldfilter-Liste mit der reservierten Kennung `_datum` (`K.DATUM_FILTER_ID`; eigene Felder beginnen nie mit „_“, ein eigenes Feld „Datum“ hat die Kennung `datum` und bleibt davon getrennt). Dadurch gelten Chip in der Liste, „Alle Filter entfernen“, gespeicherte Ansichten (relative Angaben wie `heute` rechnen sich jeden Tag neu), Summen und Sammelaktionen ohne weitere Speicherstellen. Server: `Archive._datum_bedingung` in `babierlos_kern.py`, Eingabe wie bei Datumsfeldern (Programmformat, ISO, `heute`, `heute±N`, `monatsanfang`, `monatsende`).
- Liegt „von“ nach „bis“, meldet das Programm einen Fehler (`kn.datum_umgekehrt`) statt einer leeren Liste.
### Behoben
- Filter-Fenster: „von“ und „bis“ bei eigenen **Datumsfeldern** waren noch das eingebaute Datumsfeld des Browsers (Anzeige nach Windows-Einstellung, nicht nach Programmformat), obwohl 1.6.0 Textfelder im Programmformat versprach (Changelog und Handbuch von 1.6.0 nannten das für alle Datumsfelder). Jetzt Textfeld mit Kalender (Doppelklick oder Alt+Pfeil unten) wie überall.
- Die Platzhalter der Bereichsfelder lauteten für Datumsfelder „von (z. B. 100)“; für Datumsfelder stehen jetzt die Beschriftungen „von“ und „bis“ vor den Feldern, im Feld das Format.
- `version_info.txt`: `OriginalFilename` nannte seit 1.4.2 noch `babierlos_bl_v1_4_2.exe`; jetzt der Name der aktuellen EXE.
### Tests
- Neu `TestDatumFilter170` (8 Tests: einzelner Tag, Bereich und offene Grenzen, ohne Datum zählt nie, hat/ohne Wert, relative Angaben, Eingabe nach Programmformat, Zusammenspiel mit Jahr und einem eigenen Feld „Datum“, Fehler und gespeicherte Ansicht); Node-Test `test_filterfenster_dokumentdatum_und_datumsfelder` (Zeile, Textfelder, ein Tag, Formatwechsel, Zeitraum, Rückweg über Chip und erneutes Öffnen). `TestVersion160` → `TestVersion170`. Fenstertest mit jsdom (nicht Teil der Testreihe im Programmordner): bei 1.6.0 scheitert er erwartungsgemäß schon an der fehlenden Zeile „Dokumentdatum“.
### Nicht geprüft / bekannte Lücke
- Das Filter-Fenster wurde nicht in einem echten Browser oder in der EXE geprüft. Geprüft wurde es mit jsdom (Browser-Nachbau ohne Layout und ohne Darstellung): echte Seite, echte `web/app.js`, echter Server mit Testarchiv, 20 Prüfungen bestanden (Werkzeug außerhalb des Programmordners: `Werkzeuge/Claude-Pruefskripte/Fenstertest-jsdom/`). Aussehen (Abstände, Farben, Umbruch der Felder „von“/„bis“) und der Kalender (öffnet sich über `showPicker()`, das jsdom nicht kennt) sind damit nicht geprüft.
- Die Zeiträume des Dokumentdatums schauen zurück (heute, gestern, 7/30 Tage, Monat); ein „letzter Monat“ ist mit den vorhandenen relativen Angaben nicht ausdrückbar (von … bis … von Hand).
- Der Fehler bei „von nach bis“ gilt nur für das Dokumentdatum; eigene Datumsfelder liefern dabei weiter eine leere Liste.
- Die englischen Texte hat niemand mit Englisch als Muttersprache gelesen.

## 1.6.0 (13.12.2026) – Format und Standardwährung je Programm, englische Erkennung
Anlass: Beschluss vom 12.12.2026 (Plan `Planung_1.6.0/PLAN_1.6.0.md`): Umfang „alles“; Format (Deutsch / English UK / English US) und Standardwährung je Programm, nicht je Ordner; mehrdeutige Dokumentdaten (03/04/2026) nach Formatwahl; Typ- und Feldnamen bleiben Daten im Ordner.
### Hinzugefügt
- Einstellungen `zahlformat` (system | de | en-GB | en-US) und `waehrung` (EUR, USD, GBP, CHF, CAD, AUD, SEK, NOK, DKK, PLN, CZK); im Dialog unter „Darstellung & Fenster“. „system“ folgt der Oberfläche (de → de, sonst en-GB).
- `babierlos_sprache.py`: Format- und Währungszustand, `datum_anzeige`, `datum_eingabe_anzeige`, `betrag_anzeige` nach Programmformat.
- `babierlos_kern.py`: `parse_zahl` und `parse_datum` nach Format (Währungszeichen und -kürzel werden entfernt, „1,234“ = 1234 im englischen Format); Erkennung englischer Daten (Monatsnamen, Ordinalzahlen, „of“, Schrägstrich nach Format), englischer Fälligkeiten („net 30“, „within 14 days“, „due on“), Skonto und Beträge („Total“, „Amount due“, „incl./excl. VAT“, Tausenderkomma, Schweizer Hochkomma) je Standardwährung; Beträge fremder Währung werden nicht vorgeschlagen.
- `web/app.js`: Formatfunktionen nach `S.info.format`/`waehrung`; Datumsfelder als Textfelder im Format (Kalender per Doppelklick oder Alt+Pfeil unten); Beispieltexte und Feldbeschreibungen mit Währung.
### Geändert
- Englische Ordner: Platzhalter in Dateinamen `no-date`, `Unknown`, `Document` und Jahresordner `no-date`; deutsche Ordner und vorhandene Dateien/Ordner (`ohne-Datum`) bleiben unberührt, das Einlesen kennt beide Schreibweisen.
- `babierlos_erechnung.py`: lesbare PDF folgt der Ordnersprache auch bei Zahlen und Datum (englisch „1,234.50 EUR“, „05 Dec 2026“); Vorbelegung vergleicht mit der Standardwährung statt fest mit EUR.
- Feldart „Betrag“ trägt die Standardwährung im Namen.
### Behoben
- Befund 13.12.2026 (EXE): Ein geöffnetes Datumsfeld mit „02/12/2026“ (UK) wurde nach dem Wechsel auf US als 12. Februar gelesen und hätte beim Speichern das falsche Datum geschrieben. Das Feld merkt sich jetzt das verstandene Datum (ISO) und schreibt Text und Platzhalter nach dem Speichern der Einstellungen neu. Test `test_datumfeld_bleibt_beim_formatwechsel_richtig`.
### Tests
- Neu `test_babierlos_format.py` (50 Tests), `TestAblagenamenOrdnersprache160` (8), Node-Test `test_format_und_waehrung_je_programm`; `run_test.bat` nimmt das neue Modul auf. Ratsche `kern` 94 → 91.
### Nicht geprüft / bekannte Lücke
- Windows-Lauf der gesamten Testreihe und EXE-Bau von 1.6.0 (in der Linux-VM: `test_babierlos_bl` 1461 Tests, nur die fünf bekannten Umgebungsfehler wie bei 1.5.0 – Groß-/Kleinschreibung des Dateisystems, Tesseract-Fassung, Startreparatur).
- Die Oberfläche mit den neuen Datumsfeldern und Auswahlfeldern wurde nur über Node-Tests der Formatfunktionen, nicht im Fenster geprüft.
- Die englischen Texte hat niemand mit Englisch als Muttersprache gelesen.
- Bestehende Beträge werden beim Wechsel der Währung nicht umgerechnet (Absicht).
- Anführungszeichen „…“ in englischen Texten bleiben teils deutsch gesetzt.

## 1.5.0 (12.12.2026) – Englische Oberfläche vollständig
Anlass: Beschluss vom 11./12.12.2026: Die englische Oberfläche soll durchgehend englisch sein; die rund 400 deutschen Zeichenketten in den Python-Modulen (bekannte Lücke aus 1.4.2) werden in Sprachschlüssel überführt.
### Geändert
- `babierlos_kern.py`: rund 500 Schlüssel `kn.*` (Angaben zum Dokument, Einstellungsnamen und Prüfmeldungen, RegEx-Hilfe, Gründe des Lernens und der Korrespondenten-Erkennung, Ghostscript-/PDF/A-Prüfung, Office, Texterkennung, Zertifikat, HEIC, Index, Quellenabgleich, Bildfilter, Import-, Mail- und E-Rechnungs-Meldungen).
- Konstanten, die beim Import ausgewertet wurden (`EINST_NAMEN`, `KORR_STUFE_TEXT`, `ZERTIFIKAT_TEXT`, `EINGEBETTET_HINWEIS`, `LO_FEHLT_TEXT`, `_RE_FEHLER_DE`), sind Schlüssel oder Funktionen; `REGEX_BEISPIELE` bleibt als Muster deutsch, `regex_beispiele()` liefert Name und Erklärung in der Sprache der Oberfläche.
- Über-Dialog: Haftungsausschluss und Selbstbeschreibung folgen der Sprache der Oberfläche (`kn.haftung`, `kn.selbstbeschreibung`).
- `babierlos_erechnung.py`: Rechnungs-, Zahlungs- und Steuerarten, Einheiten und alle Texte der lesbaren PDF über `er.*`; `darstellung(er, d, sprache)` folgt der Sprache des Dokumentenordners (Beschluss: die PDF liegt dauerhaft im Ordner). Summenzeilen werden über Kennungen statt über deutsche Namen erkannt.
- Im Dokument oder Ordner gespeicherte Texte (Notiz „abgetrennt“, Merge-Notiz) folgen der Ordnersprache, nur angezeigte Meldungen der Oberfläche.
- Deutsch ist wortgleich zu 1.4.2 (7 Beispiel-XML: PDF-Text identisch).
- Behoben (Befund 12.12.2026 an der EXE): Der Titel einer reinen XML-Rechnung begann im englischen Ordner mit „Rechnung“ (festes Wort in `babierlos_kern.py`); jetzt „Invoice“ aus `er.rechnung`, Sprache des Ordners. Deutsch unverändert. Tests `TestTitelXmlRechnung150` (2, rot ohne die Korrektur geprüft).
- Behoben (Befund 12.12.2026 an der EXE): Ein Ordnerwechsel in den Einstellungen legte einen neuen Dokumentenordner immer deutsch an, auch bei englischer Oberfläche (nur das Willkommensfenster fragte nach der Sprache). Jetzt bekommt ein neuer Ordner aus den Einstellungen die Sprache der Oberfläche; ein vorhandener Ordner behält seine. Tests `TestNeuerOrdnerAusEinstellungen150` (2, rot ohne die Korrektur geprüft).
- Geändert (Befund 12.12.2026 an der EXE): „PDF/A umwandeln“ bei einer PDF mit eingebettetem Anhang (E-Rechnung) meldet „unverändert“ als **übersprungen** statt als Fehler; der Jobs-Dialog zählte „1 error(s)“. Die Meldung „Ist schon PDF/A.“ stand in der englischen Oberfläche auf Deutsch (jetzt `bl.pdfa.schon`). Der Test `TestPdfaUmwandlung090` erwartet jetzt „übersprungen“.
- Behoben (Befund 12.12.2026 an der EXE): Die englischen Hinweise zum Sprachwechsel (`einstellungen.sprache_neustart`, `einstellungen.sprache_hinweis`) nannten den Menüpunkt am Symbol „Beenden“; das Menü ist seit 1.5.0 übersetzt und heißt dort „Exit“ (`rest.beenden_ok`). Die Texte nennen jetzt „Exit“; der Test `test_hinweis_auf_neustart_nach_sprachwechsel_1_4_1` prüft den Menütext der jeweiligen Sprache statt eines festen Wortes. Die Aussage unter 1.4.1, das Menü sei nicht übersetzt, gilt nicht mehr.
- Behoben (Befund 12.12.2026 an der EXE): Der Auftragstitel „Texterkennung“ im Jobs-Dialog stand in der englischen Oberfläche auf Deutsch (zwei feste Texte in `babierlos_bl.py`). Jetzt Schlüssel `bl.job.ocr` und `bl.job.ocr_n`; Tests `TestAuftragstitelOcr150` (2).
- Behoben (Befund 12.12.2026 an der EXE): Der Hinweistext einer gespeicherten Ansicht, die den Filter „Zuletzt importiert“ enthält, zeigte „undefined“ (`ansichtText` in web/app.js kannte den Filter `neu` nicht; Fehler seit 1.3.0/1.4.x, in beiden Sprachen). Jetzt `stat.53`.
### Tests
- `test_deutsche_konstanten_wie_sprachdatei`: `DISCLAIMER` und `SELBSTBESCHREIBUNG` stimmen mit den deutschen Schlüsseln überein.
- Wächter `TestPythonTexteRatsche`: Zeichenketten, die wie Sprachschlüssel aussehen, zählen nicht; Basiswerte gesenkt (kern 328 → 94, erechnung 21 → 6). Der Rest ist bewusst deutsch (Muster, Bezugswerte, gespeicherte Werte).
- `TestVersion142` wird `TestVersion150`.
- `TestAnsichtTextNeu150`: Jeder Filter, den `aktuelleAnsicht` schreibt, hat in `ansichtText` einen Zweig.
### Nicht geprüft / bekannte Lücke
- Windows-Lauf der gesamten Testreihe, EXE-Bau von 1.5.0, Meldungen im echten Fenster. In der Linux-VM zeigten sich nur Umgebungsfehler (Windows-Pfade, ältere pypdf-Fassung).
- Drei Tests zu `web/app.js` schlugen nur in gemischten Teilläufen fehl und bestehen einzeln und im ganzen Modul; Ursache nicht gefunden.
- Die englischen Texte hat niemand mit Englisch als Muttersprache gelesen.
- Zahlen und Datum in der E-Rechnungs-PDF eines englischen Ordners bleiben deutsch geschrieben; Erkennung englischer Belege und Zahlen-/Datumsformat folgen in 1.6.0.
- Anführungszeichen „…“ um Titel bleiben auch in Englisch deutsch gesetzt.

## 1.4.2 (11.12.2026) – Englische Oberfläche bereinigt
Anlass: Ein Bildschirmfoto der englischen Oberfläche (EXE 1.4.1) zeigte „Fälligkeit: 28 Nov 2026 · erledigt“; der Quelltext bestätigte das feste Wort in `faellText`. Die Ratsche `test_keine_neuen_deutschen_texte_an_der_sprachdatei_vorbei` sieht Einzelwörter nicht. Danach wurde `web/app.js` auf feste deutsche Wörter in Beschriftungen durchgesehen (Liste aller Zeichenketten, Einzelwörter von Hand geprüft).
### Behoben
- `faellText` (web/app.js): „erledigt“ kommt jetzt aus `faell.erledigt` (en: „done“).
- Systemprüfung, Status-Chips: `KOMP_ST` trägt Textschlüssel `komp.st_ok/_fehlt/_veraltet/_optional` (en: Present/Missing/Outdated/Optional); `tx` erst bei der Anzeige.
- Systemprüfung (babierlos_bl.py, `komponenten`): „– mindestens … empfohlen / nötig (Sicherheitsupdate)“, „– Version …“, die Anleitung zum deutschen Sprachpaket und „Ordner: …“ über `SP.t` (`pd.tess_empfohlen`, `pd.mindest_noetig`, `pd.version_mit`, `pd.deu_anleitung`, `pd.ordner_mit`).
- Fehlermeldung „Bitte mindestens einen Tag angeben.“ über `tag.mindestens_einen`.
### Tests
- `test_einzelwoerter_in_chips_sind_uebersetzbar_1_4_2` (zuerst rot, dann grün): kein festes „erledigt“ in `faellText`, keine festen Status-Wörter in `KOMP_ST`, Schlüssel in beiden Sprachen, Deutsch wortgleich, Englisch verschieden; `TestVersion141` wird `TestVersion142`.
### Nicht geprüft / bekannte Lücke
- Rund 400 deutsche Zeichenketten stehen noch in den Python-Modulen (davon viele nur im Protokoll, in Befehlszeilen-Hilfen und in Mustern zur Texterkennung, die deutsch bleiben müssen). Ein Teil davon erscheint in der Oberfläche (z. B. Hinweise beim Import wie „Seite verkehrt herum erkannt“, Texte zu Regex-Fehlern, Aufräum-Assistent); sie sind nicht übersetzt und nicht einzeln geprüft. Eigene Version nötig.
- Anführungszeichen „…“ um Titel (Versionsbezeichnung, Merge-Meldung) bleiben auch in Englisch deutsch gesetzt.
- Meldung im echten Fenster, EXE-Bau von 1.4.2, Fehlstart-Weg, englische Texte ohne Muttersprachler: nicht geprüft.

## 1.4.1 (11.12.2026) – Hinweis nach dem Wechsel der Sprache
Anlass: Der Autor hat bemerkt, dass die EXE die neue Sprache erst nach dem Neustart zeigt und dass dabei das Programm im Infobereich mitbeendet werden muss; daran erinnerte nichts. Keine neue Funktion, nur ein Hinweis.
### Geändert
- Nach dem Speichern einer geänderten Sprache der Oberfläche erscheint eine Meldung (40 Sekunden sichtbar, Schlüssel `einstellungen.sprache_neustart`): Die Wahl gilt erst nach einem Neustart; Programm im Infobereich mit Rechtsklick → Beenden schließen und neu öffnen. Sie erscheint nur, wenn der Wert der Einstellung sich gegenüber dem Stand beim Öffnen des Fensters geändert hat (`web/app.js`, `save`).
- Der Satz unter der Einstellung (`einstellungen.sprache_hinweis`) nennt den Weg über den Infobereich ebenfalls. Der Menüeintrag heißt in beiden Sprachen „Beenden“ (das Menü am Symbol ist nicht übersetzt); der englische Text nennt ihn deshalb so.
- Handbuch, Abschnitt „Sprache und Formate“: Schritt 2 beschreibt das Beenden im Infobereich; Versionsliste ergänzt.
### Tests
- `test_hinweis_auf_neustart_nach_sprachwechsel_1_4_1` (Meldung nur bei geänderter Sprache, vor dem Speichern gemessen, Texte in beiden Sprachen mit Infobereich bzw. notification area und „Beenden“); `TestVersion140` wird `TestVersion141`.
### Nicht geprüft
- Die Meldung im echten Fenster (EXE, Windows) und unter Linux/KDE: nur der Quelltext und die Sprachdateien sind getestet. Die englischen Texte hat niemand mit Englisch als Muttersprache gelesen.

## 1.4.0 (11.12.2026) – Linux und Sprachen
Teil A (Plattformschicht und Linux-Fassung) und Teil B (Sprachdateien, Formate). Die Linux-Fassung hat der Autor auf einem Rechner mit Debian 13/KDE geprüft.
### Neu – Teil A: Linux
- `babierlos_plattform.py`: Datei, Ordner und Fundort öffnen. Windows unverändert (`os.startfile`), Linux über `xdg-open`, ersatzweise `gio open`; ohne beides bleibt `oeffnen_moeglich()` falsch und es erscheint die bisherige Meldung mit dem Pfad. Tests `TestPlattform140`.
- Standardbrowser unter Linux über `xdg-settings get default-web-browser` fließt in die Reihenfolge der Browser ein (`TestLinuxStandardbrowser140`).
- Sicherung: Ordnerwahl unter Linux zeigt Persönlichen Ordner, „/“ und Datenträger unter `/media`, `/run/media`, `/mnt` (`laufwerke_linux`, `TestLaufwerkeLinux140`).
- Neue Dateien: `start_babierlos_bl.sh` (sucht Python ab 3.11, legt fehlende Pakete nur nach Zustimmung in eine eigene Umgebung unter `~/.local/share/Babierlos-BL/venv`), `Babierlos-BL.desktop.vorlage`, `LIES-MICH-LINUX.txt`; Handbuch-Abschnitt „Unter Linux (Entwurf)“.
- Unter Linux fehlen: „Mit Windows starten“ (ersetzt durch den Autostart-Eintrag); Scanner-Modul und E-Mail-Import sind dort nicht geprüft. macOS ist nicht vorgesehen.
### Neu – Teil A2: Linux-Nacharbeiten (10.12.2026, aus dem Test unter Debian 13/KDE)
- Knopf „Scannen“ ist immer sichtbar; bis zur Einrichtung des Scanners ist er hervorgehoben und öffnet „Scanner einrichten“ (`TestScanKnopfImmerSichtbar`, auch im echten Chromium).
- Autostart unter Linux: `XdgAutostart` in `babierlos_tray.py` (`~/.config/autostart/babierlos-bl.desktop`, gleiche Schnittstelle wie die Windows-Registrierung; Tests `TestXdgAutostart`). Das Symbol im Infobereich unter Linux siehe nächsten Punkt; ohne Infobereich öffnet sich mit `--tray` das Fenster.
- Linux-Texte: Ghostscript-Hinweis (Paketmanager statt Download; Hinweis auf zurückportierte Sicherheitskorrekturen, die die Versionsnummer nicht ändern), pi-heif-Befehl mit dem Python des Programms statt „py“, Explorer-Satz und Autostart-Texte ohne Windows-Begriffe (`*_lin`-Schlüssel in de.json/en.json).
- `install.sh`: Installer für Debian/Ubuntu mit KDE (Paketmanager über pkexec, eigene Python-Umgebung, Menüeintrag, `--trocken`, `--deinstallieren`; nie als root).
- Ghostscript unter Debian 13 oder neuer: Die Sperre „zu alt“ entfällt, wenn das Systempaket aktuell ist. Das Programm fragt Debians Paketquellen (`apt-cache policy ghostscript`): installiert == Kandidat, Paketliste höchstens 7 Tage alt, Paketstand mindestens `10.05.1~dfsg-1+deb13u3` (Debian-Tracker/DSA-6550-1, 10.12.2026), `gs` unter /usr/bin und zur gemeldeten Fassung passend (`gs_debian_gepatcht`). Keine Liste von Hand: Erscheint ein weiteres Sicherheitsupdate, ist der Kandidat neuer und die Sperre greift bis zum Update wieder. Jede Unsicherheit lässt die Sperre bestehen; andere Systeme unverändert (`TestGhostscriptDebian`).
- Sicherheit: Mindestfassung von pypdf von 6.21.4 auf 7.3.1 angehoben (`requirements.txt`, `PAKET_MINDEST`; Quelle: Übergabe des Sicherheitslaufs vom 10.12.2026). In der Cloud mit pypdf 7.3.1 geprüft: 1720 Tests, keine neuen Fehlschläge. Das Changelog der 7er-Reihe war nicht lesbar; welche Lücken 7.1.1 bis 7.3.1 einzeln schließen, ist nicht belegt.
- Symbol im Infobereich unter Linux (neues Modul `babierlos_tray_linux.py`, Klasse `LinuxTray`, gleiche Schnittstelle wie `Tray`): StatusNotifierItem über D-Bus mit dem reinen Python-Paket `jeepney` (neu in `requirements.txt`, nur unter Linux). Linksklick/Mittelklick öffnen das Fenster, Rechtsklick zeigt das Menü (Öffnen, Handbuch, Beenden, Protokoll `com.canonical.dbusmenu`), Hinweise erscheinen als Benachrichtigung und ein Klick darauf öffnet das Ziel, Tooltip wird aktualisiert, das Aktivierungs-Token von KDE (Wayland) wird dem Browser über `XDG_ACTIVATION_TOKEN` mitgegeben, Neuanmeldung nach Neustart des Infobereichs. Fehlt jeepney oder der Infobereich, öffnet sich das Fenster wie bisher. Belegt: Spike auf Debian 13/KDE Plasma (Wayland, 10.12.2026); Tests `TestLinuxTrayEchterDBus` gegen echten D-Bus mit nachgebautem Infobereich. Das Modul selbst lief noch nicht auf echtem KDE.
- Fenster nach vorn holen unter KDE Plasma (`babierlos_tray.fenster_nach_vorn` → `_fenster_nach_vorn_kwin`): Klick auf das Symbol oder ein zweiter Start stellt das Browserfenster wieder her und aktiviert es, auch minimiert und unter Wayland, über ein kurzes KWin-Skript (D-Bus, `gdbus`/`qdbus`); das Ergebnis liest die Funktion aus dem Benutzerprotokoll (`journalctl`). Ohne Treffer, ohne KDE oder ohne diese Werkzeuge bleibt es bei der Meldung „bitte in der Taskleiste anklicken“. Belegt im Spike `Werkzeuge/Linux-Spikes/Fenster-Spike` auf Debian 13, KWin 6.3.6, Wayland (10.12.2026, Chromium-App-Fenster, Klasse `chrome-127.0.0.1__-Default`); in der Programmfassung selbst noch nicht auf KDE gelaufen. Tests `TestFensterNachVornKwin`.
- `install.sh` baut nach dem Anlegen des Menüeintrags den KDE-Menü-Zwischenspeicher neu (`kbuildsycoca6 --noincremental`, ersatzweise `kbuildsycoca5`). Anlass: Auf Debian 13/KDE erschien der Eintrag „Babierlos-BL“ erst nach diesem Befehl (10.12.2026). Test `TestInstallerMenueZwischenspeicher`.
- Eigenes Browserprofil für das App-Fenster (`chromium_profil_args` in `babierlos_bl.py`): Chromium, Chrome und Edge starten mit `--user-data-dir=<Datenordner>/browser-profil`, `--no-first-run`, `--no-default-browser-check` und `--disable-features=Translate`. Anlass (Debian 13, 10.12.2026): Im Alltagsprofil kamen Werbemeldungen einer Website, Erweiterungen und der Übersetzungshinweis ins Programmfenster. Folge: Fenstergröße und Zoom beginnen einmal neu; in diesem Profil ist man bei nichts angemeldet. Kann das Profil nicht angelegt werden, startet der Browser wie bisher. Firefox ist nicht betroffen (kein App-Modus). Nicht geprüft: Snap-Chromium unter Ubuntu (Snap darf in versteckte Ordner oft nicht schreiben), Windows-Lauf.
- Chromium wird angeboten, nicht selbst installiert: `install.sh` führt Chromium als erste Zusatzprogramm-Auswahl („empfohlen: Fenster ohne Tabs“; Paketname `chromium`, Debian) und nennt es in den Abschlusshinweisen, wenn es fehlt. Im Programm (`hinweis_ohne_app_modus`) erscheint ein Hinweis in Einstellungen/Systemprüfung, wenn die Oberfläche in Firefox oder im Standardbrowser läuft, obwohl kein Browser fest gewählt ist: Gibt es Chromium, Chrome oder Edge, steht dort „Einstellungen → Browser“; sonst unter Linux `sudo apt install chromium`, unter Windows „Chromium, Chrome oder Edge installieren“. Wer Firefox oder „standard“ ausdrücklich wählt, bekommt keinen Hinweis. Neue Sprachschlüssel `browser.hinweis_*` (de/en). Tests `TestHinweisOhneAppModus`. Nicht geprüft: Anzeige des Hinweises in der Oberfläche, Ubuntu (Paket `chromium-browser`/Snap).
- Scannerwechsel ohne Zertifikatswarnung: Wechselt die Scanner-Adresse, verwirft `update_settings` das festgehaltene Zertifikat samt Fingerabdruck (außer ein neues wird zugleich gesetzt), und „Verbindung prüfen“ benutzt das gespeicherte Zertifikat nur für die gespeicherte Adresse. Anlass: Wechsel vom Epson (https) auf den HP zeigte „Das Zertifikat des Geräts hat sich geändert“ (Debian, 10.12.2026). Tests `TestScannerWechsel0149`.
- Dokumentation zu Linux aktualisiert: `Handbuch.html` (Abschnitt „Unter Linux“, Scanner), `Handbuch.en.html`, `README.md`, `README.en.md`, `LIES-MICH-LINUX.txt` (Debian-13-Prüfung, Chromium-Profil, Symbol, IPv6, Scannerwechsel, Grenzen).
- Handbuch aus dem Symbolmenü öffnet sich im Programmfenster-Browser statt „Nicht angemeldet“ im Standardbrowser: Die Adresse trägt jetzt einen Einmal-Code (`start_url_handbuch`, Ziel `handbuch` → `/handbuch`). Anlass: Debian, Firefox als Standard, Programmfenster in Chromium mit eigenem Profil (10.12.2026). Tests in `TestOeffnenZiel070`.
- Speichern im Scanner-Fenster verwirft ein festgehaltenes Zertifikat, wenn die geprüfte Verbindung unverschlüsselt (http) ist; so bleibt kein altes Zertifikat eines früheren Geräts zurück (Debian, 10.12.2026: HP über http, Anzeige zeigte noch das Epson-Zertifikat).
- Verständliche Verbindungsfehler zum Scanner (`verbindungsfehler_text` in `babierlos_scan.py`): „Das Gerät antwortet nicht. Ist es eingeschaltet und im selben Netz? …“ (Linux-Fehler 113/101/110/Zeitüberschreitung, Windows 10060/10065/10051) bzw. „nimmt keine Verbindung an“ (111/10061), mit der technischen Meldung dahinter; andere Fehler wie bisher. Neue Schlüssel `pn.023a`/`pn.023b` (de/en). Tests `TestVerbindungsfehlerText0149`.
- Scanner-Suche über IPv6 (`babierlos_scan.geraete_suchen`): Geräte, die sich nur über IPv6 melden (belegt am HP OfficeJet Pro 8730 durch `scanner_diagnose.py`: nur AAAA-Einträge, kein A), werden gefunden. Mehrere Adressen eines Geräts: erste erreichbare in der Reihenfolge IPv4, privat (fc00::/7), link-lokal (mit `%Schnittstelle`), öffentlich; Erreichbarkeitsprobe per TCP nur bei mehreren Adressen mit IPv6 vorn (an der HP-Messung war die öffentliche Adresse nicht erreichbar). Einstellung „Scanner: Adresse“ erlaubt `%`. Tests `GeraeteSucheIPv6Tests`. Auf Windows nicht geprüft; IPv4-Ablauf unverändert.\n- Symbol im Infobereich unter KDE: Spike auf Debian 13/KDE Plasma (Wayland) am 10.12.2026 erfolgreich (Anmeldung, Linksklick, Mittelklick, Scroll kommen an). Rechtsklick läuft über `com.canonical.dbusmenu` (nicht implementiert), dazu fragt Plasma `ProvideXdgActivationToken`. Noch nicht ins Programm eingebaut (Entscheidung des Nutzers).
### Neu – Teil B: Sprachen und Formate
- Sprachdateien `sprachen/de.json` und `sprachen/en.json`; Englisch ist ein ungeprüfter Entwurf. Oberflächensprache einstellbar, Sprache des Dokumentenordners wird beim Anlegen festgelegt (Vermerk `ordnersprache` in `konfig/einstellungen.json`, ohne Vermerk deutsch).
- Journaltexte (`Archive.aufzeichnen`): `Journaltext` trägt den Text für „Rückgängig“ (Oberflächensprache) und `anlass` (Ordnersprache, wird in `versionen/` gespeichert). Auch „Texterkennung erneut ausgeführt“ und „In PDF/A umgewandelt“ folgen der Ordnersprache.
- Datum und Zahlen nach Oberflächensprache (`datum_anzeige`, `datum_zeit_anzeige`, `betrag_anzeige`; in app.js `fmtDate`, `fmtBetrag`, `nfmt`): Deutsch unverändert, Englisch `15 Oct 2026` und `€1,234.56`. Gespeichert wird nichts davon.
- Englische Oberfläche: Beträge und Zahlen in Eingabefeldern und Filtern als `1,234.56`; die Oberfläche gibt sie dem Programm als `1234,56` weiter (`zahlFuerServer`), damit „1.234“ nicht als 1234 gelesen wird.
- Texte im Dokumentenordner in Ordnersprache: `liesmich_text(code)`, `originale_hilfe_text(code)`, `inhaltsverzeichnis_html(eintraege, code)` (Überschriften, Spaltenköpfe, Marken, Datum, „Stand“, `lang`, Texte des eingebetteten Skripts), `korr_konfig_pruefen(data, code)` und die Hinweiszeilen in `themen.json`, `felder.json`, `ansichten.json`, `korrespondenten.json`. Neue Schlüssel `ordner.liesmich`, `ordner.originale_hilfe`, `ordner.hinweis.*`, `iv.*`; die deutschen Werte sind wortgleich zu 1.3.0 (Test `TestOrdnerTexteInOrdnersprache`).
- Korrigiert: Die Marke im deutschen Inhaltsverzeichnis hieß in 1.3.0 „E-Mail mit 2 Anhangänge“; jetzt „E-Mail mit 2 Anhängen“ (`iv.mail_mit.viele`, Test `test_mail_marke_mit_anhaengen`).
- Test: Ein englischer Ordner behält seine Sprache nach Sicherung und Wiederherstellung.
- Englische Oberfläche im echten Chromium angesehen (Liste, Detail, Einstellungen, Filter, Import, Regeln, Verwalten, Korrespondenten-Erkennung, Prüfen und Reparieren) und Lücken geschlossen: Seitenzahl „1 p.“ (`imp.seiten`, stand fest im Quelltext), Herkunft im Detail (`HERKUNFT_NAME`), Auswahl „alle/all“ in den Regeln (`herk.alle`), Satz „Bitte diese Dokumente kurz ansehen …“ (`rp2.frueher_bitte`), „26.2.7 oder 26.8.3“ (`lo.oder`), Seitenleiste ohne gespeicherte Breite 250 statt 200 px in Englisch.
- Infobereich (Windows) in der Oberflächensprache: Menü, Hinweise, Rückfrage „beenden?“, Tooltip, Meldungen zu „Mit Windows starten“ und der Sicherungs-Hinweis (`tray.*`; Deutsch wortgleich).
- Autorzeile in Englisch „Bernhard Lickert, developed with Claude (Anthropic)“ (`autor.text`, auch in `Inhaltsverzeichnis.html` je Ordnersprache); die Konstante `K.AUTHOR` und die Kopfzeilen der Quelldateien bleiben deutsch.
- Bekannte Grenze: Das Datumsfeld im Detail richtet sich nach dem Gebietsschema des Browsers (englisches Chromium: `03/01/2026`); das Programm kann das nicht ändern. Scan-Dialog in Englisch nicht angesehen (kein Scanner in der Testumgebung).
- Englische Kurzfassungen `README.en.md` und `Handbuch.en.html` (Entwurf, ungeprüft); `/handbuch` liefert in der englischen Oberfläche die Kurzfassung, sonst das deutsche Handbuch. `Handbuch.en.html` steht in der Spezifikationsdatei und in der Dateiliste von `build_babierlos_bl.bat`; die Versionsprüfung führt beide Dateien.
### Noch offen
- Ausführliches Handbuch und README nur deutsch.

## 1.3.0 (07.12.2026)
Anlass: Wünsche des Nutzers vom 07.12.2026 zu Kopfleiste, Suche und Systemprüfung. Die Versionen 1.2.0 und 1.2.1 wurden **nicht veröffentlicht**; 1.3.0 enthält ihre Änderungen (siehe unten). Letzte veröffentlichte Fassung vor 1.3.0: vom Autor zu bestätigen.
### Neu
- Suche: Auswahl „Suchen in“ links im Suchfeld – Alles, Titel, Korrespondent, Tags, Notiz (FTS5-Spaltenfilter; Server-Parameter `bereich`, unbekannte Werte werden abgelehnt). Standard „Alles“ verhält sich wie bisher. Gespeicherte Ansichten merken den Bereich (Feld `b`, nur wenn nicht „Alles“).
- Suchfeld farbig hervorgehoben, solange gesucht wird; Kreuz im Feld löscht den Suchbegriff; Suchmarke zeigt „Suche in Tags: …“.
- Zähler „12 von 357 Dokumenten“, wenn Suche oder Filter die Liste einschränken (nicht in Sonderansichten und nicht bei „Papierkorb mitsuchen“). Er steht jetzt in der Kopfleiste neben den Summen.
- „Alle Dokumente“ setzt auch die Suche zurück; Posteingang, Neu importiert, Fällig, Papierkorb und „Ohne Text“ behalten sie.
### Geändert
- Kopfleiste zweizeilig: oben Programmname, Aufträge, Rückgängig, Einstellungen, Verwalten, Ansicht, Hilfe; unten Gruppe **Importieren | Scannen** (hell mit grünem Rand, gleiche Aktion), „Eingang aktiv“, Suchfeld (höchstens 460 px), Zähler und Summen. „Regeln“ steht im Menü „Verwalten“, das Erscheinungsbild (Hell/Dunkel/System) im Menü „Ansicht“.
- Einstellungen: `kopf_zweizeilig` und `kopf_design_knopf` entfallen, neu `kopf_nur_symbole` (obere Zeile nur Symbole, Standard aus). Einstellungsdateien aus 1.0 mit den alten Schlüsseln werden weiter ohne Meldung eingelesen (`EINST_ENTFALLEN`).
- Systemprüfung: Download-Knöpfe sind nur dunkel, wenn etwas zu tun ist („Fehlt“, „Veraltet“); bei „Vorhanden“ und „Optional“ sind sie hell. Grundsatz: Dunkel bedeutet Handlungsbedarf.
- Formularraster (zwei Spalten) bricht nicht mehr aus (`minmax(0, 1fr)`).
- Systemprüfung: Der Download-Knopf bei „Optional“ (fehlt, kein Muss) ist mittel – getönte Fläche, grüner Rand –, bei „Vorhanden“ hell, bei „Fehlt“/„Veraltet“ dunkel.
- Rückfrage beim Löschen einer Mail mit Anhängen: erst die Frage, darunter die Anhänge mit vollem Titel (eine Zeile je Anhang), dann der Hinweis „Ja = …, Nein = …“.
- Menüs (Verwalten, Ansicht, Hilfe) kompakter: weniger Abstand, Schrift 13 px, Breite nach Inhalt.
### Behoben
- Meldung beim Löschen einer Mail mit einem Anhang: „Anhänge“/„Anhang“ stimmte nicht („Anhange“).
### Nur Text / Prüfung
- Beispielnamen in Kommentaren, Tests und Handbuch durch erfundene ersetzt; neuer Wächtertest gegen echte Namen. Hinweis zum Programmsymbol (© Bernhard Lickert) in `THIRD-PARTY-NOTICES.txt` Abschnitt F und README.
- Tests: neue Klassen `TestKorrekturen130`, `TestSystempruefung130`, `TestSuchbereich130`, `TestSuchbereichServer130`, `TestSucheOberflaeche130`; `test_kopfleisten_einstellungen` angepasst.
### Offen / Grenzen
- Smart App Control: siehe 1.2.1 (Weg A scheitert bei eingeschaltetem Smart App Control; Lösung nicht entschieden).
- Lizenz des Programmsymbols für eine spätere Veröffentlichung auf GitHub noch nicht festgelegt.

## 1.2.1 (06.12.2026, nicht veröffentlicht – in 1.3.0 enthalten)
Anlass: Nutzer 06.12.2026 – Eingangsordner und die Ordnerliste „Quellordner“ waren in den Einstellungen nicht zu unterscheiden, auch für ihn selbst nicht; dazu vier Schönheitswünsche vom 04.12.2026. Nur Texte, Oberfläche und Handbuch: keine Änderung an Datenformat, Einstellungsschlüsseln (`quellabgleich_ordner` u. a. bleiben) und Programmverhalten. Enthält alles aus 1.2.0.
### Geändert
- Einstellungen → Import: Der Eingangsordner heißt „Ordner für neue Dokumente“ (mit Satz, dass das Programm sie von selbst übernimmt). Die Ordnerliste „Quellordner (für „Quelle abgleichen“)“ heißt „Bisherige Dokumente“, Feldbeschriftung „Pfade zu den Ordnern mit Ihren bisherigen Dokumenten – ein Pfad je Zeile (Unterordner werden mitgelesen)“; der Hinweis sagt, dass diese Einträge nach dem Import nicht mehr nötig sind, Entfernen weder die Ordner noch das Archiv löscht und Neues in den Eingangsordner gehört.
- „Quelle abgleichen (gelöschte Quelldateien)“ heißt „Gelöschte Originale suchen“ (Menü Verwalten, Dialogtitel, Knopf in den Einstellungen); der Einleitungssatz des Dialogs sagt „in Ihren Ordnern“ statt „in der Quelle“. Meldungen im Kern und im Programm („Quellordner nicht gefunden …“ u. a.) sprechen von „Ordner“ bzw. „Ordner mit bisherigen Dokumenten“; Ordnerauswahl-Titel und „Quellordner ändern“ (jetzt „Ordner ändern“) angepasst.
- Handbuch: neue Tabelle „Eingangsordner und bisherige Dokumente – der Unterschied“ (Hintergrund), Abschnitt „Gelöschte Originale suchen“ (Anker `#quellabgleich` bleibt), Einstellungen, Fehlersuche und Versionsliste nachgezogen. Ältere Versionseinträge in Handbuch, README und CHANGELOG behalten ihre damaligen Wörter.
- Wünsche vom 04.12.2026: Im Papierkorb tragen Mail und Anhänge den bordeaux-roten Rand und die Verbindungslinien der übrigen Papierkorb-Zeilen (Gruppenfarbe `--gc`, vorher fest blau); die Rückfrage „Die Anhänge auch in den Papierkorb?“ nennt einen einzelnen Anhang in der Einzahl („gehört ein Anhang als eigenes Dokument …“, Hilfsfunktion `anhaengeSatz`); der Titel eines Anhangs in der Liste wird nicht mehr nach zwei Zeilen abgeschnitten; der Knopf „In den Papierkorb“ bzw. „Wiederherstellen“ steht zusätzlich im Kopf des Dokuments (`btn-korb-kopf`), der untere bleibt.
- Tests: `TestVersion120` wird `TestVersion121`; neue Klassen `TestTexte121` und `TestWuensche121`; drei bestehende Tests an die neuen Wörter angepasst.
### Offen / Grenzen
- Smart App Control: Bei eingeschaltetem Smart App Control scheitert auch die Startdatei (Weg A): Windows blockiert unsignierte Module (`pdfium.dll` von pypdfium2, `_rust.pyd`), Python meldet „Ungültiges Bild“ (Nutzer 06.12.2026, Windows 11 mit Python 3.14). Handbuch und LIES-MICH-ZUERST sagen das jetzt; eine technische Lösung ist für 1.3 vorgesehen.
- Die Liste zeigt keinen Zustand je Ordner („übernommen“, „n Dateien fehlen“); das braucht eine neue Funktion (Vorschlag 1.3). Der Abgleich prüft nur, ob zu einem Dokument das Original fehlt, nicht, welche Dateien im Ordner noch nicht importiert sind.
- Die Gruppentitel im Dialog („Quelle nicht mehr vorhanden“, „Quelle teilweise vorhanden“, „Quelle verändert“) und das Feld „Quelle“ im Dokument (Pfad der Originaldatei) heißen weiter „Quelle“.
- Die Optik (Papierkorb-Rand, Anhangtitel, Knopf im Kopf) ist nur im Quelltext und mit Tests auf die CSS-Regeln geprüft, nicht im echten Browser gesehen.

## 1.2.0 (04.12.2026, nicht veröffentlicht – in 1.3.0 enthalten)
Anlass: Fund vom 04.12.2026 – eine PayPal-Beleg-Mail (HTML, ohne Anhang) ergab beim Import eine 11-seitige PDF fast ohne Inhalt; dazu die Entscheidungen des Nutzers vom 21.11.2026 (E-Mail-Gruppe), 02.12.2026 (Originalnamen) und „A“ vom 04.12.2026 (Papierkorb). Enthält alles aus 1.1.0.
### Neu
- E-Mails (.eml) als Dokumentgruppe (`Archive._import_eml`): Die Mail ist immer ein eigenes Dokument (Kopfzeilen + Mailtext, Original = die .eml). Bild-Anhänge werden Seiten dieses Dokuments (`konv_teile`, `make_pdf_merged`); PDF-, Office-, CSV-, Text- und XML-Anhänge werden eigene Dokumente. Bisher wurde bei einer Mail mit PDF-Anhang nur der Anhang archiviert.
- Datenmodell im bestehenden Block `herkunft` (Format-Version bleibt 1, nur neue Felder): `mail_gruppe` (sha256 der .eml, 16 Zeichen), `mail_rolle` („mail“/„anhang“), `mail_id` (beim Anhang die ID der Mail), `anhang_ids` (bei der Mail die IDs der Anhänge). Neue Methoden `Archive.mail_beziehung`, `_mail_anhang_vermerken`, `_mail_gruppe_nachtragen`; die API `GET /api/doc/<id>` liefert `mail_beziehung`.
- Nachholen: Wird dieselbe .eml noch einmal importiert, werden schon vorhandene Anhang-Dokumente (Duplikate) der Gruppe zugeordnet statt doppelt angelegt.
- Liste und Zusammenfügen (Wunsch Nutzer 04.12.2026, nach dem ersten Windows-Test: zwei Dokumente aus einer Mail waren nicht klar erkennbar): Suchindex Schema 5 mit den Spalten `docs.mail_rolle`/`docs.mail_gruppe` (der Index wird beim ersten Start einmal neu aufgebaut); `search` liefert `mail_rolle`, `mail_gruppe`, `mail_anhaenge`; die Liste zeigt „E-Mail mit N Anhängen“ und rückt die Anhänge darunter ein (`mailGruppiert`, `.row.anh`: ganze Zeile per Außenabstand nach rechts, blauer Streifen; kein Pfeil im Titel; gemeinsamer hellblauer Hintergrund `.gk`/`.anh`, Verbindungslinie von der Mail zu jedem Anhang); Titel des Anhangs „Betreff – Anhang: Dateiname"; Kasten im Dokument (`mailBox`) mit dem grünen Knopf „Alles zusammenfügen" (`mail_beziehung().zusammenfuegbar`, `POST /api/bulk` `zusammenfuegen`); `merge_documents` behält bei Mail und Anhängen Absender/Betreff (`herkunft`) und nimmt Typ/Korrespondent vom ersten Dokument mit Wert.
- Sammelleiste „In den Papierkorb“ stellt dieselbe Frage (`korbMitAnhaengen`), wenn eine Mail markiert ist, aktive Anhänge aber nicht (Nutzerfrage 04.12.2026 nach der EXE-Probe).
- Papierkorb (Entscheidung „A“): Beim Löschen einer Mail bleiben die Anhänge, die Oberfläche fragt „Die Anhänge auch in den Papierkorb?“ (`POST /api/doc/<id>/delete` mit `{"anhaenge": true}`). `confirmBox` hat einen beschriftbaren Abbrechen-Knopf.
- Inhaltsverzeichnis: Anhänge stehen eingerückt unter ihrer Mail (Marke „E-Mail mit N Anhängen“); ohne Mail im selben Zustand (aktiv/Papierkorb) steht der Anhang allein mit der Marke „Anhang einer E-Mail“. Suche, Filter und Sortierung im eingebetteten Skript behandeln die Gruppe gemeinsam; Jahreszählung zählt Anhänge mit.
- Knopf „Original im Ordner“ im Dokument (Wunsch Nutzer 04.12.2026 nach der EXE-Probe: „Originale öffnen“ öffnete nur die Wurzel): `POST /api/doc/<id>/original-zeigen` `{nr}` → `App.original_zeigen` startet `explorer.exe /select,<Datei>`; der Pfad kommt aus den Metadaten des Dokuments, nicht aus der Anfrage; unter Linux klare Meldung mit dem Pfad. Tests: `TestServer.test_original_im_ordner_zeigen`, `test_original_zeigen_quelltext`.
- Originalnamen-Paket: „Ursprünglicher Dateiname“ ist ein Link auf die Datei in `originale/` (`_inhalt_link(..., bereiche)`); Abschnitt „Originale“ (Name → Datei → Dokument); Starthilfe `originale/LIES_MICH.txt` (`_originale_hilfe_schreiben`, wird beim Öffnen erneuert); `LIES_MICH.txt` nennt Originale und E-Mail-Gruppe; Menü Verwalten: „Inhaltsverzeichnis öffnen“ und „Originale öffnen“ (`/api/open-folder` mit `was: originale`).
- Das Fenster „Systemprüfung“ heißt „Systemprüfung – Versionen und Downloads“ (Menüeintrag und Fenstertitel); Meldetext bei fehlendem LibreOffice: „Einstellungen → Import → Office-Dateien“ (Handbuch ebenso).
### Behoben
- HTML-Mails ohne Leerseiten (`html_zu_text`): Zeilenumbrüche und Einrückungen im Quelltext zählten als Absätze (bei der PayPal-Mail 594 Zeilen = 11 Seiten). Leerraum in Daten wird nun wie im Browser zu einem Leerzeichen, Tabellenzellen werden mit zwei Leerzeichen getrennt, mehr als eine Leerzeile entfällt (jetzt 88 Zeilen = 2 Seiten).
### Geändert
- Handbuch (neuer Abschnitt „E-Mails und ihre Anhänge“, Inhaltsverzeichnis, Versionsliste, Grenzen), README, Versionsnummer überall auf 1.2.0, Spezifikationsdatei `babierlos_bl_v1_2_0.spec`.
- Tests: `TestVersion110` wird `TestVersion120`; neue Klassen `TestHtmlMailOhneLeerseiten120`, `TestMailGruppe120`, `TestInhaltsverzeichnisMailGruppe120`, `TestMailBeziehung120`, `TestOriginaleUebersicht120` sowie drei Papierkorb-Tests in `TestServer`; 14 bestehende Mail-Tests an das neue Verhalten angepasst (Mail-Dokument plus Anhang = 2 Ergebnisse, Quellabgleich zählt die .eml mit).
### Offen / Grenzen
- Bilder aus vor 1.2.0 importierten Mails bleiben eigene Dokumente; ein erneuter Import legt zusätzlich das Mail-Dokument mit denselben Bildern als Seiten an.
- Links in HTML-Mails erscheinen nicht im Text; bei einer als Duplikat erkannten Mail werden die Anhänge nicht erneut geprüft.
- Nicht unter Windows getestet: EXE-Bau, Windows-Testlauf, „Verwalten → Originale öffnen“ (os.startfile), Papierkorb-Nachfrage im echten Browser (nur API und Quelltext getestet).

## 1.1.0 (03.12.2026)
Anlass: Entscheidung des Nutzers vom 03.12.2026: 1.0.2 (nur Mindeststände) wird nicht hochgeladen, bevor die Anzeige der Fassungen eingebaut ist. Enthält alles aus 1.0.2.
### Neu
- Einstellungen → Import: LibreOffice zeigt seine Fassung („LibreOffice Version 26.8.3 gefunden“). Ist sie zu alt, wird die Box gelb mit „Veraltet: mindestens … nötig“, dem Download-Link und dem Knopf „Schritte anzeigen“. Bisher stand nur der Pfad da, die Box blieb immer grün (Ghostscript zeigte die Fassung schon). Tesseract zeigt seine Fassung ebenfalls.
- Der Knopf „Systemprüfung“ unten in den Einstellungen und im Import-Fenster heißt „Versionen prüfen / aktualisieren“; in den Einstellungen ist er hervorgehoben (grün), solange ein Zusatzprogramm veraltet ist. Der Menüeintrag und das Fenster heißen weiter „Systemprüfung“.
- Das Import-Fenster zeigt bei veraltetem LibreOffice denselben Hinweis wie die Einstellungen (bisher nur, wenn LibreOffice fehlte). Der Import funktioniert weiter.
### Geändert
- Der Weg „Einstellungen → Systemprüfung“ heißt in Handbuch, README, einem Hinweis der Oberfläche und einem Meldetext im Kern jetzt „Einstellungen → Versionen prüfen / aktualisieren“ (so heißt der Knopf; Menüeintrag und Fenster heißen weiter „Systemprüfung“).
- Handbuch („Veraltetes LibreOffice“, Versionsliste), README, Versionsnummer überall auf 1.1.0, Spezifikationsdatei `babierlos_bl_v1_1_0.spec`.
- Tests: `TestVersion102` wird `TestVersion110`; neuer Test für die Anzeige der Fassungen in `web/app.js`.
- Programm sonst unverändert gegenüber 1.0.2 (Python-Code nur Versionsnummer).

## 1.0.2 (03.12.2026)
Anlass: tägliche Meldung des Sicherheitslaufs („Mindestwerte müssen steigen: LibreOffice und pypdf“), Prüfung am 03.12.2026; Entscheidung des Nutzers vom 03.12.2026. Fehlerbehebung, keine neue Funktion.
### Behoben
- pypdf-Mindestfassung zu niedrig: `K.PAKET_MINDEST["pypdf"]` und `requirements.txt` standen auf 6.21.2. Laut Snyk und Debian-Tracker (Suchtreffer, Originalseiten nicht gelesen) ist CVE-2026-119207 (Speicherverbrauch im strengen Modus) erst in 6.21.3, CVE-2026-119204 (Speicherverbrauch bei vielen geteilten Ressourcen im Seitenbaum), CVE-2026-119205 (Endlosschleife bei zyklischem Wörterbuch) und eine Endlosschleife bei beschädigter xref-Tabelle erst in 6.21.4 behoben. Neu: 6.21.4. Eine Ausnutzung gegen Babierlos-BL ist nicht belegt; ob die App mit pypdf 7.x läuft, ist ungeprüft.
- LibreOffice-Mindeststand zu niedrig: `K.LO_MINDEST` für die Reihe 26.8 stand auf 26.8.2. Laut libreoffice.org/security (30.11.2026) ist CVE-2026-126796 (Writer-Dokument bringt eine Datenbank mit, die beim Öffnen unter einem vom Dokument gewählten Namen registriert wird und danach als vertrauenswürdig gilt) erst in 26.8.3 behoben. Neu: 26.8.3. Reihe 26.2 unverändert 26.2.7; für sie nennt die Seite keine weitere Fassung (ob 26.2 betroffen ist, ist nicht belegt).
### Geändert
- Handbuch („Veraltetes LibreOffice“, Versionsliste), README und Versionsnummer überall auf 1.0.2, Spezifikationsdatei `babierlos_bl_v1_0_2.spec`.
- Tests: Grenzwerte von `lo_zu_alt` (26.8.2 gilt jetzt als veraltet), `test_lo_mindest_1_0_2`, pypdf-Untergrenze 6.21.4; `TestVersion101` wird `TestVersion102`.
- Nur Testcode, Programm unverändert: Fünf Tests fielen unter Windows aus, weil sie von der Umgebung abhingen. Die Ghostscript-Suchtests ersetzen jetzt `K.programm_suchen` (statt `shutil.which`, seit 0.14.3 überholt), sonst fanden sie ein im Suchpfad installiertes Ghostscript. `test_programm_suchen_ignoriert_aktuellen_ordner` legt unter Windows eine Datei mit Endung `.exe` an. `test_open_folder` und `test_ordner_oeffnen_schluessel` schalten den Weg über `explorer.exe` ab und sperren `subprocess.Popen`; bis dahin öffneten sie unter Windows echte Explorer-Fenster. `test_app_gibt_den_pfad_an_das_archiv` ersetzt `K.lo_version`: Die dort angelegte 1-Byte-Datei `soffice.exe` wurde sonst mit `--version` gestartet, und Windows zeigte „Nicht unterstützte 16 Bit-Anwendung“ (der Test brauchte dadurch 85 s und wartete auf ein Klicken). `TestInhaltsverzeichnisImProgramm0150.warte` fängt `OSError` ab: Unter Windows scheiterte `test_nach_aenderungen_gesammelt` einmal mit `PermissionError`, weil die Datei `Inhaltsverzeichnis.html` genau beim Lesen vom Programm ersetzt wurde.

## 1.0.1 (27.11.2026)
Anlass: Sicherheitslauf des Monitors vom 24.11.2026; Entscheidung des Nutzers vom 27.11.2026 (Änderungssperre E5 aufgehoben). Fehlerbehebung, keine neue Funktion.
### Behoben
- LibreOffice-Mindeststand zu niedrig: `K.LO_MINDEST` stand auf 26.2.6 / 26.8.1. Die Advisories der Document Foundation vom 16.11.2026 (19 Lücken, u. a. CVE-2026-104007 und CVE-2026-104692, Codeausführung über JDBC/HSQLDB; Makro-Umgehungen bei HTML- und Base-Ereignissen; Out-of-bounds beim PDF-Import und -Export) sind erst in 26.2.7 bzw. 26.8.2 behoben. Neu: 26.2.7 / 26.8.2. Eine Ausnutzung ist nicht belegt; ob 26.8.3 alle Korrekturen enthält, ist nicht belegt.
### Geändert
- Handbuch („Veraltetes LibreOffice“): neuer Mindeststand und Hinweis, dass die Reihe 26.2 nach Presseberichten am 30.11.2026 ausläuft (Empfehlung 26.8); Versionsliste um 1.0.1 ergänzt.
- Tests: Grenzwerte von `lo_zu_alt` auf 26.2.7 / 26.8.2, neuer Test `test_lo_mindest_1_0_1`; `TestVersion100` wird `TestVersion101`.
- Versionsnummer überall auf 1.0.1, Spezifikationsdatei `babierlos_bl_v1_0_1.spec`.

## 1.0.0 (18.11.2026)
Anlass: ABSCHLUSSTEST_1.0.0 E1 und E2 (Entscheidungen des Nutzers vom 18.11.2026). Eingefroren: keine neue Funktion.
### Geändert
- README und Handbuch: der bisherige Stand-Hinweis heißt „Teststand und Grenzen“ und nennt sechs Grenzen (GoBD/Vereine, Teststand, HEIC, unsignierte EXE, Startdatei bei Smart App Control, weitere ungeprüfte Fälle).
- Dialog „Über Babierlos-BL“ (Abschnitt „Was das Programm nicht ist“): zusätzlicher Satz zur privaten Nutzung (nicht für Vereine, keine Buchhaltung) und Verweis auf „Teststand und Grenzen“.
- Versionsnummer überall auf 1.0.0, `TestVersion0152` wird `TestVersion100`.
### Neu
- Musterordner `testdaten\archiv_1.0` (nur erfundene Dokumente: alle Felder, frühere Stände, Papierkorb, Löschmarken, E-Rechnung, Einstellungs-Export) und Test „neue Version öffnet ihn ohne Verlust“ (Prüfpunkt C2-F4).
- Wächtertest: kein „Beta“ außerhalb der Versionslisten; Test: alle sechs Grenzen genannt; Test: `THIRD-PARTY-NOTICES.txt` nennt jedes Paket aus `requirements.txt`.
### Behoben
- `THIRD-PARTY-NOTICES.txt` nannte certifi (MPL-2.0, seit 0.9.6 in der EXE) und die Python-Laufzeit in der EXE (PSF-Lizenz) nicht; ergänzt.
- Handbuch: Die Überschrift „Grenzen dieser Version“ nannte noch (0.14.9); jetzt 1.0.0, und ein Test hält sie an die Versionsnummer.

## 0.15.2 (17.11.2026)
Anlass: Prüfbericht CodePruefer-BL zu 0.15.1 (17.11.2026 17:43, gründlich): 0 hoch, 0 mittel, 3 niedrig, alle im neuen Testcode. Nach CLAUDE.md Abschnitt 3 Punkt 10 neue Nummer statt Änderung an 0.15.1. Keine Programmänderung.
### Geändert
- `test_babierlos_bl.py`: `range(0, 4)` → `range(4)` (2×, ruff PIE808), `[…][0]` → `next(…)` (ruff RUF015).
- Handbuch: Versionsliste um 0.15.2 ergänzt.
- Versionsnummer überall auf 0.15.2, `TestVersion0151` wird `TestVersion0152`.

## 0.15.1 (17.11.2026)
Anlass: Entscheidung des Nutzers vom 17.11.2026 16:50 (Knopf „Inhaltsverzeichnis öffnen“) und Fund der Windows-Kurzprüfung E0-W (3) mit EXE 0.15.0 (Sprache der Scan-Reste-Meldung). Sonst nichts (Einfrieren vor 1.0.0).
### Neu
- Knopf „Inhaltsverzeichnis öffnen“ (`inhaltKnopf`, `web/app.js`) in Einstellungen → Dokumentenordner (im blauen Kasten neben „Anleitung: Umziehen“ und „Wo liegt was?“) und in der Systemprüfung (Zeile „Inhaltsverzeichnis“). Neuer Endpunkt `POST /api/inhaltsverzeichnis/oeffnen`, Methode `App.inhaltsverzeichnis_oeffnen`: bringt die Seite über `InhaltDienst.jetzt` auf den letzten Stand (fehlt sie, wird sie geschrieben), öffnet sie mit `os.startfile` (wie „Ordner öffnen“; `file://`-Links blockiert der Browser) und meldet nur dann einen Fehler, wenn danach keine Datei da ist, sie ein Verweis (Symlink) ist oder nicht unter Windows. Darunter der Satz „Diese Seite liegt in Ihrem Dokumentenordner und funktioniert auch ohne das Programm.“ (`INHALT_SATZ`).
### Behoben
- Sprache der Scan-Reste-Meldung (Windows-Fund E0-W (3), niedrig): „Ein Scan mit 1 Seite liegen … Sie wurden nicht gelöscht.“ Neue Funktion `scan_reste_satz` (`babierlos_bl.py`) liefert `kurz`, `verb`, `nicht_geloescht` (1/1, 1/n, n/n, n/1, lose Seiten); `scan_reste_info` gibt sie mit aus, Balken (`scanResteBanner`), Zeile „Nicht übernommene Scans“ und Hinweisliste der Systemprüfung benutzen sie. „Scan(s)“ und „Seite(n)“ sind aus diesen Meldungen entfernt.
### Geändert
- Handbuch: Knopf im Abschnitt „Inhaltsverzeichnis.html“ und in „Ohne das Programm“, Versionsliste.
- Versionsnummer überall auf 0.15.1, `TestVersion0150` wird `TestVersion0151`; `test_systempruefung` (Scan-Reste) erwartet den richtig gebeugten Satz.

## 0.15.0 (17.11.2026)
Anlass: Entscheidungen des Nutzers vom 17.11.2026 (12:51 Inhaltsverzeichnis.html vor 1.0, 13:20 Umfang, 14:30 Scan-Hinweis, 15:14 Umbenennung erkennen, 15:44 Index-Zähler) und Funde der Windows-Kurzprüfungen D5 (0.14.8) und K1 (0.14.9). Geführter Umzug bleibt für 1.1. Jeder Fund zuerst als fehlschlagender Test (gegen 0.14.9 rot).
### Neu
- `Inhaltsverzeichnis.html` oben im Dokumentenordner (Gliederung wie vorgeschlagen 17.11.2026 14:27): Kopf mit Stand und Anzahl, Sprungleisten Jahr und Korrespondent A–Z, Tabelle je Jahr (Datum, Titel als relativer Link auf die PDF, Korrespondent, Typ, Tags, ursprünglicher Dateiname), Suchfeld über alle Spalten und den erkannten Text (je Dokument bis 20.000 Zeichen, im Attribut `data-t`), Sortieren per Spaltenkopf, Papierkorb-Abschnitt am Ende; endgültig Gelöschtes fehlt. Tabelle ohne Skript lesbar; nichts aus dem Internet (Content-Security-Policy `default-src 'none'`), alle Angaben maskiert. Kern: `inhaltsverzeichnis_html()`, `Archive.inhaltsverzeichnis_eintraege()` (liest die JSON-Dateien, nicht den Index), `Archive.inhaltsverzeichnis_schreiben()` (atomar über `….tmp<hex>` – die Sicherung übergeht solche Dateien –, schreibt nur bei geändertem Inhalt: Prüfsumme im `<meta name="babierlos-inhalt">`). Programm: `InhaltDienst` schreibt beim Öffnen (nach 3 s), gesammelt 5 s nach der letzten Änderung (spätestens nach 60 s bei Dauerimport) und in `beenden()` vor der Sicherung beim Beenden. Änderungen meldet das Archiv über `Archive.bei_aenderung` aus `_upsert`/`_drop_from_index` (Import, Bearbeiten, Papierkorb, Wiederherstellen, endgültig Löschen, Rückgängig, Index-Abgleich). Fehler beim Schreiben stehen im Protokoll und in `/api/state` (`inhaltsverzeichnis`), das Programm läuft weiter. `LIES_MICH.txt` nennt die Seite in „KURZ GESAGT“. Tests `TestInhaltsverzeichnis0150` (10, darunter Chromium: Suche im erkannten Text, Korrespondenten-Filter, Sortieren, keine Anfrage außer `file:`), `TestInhaltsverzeichnisImProgramm0150` (4).
- Umbenannten Dokumentenordner erkennen (Entscheidung C, 15:14): Beim Öffnen merkt sich das Programm die Kennung (`konfig\archiv_id.json`, wird dabei bei Bedarf angelegt) in der neuen internen Einstellung `archiv_kennung`. Fehlt der Ordner beim Start, sucht `App.umbenannt_suchen` im Elternordner des alten Pfads (höchstens 400 Einträge) nach Ordnern mit derselben Kennung, ohne Sicherungskopien (`Babierlos-Sicherung`, `sicherung.json`); ersatzweise gilt die Kennung der letzten Sicherung. `/api/state` liefert `archiv_kandidaten` (Pfad, Zahl der Dokumente, letzte Änderung); das Willkommensfenster bietet „Diesen Ordner verwenden“ an (öffnet nur, legt nichts an), bei mehreren Treffern alle. Tests `TestUmbenennungErkennen0150` (6, davon einer im Chromium-Fenster).
### Behoben
- Hinweis auf gerettete Scans zu flüchtig (Windows-Fund 0.14.8, 17.11.2026 14:29): verschwand nach 34 s. Jetzt dauerhafter Balken `scanResteBanner()` (`#scanrestebanner`), solange in `Scans-nicht-importiert` etwas liegt; das Programm sieht den Ordner bei jeder Abfrage neu an (`App.scan_reste_info`, `/api/state` `scan_reste_ordner`). „Ausblenden“ (`POST /api/scan-reste/ausblenden`, interne Einstellung `scan_reste_ausgeblendet` = Prüfsumme des Inhalts) gilt bis neue Scans dazukommen. Systemprüfung: Hinweis und Zeile „Nicht übernommene Scans“ mit „Ordner öffnen“. Der einmalige Hinweis unten rechts entfällt. Tests `TestScanResteHinweis0150` (5, davon einer im Chromium-Fenster); `test_reste_werden_beim_start_gemeldet` prüft jetzt den Balken.
- Index-Balken zählte Löschmarken mit (Windows-Fund K1 0.14.9, 17.11.2026 15:43): „447 von 733“ bei 331 Dokumenten und 402 Löschmarken. `sync_index` übergeht `*.geloescht.json` (Konstante `LOESCHMARKE_ENDUNG`); in den Index kamen sie nie, das Protokoll nennt die Zahl der übergangenen Marken. Test `TestIndexZaehltKeineLoeschmarken0150` (gegen 0.14.9 rot: 5 statt 4).
### Geändert
- Einstellungen → Dokumentenordner (Wunsch Nutzer, D5 (7)): Hinweis als blauer Kasten (`note info`), fett „Ordner verschieben oder neuer PC?“, Satz „Bitte nicht einfach im Explorer verschieben oder umbenennen – erst lesen:“, Knöpfe „Anleitung: Umziehen“ und „Wo liegt was?“. Test `TestDokumentenordnerHinweisDeutlicher0150`.
- Handbuch: Abschnitt „Inhaltsverzeichnis.html“ (in „Ohne das Programm“, eigener Navigationseintrag), Tabelle „Wo liegt was?“, „Umziehen“ (Umbenennung wird erkannt), Scannen (Balken), Fehlersuche, Versionsliste.
- Versionsnummer überall auf 0.15.0, `TestVersion0149` wird `TestVersion0150`.

## 0.14.9 (17.11.2026)
Anlass: Funde aus der Windows-Kurzprüfung D5 mit 0.14.8 (17.11.2026 14:47–15:10) und Entscheidung des Nutzers vom 17.11.2026 15:14 (kleine Sammelfassung vor 0.15.0).
### Behoben
- `archiv_id()` legte bei fehlendem Dokumentenordner Ordner und eine neue Kennung an (Fund D5 (3), mittel): `SI.Dienst._lauf` rief `archiv_id(root)` vor der Prüfung in `sichern()` auf. Folge: Am alten Pfad entstand beim Beenden ein Ordner mit `konfig\archiv_id.json` und neuer Kennung; wer den echten Ordner später zurückschob und „Dateien ersetzen“ wählte, bekam die falsche Kennung (Sicherungskopie galt als fremd). Jetzt `SI.quelle_pruefen(root)` (Art „archiv“, legt nie etwas an) in `archiv_id`, in `sichern` und in `_lauf` vor `archiv_id`; `_fertig` fängt `SicherungsFehler`. `ziel-pruefen` meldet statt eines Absturzes „nicht erreichbar oder unvollständig“. Tests `TestQuelleFehlt0149` (gegen 0.14.8 rot).
- Beenden-Sicherung bei fehlender Quelle (Fund 14:47, niedrig): Die Meldung riet „Bitte das Ziel prüfen (USB-Stick eingesteckt?)“, obwohl der Dokumentenordner fehlte. `Dienst.ende_meldung` hat für Art „archiv“ einen eigenen Text („Dokumentenordner wurde nicht gefunden – verschoben oder umbenannt?“).
- „Noch keine Dokumente“ bei neuem Suchindex (Fund D5 (3) 14:54, mittel): Nach dem Öffnen eines Ordners mit neuem Index zeigte die Liste „Noch keine Dokumente“, die Liste lud nur dann neu, wenn die Oberfläche den Lauf als „läuft“ beobachtet hatte. Jetzt Hinweis `indexLeerHinweis()` mit Fortschritt (`#idxleer`); `/api/state` liefert den Zähler `index_fertig`, die Oberfläche lädt neu, sobald er sich seit dem letzten Laden der Liste geändert hat. Tests `TestIndexHinweis0149`, darunter zwei Chromium-Abläufe (gegen 0.14.8 rot).
- Satz in `babierlos_sicherung.py` („Der Ordner gibt es noch nicht“) → „Diesen Ordner gibt es noch nicht – er wird angelegt.“ (Fund D5 (4), niedrig).
### Neu
- Handbuch: Löschmarken (`.geloescht.json`) im Abschnitt „Ohne das Programm“ erklärt (die frühere Zahl „733“ waren 331 Dokumente und 402 Löschmarken); „Umziehen“ warnt deutlich vor dem Umbenennen im Explorer bei laufendem Programm; Hinweis zu „wird eingelesen“.
### Geändert
- Versionsnummer überall auf 0.14.9, `TestVersion0148` wird `TestVersion0149`.

## 0.14.8 (17.11.2026)
Anlass: Sammelfassung nach der Windows-Abnahme mit 0.14.7 (17.11.2026): Vormerkung „Umziehen“ (10:45), Funde „1. Woher?“ (D3) und Knopf-Satz (10:33), Fund Scan-Fenster (12:30). Beim Schreiben des Abschnitts „Umziehen“ zwei weitere Funde (Dokumentenordner fehlt beim Start; Zurückspielen einer fremden Kopie), vom Nutzer für 0.14.8 freigegeben. Dazu Wunsch des Nutzers: Eingangsordner und Wiederfinden ohne Programm im Handbuch erklären. Jeder Fund zuerst als fehlschlagender Test (gegen 0.14.7 rot).
### Behoben
- Scan-Fenster (Windows-Fund 12:30, mittel): Ein Klick neben das Fenster schloss es während des Scans; der Scan lief zu Ende, kam aber nie an. Die Seiten lagen unsichtbar in `staging\scan_<id>`, wurden nach einem Tag beim Start gelöscht (`ALTE_ORDNER_TAGE`), und die Sitzung belegte bis zum Neustart einen von drei Plätzen. Jetzt: (a) `openDialog` kennt `klickDaneben`; während des Scans schließt ein Klick daneben nicht. (b) Ausdrückliches Schließen (Kreuz, neuer Knopf „Im Hintergrund weiter“) meldet `POST /api/scan/hintergrund`; `/api/state` führt `scans` (Hintergrund-Sitzungen und alle fertigen Sitzungen); die Oberfläche öffnet danach Vorschau bzw. Übernahme selbst (`hintergrundPruefen`), auch nach dem Neuladen der Seite. Gescheiterte Hintergrund-Scans meldet sie; `POST /api/scan/erledigt` gibt den Platz frei und bewahrt Seiten auf. (c) Liegengebliebene Scan-Ordner verschiebt der Programmstart nach `Scans-nicht-importiert` (`SD.reste_retten`, Ruhefrist 120 s gegen einen laufenden Scan) und meldet sie einmal mit „Ordner öffnen“ (`scan_reste`); gelöscht werden nur Ordner ohne Bild. Gescheiterte oder leere Sitzungen belegen beim nächsten Scan keinen Platz mehr; deren Seiten werden aufbewahrt. Tests `TestScanFensterHintergrund0148` (8), `TestScanFensterOberflaeche0148` (5), Chromium-Ablauf `TestScanFensterChromium0148` (Klick daneben, „Im Hintergrund weiter“, Vorschau öffnet sich von selbst; gegen 0.14.7 rot); `test_alte_ordner_werden_aufgeraeumt` ersetzt durch `test_dienst_loescht_keine_alten_scan_ordner`.
- Dokumentenordner fehlt beim Start (Fund 17.11.2026, mittel): War der Ordner verschoben, umbenannt oder das Laufwerk nicht da, legte `startup` am alten Pfad still einen neuen, leeren Dokumentenordner an (neue Kennung, Importe landeten dort). Jetzt legt der Start nichts an, setzt `archiv_fehlt` und zeigt im Willkommensfenster „Dokumentenordner nicht gefunden“ mit Link auf „Umziehen“; „Erneut versuchen“ mit dem alten Pfad öffnet nur (`nur_oeffnen`). Anlegen bleibt bei ausdrücklicher Wahl eines neuen Ordners und bei `--archiv`. Tests `TestDokumentenordnerFehltBeimStart0148` (5, davon einer im Chromium-Fenster).
- Kopie zurückspielen (Fund 17.11.2026, mittel, Probelauf): Gehörte die Sicherungskopie zu einem anderen Dokumentenordner als dem geöffneten (neuer PC, Dokumentenordner verloren), lehnte das Programm sie ab („Sicherungskopie eines anderen Dokumentenordners“) – genau im Notfall. `ziel_aufloesen(fremd_erlaubt=True)` nur für das Zurückspielen (immer in einen neuen, leeren Ordner); die Vorprüfung im Fenster sagt es dazu. Sichern und Prüfen bleiben streng. Tests `TestZurueckspielenFremdeKennung0148` (4).
- „1. Woher?“ im Fenster „Kopie zurückspielen“ (Windows-Test D3, niedrig): zeigte das gespeicherte Ziel, die Zusammenfassung den Ordner aus dem Feld. Jetzt `woherText`: Prüfergebnis, sonst Feld (`siEffektiv`, wie `effektiver_ordner`), erst ohne Eingabe das gespeicherte Ziel. Tests `TestWoherZeigtFeld0148` (3, zwei davon mit Node.js).
- Satz „… klicken Sie auf den Knopf“ unter „Mit Windows starten“ stand auch, wenn der Knopf fehlte (vorübergehender Ordner, Windows-Test 10:33). Test `TestKnopfSatzVorlaeufig0148`.
### Neu
- Handbuch: Abschnitte „Wo liegt was?“ (Tabellen Dokumentenordner und Eingangsordner `_verarbeitet`/`_duplikate`/`_fehler`, Datenordner), „Ohne das Programm an Ihre Dokumente kommen“ und „Umziehen: neuer Dokumentenordner oder neuer PC“ (A selber PC, B neuer PC, Suchindex); Fehlersuche-Einträge; Scannen (Fenster schließen, Reste aufbewahren); Sicherungskopie (fremde Kopie zurückspielen).
- Einstellungen: Hinweis mit Link neben „Dokumentenordner“ (Umziehen, Wo liegt was?) und neben „Eingangsordner“ („Ein Briefkasten, nicht Ihr Archiv“). `LIES_MICH.txt` beginnt mit „KURZ GESAGT“ für das Wiederfinden ohne Programm (wird beim Öffnen erneuert). Tests `TestUmziehenUndWoLiegtWas0148` (6).
### Entfernt
- Handbuch: veralteter Satz „Der Abgleich der Dokumente zwischen zwei PCs ist für 0.3 geplant“ (Abgleich am 08.10.2026 gestrichen).
- `SD.ALTE_ORDNER_TAGE` und `Dienst._aufraeumen_alte` (löschten die einzige Kopie liegengebliebener Scans).
### Geändert
- `babierlos_bl.SCAN_RESTE` kommt aus `babierlos_scandienst.SCAN_RESTE` (ein Name für beide Stellen).
- `codepruefer_geprueft.json`: vorab 7 Einträge mit Begründung (2× pylint W0212 `K._retry` in `babierlos_scandienst.py`, 1× bandit B603 `node -e` im Test, 3× mypy misc für an die Testklasse gehängte Hilfen `dienst`/`warte`, 1× mypy assignment `_sync_playwright = None`) – 2300 Einträge. Ohne Fund im neuen Code: W0404, B101, ruff RUF012/TRY004/ISC004/SIM117 (ruff mit der aus der Abhakliste abgeleiteten Regelauswahl: 0 neue; pylint und bandit fehlen in der Arbeitsumgebung, W0212/B101/W0404 von Hand am Syntaxbaum geprüft).
- Versionsnummer überall auf 0.14.8, `TestVersion0147` wird `TestVersion0148`.

## 0.14.7 (16.11.2026)
Anlass: Windows-Abnahme der 0.14.5/0.14.6-Punkte (16.11.2026 20:27) und Prüfbericht zu 0.14.6 (20:02: 0 hoch, 0 mittel, 1 niedrig). Entscheidung des Nutzers (20:29/20:31): Anrede „Sie“, auch in den Starthilfen dieses Programms schon jetzt.
### Behoben
- Poka-Yoke zu C3-F4: Lief die EXE aus einem vorübergehenden Ordner (Windows-Test mit 7-Zip, `%TEMP%\7zO…`), bot „Mit Windows starten“ trotzdem den Knopf „Das laufende Programm eintragen“ an; ein Klick hätte den Temp-Pfad eingetragen. Jetzt fehlt der Knopf (`st.laeuft.vorlaeufig`), und `T.autostart_setzen(True, …)` lehnt einen vorübergehenden Ordner mit Erklärung ab; Ausschalten bleibt möglich. Tests `TestAutostartVorlaeufigVonHand0147` (3, vorher 2 rot).
- ruff ISC004 (Prüfbericht zu 0.14.6): Klammer um die verkettete Meldung in `TestPruefbericht0146`.
### Geändert
- Anrede „Sie“ durchgehend: Willkommensfenster, Fenster „Sicherungskopie“ (Erklärungen, Zurückspielen), Anzeige „Programm beendet“, Meldung beim Zurückspielen in den laufenden Dokumentenordner (`babierlos_sicherung.py`), Handbuch (eine Stelle), README (eine Stelle), `start_babierlos_bl.bat`, `LIES-MICH-ZUERST.txt`. Dabei „bis du es selbst löschst“ zu „bis Sie ihn selbst löschen“ berichtigt. Test `TestAnredeSie0147` (vorher rot). Die gemeinsame Startvorlage (Meta-Fehlstart) duzt noch – für andere Programme dort umstellen.
- Versionsnummer überall auf 0.14.7, `TestVersion0146` wird `TestVersion0147`.

## 0.14.6 (16.11.2026)
Anlass: Prüfbericht CodePruefer-BL 0.1.8 zu 0.14.5 (16.11.2026 19:44, gründlich): 0 hoch, 11 mittel, 6 niedrig. Programm verhält sich wie 0.14.5.
### Behoben
- ruff RUF012 (`babierlos_kern.py`): `Archive._KONFIG_LISTE` wird Modulkonstante `KONFIG_LISTEN`.
- ruff TRY004 (`babierlos_kern.py`, `load_themen`, `load_ansichten`): `TypeError` statt `ValueError` bei fehlender Liste (wird wie bisher im selben Block abgefangen und gemeldet).
- pylint W0404 (Testdatei, 3×): lokale `import urllib.error` entfernt – seit 0.14.5 oben in der Datei importiert.
- ruff RUF012 (Testdatei): `TestAutostartVorlaeufig0145.TEMP` als Tupel.
- Zufälliger Testfehler (gesehen im Gesamtlauf zu 0.14.6): `TestEingangMeldung070.pruefen` rechnete mit `time.monotonic() + 12`; knapp unter einer Zweierpotenz ist `(a + 12) - a` wegen Rundung kleiner als 12. Die Testhilfe rundet jetzt auf ganze Sekunden; neuer Test `test_zeitpunkt_knapp_unter_zweierpotenz` (mit der alten Hilfe rot). Das Programm ist nicht betroffen (es rechnet mit fortlaufender Zeit).
### Geändert
- `codepruefer_geprueft.json`: 8× pylint W0212 (Tests greifen gewollt auf `_row`, `_read_meta`, `_instance_request`, `_try_existing_instance` zu) und 2× bandit B101 (`assert a is not None` als Typeingrenzung im Test) mit Begründung eingetragen; dazu vorab 3× W0212 für die geänderte Testhilfe (`_em_zuletzt`) – 2293 Einträge. Lehre aus 0.14.5: Diese Meldungen waren absehbar, wurden aber nicht vorab eingetragen.
- Neu `TestPruefbericht0146`; Versionsnummer überall auf 0.14.6, `TestVersion0145` wird `TestVersion0146`.

## 0.14.5 (16.11.2026)
Anlass: 1.0-Abnahme, Abschnitte C2 (Formatzusage, Bericht `REVIEW_C2_Formatzusage_0.14.4.md`) und C3 (Update-Weg, Bericht `REVIEW_C3_Updateweg_0.14.4.md`). Entscheidung des Nutzers (16.11.2026 12:07): wie vorgeschlagen – C2 F1, F2, F3 (Warnhinweis), F5, F6 und Test „Archivformat 2 wird abgelehnt“; C3 F1, F2, F4; dazu der W0212-Eintrag aus dem Prüfbericht zu 0.14.4. C2-F4 (Musterordner 1.0) folgt mit 1.0.0, C3-F3 nach 1.0, C3-F5 nur als Regel (Versionsnummern dreiteilig). Jeder Fund zuerst als fehlschlagender Test.
### Behoben
- C2-F1 (mittel): Eine Dokument-JSON mit falschem Datentyp (z. B. `"text": null`) brach den ganzen Index-Abgleich ab („Index-Fehler“, Liste leer). Neu `Archive._typen_absichern` in `_normalize` (Text-, Seiten-, Original-, Herkunfts- und Seitenangaben; falscher Typ → Standardwert, Warnung „falscher Datentyp bei …“, Datei unverändert); `_upsert` berechnet erst alle Werte und schreibt dann, `sync_index` überspringt ein nicht verwendbares Dokument mit Warnung. Neu `_seitenangaben_pruefen`: Seitenangaben einer Versionsdatei werden wie die Angaben geprüft. Tests `TestTypenAbsichern0145` (4).
- C2-F2 (mittel): Unlesbare `themen.json`, `felder.json`, `ansichten.json`, `korrespondenten.json` wurden beim nächsten Speichern durch die verkürzte Liste ersetzt. Neu `_konfig_vor_ueberschreiben` (Kopie `<name>.json.unlesbar-<Zeit>`, gelingt sie nicht, wird nicht gespeichert) und `konfig_meldungen` (Zustand `konfig_meldungen`, roter Hinweis `#konfigbanner`). Tests `TestKonfigUnlesbar0145` (6).
- C2-F3 (mittel, Entscheidung E-C2-1): `konfig\einstellungen.json` vermerkt `zuletzt_mit` (Programmversion). Eine ältere Version wirft `OrdnerVonNeuererVersion`; Willkommensfenster mit Knopf „Trotzdem mit Version … öffnen“, Einstellungen und „Zurückgespielte Kopie verwenden“ fragen nach (`aelter_bestaetigt`, `archiv_aelter_ok`). Fassungen bis 0.14.4 kennen den Vermerk nicht. Tests `TestAeltereVersion0145` (4), Chromium-Test.
- C2-F5 (niedrig): `sicherung.json` mit neuerem `format` wird beim Sichern, Prüfen und Zurückspielen abgelehnt (`SicherungsFehler` Art „format“), auch im stillen Modus; ungültige Formatangabe gilt als beschädigt. Tests `TestSicherungFormat0145` (3).
- C2-F6 (niedrig): `LIES_MICH.txt` und Modulkopf nennen `korrespondenten.json` und `zuletzt_mit`; die Datei wird beim Öffnen erneuert, wenn sie fehlt oder abweicht. Tests `TestLiesMich0145` (3).
- C3-F1 (mittel): `beenden` stoppt jetzt zuerst Eingangs-Überwachung und Update-Dienst und setzt `App.beendet_sich`; die Schnittstelle nimmt dann nur noch Zustand und Lebenszeichen an (503 sonst), das Fenster zeigt „beendet sich“. Erst danach die Sicherung beim Beenden. Die Instanzdatei bleibt bis zum Ende (bis 0.14.4 zuerst entfernt, damit ein Neustart während der Sicherung startete – genau das führte zu zwei Instanzen). Ein neuer Start wartet, solange die alte Instanz „beendet sich“ meldet, bis `INSTANZ_SICHERUNG_MAX_S` (Sicherungsgrenze + 60 s) und zeigt einmal eine Windows-Meldung (`T.meldung`). Tests `TestBeendenReihenfolge0145` (2); `test_beenden_normal_mit_sicherung` und `test_beenden_bei_windows_ende_ohne_sicherung` auf die neue Reihenfolge angepasst.
- C3-F2 (mittel): Eine ältere Fassung beendete still eine laufende neuere. Jetzt bleibt die neuere; die ältere meldet sich über `POST /api/aelter_gestartet`, die neuere zeigt einen Hinweis am Symbol und im Fenster. Tests `TestNeuereFassungBleibt0145` (2).
- C3-F4 (niedrig): `autostart_nachziehen` stellt nicht mehr auf eine EXE unter `%TEMP%` (auch `…\Temp1_<Name>.zip\`) oder im Bauordner um; Hinweis „bitte entpacken“ im Fenster und unter „Mit Windows starten“. Neu `T.vorlaeufiger_ordner`, `befehl_beschreiben` liefert `vorlaeufig`. Tests `TestAutostartVorlaeufig0145` (5).
### Neu
- Test „Archivformat 2 wird abgelehnt“ (C2-F4, Teil für 0.14.5): klare Meldung, nichts angelegt, nichts geändert (`TestFormatAbgelehnt0145`).
### Geändert
- `codepruefer_geprueft.json`: W0212 an der in 0.14.4 geänderten Zeile `babierlos_gsinstall.py` (`K._subprocess_kwargs`) mit der bisherigen Begründung eingetragen (`TestPruefbericht0145`).
- Handbuch: Updates (Beenden und Ablösen, ältere Version), Fehlersuche (unlesbare Einstellungsdatei, Rückfrage ältere Version, Sicherungskopie aus neuerer Version, Start aus dem ZIP), Versionsliste.
- Versionsnummer in Kern, Startdateien, Bau-Skript, `version_info.txt`, Spec-Name, Werkzeug, README und Handbuch auf 0.14.5; `TestVersion0144` wird `TestVersion0145`.

## 0.14.4 (15.11.2026)
Anlass: Prüfbericht von CodePruefer-BL 0.1.8 zu 0.14.3 (Gründlich, 13:15): 8 hoch, 39 mittel, 11 niedrig. Alle „hoch“ (pylint E1101 in Testklassen) und alle echten Funde behoben; der Rest mit Begründung in `codepruefer_geprueft.json` (24 neue Einträge, Schlüssel mit `codepruefer_kern.Abhakliste` erzeugt).
### Behoben
- `App._zusatz_cache` im Konstruktor angelegt (pylint W0201).
- `subprocess.run` mit `check=False` bei PowerShell-Signaturprüfung und `taskkill` (pylint W1510, ruff PLW1510).
- `re.M` → `re.MULTILINE` (ruff FURB167); Ghostscript-Suche: eigene Liste `taugliche` statt Wiederverwendung von `gefunden` (mypy arg-type); Systemprüfung: Schleife über die eigene Komponentenliste (mypy attr-defined).
- Testdatei: Klassenattribut `app: Any = None` in `TestServer`, `TestOeffnenZiel070`, `TestEinmalCode0143`, `TestOeffnenMitMarkierung0143` (pylint E1101, mypy attr-defined); `HTTPError` mit echtem Header-Objekt; keine überflüssigen Lambdas, unbenutzte Parameter mit `_`; `zusatz_veraltet` per `mock.patch.object` statt Zuweisung; `app.archive` vor Gebrauch geprüft.
### Geändert
- Abgehakt mit Begründung: breite `except` (Zustand/Zweitstart dürfen nie scheitern), `os.startfile` auf die markierte Kopie, `subprocess` mit festem Pfad (bandit B603), `Handler.app`-Typhinweise, geliehene Testmethoden (mypy misc), Platzhalter-Schlüssel in Testdaten (bandit B105).
- Versionsnummer in Kern, Startdateien, Bau-Skript, `version_info.txt`, Spec-Name, README und Handbuch auf 0.14.4; `TestVersion0143` wird `TestVersion0144`.

## 0.14.3 (15.11.2026)
Anlass: 1.0-Abnahme, Abschnitt C4 – Review der Angriffsfläche gegen 0.14.2 (Bericht `REVIEW_C4_Angriffsflaeche_0.14.2.md`, 1 mittel, 4 niedrig), dazu die zwei bei der Windows-Abnahme von 0.14.2 vorgemerkten Anzeigefehler. Entscheidung des Nutzers (15.11.2026): wie vorgeschlagen; F4 nur melden, nicht sperren. Jeder Punkt zuerst als fehlschlagender Test.
### Behoben
- F1 (mittel): „Im Standardprogramm öffnen“ öffnete Originale und PDF direkt im Dokumentenordner. Dateien aus E-Mails und Uploads tragen keine Internet-Markierung; Word öffnete eine präparierte `.doc` daher ohne geschützte Ansicht. Neu: `App._markierte_kopie` (Datenordner `Geoeffnet\<Zeit>-<Zufall>\<Name>`, ältere als 2 Tage werden weggeräumt) und `internet_markierung` (`:Zone.Identifier`, `ZoneId=3`). Nebenwirkung: Änderungen im Fremdprogramm landen in der Kopie, der Beleg bleibt unverändert. Tests `TestOeffnenMitMarkierung0143` (2), `test_open_extern` angepasst.
- F2 (niedrig): `powershell`, `taskkill`, `tasklist` liefen ohne vollen Pfad; `shutil.which` sucht unter Windows auch im aktuellen Ordner. Neu `K.systembefehl` (`%SystemRoot%\System32\…`) und `K.programm_suchen` (nur absolute PATH-Ordner). Die gewollte Suche neben der EXE (tragbare Fassungen) bleibt. Tests `TestSystembefehle0143` (4, mit Wächtertest).
- F3 (niedrig): Die Startadresse trug den Sitzungsschlüssel (Browserverlauf, bis 0.14.2 bewusst hingenommen). Neu: Einmal-Code (`App.startcode`, 120 s, einmal einlösbar), `App.start_url`, Endpunkt `POST /api/startcode` für den zweiten Start (`zweitstart_url`, ältere laufende Fassung: wie bisher). Der Schlüssel selbst wird in der Adresse nicht mehr angenommen. Tests `TestEinmalCode0143` (6); Browser-Tests melden sich mit Einmal-Code an.
- F4 (niedrig): LibreOffice ohne Mindestfassung. Neu `K.lo_version` (version.ini/versionrc, sonst `soffice --version`, zwischengespeichert), `K.lo_zu_alt` (Mindeststand je Zweig: 26.2.6, 26.8.1 laut libreoffice.org/security, 15.11.2026), `K.tess_zu_alt` (Hauptversion 5). Systemprüfung: Status „Veraltet“ mit Schritten in einfacher Sprache und Knopf „Jetzt prüfen“; ruhiger Hinweis oben („Schritte anzeigen“, „Später“). Nur Meldung, keine Sperre. Tests `TestZusatzVersionen0143` (7), `TestOberflaecheChromium0143`.
- F5 (niedrig): Ghostscript-Installer: Herausgeber jetzt über das Feld `O=` (beginnt mit „Artifex“), Download nur aus `github.com/ArtifexSoftware/ghostpdl-downloads/releases/download/`. Tests `TestGsInstallStrenger0143` (2).
- Auftragszeile bei Texterkennung und PDF/A zeigte „→ <ID> (undefined S.)“ (`resLine`, seit 0.9). Tests `TestAuftragszeile0143` (3, in Node).
- Feld „Dokumentenordner“ zeigte nach einer abgelehnten Änderung den abgelehnten Pfad. Jetzt wieder den eingestellten Ordner. Tests `TestDokumentenordnerFeld0143`, Chromium-Test (Gegenprobe mit 0.14.2 rot).
### Geändert
- Handbuch: Dokument ansehen (Kopie, geschützte Ansicht), Office-Dateien (veraltetes LibreOffice), Sicherheit (Einmal-Code, Systemprogramme), Fehlersuche „Zugriff verweigert“, Versionsliste.
- `TestVersion0142` wird `TestVersion0143`.

## 0.14.2 (15.11.2026)
Anlass: Prüfbericht von CodePruefer-BL zu 0.14.1 (Gründlich): 2 Meldungen, beide in `test_babierlos_bl.py`.
### Behoben
- pylint W0404/W0621: `secrets_hex()` importierte `secrets` ein zweites Mal, nachdem 0.14.1 den Import oben in der Datei ergänzt hatte. Der zweite Import ist entfernt; Test `TestPruefbericht0141` sichert, dass es beim einen Import bleibt.
- Versionsnummer in Kern, Startdateien, Bau-Skript, `version_info.txt` (auch das Zahlenfeld), Spec-Name, README und Handbuch auf 0.14.2 gebracht.
- Das Programm ist gegenüber 0.14.1 unverändert (nur Testcode, Version, Dokumentation).

## 0.14.1 (15.11.2026)
Anlass: 1.0-Abnahme, Abschnitt C1 – Review der Datenverlust-Pfade gegen 0.14.0 (Bericht `REVIEW_C1_Datenverlust_0.14.0.md`, 5 Funde), dazu die zwei bei der Windows-Abnahme von 0.14.0 vorgemerkten Punkte. Entscheidung des Nutzers (15.11.2026): alles beheben. Jeder Fund zuerst als fehlschlagender Test, dann behoben.
### Behoben
- F1: Eingangsordner und Dokumentenordner (bzw. Ziel der Sicherungskopie) wurden nur geprüft, wenn der Eingangsordner selbst geändert wurde. Neu `App.ordner_konflikt`: Prüfung bei jedem Wechsel des Dokumentenordners (auch „Zurückgespielte Kopie als Dokumentenordner verwenden“ und Willkommensfenster, neu `App.archiv_einrichten` für `/api/setup`), beim Ziel der Sicherungskopie und zur Laufzeit in `InboxWatcher.tick` (Überwachung setzt aus, Meldung). Die Prüfung läuft jetzt vor dem Öffnen des neuen Dokumentenordners; bis 0.14.0 war er bei einem Fehler schon geöffnet. Tests `TestOrdnerKonflikt0141` (8).
- F2: Der Zwischenordner eines Imports wurde immer gelöscht – beim Scannen die einzige Kopie der Seiten. Neu: Scan-Aufträge (`opts["scan"]`, `_stage_commit(…, scan=True)`) verschieben ihn bei Fehler oder Abbruch nach `<Datenordner>\Scans-nicht-importiert\Scan <Zeit>`; der Auftrag zeigt einen Hinweis mit Knopf „Ordner öffnen“ (`open_folder("scans")`). Hochgeladene Dateien werden wie bisher aufgeräumt (die Datei liegt noch beim Nutzer). Tests `TestScanAufbewahren0141` (6).
- F3: „Texterkennung neu“ und „Nach PDF/A umwandeln“ ersetzten die PDF ohne früheren Stand. Neu: `_pdf_vor_ersetzen` + `_version_festhalten` mit PDF-Kopie (Anlass „Texterkennung erneut ausgeführt“ bzw. „In PDF/A umgewandelt“). Verwirft die Texterkennung die Seitenangaben (Seitenzahl passt nicht), steht das jetzt im Auftrag statt nur im Protokoll. Tests `TestVersionVorErsetzen0141` (3).
- F4: `seiten_bearbeiten` schrieb die Angaben erst nach dem Ersetzen der PDF außerhalb der Fehlerbehandlung; scheiterte das, passten PDF und Angaben nicht zusammen. Jetzt im `try`; bei Fehler kommen PDF und Angaben von vorher zurück, abgetrennte Teile werden entfernt. Test `TestSeitenTeilzustand0141`.
- F5: Absturz in `update_meta` zwischen Umbenennen und Löschen der alten Metadaten-Datei: der Abgleich meldete „ID … doppelt – ignoriert“ und behielt je nach Sortierung die falsche Datei. Neu `_doppelt_aufloesen` (gilt die Datei mit vorhandener PDF, dann die mit passendem Namen, dann die jüngere; die andere wird in `<Name>.doppelt-<Zeit>` umbenannt, nicht gelöscht) und `_pdf_wiederfinden` (PDF unter „…_<ID>.pdf“, beim Abgleich und beim Öffnen). Tests `TestDoppelteMetadaten0141` (3).
- Rückfrage „Endgültig löschen“ nannte die früheren Stände nicht (vorgemerkt 15.11.2026).
- Zähltext im Import-Fenster zählte csv/tsv (und Office) als „Bilder/PDF“; neu `ZUSAMMENFASSBAR` in `web/app.js` (wie `SUPPORTED_IMAGE_EXT` + `.pdf`). Tests `TestOberflaeche0141` (2).
### Geändert
- Handbuch: Eingangsordner (Prüfung), Scannen (aufbewahrte Seiten), Frühere Stände (auch vor Texterkennung/PDF/A), Fehlersuche (Überwachung ausgesetzt, aufbewahrte Scans), Grenzen, Versionsliste.
- `TestVersion0140` auf den Stand eines früheren Versionstests gebracht, neu `TestVersion0141`.

## 0.14.0 (14.11.2026)
Anlass: Abnahmeliste 1.0, Punkt A2 (Dokumentversionierung, Entscheidung des Nutzers 13.11.2026: Angaben und Seitenbearbeitung) und Punkt B4 (csv/tsv im Import-Fenster). Letzte neue Funktion vor dem Einfrieren für 1.0.
Entscheidungen des Nutzers (14.11.2026): Bei Angabenänderungen nur der Angaben-Stand (keine PDF-Kopie), Aufbewahrung einstellbar mit Standard 10, Oberfläche mit Liste, Ansehen und Zurücksetzen.
### Neu
- Frühere Stände: `Archive.versionen_liste`, `version_pdf_pfad`, `version_wiederherstellen`, `versionen_entfernen`; Ablage `versionen/<ID>/<Versions-ID>.json` (+ `.pdf` bei Seitenbearbeitung) im Dokumentenordner. Angelegt wird der Stand im Haken von `aufzeichnen` (jede aufgezeichnete Aktion, die Angaben oder PDF ändert); Papierkorb und Änderungszeit zählen nicht.
- Die Versions-ID zählt innerhalb einer Sekunde hoch (Sortierung nach Name bleibt stabil); gefunden im ersten Testlauf (zwei Stände in derselben Sekunde standen vertauscht).
- Schnittstelle: `GET /api/doc/<id>/versionen`, `GET /doc/<id>/version/<vid>/pdf`, `POST /api/doc/<id>/version/<vid>/restore` (über `aufzeichnen`: der heutige Stand wird selbst Version, „Rückgängig“ geht).
- Oberfläche: Knopf „Frühere Stände“ im Dokument, Dialog mit Liste, „PDF ansehen“, „Zurücksetzen“ (mit Rückfrage); Einstellungen → Allgemein → „Frühere Stände von Dokumenten“ (Einstellung `versionen_max`, 1–99, Standard 10).
- Beim Zurücksetzen wird die Versionsdatei geprüft (Typen, Datum, Prüfsumme der PDF); bei Fehlern wird nichts geändert.
- `purge` und `_entfernen_ohne_spur` löschen die Stände des Dokuments mit; `originale/` bleibt unberührt. Sicherungskopie und Zurückspielen nehmen den Ordner ohne Änderung mit (Test).
- Tests `TestVersionen0140` (14), `TestVersionenApi0140`, `TestVersionenOberflaeche0140` (Textprüfung), `TestVersionenOberflaecheChromium0140` (echtes Chrome), `TestVersion0140`.
### Behoben
- B4: `web/app.js` `SUPPORTED` kannte `csv`/`tsv` nicht; Dateiauswahl und Ziehen im Import-Fenster lehnten sie ab, obwohl der Hinweistext sie nennt. Test `TestImportFensterEndungen0140` (erst rot, dann grün) vergleicht die Endungen des Servers mit denen der Oberfläche.
### Geändert
- Format-Version bleibt 1 (zusätzlicher Ordner, ältere Programme ignorieren ihn). LIES_MICH.txt im Dokumentenordner nennt `versionen\`.
- `TestEinstellungenReiter053`: 19 statt 18 Abschnitte (neuer Abschnitt am Ende, Reiter „Allgemein“).
- Handbuch: neuer Abschnitt „Frühere Stände“, Format, Grenzen, Ausblick; Zusage zur Lesbarkeit (A5) in Handbuch und README.

## 0.13.6 (14.11.2026)
Anlass: Screenshot des Nutzers mit 0.13.5 – bei der KoSIT-Rechnung stand weiter „Betrag: 10.000,00 € · Betrag mit Euro-Zeichen“, die Fälligkeit dagegen „aus der E-Rechnung“. Ursache: `web/app.js` blendet einen Vorschlag aus, der schon im Feld steht; der richtige Betrag stand im Feld, also blieb nur der Text-Vorschlag dahinter. Mein Test zu 0.13.5 prüfte nur die Antwort des Servers, nicht die Anzeige.
Prüfbericht CodePruefer-BL zu 0.13.5 (Gründlich, 14.11.2026 10:02): 0 Funde.
### Geändert
- `Archive.feld_vorschlaege`: Liegen Rechnungsdaten vor, gibt es für Betrag bzw. Fälligkeit nur den Vorschlag „aus der E-Rechnung“, keine Text-Vorschläge daneben. Fehlt die Fälligkeit in den Rechnungsdaten, bleiben die Text-Vorschläge dafür.
- `testdaten/HERKUNFT.txt`: Herkunft von `02.01a-cvd_INVOICE_uncefact.xml` berichtigt (KoSIT-Testsuite, `src/test/technical-cases/cvd`, Apache 2.0, byte-gleich geprüft).
### Neu
- Tests `TestNurERechnungsVorschlag0136`; `TestVorschlagAusERechnung0135` angepasst (erst rot: 2, dann grün).
- Test `TestVorschlagOberflaecheChromium0136`: prüft die Anzeige im echten Chromium; gegen 0.13.5 zeigt er genau den Befund des Nutzers („Betrag: 10.000,00 € · Betrag mit Euro-Zeichen“), mit 0.13.6 grün.

## 0.13.5 (14.11.2026)
Anlass: Abnahme des XML-Imports (Nutzer 14.11.2026, KoSIT `02.01a-cvd_INVOICE_uncefact.xml`): Feld „Betrag“ richtig (12.829.687,50), aber „Aus dem Text vorgeschlagen: Betrag 10.000,00 €“. Ursache: `betrag_vorschlaege` liest die lesbare PDF; der Zahlbetrag liegt über der Grenze 10.000.000 (gegen Fehltreffer wie Kontonummern), übrig blieb die Zeile „Zuschlag: 10.000,00 EUR“. Wunsch des Nutzers: korrekt anzeigen.
### Geändert
- `Archive.feld_vorschlaege`: Hat ein Original lesbare Rechnungsdaten (reine XML oder PDF mit XML-Anhang, neue Methode `_erechnung_des_dokuments`), stehen Betrag und Fälligkeit daraus als erster Vorschlag („aus der E-Rechnung“), die Vorschläge aus dem Text danach (ohne Doppel). Gleiche Regeln wie beim Import (`ER.vorbelegung`): keine Vorschläge aus Gutschriften, Fremdwährung oder Betrag 0. Unlesbares Original stört nicht.
- Grenze 10.000.000 der Texterkennung bewusst unverändert.
### Neu
- Testdatei `testdaten/erechnung/02.01a-cvd_INVOICE_uncefact.xml` (KoSIT-Testrechnung; Herkunft in 0.13.6 geklärt, siehe HERKUNFT.txt), Tests `TestVorschlagAusERechnung0135` (erst rot: 2 von 5, dann grün).

## 0.13.4 (13.11.2026)
Anlass: Prüfbericht CodePruefer-BL zu 0.13.3 (Gründlich, 13.11.2026 20:12): Hoch 0, Mittel 0, Niedrig 1 – bandit B603 im Syntaxtest, obwohl in 0.13.3 eingetragen.
Ursache: Der Eintrag nannte die Meldung ohne den Zusatz „(Sicherheit der Erkennung: high)“, den CodePruefer-BL an jede bandit-Meldung hängt und mitvergleicht. Von Hand nachgebaut statt aus dem Bericht übernommen (Fehler von Claude).
### Behoben
- `codepruefer_geprueft.json`: Eintrag ersetzt (vollständige Meldung).
- Alle übrigen bandit-Einträge der Liste nachgesehen: vollständig, kein weiterer betroffen.
### Neu
- Test `TestAbhakliste0134`: jeder bandit-Eintrag der Liste trägt den Zusatz (erst rot, dann grün).

## 0.13.3 (13.11.2026)
Anlass: Prüfbericht CodePruefer-BL zu 0.13.2 (Gründlich, 13.11.2026 19:15): Hoch 0, Mittel 6, Niedrig 3 – alle in den neuen Tests von 0.13.2.
### Geändert (nur Testcode)
- `TestFilterDialog0132.test_javascript_syntax`: lokale Importe von `shutil`/`subprocess` entfernt (W0404, W0621, bandit B404 – die Module sind oben in der Datei importiert); `subprocess.run(..., check=False)` ausdrücklich (W1510, PLW1510; der Rückgabewert wird geprüft).
- `TestOberflaecheChromium0132`: Dokumentenordner vor Gebrauch auf `None` geprüft (mypy union-attr).
### Geprüft, nicht geändert
- bandit B603 (`subprocess.run` ohne Shell) im Syntaxtest: feste Befehlszeile (`node --check` auf die eigene `app.js`), keine fremde Eingabe – in der Abhakliste begründet.

## 0.13.2 (13.11.2026)
Anlass: zwei Rückmeldungen des Nutzers (13.11.2026): (1) Jahre, Korrespondenten, Dokumenttypen, Tags waren nach jedem Neustart wieder aufgeklappt; (2) im Fenster hinter „Felder“ fehlten Jahr und Korrespondent. Entscheidung des Nutzers: zusammen mit 0.13.2, Einfrieren (A1) dafür geöffnet.
Ursache (1): Der Zustand stand nur im Arbeitsspeicher der Seite (`S.open = {}`); Browserspeicher hilft nicht, weil die lokale Adresse bei jedem Start wechselt.
### Neu
- Einstellung `seite_zu` (kommagetrennte Abschnitte aus `SEITE_ABSCHNITTE`: ansichten, jahre, korr, typ, tag; geprüft, sortiert, ohne Doppel), gehört zu den Ansicht-Einstellungen (`EINST_ANSICHT`). `web/app.js`: `gruppeZu`/`gruppeUmschalten` lesen und speichern sie über `/api/settings` (wie `themen_offen`).
- Filter-Fenster („Filtern“): Auswahl für Jahr (auch „Ohne Datum“), Korrespondent, Dokumenttyp, Tag mit Anzahl; setzt dieselben Filter wie die Seitenleiste (je Gruppe ein Wert, UND-verknüpft); Sonderansichten werden dabei verlassen wie beim Klick in der Seitenleiste. Ein gewählter Wert ohne Treffer bleibt in der Liste sichtbar.
- Tests `TestSeitenleisteZu0132`, `TestFilterDialog0132` (inkl. `node --check`), `TestOberflaecheChromium0132` (echtes Chromium: Zuklappen, Neuladen, Filter setzen und lösen); erst rot gegen 0.13.1 (6 von 7), dann grün.
### Geändert
- Knopf über der Liste: „Felder“ → „Filter“, immer sichtbar (bisher nur mit eigenen Feldern). Ohne eigene Felder zeigt das Fenster einen Hinweis, wo man sie anlegt.
- „Alle Feldfilter entfernen“ → „Alle Filter entfernen“ (löst auch Jahr, Korrespondent, Typ, Tag).
- Handbuch (Seitenleiste, Eigene Felder → Filtern, Ausblick), README.
### Nicht geändert
- Mehrere Werte je Gruppe (z. B. zwei Jahre) – das Filtersystem kennt je Gruppe einen Wert; wäre ein Umbau in Server und Ansichten.
- Gemerkt wird nur auf/zu, nicht „Alle … anzeigen“ in langen Listen.

## 0.13.1 (13.11.2026)
Anlass: Prüfbericht CodePruefer-BL zu 0.13.0 (Gründlich, 13.11.2026 15:39): Hoch 0, Mittel 67, Niedrig 29.
### Geändert
- `babierlos_erechnung.wurzelname_kopf`: `re.DOTALL` statt `re.S` (FURB167; gleiche Wirkung).
- Tests 0.13.0: `Decimal(33)` statt `Decimal("33")` bei ganzen Zahlen (FURB157; gleiche Werte).
- `codepruefer_geprueft.json`: alle übrigen Funde geprüft und mit Begründung eingetragen – darunter erstmals die Meldungen zu `babierlos_msg.py` und `test_babierlos_msg.py` (seit 0.11.0 nicht eingetragen) und die mypy-Meldungen zu Testklassen, die Hilfsmethoden anderer Testklassen mitbenutzen.
### Geprüft, nicht geändert
- `babierlos_msg.py` Zeile 581 (mypy union-attr, `html.replace` bei möglichem `None`): Fehlalarm. `_Knoten.binaer` liefert nur `bytes` oder `None`; bei `bytes` wird `html` immer gesetzt (notfalls mit `cp1252`/`replace`), bei `None` wird die Zeile nicht erreicht.
- Breites `except Exception` in `details_lesen`: gewollt (fremde Datei; lieber keine Einzelheiten als ein Absturz), wie in `xml_lesen`.

## 0.13.0 (13.11.2026)
Anlass: Abnahmeliste 1.0, Punkt A3. Entscheidung des Nutzers (13.11.2026): reine XRechnung annehmen, XML als Original behalten, lesbare PDF **mit Positionen**. Vorprüfung: Der Leser kannte bis 0.12.4 nur Kopf und Summen; eine `.xml` wurde mit „Dateityp nicht unterstützt“ übersprungen.
### Neu
- `babierlos_erechnung.details_lesen`: Positionen (Bezeichnung, Beschreibung, Artikelnummer, Menge, Einheit, Einzelpreis, Nettobetrag, Steuerart/-satz), Steueraufschlüsselung, Zu-/Abschläge auf Belegebene, alle Summen, Zahlungsangaben (Art, IBAN, BIC, Kontoinhaber, Lastschriftkonto, Verwendungszweck, Bedingungen), Verkäufer und Käufer mit Anschrift, USt-IdNr., Steuernummer und Kontakt, Bestellnummer, Käuferreferenz, Lieferdatum, Leistungszeitraum, Hinweise, Namen eingebetteter Anlagen. Für CII (XRechnung, ZUGFeRD 2.x/Factur-X) und UBL. Bei abweichender Steuerwährung zählt der Betrag in Rechnungswährung. Höchstens 2000 Positionen (Hinweis auf den Rest), Texte gekürzt.
- `babierlos_erechnung.darstellung`: Textzeilen der lesbaren PDF (deutsche Zahlen, Einheitencodes und Steuerarten im Klartext, IBAN in Vierergruppen).
- `babierlos_erechnung.wurzelname_kopf` / `sieht_nach_erechnung_aus`: Vorprüfung am Dateianfang (64 KB), ohne zu parsen.
- `babierlos_kern`: `.xml` in `SUPPORTED_EXT` (`XML_EXT`); `Archive._xml_rechnung_pdf` erzeugt die PDF über `text_zu_pdf`, die XML wird wie jede Quelldatei unverändert als Original gespeichert. Vorbelegung, Rechnungsdatum, Aussteller, Rechnungsnummer wie bei der PDF mit XML-Anhang. Titel „Rechnung <Nummer> – <Aussteller>“, wenn kein Titel vorgegeben ist (Mail: Betreff bleibt).
- Neue Ausnahme `Uebersprungen` (Unterklasse von `ImportProblem`): XML ohne lesbare E-Rechnung, UBL-Gutschrift (`CreditNote`) und XML über 30 MB ergeben Status „übersprungen“ statt „Fehler“, auch als Mail-Anhang.
- `is_importable`: `.xml` nur, wenn der Dateianfang wie eine E-Rechnung aussieht (Ordnerimport, Eingangsordner).
- Mail-Anhänge ohne Dateinamen mit Inhaltstyp `application/xml` / `text/xml` werden als `.xml` erkannt.
- `web/app.js`: `.xml` im Import-Fenster (Auswahl, Ziehen), keine Neu-Erkennung (OCR) für solche Dokumente, Hinweistext.
- Testdaten: vier weitere Dateien aus der KoSIT-Testsuite (`02.01a` UBL und CII, `01.13a` UBL, `03.01a` CII), Herkunft in `testdaten/HERKUNFT.txt`.
- Tests: `TestXmlLeserDetails0130`, `TestXmlImport0130`, `TestVersion0130` (erst rot gegen 0.12.4: 20 von 20 fehlgeschlagen, dann grün). Zusätzlich gegen alle 72 XML-Dateien der KoSIT-Testsuite geprüft (ohne sie ins Paket zu nehmen): alle gelesen, Summe der Positionen gleich `LineTotalAmount`; UBL- und CII-Fassung derselben Fälle ergeben dieselbe Darstellung bis auf Unterschiede in den Testdaten selbst.
### Geändert
- `xml_lesen(daten, max_bytes=…)`: Sicherheitsprüfung in `_wurzel` herausgezogen (unverändert: keine DTD/Entitäten, nur UTF-8); eigenständige XML-Dateien dürfen 30 MB groß sein (PDF-Anhänge weiter 5 MB).
- Meldung „E-Rechnung erkannt …“ nennt bei XML „aus der XML-Rechnung“ statt „aus den Rechnungsdaten in der PDF“.
- Handbuch (Abschnitt „Reine E-Rechnung als XML“, Unterstützte Formate, Grenzen, Ausblick), README.
### Nicht geändert (begründet)
- Keine gestaltete Rechnungsansicht (amtliche Visualisierung der KoSIT) – Mindestfassung laut A3, Thema für 1.x.
- Eingebettete Anlagen werden nicht ausgepackt, nur genannt (bleiben in der XML).
- UBL-Gutschriften (`CreditNote`) werden nicht gelesen; ZUGFeRD-1-XML ohne Positionen.
- Keine Prüfung auf Gültigkeit (Schema/Schematron).
- In `web/app.js` fehlen `csv`/`tsv` in der Liste `SUPPORTED`, obwohl der Hinweistext sie nennt – vorgefunden, nicht Teil dieser Version, nicht geändert.

## 0.12.4 (12.11.2026)
Anlass: Zwei Rechnungen eines Händlers (Betrag jeweils unter „Endbetrag“) wurden nur vorgeschlagen, nicht eingetragen. Mit dem echten Text ausgewertet: Über dem Betrag steht der Spaltenkopf „+ MwSt.Betrag MwSt-Schlüssel Satz = Summen Endbetrag“. Das Wort „MwSt“ aus einer anderen Spalte zog „Endbetrag“ von 100 auf 83 Punkte, die Schwelle zum Eintragen liegt bei 100.
### Geändert
- `betrag_vorschlaege`: Stammt die Bezeichnung aus der Zeile über dem Betrag und enthält sie ein starkes Stichwort (ab 95 Punkte, z. B. „Endbetrag“), zählen für die Abwertung nur Wörter ab diesem Stichwort. Was davor steht, sind andere Spalten. „Endbetrag netto“ und „Endbetrag zzgl. MwSt“ werten weiter ab. Mit dem echten Text danach 118 Punkte, eindeutig.
- Tests: `TestSummenkopf0124` (anonymisierte Rechnung mit Spaltenkopf, Gegenprobe „Endbetrag netto/zzgl. MwSt“); Handbuch, README.
### Nicht geändert (begründet)
- Die Schwelle (100 Punkte, Abstand 25) bleibt.
- Die Herkunfts-Bedingung der Regel (0.12.0) hat mit Betrag und Datum nichts zu tun; sie wirkt nur auf Typ, Korrespondent und Tags.

## 0.12.3 (12.11.2026)
Anlass: Bei einer Rechnung mit der Zeile „Gesamt-Brutto 119,00 EUR“ wurde der Betrag nur vorgeschlagen, nicht eingetragen. Der Nutzer vermutete einen Zusammenhang mit der Herkunfts-Bedingung der Regel „Rechnung“ (0.12.0). Mit den echten Funktionen auf dem Rechnungstext geprüft: kein Zusammenhang; die Betragserkennung liest nur den Text. Ursache: `gesamt\s+brutto` kannte den Bindestrich nicht, „Gesamt-Brutto“ zählte nur als „Gesamt“ (70 Punkte) – bester Betrag 111, zweitbester (Zwischensumme 112,10) 89, Abstand 22 statt mindestens 25.
### Geändert
- `_BETRAG_PLUS`: `gesamt\s*-?\s*brutto` (90 Punkte). Mit dem echten Rechnungstext danach 119,00 € mit 131 Punkten gegen 89: eindeutig.
- Tests: `TestGesamtBrutto0123` (anonymisierte Beispielrechnung, vier Schreibweisen); Handbuch, README.
### Nicht geändert (begründet)
- Der Korrespondent-Vorschlag „PayPal“ (steht im Text als Zahlungsmethode) bleibt ein Vorschlag ohne Eintrag; die App kennt den Absender „S + S …“ nicht und rät ihn nicht.
- Die Schwelle (100 Punkte, Abstand 25) bleibt unverändert.

## 0.12.2 (12.11.2026)
Anlass: Eine Datei aus dem Eingangsordner wurde als Duplikat nach `_duplikate` verschoben, ohne dass der Nutzer es mitbekam (Meldung nur im Fenster „Aufträge“; im offenen Fenster nur „1 Datei war schon im Dokumentenordner“ ohne Namen; mit geschlossenem Fenster ohne Details). Forderung des Nutzers: so etwas muss transparent sein.
### Geändert
- `babierlos_bl.py`: `Job.duplikate` (höchstens 5 Einträge Name + Meldung), in `to_dict` als `duplikate`; `eingang_auftrag_fertig` sammelt bis zu 3 für die Sammelmeldung; `eingang_meldung_text` hängt „Datei – Bereits vorhanden: Titel“ an (auf 120 Zeichen gekürzt, nur bei Duplikaten).
- `web/app.js` (`eingangHinweis`): dieselben Angaben im Hinweis des offenen Fensters, 20 s statt 12 s sichtbar, Rückgabefeld `ms`.
- Tests: `TestDuplikatMeldung0122`, `TestDuplikatHinweisOberflaeche0122`; Handbuch, README.
- Prüfbericht CodePruefer-BL zu 0.12.2 (0 hoch, 52 mittel, 29 niedrig): kein Fund in `babierlos_kern.py`, `babierlos_bl.py`, `web/app.js`. Ein Fund in den neuen Tests behoben (ungenutzte Variable `titel` → `_titel`); übrige Funde unverändert aus 0.12.1 (`babierlos_msg.py`, ältere Tests).
### Nicht geändert (begründet)
- Die Dublettenprüfung selbst (Prüfsumme SHA-256, auch Dokumente im Papierkorb zählen als vorhanden); im Nachbau Import → Papierkorb → endgültig löschen → erneuter Import geprüft: danach wird neu importiert.

## 0.12.1 (12.11.2026)
Anlass: Aus einer Rechnung eines Onlinehändlers erkannte die App weder Datum noch Betrag (Meldung des Nutzers). Ursachen, mit den echten Funktionen bestätigt: Das Datum stand als `15-10-2025` (Bindestriche), und es gab kein „Gesamtbetrag“; die Endsumme stand nur in einer Zeile „Zwischensumme Netto … €“, die das Stichwort „Zwischensumme“ abwertet.
### Geändert
- `find_date`: neues Muster `_RE_DMY_BINDESTRICH` (TT-MM-JJJJ, nur vierstelliges Jahr 19xx/20xx, ohne Anschluss an weitere Ziffern oder Bindestriche; ISO JJJJ-MM-TT unverändert).
- `betrag_vorschlaege`: neue Hilfsfunktion `_betrag_positionssummen`; ein Betrag, der der Summe der Betragszeilen (letzter Euro-Betrag je Zeile, mindestens zwei, höchstens 30 Zeilen zurück) direkt darüber entspricht, bekommt `POSITIONSSUMME_PUNKTE` (100), Grund „Summe der Positionen“. Nur, wenn kein anderer Betrag ähnlich stark (≥ 90 Punkte) bewertet ist; sonst entscheidet das Schlüsselwort (z. B. „Gesamtbetrag“).
- Tests: `TestRechnungOhneGesamtbetrag0121` (anonymisierte Beispielrechnung); Handbuch, README.
- Prüfbericht CodePruefer-BL zu 0.12.1 (0 hoch, 54 mittel, 28 niedrig): einziger Fund in neuem Code: mypy `assignment` in `betrag_vorschlaege` (Name `pos` war schon ein Zeilenzähler) – Variable in `pos_summe` umbenannt, Verhalten unverändert. Übrige Funde stehen in `babierlos_msg.py`, `test_babierlos_msg.py` und älteren Tests (unverändert seit 0.12.0, Stil/Typhinweise).
### Nicht geändert (begründet)
- Fälligkeitserkennung kennt die Bindestrich-Form weiterhin nicht (Fälligkeit wird nur zusammen mit einem eindeutigen Betrag gesucht; ohne Beleg aus einer echten Rechnung nicht erweitert).
- Die Mengenzeile (`7,500` kg) wird nicht als Betrag gelesen (drei Nachkommastellen).

## 0.12.0 (12.11.2026)
Anlass: Entscheidung des Nutzers vom 11./12.11.2026 für „Regeln mit Augenkontrolle“ (Variante B): Regeln bleiben Vorschläge beim Import und auf Klick; keine Workflow-Engine, nichts im Hintergrund. Umfang: `Werkzeuge\Regel-Ausbau-0.12\UMFANG_0.12.md`.
### Neu
- **Herkunft je Regel** (`quelle`, Einzelwahl aus `QUELLEN`: Datei, Scanner, Foto, E-Mail, Ordner; leer = alle). `validate_rules` lehnt Unbekanntes mit Klartext ab und schreibt das Feld nur, wenn es gesetzt ist (alte `regeln.json` bleibt lesbar). `Rules.suggest(text, filename, quelle)`: eine Regel mit Herkunft gilt nur bei gleicher Herkunft, ohne Angabe nie. Import und „Regeln anwenden“ übergeben die Herkunft des Dokuments. Die Trefferzahl im Regeldialog zählt nur Dokumente dieser Herkunft.
- **`tags_auto`:** Tags, die eine Regel gesetzt hat, tragen die Marke „automatisch – bitte prüfen“ bis zum Speichern; eigene und aus Datei/Mail übernommene Tags bleiben unmarkiert. `update_meta` entfernt die Marke, sobald Tags mitgespeichert werden (nicht bei „behalten“, z. B. Umbenennen). Zusammenfügen vereinigt die Marken (nur für Tags, die das neue Dokument hat). Das Themen-Lernen überspringt Dokumente mit `tags_auto`.
- **`regeln_treffer`:** Namen der Regeln, die beim Import (und bei „Regeln anwenden“) gegriffen haben (höchstens 10, je höchstens 60 Zeichen), im Dokument als „Regeln beim Import: …“.
- Regeldialog: Spalte „Herkunft“ (Auswahlfeld), Hinweis „Nur Vorschläge“. `/api/regeln` liefert `quellen`.
- Tests: `TestRegelnHerkunft0120` und weitere; Handbuch, README.
- Prüfbericht CodePruefer-BL zu 0.12.0 (0 hoch, 51 mittel, 29 niedrig): kein Fund in `babierlos_kern.py` und `web/app.js`. Aus den neuen Tests behoben: RUF012 (veränderbares Klassenattribut). Nicht geändert, begründet: 3 mypy-Hinweise „Invalid self argument“ (`jpost`/`jget` aus `TestServer` geliehen, gleiches Muster wie die älteren Server-Tests) und 6 pylint W0212 (die Tests lesen `_row`, `_read_meta`, `_normalize` absichtlich, um die gespeicherte JSON-Datei zu prüfen). Alle übrigen Funde unverändert aus früheren Versionen.
### Nicht geändert (begründet)
- Regel-Reihenfolge und Wirkung (erste passende Regel für Korrespondent/Typ, Tags aller) unverändert; keine neuen Aktionen für Felder, Fälligkeit, Erinnerung.
- Mehrfachwahl der Herkunft: nicht eingebaut (Einzelwahl genügt; zwei Regeln mit gleichem Inhalt gehen für zwei Herkünfte).
- Ein Wechsel auf eine ältere Version lässt die Herkunft beim Lesen weg (Regel würde breiter): im Handbuch vermerkt.

## 0.11.3 (11.11.2026)
Anlass: Beim Import von `.eml` und `.msg` wurde eine als Datei eingebettete Nachricht (message/rfc822) still übergangen; nur ihre Anhänge kamen mit. Das widerspricht dem Grundsatz „nie still übergehen“ (seit 0.2.35).
### Geändert
- `babierlos_kern.py` (`_import_eml`): Jede eingebettete Nachricht erscheint als Ergebniseintrag mit Status „übersprungen“ (Name: Dateiname, sonst Betreff) und dem Hinweis, sie als eigene Datei zu speichern und einzeln zu importieren. „Übersprungen“ statt „Fehler“, damit ein sonst erfolgreicher Import nicht als Fehler zählt und eine Quelldatei im Eingangsordner nicht nach `_fehler` wandert.
- Besteht die Mail nur aus der eingebetteten Nachricht ohne eigenen Text und ohne Anhang, kommt ein Fehler mit genau diesem Grund (vorher die allgemeine Meldung „weder Anhänge noch Text“).
- Handbuch (Dateiformate, „Ausblick“) und README nennen das Verhalten. Berichtigung: Der Ausblick-Eintrag „Prüfbericht zu 0.11.0“ trug fälschlich die Nummer 0.11.2, richtig ist 0.11.1.
### Neu
- Tests: `TestEingebetteteMail0113` (5 Tests, `.eml`) und ein Test in `test_babierlos_msg.py` (`.msg`); ein bestehender `.msg`-Test erwartet jetzt auch den Eintrag „übersprungen“.
### Prüfbericht CodePruefer-BL zu 0.11.3 (0 hoch, 44 mittel, 31 niedrig)
- Aus den eigenen neuen Tests behoben: unbenutztes Argument `nur_eingebettet`, Ausdruck ohne Zuweisung (`if`/`else`), drei Stellen mit `next(...)` statt `[0]`. Der Programmcode (`babierlos_kern.py`) hat keinen Fund.
- Nicht geändert: alle übrigen Funde stehen unverändert aus 0.11.1 bzw. 0.10.32 an (Stilregeln und mypy-Hinweise in `babierlos_msg.py` und in den geliehenen Testmethoden). Ein `union-attr` in `babierlos_msg.py` Zeile 581 (`html` kann nur bei einem Wert ohne Bytes `None` sein; `binaer()` liefert Bytes): kein Fehler im Betrieb, Leser nicht angefasst.
### Nicht geändert (begründet)
- Der Text der eingebetteten Nachricht wird weiterhin nicht selbst archiviert (Entscheidung offen, größerer Eingriff).
- Eine zu tief verschachtelte oder unlesbare eingebettete Nachricht im `.msg`-Leser (`babierlos_msg.py`) wird weiterhin ohne Meldung weggelassen; offen für eine spätere Version.

## 0.11.2 (11.11.2026)
Anlass: Der Autor hat am 10.11.2026 die Sicherung auf USB-Platte, USB-Stick und ein NAS-Netzlaufwerk selbst geprüft; README und Handbuch nannten diese Wege noch als ungeprüft.
### Geändert
- README und Handbuch (Beta-Stand und Abschnitt „Grenzen“): Praxistest des Autors (Version 0.10.31, eigener PC) eingetragen: Sicherung, Prüfen und Zurückspielen auf USB-Platte, USB-Stick und ein NAS per UNC-Pfad bestanden; Stick abgezogen: klare Fehlermeldung, nach dem Wiederanstecken nur neue Dateien kopiert. Weiter ungeprüft und benannt: echter Netzausfall, Abbruch mitten im Kopieren, USB-Stick mit anderem Laufwerksbuchstaben, als Laufwerksbuchstabe verbundenes Netzlaufwerk, fremde Rechner, HEIC von echten Handys, andere Windows-Editionen.
- Handbuch „Ausblick“: Eintrag zu 0.11.2.
### Neu
- Test `TestBetaHinweisUsbNetz0112` (3 Tests): README und Handbuch nennen USB/Netzlaufwerk nicht mehr pauschal als ungeprüft, nennen den Praxistest und die offenen Fälle.
### Nicht geändert (begründet)
- Programmverhalten und Programmtexte: Der Dialogtext `SELBSTBESCHREIBUNG` enthält keinen Satz zu USB oder Netzlaufwerk.
- Hinweise in der Sicherungsoberfläche (Laufwerksbuchstabe des USB-Sticks, BitLocker): unverändert, sie behaupten nichts Ungeprüftes.

## 0.11.1 (11.11.2026)
Anlass: Prüfbericht CodePruefer-BL zu 0.11.0 (0 hoch, 73 mittel, 43 niedrig) und Praxistest des Autors an echten Outlook-Mails.
### Geändert
- `babierlos_msg.py`: unbenutzte Variablen entfernt, überflüssiges `except MsgFehler: raise` entfernt, Fehlerkette mit `raise … from` (auch im Kern beim Aufruf), Typangaben ergänzt, Absicherung bei der RTF-Auswertung. Verhalten unverändert.
- `test_babierlos_msg.py`: doppelter Import und Schattenwurf der Hilfsnamen (`a`, `b`, `u` → `ansi`, `strom`, `uni`) beseitigt, unbenutzte Variablen entfernt; `test_babierlos_bl.py`: unbenutzte Variablen in den Tests aus 0.10.32.
- Handbuch und README nennen den Prüfstand genau: bestätigt an einer Antwort mit zitiertem Verlauf und einer Rich-Text-Mail; Mail mit Anhang und eingebettete Nachricht nicht an echten Mails geprüft. Berichtigung zu 0.11.0: Bei einer als Datei eingebetteten Nachricht werden nur ihre Anhänge archiviert, ihr Text nicht (wie bei `.eml`); die Angabe „eingebettete Nachrichten“ war zu weit gefasst.
### Neu
- Tests: Antwort mit zitiertem Verlauf (Suche findet Text der älteren Mails), eingebettete Nachricht mit Anhang (22 `.msg`-Tests).
### Nicht geändert (begründet)
- Stilmeldungen (UP031, UP017, UP009, SIM114, FURB167) und mypy-Meldungen zu den geliehenen Testmethoden aus 0.10.32 sowie bandit B311 im Test (Zufall mit festem Startwert): kein Fehler, Verhalten richtig.

## 0.11.0 (10.11.2026)
Anlass: Outlook-Nachrichten (`.msg`) waren bis 0.10.32 nicht importierbar; Outlook ist für den Anwender Pflicht.
### Neu
- `babierlos_msg.py`: eigener Leser für `.msg` (Compound File, MAPI-Eigenschaften), nur Standardbibliothek. Liest Betreff, Absender, Empfänger (An/Cc), Datum, Text (einfach, HTML, Outlook-RTF), Anhänge (auch Inline-Bilder) und eingebettete Nachrichten; liefert eine `email.message.EmailMessage`, die der bestehende `.eml`-Import unverändert verarbeitet (`_import_eml(..., msg=...)`).
- Schutz vor Fremddateien: Größen- und Zahlengrenzen, Schleifenprüfung der Sektorketten, Längenangaben gegen die Dateigröße begrenzt, nur `MsgFehler` mit deutschem Text nach außen.
- Verschlüsselte/signierte Mails, Termine und Aufgaben: klare Meldung statt Fehler.
- Tests `test_babierlos_msg.py` (20 Tests): selbst gebaute `.msg` (Schreiber im Test), Zufallsfehler, Schleifen, abgeschnittene Dateien, RTF-Entpackung, Import bis ins Archiv; optional echte Dateien über `BABIERLOS_MSG_BEISPIELE`.
### Geändert
- `.msg` in Dateiauswahl, Eingangsordner, Mail-Erkennung beim Prüfen (Quellpfad) und Hinweistexten; Handbuch, README, Version auf 0.11.0 (Spec `babierlos_bl_v0_11_0.spec`).
### Unverändert
- Alle übrigen Funktionen, Beta-Hinweis. Nicht an Mails aus dem eigenen Outlook des Autors geprüft.

## 0.10.32 (10.11.2026)
Anlass: Praxistest am 10.11.2026 (Sicherung auf USB-Stick, USB-Platte und NAS). Zwei Stellen im Fenster „Sicherungskopie“ waren für Anwender irreführend. Beide Befunde stammen aus dem Quelltext von 0.10.31 (`starte()` in `web/app.js`, Status in `babierlos_sicherung.py`).
### Geändert
- „Sicherungskopie prüfen“ und „Kopie zurückspielen“ speichern das eingegebene Ziel nicht mehr. Bis 0.10.31 rief `starte()` vor allen drei Aktionen `speichern(true)` auf; dadurch blieb ein zum Test eingetragenes Ziel still gespeichert, und die Vorprüfung beim Zurückspielen zeigte das gespeicherte statt des eingetragenen Ziels als Quelle. Jetzt speichert nur „Sichern“. Prüfen und Zurückspielen bekommen das Ziel aus dem Feld mit (neues Feld `ordner` bei `/api/sicherung/start`, `quelle` bei `/api/sicherung/wh-ziel-pruefen`, Parameter `ziel_vorgabe` in `Dienst.starten`). „Sichern“ verwendet unverändert immer das gespeicherte Ziel; Zeitplan und automatische Sicherungen sind unberührt.
- Status nach einem Zielwechsel: Statt „Bisher keine erfolgreiche Sicherung“ (rot) bzw. „noch keine“ steht „Für dieses Ziel wurde noch nicht gesichert“ mit Zeit und Ziel der letzten Sicherung. Das rote „Bisher keine erfolgreiche Sicherung.“ bleibt für den Fall, dass noch nie gesichert wurde. Neues Feld `frueheres_ziel` in `/api/sicherung`.
- Im Sicherungsfenster und im Handbuch erklärt ein Satz, welchen Ordner Prüfen und Zurückspielen benutzen.
- Version in Programm, Bau-Skripten, Spec (`babierlos_bl_v0_10_32.spec`), Handbuch, Versionsangaben und Doku auf 0.10.32.
### Neu
- Tests `TestSicherungZielAusFenster01032` und `TestSicherungServerZielAusFenster01032` (9 Tests).
### Unverändert
- Sicherung, Prüfsummen, Zeitplan, Wiederherstellung selbst, Dateiformate.
### Offen
- Dass das Zurückspielen vom NAS die gespeicherten Einstellungen nicht mehr verändert, ist nur mit den Tests und am Quelltext belegt, nicht an der gebauten EXE unter Windows.

## 0.10.31 (08.11.2026)
Anlass: Die tägliche Recherche meldete einen Debian-Befund zu Ghostscript 10.08.0. Prüfung am 08.11.2026 (Debian-Sicherheitstracker, Artifex-CVE-Liste, Red Hat, Aufrufweg im Code): Die Aussage der Fassungen 0.9.15 bis 0.10.30, die Korrekturen zu CVE-2026-101258 lägen erst in 10.09.0, ist nicht belegt.
### Geändert
- Nur Text: Handbuch (Abschnitt „Stand der Sicherheitslage“, Ausblick) und Kommentar bei `GS_MINDEST` berichtigt. Der Debian-Tracker nennt für CVE-2026-101258 die Korrekturen (Ghostscript-Bugs 709461 und 709462) im Quelltext von ghostpdl-10.08.0. Die Artifex-CVE-Liste führt die Kennung nicht; der Quelltext wurde nicht selbst geprüft.
- Neuer Hinweis: Eine Vorabfassung (Release Candidate) meldet ebenfalls „10.08.0“ und war bei CVE-2026-39919 noch verwundbar; nur die fertige Fassung installieren.
- Neue Tests `TestGsLageHandbuch01031` (zuerst rot gegen den alten Text, dann grün).
- Version in Programm, Bau-Skripten, Spec (`babierlos_bl_v0_10_31.spec`), Handbuch, Versionsangaben und Doku auf 0.10.31.
### Unverändert
- Programmverhalten. `GS_MINDEST` bleibt 10.08.0. Ghostscript bekommt weiter nur PDF-Dateien (`pdfa_umwandeln`, mit `-dSAFER`); einen Import von PostScript oder EPS gibt es nicht.
### Offen
- Ob eine präparierte PDF CVE-2026-101258 auslösen kann (Shading Typ 5 ist ein PDF-Merkmal), ist nicht belegt.
- Auf Debian zählt der Paketstand der Distribution, nicht die Upstream-Nummer (Bookworm und Trixie ohne Security-Update sind laut Tracker verwundbar). Relevant erst bei einer Linux-Fassung.
- Nicht unter Windows geprüft; Verhalten unverändert.

## 0.10.30 (07.11.2026)
Anlass: Die Website liefert die EXE nur als `…exe.zip`; `download_exe` verlangte bisher die Endung `.exe`.
### Geändert
- `babierlos_update.py`: `download_exe` darf auf `.exe` oder `.zip` enden; `download_zip` bleibt auf `.zip`. Gleicher Server, http/https und höchstens 500 Zeichen gelten weiter.
- `web/app.js`: Endet `download_exe` auf `.zip`, hat der Update-Dialog fünf Schritte (laden, ZIP entpacken, EXE kopieren, starten, aufräumen); sonst unverändert vier.
- Neue Tests `TestExeImZip01030`; Handbuch und Doku-Kommentar angepasst; Version auf 0.10.30.
### Unverändert
- Das Programm lädt und installiert nie selbst, es verlinkt nur.

## 0.10.29 (07.11.2026)
Anlass: Prüfbericht zu 0.10.28 (CodePruefer-BL 0.1.8, gründlich): 0 hoch, 5 mittel, 1 niedrig. Kein Verhalten geändert.
### Geändert
- `babierlos_bl.py`: überflüssiges `# noqa: S603` beim Start des Explorers entfernt (ruff RUF100); der Hinweis `# nosec B603` bleibt.
- `test_babierlos_bl.py` (Test `test_ordner_im_neuen_fenster`): Listen mit Typangabe (mypy), `aufrufe.append` statt Lambda (pylint W0108), Zugriff auf `_ordner_neues_fenster` mit Begründung erlaubt (pylint W0212).
- Version in Programm, Bau-Skripten, Handbuch und Versionsangaben auf 0.10.29 gesetzt.
### Unverändert
- Programmverhalten; die Fassung 0.10.28 ist enthalten.

## 0.10.28 (07.11.2026)
Anlass: Im Windows-Praxistest war der rote Hinweis „Wichtiges Update“ in einem schmalen Fenster unlesbar: Der Text stand in einer schmalen Spalte, die Knöpfe überdeckten ihn.
### Geändert
- `web/app.css`: Der Hinweis (Klasse `updb`) bricht um; Text mindestens 220 px breit, Knöpfe ohne Zeilenumbruch.
- `web/app.js`: Hinweis erhält die Klasse `updb`; andere Hinweise (Fälligkeiten, Index) bleiben unverändert.
- `test_babierlos_bl.py`: neuer Test `test_hinweis_umbricht_in_schmalen_fenstern`; Version in Programm, Bau-Skripten, Handbuch und Versionsangaben auf 0.10.28 gesetzt.
### Unverändert
- Programmverhalten; die Fassung 0.10.27 ist enthalten.

## 0.10.27 (07.11.2026)
Anlass: Im Windows-Praxistest ging der Programmordner nur als Hintergrund-Reiter im schon offenen Explorer-Fenster auf; der Nutzer sah ihn nicht.
### Geändert
- `babierlos_bl.py` (`open_folder`): Ordner werden unter Windows mit `explorer.exe /n,/e,<Pfad>` in einem neuen Fenster geöffnet; bei Komma oder Anführungszeichen im Pfad, anderen Systemen oder einem Startfehler bleibt `os.startfile`.
- `test_babierlos_bl.py`: neuer Test `test_ordner_im_neuen_fenster` (Aufruf und Rückfälle).
- Version in Programm, Bau-Skripten, Handbuch und Versionsangaben auf 0.10.27 gesetzt.
- `web/app.js`: Schritt 2 im Update-Dialog sagt ausdrücklich: neue EXE aus „Downloads“ in den Ordner der alten EXE kopieren, mit Ziehen oder Strg+X/Strg+V; beide EXE-Dateien stehen danach nebeneinander.
### Unverändert
- Das Verhalten unter Windows 11 mit Explorer-Reitern ist nicht geprüft; der Schalter `/n` stammt aus der Explorer-Dokumentation. Der Nutzer prüft ihn im Praxistest.

## 0.10.26 (07.11.2026)
Anlass: Im Windows-Praxistest taten die Knöpfe „Downloads öffnen“ und „Programmordner öffnen“ für den Nutzer scheinbar nichts. Das Programm bekam keinen Fehler, der Explorer ging vermutlich im Hintergrund auf oder war schon offen.
### Geändert
- `web/app.js`: Die Ordner-Knöpfe im Update-Dialog zeigen nach dem Öffnen eine Meldung mit dem Ordner und dem Hinweis, in der Taskleiste nachzusehen.
- `test_babierlos_bl.py`: neuer Test `test_ordner_knopf_gibt_rueckmeldung`.
- Version in Programm, Bau-Skripten, Handbuch und Versionsangaben auf 0.10.26 gesetzt.
### Unverändert
- Die Ursache auf Windows (Fenster im Hintergrund oder schon offen) ist nicht bestätigt; geändert wurde nur die Rückmeldung.

## 0.10.25 (07.11.2026)
Anlass: Prüfbericht zu 0.10.24 (CodePruefer-BL 0.1.8, gründlich): 0 hoch, 1 mittel, 0 niedrig. Kein Verhalten geändert.
### Geändert
- `test_babierlos_bl.py` (Test `test_ordner_oeffnen_schluessel`): `geoeffnet` mit Typangabe `list[str]` versehen (mypy var-annotated, entstanden durch die Änderung in 0.10.24).
- Version in Programm, Bau-Skripten, Handbuch und Versionsangaben auf 0.10.25 gesetzt.
- Dokumentation (README, CHANGELOG, Handbuch-Ausblick) nachgeführt.
### Unverändert
- Programmverhalten; die Fassung 0.10.24 ist enthalten.

## 0.10.24 (07.11.2026)
Anlass: Prüfbericht zu 0.10.23 (CodePruefer-BL 0.1.8, gründlich): 0 hoch, 1 mittel, 0 niedrig. Kein Verhalten geändert.
### Geändert
- `test_babierlos_bl.py` (Test `test_ordner_oeffnen_schluessel`): überflüssiges `lambda p: geoeffnet.append(p)` durch `geoeffnet.append` ersetzt (pylint W0108).
- Version in Programm, Bau-Skripten, Handbuch und Versionsangaben auf 0.10.24 gesetzt.
### Unverändert
- Programmverhalten; die Fassung 0.10.23 ist enthalten.

## 0.10.23 (07.11.2026)
Anlass: Wer sich nicht auskennt, liest das Handbuch nicht; der Update-Dialog muss ohne Vorwissen führen.
### Geändert
- `web/app.js`: Dialog „Neue Version verfügbar“ als nummerierte Schritte (EXE: herunterladen, Datei in den Programmordner legen, starten, alte löschen; Python-Variante: ZIP laden, entpacken, `start_babierlos_bl.bat`). Je Schritt ein Knopf und „Danach: …“. Neuerungen und „selbst bauen“ sind eingeklappt.
- `babierlos_bl.py`: neuer Zustand `programm` (läuft als EXE, Programmordner); `open_folder` kennt die Schlüssel `programm` und `downloads`.
- `test_babierlos_bl.py`: neue Tests `TestUpdateSchritte01023`.
### Unverändert
- Das Programm lädt und installiert weiterhin nie selbst.

## 0.10.22 (07.11.2026)
Anlass: Die Anleitung im Update-Dialog ließ offen, wohin die heruntergeladene EXE gehört und was mit der alten passiert.
### Geändert
- `web/app.js`: Text im Dialog „Neue Version verfügbar“: neue EXE in denselben Ordner wie die bisherige legen und starten; sie beendet die alte automatisch; Einstellungen, Dokumente und „Mit Windows starten“ bleiben erhalten; die alte EXE kann danach gelöscht werden.
- `Handbuch.html`: gleicher Text im Abschnitt „Wichtiges Update und Download“.
### Unverändert
- Programmverhalten; die Fassung 0.10.21 ist enthalten.

## 0.10.21 (07.11.2026)
Anlass: Eine fertige EXE enthält ihre Python-Pakete fest und veraltet daher; Nutzer müssen eine neue EXE bekommen. Außerdem irritierten die pip-Hinweise beim Bauen.
### Neu
- **Wichtiges Update:** Die Versionsdatei auf der Website kennt `"dringend": true`. Dann zeigt das Programm einen roten Banner, der sich nur bis zum nächsten Start ausblenden lässt; „Diese Version nicht mehr melden“ entfällt, und das Symbol im Infobereich meldet „Wichtiges Update“.
- **Download-Knöpfe:** Optionale Felder `download_exe` und `download_zip` in der Versionsdatei; der Dialog „Neue Version verfügbar“ zeigt „Neue EXE herunterladen“ und „ZIP herunterladen (Python-Version)“. Adressen werden nur akzeptiert, wenn sie auf demselben Server liegen und auf `.exe` bzw. `.zip` enden. Das Programm lädt nie selbst herunter.
- `py babierlos_bl.py --versionsdatei <Ordner> --dringend --download-exe <URL> --download-zip <URL>` schreibt die Felder in die Versionsdatei.
### Geändert
- `build_babierlos_bl.bat` und `start_babierlos_bl.bat`: `--disable-pip-version-check`, damit die Hinweise auf eine neuere pip-Fassung nicht mehr erscheinen.
- `test_babierlos_bl.py`: Meldungen aus dem Prüfbericht zu 0.10.20 (pylint W0212, ruff RUF100) behoben.
### Unverändert
- Programm installiert nie selbst; Dokumentenordner und Einstellungen bleiben beim Update erhalten.

## 0.10.20 (06.11.2026)
Anlass: Prüfbericht zu 0.10.19 (CodePruefer-BL 0.1.8, gründlich): 0 hoch, 8 mittel, 5 niedrig. Kein Verhalten geändert.
### Geändert
- `babierlos_kern.py`: überflüssiges `or v != v` in der Prüfung von `scan_leer_schwelle` entfernt (ruff PLR0124). NaN wird weiter abgelehnt, weil `0 <= nan <= 5` falsch ist.
- `test_babierlos_bl.py` (Test der Ordnerauswahl): doppelte Importe von shutil, subprocess, tempfile und json entfernt, `check=False` ausdrücklich gesetzt, bandit-Hinweis B603 mit Begründung unterdrückt (fester Aufruf von node mit eigener Datei).
### Unverändert
- Programmverhalten; die Fassung 0.10.19 ist enthalten.

## 0.10.19 (06.11.2026)
Anlass: Beim Prüfen von 0.10.15 fiel in Python 3.10 ein Test des Update-Dienstes durch; Ursache war ein Fehler im Programm, kein Umgebungsproblem.
### Behoben
- **Update-Dienst (`babierlos_update.py`):** Das Attribut `_stop` (ein Event) überdeckte `Thread._stop()`; `join()` brach unter Python 3.10 bis 3.12 mit „'Event' object is not callable“ ab. Umbenannt in `_halt`. Geprüft nur unter Python 3.10 (rot, dann grün) und 3.13; 3.11 und 3.12 sind aus dem Aufbau von `threading` abgeleitet, nicht ausgeführt.
- **Neuer Test** `test_kein_attribut_ueberdeckt_thread_interna`.
### Unverändert
- Alles andere. Die Fassung 0.10.18 (alphabetische Themen-Chips) ist enthalten.

## 0.10.18 (06.11.2026)
Anlass: Die Themen-Chips waren nach Häufigkeit sortiert; alphabetisch ist leichter zu überblicken.
### Geändert
- **Themen-Chips alphabetisch** (deutsche Sortierung, Groß-/Kleinschreibung egal) statt nach Häufigkeit; ohne Themenliste bleiben es die zehn meistgenutzten Tags.
- **Handbuch** (Themen, Ausblick) und ein neuer Test.
### Unverändert
- Alles andere; die Fassung 0.10.17 (Ordnerauswahl, Muster-Themen, Tooltip) ist enthalten.

## 0.10.17 (06.11.2026)
Anlass: Ordner ließen sich nur als Textzeile eintragen; gewünscht war die Auswahl im Dateisystem durch Anklicken.
### Neu
- **Ordnerauswahl zum Anklicken** (`ordnerWahl`, `ordnerKnopf`, `ordnerZeile`, `pfadInFeld` in `web/app.js`) an sieben Stellen: Einstellungen → Dokumentenordner, Eingangsordner, Quellordner (Knopf „Ordner hinzufügen …“, keine Doppelten), Update-Ordner; Ordner importieren; Quelle abgleichen; Ersteinrichtung. Sie nutzt die vorhandenen Schnittstellen `/api/ordner` und `/api/ordner-anlegen`; ein nicht (mehr) vorhandener Startpfad führt zu den Laufwerken.
- **Muster-Themen:** Ein neuer Dokumentenordner startet mit 21 Themen (`THEMEN_MUSTER` in `babierlos_kern.py`); in bestehenden Ordnern holt „Muster-Themen ergänzen“ (Verwalten → Themen) fehlende nach, ohne etwas zu entfernen. `/api/themen` liefert zusätzlich `muster`.
- **Tooltip** am Feld „Korrespondent“ (Label und Eingabefeld) erklärt, was gemeint ist.
- **Handbuch:** neuer Abschnitt „Ordner auswählen statt tippen“; fünf neue Tests (`TestOrdnerauswahl01017`).
### Unverändert
- Dateiformate; bestehende Dokumentenordner (keine heimliche Themenliste); die Auswahl in der Sicherungskopie; Tippen und Einfügen von Pfaden.

## 0.10.16 (06.11.2026)
Anlass: Tests auf fremden Rechnern sind nicht möglich; geprüft wird auf dem Rechner des Autors und in einer frischen Windows-Sandbox. Der Beta-Hinweis sollte deshalb den tatsächlichen Teststand nennen, statt ein Ziel zu versprechen, das sich nicht erreichen lässt.
### Geändert
- **Beta-Hinweis** (README, Handbuch „Grenzen dieser Version“): nennt, was geprüft wurde (Zusatzprogramme installieren, Sicherung auf einen Ordner mit Wiederherstellung, deutsche Texterkennung, Scannen), und was nicht (fremde Rechner, Sicherung auf USB-Platte und Netzlaufwerk, HEIC-Fotos von echten Handys, andere Windows-Editionen).
- **Handbuch, Schlusspunkt der Grenzen:** Die Aussage zum Praxistest mit HEIC-Fotos stellt klar, dass nur eine erzeugte Testdatei geprüft wurde.
### Unverändert
- Programmcode und Verhalten (nur Versionsnummer und Texte). Das Testpaket für fremde Rechner bleibt im ZIP.

## 0.10.15 (05.11.2026)
Anlass: Messung am echten Gerät (Epson ET-4950, Bleistift): Sehr blasse Seiten lagen bei 0,14 % (Vorderseiten) und 0,09–0,11 % (Rückseiten, rund ein Viertel weniger) und fielen unter die bisherige Schwelle von 0,12 %. Wegen der Folgen gilt: Eine beschriebene Seite zu verlieren ist schlimmer, als eine leere zu behalten.
### Geändert
- **Schwelle der Leerseitenerkennung von 0,12 % auf 0,085 % gesenkt.** Sie liegt über dem höchsten Wert einer Seite mit nur Durchscheinen oder Seitenzahl (0,076 %) und unter den blassesten gemessenen Schriftseiten (0,09 %).
### Neu
- **Schwelle einstellbar:** In der Scanner-Einrichtung (Abschnitt „Nach dem Scannen“) gibt es das Feld „Leerseiten: Schwelle in % Tinte“ (0 bis 5, Standard 0,085). Komma oder Punkt sind erlaubt. Einstellung `scan_leer_schwelle`; die Vorschau nennt den eingestellten Wert im Hinweis.
- Scan-Modul 1.9: `seiten_aufbereiten(..., leer_anteil=)`.
### Tests
- Neu: 1 Modultest (Schwelle als Parameter), 3 Dienst-Tests (Schwelle wirkt, wird geprüft, Messwert-Markierung), 2 Tests der Einstellung/Oberfläche; 1 Dienst-Test angepasst (Standard 0,085).
### Offen
- Die Schwelle ist ein Kompromiss: Eine Seite mit noch weniger Schrift als 0,085 % wird weiterhin als leer markiert. In der Vorschau lässt sich das ablesen und per Haken rückgängig machen.

## 0.10.14 (05.11.2026)
Anlass: Rückmeldung des Besitzers: Beim beidseitigen Scan wurden blasse Bleistiftstriche auf Rückseiten als leer markiert, dieselbe Seite als Vorderseite nicht (Test mit der Folge 7, 8, 5, 6: die Rückseiten 8 und 6 wurden markiert, die Vorderseiten 7 und 5 nicht). Die Erkennung ist seit 0.10.0 unverändert.
### Neu
- **Tinten-Anteil je Seite:** Die Karten in „Scan prüfen“ zeigen den gemessenen Wert („Tinte 0,076 %“), der Hinweis nennt die Schwelle (0,12 %). Das Protokoll enthält je Seite eine Zeile (Wert, Rückseite, leer erkannt). Gemessen wird nach dem Drehen der Rückseiten, wie bei der Erkennung selbst.
- Scan-Modul 1.8: `Seite.tinte` (auch bei ausgeschalteter Erkennung gemessen).
### Geändert
- Nichts an der Erkennung und ihren Schwellenwerten. Die Anzeige dient dazu, die Schwelle an echten Seiten zu prüfen, bevor sie angepasst wird.
### Tests
- Neu: 2 Modultests (Messwert je Seite in allen Modi; Rückseite wird nach dem Drehen gemessen), 1 Dienst-Test (Status mit Messwert und Schwelle), 1 Quelltext-Test der Oberfläche.
### Offen
- Rückseiteneffekt ist bisher nur beobachtet (zwei Rückseiten, zwei Vorderseiten); mit den Messwerten klären, ob die Rückseiten durchgehend niedriger liegen.

## 0.10.13 (05.11.2026)
Anlass: Rückmeldung des Besitzers: A5/A6 geht am Drucker nur auf der Glasplatte; der Papiereinzug nimmt nur A4-Breite (A5 müsste quer eingezogen werden). Einwand des Besitzers: Bei anderen Druckern kann das anders sein.
### Geändert
- **Hinweis zu A5/A6** im Scan-Fenster und im Handbuch: nennt die Beobachtung am Epson ET-4950 und dass andere Geräte abweichen können.
- **Prüfbericht zu 0.10.12** (47 mittel, 17 niedrig, alle im neuen Scan-Code und in den neuen Tests): Tests ohne Funktionsimporte mitten im Code, ohne veraltete `getdata()`-Aufrufe (Pillow 14) und mit Typangaben; `Optional`/Anführungszeichen in `babierlos_scan.py` bereinigt. Kein Verhalten geändert.
- Bewusst **keine Sperre** von A5/A6 im Papiereinzug: Der Scanner meldet für den Einzug eine Mindestbreite von nur 96 (1/300 Zoll); die A4-Grenze ist aus den gemeldeten Fähigkeiten nicht ablesbar. Eine feste Regel wäre eine Vermutung aus einem einzigen Gerät. (Ein erster Entwurf mit Sperre wurde deshalb vor der Auslieferung verworfen.)
### Tests
- Neu: Quelltext-Test des Hinweistextes (und dass die Formate im Einzug nicht gefiltert werden).
### Offen
- A5 quer im Einzug ist nicht erprobt.

## 0.10.12 (05.11.2026)
Anlass: Rückmeldung des Besitzers zu 0.10.11: Die Anpassung von Helligkeit, Kontrast und Gamma ging; Wunsch, sie auch je Seite einzustellen.
### Neu
- **Bildanpassung je Seite:** In der großen Ansicht (Auge) stehen Helligkeit, Kontrast und Gamma (bei Schwarzweiß der Schwellwert) nur für diese Seite. Die Karte trägt die Marke „angepasst“. Die Regler über den Seiten gelten weiter für alle Seiten und überschreiben Einzelwerte.
- Der Import nimmt je Seite eine eigene Anpassung entgegen; ohne eigene gilt der Gesamtwert (Schnittstelle bleibt rückwärtskompatibel).
### Tests
- Neu: 2 Dienst-Tests (Einzelwert schlägt Gesamtwert und lässt andere Seiten unberührt; ungültiger Einzelwert), Quelltext-Test der Oberfläche erweitert.
### Offen
- Einzelseiten-Regler nicht mit echtem Scan am Bildschirm erprobt (nur im Browser-Rauchtest mit simuliertem Scanner).

## 0.10.11 (05.11.2026)
Anlass: Rückmeldung des Besitzers: Helligkeit usw. vor dem Scan einzustellen sei wenig sinnvoll, das gehöre in „Scan prüfen“.
### Geändert
- **Bild anpassen in der Scan-Vorschau:** Helligkeit, Kontrast und Gamma (je −100…+100 %) stehen jetzt über den Seiten in „Scan prüfen“; die Vorschaubilder und die große Ansicht zeigen die Anpassung nach kurzer Pause, der Import wendet sie auf alle Seiten an. Das Original bleibt bis zum Import erhalten.
- **Schwarzweiß:** Der Scanner liefert Graustufen, die Umwandlung in reines Schwarzweiß geschieht erst beim Import (so lässt sie sich in der Vorschau beeinflussen). Dort gibt es nur den Regler „Helligkeit (Schwellwert)“; Kontrast und Gamma entfallen.
- Die Regler im Fenster „Scannen“ entfallen. Frühere gespeicherte Werte werden nicht mehr an das Gerät geschickt (die Schnittstelle nimmt Werte nur noch an, wenn sie ausdrücklich gesendet werden).
- Scan-Modul 1.7.
### Tests
- Neu: 7 Modultests (Richtung von Helligkeit/Gamma, Kontrast, Farbe/dpi bleiben, Werteprüfung, Schwellwert, Vorschau), 4 Dienst-Tests (Vorschau und Import wenden an, ungültige Werte, Schwarzweiß erst beim Import, keine gespeicherten Gerätewerte) und 1 Quelltext-Test der Oberfläche.
### Offen
- Wirkung am echten Gerät und Bedienung der Regler in der Vorschau sind nicht am Bildschirm erprobt.

## 0.10.10 (05.11.2026)
Anlass: Rückmeldung des Besitzers: Am Epson ET-4950 fehlen unter „Weitere Optionen“ die Regler Helligkeit, Kontrast, Gamma, bei Schwarzweiß wie bei Farbe.
### Behoben
- **Helligkeit und Kontrast fehlten am Epson:** Das Gerät meldet beide mit dem Bereich −100 bis +100 (Normalwert 0). Der Programmteil, der die Fähigkeiten liest, verlangte einen Bereich ab 0 und verwarf die Angabe. Jetzt sind negative Bereiche erlaubt; fehlt der Normalwert, gilt die Mitte. Gamma meldet der Epson nicht (Prüfung an der gespeicherten Fähigkeitenliste des Geräts) und bleibt deshalb unsichtbar.
- Scan-Modul 1.6 (Fähigkeiten lesen); sonst unverändert.
### Tests
- Neu: 3 Modultests (Bereich −100..+100 mit Umrechnung, unsinnige Bereiche bleiben verworfen, fehlender Normalwert → Mitte). Zuvor liefen alle Tests mit Gerätedaten ab 0 (HP-Stil) und konnten den Fehler nicht zeigen.
### Geprüft
- Mit der echten Fähigkeitenliste des Epson (Datei des Besitzers, nicht im Paket): vorher leere Liste, jetzt Helligkeit und Kontrast.

## 0.10.9 (05.11.2026)
Anlass: Rückmeldung des Besitzers: Scan mit „Schwarzweiß“ scheiterte am Epson ET-4950 mit „Das Gerät lehnt die Einstellungen ab (HTTP 409)“; mit Graustufen ging es.
### Behoben
- **Schwarzweiß:** Es wird nicht mehr `BlackAndWhite1` an das Gerät gesendet (der Epson lehnt das zusammen mit JPEG ab, vermutete Ursache, mit Graustufen als Gegenprobe bestätigt), sondern `Grayscale8`. Das Programm macht daraus reines Schwarzweiß (Schwellwert nach Otsu; sehr flache Seiten werden ganz weiß). Leerseiten werden vorher auf dem Graustufenbild erkannt. „Schwarzweiß“ wird nun bei jedem Gerät angeboten, das Graustufen meldet.
- Scan-Modul 1.5: Beim Suchen blieb ein Netzwerkanschluss offen, wenn eine Schnittstelle unbrauchbar war; wird jetzt geschlossen.
### Tests
- Neu: 6 Modultests (Auftrag sendet Graustufen, Angebot, reines Schwarzweiß, flache Seiten, Leerseitenerkennung vorher, unverändert ohne Schwarzweiß) und 1 Dienst-Test (Scan mit Schwarzweiß gegen den simulierten Scanner). Nicht erneut am echten Gerät geprüft.

## 0.10.8 (05.11.2026)
Anlass: Prüfbericht zu 0.10.7 (21 mittel, 3 niedrig). Kein Verhalten geändert.
### Geändert
- `babierlos_scan.py`: Typhinweis in der DNS-Zerlegung; die Adresse „0.0.0.0“ (nur Quelladresse der Such-Anfrage ohne erkannte Schnittstelle) steht an einer Stelle mit Begründung (`nosec B104`).
- Tests: lokale Doppel-Importe und überflüssige `noqa` entfernt, Typhinweise, ungenutztes Argument umbenannt, Hilfsfunktion statt `append`-Ausdruck.
### Geprüft
- 4 Meldungen (Stil `Optional`, Zugriff der Tests auf interne DNS-Funktionen) begründet in `codepruefer_geprueft.json`.
- „Scanner suchen“ (0.10.6) am echten Netz bestätigt (Besitzer).

## 0.10.7 (05.11.2026)
Anlass: Wunsch des Besitzers: Das Symbol soll im sichtbaren Bereich des Infobereichs erscheinen, nicht im zugeklappten.
### Neu
- **Einstellung „Symbol im sichtbaren Bereich des Infobereichs zeigen (Windows 11)“**, standardmäßig an. Beim Start (und beim Speichern der Einstellung) setzt das Programm im Hintergrund den Windows-Eintrag des eigenen Symbols (`HKCU\Control Panel\NotifyIconSettings\…`, `IsPromoted=1`). Jede neue Programmdatei gilt für Windows als neues Programm und wäre sonst wieder im Überlauf gelandet.
- Berührt nur den Eintrag der eigenen Programmdatei (frühere Versionen und andere Programme bleiben unberührt); ist der Eintrag schon sichtbar, wird nichts geschrieben. Windows legt den Eintrag erst an, wenn das Symbol erscheint – das Programm sucht darum bis zu 20 Sekunden.
### Geprüft
- „Scanner suchen“ (0.10.6) am echten Netz bestätigt (Besitzer, Epson ET-4950: gefunden, Adresse übernommen, eingerichtet).
### Grenzen
- Von Microsoft nicht dokumentiert, nur Windows 11 (ab 22H2). Gegen eine Registrierung im Speicher getestet, **nicht** an echtem Windows: ob das Symbol danach sofort oder erst nach einem Neustart des Explorers sichtbar wird, ist ungeprüft. Bei der Python-Variante ist die Programmdatei `pythonw.exe`; der Schalter hebt dann alle Programme hervor, die darüber laufen.
### Tests
- Neu: 8 Tests (eigener Eintrag, frühere Version unberührt, Schreibweisen, bekannter Ordner, später erscheinender Eintrag, nicht gefunden, Fehler/ohne Windows, Einstellung und Verdrahtung).

## 0.10.6 (05.11.2026)
Anlass: Gerätesuche, seit 0.10.0 als „nicht vergessen“ vorgemerkt.
### Neu
- **„Scanner suchen“** im Einrichten-Fenster: sucht AirScan/eSCL-Scanner im eigenen Netz per mDNS (`_uscans._tcp`, `_uscan._tcp`). Ein Klick auf den Treffer trägt Adresse (IP) und, falls nicht 443/80, den Anschluss ein; danach „Verbindung prüfen“.
- Nur Standardbibliothek, keine neue Abhängigkeit. Es wird nur auf den Klick hin gesendet, auch bei ausgeschaltetem Modul; sonst bleibt kein Netzverkehr.
- Scan-Modul 1.4: Anfrage als klassische Unicast-Anfrage (Quellanschluss ≠ 5353), je eigener IPv4-Schnittstelle; Nachfrage nach Dienst, Texten und Adresse, falls das Gerät nur den Zeiger schickt; fehlerhafte Pakete werden ignoriert.
### Grenzen
- Nur im selben Netzsegment (nicht VPN, Gast-WLAN, anderes Subnetz); Firewall oder mehrere Adapter können Antworten verhindern. Gegen einen simulierten Teilnehmer und die Oberfläche getestet, **nicht** am echten Netz mit dem Epson.
### Tests
- Neu: 7 Modultests (voller Eintrag, nur Zeiger mit Nachfrage, Absenderadresse, nichts gefunden, Müll/Schleifen, Grenzen, keine Schnittstelle), 3 Dienst-/Oberflächentests; Browserlauf grün.

## 0.10.5 (05.11.2026)
Anlass: Wünsche des Besitzers zum Scan-Modul.
### Neu
- **Warnung beim Ausschalten** des Scan-Moduls: Hinweistext (Tooltip) am Knopf und am Haken, dazu eine Rückfrage. Sie sagt, dass der Knopf „Scannen“ verschwindet und Adresse, Zertifikat und Voreinstellungen bleiben.
- **„Scanner-Eintrag löschen“:** entfernt Adresse, Anschluss und festgehaltenes Zertifikat und schaltet das Modul aus (Rückfrage). Der Eintrag lag bisher dauerhaft in der Einstellungsdatei und erschien deshalb nach jeder neuen Version wieder.
### Tests
- Neu: Quelltextprüfung der Verdrahtung; Browserlauf (Playwright) Abbrechen/Löschen gegen den Server, grün.
### Geprüft
- Windows-Testlauf 0.10.3 (Besitzer): 1080 Tests bestanden.

## 0.10.4 (05.11.2026)
Anlass: Prüfbericht zu 0.10.3 (1 mittel, 1 niedrig). Kein Verhalten geändert.
### Geändert
- `babierlos_scan.py`: `.encode("utf-8")` → `.encode()` (gleiches Ergebnis, UTF-8 ist Vorgabe).
- `babierlos_scandienst.py`: Typhinweis `# type: ignore[arg-type]` an `int(a.get("nr"))`; `None` löst bewusst `TypeError` aus und wird als „Ungültige Auswahl“ gemeldet (Test `test_auswahl_wird_geprueft`).
### Geprüft
- Windows-Testlauf 0.10.3 (Besitzer): 1080 Tests bestanden, 31 übersprungen.

## 0.10.3 (05.11.2026)
Anlass: Rückmeldung des Nutzers zur Korrespondent-Erkennung („Bei vorhandenen Dokumenten nachtragen“).
### Behoben
- **Dokument-Link in Listen innerhalb von Fenstern:** Ein Klick auf den Titel schloss das Fenster, man musste es neu öffnen. Jetzt öffnet der Klick das Dokument in einem neuen Tab, das Fenster bleibt offen und die Auswahl erhalten. Gilt auch für die beiden anderen Listen mit gleichem Link (Reparatur der Metadaten, Textqualität).
- **„In neuem Tab öffnen“ (rechte Maustaste)** führte zu einem Fenster ohne das Dokument, weil der Link nur `#` war. Der Link trägt jetzt die Dokumentnummer (`#doc=…`); der Start wählt das Dokument aus.
### Tests
- Neu: Quelltextprüfung der Verdrahtung (`docLink`, `#doc=`, kein `href: '#'` mit `dlg.close()` mehr). Nicht geprüft: Verhalten im echten Browser (siehe Grenzen).
### Prüfbericht 0.10.2
- Schlüssel der begründeten Meldungen enthielten Mehrfach-Leerzeichen; die Prüfung erkannte 8 davon nicht wieder. In `codepruefer_geprueft.json` angeglichen.

## 0.10.2 (05.11.2026)
Anlass: Beim Umsetzen der Entscheidung des Nutzers (Herkunft im Eingangsordner nach Dateityp trennen) zeigte ein Test, dass die Annahme dahinter falsch war.
### Behoben
- **Falsche Angabe aus 0.10.1 berichtigt.** Dort stand unter „Grenzen“, die Herkunft aller Dateien aus dem Eingangsordner sei „Scanner“, auch bei E-Mails. Das stimmt nicht: `.eml`-Dateien erhalten im Import (`_import_eml`) schon immer die Herkunft „E-Mail“, alles andere „Scanner“. Die Aussage war nicht geprüft; Ursache: aus dem Code der Eingangsüberwachung geschlossen, ohne den Import zu lesen. Eine Änderung der Herkunft ist deshalb nicht nötig und unterblieben.
- **Meldung nach dem Import:** Sie führte nur in den Posteingang, wenn dort „Scanner“ angehakt war. Kommen E-Mails aus dem Eingangsordner und ist nur „E-Mail“ angehakt, landete der Klick fälschlich bei „Neu importiert“. Jetzt genügt „Scanner“ oder „E-Mail“.
- Beschriftungen der Herkunftshaken: „Eingangsordner: Scans, Bilder, PDF und alles außer E-Mail-Dateien“; „E-Mails (.eml, Anhänge; auch aus dem Eingangsordner)“.
### Tests
- Neu: Herkunft aus dem Eingangsordner nach Dateityp (sichert das vorhandene Verhalten) und Ziel der Meldung bei „E-Mail“ ohne „Scanner“ (zuvor rot).

## 0.10.1 (05.11.2026)
Anlass: Rückmeldung des Nutzers (05.11.2026): Die Beschriftung „Eingangsordner (Scanner)“ und „Ordner, in den der Scanner speichert“ ist einschränkend, denn auch E-Mails und Anhänge sollen dort gespeichert werden.
### Geändert
- **Eingangsordner** heißt in den Einstellungen nur noch so (vorher „Eingangsordner (Scanner)“). Der Hinweis nennt jetzt Scanner, E-Mails, Anhänge und Downloads und, was übernommen wird: PDF, Bilder, E-Mails (.eml), Office-Dateien. Gleiches in Handbuch, Posteingang-Liste und Einstellungen-Export. **Das Verhalten ändert sich nicht:** Der Ordner nahm schon vorher alle importierbaren Dateien auf.
### Grenzen
- ~~Die Herkunft aller Dateien aus dem Eingangsordner bleibe „Scanner“, auch bei E-Mails.~~ **Falsch, in 0.10.2 berichtigt:** E-Mails haben dort immer die Herkunft „E-Mail“.
- Nicht am Bildschirm unter Windows gesehen. Der Code-Prüfer-Lauf zu 0.10.1 steht aus.

## 0.10.0 (04.11.2026)
Anlass: Wunsch des Nutzers (04.11.2026): Dokumente direkt vom Netzwerkscanner (Epson ET-4950, aber für jeden eSCL-Scanner) holen. Der Scan-Teil wurde zuerst als eigenes Werkzeug mit dem echten Gerät getestet (Zertifikat, Glasplatte, Einzug, beidseitig, Leerseiten, leerer Einzug) und erst danach eingebaut.
### Hinzugefügt
- **Scannen vom Netzwerkscanner (optional, standardmäßig aus).** Einstellungen → Import → „Scanner im Netzwerk“ → „Scanner einrichten …“: Adresse eintragen, Verbindung prüfen, Voreinstellungen wählen. Danach erscheint in der Kopfleiste der Knopf „Scannen“. Ist das Modul aus, wird es nicht geladen und es geht nichts über das Netz.
- **Vorschau nach dem Scan** (abschaltbar): Seiten einzeln oder alle um 90° drehen (↻), Seiten entfernen (✕) oder groß ansehen. Erst „Importieren“ legt die Seiten als ein Dokument (Herkunft „Scanner“) ab; „Verwerfen“ löscht sie.
- **Leerseitenerkennung** (abschaltbar): Leere Seiten sind in der Vorschau vorab zum Entfernen markiert; ohne Vorschau werden sie weggelassen. Eine Seite mit nur Durchscheinen und einer Seitenzahl gilt als leer (Festlegung des Nutzers). Schwelle 0,12 % Tinte, an 22 echten Seiten eingemessen; sie markiert nur, die Entscheidung bleibt beim Menschen.
- **Rückseiten automatisch um 180° drehen** (Einstellung, standardmäßig an): Der Epson liefert Rückseiten beim beidseitigen Scan kopfstehend.
- **Wählbar** (nur, was das Gerät meldet): Quelle (Glasplatte/Einzug), beidseitig, Farbe/Graustufen/Schwarzweiß, Auflösung, Seitengröße (A4, A5, A6, automatisch), Verwendungszweck (Dokument, Text mit Bildern, Foto), Helligkeit, Kontrast, Gamma (Regler in Prozent gegen den Normalwert des Geräts; 0 sendet nichts).
- **Abbrechen** hält die bis dahin gescannten Seiten fest; sie erscheinen in der Vorschau.
- Neue Einstellungen `scan_*` (18). Beim Übertragen auf einen anderen PC gehen nur die Vorlieben mit; Adresse, Anschluss, Zertifikat und der Schalter „an“ bleiben auf dem Rechner (neu in `EINST_GERAET`).
- Neue Dateien: `babierlos_scan.py` (Scan-Modul 1.3: eSCL, Zertifikat, Bildverarbeitung), `babierlos_scandienst.py` (Anbindung an das Programm), `web/scan.js` (Oberfläche, wird erst bei Bedarf geladen).
### Sicherheit
- Verschlüsselte Verbindungen laufen nur gegen ein **festgehaltenes Zertifikat** („beim ersten Mal vertrauen“, wie SSH): Der Mensch bestätigt den SHA-256-Fingerabdruck, danach wird strikt gegen genau dieses Zertifikat geprüft. Ändert sich das Zertifikat, bricht die Verbindung ab, bis neu bestätigt wird. Die Prüfung von Zertifikat und Rechnername bleibt eingeschaltet (nie `CERT_NONE`; ein Test sucht in allen `babierlos_*.py` danach).
- Nur Adressen im eigenen Netz sind sinnvoll; das Programm nimmt Name oder IP ohne `http://`, Leerzeichen und Schrägstriche.
- Seriennummer und Geräte-ID aus den Fähigkeiten des Scanners werden nicht übernommen.
### Tests
- 62 Tests für das Scan-Modul (simulierter eSCL-Scanner mit HTTP und HTTPS, Zertifikatswechsel, Abbruch, leerer Einzug, Leerseiten, Drehung, Seitengröße, Zweck, Bildwerte), 31 für Dienst und Oberfläche (Einstellungen, Routen, Ablauf bis in den Import, nichts geladen bei „aus“, kein `innerHTML`). Gesamtlauf 1076 Tests (12 übersprungen) bestanden, unter Linux. `run_test.bat` führt die neuen Testdateien mit aus. Browser-Durchlauf (Einrichten → Scannen → Vorschau → Import) gegen den simulierten Scanner.
- Testanpassung: `test_reiter_und_ordnung` erwartet 18 Abschnitte (Scanner neu).
### Grenzen
- Mit dem **echten Epson** getestet wurden das Scan-Werkzeug (Modul 1.2): Zertifikat, Glasplatte, Einzug einseitig und beidseitig, leerer Einzug. **Nicht** mit dem echten Gerät getestet: die Oberfläche in Babierlos-BL, A5/A6, Verwendungszweck, Helligkeit/Kontrast/Gamma (der Epson meldet sie vielleicht nicht; dann fehlen die Regler).
- Beobachtet, nicht erklärt: Bei einem beidseitigen Scan mit 12 Seiten kam die Reihenfolge einmal als 4-1-2-3 an. Seitdem nicht wieder aufgetreten.
- Die Leerseitenschwelle ist nur an 22 Seiten eingemessen.
- Gerätesuche im Netz (mDNS) fehlt noch; die Adresse wird von Hand eingetragen.
- Im Papiereinzug schneiden A5/A6 vom Rand der Scanfläche aus. Ob das Gerät kleine Blätter dort ausrichtet, hängt vom Gerät ab; mit einer Seite prüfen.
- Nicht am Bildschirm unter Windows gesehen. Der Code-Prüfer-Lauf zu 0.10.0 steht aus.

## 0.9.26 (03.11.2026)
Anlass: Rückmeldungen des Nutzers (03.11.2026): In der Dichte „kompakt“ bricht der Titel nicht um; Windows-Lauf 0.9.25 mit `--durations` (491 s, 1 Fehlschlag); Prüfbericht 0.9.25: 1 Hinweis (niedrig).
### Geändert
- **Titel auch bei „kompakt“ auf höchstens 2 Zeilen** (Zeile wird nur höher, wenn der Titel nicht in eine Zeile passt).
### Behoben
- **Testlauf ein Drittel schneller:** `TestGsSetupLaeuft098.test_nach_dem_schliessen_ist_neuer_versuch_moeglich` brauchte unter Windows 165 s. Ursache (Messung `--durations`, Code gelesen): Der Test wartete je 5 s auf jeden noch laufenden Thread aus früheren Tests. Jetzt wartet er nur auf die Threads, die er selbst startet – und zwar solange die Ersetzungen gelten. Erwartung: Windows-Lauf ca. 330 statt 491 s (nicht gemessen). Die übrigen langsamen Tests (3–14 s) rufen das echte LibreOffice auf; das ist gewollt.
- **Testfehler `test_diagnose_ohne_versionsnummer_0925`:** Im Programmordner des Nutzers liegen alte `doc_diagnose_v*.py` aus früheren ZIPs (ZIPs werden darüber entpackt). Der Test prüft jetzt, welche Datei `doc_diagnose.bat` aufruft, nicht was sonst im Ordner liegt.
- Prüfbericht 0.9.25 (ruff RUF012): Ausnahmeliste im Lizenztest als `frozenset`.
### Grenzen
- Nicht am Bildschirm gesehen. Der Code-Prüfer-Lauf zu 0.9.26 steht aus.

## 0.9.25 (03.11.2026)
Anlass: Rückmeldungen des Nutzers (03.11.2026): (1) Die Seitenleiste „wird breiter“, wenn die Gruppen zugeklappt sind; (2) Titel in der Dokumentenliste sollen umbrechen statt abgeschnitten zu werden (Entscheidung: höchstens 2 Zeilen, voller Titel als Hinweis beim Darüberfahren); (3) Werkzeug `doc_diagnose` ohne Versionsnummer im Dateinamen; (4) Windows-Lauf 0.9.24: 1 Testfehler; (5) `run_test.bat` dauert sehr lange.
### Behoben
- **Seitenleiste springt um ca. 15 px:** Die Spalte blieb 200 px breit; aufgeklappte Gruppen brauchten aber einen senkrechten Scrollbalken, der den Inhalt um 15 px schmaler machte, zugeklappt verschwand er wieder (in Chromium mit sichtbarem Scrollbalken nachgemessen: 185 ↔ 200 px). Jetzt bleibt der Platz für den Scrollbalken immer frei (`scrollbar-gutter: stable`) – in Seitenleiste, Liste, Dokumentbereich und den Angaben der Vier-Spalten-Ansicht.
- **Testfehler `TestKeineEigeneLizenz094` unter Windows:** Der Test durchsucht alle Dateien des Programmordners; dort lag zusätzlich `PROJEKTSTAND.md` (gehört nicht zur Lieferung) mit dem Wort „MIT-Lizenz“ aus dem Verlauf. `PROJEKTSTAND.md` und `Session-Log.md` sind jetzt ausgenommen.
### Geändert
- **Titel in der Dokumentenliste:** bricht bei normaler Dichte auf höchstens 2 Zeilen um, danach „…“; beim Darüberfahren mit der Maus zeigt ein Hinweis den vollen Titel. Dichte „kompakt“ bleibt einzeilig (mit Hinweis).
- **Word-Diagnose heißt jetzt `werkzeuge/doc_diagnose.py`** (ohne Versionsnummer; die Version steht im Dateikopf). Grund: Die Prüfliste des Code-Prüfers hängt am Dateinamen; bei jeder Umbenennung tauchten 28 alte Hinweise wieder auf. Programm, EXE, `.spec` und ZIP tragen die Versionsnummer weiterhin im Namen.
- **`run_test.bat` zeigt am Ende die 25 langsamsten Tests** (ab Python 3.12, `--durations 25`) – zur Ursachensuche für die lange Laufzeit (Windows ca. 8,5 min, Linux deutlich kürzer). Erst mit diesen Zahlen lässt sich entscheiden, ob ein schneller Testmodus oder paralleles Testen hilft.
### Grenzen
- Nicht am Bildschirm gesehen. Der Code-Prüfer-Lauf zu 0.9.25 steht aus.

## 0.9.24 (03.11.2026)
Anlass: Rückmeldung des Nutzers (03.11.2026): Beim Verbreitern des Fensters wurde nur die Dokumentenliste breiter. Ursache (Code gelesen, vom Nutzer bestätigt: nach „Fenstergrößen zurücksetzen“ wuchsen alle Spalten mit): Gezogene Breiten wurden als feste Pixel gespeichert; nur die Liste („der Rest“) wuchs mit.
### Geändert
- **Dokumentbereich und Vorschau werden als Anteil gespeichert** (Promille: Dokumentbereich in Bezug auf die Fensterbreite, Vorschau in Bezug auf den Dokumentbereich; neue Einstellungen `layout_detail_anteil`, `layout_vorschau_anteil`, gültig 50–950 oder 0 = Standard). Alle Spalten wachsen und schrumpfen im gleichen Verhältnis mit. Die Seitenleiste bleibt in Pixeln (ihr Inhalt braucht beim Verbreitern keinen Platz). Die Mindestbreiten aus 0.9.21 gelten weiter.
- Alte Pixelwerte (`layout_detail`, `layout_vorschau`) werden beim ersten Anzeigen einmal in Anteile umgerechnet und danach auf 0 gesetzt. „Fenstergrößen zurücksetzen“ und Doppelklick auf den Trenner setzen auch die Anteile zurück. Die Einstellungen werden bei „Einstellungen übertragen“ mit der Ansicht übernommen.
### Bestätigt (Windows, Nutzer, 03.11.2026)
- Zweiter EXE-Start bei minimiertem Fenster holt das vorhandene Fenster nach vorn (0.9.20). Windows-Lauf 0.9.23: 979 Tests OK (31 übersprungen). Prüfbericht 0.9.23: keine Funde.
### Grenzen
- Nicht am Bildschirm gesehen; die Umrechnung alter Werte geschieht im Fenster (Browser) und ist nur mit einer Nachbildung gemessen. Der Code-Prüfer-Lauf zu 0.9.24 steht aus.

## 0.9.23 (03.11.2026)
Anlass: Rückmeldungen des Nutzers (03.11.2026): (1) Seitenleiste und Datumsspalte der Dokumentenliste beanspruchen zu viel Platz (Screenshot mit Pixellineal: gut 160 px links vom Titel); (2) Windows-Lauf zu 0.9.22: ein Test schlug fehl.
### Geändert
- **Dokumentenliste: Datum steht bei normaler Zeilendichte immer über dem Titel** (bisher nur bei Listenbreite bis 420 px). Der Titel beginnt dadurch rund 100 px weiter links. Die Zeile wird etwa 17 px höher. Dichte „kompakt“ bleibt einzeilig (Datum links), solange die Liste über 420 px breit ist.
- **Seitenleiste standardmäßig 200 statt 250 px breit** (ziehbar wie bisher; wer eine Breite gespeichert hat, behält sie; Doppelklick auf den Trenner stellt jetzt 200 px ein).
- Richtigstellung zu meiner Rechnung in der Sitzung: Der Vergleichsentwurf „jetzt“ enthielt die Regel für schmale Listen schon; der Gewinn bei breiter Liste ist deshalb größer als dort angegeben (rund 150 px statt 50 px: ca. 100 px Datumsspalte plus 50 px Seitenleiste).
### Behoben
- **Testfehler unter Windows (`TestMainTray040`):** Seit 0.9.20 sucht der zweite Start das echte Fenster „Babierlos-BL“; lief beim Testen das Programm selbst, fand die Suche dieses Fenster. Jetzt ersetzt `TmpCase` die Fenstersuche in allen Tests durch „kein Fenster“. (Zugleich der erste Beleg, dass die Fenstersuche unter Windows ein echtes Fenster findet.)
### Grenzen
- Nicht am Bildschirm gesehen; gemessen wurde eine Testseite mit der echten `app.css`.
- Der Code-Prüfer-Lauf zu 0.9.23 steht aus.

## 0.9.22 (03.11.2026)
Anlass: Prüfbericht zu 0.9.21 (15 hoch, 34 mittel, 14 niedrig). Am Programm ändert sich nichts; geändert sind nur Testcode, Prüfliste und die Versionsnummer.
### Behoben
- **15 × pylint E1101 im Test `TestSicherungMeldungBeimBeenden`:** Der Test hängte der Sicherungsdienst-Instanz ein Zusatzattribut `gemeldet` an. Jetzt liefert `mit_melder` die Meldungsliste zurück; kein Zusatzattribut mehr. (Der Versuch in 0.9.20, das mit `cast(Any, …)` zu lösen, half nicht: pylint folgt `cast` bis zur Klasse. Im Bericht zu 0.9.19 war nur eine Stelle sichtbar, weil die übrigen als geprüft eingetragen waren; durch die geänderten Codezeilen tauchten alle auf.)
- mypy: Die Testklassen `TestVierSpalten0921` und `TestSeitenleisteAlphabetisch0920` deklarieren ihre Klassenattribute (`css`, `js`); doppelten lokalen Import von `shutil` entfernt; ungenutzten `cast`-Import entfernt.
- **Werkzeug `doc_diagnose_v0_9_xx.py` (Word-Diagnose): 28 Hinweise.** Sie waren seit Langem als unkritisch eingetragen, die Prüfliste hängt aber am Dateinamen – bei jeder Umbenennung mit neuer Versionsnummer tauchen sie wieder auf. Die 23 Einträge sind auf den neuen Dateinamen umgestellt. Das ist bei jeder neuen Version nötig, solange der Dateiname die Versionsnummer trägt.
### Grenzen
- Der Code-Prüfer-Lauf zu 0.9.22 steht aus; ich kann ruff, pylint und mypy hier nicht ausführen. Die Zahl der behobenen Hinweise ist erst nach Ihrem Lauf belegt.

## 0.9.21 (03.11.2026)
Anlass: Rückmeldungen des Nutzers (03.11.2026): (1) In der Ansicht „Vier Spalten“ verschwindet die Spalte „Angaben“, wenn das Chromium-Fenster nicht breit genug ist. Nutzer-Hinweis zur Ursache: Die Dokumentenspalte (Liste) ändert ihre Breite nur, wenn man das Fenster breiter macht – sie schrumpft nicht mit.
### Behoben
- **Ansicht „Vier Spalten“: „Angaben“ bleibt sichtbar.** Ursache (im Chromium nachgemessen, Testseite mit der echten `app.css`): Die Liste hatte eine Mindestbreite von 280 px, die Detailspalte 62 % (oder die gespeicherte Breite) – zusammen mit Seitenleiste und Vorschau (je Mindestbreite) war die Summe breiter als das Fenster, und die Spalte „Angaben“, ganz rechts, ragte aus dem Bild (bei 1300 px Fensterbreite Seitenbreite 1348 px). Jetzt geben Liste (bis 200 px) und Vorschau (bis 160 px) nach; „Angaben“ behält mindestens 300 px; gespeicherte Breiten gelten nur, soweit Platz ist. Unter 930 px Fensterbreite wird wie bei „Standard“ untereinander angeordnet (vorher 900 px; zwischen 901 und 930 px reichte der Platz nicht).
- Nachmessung (Fensterbreiten 900 bis 1500 px; Standardbreiten und gespeicherte Breiten, auch mit großer Vorschau): „Angaben“ liegt immer im Fenster, keine waagerechte Überbreite.
- **Dokumentenliste: Datum nimmt bei schmaler Liste nicht mehr die halbe Breite.** Rückmeldung des Nutzers (03.11.2026): Das Datum belegte eine feste Spalte (88 px) und ließ sich nicht verkleinern; bei 250 px Listenbreite blieben dem Titel 55 px. Jetzt steht bei einer Listenbreite bis 420 px das Datum in einer eigenen Zeile über dem Titel (Container-Abfrage auf die Liste, gilt für „normal“ und „kompakt“). Nachgemessen: Titelbreite bei 250 px von 55 auf 161 px, bei 180 px von 0 auf 91 px; die Zeile wird dafür etwa 18 px höher. Ab 421 px unverändert.
### Neu
- `werkzeuge/layout-test/messen.js`: Messwerkzeug (Node.js + Playwright) für das Raster der Vier-Spalten-Ansicht.
- Test `TestVierSpalten0921` (Regeln im Stylesheet vorhanden).
### Grenzen
- **Nicht in der echten Oberfläche unter Windows gesehen.** Gemessen wurde eine Testseite mit demselben Stylesheet und denselben Spalten-Containern, nicht die laufende Anwendung. Die Liste wird in dieser Ansicht bei schmalem Fenster schmaler als bisher (bis 200 px).
- Der Code-Prüfer-Lauf zu 0.9.21 steht aus.

## 0.9.20 (03.11.2026)
Anlass: Rückmeldung des Nutzers (03.11.2026): Mit der 0.9.19-EXE (Doppelklick auf die EXE im Ordner) ließen sich weiterhin zwei Programmfenster starten (Screenshot). Prüfbericht zu 0.9.19: 1 hoch, 16 mittel, 3 niedrig.
### Behoben
- **Zweites Fenster trotz laufendem Programm.** Vermutete Ursache (nicht unter Windows nachgestellt): Der Server hielt ein Fenster nur für offen, wenn es sich in den letzten 25 s gemeldet hatte. Ein verdecktes oder minimiertes Fenster meldet sich, weil Chromium es ausbremst, nur noch etwa einmal pro Minute – der zweite Start öffnete dann ein neues Fenster. Jetzt zählt zuerst, ob ein Fenster „Babierlos-BL“ wirklich existiert (Fenstersuche, Windows); es kommt nach vorn. Gilt für den zweiten Start und für „Öffnen“ am Symbol im Infobereich. Neuer Test `test_fenster_im_hintergrund_wird_gefunden_0920`, drei Tests der alten Annahme angepasst.
- Das Protokoll hält beim zweiten Start fest, was der Server meldete und ob ein Fenster gefunden wurde (zur Ursachenprüfung, falls es doch wieder zwei Fenster gibt).
- Prüfbericht 0.9.19: `raise … from …` an 6 Stellen (Fehlerverkettung, kein anderes Verhalten); Testcode (Attributdeklaration, `cast` für zur Laufzeit gesetzte Attribute); 3 Testcode-Hinweise (Bandit B603/B105) mit Begründung auf die Prüfliste gesetzt. Die „harmlos“-Einträge der Prüfliste hingen am Meldungstext und passten nach der Umbenennung von 0.9.19 nicht mehr – deshalb tauchten die Funde wieder auf.
### Geändert
- **Dokumenttypen und Tags in der Seitenleiste alphabetisch** (deutsche Reihenfolge, Groß-/Kleinschreibung egal). Eingeklappt: die 12 häufigsten, alphabetisch angezeigt. Aufgeklappt: alle alphabetisch (nicht mehr nach Häufigkeit). Korrespondenten, Jahre und die Auswahllisten bleiben unverändert. Neuer Test `TestSeitenleisteAlphabetisch0920`.
### Grenzen
- **Nicht unter Windows geprüft** (Fenstersuche, Seitenleiste am Bildschirm). Ist die Ursache eine andere, bleibt der Fehler; dann zeigt das Protokoll mehr.
- Zwei Starts im selben Augenblick, bevor die erste Instanz läuft (z. B. Entpacken der EXE), können weiterhin zwei Instanzen ergeben.
- Der Code-Prüfer-Lauf zu 0.9.20 steht aus.

## 0.9.19 (03.11.2026)
Anlass: Rückmeldung des Nutzers (03.11.2026): „Archiv“, „Sicherung“, „Sicherungsziel“, „Wiederherstellen“ und „Speicherordner“ wurden nirgends erklärt und im Alltag anders verstanden (Archiv = ruhende alte Unterlagen). Der Nutzer wusste nicht, was wohin kopiert wird und was die Sicherung enthält.
### Geändert (nur Texte, keine Logik)
- **Zwei feste Begriffe, überall gleich:** **Dokumentenordner** (der Ordner, in dem das Programm täglich arbeitet: `dokumente`, `originale`, `konfig`; vorher „Archiv“, „Archivordner“) und **Sicherungskopie** (die Kopie davon auf einem zweiten Datenträger; vorher „Sicherung“ als Sache, „Sicherungsziel“, „Sicherungsordner“). Der Vorgang heißt weiter „sichern“ / „Sicherung läuft“. Statt „Wiederherstellen“ (bei der Sicherungskopie) jetzt **„Kopie zurückspielen“**; im Papierkorb bleibt „Wiederherstellen“ (anderes Ziel: ein einzelnes Dokument).
- Betroffen: Oberfläche (Statusleiste, Einstellungen, Setup-Dialog, Menü „Verwalten“, Sicherungsfenster, Zurückspielen), Meldungen und Fehlertexte in Programmcode, Windows-Benachrichtigungen, Handbuch, README. Einstellungsnamen im Dialog („Dokumentenordner“, „Ordner der Sicherungskopie“).
- **Neu:** Erklärkasten oben im Fenster „Sicherungskopie“ („So hängt es zusammen“: was der Dokumentenordner ist, was die Sicherungskopie enthält – Dokumente, Originale, Einstellungen und Regeln –, was nicht: der Suchindex). Neuer Handbuchabschnitt **„Begriffe“** (Tabelle: Dokumentenordner, Sicherungskopie, Suchindex, Kopie zurückspielen, Papierkorb).
- **Unverändert** (damit alte Einstellungen und Sicherungskopien gültig bleiben): Einstellungsschlüssel (`archiv_pfad`, `sicherung_ordner` …), Dateiformat, `sicherung.json`, Ordnername „Babierlos-Sicherung“, Standardordner `Babierlos-BL\Archiv`, Programmname „Dokumentenarchiv“, Funktions- und Klassennamen, API-Pfade.
### Tests
- Die Tests, die die alten Wörter prüften, wurden auf die neuen Texte gestellt; neuer Test `TestBegriffe0919` (verbietet in den sichtbaren Texten von Oberfläche und Handbuch Rückfälle wie „Sicherungsziel“, „Archivordner“ und prüft Glossar, Erklärkasten und Beschriftungen).
### Grenzen
- **Nicht unter Windows geprüft.** Ob die neuen Wörter und der Erklärkasten für Laien verständlich sind, zeigt erst der Blick auf den Bildschirm.
- Ältere Hilfstexte, Verlaufsangaben im Handbuch („Ausblick“, „ab 0.x.y“) und Kommentare im Code nennen teils noch „Archiv“; sie sind Verlauf, nicht Bedienung.
- Der Code-Prüfer-Lauf zu 0.9.19 steht aus.

## 0.9.18 (03.11.2026)
Anlass: Beobachtung des Nutzers: Mehrfaches Klicken auf die EXE-Verknüpfung öffnete jedes Mal ein neues Programmfenster. Ursache (Code gelesen, nicht vermutet): Ein zweiter Start fand zwar die laufende Instanz, öffnete aber immer ein weiteres Fenster; das Handbuch versprach dagegen „bringt nur das vorhandene Fenster nach vorn“.
### Neu
- **Nur ein Fenster:** Ein zweiter Start (Verknüpfung, Symbol im Infobereich → „Öffnen“, Klick auf eine Meldung) fragt bei der laufenden Instanz an (`POST /api/zweitstart`). Ist schon ein Fenster offen – oder wird gerade eines geöffnet –, wird **kein weiteres** geöffnet, sondern das vorhandene nach vorn geholt (`fenster_nach_vorn()` in `babierlos_tray.py`, nur Windows, auch aus der Taskleiste wiederhergestellt). Verweigert Windows den Vordergrund, erscheint zusätzlich die Meldung „Babierlos-BL läuft bereits“ am Symbol.
- Hat der zweite Start ein Ziel (Klick auf „Posteingang“ usw. in einer Meldung), wechselt das **offene** Fenster dorthin (`ziel_wunsch` im Status, vom Fenster alle paar Sekunden abgeholt).
- „Fenster ist offen“ gilt strenger als bisher: 25 s ohne Lebenszeichen (Fenster meldet sich alle 10 s) bzw. sofort nach „Fenster zu“. Ein gerade angeforderter Fensterstart zählt 20 s als „kommt gleich“, damit rasches Mehrfachklicken nicht zwei Fenster erzeugt.
- Ältere laufende Instanz ohne diesen Endpunkt: Verhalten wie bisher (Fenster öffnen); dann hilft das Beenden der alten Instanz.
- 13 neue Tests (`TestMehrfenster0918`, `TestMehrfensterServer0918`).
- **Sicherung wiederherstellen geführt (Anregung des Nutzers, 03.11.2026):** Vorher war unklar, was wohin wiederhergestellt wird (leeres Feld, kleiner Knopf, keine Erklärung). Jetzt: Einstieg „Was ist passiert?“ mit zwei Wegen in Klartext („nur nachsehen/testen“, „Archiv kaputt oder weg“); erklärt, dass immer in einen NEUEN oder leeren Ordner kopiert wird und warum (das laufende Archiv wird nie überschrieben). Schritt „Woher?“ (Sicherungsquelle) und „Wohin?“ (vorbelegter Vorschlag `<Archiv>-wiederhergestellt` bzw. `<Archiv>-neu`; „Ordner wählen oder anlegen …“ als Hauptknopf). Neuer Endpunkt `POST /api/sicherung/wh-ziel-pruefen` und `wiederherstellung_testen()` prüfen den Ordner vorab mit denselben Regeln wie `wiederherstellen()` und melden in Klartext: neu, leer, nicht leer, Datei statt Ordner, im/gleich Archiv, in der Sicherung, zu wenig Platz, keine Sicherung. Der Knopf „Wiederherstellen“ ist erst nach bestandener Prüfung bedienbar; die Zusammenfassung nennt Quelle, Ziel, Dateizahl, Größe. Nach dem Lauf erklärt der Text je nach Weg den nächsten Schritt. Das Wiederherstellen selbst (`wiederherstellen()`) ist unverändert.
- 5 weitere neue Tests (`test_wh_zielpruefung_klartext_0918`, `TestWiederherstellenFuehrung0918`) sowie 3 Tests des Endpunkts (`TestWiederherstellenEndpunkt0918`) (`test_wh_zielpruefung_klartext_0918`, `TestWiederherstellenFuehrung0918`, Endpunkt im Ablaufstest).
### Geändert
- Handbuch (Abschnitt Start/Browser) beschreibt das Verhalten jetzt zutreffend. Version in Code, Oberfläche und Dateinamen (Spec `babierlos_bl_v0_9_18.spec`, `doc_diagnose_v0_9_18.py`), README, Handbuch, `codepruefer_geprueft.json`.
### Grenzen (offen)
- **Nicht unter Windows geprüft.** Das Nach-vorn-Holen nutzt die Windows-Schnittstelle (Fenstersuche über Titel „Babierlos-BL“ und Fensterklasse von Chromium/Edge/Chrome/Firefox); unter Linux nur mit Attrappen getestet.
- Starten zwei Prozesse **im selben Augenblick**, bevor die erste Instanz ihre Instanzdatei geschrieben hat (EXE entpackt sich noch), können zwei Instanzen entstehen. Dagegen gibt es weiterhin keine Sperre; nur der Abstand zwischen Klicks wird abgedeckt.
- Die zwei Wege der Wiederherstellung unterscheiden sich nur in Text, Vorschlag und Folgetext; technisch schreiben beide in einen neuen/leeren Ordner. Ob die Führung für Laien wirklich klar ist, ist nur am Bildschirm (EXE) zu beurteilen. Auf einem neuen Rechner ist das Sicherungsfenster erst nach Einrichten eines (vorläufigen) Archivs erreichbar.
- Mit dem Browser-Fall „Standardbrowser“ (`webbrowser.open`) kann das Nach-vorn-Holen ein Browserfenster mit Titel „Babierlos-BL …“ treffen; ohne Treffer bleibt es bei der Meldung am Symbol.
### Hinweis
- Prüfbericht zu 0.9.18 (CodePruefer-BL 0.1.8, 03.11.2026 17:06, noch vor der Nachbesserung): 0 hoch, 34 mittel, 3 niedrig, alle in den neuen Teilen. Nachgebessert, **ohne Änderung der Versionsnummer** (die ZIP-Datei 0.9.18 wurde ersetzt): zwei Typmeldungen im Programmcode (`cast` für `app` in `/api/zweitstart` und `/api/sicherung/wh-ziel-pruefen`) und die Testmeldungen (Attrappen über `mock.patch.object` statt geschütztem Zugriff, unbenutzte Argumente, `lambda`/`noqa`, eigene Anfrage-Funktion `_http_json` und Klassenattribute mit Typ statt geborgter Hilfsmethoden; Endpunkt der Zielprüfung in eigener Testklasse `TestWiederherstellenEndpunkt0918`). Bandit B603 (2× niedrig, vorhandene Tests mit Node.js) bleibt. Der Lauf zum nachgebesserten Stand steht aus.

## 0.9.17 (03.11.2026)
Anlass: Prüfbericht zu 0.9.16 (CodePruefer-BL 0.1.8, 03.11.2026 15:42): 0 hoch, 10 mittel, 2 niedrig, alle in den neuen Tests von 0.9.16 (`test_babierlos_bl.py`); dazu der Wunsch des Nutzers nach alphabetischer Korrespondentenliste.
### Neu
- **Korrespondenten alphabetisch (Anregung des Nutzers, 03.11.2026):** Die Auswahlliste im Feld „Korrespondent“ (Pfeil ▾, Vorschläge beim Tippen, „Korrespondent setzen“ für mehrere Dokumente) war nach Häufigkeit geordnet und ist jetzt alphabetisch (`korrNamenAlphabetisch` in `app.js`, deutsche Reihenfolge, Groß-/Kleinschreibung egal). Die Seitenleiste „Korrespondenten“ und `/api/facets` bleiben nach Häufigkeit. Typen und Tags unverändert. 2 neue Tests (`TestKorrAlphabetisch0917`, der Reihenfolge-Test braucht Node.js).
### Geändert
- Testcode: lokaler Import `hashlib` entfernt (nutzt `_hashlib`), geschützter Zugriff auf `_pfad` über `pfad_bauen`, Klassenattribut `js` für den Typprüfer, `re.DOTALL` statt `re.S`, `None`-Fall von `re.search` abgefangen, `check=False` bei `subprocess.run`.
- Programmcode sonst unverändert. Version in Code, Oberfläche und Dateinamen (Spec `babierlos_bl_v0_9_17.spec`, `doc_diagnose_v0_9_17.py`), README, Handbuch, `codepruefer_geprueft.json`.
### Nicht behoben
- Bandit B603 (niedrig, `subprocess.run` mit fester Liste und eigenem Programmtext im Test, Node.js): bleibt. Keine fremde Eingabe; der Test wird ohne Node.js übersprungen.
### Hinweis
- Nicht unter Windows geprüft. Der Code-Prüfer-Lauf zu 0.9.17 steht aus.

## 0.9.16 (02.11.2026)
Anlass: gezieltes Code-Review von 0.9.15 (Löschpfade, Ghostscript-Aufrufe, Sicherung/Wiederherstellung, Webserver) und Beobachtung des Nutzers, ein Import über den Eingangsordner sei ihm zunächst entgangen.
### Behoben
- **Sicherung/Wiederherstellung (Review-Fund 1, mittel):** `_pfad()` setzte Namen aus `sicherung.json` ungeprüft zu Pfaden zusammen. Ein manipuliertes Verzeichnis auf dem Sicherungsmedium mit Namen wie `../x` hätte beim Wiederherstellen außerhalb des neuen Ordners schreiben (und beim Sichern Dateien außerhalb von `_alt` verschieben) können. Nachgestellt im Wegwerfordner, Test erst rot, dann grün. Jetzt: `rel_zulaessig()` lehnt leere Teile, `.`/`..`, Laufwerk (`:`), absolute Pfade, `\` und Steuerzeichen ab; geprüft in `manifest_laden()` (ganzes Verzeichnis gilt dann als beschädigt) und zusätzlich in `_pfad()`.
### Neu
- **Eingangsordner, Fenster offen:** Hinweis „n Dokument(e) importiert (Eingangsordner)“ mit Knopf „Anzeigen“ (Posteingang bzw. „Neu importiert“; bei Fehlern „Aufträge“). Vorher gab es bei offenem Fenster weder Windows-Meldung noch Hinweis. Folgt dem Haken „Nach dem Import melden“; schon beim Öffnen fertige Aufträge werden nicht gemeldet.
- 11 neue Tests (`TestSicherungPfadpruefung0916`, `TestEingangHinweis0916`; der JavaScript-Test braucht Node.js und wird sonst übersprungen).
### Geändert
- Texte: Einstellungen (Haken und Erläuterung zum Eingangsordner), Handbuch, README. Version in Code, Oberfläche und Dateinamen (Spec `babierlos_bl_v0_9_16.spec`, `doc_diagnose_v0_9_16.py`), `codepruefer_geprueft.json`.
### Nicht geändert (Review-Funde niedrig, Entscheidung offen)
- Ghostscript mit unbekannter Fassung strenger behandeln; Herausgeber-Prüfung des Installers (`artifex`) genauer festlegen.
### Hinweis
- Nicht unter Windows geprüft. Der Code-Prüfer-Lauf zu 0.9.16 steht aus.

## 0.9.15 (01.11.2026)
Anlass: Frage nach dem Nachweis zu CVE-2026-101258 (Ghostscript). Befund aus Red Hat Bugzilla 2542396 und NVD (Stand 01.11.2026): Umgehung von `-dSAFER` durch ein präpariertes PostScript-Dokument (Speicherfehler beim Shading Typ 5 und Use-after-free), CVSS 3.1 7,8 (Red Hat). Bestätigt betroffen: 10.00.0 bis 10.07.1. Korrekturen „apparent“ im Quelltext von 10.09.0; die neueste erschienene Fassung ist 10.08.0 (08.09.2026). Ob 10.08.0 betroffen ist, ist unbelegt.
### Geändert
- Nur Text: Handbuch (Abschnitt Ghostscript, Verlauf), Kommentar bei `GS_MINDEST`. `GS_MINDEST` bleibt 10.08.0: Eine Mindestfassung 10.09.0 würde jedes erhältliche Ghostscript sperren.
- Version in Code, Oberfläche und Dateinamen (Spec `babierlos_bl_v0_9_15.spec`, `doc_diagnose_v0_9_15.py`), README, Handbuch, `codepruefer_geprueft.json`.
### Offen
- Sobald Ghostscript 10.09.0 oder neuer erscheint: `GS_MINDEST` anheben (Tests und Handbuch anpassen). Ob die Korrekturen vollständig sind, ist ungeprüft.

## 0.9.14 (01.11.2026)
Anlass: Prüfbericht zu 0.9.12 (0 hoch, 5 mittel, 1 niedrig, alle in `test_babierlos_bl.py`, Code-Prüfer 0.1.8). Die Funde gelten auch für 0.9.13.
### Geändert
- Zwei überflüssige lokale `import types` entfernt (Modul importiert `types` bereits; pylint W0621/W0404), unnötiges `noqa: E402` an `import types` entfernt (RUF100), ungenutztes Argument `kw` in `run` zu `_kw` (W0613).
- Programm unverändert. Version in Code, Oberfläche und Dateinamen (Spec `babierlos_bl_v0_9_14.spec`, `doc_diagnose_v0_9_14.py`), README, Handbuch, `codepruefer_geprueft.json`.
### Hinweis
- 0.9.13 wurde nicht ausgeliefert; sein Inhalt (Wächter gegen Netz und Installer in den Tests) steckt in 0.9.14. Nicht unter Windows geprüft; der Code-Prüfer-Lauf zu 0.9.14 steht aus.

## 0.9.13 (01.11.2026)
Anlass: Bildschirmfoto „GPL Ghostscript Setup – Welcome“ nach `run_test.bat` (01.11.2026) und der Ausdruck des Windows-Testlaufs (6 Fehlschläge).
Ursachen (aus Code und Ausdruck geschlossen): (1) Auf dem Test-PC ist Ghostscript 10.06.0 installiert, also älter als die Mindestfassung 10.08.0. `test_nach_dem_schliessen_ist_neuer_versuch_moeglich` rief dort die echte `gs_install_starten(True)` auf: Download aus dem Internet, Signaturprüfung, Start des echten Installers. (2) Die Tests mit echtem Ghostscript (`TestPdfaUmwandlung090`, `TestPdfaServerLauf090`) laufen mit dem installierten Ghostscript; `pdfa_umwandeln` sperrt 10.06.0 absichtlich, deshalb 4 Fehler und 2 Fehlschläge. Das ist kein Fehler im Programm, sondern eine Umgebung unterhalb der Mindestfassung.
### Geändert
- Der Test ersetzt `GI.ablauf` und `K.find_ghostscript`; nichts Echtes wird gestartet.
- Wächter in `TmpCase.setUp`: Jeder Test scheitert mit einer Meldung, wenn er `K.url_oeffnen` für eine Adresse außerhalb des eigenen Rechners aufruft oder `GI.installer_starten` ausführt. Neuer Test `test_wachter_sperrt_netz_und_installer`.
- `_test_gs()` liefert „nicht vorhanden“, wenn das gefundene Ghostscript unter der Mindestfassung liegt; die 12 Umwandlungstests werden dann übersprungen statt zu scheitern.
- Versionsnummer in Code, Oberfläche und Dateinamen (Spec `babierlos_bl_v0_9_13.spec`, Word-Diagnose `doc_diagnose_v0_9_13.py`), README, Handbuch, `codepruefer_geprueft.json`.
### Hinweis
- Programmverhalten unverändert; nur Tests und Dokumentation. Nicht unter Windows geprüft: dass nach dem Wächter kein Setup-Fenster mehr erscheint. Bitte `run_test.bat` erneut ausführen. Mit Ghostscript 10.06.0 werden die echten Umwandlungstests übersprungen; sie laufen erst nach Aktualisierung auf mindestens 10.08.0.
- Ein offener Setup-Dialog aus dem Testlauf: nicht auf „Next“ klicken, sondern schließen.

## 0.9.12 (01.11.2026)
Anlass: Bildschirmfoto des Nutzers nach `run_test.bat` (01.11.2026): Windows-Meldung „Nicht unterstützte 16 Bit-Anwendung“ für `…\bb_test_…\gswin64c.exe`.
Ursache (aus dem Code und der Meldung geschlossen, unter Windows nicht nachgestellt): `test_eigener_pfad_hat_vorrang_…` legt `gswin64c.exe` mit dem Inhalt „x“ an. Seit 0.9.9 fragt `find_ghostscript` über `waehle_ghostscript` bei mindestens zwei Fundstellen die Version ab. Auf einem PC mit echtem Ghostscript (Standardordner) sind es zwei, und die Attrappe wurde gestartet. Bis 0.9.8 gab es keine Versionsabfrage dabei; auf Rechnern ohne Ghostscript fiel es nicht auf.
### Neu
- `gs_startbar()` / `_ist_pe()`: Unter Windows wird eine `.exe` nur gestartet, wenn sie einen gültigen Programmkopf hat (MZ, PE-Kennung an der im Kopf genannten Stelle). Andere Dateitypen (`.bat`, Skripte) bleiben Sache von Windows.
- 9 neue Tests (`TestGsStartSicher0912`).
### Geändert
- `find_ghostscript()` übergeht ungültige `.exe`-Dateien (gelten als nicht gefunden: die Oberfläche bietet „Jetzt installieren“ an); `gs_version()` startet sie nie; `pdfa_umwandeln()` verweigert sie mit verständlichem Text.
- Der Test `test_eigener_pfad_hat_vorrang_…` ersetzt die Versionsabfrage und nutzt eine Attrappe mit gültigem Kopf (`_pe_attrappe`); er startet nichts Echtes mehr.
- Versionsnummer in Code, Oberfläche und Dateinamen (Spec `babierlos_bl_v0_9_12.spec`, Word-Diagnose `doc_diagnose_v0_9_12.py`), README, Handbuch, `codepruefer_geprueft.json`.
### Hinweis
- Nicht unter Windows geprüft: die Prüfung des Programmkopfs mit echten Ghostscript-Dateien und dass die Meldung nun ausbleibt. Bitte `run_test.bat` erneut ausführen; die 12 Tests mit echtem Ghostscript laufen dort erstmals, weil Ghostscript installiert ist.
- Nicht ausgeschlossen: Andere Tests, die in `bb_test_…` Attrappen unter Windows starten. Gefunden habe ich nur die genannte; die übrigen Ghostscript-Tests mit Skript-Attrappen sind unter Windows ausgeschaltet.
### Entfernt
- Nichts.

## 0.9.11 (01.11.2026)
Anlass: Prüfbericht des CodePruefer zu 0.9.10 vom 01.11.2026 16:00: ruff, pylint und bandit ohne Funde, mypy 23 Funde (mittel), alle in Code, der mit 0.9.10 neu kam.
### Geändert
- Versionsnummer in Code, Oberfläche und Dateinamen (Spec `babierlos_bl_v0_9_11.spec`, Word-Diagnose `doc_diagnose_v0_9_11.py`), README, `codepruefer_geprueft.json` (Einträge für `doc_diagnose_v0_9_11.py`). Das Handbuch nennt die Version und die EXE neu.
### Behoben
- `babierlos_kern.py` (`_seed_from`): Dieselbe Variable `er_labels` hielt erst Paare, dann Texte (mypy „List comprehension has incompatible type“). Jetzt `er_stufen` (Paare) und `er_labels` (Texte); Verhalten unverändert.
- Tests: `TestERechnungStamm0910` entlehnte `archiv` und `imp` aus `TestERechnung080` (22 mypy-Meldungen „Invalid self argument“). Beide Klassen erben jetzt von der gemeinsamen Basis `_ERechnungBasis`; Anzahl und Inhalt der Tests unverändert.
### Hinweis
- Ruff, mypy, Pylint und Bandit waren in der Arbeitsumgebung weiterhin nicht verfügbar: Dass die 23 Funde weg sind, ist nicht bestätigt, nur durch Lesen der Meldungen und Tests (918 OK) abgesichert. Der Prüfbericht zu 0.9.11 steht aus.
### Entfernt
- Nichts.

## 0.9.10 (01.11.2026)
Anlass: Punkt 2 des Konkurrenzvergleichs vom 01.11.2026 (Rechnungsnummer, Aussteller und Rechnungsdatum aus den Rechnungsdaten übernehmen) und der Prüfbericht des CodePruefer zu 0.9.9 (0 hoch, 4 mittel).
### Neu
- `babierlos_erechnung.xml_lesen()` liefert zusätzlich `aussteller` (CII/ZUGFeRD 1.x: `SellerTradeParty/Name`; UBL: `PartyLegalEntity/RegistrationName`, sonst `PartyName/Name`) und `datum` (Rechnungsdatum, `IssueDateTime` bzw. `IssueDate`). Fremder Text wird bereinigt (Steuerzeichen, Leerraum) und gekürzt (Aussteller 80, Nummer 60 Zeichen).
- Import: Der Aussteller wird Korrespondent (`korr_auto`), aber erst nach Regeln und sicherer Erkennung und nur bei eingeschalteter Korrespondent-Erkennung; eine vorhandene Schreibweise (Archiv oder Korrespondent-Einstellungen, ohne Rücksicht auf Groß/klein) hat Vorrang.
- Import: Das Rechnungsdatum aus den Rechnungsdaten ersetzt das Textdatum (`datum_quelle` = `erechnung`, in der Oberfläche „Rechnungsdaten der E-Rechnung“); nicht übernommen bei Datum in der Zukunft oder wenn unlesbar.
- Import: Die Rechnungsnummer geht in ein vorhandenes Textfeld mit dem Namen „Rechnungsnummer“ (ohne Rücksicht auf Groß/klein), mit Marke „automatisch“. Das Feld wird nie automatisch angelegt.
- Die Meldung „E-Rechnung erkannt: …“ nennt jetzt alle übernommenen Angaben.
- 17 neue Tests (`TestERechnungStamm0910`), darunter gegen die echten Beispieldateien.
### Geändert
- Nummer, Aussteller und Datum werden auch bei Gutschriften und anderen Währungen übernommen; der Betrag bleibt dort leer wie bisher.
- Die Testhilfe `_cii_xml` kennt `verkaeufer` und `datum` (Standard: nicht angegeben, bisherige Tests unverändert).
- Handbuch (E-Rechnungen, Grenzen, Verlauf), README, Versionsnummer in Code, Oberfläche und Dateinamen (Spec `babierlos_bl_v0_9_10.spec`, Word-Diagnose `doc_diagnose_v0_9_10.py`).
- `codepruefer_geprueft.json`: Einträge für `doc_diagnose_v0_9_10.py` (Umbenennung ändert den Schlüssel).
### Behoben
- Vier Hinweise SIM117 (verschachtelte `with`-Blöcke) in den Tests von 0.9.9 (`TestGsSperre099`).
### Hinweis
- Der Aussteller wird nur aus den genannten Feldern gelesen; fehlt der Name (etwa nur eine Kennung), bleibt der Korrespondent unverändert. In allen 6 mitgelieferten PDF-Beispielrechnungen und beiden XML-Beispielen wurde ein Name gefunden.
- Der Name des Verkäufers kann sich von Ihrem gewohnten Korrespondenten unterscheiden („Telekom Deutschland GmbH“ statt „Telekom“); Ihre Regeln und die sichere Erkennung haben deshalb Vorrang, sonst entstehen zwei Schreibweisen.
- Nicht unter Windows geprüft; EXE nicht gebaut. Ruff, mypy, Pylint und Bandit waren in der Arbeitsumgebung nicht verfügbar – der Prüfbericht zu 0.9.10 steht aus.
### Entfernt
- Nichts.

## 0.9.9 (01.11.2026)
Anlass: Prüfung der Ghostscript-Befunde am 01.11.2026 und Durchsicht des Aufrufwegs im Code. Zwei Befunde: (1) Die Mindestfassung 10.05.0 war zu niedrig: Die CVE-Liste von Artifex (ghostscript.com/releases/cve) nennt Korrekturen erst in 10.06.0 und in 10.08.0 (Release 08.09.2026). Eine Mitteilung von Ubuntu vom 21.10.2026 (USN-8949-1) beschreibt zudem Speicherfehler bei PostScript und Schriften, die laut Mitteilung möglicherweise Sandbox-Umgehung und Codeausführung erlauben; Ubuntu hat dafür auch Pakete auf Basis von 10.07.1 korrigiert. (2) Die Mindestfassung wurde nur in der Oberfläche (`web/app.js`) erzwungen. Der Import mit eingeschaltetem „Beim Import in PDF/A umwandeln“ (auch aus dem überwachten Eingangsordner) und `pdfa_dokument` riefen ein zu altes Ghostscript trotzdem auf. Außerdem nahm `find_ghostscript` den ersten Treffer: Ein alter Eintrag verdeckte eine neu installierte Fassung, und der Knopf „Herunterladen und installieren“ hätte nichts geändert.
### Neu
- `gs_sperre_grund()` und `gs_zu_alt_text()`: ein Text für Sperre, Meldungen und Oberfläche, der erklärt, warum die Aktualisierung wichtig ist und was geschieht (Dokumente bleiben unverändert, Import läuft ohne PDF/A weiter).
- `waehle_ghostscript()`: aus den gefundenen Dateien die erste mit tauglicher Fassung wählen; ein einziger Treffer wird ohne Versionsabfrage übernommen, eine nicht lesbare Fassung gilt wie bisher als tauglich, sind alle zu alt, wird die neueste gewählt (damit die Oberfläche „zu alt“ statt „nicht gefunden“ sagt).
- Oberfläche: Sperrdialog `gsSperreDialog` mit Erklärung, Knopf „Jetzt aktualisieren“ (bzw. „Jetzt installieren“ bei fehlendem Ghostscript), Link zur Download-Seite und „Später“. Der Knopf löst ohne weitere Rückfrage den Weg aus, den der Dialog selbst beschreibt (Zustimmung = Klick); `gsInstallLos()` ist der gemeinsame Ablauf (Laden, Signaturprüfung, Start).
- Systemprüfung: Hinweis, wenn „Beim Import in PDF/A umwandeln“ eingeschaltet, Ghostscript aber zu alt ist.
- 19 neue Tests (`TestGsSperre099`).
### Geändert
- `GS_MINDEST` von 10.05.0 auf **10.08.0**.
- `pdfa_umwandeln()` prüft als Erstes die Fassung und startet ein zu altes Ghostscript nie; jeder Weg (Import, Eingangsordner, Einzeldokument, Sammelaktion) läuft hier durch.
- `find_ghostscript()` wählt über `waehle_ghostscript()`; der eigene Pfad aus den Einstellungen behält den Vorrang, solange seine Fassung tauglich ist.
- `ghostscript_info()` liefert zusätzlich `gesperrt` und `erklaerung`.
- Einstellungen → Import: Der Schalter „Beim Import automatisch in PDF/A-2b umwandeln“ ist abgeschaltet (mit Hinweis), solange Ghostscript fehlt oder zu alt ist und der Schalter nicht schon an war. Der Knopf im Abschnitt öffnet den Sperrdialog; die Erklärung steht auch im Abschnitt.
- Der Test `test_mindestversion` (TestGhostscriptSuche090) hielt 10.05.0 als Untergrenze fest und wurde bewusst auf 10.08.0 umgestellt.
- Handbuch (PDF/A, Fehlersuche, Verlauf), README, Versionsnummer in Code, Oberfläche und Dateinamen (Spec `babierlos_bl_v0_9_9.spec`, Word-Diagnose `doc_diagnose_v0_9_9.py`).
- `codepruefer_geprueft.json`: Einträge für `doc_diagnose_v0_9_9.py` (Umbenennung ändert den Schlüssel).
### Behoben
- Ein zu altes Ghostscript wurde beim Import und bei `pdfa_dokument` trotz der Mindestfassung benutzt (nur die Oberfläche prüfte).
- Ein alter Treffer im Suchpfad oder in den Einstellungen verdeckte eine neu installierte, taugliche Fassung.
### Hinweis
- Nicht belegt: ob 10.08.0 jeden Befund aus der Ubuntu-Mitteilung behebt. Die dort genannte Kennung CVE-2026-101258 steht nicht in der Artifex-Liste; die Liste nennt für 10.08.0 fünf Kennungen. Die Mindestfassung beruht auf der Artifex-Liste.
- Die Artifex-Liste gibt nur die Fassung der Korrektur an, nicht die betroffenen Fassungen und keine Daten; die einzelnen Einträge bei cve.org wurden nicht geprüft.
- Ob die Befunde über den Aufrufweg von Babierlos-BL erreichbar sind (PDF-Eingabe, `-dSAFER`, eigene PostScript-Datei für das Farbprofil), ist nicht untersucht; die Sperre gilt vorsorglich.
- Getestet unter Linux mit Attrappen für Ghostscript und im Browser; die 12 Tests mit echtem Ghostscript liefen nicht (übersprungen, in der Arbeitsumgebung ist keins installiert) (Chrome, Oberfläche mit simulierter Fassung 10.06.0, fehlend und 10.08.0). Nicht unter Windows geprüft: der Weg „Jetzt aktualisieren“ bis zum Installer und die Auswahl bei mehreren echten Installationen (Standardorte unter `Programme\gs`).
### Entfernt
- Nichts.

## 0.9.8 (31.10.2026)
Anlass: Ghostscript-Download in der Windows-Sandbox: rote Meldung „Der Download konnte nicht gespeichert werden (PermissionError)“, obwohl der Installer geladen war. Ursache nach Nutzerauskunft: Das Setup-Fenster lag hinter anderen Fenstern, der Nutzer klickte erneut; der zweite Lauf wollte die vom laufenden Installer gehaltene Datei überschreiben. Zweitursache (Virenscanner hält die frische Datei beim Umbenennen) ist möglich, am Zielrechner nicht belegt.
### Neu
- `installer_laeuft()` (über `tasklist`): Solange das zuvor gestartete Setup läuft, startet `gs_install_starten` keinen zweiten Download; die Meldung nennt Taskleiste und Alt+Tab.
### Geändert
- Meldung nach dem Start des Installers weist auf das mögliche verdeckte Fenster hin.
- `herunterladen()`: Ordner anlegen innerhalb der Fehlerbehandlung; Umbenennen wird bis zu 10-mal im Abstand von 1 s wiederholt (`_umbenennen`), bleibt die Zieldatei gesperrt, wird unter Ersatznamen (`…_HHMMSS.exe`) gespeichert; die Fehlermeldung nennt Schritt und Ursache („Zugriff verweigert, Windows-Fehler 5“), ohne Pfad; das Protokoll nennt zusätzlich den Ordner. Ausnahmen werden mit `from e` verkettet.
- Handbuch (Ghostscript, Fehlersuche, Verlauf), README, Versionsnummer in Code, Oberfläche und Dateinamen (Spec `babierlos_bl_v0_9_8.spec`, Word-Diagnose `doc_diagnose_v0_9_8.py`).
- `codepruefer_geprueft.json`: Einträge für `doc_diagnose_v0_9_8.py` (Umbenennung ändert den Schlüssel).
### Behoben
- Zweiter Klick auf „Herunterladen und installieren“ bei offenem Setup endete mit PermissionError.
### Hinweis
- Nicht belegt: ob bei dem Nutzer zusätzlich ein Virenscanner beteiligt war. Tests simulieren die Sperre (`os.replace` mit PermissionError); ein echter Windows-Lauf steht aus.
### Entfernt
- Nichts.

## 0.9.7 (31.10.2026)
Anlass: Auswertung des Prüfberichts vom 31.10.2026: Die Standard-Adresse der Versionsdatei war `http://` (bei der Einführung 0.5.0 lief die Website noch ohne HTTPS). replikant.net liefert nach Auskunft des Nutzers jetzt https aus (von hier nicht geprüft).
### Neu
- Nichts.
### Geändert
- `UPDATE_URL_STANDARD` ist jetzt `https://replikant.net/babierlos_bl_version.json`. Die bisher gespeicherte http-Standardadresse (`UPDATE_URL_ALT_HTTP`) wird beim Laden der Einstellungen und beim Import zur https-Adresse; eigene Adressen bleiben unverändert (Test `TestUpdateAdresseHttps097`).
- Handbuch (Einstellung „Adresse der Versionsdatei“, Beispiel, Verlauf), README, Kommentare in `babierlos_update.py`, Versionsnummer in Code, Oberfläche und Dateinamen (Spec `babierlos_bl_v0_9_7.spec`, Word-Diagnose `doc_diagnose_v0_9_7.py`).
- `codepruefer_geprueft.json`: 37 Funde des Prüfberichts vom 31.10.2026 mit Begründung als harmlos eingetragen (1879 Einträge).
### Behoben
- Nichts.
### Hinweis
- Wer die Adresse von Hand auf eine andere http-Adresse gestellt hatte, behält sie. Ist die https-Adresse nicht erreichbar, erscheint die bekannte Meldung „Website nicht erreichbar …“; unter „Einstellungen“ lässt sich die Website-Abfrage ausschalten.
### Entfernt
- Nichts.

## 0.9.6 (31.10.2026)
Anlass: Beim ersten Start in der Windows-Sandbox (frisches Windows, kein Python) scheiterte der Ghostscript-Download mit „Die Release-Liste ist nicht erreichbar ([SSL: CERTIFICATE_VERIFY_FAILED] unable to get local issuer certificate)“. Gleicher Fehler wie bei Photma-BL 0.10.21 (dort behoben in 0.10.22).

Ursache (nach Quelltext, auf dem Zielrechner noch nicht bestätigt): Alle Internetaufrufe nutzten `urllib.request.urlopen` mit dem Standard-Kontext, der nur den Windows-Zertifikatsspeicher liest, wie er gerade ist. Windows lädt fehlende Wurzelzertifikate erst bei Bedarf nach; ein eigener Zertifikatsspeicher war nicht eingebaut.
### Neu
- `babierlos_kern.ssl_kontext()`: prüft gegen den Windows-Zertifikatsspeicher **und** die Wurzelzertifikate von certifi; Zertifikats- und Rechnernamenprüfung bleiben immer an (Test verhindert Abschalten). `url_oeffnen()` ist die einzige Stelle für ausgehende https-Aufrufe (Test).
- certifi in `requirements.txt`; `start_babierlos_bl.bat` bietet es nach Zustimmung zur Installation an, `build_babierlos_bl.bat` bricht ohne certifi ab, die `.spec` bindet `cacert.pem` ein.
### Geändert
- Ghostscript-Abfrage und -Download sowie Versionsabfrage verwenden `ssl_kontext()`. Bei Zertifikatsfehlern erscheint eine verständliche Meldung mit möglichen Ursachen und der technischen Meldung; das Protokoll nennt die Herkunft der Zertifikate.
- Handbuch (Fehlersuche, Verlauf), README, Versionsnummer in Code, Oberfläche und Dateinamen (Spec `babierlos_bl_v0_9_6.spec`, Word-Diagnose `doc_diagnose_v0_9_6.py`).
### Behoben
- Ghostscript-Download und Versionsabfrage auf frischem Windows ohne vorher geladene Wurzelzertifikate.
### Hinweis
- certifi steht (anders als bei Photma-BL) nicht in `PAKET_MINDEST` und damit nicht in der Systemprüfung; ohne certifi fällt das Programm auf den Windows-Speicher zurück.
### Entfernt
- Nichts.

## 0.9.5 (29.10.2026)
Anlass: Vormerkung vom 29.10.2026 (gleiche Maßnahme wie Photma-BL 0.10.5): Laufzeitfehler der Bedienoberfläche (`web/app.js`, ca. 287 KB, ungetypt) waren bisher nirgends erfasst. Geklärt vorab: Babierlos-BL schreibt ein Protokoll (`babierlos.log`, `K.log()`, Rotation bei etwa 1 MB, rund 120 Aufrufe); nur JavaScript-Fehler fehlten.
### Neu
- **Fehler der Oberfläche im Protokoll.** `app.js` fängt `error` und `unhandledrejection` und meldet an den neuen Endpunkt `POST /api/oberflaeche/fehler`; `babierlos_kern.oberflaeche_fehler_loggen()` schreibt Zeilen mit „[Oberfläche]“ in `babierlos.log`.
- **Schutz des Endpunkts wie bei allen anderen:** Sitzungs-Schlüssel (Cookie oder Kopfzeile), Host- und Herkunftsprüfung; Größe der Anfrage höchstens 16 KB (geprüft, bevor gelesen wird; negative oder unsinnige Content-Length ergibt 400).
- **Datenschutz im Protokoll:** Dateipfade (auch mit Leerzeichen, UNC, `file://`) werden zu `<Pfad>`, Adressen zum Dateinamen der Programmdatei (sonst `<Adresse>`, ohne Port und ohne Schlüssel), Textstücke aus „… is not valid JSON“ zu `<Text>`, Suchmuster aus „Invalid regular expression“ zu `<Muster>`; Zeilenumbrüche und Steuerzeichen werden entfernt, sodass eine Meldung keine Protokollzeile fälschen kann.
- **Begrenzung:** Meldung 300 Zeichen, Aufrufliste 600, Quelle 200; im Browser höchstens 20 Meldungen je Seitenaufruf und dieselbe Meldung einmal je Minute; im Server insgesamt höchstens 30 je Minute und dieselbe (bereinigte) Meldung einmal je Minute. `ResizeObserver loop …` wird nicht gemeldet.
### Geändert
- Handbuch (Protokoll, Fehlersuche, Verlauf), README, Versionsnummer in Code, Oberfläche und Dateinamen (Spec `babierlos_bl_v0_9_5.spec`, Word-Diagnose `doc_diagnose_v0_9_5.py`).
### Grenzen (bekannt, nicht behoben)
- Meldungstexte, die das Programm selbst erzeugt (z. B. Serverfehler wie „… nicht gefunden“, die ein Dokument nennen könnten), werden nur von Pfaden und Adressen gereinigt, nicht inhaltlich gefiltert. Das Handbuch rät, die Zeilen vor dem Weitergeben durchzusehen.
- Nur unbehandelte Fehler werden erfasst; Fehler, die der Code abfängt und als Meldung zeigt, stehen weiterhin nur dort. Eine Schaltfläche „Protokoll öffnen“ gibt es nicht (nicht gewünscht/entschieden).
- Nicht unter Windows geprüft (EXE-Bau, Edge/Chrome/Firefox). Im Sandkasten mit Chromium geprüft: Eine frisch geladene Seite erzeugt keinen Fehler; ein absichtlich ausgelöster Fehler und eine abgelehnte Zusage erscheinen im Protokoll.
### Tests
- Neue Klassen `TestOberflaecheFehler095` (Kern), `TestOberflaecheFehlerServer095` (HTTP: Schlüssel, Host, Herkunft, Größe, Content-Length, kaputtes JSON, Schlüssel nie im Protokoll), `TestOberflaecheFehlerJs095` (Quelltext und Verhalten mit Node), `TestOberflaecheFehlerChromium095` (echter Browser). Alle rot gegen 0.9.4.

## 0.9.4 (29.10.2026)
Anlass: Entscheidung des Nutzers (29.10.2026): Die eigene Lizenzangabe (MIT, eingeführt in 0.7.2) soll aus dem Programm; die Lizenzen eingebetteter Fremdbestandteile bleiben.
- **Entfernt:** Datei `LICENSE`; Konstante `LICENSE_NAME` und Schlüssel `lizenz` der Schnittstelle; Zeile „Lizenz“ im Dialog „Über Babierlos-BL“; Hinweise in `LIES-MICH-ZUERST.txt`, `version_info.txt` (EXE-Eigenschaften), README, Handbuch und Kopf von `babierlos_kern.py`; `LICENSE` in `.spec` (EXE) und in der Dateiprüfung des Bau-Skripts. Die Verlaufsabschnitte von README und Handbuch sind sachlich umformuliert, dieser Eintrag und die älteren Einträge unten bleiben als Geschichte.
- **Geblieben:** Urheber, Copyright 2026, Haftungsausschluss („auf eigene Gefahr“), `THIRD-PARTY-NOTICES.txt` (Lizenzen von Pillow, pypdf, pypdfium2, pi-heif mit libheif/libde265, PyInstaller sowie Hinweise zu Tesseract, LibreOffice, Ghostscript; im Programm unverändert nur um den Satz zur eigenen Lizenz gekürzt) und `testdaten\erechnung\LICENSE-Apache-2.0.txt` (Lizenz der Testdatei).
- **Folge, bewusst so:** Ohne Lizenzangabe gilt für neue Fassungen das gesetzliche Urheberrecht (alle Rechte beim Autor). Bereits weitergegebene Fassungen 0.7.2 bis 0.9.3 bleiben für die, die sie haben, unter der MIT-Lizenz.
- Tests: neue Klasse `TestKeineEigeneLizenz094` (5 Tests, 4 rot gegen 0.9.3); drei Prüfungen in `TestLizenzUndMindestversionen091` angepasst. Versionsnummer in allen Begleitdateien gezogen (Spec `babierlos_bl_v0_9_4.spec`, Word-Diagnose `doc_diagnose_v0_9_4.py`).
- **Nicht geprüft:** EXE nicht gebaut (Windows nötig); `codepruefer_geprueft.json` unverändert (Zeilen geänderter Dateien können sich verschoben haben); Website replikant.net nicht angefasst (das lokale Abbild der Kachel enthielt keine Lizenzangabe, hatte aber nur Stand 0.7.0; die Versionsdatei dort ist veraltet).

## 0.9.3 (26.10.2026)
Anlass: Prüfbericht von CodePruefer-BL 0.1.4 (Stufe „gründlich“) über den Ordner mit dem Stand 0.9.2: 4787 Meldungen (224 hoch). Davon sind 2489 Doppelte – der geprüfte Ordner enthielt neben dem Programm eine vollständige Kopie unter `testdaten\` sowie die Word-Diagnose früherer Versionen. Übrig blieben 2298 verschiedene Funde (884 im Programmcode, 1414 in Tests; 111 „hoch“).
- **Beurteilung (Claude, Quelltext gelesen):** Kein Fund war ein Fehler, der sich im Betrieb zeigen konnte. Die „hohen“ Funde sind pylint-Fehlalarme (Typ nicht erkannt: `beste`, `self.ocr`, Rückrufe mit `None`-Vorgabe, POSIX-Zweig `os.killpg`, Attribute in Testklassen und Attrappen, `cv2`-Member in einem Werkzeug) und fünfmal SHA-1.
- **Behoben, weil billig und sicherer (Verhalten unverändert):**
  - `Image.LANCZOS` → `Image.Resampling.LANCZOS` (Programm, Test, Werkzeuge; 17 Funde). Die alten Kurznamen sind seit Pillow 9.1 Altnamen; eine neue Pillow-Fassung darf sie entfernen.
  - SHA-1 (5 Stellen: Ordnerschlüssel des Index, Änderungserkennung, Themen-/Zusammenführungs-Kennungen) nur noch über `_sha1()` mit `usedforsecurity=False`; die Werte bleiben gleich (Test mit bekanntem Wert).
  - `_meta_wiederherstellen_aus_pdf`: Passt der Dateiname nicht zum Archivmuster, gibt es jetzt `ValueError` statt `AttributeError` auf `None`. Der Aufrufer prüft das Muster schon; es war eine Reserve. Der Aufrufer fängt Fehler je Eintrag.
- **Als harmlos eingetragen, mit Begründung:** `codepruefer_geprueft.json` (Format von CodePruefer-BL, 1739 Einträge – gleiche Meldung in gleicher Codezeile zählt einmal). Gründlich einzeln gelesen: alle „hohen“ Funde im Programmcode, `union-attr`/`index`/`call-arg`, SQL (B608), XML (B314/B405), `urlopen` (B310), Prozessaufrufe (B603/B606/B607), Schleifen-Funktionen (B023/W0640), offene Datei (SIM115), Zufall (B311). Die Massengruppen (breite `except`, `W0212`, Typhinweise von mypy in Tests, Stilregeln) sind **nach Fundart** begründet, nicht Zeile für Zeile; in den Programmdateien wurden die Arten, die Fehler verbergen könnten (`union-attr`, `index`, `operator`, `assignment`, `call-*`, SQL, XML, Prozesse, Schleifen-Funktionen), einzeln gelesen; `attr-defined` (73) und `var-annotated` (48) im Programmcode nur nach Muster (`None`-Vorgabe der Server-Handler-Attribute, fehlende Typangaben), in Tests nur nach Art.
  - Wichtigste Begründungen: XML aus Fremddateien wird vorab auf `<!DOCTYPE`/`<!ENTITY` geprüft; SQL-Bausteine stammen aus festen Listen, Werte laufen über `?`; `urlopen` nur auf `http://127.0.0.1`; Prozessaufrufe ohne Shell mit fester Argumentliste; die Funktionen in Schleifen laufen sofort in derselben Runde.
- **Nicht geprüft:** Ruff, mypy, pylint und Bandit konnten in der Arbeitsumgebung nicht installiert werden (PyPI nicht erreichbar) – der Bericht wurde nicht erneut erzeugt. Dass die behobenen Funde verschwinden und keine neuen auftreten, ist daher offen: bitte CodePruefer-BL einmal über den neuen Ordner laufen lassen.
- **Hinweis zum Arbeitsordner:** Der geprüfte Ordner enthielt `testdaten\*.py` (Kopie des Programms) und `werkzeuge\doc_diagnose_v0_7_1/0_9_0/0_9_1.py` – bitte entfernen; im ZIP sind sie nicht enthalten, sie verdoppeln nur den Bericht.
- **Nachtrag (gleicher Tag, Version bleibt 0.9.3):** Erneuter Prüfbericht über 0.9.3: 5 neue Meldungen, alle harmlos – 2× pylint E1101 zu `self.ocr` (Fehlalarm: `None` oder `K.Ocr`, durch `if not self.ocr` gedeckt), 2× W0212 (Test ruft Hilfsfunktionen absichtlich direkt auf), 1× mypy Typangabe im Test (behoben: `schluessel: set[str]`). Programmcode unverändert; Prüfliste jetzt 1743 Einträge. Keine neue Version, da kein Verhalten betroffen ist. Der Bericht wurde hier nicht neu erzeugt.
- Tests: 4 neue (`TestPruefbericht093`; 3 rot gegen 0.9.2). Versionsnummer in allen Begleitdateien gezogen (Spec `babierlos_bl_v0_9_3.spec`, Word-Diagnose `doc_diagnose_v0_9_3.py`).

## 0.9.2 (26.10.2026)
- **Nur Tests korrigiert, Programm unverändert.** Erster Lauf der 817 Tests unter Windows (Python 3.14, Pillow 13.0.0, pypdf 6.21.2, pypdfium2 5.14.0): 814 bestanden, 16 übersprungen, 3 Fehlschläge – alle drei waren Annahmen der Tests über den Rechner, kein Programmfehler:
  - `TestGhostscriptSuche090.test_nichts_gefunden`: fand das auf dem Rechner installierte Ghostscript an einem Standardort (`Programme\gs\…`). Der Test blendet jetzt `ProgramFiles`, `ProgramFiles(x86)` und `LOCALAPPDATA` aus.
  - `TestHeifExe061.test_hinweis_exe` und `test_hinweis_python`: sperrten nur `pi_heif`; die Systemprüfung weicht in der Python-Variante auf das installierte `pillow_heif` aus (gewollt seit 0.7.2). Die Tests sperren jetzt beide Namen.
- Damit erstmals unter Windows bestätigt: Die neuen Mindestversionen (Pillow 13.0.0, pypdf 6.21.2, pypdfium2 5.14.0 auf Python 3.14) laufen mit dem Programm durch die gesamte Testreihe. Weiterhin ungeprüft: EXE-Bau, Start-Skripte, Ghostscript-Installation durch das Programm, Python-3.11-Zweig.
- Versionsnummer in allen Begleitdateien gezogen (Spec `babierlos_bl_v0_9_2.spec`, Word-Diagnose `doc_diagnose_v0_9_2.py`).

## 0.9.1 (26.10.2026)
- **Fehler behoben: „nullnull“ oben im Hilfe-Menü.** Ursache: In `web/app.js` (`renderTools`) wurde das Menü mit `menu.append(…)` gefüllt, und zwei Einträge („Neue Version …“ und die Trennlinie) lauten ohne bekannte neue Version `null`. Das DOM-`append()` macht aus `null` den Text „null“ – die eigenen Hilfen `h()`, `put()` und `fill()` lassen `null` weg, `append()` nicht. Meldung des Nutzers; sichtbar in `start_babierlos_bl.pyw` ebenso wie in der EXE, weil die Oberfläche dieselbe ist. Behebung: `put(menu, …)`.
- **Gleicher Fehler zweites Mal gefunden:** Dialog „Auf Themen umstellen“, `out.replaceChildren(…)` mit letztem Argument `… : null` – zeigte „null“ unter der Vorschau, wenn kein Tag entfällt. Jetzt `fill(out, …)`.
- Tests: neue Klasse `TestHilfeMenue091` durchsucht `web/app.js` nach direkten `append`/`prepend`/`replaceChildren`/`before`/`after`-Aufrufen mit Argumenten, die `null`, `undefined` oder `false` liefern können (rot vor der Korrektur: 3 Fundstellen; grün danach), samt Gegenprobe der Suche. Zusätzlich in Chromium geprüft (nicht Teil des ZIPs): Hilfe-Menü vorher „nullnullHandbuch öffnen …“, nachher „Handbuch öffnen …“, keine JavaScript-Fehler.
- **Verlorene Änderungen aus 0.7.2 zurückgeholt.** 0.8.0, 0.8.1 und 0.9.0 waren aus 0.7.1 weitergebaut worden, nicht aus 0.7.2; deshalb fehlten in 0.9.0: `LICENSE` (MIT), `THIRD-PARTY-NOTICES.txt` (um Ghostscript ergänzt, Stand 26.10.2026), `testpaket/` (Testplan und Fragebogen für Fremdrechner), pi-heif statt pillow-heif in Spec und Bau-Skript (Lizenzdateien werden in die EXE gepackt, Bau-Skript prüft ihr Vorhandensein), der Hinweis „nicht GoBD-konform, Beta“ in README und Handbuch (Grenzen, Haftung, Lizenz) und der Dialog-Abschnitt „Was das Programm nicht ist“. Die Änderungen wurden als Differenz 0.7.1 → 0.7.2 auf 0.9.0 angewendet; abgelehnte Teile von Hand angepasst. Die Aussage „kein PDF/A“ wurde dabei an 0.9.0 angeglichen: PDF/A-2b gibt es auf Wunsch mit Ghostscript.
- **Mindestversionen angehoben (Anlass: Bereitschaftsbericht vom 26.10.2026):** Pillow ab **13.0.0** (Release 16.10.2026; behebt laut Release-Notes u. a. die kritischen CVE-2026-96639, -112398, -112403) und pypdf ab **6.21.2** (Release 21.10.2026; die Empfehlung des Berichts „ab 6.18.0“ reichte nicht: 6.18.1 behebt GHSA-g9cg-prrw-2r8q, 6.20.x/6.21.x begrenzen weiteren Rechenaufwand; laut Snyk hat 6.21.2 keine bekannte Lücke). pypdfium2 bleibt bei 5.13.0 – dazu fand sich keine Meldung, geprüft nur über Suchtreffer. Geändert in `requirements.txt` und `PAKET_MINDEST`.
- **Python ab 3.11 nötig:** Pillow 13 unterstützt Python 3.10 nicht mehr (laut Release-Notes). Angepasst: `start_babierlos_bl.bat` (Suche und Hinweistext), `build_babierlos_bl.bat`, Systemprüfung, README, Handbuch. Wer nur Python 3.10 hat, bekommt vom Start-Skript das Angebot, eine neuere Fassung zu installieren (nach Rückfrage, wie bisher).
- **Nicht geprüft:** die neuen Paketversionen selbst (PyPI ist aus der Arbeitsumgebung nicht erreichbar; die Tests liefen mit den dort installierten Fassungen Pillow 12.3.0 und pypdf 6.17.0, also unter den neuen Mindestwerten; die Paketprüfung prüft ihre Logik mit vorgegebenen Versionen und wird dadurch nicht berührt), das Verhalten von Pillow 13 mit dem Programm (Entfernungen in den Release-Notes betreffen u. a. 16-Bit-PNG-Speichern, ICO-Größen), alles unter Windows (Start-Skripte, EXE-Bau, Python-3.11-Prüfung).
- Tests (Linux-Sandkasten, Python 3.13): 817 Tests, davon 12 übersprungen (10 ohne Ghostscript, 2 nur unter Windows), alle übrigen bestanden – auch aus dem entpackten ZIP. Neu: `TestHilfeMenue091` (3) und `TestLizenzUndMindestversionen091` (7), beide gegen den Stand 0.9.0 gegengeprüft (dort rot, bis auf die Selbstprobe der Suche). Angepasst: `test_paketversionen` (Mindestwerte aus `PAKET_MINDEST` statt fester Zahlen).
- Versionsnummer in allen Begleitdateien gezogen (Spec `babierlos_bl_v0_9_1.spec`, Word-Diagnose `doc_diagnose_v0_9_1.py`).

## 0.9.0 (25.10.2026)
- **PDF/A (Schritt 2 des Vergleichs mit Paperless-ngx; Zweck: Langzeitlesbarkeit im privaten Gebrauch, PDF/A-2b genügt).** Die Archiv-PDF eines Dokuments lässt sich mit **Ghostscript** in PDF/A-2b umwandeln: einzeln („Nach PDF/A umwandeln“ im Dokument), für mehrere Dokumente (Knopf „PDF/A“ in der Auswahlleiste) oder automatisch beim Import (neue Einstellung „Beim Import in PDF/A umwandeln“, Standard **aus**). Das Original im Ordner „originale“ bleibt immer unverändert; im Dokument steht ein Vermerk „PDF/A-2b“.
- **Ghostscript ist optional und nicht in der EXE** (Lizenz AGPL, Größe, Sicherheitsupdates). Es wird wie LibreOffice gesucht, bei **jedem Aufruf neu** (kein Neustart nach einer Installation): eingetragener Pfad → Ordner `Ghostscript` neben dem Programm → Suchpfad → Standardorte (`Programme\gs\gs*\bin`, `Programme (x86)`, `%LOCALAPPDATA%\Programs`). Mindestfassung 10.05.0 (ältere haben bekannte Sicherheitslücken beim Öffnen präparierter PDFs).
- **Fehlt Ghostscript, fragt das Programm** (Knopf oder Systemprüfung), ob es den offiziellen Windows-Installer laden und installieren soll. Nur nach Ja: neues Modul `babierlos_gsinstall.py` erfragt die neueste Fassung bei GitHub (`ArtifexSoftware/ghostpdl-downloads`), nur https-Adressen bei github.com, Größenbegrenzung, Größe mit der Angabe des Release verglichen; Windows prüft die digitale Signatur (gültig **und** Herausgeber Artifex), sonst wird die Datei gelöscht und nichts gestartet; danach startet der Installer wie bei Doppelklick (Sie bestätigen die Administratorrechte selbst). SHA-256 des Installers steht im Protokoll. Das ist die **zweite Netzverbindung** des Programms (neben der Versionsabfrage) und entsteht nur auf Ihr Ja.
- Umwandlung: `gs -dPDFA=2` mit eigener Definitionsdatei und dem sRGB-Farbprofil von Ghostscript (ohne Farbprofil entsteht kein gültiger OutputIntent), `-dSAFER`, mit Zeitlimit; Arbeit in einem Unterordner, das Archiv bleibt bei jedem Fehler unverändert. Übernommen wird das Ergebnis nur, wenn die eigene Prüfung besteht: Seitenzahl gleich, mindestens 80 % des bisherigen Textes noch vorhanden, Kennzeichnung (`pdfaid`) in den Metadaten, Farbprofil (OutputIntent), alle Schriften eingebettet, nicht verschlüsselt, keine Anhänge. Ändern sich Text oder Seiten des Dokuments später (Texterkennung neu, Seiten bearbeiten), entfällt der Vermerk, weil die PDF neu entsteht.
- **E-Rechnungen werden nicht umgewandelt** (und verschlüsselte PDFs auch nicht): PDF/A-2 erlaubt nur PDF/A-Anhänge, der XML-Anhang ginge verloren. Meldung statt Umwandlung.
- **Grenzen, ehrlich:** Die Prüfung ist eine **eigene Teilprüfung**, kein Lauf mit einem PDF/A-Validator (veraPDF stand nicht zur Verfügung) – also **keine Zusage, dass jede Datei streng gültiges PDF/A ist**, und es ist keine revisionssichere Archivierung (GoBD). Geprüft wurde mit selbst gebautem Ghostscript 10.09.0 unter Linux; **unter Windows ungeprüft**: Suche der Installation, Fundort des Farbprofils (`iccprofiles\srgb.icc`), Download, Signaturprüfung und Start des Installers.
- Einstellungen: neuer Abschnitt „PDF/A“ im Reiter Import (Zuordnung der Abschnitte zu den Reitern angepasst; der Test dazu erwartet jetzt 17 statt 16 Abschnitte).
- Tests: neue Klassen für Suche, Einstellungen, Umwandlung mit echtem Ghostscript (übersprungen, wenn keines da ist), E-Rechnung bleibt unverändert, Vermerk entfällt nach Änderung, Installationsablauf mit nachgebildetem Netz/Signatur.
- Versionsnummer in allen Begleitdateien gezogen (Spec `babierlos_bl_v0_9_0.spec`, Word-Diagnose `doc_diagnose_v0_9_0.py`); `babierlos_gsinstall.py` in Dateiliste des Bau-Skripts und `hiddenimports` aufgenommen.

## 0.8.1 (25.10.2026)
- Anlass: Es lagen keine echten E-Rechnungen vor; 0.8.0 war nur an selbst erzeugtem XML getestet. Der Leser wurde deshalb an echten Beispieldateien fremder Herkunft geprüft: Mustang-Projekt (36 PDF-Dateien, davon 21 mit lesbarer Rechnung) und KoSIT-XRechnung-Testsuite (86 XML-Dateien, UBL und CII). Alle 86 XML-Dateien wurden gelesen; UBL- und CII-Fassung derselben Rechnung ergaben jeweils dieselben Werte. Bei 20 PDF-Rechnungen mit gelesenem Betrag wurde dieser mit dem sichtbaren Text verglichen (Skript, nicht von Hand): 18 stimmen überein; eine Datei hat keinen Text, eine weicht um einen Cent ab (siehe unten). Die 21. ist die Gutschrift mit negativen Beträgen.
- **Gefunden und behoben:** ZUGFeRD 1.x (Wurzel `CrossIndustryDocument`, 2014–2019, Anhang meist `ZUGFeRD-invoice.xml`) wurde nicht erkannt. Solche Rechnungen sind in älteren Archiven häufig. Jetzt gelesen (Format „zugferd1“).
- **Beobachtet, nicht geändert:** (1) Eine Testrechnung nennt im Text 963,12 €, im XML 963.11. Das XML gilt (es ist der maßgebliche Teil); die Marke „automatisch – bitte prüfen“ bleibt. (2) Eine französische Gutschrift trägt Rechnungsart 380 mit negativen Beträgen; sie wird, wie jeder negative Betrag, nicht eingetragen. (3) Bestellungen im Format Order-X werden korrekt nicht als Rechnung gelesen.
- Tests: `TestERechnungEcht080` mit echten Dateien (sechs PDF- und zwei XML-Dateien unter `testdaten/erechnung/`, Herkunft und Apache-2.0-Lizenz in `testdaten/HERKUNFT.txt` und `LICENSE-Apache-2.0.txt`), dazu ein Test für ZUGFeRD 1.x. Die Dateien sind unverändert und werden nur gelesen.
- Versionsnummer in allen Begleitdateien gezogen (Spec `babierlos_bl_v0_8_1.spec`, Word-Diagnose `doc_diagnose_v0_8_1.py`).

## 0.8.0 (25.10.2026)
- **E-Rechnung lesen (Schritt 1 des Vergleichs mit Paperless-ngx).** Enthält eine PDF ein XML mit Rechnungsdaten (ZUGFeRD, Factur-X, XRechnung im CII- oder UBL-Format), trägt der Import **Betrag und Fälligkeit** daraus ein – exakt statt aus dem Text geschätzt. Neues Modul `babierlos_erechnung.py` (reines Python, nur `pypdf` und die Standardbibliothek; keine neue Abhängigkeit).
- Regeln: Betrag = zu zahlender Betrag (BT-115), sonst Gesamtbetrag brutto (BT-112); nur EUR; Gutschriften (Rechnungsart 81, 83, 261, 262, 296, 308, 381, 396, 420, 458, 532), Zahlbetrag 0 und andere Währungen tragen nichts ein – und es wird auch nicht aus dem Text nachgeraten. Fälligkeit nur bei genau einem Termin (Raten: keiner) und nur, wenn er noch nicht vorbei ist (wie bisher bei Text-Vorschlägen); steht kein Termin in den Rechnungsdaten, gilt eine eindeutige Angabe im Text. Der Dokumenttyp spielt bei E-Rechnungen keine Rolle.
- Erkennung am Inhalt, nicht am Anhangsnamen: jeder `.xml`-Anhang (höchstens 20 geprüft), dessen Wurzel `CrossIndustryInvoice` oder `Invoice` heißt.
- **Sicherheit:** Der Anhang stammt aus einer fremden Datei. Größe höchstens 5 MB; nur UTF-8; XML mit `<!DOCTYPE` oder `<!ENTITY` wird nie geparst (Schutz vor Entitätsbomben und externen Entitäten); jede Ausnahme beim Lesen führt nur zu „keine E-Rechnung“, der Import läuft normal weiter. Keine Netzverbindung.
- Meldung nach dem Import: „E-Rechnung erkannt: Betrag und Fälligkeit stammen aus den Rechnungsdaten in der PDF (bitte prüfen).“ Die Werte tragen wie bisher die Marke „automatisch“. Die Einstellung „Betrag und Fälligkeit … eintragen“ schaltet auch das ab.
- Original und archivierte PDF behalten den XML-Anhang (geprüft).
- Nicht enthalten (bewusst, spätere Schritte): reine XML-Dateien importieren (XRechnung ohne PDF), Rechnungsnummer/Aussteller/Rechnungsdatum aus den Rechnungsdaten übernehmen, Prüfung auf Gültigkeit.
- Nebenbei: Überschrift „Grenzen dieser Version“ und Versionsangabe im Abschnitt „Autor, Copyright, Haftung“ im Handbuch standen noch auf 0.7.0 und sind nachgezogen. `babierlos_erechnung.py` in `build_babierlos_bl.bat` (Dateiliste) und in der Spec (`hiddenimports`) aufgenommen; Spec heißt jetzt `babierlos_bl_v0_8_0.spec`. Versionsnummer in allen Begleitdateien gezogen.
- Tests: neue Klasse `TestERechnung080` (CII, UBL, Zahlbetrag vor Gesamtbetrag, Gutschrift/Währung/Null, Raten, Entitätsbombe, UTF-16, Größe, Anhangslimit, Import mit allen Fällen, Einstellung aus, Original behält XML, Bau- und Dokumentationsdateien).

## 0.7.2 (25.10.2026)
- **Lizenz:** Babierlos-BL steht unter der **MIT-Lizenz** (neue Datei `LICENSE`, Urheber Bernhard Lickert). Neue Datei `THIRD-PARTY-NOTICES.txt` mit den Lizenzen der Fremdbestandteile (Pillow, pypdf, pypdfium2, pi-heif mit libheif/libde265, PyInstaller, Tesseract und LibreOffice als nicht mitgelieferte Zusatzprogramme, Testdatei von Apache POI). Beide Dateien liegen im Programmordner, in der EXE und im ZIP; „Über Babierlos-BL“ nennt die Lizenz.
- **HEIC in der EXE mit pi-heif statt pillow-heif.** Anlass: Die Binärräder von pillow-heif enthalten nach Angabe des Projekts GPL-Code (x265), den ein reines Lese-Programm nicht braucht und der die Weitergabe der EXE unter MIT unsauber machen würde. pi-heif liest nur (LGPL/BSD). Geändert: `babierlos_kern.py` (`_register_heif` nimmt pi_heif, sonst – nur Python-Variante – ein selbst installiertes pillow_heif), `babierlos_bl.py` (Systemprüfung: Eintrag „pi-heif“, erkennt auch pillow-heif), Bau-Skript (installiert `pi-heif>=0.16`), Spezifikation (baut `pi_heif` ein, schließt `pillow_heif` ausdrücklich aus), `requirements.txt`, Handbuch, README, Tests (Namen).
- **Ehrliche Selbstbeschreibung:** Neuer Text „Was das Programm nicht ist“ (kein PDF/A, nicht GoBD-konform, kein zertifiziertes System) im Dialog „Über Babierlos-BL“, im Kopf der README, im Handbuch (Grenzen, Haftung) und in `LIES-MICH-ZUERST.txt`; dazu der Beta-Hinweis zu Sicherung, deutscher Texterkennung und HEIC auf fremden Rechnern.
- **Handbuch:** Titel, Kopfzeile, „Grenzen dieser Version“ und „Autor, Copyright, Haftung“ nannten noch 0.7.0/0.7.1; jetzt 0.7.2.
- **Neu: `testpaket/`** mit `TESTPLAN.md` und `FRAGEBOGEN.md` für Tests auf fremden Rechnern (Start, Sicherung auf Ordner/USB/Netz, Wiederherstellung, deutsche Texterkennung, HEIC).
- Werkzeug `doc_diagnose` heißt jetzt `doc_diagnose_v0_7_2.py` (Version im Dateinamen, Inhalt unverändert).
- Programmfunktionen sonst unverändert gegenüber 0.7.1. Tests (Linux-Sandkasten): 748 Tests, 2 übersprungen. **Nicht unter Windows geprüft; EXE nicht gebaut.** Beim ersten Bau prüfen: Das Bau-Skript meldet „HEIC-Fotos (pi-heif) eingebaut: JA“; ob pi-heif unter Windows installierbar ist und kein x265 mitbringt, ist nur aus der PyPI-Beschreibung abgeleitet.

## 0.7.1 (23.10.2026)
- **Hilfe, wenn Windows die EXE blockiert.** Windows 11 mit „Smart App Control“ sperrt nicht signierte EXE-Dateien, teils ohne Dialog zum Freigeben (Meta-Projekt Fehlstart). Das Programm selbst ist unverändert.
- Neu: `start_babierlos_bl.bat` aus der gemeinsamen Vorlage: sucht Python (auch ohne PATH), erklärt und lädt Python von python.org nur nach Zustimmung (feste Fassung, Prüfsumme und Signatur geprüft), installiert fehlende oder veraltete Pakete nur nach Zustimmung. Beibehalten: `--check`, Mindestversionen (`babierlos_bl.py --pakete`), Start ohne Konsolenfenster über `start_babierlos_bl.pyw`, Hinweise auf Tesseract-OCR und LibreOffice.
- Neu: `LIES-MICH-ZUERST.txt` und im Handbuch der Abschnitt „Das Programm startet nicht?“ (SmartScreen, Smart App Control, Virenwarnung, Datei prüfen).
- `build_babierlos_bl.bat` (gleiche Prüfungen wie bisher: Dateiliste, pillow-heif, Größe der EXE) baut außerhalb des Ordners in `%LOCALAPPDATA%\Babierlos-BL-Build` mit festgelegter PyInstaller-Fassung und legt die EXE in den Unterordner `EXE\`. Die Daten bleiben unverändert in `%LOCALAPPDATA%\Babierlos-BL`.
- Die Zusage „kein Python nötig“ ist auf „zum Laufen“ eingeschränkt: Windows kann die EXE blockieren.
- Werkzeug `doc_diagnose` trägt die Version im Dateinamen (`doc_diagnose_v0_7_1.py`).
- Tests: drei alte Prüfungen von Einzelheiten der alten `.bat`-Dateien an die neuen Dateien angepasst (gleiche Absicht: `--pakete` beim Start, Aktualisierung aus `requirements.txt`, PyInstaller beim Bau); neu `TestFehlstart071`.

## 0.7.0 (11.10.2026)
- Neue Versionsreihe nach 0.6.x „stabil“ (Umfang beschlossen 11.10.2026: genau zwei Meldungen am Symbol im Infobereich). Beiname vorerst leer (`VERSION_LABEL = ""`), bis die Reihe unter Windows geprüft ist; Korrekturen heißen 0.7.1, 0.7.2 …
- **Meldung nach dem Import aus dem Eingangsordner:** Läuft das Programm ohne offenes Fenster, erscheint nach dem Import eine Windows-Benachrichtigung mit dem Ergebnis (importiert / schon im Archiv / übersprungen / nicht importiert, bei Fehlern als Warnung und mit Hinweis auf `_fehler`). Aufträge kurz hintereinander werden gesammelt: gemeldet wird erst, wenn 12 Sekunden lang kein Eingangsauftrag mehr fertig wurde und keiner läuft (`App.eingang_auftrag_fertig`, `App.eingang_meldung_pruefen` aus `monitor()`). Bei offenem Fenster keine Meldung (`App.fenster_offen`: Ping-Regeln wie beim Schließen). Neue Einstellung `eingang_melden` (Standard an, Einstellungen → Import → Eingangsordner, wird beim Einstellungs-Export übertragen).
- **Meldung, wenn eine automatische Sicherung scheitert** (beim Start, stündlich, nach Änderungen; auch „angehalten“ durch die Sicherheitsbremse und „unvollständig“): Warnung am Symbol mit dem Grund. Bisher stand das nur in der Statusleiste – im Dauerbetrieb im Infobereich blieb z. B. eine abgezogene USB-Platte unbemerkt. Gemeldet wird beim ersten Fehlschlag; erneut erst nach einer erfolgreichen Sicherung oder nach 24 Stunden (`fehler_gemeldet_ts` in `sicherung_status.json`, gilt über einen Neustart hinweg). Vermerkt wird nur, wenn die Meldung erscheinen konnte (Symbol vorhanden). Von Hand gestartete Sicherungen und Abbrüche melden sich nicht am Symbol; die Sicherung beim Beenden behält ihr Meldungsfenster.
- **Klick auf die Meldung öffnet das passende Ziel:** Posteingang (bzw. „Neu importiert“, wenn „Scanner“ nicht zu den Posteingangs-Herkünften gehört, bzw. die Aufträge, wenn nur etwas schiefging) oder das Sicherungsfenster. Technik: `Tray.hinweis(…, ziel=)` merkt sich das Ziel der zuletzt gezeigten Meldung; NIN_BALLOONUSERCLICK ruft `oeffnen_ziel(ziel)`, NIN_BALLOONTIMEOUT/-HIDE verwerfen es; Klick auf das Symbol selbst öffnet wie bisher. Die Startadresse trägt `&ziel=…` (nur bekannte Ziele, `OEFFNEN_ZIELE`); der Server leitet auf `/#ziel` weiter, die Oberfläche öffnet die Ansicht und entfernt den Zusatz aus der Adresse.
- `Tray.hinweis` gibt jetzt zurück, ob die Meldung erscheinen kann (False ohne Symbol).
- Korrektur nebenbei: Die Meldungsfenster nach der Sicherung beim Beenden verwiesen noch auf „Verwalten → Sicherung“ (seit 0.5.3 nur unter Einstellungen → Sicherung).
- Handbuch: neuer Abschnitt „Meldungen am Symbol“ (mit Tabelle, Abschalten, Grenzen), Ergänzungen unter „Im Alltag“, „Importieren“, „Einstellungen“, „Sicherung“, „Grenzen“ und „Ausblick“. README „Neu in 0.7.0“. Versionsnummer in allen Begleitdateien gezogen (Spec und Word-Diagnose umbenannt auf `_v0_7_0`).
- Bewusst geänderter alter Test: `TestStabil030.test_bezeichnung_ueberall` erwartet wieder keinen Beinamen (wie 0.4.x/0.5.x); die Anzeige mit Beinamen wird mit vorübergehend gesetztem Beinamen weiter geprüft.

## 0.6.3 (09.10.2026)
- Anlass: Beim Vorbereiten der Programmbeschreibung für replikant.net gefunden. Das Handbuch sagte an zwei Stellen „kein Internetzugriff des Programms“ bzw. „Es werden keine Daten ins Internet gesendet“. Seit 0.5.0 fragt Babierlos-BL aber standardmäßig höchstens einmal täglich die Versionsdatei auf replikant.net ab (Programmname und Version im User-Agent). Außerdem enthielt ein Beispiel-Dateiname beim Einstellungs-Export einen echten Rechnernamen.
- Behebung: Abschnitte „Was ist Babierlos-BL?“ und „Sicherheit & Datenschutz“ nennen die Versionsabfrage als einzige Verbindung nach außen, samt Abschaltweg; Beispiel-Rechnername „BUERO-PC“. Ausblick um 0.6.3 ergänzt.
- Keine Änderung am Programmverhalten. Versionsnummer in allen Begleitdateien gezogen.

## 0.6.2 (09.10.2026)
- Anlass: Vor der Veröffentlichung auf replikant.net gefunden: Handbuch, Oberfläche (Platzhalter), Fehlermeldung des Update-Ordners, Tests und diese Änderungsliste enthielten persönliche Angaben aus der Entwicklung – einen vollständigen Benutzerpfad als Beispiel, Ortsnamen, Kennungen und Beträge aus echten Dokumenten sowie wörtliche Rückmeldungen mit Personenbezug.
- Behebung: Beispielpfade neutral (z. B. `D:\Cloud\Programme\Babierlos-BL`, `D:\Dokumente\Artikel`), Ortsname „Musterstadt“, Kennungen und Beträge durch Beispielwerte ersetzt (Testlogik unverändert: 19 % MwSt-Beziehung bleibt erhalten), Formulierungen ohne Personenbezug. Abschnitt „Grenzen“ im Handbuch ohne Entwicklungsprotokoll, stattdessen eine kurze Zusammenfassung des Prüfstands.
- Keine Änderung am Programmverhalten. Vor jeder Veröffentlichung läuft eine Datenschutzprüfung der Projektdateien (Werkzeug außerhalb des Programmpakets).
- Tests: 713, unverändert in Zahl und Inhalt der Prüfungen (nur Beispielwerte neutralisiert).

## 0.6.1 (09.10.2026)
- Anlass (1), pillow-heif war mit pip installiert, die Systemprüfung meldete es trotzdem als fehlend (gestartet ist die EXE). **Ursache:** Die EXE enthält ihre Python-Pakete fest, pip ändert nur die Python-Installation. pillow-heif war beim Bau nicht installiert und wurde deshalb nicht eingebaut. Für den dynamischen Import in systemcheck fehlte es außerdem in den hiddenimports. **Mitschuld der Oberfläche:** Die Systemprüfung bot auch in der EXE `py -m pip install pillow-heif` zum Kopieren an.
- **Behebung:** build_babierlos_bl.bat installiert pillow-heif (≥ 0.16) nach requirements.txt. Ein Fehlschlag bricht den Bau nicht ab; am Ende steht „HEIC-Fotos (pillow-heif) eingebaut: JA/NEIN“. Die Spec nimmt pillow-heif auf, wenn es installiert ist: hiddenimports (pillow_heif samt Untermodulen, _pillow_heif), collect_dynamic_libs und, falls vorhanden, collect_delvewheel_libs_directory für die libheif-DLLs der Windows-Räder. Ohne pillow-heif baut sie wie bisher. In der EXE zeigt die Systemprüfung keine pip-Befehle mehr; bei fehlendem pillow-heif erscheint HEIF_EXE_HINWEIS („EXE neu bauen … auch nicht mit Administratorrechten“), ebenso im Hinweis oben und in der Importmeldung für HEIC-Fotos. Die Python-Version zeigt unverändert „Jetzt installieren“ und den Befehl, dazu „nach Installation außerhalb des Programms neu starten“.
- Anlass (2), Nach dem Beenden über das Symbol im Infobereich blieb das Fenster offen und zeigte nur noch „Failed to fetch“. **Behebung (app.js):** Ein Netzfehler (TypeError aus fetch) bei der Zustandsabfrage (alle 5 s), beim Ping oder bei einer Aktion löst eine Rückfrage aus: zwei Versuche im Abstand von 0,8 s. Erst wenn beide scheitern, gilt das Programm als beendet. Dann erscheint „Babierlos-BL wurde beendet“, die Abfragen hören auf, und nach 1,2 s schließt window.close() das Programmfenster (Chromium/Edge/Chrome im eigenen Fenster). Ein normaler Browser-Tab bleibt mit der Meldung stehen. Bei ungespeicherten Änderungen wird nicht automatisch geschlossen, ein Hinweis erscheint. „Beenden“ im Programm nutzt dieselbe Anzeige. **Nebenbei gefunden:** Die bisherige Ende-Seite (Hilfe → Beenden) ersetzte den ganzen Seiteninhalt samt Symbolvorrat; das Ein/Aus-Symbol blieb leer. Der Symbolvorrat bleibt jetzt erhalten.
- Tests: 713 (700 + 13 neu: TestHeifExe061, TestFensterNachBeenden061, u. a. mit Ausführung der Spec mit nachgebildetem PyInstaller, mit und ohne pillow-heif). Browserprüfung ui_pruefung_v0_6_1.py (Systemprüfung als EXE; Beenden mit echtem Serverprozess: Erkennung, Schließen, Klick nach dem Ende) hell/dunkel.

## 0.6.0 „stabil“ (09.10.2026)
- Freigabe auf Beschluss nach Vorschlag (09.10.2026): Bedingungen erfüllt. run_test.bat mit 0.5.4 unter Windows: 700 Tests OK. Praxistest bestanden („Praxistest hat alles geklappt“): EXE an festem Ort, „Das laufende Programm eintragen“, ab-/anmelden, Symbol, Fenster öffnen, Hinweis beim Schließen, Beenden, Archiv prüfen und reparieren.
- Programmcode unverändert gegenüber 0.5.4. Geändert sind nur Versionsnummer, VERSION_LABEL = „stabil“ (Statusleiste, Info, Handbuch, --version) und die Dokumentation. Ab hier nur Korrekturen (0.6.1, 0.6.2 …).
- Bewusst geänderter alter Test: TestStabil030.test_bezeichnung_ueberall erwartet wieder den Beinamen „stabil“.

## 0.5.4 (09.10.2026)
- Anlass: vierter Testlauf unter Windows (0.5.3, pypdf 6.20.0): 693 von 694 bestanden. Fehlgeschlagen ist test_stage_fehler mit ConnectionAbortedError [WinError 10053], obwohl derselbe Test in den Läufen zuvor bestand. Also ein Wettlauf.
- **Ursache:** Lehnte der Server eine POST-Anfrage ab (close=True), bevor er ihren Inhalt gelesen hatte, schloss er die Verbindung mit ungelesenen Daten. Windows sendet dann einen Reset, und der Client verwirft die schon gesendete Antwort. Statt „Ungültige Sitzung.“ bzw. „Nicht angemeldet“ sah der Browser nur einen Verbindungsabbruch. Linux liefert die Antwort trotz Reset aus, deshalb fiel es dort nie auf.
- **Behebung:** _rest_verwerfen() liest vor dem Schließen den noch ungelesenen Inhalt (höchstens 1 MB, Zeitlimit 2 s) und verwirft ihn. Den Stand führt self._rest: Er wird in _dispatch aus Content-Length gesetzt und von _read_json, /api/bye und dem Upload-Lesen nachgeführt.
- Tests: 700 (694 + 6 neu: TestVerbindungsabbruch054). Gegenproben mutation_v0_5_4.py 4/4 (erster Lauf 3/4: dass der Server den Rest aus Content-Length kennt, war nicht geprüft – Test über den echten Server ergänzt). Server-Fuzzer (30 703 fehlerhafte Anfragen): 0 Fehler. Die Gegenprobe mit dem alten Server lässt 2 davon scheitern: Der Inhalt wurde nicht gelesen. Der Abbruch selbst lässt sich unter Linux nicht nachstellen. Deshalb wird direkt geprüft, dass der Inhalt gelesen wird, und zusätzlich, dass die Antwort trotz 200 KB ungelesenem Inhalt ankommt.

## 0.5.3 (09.10.2026)
- Anlass (1): Gestartet war die EXE; „Mit Windows starten“ war noch mit der Python-Version eingeschaltet. Die Anzeige „Windows startet ein anderes Programm: "…pythonw.exe" "…start_babierlos_bl.pyw" --tray [Auf dieses Programm umstellen]“ war unklar („was soll ich tun?“).
- **Programmstart in Klartext** (befehl_beschreiben in babierlos_tray.py; autostart_info mit „eingetragen“ und „laeuft“): Art (EXE/Python-Version), Version aus dem Pfad, Datei, Ordner, „bauordner“ (liegt in …\Babierlos-BL-Build\dist\). Die Oberfläche zeigt zwei Zeilen, „Eingetragen“ und „Läuft gerade“, dazu einen Satz, was der Knopf bewirkt, und den Knopf „Das laufende Programm eintragen“. Im Zustand „Ein“ zusätzlich „Gestartet wird: …“. Liegt die EXE im Bau-Ordner, erscheint ein roter Hinweis: erst an einen festen Ort kopieren. Pfade werden unabhängig vom Betriebssystem zerlegt (Windows-Pfade auch in den Linux-Tests).
- **Einstellungen in Reitern** (Rückmeldung: Einträge unsortiert; Wahl: Reiter). EINST_REITER/EINST_ORDNUNG in app.js ordnen die 16 Abschnitte den Reitern Allgemein, Import, Erkennung, Sicherung und Darstellung zu, auch innerhalb des Reiters neu sortiert. Der zuletzt gewählte Reiter bleibt während der Sitzung erhalten; openSettings(tab) öffnet einen bestimmten Reiter. Breiteres Fenster, Reiterleiste bleibt beim Blättern sichtbar. Prüfung, dass jeder Abschnitt genau einem Reiter zugeordnet ist.
- **Sicherung nur an einem Ort** (Rückmeldung: zwei Orte waren unklar; Wahl: nur Einstellungen). Der Menüpunkt „Verwalten → Sicherung …“ entfällt. Der Reiter „Sicherung“ zeigt Ziel, Zeitpunkte und letzte Sicherung und öffnet das Sicherungsfenster. Die Statusleiste und die Warnmeldungen führen weiter direkt ins Sicherungsfenster.
- run_test.bat: Der Schlusstext nennt die echten Gründe für übersprungene Tests. Beim Windows-Lauf am 09.10.2026 waren es 11 Attrappen- und 5 Plattform-Tests, kein fehlendes Tesseract.
- Handbuch: „Nach einem Update“ mit dem typischen Fall Python → EXE, Fehlersuche angepasst.
- Tests: 694 (689 + 5 neu: TestProgrammstartKlartext053, TestEinstellungenReiter053). Bewusst geändert: test_oberflaeche_enthaelt_menue_verwalten_und_sicherungsfenster (Sicherung nicht mehr unter Verwalten). Gegenproben mutation_v0_5_3.py 7/7; frühere 35/35, 31/31, 4/4, 4/4. Browserprüfungen: ui_pruefung_v0_5_3.py (Programmstart, auch EXE im Bau-Ordner) und ui_pruefung_v0_5_3_reiter.py (Reiter, Sicherung, Speichern über Reiter hinweg) hell/dunkel/Handy bestanden; frühere Prüfungen 0.4.0/0.5.0 mit angepassten Versionsangaben bestanden. **Dabei gefunden und behoben:** Der Knopf „Einstellungen“ übergab das Klick-Ereignis als Reiter, das Fenster sprang immer auf „Allgemein“.

## 0.5.2 (09.10.2026)
- Anlass: zweiter Testlauf unter Windows (run_test.bat mit 0.5.1): 686 von 688 bestanden, also 12 → 2 Fehlschläge. Bestätigt sind damit unter Windows auch die Korrektur aus 0.5.1 (alle Schreibweise-Tests grün) und die bereinigten Tests.
- **test_beim_beenden_zeitlimit_haengt_nicht (10,19 s statt < 10 s): Der Test öffnete ein echtes Windows-Meldungsfenster** („Sicherung beim Beenden …“, windows_meldung wartet bis zu 600 s auf OK). Die Dauer war also die Reaktionszeit am Bildschirm. Behebung nur in den Tests: Unter Windows ersetzt das Testmodul SI.windows_meldung (die echte Funktion bleibt als SI._windows_meldung_echt erreichbar), und der Helfer dienst() setzt d.melden auf einen Rekorder. Der Test prüft jetzt zusätzlich, dass die Meldung käme.
- **test_ueberlange_pfade:** Unter Windows lieferte /api/sicherung/ziel-pruefen mit „aaa…“ (5 000 Zeichen) die Antwort 200 mit ok=false und WinError 123, unter Linux 400. Beim Nachgehen gefunden: **ziel_testen nahm relative Pfade an.** Ein eingetipptes „Sicherung“ hätte den Schreibtest relativ zum Arbeitsordner des Programms angelegt (bei Autostart evtl. C:\Windows\System32 bzw. der Programmordner). Das Speichern lehnte es zwar ab, die Prüfung nicht. Neu: pfad_vollstaendig() (dieselbe Regel wie die Einstellung), Meldung „Bitte den vollständigen Pfad angeben …“, lange Fehlermeldungen mit _kurz() gekürzt.
- Tests: 689 (688 + 1 neu: test_ziel_pruefen_relativ_legt_nichts_an, prüft auch pfad_vollstaendig und die gekürzte Meldung). Gegenproben mutation_v0_5_2.py 4/4 (erster Lauf 3/4: gekürzte Meldung unter Linux nicht erreicht – Test ergänzt), dazu 35/35, 31/31, 4/4 aus 0.4.0–0.5.1. Bewusst geändert: test_ueberlange_pfade (relativ → ok=false; vollständiger langer Pfad → 400 oder ok=false, gekürzt) und test_beim_beenden_zeitlimit_haengt_nicht.

## 0.5.1 (09.10.2026)
- Anlass: der erste vollständige Testlauf unter Windows (run_test.bat mit 0.5.0, Python 3.14, 686 Tests) mit 12 Fehlschlägen. Bestanden haben die echten Windows-Tests für das Symbol im Infobereich (test_windows_symbol_anlegen_und_entfernen, test_windows_echte_groessen) und alle Update-Tests.
- **Programmfehler (6 der 12 Fehlschläge): Umbenennen nur der Groß-/Kleinschreibung blieb unter Windows wirkungslos.** Archive.path() rief Path.resolve() für den ganzen Pfad auf. Unter Windows liefert resolve() bei einer vorhandenen Datei deren Schreibweise auf dem Datenträger, also „…_AMAZON_…pdf“ statt des verlangten „…_amazon_…pdf“. Dadurch galten alter und neuer Name als gleich, und das Umbenennen fiel aus. Betroffen waren update_meta (Korrespondent/Typ nur in anderer Schreibweise), das Angleichen der Dateinamen beim Start (0.2.43), „Archiv prüfen und reparieren“ und die Sicherung. Daten gingen nicht verloren: Gelöscht wird nur nach dieselbe_datei(). Die 0.2.43-Angleichung der Dateinamen fand unter Windows deshalb nicht statt; betroffene Dateien erschienen bei jedem Start erneut in der Liste. Behebung: Nur der Ordner wird aufgelöst, der Dateiname bleibt wie verlangt (Sonderfälle „..“ und Verknüpfungen weiter vollständig), die Prüfung auf Pfade außerhalb des Archivs bleibt. Ursache, warum es die Tests unter Linux nicht fanden: Der Windows-Nachbildung in den Tests (windows_dateisystem) fehlte genau dieses Verhalten von resolve(). Sie bildet jetzt auch os.path.realpath nach. Gegenprobe: Der alte Kern mit der neuen Nachbildung ergibt dieselben Fehlschläge wie unter Windows.
- **Tests mit Linux-Annahmen (6 der 12):** test_chromium_ist_waehlbar_und_edge_zuletzt hing vom Standardbrowser des Test-PCs ab (dort Edge). test_open_folder und test_open_folder_route setzten ein fehlendes Tesseract voraus und **öffneten unter Windows echte Explorer-Fenster**; jetzt nie mehr. test_hilfsfunktionen: „Gross.txt“ und „gross.txt“ sind unter Windows dieselbe Datei. test_wiederherstellung_setzt_zeitstempel_zurueck: NTFS speichert Zeiten in 100-ns-Schritten. test_ueberlange_pfade: Windows meldet „Ordner nicht gefunden“ statt eines Dateisystemfehlers; die Meldung wird jetzt bei über 300 Zeichen gekürzt (vorher 5 000 Zeichen).
- Hinweis aus dem Testlauf (kein Programmfehler): Der Windows-Standardbrowser des Test-PCs ist Edge. Steht unter Einstellungen → Browser „Automatisch“, öffnet sich das Fenster in Edge. Für Chromium „Chromium“ wählen.
- Tests: 688 (686 + 2 neu: test_nachbildung_resolve_wie_windows, test_archiv_pfad_behaelt_verlangte_schreibweise). Bewusst geänderte alte Tests: die sechs oben genannten sowie test_readme_hat_vorrang (fest verdrahtete Vorgängerversion entfernt). Gegenproben mutation_v0_5_1.py 4/4 (erster Lauf 3/5: die gekürzte Meldung war unter Linux nicht geprüft – Test ergänzt; eine gleichwertige Mutation entfernt). mutation_v0_5_0.py 31/31 und mutation_v0_4_0.py 35/35 gegen 0.5.1.

## 0.5.0 (08.10.2026)
- **Hinweis auf neue Versionen** (Wunsch 08.10.2026; Quelle: Update-Ordner **und** Website, Umfang: melden und Neuerungen zeigen – nie selbst installieren). Version 0.5.0 statt 0.4.1, weil 0.4.x für Korrekturen steht.
- **Update-Ordner:** Der eingestellte Ordner (z. B. ein synchronisierter Cloud-Ordner, auf beiden Rechnern verfügbar) wird in der obersten Ebene nach Babierlos-BL_vX.Y.Z.zip durchsucht. Die höchste neuere Version zählt. Die Neuerungen kommen aus den für Nutzer geschriebenen Abschnitten „## Neu in X.Y.Z“ der README.md im ZIP, ersatzweise aus der CHANGELOG.md. Je Datei höchstens 2 MB, nur diese beiden Dateien werden gelesen, bis 5 Versionen und 12 Punkte je Version. Bei der Selbstprüfung korrigiert: Zuerst kam alles aus der CHANGELOG, dann hätte das Fenster Entwicklerpunkte wie „Server: …“ und „Tests: …“ gezeigt.
- **Website:** Versionsdatei http://replikant.net/babierlos_bl_version.json, höchstens einmal täglich, Zeitlimit 8 s, höchstens 64 KB. Gesendet wird nichts außer der Anfrage. Weil die Website ohne HTTPS läuft, wird streng geprüft: Format, Programmname, Versionsnummer X.Y.Z, Neuerungen nur als Text, „seite“ nur auf demselben Server. 404 heißt „noch keine Versionsdatei“ und ist kein Fehler.
- **Gemeinsames Format „replikant-version“** (Version 1) für alle Programme auf replikant.net: Datei <key>_version.json. Erzeugen mit `babierlos_bl.py --versionsdatei <Ordner>`: Text aus „Neu in“ der README, Datum aus der CHANGELOG.
- **Neues Modul babierlos_update.py:** Dienst prüft 20 s nach dem Start und danach alle 6 Stunden, sofort nach dem Speichern geänderter Update-Einstellungen und bei „Jetzt prüfen“. Der Stand liegt in update_status.json im Datenordner. Ein Ergebnis aus einer früheren Programmversion gilt nur, solange es noch neuer ist. Gemeldet wird einmal je Version und Sitzung; „Diese Version nicht mehr melden“ unterdrückt genau diese Version.
- **Meldung:** im Fenster als Hinweis mit „Ansehen“, grüner Eintrag „Neue Version …“ in der Statusleiste und im Menü Hilfe. Am Symbol im Infobereich als Windows-Benachrichtigung; ein Klick darauf öffnet das Programm (NIN_BALLOONUSERCLICK). Fenster „Neue Version verfügbar“ mit Neuerungen, Anleitung, „Update-Ordner öffnen“, „Website öffnen“.
- **Einstellungen:** update_pruefen, update_ordner (vollständiger Pfad, wird beim Übertragen mitgenommen, Ordnerprüfung in der Vorschau), update_web, update_url (nur http/https). Neuer Abschnitt „Updates“ mit dem Stand beider Quellen. Server: GET /api/update, POST /api/update/pruefen, POST /api/update/ignorieren, /api/open-folder mit „update“, /api/state mit update.
- Projektdateien auf 0.5.0, Spec und Build mit babierlos_update. Handbuch: neuer Abschnitt „Neue Versionen – Hinweis auf Updates“ samt Format der Versionsdatei, Fehlersuche, Grenzen, Ausblick.
- Tests: 686 (658 + 28 neu: `TestUpdateLogik050`, `TestUpdateDienst050`, `TestUpdateServer050`, `TestUpdateDateien050`), davon 2 nur unter Windows. Gegenproben `mutation_v0_5_0.py` 31/31 (erster Lauf 29/33: zwei Lücken – Größengrenze der Website-Antwort, Fehlertext beim Öffnen des Update-Ordners – mit schärferen Tests geschlossen, zwei gleichwertige Mutationen entfernt). `mutation_v0_4_0.py` gegen 0.5.0 weiterhin 35/35. Browserprüfung `ui_pruefung_v0_5_0.py` hell, dunkel und Handybreite, alles bestanden; ein `<script>` in den Neuerungen erscheint nur als Text. Nicht getestet: echtes Windows (Benachrichtigung am Symbol, Ordner öffnen), Abruf von der echten Website (dort liegt noch keine Versionsdatei).

## 0.4.0 (08.10.2026)
- Umfang nach Entscheidung (08.10.2026, nach bestätigtem Windows-Test von 0.3.0: Start-bat mit Paketaktualisierung, Systemprüfung, EXE-Bau, Import fehlerfrei): **„Mit Windows starten“ mit Symbol im Infobereich** (Beschluss 07.10.2026) und **Programmversion im Dateinamen des Einstellungs-Exports**. Systray **ohne Zusatzpaket** (Wahl). Der Abgleich PC↔Laptop gehört nicht dazu (nicht umgesetzt). `VERSION_LABEL` leer (0.3.0 hieß „stabil“; 0.4.0 bringt neue Funktionen); `--version` gibt ohne Beinamen keine leeren Anführungszeichen mehr aus.
- **Neues Modul `babierlos_tray.py`:** `Tray` – eigener Thread mit Nachrichtenschleife, verstecktes Fenster der obersten Ebene (kein Nachrichtenfenster, damit `WM_ENDSESSION` und `TaskbarCreated` ankommen), `Shell_NotifyIconW` (Legacy-Ereignisse: Linksklick öffnet mit 1,5-s-Sperre gegen Doppelklick, Rechtsklick → Menü *Babierlos-BL öffnen · Handbuch · Beenden*), Tooltip und Benachrichtigung über `WM_APP+2` aus anderen Threads, erneuter Versuch alle 2 s bis 3 min, wenn der Infobereich beim Anmelden noch nicht bereit ist, Neuanlage nach Explorer-Neustart. Alle Windows-Funktionen mit festgelegten `argtypes/restype` (64-Bit-Zeiger/LPARAM), Rückruf-Verweis gehalten, Fehler in der Fensterprozedur werden protokolliert statt den Prozess zu gefährden. Symbol aus `babierlos_bl.ico` (in der EXE über `_MEIPASS`; Spec nimmt das ICO jetzt als Daten auf), sonst Windows-Standardsymbol.
- **Autostart** (`programm_befehl`, `autostart_info`, `autostart_setzen`, `autostart_nachziehen`): Wert `Babierlos-BL` unter `HKCU\…\CurrentVersion\Run`; EXE: `"<exe>" --tray`, Python: `"<pythonw.exe>" "<Ordner>\start_babierlos_bl.pyw" --tray`. Abschaltung im Task-Manager (`StartupApproved\Run`, erstes Byte ungerade) wird angezeigt; Einschalten im Programm hebt sie auf. Beim Start wird ein Eintrag auf eine ältere Version (Version aus dem Pfad) oder ein nicht mehr vorhandenes Programm auf dieses umgestellt; neuere bzw. fremde vorhandene Einträge bleiben. Registrierung austauschbar (`SpeicherRegistrierung`) für Tests.
- **Programm:** Startparameter `--tray` (kein Fenster; läuft schon eine Instanz → nichts tun; ohne Symbol → Fenster öffnen). `tray_starten`, `beenden` aus `main` herausgelöst. Ohne „autoexit“ läuft das Programm nach dem Schließen des Fensters weiter, einmal je Sitzung Benachrichtigung „läuft weiter“ (vorher prüfte `monitor` ohne „autoexit“ gar nicht). Tooltip mit Version und laufendem Auftrag/Sicherung/Überwachung. Beenden über das Symbol fragt bei laufendem Import nach. `WM_ENDSESSION` → `windows_sitzungsende`: Ende ohne Sicherung „beim Beenden“ (protokolliert), wartet höchstens 4 s.
- **Server:** `GET /api/autostart` (Zustand, `autoexit`, Sicherungshinweis, Infobereich, Umstellung beim Start), `POST /api/autostart` (`an`: Ja/Nein – Einschalten setzt `autoexit` aus; `sicherung_stuendlich`: ergänzt „stuendlich“).
- **Oberfläche:** Einstellungen → neuer Abschnitt **„Programmstart“** (Haken wirkt sofort; Zustände „Aus“, „Ein“, „In Windows ausgeschaltet“, „Programm nicht gefunden“, „Windows startet ein anderes Programm“ mit Knopf „Auf dieses Programm umstellen“, Hinweis auf eingeschaltetes „autoexit“, Sicherungshinweis mit Knopf „„Stündlich“ einschalten“ bzw. „Sicherung einrichten …“, Link ins Handbuch). Der „autoexit“-Haken im selben Dialog wird mitgeführt (sonst hätte „Speichern“ den alten Wert zurückgeschrieben).
- **Einstellungs-Export:** `Babierlos-BL_Einstellungen_v<Version>_<Rechner>_<Datum>.json` (vorgemerkt 07.10.2026).
- **Projektdateien:** `start_babierlos_bl.pyw` und `run_test.bat` standen noch auf v0.2.43, die Kopfzeile der Start-bat auf 0.3.0 „stabil“ – korrigiert; der Versionstest prüft jetzt auch diese Dateien sowie `requirements.txt` und `werkzeuge/doc_diagnose.bat`. Handbuch-Fußzeile stand auf v0.2.43 – korrigiert. Spec/Build: `babierlos_tray` und `babierlos_bl.ico`. Handbuch: neuer Abschnitt „Mit Windows starten – Babierlos-BL im Infobereich“ (EXE als empfohlene Grundlage, Alltag, Sicherung bei Dauerbetrieb, Update, Entfernen, Technik), Einstellungen, Fehlersuche, Grenzen, Ausblick.
- Bewusst geänderter alter Test: `TestStabil030.test_bezeichnung_ueberall` (Beiname jetzt leer, kein „geplant für 0.4“ mehr, `--version` ohne leere Anführungszeichen).
- Tests: 658 (613 + 45 neu: `TestTrayStrukturen040`, `TestTrayNachrichten040`, `TestAutostart040`, `TestAppInfobereich040`, `TestMainTray040`, `TestServer040`, `TestDateien040`), davon 2 nur unter Windows. Gegenproben `mutation_v0_4_0.py` 35/35 (erster Lauf 31/36: vier Lücken – Tooltip-Inhalt, Tooltip bei laufender Sicherung, Feldgrößen der Struktur, fremde Versionsnummern in Startdateien – mit schärferen Tests geschlossen; eine gleichwertige Mutation entfernt). Browserprüfung `ui_pruefung_v0_4_0.py` hell, dunkel und Handybreite 73/73, Bildschirmfotos angesehen. Fehlerhafte Anfragen an `/api/autostart` ergeben 200 bzw. 400, nie 500. Volle Suite nur mit pypdf 5.9.0 (6.14.2 in dieser Umgebung nicht installierbar; am Kern nichts geändert). Nicht getestet: echtes Windows (Symbol, Menü, Benachrichtigung, Registrierung, Herunterfahren) – dafür laufen unter Windows mit `run_test.bat` zusätzlich echte Tests (`test_windows_echte_groessen`, `test_windows_symbol_anlegen_und_entfernen`), unter Linux übersprungen.

## 0.3.0 „stabil“ (07.10.2026)
- Anlass: Wunsch nach einem intensiven Code-Review (Angriffsfläche und Fehler). Keine neuen Funktionen. Die Bezeichnung „stabil“ (`VERSION_LABEL`) steht in Statusleiste, Info-Fenster, Handbuch und `--version`. Korrekturen dazu heißen 0.3.1 usw. Der Abgleich PC↔Laptop wandert von 0.3 nach **0.4**.
- **Review-Ergebnis Server (unverändert gut):** nur 127.0.0.1, Host- und Origin-Prüfung, Token-Cookie (HttpOnly, SameSite=Strict), CSP, Oberfläche ohne innerHTML, Pfade im Archiv begrenzt, XMP ohne DOCTYPE/ENTITY, OLE-Leser schleifensicher, RegEx im eigenen Prozess. Fuzzer (30 703 Anfragen gegen alle POST-Routen) fand 9 Fälle mit „Interner Fehler“ (500) und eine hängende Anfrage. Diese sind jetzt behoben, ein erneuter Lauf ergibt 0.
- **LibreOffice gehärtet** (`LO_HAERTUNG`, `_lo_profil_haerten`): Vor jedem Lauf werden in `registrymodifications.xcu` des eigenen Profils (Dauer- und Ersatzprofil) gesetzt: MacroSecurityLevel 3, DisableMacrosExecution, BlockUntrustedRefererLinks, Writer `Content/Update/Link` 2 (nie), Calc `Content/Update/Link` 1 (nie; Calc zählt anders als Writer, geprüft am Schema `main.xcd`). Vorhandene Einträge werden ersetzt, fremde bleiben, eine kaputte Datei wird neu angelegt. Test mit echtem LibreOffice 24.2: Die Werte stehen auch nach dem Beenden noch im Profil.
- **Zip-Bomben** (`office_zip_pruefen`, aufgerufen zu Beginn von `office_zu_pdf`): `.docx .xlsx .pptx .odt .ods .odp` werden abgelehnt bei > 20 000 Einträgen, > 500 MB entpackt gesamt, > 200 MB je Eintrag oder Eintrag > 10 MB mit Packfaktor > 200.
- **Pillow-Formate beschränkt** (`PIL_FORMATE`, `_pil_formate_beschraenken` in `_open_pil`): nur JPEG, MPO, PNG, TIFF, BMP, DIB, WebP, GIF, HEIF, AVIF. Alle direkten `from PIL import Image` im Kern laufen über `_open_pil()`.
- **Paketversionen** (`PAKET_MINDEST`, `version_tupel`, `paket_version`, `pakete_pruefen`): Pillow ≥ 12.3.0 (u. a. CVE-2026-54060, CVE-2026-59203), pypdf ≥ 6.14.2 (u. a. CVE-2026-59935, -59937, -57204, -33123, -27026), pypdfium2 ≥ 5.13.0. Die Version wird am tatsächlich geladenen Modul ermittelt und als Zahlenfolge verglichen. Neu: `babierlos_bl.py --pakete` (Rückgabe 1 = fehlt/veraltet). `start_babierlos_bl.bat` ruft es bei jedem Start auf und führt bei Bedarf `pip install --upgrade -r requirements.txt` aus. `build_babierlos_bl.bat` aktualisiert vor dem Bau. Systemprüfung: Status „veraltet“ mit Hinweis, Befehl mit `--upgrade`, Knopf „Jetzt aktualisieren“. `install_package` installiert `Paket>=Mindestversion` mit `--upgrade`.
- **Server-Robustheit:** `_read_json` lehnt negative bzw. unlesbare Content-Length ab (vorher hing die Anfrage bis zur Zeitüberschreitung). `/api/bulk`: `ids` muss eine Liste sein. Tags (`_validated_changes`): nur Liste, Text oder null. `/api/docs`: `offset`/`limit` über `_zahl` (Unsinn → Vorgabe, Grenzen 0–10 Mio. bzw. 1–100 000). `OSError` (z. B. zu langer Pfad bei Ordnerimport bzw. Sicherungsziel) → 400 „Das Dateisystem meldet: …“ mit Protokolleintrag.
- **fsync:** neu `write_text_atomic`. `copy_atomic` schreibt die Zwischendatei vor dem Ersetzen auf den Datenträger (`write_json_atomic` tat das schon).
- **reocr:** Die Prüfung auf Office-/Text-/Mail-Originale steht vor den PDF-Zweigen. Bei zusammengefügten Dokumenten kommt die Meldung „… (das Dokument enthält eine solche Datei).“ statt eines Fehlers aus der PDF-Verarbeitung.
- flake8 (Klasse F): zwei ungenutzte Variablen entfernt. Danach keine Meldung.
- Bewusst nicht geändert: Das Token steht beim Start einmal in der URL (Browserverlauf). Es gilt nur für die Sitzung und nur lokal. Begründung im Handbuch.
- Bewusst geänderte alte Tests: `test_install_package` (jetzt mit `--upgrade`), `test_komponentenliste` (Status „veraltet“ zulässig), `test_ico_groessen_und_transparenz` (liest das ICO direkt über `IcoImagePlugin`, weil ICO für das Programm gesperrt ist).
- Tests: 613 (598 + 15 neu: `TestServerHaertung030`, `TestHaertung030`, `TestStabil030`). Gegenproben `mutation_v0_3_0.py` 36/36 (erster Lauf: 2 Lücken – Textvergleich der Versionen, Start-Befehl nur im Hinweistext –, mit schärferen Tests geschlossen). Volle Suite mit pypdf 5.9.0 und 6.14.2. Nicht getestet: Windows, EXE 0.3.0, automatische Paketaktualisierung unter Windows.

## 0.2.43 (06.10.2026)
- Umfang nach Entscheidung (06.10.2026): alle vier offenen Punkte – Korrespondent über Namen, Themen als Top-3-Vorschlag, Betrag/Fälligkeit vorbelegen, PDF-Namen angleichen.
- **Korrespondent über Namen/Kennzeichen** (`KorrErkennung`, `korr_heuhaufen`, `korr_pruefen`, `korr_konfig_pruefen`, `korr_platzhalter`; Archiv: `korr_modell`, `korr_entscheiden`, `korr_vorschlaege`, `korr_info`, `korr_nachtragen_vorschau`, `korr_nachtragen`, `load/save_korr_konfig`). Stufen 3 = Dateiname/Titel, 2 = Kopf (8 Zeilen/400 Zeichen), 1 = Text; gesetzt nur bei genau einem Treffer der höchsten Stufe ≥ 2. Kurze Namen (< 3 Zeichen) nur Stufe 3, Platzhalter nie. Muster: Wortfolge gefaltet, bis zu 5 Satz-/Leerzeichen zwischen Wortteilen. Selbstkontrolle an bearbeiteten Dokumenten (ohne `korr_auto`): ab 3 Treffern unter 90 % → nur Vorschlag. Regel und E-Mail-Absender haben Vorrang. `konfig/korrespondenten.json` (Kennzeichen, „nie automatisch“), zieht bei Umbenennen/Zusammenführen/Löschen mit, rückgängig machbar. „Regeln anwenden“ trägt nach. Eichung am echten Archiv (Kopie der 220 JSON, nur lesend): 61 richtig, 0 falsch, 17 leere eindeutig.
- **Themen-Vorschläge** (`ThemenModell`, `Archive.themen_modell/themen_vorschlaege`): TF-IDF-Schwerpunkt mehrfach je Dokument, ≥ 20 Dokumente, ≥ 2 Themen mit je 3; höchstens 3, ohne vorhandene, Ähnlichkeit ≥ 0,10 (gemessen: darunter 15 % richtig) und ≥ halbe beste. Nie automatisch.
- **Betrag/Fälligkeit vorbelegen** (`felder_vorbelegen_fuer`, `betrag_eindeutig`, `faelligkeit_eindeutig`, `vorbelegen_typ_passt`): nur Typ mit „Rechnung“/„Mahnung“, Betrag ≥ 100 Punkte und ≥ 25 vor dem zweiten, keine Gutschrift; Fälligkeit nur mit Betrag, ≥ 90 Punkte, nicht hergeleitet, nicht vor heute. Eichung: greift bei 14 von 26 Rechnungen, 7 von 7 mit von Hand eingetragenem Betrag richtig, der einzige falsche Vorschlag (54 Punkte) greift nicht.
- **Marken** `korr_auto`, `felder_auto` (neben `typ_auto`): entfallen beim Speichern durch den Nutzer; Umbenennen in der Verwaltung behält sie; Normalisierung entfernt Marken entfernter Werte. Oberfläche „automatisch – bitte prüfen“ an Korrespondent, Typ, Betrag, Fälligkeit.
- **Dateinamen angleichen** (`dateinamen_pruefen`, `_echter_name`): nur reine Abweichung der Groß-/Kleinschreibung (z. B. PDFs `…_AMAZON_…` bei Korrespondent „amazon“); automatisch vor jedem Indexabgleich, in „Archiv prüfen und reparieren“ mit Liste. Andere Abweichungen (z. B. Kürzung) unberührt.
- Server: `GET /api/doc/<id>/korrvorschlag`, `GET /api/doc/<id>/themenvorschlag`, `GET/POST /api/korr_erkennung`, `GET/POST /api/korr_nachtragen`; `/api/archiv/pruefen` + `namen`, `/api/archiv/reparieren` + `namen`, `/api/state` + `angeglichen`. Einstellungen `korr_erkennen`, `felder_vorbelegen` (Standard an, je Rechner, übertragbar).
- Oberfläche: Vorschläge unter „Korrespondent“, „Passt vermutlich:“ bei den Tags, *Verwalten → Korrespondent-Erkennung …* (Kennzeichen, Prüfwerte, Nachtragen mit Bestätigungsliste), Einstellungsabschnitt, Reparaturdialog mit Dateinamen. **Nebenbei behoben:** über dem Formular stand seit 0.2.41 „null“, wenn kein Zeichensalat-Hinweis anzuzeigen war.
- Bewusst geänderte alte Tests: `test_vorschlaege_aus_text` (030) und `test_vorschlaege_route` (030/031) schalten das Vorbelegen ab (sonst trägt der Import die Testrechnung selbst ein); `test_vorschlaege_im_dokument` (040) prüft die neue Zeile mit `typAuto`.
- Tests: 598 (561 + 37 neu: `TestKorrErkennungModul043`, `TestKorrErkennungArchiv043`, `TestThemenVorschlag043`, `TestVorbelegen043`, `TestDateinamen043`, `TestServer043`, `TestOberflaeche043`). Gegenproben `mutation_v0_2_43.py` 61/61 (erster Lauf 8 Lücken – u. a. ein Test, der wegen Duplikat-Erkennung gar nichts prüfte – mit neuen Tests geschlossen). Browserprüfung `ui_pruefung_v0_2_43.py` hell + dunkel + Handybreite 64/64, Bildschirmfotos angesehen. Nicht getestet: echtes Windows/NTFS (nur Nachbildung), EXE 0.2.43.

## 0.2.42 (06.10.2026)
- **Fehler behoben (Rückmeldung „Metadaten-Datei des Dokuments fehlt im Archiv“):** `update_meta` schrieb bei geänderter Benennung die neue JSON-Datei und löschte danach die alte. Unterscheiden sich die Namen nur in der Groß-/Kleinschreibung („Amazon“ → „AMAZON“), ist das unter Windows dieselbe Datei – die Metadaten-Datei war weg, die PDF blieb. Ebenso in `_wiederherstellen_aus` (Rückgängig). Nachgestellt mit einer Nachbildung des Windows-Dateisystems im Test (`windows_dateisystem`), die den alten Fehler nachweislich hervorruft. Neu: `nur_schreibweise_anders`, `dieselbe_datei` (samefile, wenn beide vorhanden), `umbenennen_sicher` (über Zwischennamen), `loeschen_wenn_andere_datei`.
- **Sicherung:** Nach einer reinen Änderung der Schreibweise schob der Abgleich die frisch kopierte Fassung als „im Archiv entfernt“ nach `_alt` (sie wäre nach Ablauf der Aufbewahrung aus der Sicherung verschwunden); jetzt erkannt, Schreibweise im Ziel wird angeglichen (`_schreibweise_angleichen`).
- **Wiederherstellung:** `Archive.metadateien_pruefen(reparieren)` – Indexeinträge ohne JSON, aber mit PDF → JSON aus dem Suchindex (docs + fts + Originale aus `originale/`); PDFs ohne JSON und ohne Indexeintrag → aus Dateiname und PDF-Text (Posteingang). Endgültig gelöschte Dokumente (Grabstein) und solche ohne PDF werden nicht angefasst. Läuft automatisch zu Beginn jedes Indexabgleichs (Programmstart, „Index neu anlegen“) – bis 0.2.41 verwarf der Abgleich solche Einträge stillschweigend. Liste der wiederhergestellten Dokumente in `/api/state` (`wiederhergestellt`), Hinweis in der Oberfläche.
- Server: `GET /api/archiv/pruefen`, `POST /api/archiv/reparieren`. Fehlermeldung nennt die Abhilfe. Oberfläche: *Verwalten → „Archiv prüfen und reparieren …“*, Knopf „Prüfen und reparieren …“ in der Fehlermeldung, Link „Hilfe im Handbuch“. Handbuch: Abschnitt „Archiv prüfen und reparieren“, Fehlersuche.
- **Posteingang zeigt „1“, Liste leer** (Rückmeldung, Ursache nicht sicher belegt): Die Zahl links zählt ohne Suchbegriff, die Liste filtert mit ihm; ein noch eingetragener Suchbegriff war nirgends sichtbar. Jetzt: Kästchen „Suche: „…““ mit ✕ über der Liste; bei leerer Sonderansicht mit Suchbegriff der Hinweis „In dieser Ansicht liegt 1 Dokument, aber keins passt zum Suchbegriff …“ samt Knopf „Suchbegriff entfernen“.
- Tests: `TestSchreibweise042` (7, mit Nachbildung des Windows-Dateisystems, die den alten Fehler nachweislich auslöst), `TestReparatur042` (8), `TestReparaturServer042` (1), `TestOberflaeche042` (3); Gegenproben `mutation_v0_2_42.py` 25/25 (drei unter Linux gleichwertige Abwandlungen begründet nicht aufgenommen), `mutation_v0_2_41.py` 65/65 weiterhin; Browserprüfung `ui_pruefung_v0_2_42.py` hell + dunkel. Nicht getestet: echtes Windows-Dateisystem (nur Nachbildung), Windows/EXE mit 0.2.42.

## 0.2.41 (06.10.2026)
- Anlass: Rechnung (Scan mit EPSON Scan, 200 dpi Schwarzweiß) ohne Betragsvorschlag, Titel aus Strichcode-Resten. Ursache (gemessen): EPSON Scan legt eine eigene, unbrauchbare Textebene in die PDF; `make_pdf_from_pdf` übernahm jede Seite mit ≥ 20 Zeichen ungeprüft, Tesseract lief nicht, auch „Texterkennung“ behielt die Textebene.
- **Textqualität** (`text_qualitaet`, `text_unbrauchbar`, `textebene_bewerten`): Anteil der Zeichen in echten Wörtern (Buchstabenfolge mit Vokal, übliche Groß-/Kleinschreibung, CamelCase, „GmbH“), Zahlen/Beträgen/Daten und Web-/Mail-Adressen; Einzelzeichen und Kennungen aus Buchstaben+Ziffern (AB-1234567890, USB-C1) zählen nicht. Geeicht an einem echten Archiv (rund 200 Dokumente): unbrauchbare Scanner-Textebenen 15–30 %, danach erst wieder 75 %; Tesseract-Ergebnisse 75–100 % (Median 98,5 %), PDFs mit eigenem Text Median 97 %. Grenzwerte: unbrauchbar < 50 %, mäßig < 85 % (nur Scan-Seiten), Tesseract muss beim Import um 5 Punkte besser sein.
- **Import:** Seiten mit unbrauchbarer Textebene und Scan-Seiten (Bild ≥ 85 % der Fläche, `_seite_bildanteil`) mit mäßiger Textebene werden mit Tesseract erkannt; der neue Text ersetzt den alten nur, wenn er besser ist (findet Tesseract fast nichts, bleibt der alte). Meldungen im Auftrag. Ohne Tesseract: Status wie bisher („fehlt“ nur bei leeren Seiten).
- **Drehung:** `_ocr_mit_drehung` – liest sich das Ergebnis schlecht (< 80 %), wird die Ausrichtungserkennung von Tesseract (`--psm 0`, nur wenn `osd.traineddata` vorhanden, Sicherheit ≥ 1,5) befragt; bei unbrauchbarem Ergebnis zusätzlich 180°/90°/270° ausprobiert. Übernommen nur bei deutlicher Verbesserung (+10 bzw. +15 Punkte). Gilt für PDF-Seiten und Bilder. Fast leere Seiten werden nicht gedreht.
- **Auflösung:** `_seite_render_dpi` rendert Scan-Seiten höchstens mit der Auflösung des eingebetteten Bildes (mindestens 150 dpi). Gemessen an der EPSON-Rechnung: 300 dpi hochgerechnet „3 0,95 Eur“, 200 dpi „30,95 EUR“.
- **„Texterkennung“ erkennt neu** (`reocr` → `erzwingen=True`): jede Seite mit Tesseract; die vorhandene Textebene bleibt nur, wo sie um mehr als 5 Punkte besser ist (Meldung). Ein automatisch vergebener Titel (Regel bis 0.2.40 oder ab 0.2.41) oder ein Titel ohne echte Wörter wird durch einen Titel aus dem neuen Text ersetzt (Meldung „Titel „…“ → „…“.“). Office-, Text- und E-Mail-Originale: klare Meldung statt Bildfehler. Aufträge heißen jetzt „Texterkennung“.
- **Titel:** `guess_title` nimmt nur Zeilen mit mindestens einem echten Wort (≥ 3 Buchstaben) und Textqualität ≥ 60 %, sucht höchstens in den ersten 60 Zeilen. Am echten Archiv änderten sich dadurch 17 Titelvorschläge, alle von Zeichensalat zu lesbarem Text.
- **Suche im Archiv:** `Archive.textqualitaet_pruefen` (nur lesend) – aktive Dokumente mit Text aus der Datei (`ocr = vorhanden`), ohne Office-/Text-/E-Mail-Originale: „unbrauchbar“ bzw. „mäßig“ (nur, wenn eine der ersten drei Seiten ein Scan ist), sortiert nach Qualität. Route `GET /api/textqualitaet`; `GET /api/doc/<id>` liefert zusätzlich `text_qualitaet` und `text_unbrauchbar`.
- **Einstellungen übertragen** (Beschluss C): `einstellungen_export`, `einstellungen_import_plan` (Kern), `App.einstellungen_export/einstellungen_import`, Routen `GET /api/settings/export` (Datei, Name mit Rechner und Datum) und `POST /api/settings/import` (Vorschau bzw. `anwenden`). Nie übernommen: Archivordner, Pfade zu Tesseract/LibreOffice/Browser; Ansicht/Fenster nur mit `mit_ansicht`; interner Zustand (`quellabgleich_eingang`) wird nicht exportiert. Werte werden wie beim Speichern geprüft; ungültige/unbekannte übersprungen; scheitert die gemeinsame Übernahme (z. B. Eingangsordner im Archiv), wird einzeln übernommen und der Rest gemeldet. Neuere Dateiformate werden abgelehnt.
- Oberfläche: Verwalten → „Schlechte Texterkennung finden (Scanner-Text) …“ (Liste mit Qualität, Bewertung, Original; nur „Zeichensalat“ vorausgewählt; Neu-Erkennung als Auftrag); roter Hinweis im Dokument bei Zeichensalat mit „Text neu erkennen“; Knopf „Texterkennung neu“ immer (bei Tesseract und Scan/Bild/PDF-Original) mit Erklärung; Einstellungen → „Einstellungen übertragen (anderer PC)“ mit Exportieren („Speichern unter“ in Chromium/Chrome/Edge, sonst Download) und Importieren mit Vorschau.
- Handbuch: neue Abschnitte „Scanner-Text prüfen“ und „Einstellungen übertragen“; Import, Dokument bearbeiten, Einstellungen, Grenzen, Fehlersuche ergänzt. Alle Projektdateien auf 0.2.41 (EXE `babierlos_bl_v0_2_41.exe`, Spec mit `pypdfium2.raw`, version_info, Start-/Build-/Test-Batch, requirements, Diagnose-Werkzeug).
- Eigene Fehler vor Auslieferung (gefunden und behoben): Importvorschau zeigte „[object HTMLHeadingElement]“ statt der Tabelle (Liste an `replaceChildren` übergeben) – erst in der Browserprüfung aufgefallen; ein Suchtest scheiterte immer und hätte die Gegenproben verfälscht; erste Fassung des Qualitätsmaßes wertete „GmbH“, „USB-C1“, „On/Off“, „Muster.BIKE“ als Zeichensalat (Titel-Rückschritte am echten Archiv), reine Zahlen zeitweise als neutral; Rendern mit 300 dpi verschlechterte 200-dpi-Scans; um 180° gedrehte Seiten wurden zunächst nicht erkannt (umgedrehter Text sieht für das Maß fast wie Wörter aus) – daher die Ausrichtungserkennung.
- Bewusst geändert: drei alte Tests (`test_texterkennung_*`, `test_zusammenfuegen_mit_bearbeiteten_quellen`) nutzten eine Attrappe ohne `ocr_image`, weil „Texterkennung“ Seiten mit Text bisher übersprang; die Attrappe liefert jetzt leeren Text (vorhandener Text bleibt) – geprüft wird weiterhin Seitenauswahl, Reihenfolge und Drehung.
- Tests: `TestTextqualitaet041` (8), `TestTextebene041` (17, davon 1 mit echtem Tesseract), `TestTextqualitaetSuche041` (1), `TestEinstellungenUebertragen041` (5), `TestEinstellungenServer041` (6), `TestOberflaeche041` (4); Gegenproben `mutation_v0_2_41.py` (65, alle erkannt; `mutation_v0_2_40.py` 40/40 weiterhin); Browserprüfung `ui_pruefung_v0_2_41.py` (hell + dunkel, mit echtem Tesseract). Nicht getestet: Windows/EXE mit 0.2.41, Tesseract mit deutschem Sprachpaket (geprüft mit „eng“ unter Linux, an echten Scans), Ausrichtungserkennung unter Windows.

## 0.2.40 (05.10.2026)
- Neu (Auswertung der Messung mit *Erkennung-Messung* v1.1, Entscheidung: Typ gelernt mit Sicherheitsstufe): `TypModell` im Kern lernt den Dokumenttyp aus den **bestätigten** Dokumenten (aktiv, Typ und Text ≥ 40 Zeichen, nach dem Import gespeichert, Typ nicht automatisch gesetzt) mit dem TF-IDF-Schwerpunktverfahren (Kosinus; wie im Messwerkzeug, Wörter aus Dateiname ohne Endung und Text, gefaltet wie bei den Regeln). Die **Sicherheitsschwelle** (Abstand bester zu zweitbester Typ) bestimmt das Programm per zehnfacher Kreuzvalidierung selbst: niedrigste Schwelle, bei der mindestens 95 % richtig waren und mindestens 10 Prüfdokumente sie erreichen; gleiche Abstände werden gemeinsam gewertet. Ohne solche Schwelle wird nur vorgeschlagen.
- Entscheidung beim Import und bei „Regeln anwenden“ (`Archive.typ_entscheiden`): sicher → gelernter Typ (überstimmt einen abweichenden Regel-Typ); nicht sicher → Regel-Typ nur, wenn er die beste gelernte Wahl bestätigt (mit Mindestähnlichkeit 0,05), sonst leer. Unter 30 bestätigten Dokumenten oder weniger als zwei Typen mit je 3 Dokumenten bzw. bei ausgeschalteter Einstellung: Verhalten wie 0.2.39. Das Modell wird nur neu gebaut, wenn sich das Lernmaterial ändert (Signatur aus Typ, Änderungszeit, Dateizeitstempel und -größe).
- **Marke `typ_auto`** (optionales Feld in der JSON-Datei, Archivformat 1 unverändert): automatisch gesetzte Typen zählen nicht als Lernmaterial, damit das Programm nicht aus eigenen Entscheidungen lernt (Rückkopplung). Sie entfällt, wenn ein Typ über `update_meta` mitgeschickt wird (Speichern im Dokument, Sammelaktion „Typ“); Umbenennen/Zusammenführen von Typen behält sie (`typ_marke="behalten"`), Teilen und Zusammenfügen geben sie weiter.
- Einstellung `typ_lernen` (Standard an, je Rechner); Routen `GET /api/typ_lernen` (Zustand) und `GET /api/doc/<id>/typvorschlag` (bis zu drei Vorschläge, nichts wird gespeichert).
- Oberfläche: Abschnitt *Einstellungen → Dokumenttyp beim Import* mit Klartext-Zustand und Erklärung, Typ-Vorschläge als Chips unter „Dokumenttyp“ (nur bei leerem Feld), Hinweis und Kurzzustand im Regeldialog, Meldung bei „Regeln anwenden“.
- Handbuch: neuer Abschnitt „Dokumenttyp lernen“, Import, Regeln, Einstellungen, Grenzen und Fehlersuche ergänzt; alle Projektdateien auf 0.2.40 (EXE-Name `babierlos_bl_v0_2_40.exe`, Spec, Build-/Start-/Test-Batch, version_info, Diagnose-Werkzeug).
- Beim Schreiben der Tests gefunden und behoben: Die Signatur des Lernmaterials ignorierte Änderungen innerhalb derselben Sekunde (z. B. das Entfallen der Marke) – das Modell wurde nicht neu gebaut; jetzt gehören Zeitstempel und Größe der JSON-Datei dazu. Außerdem: Unterstriche trennen Wörter (Dateiname `scan_rechnung`), die Dateiendung (`pdf`) ist kein Lernmerkmal.
- Tests: `TestTypLernenModell040` (14), `TestTypLernenArchiv040` (17), `TestTypLernenServer040` (3), `TestTypLernenOberflaeche040` (6); Gegenproben `mutation_v0_2_40.py`; Browserprüfung `ui_pruefung_v0_2_40.py`. Nicht getestet: Windows/EXE mit 0.2.40, Trefferquote am echten Archiv (die Zahlen aus der Messung beziehen sich auf das Messwerkzeug; das Programm bestimmt die Schwelle am eigenen Archiv selbst).

## 0.2.39 (05.10.2026)
- Neu (beschlossen): Haken **„Papierkorb mitsuchen“**. Kern: `Archive.search(..., mit_papierkorb=True)` nimmt Papierkorb-Dokumente in die Treffer auf, **nur mit Suchbegriff** und **nicht** bei `papierkorb=True`, `pruefen`, `neu`, `faellig` und `ocr="fehlt"`; die Antwort enthält `mit_papierkorb` (wurde angewandt) und `papierkorb_treffer` (Anzahl). Summen von Betrags-/Zahlenfeldern lassen Papierkorb-Dokumente weg (wie bisher dokumentiert). Server: Parameter `mit_papierkorb=1` bei `/api/docs`. Einstellung `suche_papierkorb` (Standard aus, je Rechner).
- Oberfläche: Haken über der Liste (nur bei Suchbegriff und nicht in Sonderansichten), Eintrag im Menü *Ansicht*; Papierkorb-Treffer mit rotem Chip, rötlicher Zeile und Zähler „(davon n im Papierkorb)“; bei leerem Ergebnis Hinweis „Der Papierkorb (n Dokumente) wurde nicht durchsucht.“ mit Knopf. Sammelleiste bei gemischter Auswahl: Wiederherstellen/In den Papierkorb nur für die jeweils passenden Dokumente, *Zusammenfügen*/*Erledigt*/*Zu prüfen* nur ohne Papierkorb-Dokumente, *Endgültig löschen* weiterhin nur in der Papierkorb-Ansicht oder im Dokument.
- Eigener Fehler beim Ansehen der Bildschirmfotos gefunden und behoben: Der Hinweis bei leerem Ergebnis lautete zuerst „Im Papierkorb liegen 2 Dokumente.“ und klang nach zwei Treffern – gemeint war die Gesamtzahl im Papierkorb. Jetzt: „Der Papierkorb (2 Dokumente) wurde nicht durchsucht.“
- Geändert: Der Test `test_sammelleiste` (Quelltext der Sammelleiste) erwartete für *Zusammenfügen* die Bedingung `n >= 2 && !S.f.papierkorb` (nur Ansicht); sie lautet jetzt `n >= 2 && !hatKorb` (nach der Auswahl) und deckt damit auch die gemischte Suchliste ab – bewusst angepasst, Verhalten in der Papierkorb-Ansicht unverändert.
- Tests: `TestPapierkorbSuche039` (10), `TestPapierkorbSucheServer039`, `TestPapierkorbSucheOberflaeche039`; Gegenproben `mutation_v0_2_39.py` (28 Abschaltungen); Browserprüfung `ui_pruefung_v0_2_39.py` (88 Prüfungen, hell + dunkel). Archivformat 1 und Index-Schema 4 unverändert.
## 0.2.38 (05.10.2026)
- Klarstellung (Rückmeldung mit Bildschirmfoto): Die Rückfrage beim endgültigen Löschen lautete „… werden samt PDF und Originaldateien unwiderruflich gelöscht“ – „Originaldateien“ meint die **vom Programm beim Import im Archiv abgelegte Kopie**, wurde aber als „die ursprüngliche Datei auf dem PC“ verstanden. Tatsächlich löscht `Archive.purge` nur Dateien **im Archiv** (PDF, archivierte Originale, Löschmarke bleibt); Quelldateien (Quellordner, `_verarbeitet`) und Sicherungen werden nie angefasst. Neu: gemeinsame Funktion `purgeText()` – Überschrift „Endgültig aus dem Archiv löschen?“, zwei farbige Kästen „Wird gelöscht (im Archiv)“ / „Bleibt unberührt“; verwendet im Einzel- und im Sammeldialog; `confirmBox` nimmt jetzt auch fertigen Inhalt statt nur Text. Knopf-Hinweis (Tooltip) und Handbuch (Abschnitt Papierkorb, Backup) entsprechend. Zusätzlich (Rückmeldung: Handbücher werden ungern gelesen): **dauerhafte Hinweiszeile in der Papierkorb-Ansicht** (`#trashnote`), damit die Klarstellung dort steht, wo gehandelt wird, nicht nur im Handbuch. Beim Prüfen der Bildschirmfotos gefundener eigener Fehler: im Sammeldialog stand „3 Dokumente **wird** …“ – jetzt „werden“ (Einzahl/Mehrzahl). Programmverhalten unverändert; Beschluss: Quelldateien dürfen nie mitgelöscht werden.
- Tests: `TestLoeschtext038` (Wortlaut: kein „samt PDF und Originaldatei“ mehr, „Bleibt unberührt“ vorhanden, beide Dialoge nutzen `purgeText`; `purge` löscht nachweislich keine Quelldatei); Browserprüfung `ui_pruefung_v0_2_38.py` (Dialog hell + dunkel, Einzel und Sammel). Archivformat und Index-Schema unverändert.
## 0.2.37 (04.10.2026)
- **Ursache an einer echten Handwerkerrechnung gefunden** (Text vorhanden; Beträge hier durch Beispielwerte ersetzt): Dort heißt der **Nettobetrag „Gesamtbetrag EUR 120,00“** und der **Zahlbetrag „Gesamtbetrag incl. MwSt EUR 142,80“**. Das Wort „MwSt“ wertete den Bruttobetrag um 35 Punkte ab, deshalb stand 120,00 € (netto) vorn und 142,80 € nur an zweiter Stelle. Jetzt: (a) „incl./inkl./einschl. MwSt“ gilt als **Brutto-Hinweis** (MwSt wertet nicht mehr ab, +15), „zzgl./ohne MwSt“ als Netto-Hinweis (−20); (b) **Netto/Brutto-Beziehung**: ist ein Betrag gleich einem anderen plus 19 % oder 7 % (±0,02 €), erhält er +25 Punkte und den Zusatz „(netto + MwSt)“, der Nettobetrag −10. Ergebnis an der Rechnung: 142,80 € vorn (158 Punkte), 120,00 € zweiter (110); mit 0.2.36 war es umgekehrt (120 zu 83). Auch im vollständigen Import (Archiv → Vorschläge) geprüft.
- Fix (Rückmeldung: Bei einer Rechnung wurde der Betrag nicht ausgelesen): `betrag_vorschlaege` überarbeitet. Beim Prüfen mit typischen Rechnungslayouts zeigten sich außerdem echte Fehler: (1) **Tabellen mit getrennten Spalten** (Bezeichnungen als Block, Beträge als Block darunter) – der Nettobetrag wurde als „Gesamtbetrag“ vorgeschlagen; jetzt ordnet `_betrag_spalten_label` den k-ten Betrag der k-ten Bezeichnung zu (von unten ausgerichtet, Leerzeilen erlaubt). (2) **Tausenderleerzeichen**: „1 234,56“ ergab 234,56; jetzt 1.234,56 – bei mehrdeutigem Kontext („2 100,00“ ohne eindeutiges Schlüsselwort) bleibt es bei 100,00. (3) Betrag in der **Zeile darunter, auch nach Leerzeilen** (bisher nur die unmittelbar vorige Zeile). (4) **Schwache Schreibweisen** nur bei Schlüsselwort mit mindestens 70 Punkten: Punktformat ohne € („119.00“), OCR-Leerzeichen („119, 00“), ganze Euro-Beträge („119 €“, „119,-“); je mit Abzug, nie vor Einheiten (Stk, kg, %, Uhr …), nie bei Datumsmustern. (5) **Mehrere Beträge in einer Zeile**: es zählt die Bezeichnung direkt vor dem Betrag („Netto 100,00  MwSt 19,00  Gesamtbetrag 119,00“ → 119,00 vorn; vorher bekamen alle denselben Schlüsselwort-Wert).
- Geändert: Der Test `test_betrag_maximal_drei_und_punktformat` erwartete bei „Summe 1234.56 EUR  Endbetrag 99,90“ den Wert 1234,56 vorn – das war eine Folge der alten Zeilenwertung; jetzt steht „Endbetrag 99,90“ vorn (1234,56 bleibt als Vorschlag).
- Nicht behoben (bewusst): vertauschte Ziffern der Texterkennung („1O9,OO“). Vorschläge werden weiterhin nie automatisch gespeichert und erscheinen auch bei bereits eingelesenen Rechnungen.
- Handbuch: Abschnitt Vorschläge/Grenzen ergänzt, veralteter EXE-Name (`babierlos_bl_v0_2_31.exe`) korrigiert, EXE als empfohlene Startart ausgewiesen. Tests: `TestBetrag037` (9; zwei davon Brutto/Netto), Gegenproben `mutation_v0_2_37.py` (11 Abschaltungen, alle erkannt). Archivformat und Index-Schema unverändert.

## 0.2.36 (04.10.2026)
- Neu (Auswertung der ersten echten Messung mit *Erkennung-Messung* v1.0): **Datum aus dem Dateinamen** – `datum_aus_dateiname()` erkennt JJJJMMTT / JJJJ-MM-TT / JJJJ_MM_TT / JJJJ.MM.TT (gleiches Trennzeichen, `\2`-Rückbezug) und TT.MM.JJJJ (vierstelliges Jahr); gültiges Kalenderdatum, ab 1990, höchstens 7 Tage nach heute. Rangfolge in `_seed_from`: Text → E-Mail/Dokumenteigenschaften → **Dateiname** (`datum_quelle = "dateiname"`) → Änderungsdatum. In der Messung waren 42 von 75 nicht erkannten Daten solche Aufnahmedaten (`IMG_20220415_0009.pdf`).
- Fix: `update_meta` setzte `datum_quelle` bei **jedem** Speichern auf „manuell“, weil die Oberfläche das Datum immer mitsendet – die Herkunft ging verloren und die Statistik „manuell gesetzt“ war verfälscht (207 von 214 Dokumenten). Jetzt nur noch, wenn sich das Datum tatsächlich ändert. Bereits gespeicherte Dokumente behalten „manuell“ (Herkunft nicht rekonstruierbar).
- Oberfläche: Quelle „Datum im Dateinamen“ in der Dokumentansicht (`DQ_TXT`). Handbuch, README und Fehlersuche angepasst.
- Tests: `TestDateiname036` (Muster, Grenzfälle, Rangfolge im Import, Quelle bleibt beim Speichern, Änderung setzt „manuell“); Browserprüfung `ui_pruefung_v0_2_36.py`. Archivformat und Index-Schema unverändert (bestehende Dokumente werden nicht verändert).
## 0.2.35 (04.10.2026)
- Fix (Rückmeldung: ein neu eingelesenes, getaggtes und gespeichertes Dokument erscheint „relativ lange“ nicht in *Alle Dokumente*): Ursache in `pollState` – die Auftragssignatur startete mit `''`, und „keine Aufträge“ ergibt ebenfalls `''`; dadurch wurde der **erste Auftrag nach dem Programmstart** als „erster Abgleich“ behandelt und die Liste nicht neu geladen (alle weiteren Aufträge aktualisierten sie). Das Dokument erschien erst, wenn etwas anderes die Liste neu lud (z. B. ein weiterer Import oder ein Filterwechsel). Jetzt `jobsSig: null` für „noch nicht abgeglichen“. Im Browsertest reproduziert (0.2.34: Liste blieb über 12 s unverändert) und behoben (≈1,5 s).
- Neu (Vorschlag: „Neu“ bei den Jahren): Seitenleisten-Eintrag **„Neu importiert“** (`NEU_TAGE = 7`, Filter `neu` in `search`/`facets`/`/api/docs`, nach `importiert_am`; sortiert nach Import, neueste zuerst, Sortierung wird beim Verlassen wiederhergestellt; Papierkorb zählt nicht; in gespeicherten Ansichten enthalten).
- Hinweis: Beim Sortieren nach „Datum“ steht ein frisch importiertes Dokument mit altem Dokumentdatum weit unten – dafür gibt es jetzt „Neu importiert“ bzw. die Sortierung „Zuletzt importiert“.
- Tests: 3 neue (Filter/Facette inkl. Grenzfälle 3/10 Tage, Oberfläche/Route, Regression Auftragssignatur); Browserprüfung `ui_pruefung_v0_2_35.py`. Archivformat und Index-Schema unverändert.
## 0.2.34 (04.10.2026)
- Fix (Rückmeldung: Ein nicht erkannter Anhang soll gemeldet werden): E-Mail-Anhänge, die nicht erkannt oder nicht unterstützt werden (z. B. .zip, .bin, .msg, E-Mail als Anhang), wurden bisher still übergangen – jetzt gibt es je Anhang ein Ergebnis „Fehler: Anhang nicht erkannt bzw. nicht unterstützt (Typ …)“ in *Aufträge*. Konsequenz im Eingangsordner: Die Mail geht zur Kontrolle nach `_fehler`, auch wenn andere Teile (PDF-Anhang, Mailtext) importiert wurden (ein erneutes Ablegen erkennt die schon importierten Teile als Duplikat). Ausgenommen sind Signaturdateien (.p7s/.p7m/.asc/.sig; `_ANHANG_IGNORIEREN`) und, wie bisher, im Mailtext eingebettete Bilder.
- Tests: `test_unbekannter_anhang_wird_gemeldet`, `test_eingangsordner_unbekannter_anhang_landet_in_fehler`. Archivformat und Index-Schema unverändert.
## 0.2.33 (04.10.2026)
- Fix (Rückmeldung: eine in den Eingangsordner gelegte .eml landete in `_fehler`; der Anhang war eine CSV-Datei): Ursache – Anhänge wurden nur mit Endung PDF/Bild/Office akzeptiert, sonst „Die E-Mail enthält keine … Anhänge“. Behoben in drei Punkten: (1) **CSV-/TSV-/Text-Anhänge** (`TEXT_EXT`) werden importiert; (2) **Anhänge ohne Dateinamen oder mit fehlender/falscher Endung** werden am Inhaltstyp bzw. den ersten Bytes erkannt (`anhang_endung`); (3) **Mail ohne verwertbaren Anhang** → der Mailtext (Nur-Text, sonst HTML in Text umgesetzt) wird mit Kopfzeilen als PDF archiviert, Original ist die .eml, Meldung im Auftrag; nur eine völlig leere Mail bleibt ein Fehler.
- Neu: **.csv und .tsv direkt importierbar** (`text_zu_pdf`: eigener PDF-Schreiber, Courier mit Textebene → durchsuchbar, ohne Zeitstempel → gleicher Inhalt = gleiche Datei; Excel-Kodierung Windows-1252 wird erkannt; Original unverändert). **.txt** bewusst nur als Mail-Anhang (sonst überfluten Hinweisdateien Ordnerimporte). Zeichen außerhalb Windows-1252 erscheinen in der PDF als „?“ (Suche und Original bleiben vollständig); über 400 000 Zeichen wird die PDF-Darstellung gekürzt (mit Hinweis).
- Neu (Vorschlag): Einstellungen **„Kopfleiste immer zweizeilig“** (`kopf_zweizeilig`) und **„Knopf Design in der Kopfleiste anzeigen“** (`kopf_design_knopf`, Standard an; das Erscheinungsbild bleibt in den Einstellungen wählbar).
- Tests: `TestMail033` (12), Browserprüfung `ui_pruefung_v0_2_33.py`. Archivformat und Index-Schema unverändert.
## 0.2.32 (04.10.2026)
- Fix (Rückmeldung mit Bildschirmfoto): **Suchfeld zu schmal** – die Kopfleiste ließ den Knöpfen den Vorrang, das Suchfeld schrumpfte auf ca. 50 Pixel (Text nicht sichtbar). Jetzt `min-width: 240px`, `flex-wrap` in der Kopfleiste, Knopfbeschriftungen entfallen schon unter 1560 px (vorher 1180 px; „Importieren“ behält seine Beschriftung).
- Neu (Frage, ob Tags je Dokument in der Liste sinnvoll sind): Einstellung `liste_tags` (Standard an), Menü *Ansicht* → „Tags in der Liste anzeigen“. Aus: keine Tag-Chips in der Liste; Tags bleiben im Dokument, in der Suche und im Filter. Je Rechner gespeichert, Archivformat und Index-Schema unverändert.
- Tests: `TestAnsicht032`; Browserprüfung prüft Suchfeldbreite bei 8 Fensterbreiten (700–1920 px).
## 0.2.31 (04.10.2026)
- Neu (Rückmeldung: RegEx war nicht erklärt): **RegEx-Hilfe im Regeldialog** – (1) Hinweiszeile unter der Tabelle, immer sichtbar, mit Beispielmuster und Link `Handbuch.html#regex`; (2) Tooltip am RegEx-Feld und an der Spaltenüberschrift; (3) sechs **Beispiele zum Anklicken** (`REGEX_BEISPIELE` im Kern: Datum, Betrag, Rechnungsnummer, Kundennummer, IBAN, E-Mail), Eintrag in die markierte Regel (ohne markierte Zeile wird eine neue angelegt); (4) **Testfeld** mit Live-Markierung (`POST /api/regeln/test`, `regex_testen`; Positionen in UTF-16-Einheiten, damit Emoji die Markierung nicht verschieben; gleiche Flags wie bei der Anwendung: ohne Groß-/Kleinschreibung, `.` auch über Zeilen); (5) **Trefferzahl im Archiv** (`POST /api/regeln/treffer`, `Archive.regel_trefferzahl`: Suchbegriffe ODER RegEx wie beim Import, nach erkanntem Text, Papierkorb ausgenommen, höchstens 5 Beispieltitel, Zeitlimit 8 s, verändert nichts); (6) Handbuch: neuer Abschnitt „RegEx kurz erklärt“ und überarbeiteter Abschnitt Regeln.
- Neu: **Fehlermeldungen zu fehlerhaften Mustern auf Deutsch** mit Stelle („Eine öffnende Klammer „(“ wird nicht geschlossen (Zeichen 1)“) – im Testfeld und beim Speichern der Regeln (`regex_fehlertext`).
- Neu: RegEx-Test und Trefferzahl laufen in einem isolierten Hilfsprozess mit hartem Zeitlimit – ein Muster mit katastrophalem Rückverfolgen (z. B. `(a+)+$`) wird beendet (Meldung „Zeitüberschreitung“), das Programm bleibt bedienbar und nichts rechnet weiter.
- Intern: `Rules` und die Trefferzahl kompilieren Regeln gemeinsam über `_regel_kompilieren` (gleiche Flags); ein Test prüft, dass `_regel_trifft` und `Rules.suggest` übereinstimmen. Verhalten der Regelanwendung unverändert.
- Archivformat und Index-Schema unverändert. Tests: `TestRegexHilfe031`, `TestServer031`.
- Geprüft: siehe PROJEKTSTAND

## 0.2.30 (04.10.2026)
- Neu (Auftrag): **Erinnerungen und Überfällig-Markierung** auf Basis des Fälligkeitsfelds (Standardfeld „Fälligkeit“ oder ein Datumsfeld mit „fällig“ im Namen). Status je Dokument: überfällig (vor heute), bald fällig (heute bis heute + n Tage, Standard 7), später, erledigt. Neues Meta-Feld `faellig_erledigt` (nur echtes `true` zählt; Altbestand = offen). Seitenleiste „Fällig“ mit Zähler, Sortierung nach Fälligkeit beim Öffnen, Hinweisleiste beim Programmstart, farbige Chips in der Liste, Kontrollkästchen im Dokument, Sammelaktion „Fälligkeit erledigt“, Filter in gespeicherten Ansichten (`faellig`). Einstellungen `erinnerung_tage` (0–365) und `erinnerung_start`, je Rechner. Papierkorb-Dokumente und erledigte zählen nicht. Zusammenfügen übernimmt „erledigt“ vom Dokument, dessen Fälligkeit übernommen wird.
- Neu (Auftrag): **Vorschläge für Betrag und Fälligkeit aus dem erkannten Text** (`betrag_vorschlaege`, `faelligkeit_vorschlaege`, Schnittstelle `GET /api/doc/<id>/vorschlaege`). Heuristik: Schlüsselwörter („Gesamtbetrag“, „zu zahlender Betrag“, „zahlbar bis“, „fällig am“, „Zahlungsziel 14 Tage netto“ ab Dokumentdatum), Negativkontexte (Rechnungs-, Liefer-, Leistungsdatum, Zeiträume, „war fällig“, Prozent, Telefon-/IBAN-Zahlen), Skonto-Fristen nachrangig. Nur deutsches Zahlenformat bzw. Punktformat mit zwei Nachkommastellen; Werktage werden nicht gerechnet. Es wird nie automatisch gespeichert, keine Sammelaktion.
- Korrigiert (Mängel in den Projektdateien, Befund aus der Praxis „Handbuch auf Stand?“): Handbuch (Version, EXE-Name, Abschnitte Fälligkeit/Vorschläge, Grenzen, Ausblick, Archivformat, Fehlersuche), README (Dateiliste, Menüverweis „Verwalten“), Dateinamen und Inhalte von Spec-, Build-, Start-, Test- und Diagnose-Dateien auf 0.2.30.
- Index-Schema 4 (Spalte `docs.faellig_erledigt`): beim ersten Start einmaliger Neuaufbau. Archivformat bleibt 1.
- Tests: neue Testklassen `TestParser030`, `TestErinnerung030`, `TestServer030`.
- Geprüft: siehe PROJEKTSTAND

## 0.2.29 (04.10.2026)
- Geändert (Befund aus der Praxis: Einheit „Tage“ in der Klammer überlesen, „30“ als Anzahl Versionen gelesen; unklar war auch, ob die Sicherung selbst nach 30 Tagen gelöscht wird): Beschriftung nach dem Wortlaut der Rückmeldung „Ersetzte und gelöschte Dateien im Unterordner „_alt“ aufbewahrt für … Tage (0 = nie entfernen)“, „_alt“ fett; Einheit „Tage“ rechts neben dem Feld; neuer Hinweis „Die Sicherung selbst wird nie nach Zeit gelöscht …“; Handbuch: Zählbeginn (Tag des Verschiebens nach `_alt`), Aufräumen nur nach erfolgreicher Sicherung, Restrisiko und Einstellung 0.
- Verhalten unverändert (geprüft: `alt_aufraeumen` entfernt nur datierte Unterordner von `_alt`, aufgerufen nur am Ende einer nicht abgebrochenen Sicherung; der Spiegel wird nie nach Alter gelöscht). Neuer Test sichert das ab.
- Geprüft: siehe PROJEKTSTAND

## 0.2.28 (04.10.2026)
- Neu (Wunsch): **Ordnerauswahl mit „Neuer Ordner“** für das Sicherungsziel und den Wiederherstellungsordner (Ansicht im Fenster *Sicherung*, Knopf „Ordner wählen oder anlegen …“, ersetzt „Laufwerke anzeigen“). Laufwerksliste → Ordner per Klick, „Eine Ebene höher“, Pfad eintippen (auch UNC), Ordner anlegen (Windows-Namensregeln, reservierte Namen, vorhandener Ordner wird nur geöffnet). Versteckte/Systemordner (`$RECYCLE.BIN`, `System Volume Information`) werden nicht angeboten. Zugriffe mit 12-s-Zeitlimit (Netzwerk). Nach „Diesen Ordner verwenden“ läuft sofort „Ziel prüfen“. Schnittstellen `GET /api/ordner?pfad=`, `POST /api/ordner-anlegen` (Funktionen `ordner_liste`, `ordner_anlegen`, `ordnername_pruefen` in `babierlos_sicherung.py`).
- Neu (Frage „beschwert sich die App, wenn keine Verbindung da ist – auch beim Beenden?“): Bisher wurde ein Fehlschlag nur in der Statusleiste/im Sicherungsfenster angezeigt, **beim Beenden nur ins Protokoll geschrieben**. Jetzt: Windows-Meldungsfenster nach gescheiterter/unvollständiger/abgebrochener Sicherung beim Beenden (`Dienst.ende_meldung`, `windows_meldung`, höchstens 10 min Warten auf „OK“); im laufenden Programm rote Meldung je Fehlversuch mit Knopf „Sicherung öffnen“ (auch nach Neustart für die gescheiterte Beenden-Sicherung) und Hinweis, wenn die letzte erfolgreiche Sicherung älter als 3 Tage ist.
- Geändert: Beschriftung „Alte Dateiversionen im Ziel aufbewahren (Tage …)“ war missverständlich (gelesen als „30 Versionen“) → „Ersetzte und gelöschte Dateien im Unterordner _alt aufbewahren für … Tage“, dazu Erklärung Spiegel/Platzbedarf im Fenster, im Handbuch und Hinweis auf die Meldung beim Beenden. Verhalten der Sicherung selbst unverändert.
- Archivformat und Index-Schema unverändert.
- Geprüft: siehe PROJEKTSTAND

## 0.2.27 (03.10.2026)
- Neu: **Sicherung des Archivs** (`babierlos_sicherung.py`, Menü *Verwalten → Sicherung …*). Zielordner frei einstellbar: lokaler Ordner, Netzwerkordner (UNC, Netzlaufwerk) oder USB-Stick; gesichert wird in den Unterordner `Babierlos-Sicherung`. Einstellungen `sicherung_ordner`, `sicherung_wann` (kommagetrennt aus `immer`, `stuendlich`, `start`, `ende`; Standard `ende`), `sicherung_alt_tage` (Standard 30, 0 = nie löschen).
  - Spiegel mit normalen Dateien plus `sicherung.json` (je Datei Größe, Zeitstempel der Quelle, SHA-256; Archiv-Kennung). Inkrementell: Vergleich mit dem Verzeichnis statt mit den Zeitstempeln des Ziels (FAT/exFAT-Sticks speichern Zeiten ungenau); bei gleicher Größe und anderem Zeitstempel wird der Inhalt verglichen (Sync-Programme, Wiederherstellung). Schreiben über temporäre Datei, Größenprüfung, JSON zuletzt.
  - Nichts wird im Ziel endgültig überschrieben/gelöscht: Geänderte, umbenannte und im Archiv gelöschte Dateien wandern nach `_alt\<Zeitstempel>` und werden nach der Aufbewahrungszeit entfernt. Sicherheitsbremse: weniger als die Hälfte der gesicherten Dateien im Archiv (ab 20 Dateien) → angehalten, „Trotzdem sichern“ möglich.
  - USB-Stick: Ziel wird bei geändertem Laufwerksbuchstaben an der Archiv-Kennung (`konfig\archiv_id.json`, neu) wiedergefunden. War schon einmal an dieses Ziel gesichert und fehlt die Sicherung dort, wird auf einem (fremden) Datenträger nichts angelegt – nur bewusst über „Neue Sicherung anlegen“. Fremde Sicherung (andere Kennung) wird nie überschrieben.
  - Netzwerk: Zugriffe auf das Ziel mit Zeitlimit (12 s); Sperrdatei verhindert gleichzeitige Sicherungen auf dasselbe Ziel (verwaiste Sperren werden erkannt); Platzprüfung vorher; Abbruch bei ausgefallenem Ziel, einzelne Dateifehler stoppen nicht.
  - Zeitpunkte: *nach jeder Änderung* (Prüfung jede Minute, 15 s Ruhe, nicht während Imports/Indexierung), *stündlich* (berücksichtigt die letzte Sicherung vor einem Neustart), *beim Start* (einmal, 20 s nach Programmstart), *beim Beenden* (läuft nach dem Schließen des Fensters weiter, längstens 15 min; das Programm bleibt bis zum Ende einer laufenden Sicherung offen). Nach Fehlern frühestens nach 15 min erneut.
  - **Sicherung prüfen** (alle Dateien erneut lesen, Prüfsumme), **Wiederherstellen** (immer in einen neuen/leeren Ordner, Prüfsumme je Datei, ursprüngliche Zeitstempel; danach „Dieses Archiv verwenden“).
  - Oberfläche: Fenster *Sicherung* (Ziel prüfen, Laufwerke anzeigen, Zeitpunkte, Aufbewahrung, Fortschritt, Abbrechen), Anzeige in der Statusleiste, Abschnitt in den Einstellungen; Schnittstellen `/api/sicherung`, `/api/sicherung/start|abbrechen|ziel-pruefen`, `/api/laufwerke`.
- Geändert: **Neues Menü „Verwalten“** (neben „Einstellungen“) mit Sicherung, Tags/Korrespondenten/Typen, Eigene Felder, Gespeicherte Ansichten, Archiv aufräumen, Quelle abgleichen, Index neu anlegen. Das Menü „Hilfe“ enthält nur noch Handbuch, Systemprüfung, Info/Haftungsausschluss und „Babierlos-BL beenden“.
  - Härtung nach Gegenproben (29 absichtlich eingebaute Fehler müssen von den Tests erkannt werden) und 400 Zufallsläufen mit harten Abbrüchen/E/A-Fehlern: Verwaiste Zieldateien (nach hartem Abbruch kopiert, aber nicht verzeichnet) wandern bei gelöschtem Archivdokument nach `_alt`, der Spiegel bleibt exakt.
- Tests: Die Word-Datumsfeld-Tests aus 0.2.24–0.2.26 hingen vom Datum 03.10.2026 ab (LibreOffice rechnet nicht feste Datumsfelder beim Umwandeln auf heute um) und schlugen ab dem Folgetag fehl; die Testdateien verwenden jetzt das jeweils heutige Datum. Programm unverändert.
- Archivformat bleibt 1 (zusätzliche Datei `konfig\archiv_id.json`), Index-Schema unverändert. Spec-Datei: `hiddenimports` um `babierlos_sicherung` ergänzt.
- Geprüft: siehe PROJEKTSTAND

## 0.2.26 (03.10.2026)
- Behoben (Befund aus der Praxis mit 0.2.25, Diagnose-Ausgabe: Kennung 0xA5DC, nFib 104 = **Word 95**): Datumsfelder in Word 6.0/95-Dateien wurden nicht festgeschrieben (0.2.24/0.2.25 bearbeiteten nur Word 97–2003). Word 6/95 hat keinen eigenen Tabellenstrom; die Feldtabellen liegen im WordDocument-Strom an festen FIB-Positionen (`_DOC95_FELDTABELLEN`: Haupttext 0xD8, Kopf-/Fußzeilen 0xE0, Fußnoten 0xE8, Kommentare 0xF0, Endnoten 0x1E2, Textfelder 0x22A, Textfelder in Kopf-/Fußzeilen 0x23A – Aufbau nach LibreOffice `ww8scan.cxx`). Gleicher Ablauf wie bei Word 97: DATE/TIME mit gespeichertem Ergebnis → neutraler Feldtyp, nur in der Arbeitskopie. Nur Kennung 0xA5DC mit nFib 101–105; verschlüsselte Dateien nicht
- Neu: Ordner `testdaten` mit einer echten Word-6-Datei mit Datumsfeld (Apache POI `Bug60942.doc`, Apache License 2.0, siehe `HERKUNFT.txt`) für die automatischen Tests
- Geändert: Diagnose-Werkzeug (`doc_diagnose_v0_2_26.py`) zeigt bei Word 6/95 die Feldtabellen statt „wird nicht bearbeitet“
- Geprüft: siehe PROJEKTSTAND

## 0.2.25 (03.10.2026)
- Behoben (Befund aus der Praxis mit 0.2.24): Bei einer echten Word-.doc zeigte das Datumsfeld im Briefkopf (Format TT.MM.JJ, rechts neben dem Logo) im PDF weiterhin das Umwandlungsdatum, das Dokumentdatum aus den Eigenschaften stimmte. Wahrscheinliche Ursache (die Datei wurde nicht weitergegeben; mit einer nachgebauten Datei bestätigt): Das Feld steht in einem **Textfeld**. Word führt Felder in Textfeldern in eigenen Feldtabellen (FibRgFcLcb97 Index 57 „Textfelder“, 59 „Textfelder in Kopf-/Fußzeilen“), die 0.2.24 nicht durchsuchte. Jetzt werden zusätzlich diese beiden und die Endnoten-Feldtabelle (48) bearbeitet
- Neu: **Word-Diagnose** `werkzeuge/doc_diagnose.bat` + `doc_diagnose_v0_2_25.py` – zeigt nur den Aufbau einer .doc (Word-Version, Ströme, Feldtypen je Bereich), keinen Text und keinen Dateinamen; liest nur
- Geprüft: siehe PROJEKTSTAND

## 0.2.24 (03.10.2026)
- Neu: **Automatische Datumsfelder auch in `.doc/.xls` festgeschrieben** (Lücke aus 0.2.23). Die Binärformate sind OLE-Container; ein kleiner eigener Leser (`_Ole`, ohne Zusatzpaket) ändert in der **Arbeitskopie** einzelne Bytes an Ort und Stelle (Länge bleibt gleich, nichts verschiebt sich): `.doc`: Felder vom Typ DATE/TIME in den Feldtabellen für Haupttext, Kopf-/Fußzeilen, Fußnoten und Kommentare bekommen einen neutralen Feldtyp – LibreOffice zeigt dann den gespeicherten Ergebnistext statt neu zu rechnen. Nur Felder mit gespeichertem Ergebnis; andere Felder (Seitenzahl usw.) bleiben; verschlüsselte Dateien werden nicht angefasst. `.xls` (BIFF8): Zellen mit genau `=HEUTE()` (auch mit Excels Kennung „flüchtig“) werden durch die gespeicherte ganze Zahl ersetzt. Original im Archiv byteidentisch, bei jedem Fehler wird die unveränderte Kopie umgewandelt
- Neu: **Dokumenteigenschaften von `.doc/.xls/.ppt`** (SummaryInformation: zuletzt gespeichert, sonst erstellt; nur 1990 bis heute) für die Datumsfindung – Reihenfolge wie bei den anderen Office-Formaten
- Bekannte Grenzen: `.xls` – `HEUTE()` in längeren Formeln (`=HEUTE()+30`) und `JETZT()` bleiben (der gespeicherte Wert der Teilformel ist nicht bekannt bzw. passt nicht in die vorhandene Länge); `.ppt` – nicht möglich, PowerPoint speichert bei automatisch aktualisiertem Datum keinen Wert; Word 6/95 (`.doc` vor Word 97) wird nicht bearbeitet
- Archivformat und Index-Schema unverändert
- Geprüft: siehe PROJEKTSTAND

## 0.2.23 (03.10.2026)
- Behoben (Befund aus der Praxis, 0.2.22): **Das PDF im Archiv zeigte bei automatischen Datumsfeldern weiterhin das Umwandlungsdatum**, obwohl das Datumsfeld des Dokuments (Metadaten) schon stimmte. Ursache: LibreOffice berechnet variable Datums-/Zeitfelder beim Laden neu. Jetzt wird vor der Umwandlung eine **Arbeitskopie** bearbeitet (`datumsfelder_entschaerfen`, nur in `office_zu_pdf`; das Original im Archiv bleibt byteidentisch): ODF (`.odt .ods .odp`): `text:date`/`text:time` in `content.xml` und `styles.xml` werden durch den gespeicherten Anzeigetext ersetzt (leere Felder: Wert aus `text:date-value`), Tabellenformeln `TODAY()`/`NOW()` entfallen; `.docx`: Feldanweisungen `DATE`/`TIME` (komplex und einfach, auch Kopf-/Fußzeilen) werden unwirksam gemacht, sodass der gespeicherte Feldwert erscheint; `.xlsx`: Formeln `TODAY()`/`NOW()` entfallen (Wert bleibt); `.pptx`: Datumsfelder werden zu festem Text; `.rtf`: `\fldinst DATE/TIME`. Bei jedem Fehler wird die unveränderte Kopie umgewandelt
- Bekannte Grenze: `.doc/.xls/.ppt` (Binärformate) werden nicht bearbeitet – dort zeigt das PDF weiterhin das Umwandlungsdatum. Die Datumsquelle lautet jetzt bei solchen Dokumenten „Datum im Text“ (das Datum steht nun wirklich im PDF-Text). Bereits importierte Dokumente behalten ihr PDF
- Neu: Papierkorb – Aktionsleiste mit **„Endgültig löschen“** für alle angehakten Dokumente (Rückfrage, nicht rückgängig zu machen; `POST /api/bulk` Aktion `purge`, nicht gelöschte Dokumente werden mit Fehlermeldung übersprungen); „Zusammenfügen“ wird im Papierkorb nicht angeboten
- Behoben: In der Aktionsleiste erschien der Text „null“ zwischen den Schaltflächen (leere Einträge wurden als Text eingefügt; seit 0.2.20)
- Geprüft: siehe PROJEKTSTAND (Unit-Tests, Echt-LibreOffice-Prüfung aller sechs Formate, Gegenproben, Browserprüfung)

## 0.2.22 (03.10.2026)
- Behoben (Befund aus der Praxis beim ODT-Import): **Das Dokumentdatum wurde durch das aktuelle Datum ersetzt.** Zwei Ursachen: (1) Beim Hochladen (Ziehen & Ablegen, „Dateien wählen“) ging das Änderungsdatum der Datei verloren – die Datei bekam das Datum des Uploads, und dieses galt als Dokumentdatum („Quelle: Dateidatum“), wenn im Text kein Datum stand. Betrifft **jeden Upload** (PDF, Fotos, Office), nicht nur ODT. Jetzt sendet die Oberfläche `File.lastModified` mit (`/api/stage?…&mtime=`), der Server setzt es auf die Arbeitskopie (nur 1990 bis morgen, sonst ignoriert). (2) Automatische Datumsfelder in Briefen (Writer „Datum einfügen“, nicht fest) zeigen beim Umwandeln in PDF das heutige Datum; es wurde als „im Text erkannt“ übernommen
- Neu: Datum von Office-Dateien – Reihenfolge Text → **Dokumenteigenschaften** (zuletzt gespeichert, sonst erstellt; `.docx .xlsx .pptx .odt .ods .odp .rtf`; `.doc/.xls/.ppt` nicht lesbar) → Dateidatum; neue Datumsquelle „Dokumenteigenschaften“. Steht im Text das **heutige Datum**, die Datei wurde aber früher gespeichert, wird das Textdatum verworfen und es gilt Eigenschaft bzw. Dateidatum, mit Hinweis im Importergebnis. Wurde heute geschrieben und heute importiert, bleibt das Textdatum. E-Mails (Datum der Mail) und PDF/Bilder wie bisher
- Bekannte Grenze: Das archivierte PDF zeigt bei Datumsfeldern weiterhin das Umwandlungsdatum (so rendert LibreOffice); bereits importierte Dokumente behalten ihr Datum und müssen von Hand korrigiert werden
- Geprüft: 236 Unit-Tests grün (222 bestehende + 14 neue: Datumsleser für alle Formate, Rangfolge Text/Eigenschaft/Dateidatum, Upload mit Dateidatum und unsinnigen Angaben, automatisches Datumsfeld mit echtem LibreOffice und mit Attrappe, Mail-Datum), 20 Gegenproben (absichtliche Fehler): 19 erkannt, 1 wirkungsgleich (nicht prüfbar), Browsertest (hell/dunkel) und Upload per Browser mit altem Dateidatum (PDF und ODT → 17.05.2019) ohne Fehler; nicht prüfbar in der Entwicklungsumgebung: Windows, Word-Dateien aus der Praxis (.doc ohne lesbare Eigenschaften), EXE, Firefox.

## 0.2.21 (03.10.2026)
- Neu: **Office-Dateien importieren** (`.doc .docx .odt .rtf .xls .xlsx .ods .ppt .pptx .odp`) – Umwandlung in PDF per **LibreOffice** (`soffice --headless --convert-to pdf`, ohne Fenster, eigenes Profil im Datenordner `libreoffice-profil`, nur ein Lauf gleichzeitig, bis 180 s je Datei, abbrechbar; hängende Prozesse werden samt Kindprozessen beendet; bei Fehlschlag einmal mit frischem Profil wiederholt). Die erzeugte PDF kommt ins Archiv (Text vorhanden, kein OCR), die **Original-Datei bleibt als Original** erhalten; Schlüsselwörter der Dokumenteigenschaften werden zu Tags; Duplikaterkennung über die Originaldatei
- Neu: **LibreOffice muss installiert sein** (Python-Version und EXE; nicht in der EXE enthalten). Gesucht bei jedem Import (Einstellung `libreoffice_pfad`, Ordner neben dem Programm, Suchpfad, Programme-Ordner, `%LOCALAPPDATA%\Programs`) – Nachinstallation ohne Neustart. Fehlt es: Fehlermeldung mit Download-Adresse statt stillem Überspringen; Hinweisstreifen mit Schaltfläche **„LibreOffice herunterladen“** im Importfenster, Eintrag „LibreOffice (Office-Dateien importieren)“ als **Optional** in Systemprüfung, Willkommensfenster und `--check` (mit Zweck, Anleitung, Link), Abschnitt „Office-Dateien“ in den Einstellungen, Hinweis in Start-Datei, Build-Datei, README und Handbuch (neuer Abschnitt, Installationsschritt 4, EXE-Abschnitt)
- Neu: Schutz gegen Zeichenmüll – LibreOffice öffnet unlesbare Dateien notfalls als Text; ZIP-Formate (`.docx .xlsx .pptx .odt .ods .odp`) müssen deshalb als ZIP beginnen, `.rtf` mit `{\rtf` (sonst Meldung „keine gültige … Datei“); `.doc/.xls/.ppt` bleiben ungeprüft (oft HTML/CSV dahinter)
- Geändert: E-Mails – Office-Anhänge werden mit importiert (vorher ignoriert); Meldung „keine PDF-, Bild- oder Office-Anhänge“. Makro-Formate (`.docm`, `.xlsm`) werden nie importiert; Zusammenfassen mehrerer Dateien gilt weiter nur für Bilder und PDF
- Archivformat und Index-Schema unverändert (kein Neuaufbau durch das Update)
- Geprüft: 222 Unit-Tests grün (203 bestehende + 19 neue, darunter echter Import von docx/odt/doc/rtf/xlsx/ods mit LibreOffice, E-Mail-Anhang, Zeitgrenze, Abbruch, Kindprozesse, fehlendes LibreOffice, Attrappe ohne LibreOffice), 31 Gegenproben (absichtliche Fehler) alle erkannt, Browserprüfung (Chromium, hell und dunkel: Hinweis und Link im Importfenster, Einstellungen, Systemprüfung, Import per Dateiauswahl, Suche) ohne Fehler; nicht prüfbar in der Entwicklungsumgebung: Windows (Suche von `soffice.exe`, Prozessbeendigung per `taskkill`, Erststart-Dauer), Word-Dateien aus der Praxis (Makros, Kennwortschutz, große Tabellen), EXE, Firefox.

## 0.2.20 (03.10.2026)
- Neu: **Posteingang** – zeigt nur Dokumente, die noch nicht durchgesehen wurden. Eigenes Feld `pruefen` in der Dokument-JSON (nicht aus den Tags abgeleitet): neue Importe setzen es je nach Herkunft (Einstellung `posteingang_quellen`, Standard Datei, Scanner, Foto, E-Mail; Ordnerimport aus), Zusammenfügen übernimmt „zu prüfen“, wenn ein Ursprungsdokument es war, Teile erben den Status. Dokumente ohne das Feld (alles aus 0.2.19 und älter) gelten als erledigt – nur ein echtes `true` zählt
- Neu: Seitenleiste **Posteingang** mit Anzahl (Papierkorb zählt nicht), Eingangs-Symbol in der Liste, Filter-Chip, Leerzustand „Posteingang leer – alles durchgesehen“; kombinierbar mit Suche und Feldfilter, als Ansicht speicherbar (`f.pruefen`)
- Neu: im Dokument Haken **„Zu prüfen“** (fällt beim Bearbeiten von selbst weg, selbst gesetzter Haken bleibt), Schaltfläche **„Erledigt & weiter“**; im Posteingang verschwindet das gespeicherte Dokument aus der Liste und das nächste öffnet sich. Sammelaktionen **„Erledigt“** und **„Zu prüfen“**; alles rückgängig machbar
- Neu: Einstellungen → **Posteingang** (Herkünfte wählbar); Server: `GET /api/docs?pruefen=1`, `/api/facets` mit `pruefen`, Sammelaktionen `erledigt` / `zu_pruefen`, `POST /api/doc/<id>` mit `pruefen` (nur Ja/Nein, sonst Fehler)
- Geändert: **Tag-Vorschläge ohne Bildlauf** (ersetzt die Einklapp-Lösung aus 0.2.19) – die Chips stehen in voller Breite unter Dokumenttyp und Tags, höchstens zwei Zeilen, meistgenutzte Themen zuerst; „Alle Themen (n)“ zeigt alle, „Weniger anzeigen“ kürzt wieder (Einstellung `themen_offen` bedeutet jetzt „alle zeigen“). Die Schaltflächen „Alle Themen (n)“ und „Vorschläge aus dem Text“ stehen links unter „Dokumenttyp“ (vorher leere Fläche). Die Zeilenzahl wird bei Breitenänderung (Trenner, Fenster) neu bestimmt
- Index-Schema 3 (Spalte `docs.pruefen`): **einmaliger Neuaufbau beim ersten Start**; Archivformat bleibt 1 (ältere Programme ignorieren das zusätzliche Feld)
- Geprüft: 203 Unit-Tests grün (189 bestehende + 14 neue), 31 absichtliche Fehler (Mutationstests) alle erkannt, Oberflächentest im Browser (Chromium, hell und dunkel) ohne Fehler; nicht prüfbar in der Entwicklungsumgebung: Windows-Verhalten, echtes Archiv, 175-%-Skalierung, Firefox.

## 0.2.19 (02.10.2026)
- Neu: **Index-Fortschritt** – Statusleiste „Index: 120 von 566“ und Hinweisstreifen mit Balken über der Liste; der Neuaufbau läuft im Hintergrund, die Liste füllt sich nach dem Ende von selbst
- Neu: **Zeitmessung im Protokoll** (`babierlos.log`): Beginn, Zwischenstand alle 100 Dokumente, Gesamtdauer getrennt nach Einlesen/Schreiben/Speichern
- Neu: **Timeout mit klarer Meldung** – ist die Index-Datei gesperrt, wartet das Programm höchstens 15 s und meldet „Index-Datei gesperrt, bitte andere Instanz beenden.“ (Fenster, Start-Dialog „Archiv konnte nicht geöffnet werden“ mit „Erneut versuchen“, Protokoll) statt still zu hängen oder mit einem Fehler abzubrechen
- Neu: **Start wartet auf das echte Ende der alten Instanz** – bis zu 25 s, bis ihr Prozess beendet ist (nicht nur ihr Server), damit die Index-Datei frei ist; Windows-Prüfung über die Windows-Schnittstelle (nicht `os.kill`)
- Neu: **Hinweis bei ungewöhnlich langem Neuaufbau** (über 60 s oder 20 s ohne Fortschritt) mit Schaltfläche **„Index neu anlegen“**; auch im Menü Hilfe („Index neu anlegen …“, ersetzt „Index neu aufbauen“). Bricht einen laufenden Aufbau ab, löscht die Index-Datei (samt -wal/-shm; bei Sperre klare Meldung) und baut sie neu auf. Dokumente bleiben unberührt; ein abgebrochener Neuaufbau lässt den bisherigen Index unverändert
- Schneller: Index-Neuaufbau ohne Einzel-Löschschritte (die Löschung in der Volltexttabelle liest sie jedes Mal vollständig, die Dauer wuchs dadurch überproportional). Gemessen unter Linux mit je ca. 35 KB Text: 566 Dokumente 3,1 s → 0,8 s, 2000 Dokumente 26 s → 2,8 s; neue Dokumente ohne unnötige Löschabfragen. Windows-Rechner nicht gemessen
- Neu: **Tag-Vorschläge eingeklappt** – die Themenliste (21 Chips) belegte viel Platz. Jetzt erscheinen beim Tippen die passenden Themen (höchstens 8); „Themen anzeigen (n)“ klappt alle in einem Kasten mit Bildlauf auf (Wahl wird gemerkt); die Textvorschläge ebenfalls mit Bildlauf
- Neu: **Trenner zwischen PDF-Vorschau und Angaben** in der Vier-Spalten-Ansicht (ziehen, Pfeiltasten, Doppelklick = Standard; Einstellung `layout_vorschau`), damit die Angaben breiter werden können
- Neu: **Liste: kompakt** (Menü Ansicht; Einstellung `dichte`): Titel und Chips eng, kleinere Schrift, höchstens 2 Tags je Zeile – etwa doppelt so viele Dokumente pro Bildschirm
- Neu: **Größe 80/90/100/110/125 %** der gesamten Oberfläche (Menü Ansicht; Einstellung `zoom`, 60–160), je Rechner gespeichert; Trenner und Dialoge rechnen den Zoom mit
- Behoben: Trenner (Seitenleiste, Dokument, Vorschauhöhe) konnten über der PDF-Vorschau hängen bleiben, weil der PDF-Betrachter die Mausereignisse schluckte – beim Ziehen sind eingebettete Vorschauen jetzt gesperrt
- Behoben: „Index neu aufbauen“ im Menü blockierte das Fenster bis zum Ende; jetzt Hintergrundlauf mit Fortschritt (die Route `/api/index/rebuild` bleibt unverändert erhalten)
- Neue Server-Route `POST /api/index/neu`; `GET /api/state` liefert `index` (state, voll, done, total, dauer_s, stillstand_s, langsam, meldung) und `index_fehler`
- Index-Schema und Archivformat unverändert (kein Neuaufbau durch das Update)
- 189 automatische Tests (neu: 22 – Index-Fortschritt/Zeitmessung/Abbruch/Sperre/Neuanlage, App-Lauf im Hintergrund, Warten auf Prozessende, Ansichts-Einstellungen), 18 Gegenproben (absichtliche Fehler, alle erkannt) und Browserprüfung (hell/dunkel, Zoom, Trenner, Banner, Tag-Vorschläge)

## 0.2.18 (02.10.2026)
- Neu: **Eigene Felder** – Definitionen in `konfig/felder.json` (Art: Betrag, Zahl, Datum, Ja/Nein, Text; Standard Betrag + Fälligkeit; bis 20), Werte je Dokument in der JSON-Datei (`felder`). Anzeige als Chips in der Liste, Eingabe im Dokument, Verwaltung (anlegen, umbenennen, Reihenfolge, löschen) mit Rückgängig. Zahlenschreibweisen deutsch/englisch („1.234“ = 1234, „1,5“ = 1,5), Beträge auf Cent gerundet
- Neu: **Feldfilter** (gesetzt, leer, Bereich, ja, nein, enthält) mit relativen Datumsangaben (`heute`, `heute±N`, `monatsanfang`, `monatsende`), **Sortierung** nach Feldern (leere zuletzt), **Summen** über alle Treffer (ohne Papierkorb), Sammelaktion **„Feld setzen“**
- Neu: **Gespeicherte Ansichten** (`konfig/ansichten.json`): Suchtext, Filter, Feldfilter, Sortierung; Seitenleiste mit Speichern/Verwalten, aktive Ansicht hervorgehoben; max. 50; rückgängig machbar
- Zusammenfügen übernimmt je Feld den ersten vorhandenen Wert; Teilen: weitere Teile ohne Feldwerte (keine doppelten Summen)
- Index-Schema 2 (Tabelle `doc_felder`, Spalte `docs.felder`): Neuaufbau beim ersten Start automatisch; Archivformat bleibt 1, ältere Archive ohne Felder funktionieren unverändert
- Neue Server-Routen: `GET/POST /api/felder`, `GET/POST /api/ansichten`; `GET /api/docs` mit Parameter `felder`; Sammelaktion `feld`; `/api/facets` liefert `felder` und `ansichten`
- 167 automatische Tests (neu: 31 – Felder, Parser, Filter, Summen, Sortierung, Merge/Teilen, Ansichten, Server-Routen); zusätzlich Gegenproben (16 absichtliche Fehler, alle erkannt) und Browserprüfung (hell/dunkel)

## 0.2.17 (02.10.2026)
- Neu: **Themen** – feste, erweiterbare Liste von Tags (`konfig/themen.json` im Archiv). Tag-Feld: Themen als Vorschläge, „Kein Thema: …“ mit „als Thema aufnehmen“, Hinweis bei beschreibenden Einträgen (über 25 Zeichen oder mehr als drei Wörter), Fehlermeldung über 40 Zeichen. „Vorschläge aus dem Text“: Themen und vorhandene Tags zuerst, neue Wörter erst nach „mehr …“
- Neu: **Verwalten → Reiter „Themen“** (hinzufügen, umbenennen, aus der Liste nehmen) und **„Auf Themen umstellen …“** – Zuordnungsdatei (CSV `Thema;alter Tag, …`, UTF-8 oder Excel/Windows-1252, Klammerzahlen und „(entfällt)“ werden übergangen) mit Vorschau (Tags vorher/nachher, betroffene Dokumente, entfallende Tags, Dokumente ohne Thema); ändert Dokumente inkl. Papierkorb, Regeln und Themenliste; rückgängig machbar
- Neu: Reiter „Tags“: ★ kennzeichnet Themen, „★ als Thema“, Filter **„nur an 1 Dokument“**, „Alle sichtbaren auswählen“. Umbenennen/Löschen eines Tags zieht die Themenliste mit
- Behoben: Tags über 40 Zeichen wurden beim Speichern **stillschweigend gekürzt** (z. B. „Vierzig Jahre Notebook-Geschichte: vom N“) – jetzt Meldung, nichts wird gespeichert
- Behoben: Sicherungsdateien für „Rückgängig“ blieben nach Programmende in `%LOCALAPPDATA%\Babierlos-BL\tmp\rueckgaengig` liegen – sie werden beim Öffnen des Archivs entfernt
- Rückgängig sichert jetzt neben Regeln auch die Themenliste
- 136 automatische Tests (neu: Zuordnungsdatei UTF-8/Excel, Umstellen mit Vorschau/Papierkorb/Regeln/Rückgängig, übrige Tags behalten, Themenliste erweitern und mitziehen, Textvorschläge mit Themen, lange Tags, Aufräumen der Sicherungen, Server-Routen)

## 0.2.16 (02.10.2026)
- Neu: **Seiten bearbeiten** (bisher „Seiten ordnen“) – zusätzlich **drehen** (↻, 90°-Schritte, Taste R, „Alle drehen“), **entfernen** (✕, z. B. leere Rückseiten) und **teilen** (✂ vor einer Seite: ab dort ein neues Dokument mit Datum, Korrespondent, Typ, Tags des Ausgangsdokuments, Titel „… (Teil n)“ und Herkunftsnotiz). Rückfrage bei Entfernen/Teilen; alles rückgängig machbar (geteilte Teile werden dabei entfernt). Originale bleiben unverändert; Auswahl/Reihenfolge/Drehung werden vermerkt (`seitenfolge`, `seitendrehung`, `seiten_natur`) und von Texterkennung und Zusammenfügen beibehalten; der erkannte Text folgt der Auswahl
- Neu: **Tags, Korrespondenten, Typen verwalten** (Menü Hilfe und Stift ✎ in der Seitenleiste) – Umbenennen, Zusammenführen (auch Groß-/Kleinschreibungs-Varianten), Löschen; gilt für alle Dokumente inkl. Papierkorb und für die Regeln (Regeln ohne verbleibendes Ergebnis werden entfernt und genannt); rückgängig machbar, auch für die Regeln
- Neue Server-Routen: `GET /api/stammdaten?art=…`, `POST /api/stammdaten`; `POST /api/doc/<id>/seiten` nimmt jetzt `seiten` (mit Drehung) und `teilen`
- 128 automatische Tests (neu: Drehen/Entfernen, Teilen + Rückgängig + Quellabgleich, Texterkennung mit Auswahl/Drehung, Zusammenfügen bearbeiteter Quellen, Verwaltung inkl. Regeln und Rückgängig, Server-Routen)

## 0.2.15 (02.10.2026)
- Neu: **Rückgängig** – Schaltfläche in der Kopfleiste und Strg+Z; zusätzlich „Rückgängig“ in den Meldungen. Zurücknehmen lassen sich: Angaben speichern (inkl. Umbenennen der Archivdateien), Papierkorb/Wiederherstellen (einzeln und als Sammelaktion, auch aus „Quelle abgleichen“ und „Archiv aufräumen“), **Zusammenfügen** (Ursprungsdokumente zurück, zusammengefügtes Dokument entfernt), **Seiten ordnen**, Sammelaktionen Tags/Korrespondent/Typ/Regeln/Tags aus Datei. Verlauf bis Programmende, 30 Schritte; wurde ein Dokument danach anderweitig verändert, wird nichts angefasst und eine Meldung erscheint
- Neu: **Seiten ordnen** im Dokument – Vorschaubilder aller Seiten, Ziehen mit der Maus, ◀ ▶ und Pfeiltasten, „Umkehren“. Gespeichert wird in der Archiv-PDF; die Reihenfolge wird als `seitenfolge` vermerkt und von Texterkennung und Zusammenfügen beibehalten. Neue Adresse `/doc/<id>/seite/<n>` (Seitenbild)
- Geändert: **Dokumenttyp** – die Auswahlliste zeigt zuerst die am häufigsten vergebenen Typen, danach die übrigen Standardtypen (bisher Standardtypen zuerst)
- Behoben: **„Texterkennung nachholen“ bei zusammengefügten Dokumenten** mit mehreren PDF-Originalen baute die PDF nur aus dem ersten Original neu auf – die übrigen Seiten fehlten danach in der Archiv-PDF (die Originale selbst blieben erhalten). Jetzt werden alle Originale in Reihenfolge verwendet
- 121 automatische Tests (neu: Seiten ordnen, Rückgängig für Angaben/Seiten/Zusammenfügen/Papierkorb, Konflikt, Verlaufsgrenze, Texterkennung zusammengefügter PDFs mit Seitenfolge, Typ-Reihenfolge, Server-Routen)

## 0.2.14 (01.10.2026)
- Neu: Der **Eingangsordner (Scanner) wird automatisch in die Quellordner-Liste** für „Quelle abgleichen“ aufgenommen – beim Programmstart und wenn er in den Einstellungen geändert wird. Verarbeitete Scans im Unterordner `_verarbeitet` werden beim Abgleich mit gelesen (Erkennung über den Dateiinhalt). Wer den Eingangsordner bewusst aus der Liste entfernt, bekommt ihn nicht wieder hinzugefügt, solange derselbe Eingangsordner eingestellt bleibt (Einstellung `quellabgleich_eingang`)
- 113 automatische Tests (neu: Eingangsordner als Quellordner, Scans in `_verarbeitet`)

## 0.2.13 (01.10.2026)
- Behoben (Befund aus der Praxis): **Quelle abgleichen kannte nur einen Quellordner** – bei zwei Quellordnern erschienen alle Dokumente des anderen Ordners fälschlich als „nicht mehr vorhanden“ (Screenshot: 152 von 280). Jetzt werden **beliebig viele Quellordner** gemeinsam geprüft (ein Ordner je Zeile); fehlend ist nur, was in keinem davon vorkommt. Ist einer nicht erreichbar oder leer, bricht der Abgleich mit Nennung des Ordners ab
- Neu: **Quellordner werden im Programm gespeichert** – Einstellungen → „Quellordner“ (je Rechner); der Ordnerimport trägt den importierten Ordner automatisch ein; doppelte und in einem anderen enthaltene Ordner entfallen. Der Assistent ist damit vorbelegt
- Neu: **Vorschau im Assistenten** – Vorschaubild je Eintrag (Bild oder erste PDF-Seite) und große Dokumentvorschau rechts (Klick auf den Eintrag; der erste ist geöffnet). Häkchen und Vorschau sind getrennt (Eingabetaste = Vorschau, Leertaste = Häkchen). Schmale Fenster: Vorschau oben
- Geändert: `/doc/<id>/thumb` liefert jetzt auch für PDF-Dokumente ein Vorschaubild (erste Seite)
- 111 automatische Tests (neu: mehrere Quellordner, nicht erreichbarer/leerer Ordner, Liste bereinigen und speichern, Ordnerimport merkt Ordner, PDF-Vorschau)

## 0.2.12 (01.10.2026)
- Neu: **Quelle abgleichen** (Menü Hilfe) – zeigt, welche Archivdokumente ihr Original in der Quelle (einem Ordner samt Unterordnern) nicht mehr haben. Verglichen wird der Dateiinhalt (SHA-256), Umbenennen/Verschieben im Ordner ist unkritisch. Gruppen: „Quelle nicht mehr vorhanden“, „teilweise vorhanden“ (zusammengefügte Dokumente), „Quelle verändert – bitte prüfen“ (gleicher Name, anderer Inhalt). Nichts ist vorausgewählt; ausgewählte Dokumente kommen erst nach Bestätigung in den Papierkorb (wiederherstellbar), endgültig gelöscht wird nie
- Schutz: leerer oder nicht erreichbarer Quellordner → keine Vorschläge; Warnung, wenn weniger als 10 % der Dokumente im Ordner gefunden werden; der Archivordner wird übergangen bzw. ist als Quelle unzulässig; E-Mail-Anhänge nur über den gespeicherten Pfad der .eml prüfbar
- Neu: **Quellpfad wird gespeichert** (`originale[].quell_pfad` in der JSON-Datei, Anzeige „Quelle“ in den Angaben des Dokuments) bei Ordnerimport, bei Eingangsordner nur wenn die Dateien dort bleiben (sonst nicht, sie werden ja verschoben) und als Pfad der .eml bei Mail-Anhängen. Nicht möglich beim Hochladen per Ziehen & Ablegen (der Browser kennt den Pfad nicht). Zusammenfügen übernimmt die Pfade. Format-Version bleibt 1 (zusätzliches Feld)
- Neu: Wird beim Ordnerimport eine bereits vorhandene Datei erkannt (Duplikat), wird bei Dokumenten ohne Quellpfad **der Pfad nachgetragen** („Quellpfad nachgetragen“) – so lassen sich ältere Dokumente für den Abgleich nachrüsten
- Neu: Einstellungen `quellabgleich_ordner` und `quellabgleich_alle` (zuletzt gewählter Ordner; auch Dokumente ohne/mit anderem Quellpfad nach Inhalt prüfen)
- Neu: Server-Routen `GET /api/quellabgleich`, `POST /api/quellabgleich/start`
- Behoben (vor Auslieferung gefunden): Im Ergebnisfenster erschien über der Quellzeile der Text „null“
- 107 automatische Tests (neu: Quellpfad speichern/nachtragen, Abgleich mit gelöschter, verschobener und veränderter Quelle, Bestand ohne Pfad, andere Quelle, Warnung, Sicherheitsgrenzen, Archiv im Quellordner, zusammengefügte Dokumente, E-Mail-Anhänge, Eingangsordner, Server-Route)

## 0.2.11 (01.10.2026)
- Neu: **Bilder beim Import aussortieren** – beim Import von Ordnern, über den Eingangsordner und beim Hochladen von mindestens vier Bildern werden jetzt übersprungen: Ordner gespeicherter Webseiten („Seite_files“, „Seite_Dateien“), Größenvarianten desselben Bildes („bild-300x200“, „bild-768x419“ – nur die größte wird importiert, verglichen wird auch der Bildinhalt) und Bilder, deren lange Seite unter der Mindestgröße liegt (Standard 400 Pixel). Übersprungene Dateien stehen im Auftrag als „übersprungen“ mit Grund; der Eingangsordner verschiebt sie nach `_uebersprungen`. Hochgeladene Einzelbilder (bis drei) und „zu einem Dokument zusammenfassen“ bleiben unverändert
- Neu: **Archiv aufräumen (Bilder)** – Assistent im Menü Hilfe und in den Einstellungen. Er schlägt für das vorhandene Archiv Größenvarianten, dasselbe Bild in anderer Größe unter anderem Namen, sehr kleine Bilder und Bilder ohne erkennbaren Text vor (mit Vorschaubildern, „behalten: …“-Zeile, Alle/Keine). Es geschieht nichts ohne Bestätigung; ausgewählte Dokumente kommen in den Papierkorb (wiederherstellbar)
- Neu: Einstellungen → „Bilder beim Import“ (Webseitenordner überspringen, Varianten zusammenfassen, Mindestgröße; 0 = aus)
- Verbessert: E-Mails – Bilder im Mailtext (Signaturlogos, Tracking-Pixel, `cid:`) und sehr kleine eingebettete Bilder werden nicht mehr als Anhang importiert; fehlen echte Anhänge, erscheint eine klare Meldung
- Neu: Vorschaubild-Adresse `/doc/<id>/thumb` (für den Assistenten)
- 95 automatische Tests (neu: Bildfilter, Aufräum-Analyse, Server-Routen)

## 0.2.10 (01.10.2026)
- Geändert: **Programm-Icon** – statt der roten Schleife (0.2.9, wirkte zu verspielt) hält jetzt ein schlichtes dunkles Band mit feinen Linien die drei Dokumentkarten zusammen. Alle Symboldateien (ICO 16–256 px, PNG, Logo, Favicon) entsprechen dem neuen Icon
- `werkzeuge/icon_band.py` (ersetzt `icon_schleife.py`) legt das Band auf `icon_basis.png` und erzeugt `icon_quelle.png` (benötigt Pillow, numpy, opencv-python); `icon_erzeugen.py` (nur Pillow) baut daraus die Symboldateien

## 0.2.9 (01.10.2026)
- Neu: **Programm-Icon mit Schleife** – ein rotes Band mit Schleifenknoten hält die drei Dokumentkarten zusammen (Sinnbild für „zusammengefasst/abgelegt“). Alle Symboldateien (ICO 16–256 px, PNG, Logo, Favicon) entsprechen dem neuen Icon
- `werkzeuge/icon_schleife.py` setzt die Schleife auf `icon_basis.png` (benötigt Pillow, numpy, opencv-python) und erzeugt `icon_quelle.png`; `icon_erzeugen.py` (nur Pillow) baut daraus die Symboldateien

## 0.2.8 (01.10.2026)
- Neu: **Programm-Icon erneuert** – drei Dokumentkarten (Orange, Grün, Hellblau) mit Textzeilen. Das Motiv füllt die Fläche fast vollständig aus (nur ca. 1,5 % Rand, vorher deutlich mehr), damit es in Explorer, Taskleiste und Verknüpfungen groß wirkt
- Hintergrund freigestellt (transparent, gut auf hellem und dunklem Windows-Design); verwaiste Linienreste hinter den Karten entfernt
- `babierlos_bl.ico` enthält 16, 24, 32, 48, 64, 128 und 256 px; Logo in der Oberfläche (`web/logo.png`), Favicon und `babierlos_bl.png` entsprechen dem neuen Icon
- `werkzeuge/icon_erzeugen.py` erzeugt alle Symboldateien aus `werkzeuge/icon_quelle.png` (Vorlage: `icon_original.png`)

## 0.2.7 (30.09.2026)
- Behoben: Die Aktionsleiste für angehakte Dokumente (Tags, Zusammenfügen, Papierkorb …) scrollte mit der Liste weg und war dann nicht mehr zu sehen. Sie bleibt jetzt mit der Kopfzeile fest oben in der Liste; „Zusammenfügen“ steht vorn und ist hervorgehoben

## 0.2.6 (30.09.2026)
- Neu: **Dokumente zusammenfügen** – beim Import jetzt auch PDF-Dateien und gemischt mit Bildern (bisher nur Bilder), und für bereits archivierte Dokumente über die Mehrfachauswahl (Reihenfolge wählbar, Ursprungsdokumente wahlweise in den Papierkorb)
- Behoben: Dokumenttyp/Korrespondent zeigten die Auswahl nur, wenn das Feld leer war. Der Pfeil ▾ im Feld zeigt jetzt immer alle Einträge
- Neu: Menü **Ansicht** – „Vier Spalten“ (Filter | Liste | Vorschau | Angaben), Filterleiste aus-/einblenden, Liste ausblenden, Größen zurücksetzen (Einstellung wird gespeichert). Die Schaltfläche „Vorschau groß“ entfällt
- Neu: Python-Pakete (pillow-heif u. a.) lassen sich in der Systemprüfung per Schaltfläche „Jetzt installieren“ einrichten (nur Python-Version)
- Hinweise an den Feldern: Korrespondent (Bedeutung), Kästchen in der Liste (Sammelaktionen)

## 0.2.5 (30.09.2026)
- Neu: „Vorschläge aus dem Text“ im Dokument (neben den Tags). Das Programm schlägt Tags aus dem erkannten Text vor: zuerst im Archiv schon verwendete Tags, die im Text vorkommen (grün), dann häufige Hauptwörter (violett; seltene Wörter und Wörter aus der Überschrift werden bevorzugt, Füllwörter und Beugungsformen werden berücksichtigt). Gespeichert wird nichts ohne Klick auf den Vorschlag und „Speichern“
- Hintergrund: Web-Ausdrucke und Web-Bilder enthalten keine eingebetteten Tags – „Tags aus Datei“ kann dort nichts finden

## 0.2.4 (30.09.2026)
- Neu: „Datei-Metadaten“ und bei „Keine neuen Tags …“ der Link „Warum?“ zeigen, welche Metadatenfelder in der Originaldatei stehen (PDF-Felder, XMP, EXIF/Windows-Tags, IPTC, PNG-Textfelder) und was daraus als Tag gelesen wird – damit sieht man, ob die Datei wirklich keine Tags enthält
- Neu gelesen: PNG-Textfelder „Keywords“/„Subject“, Lightroom-Hierarchie (lr:hierarchicalSubject, letztes Glied), Windows-Fotos (MicrosoftPhoto:LastKeywordXMP), digiKam-Tagliste

## 0.2.3 (30.09.2026)
- Neu: Schaltfläche „Im System-Viewer“ öffnet die PDF im Standardprogramm von Windows; „Original öffnen“ öffnet die Originaldatei ebenso (nur Dateien aus dem Archiv, nur bekannte Dateitypen). „PDF im Browser“ (Tab) und „Original speichern“ bleiben
- Neu: Explorer-artige Größenänderung – Trennlinien zwischen Seitenleiste, Liste und Dokumentbereich sowie unter der PDF-Vorschau sind ziehbar (auch mit Pfeiltasten; Doppelklick = Standard); die Größen werden gespeichert
- Neu: „Vorschau groß“ blendet Seitenleiste und Liste aus (Esc oder „Liste einblenden“ zurück)
- Behoben: Der rote Browser-Hinweis vom Programmstart blieb auch nach Ändern der Browser-Einstellung stehen und erschien bei jedem Neuladen wieder

## 0.2.2 (30.09.2026)
- Behoben: Lief nach einem Update noch die alte Programmversion im Hintergrund, öffnete der Start nur deren Fenster – die alte Version arbeitete dann mit den neuen Dateien (z. B. „Browser: auto, edge, chrome, firefox oder standard“ obwohl Chromium in der Liste stand). Jetzt wird eine Instanz anderer Version beendet und durch die neue ersetzt (außer es läuft dort gerade ein Import)

## 0.2.1 (30.09.2026)
- Neu: Browser „Chromium“ (eigenes App-Fenster ohne Adressleiste); Edge wird bei „Automatisch“ nur noch als letzte Möglichkeit genommen
- Neu: Einstellung „Pfad zum Browser“ (z. B. portables Chromium)
- Behoben: Wurde der gewählte Browser nicht gefunden, öffnete sich stillschweigend ein normaler Tab. Jetzt probiert das Programm die übrigen Browser und meldet es (Hinweis beim Start, Systemprüfung, Protokoll)
- Neu: Statusleiste „Fenster: <Browser>“ zeigt, in welchem Browser das Fenster läuft; Systemprüfung listet gefundene Browser samt Pfad

## 0.2 (30.09.2026)
- Download-Links für Python, Tesseract-Installer, deutsche Sprachdatei (deu.traineddata) und Python-Pakete an allen Stellen der Installation: Willkommensfenster beim ersten Start, Systemprüfung (mit Status je Komponente, Kopieren des pip-Befehls, Schaltfläche „Ordner öffnen“ für tessdata), `--check`, Start-Batch (wenn Python fehlt), README und Handbuch (Tabelle „Installation“)
- Tags beim Import aus der Datei übernehmen: PDF-Schlüsselwörter und XMP, Bilder (Windows-Tags/EXIF, IPTC, XMP), E-Mail-Kopfzeilen (Keywords, Categories, X-Gmail-Labels, Thunderbird-Schlagwörter); gilt für alle Importwege
- Optional: Namen der Unterordner als Tags (Ordnerimport und Eingangsordner)
- „Tags aus Datei“ für bereits importierte Dokumente (einzeln und in der Auswahlleiste); ergänzt nur, entfernt nie
- Auftragsprotokoll zeigt die vergebenen Tags
- Einstellungen: zwei neue Schalter für Tags; Export/Import zwischen Rechnern verschoben auf 0.3

## 0.1.1 (30.09.2026)
- Fehlermeldung bei fehlendem Paket pypdf jetzt verständlich (vorher „Unerwarteter Fehler“)
- run_test.bat installiert fehlende Pakete selbst; Tests brechen bei fehlenden Paketen mit klarer Meldung ab

## 0.1 (30.09.2026) – erste Version
- Archiv mit durchsuchbarer PDF + JSON-Metadaten + Original (Format-Version 1), Suchindex SQLite/FTS5 (jederzeit neu aufbaubar)
- Import: Dateien, Ordner, Drag & Drop, Eingangsordner (Scanner), .eml mit Anhängen; Duplikaterkennung (SHA-256)
- Texterkennung mit Tesseract (Deutsch/Englisch), Datums-, Titel-, Typ- und Korrespondentenerkennung, Regeln
- Oberfläche im Browserfenster (Edge, Chrome, Firefox oder Standardbrowser), hell/dunkel, farbige Symbole
- Papierkorb mit endgültigem Löschen (Löschmarke für spätere Synchronisierung), Massenaktionen
- Handbuch, Systemprüfung, Tests, EXE-Build
- Geplant: 0.2 Export/Import zwischen Rechnern
