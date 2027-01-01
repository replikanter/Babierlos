# Babierlos – Testplan für Fremdrechner (Beta)

Vielen Dank fürs Testen. Dauer: etwa 45 Minuten. Es geht um drei Dinge, die der Autor nur auf eigenen Rechnern prüfen konnte: **Sicherung und Wiederherstellung**, **deutsche Texterkennung**, **HEIC-Fotos** – und um die Frage, **ob das Programm überhaupt startet**.

**Wichtig:** Nehmen Sie nur harmlose Testdokumente (Prospekte, eigene Einkaufsbelege ohne Namen). Keine echten Verträge oder Ausweise. Alles läuft lokal; es wird nichts verschickt.

Bitte währenddessen Notizen im `FRAGEBOGEN.md` machen und ihn am Ende als Issue einstellen (Reiter „Issues“ der Projektseite; öffentlich sichtbar). Bildschirmfotos von Fehlermeldungen helfen sehr (vorher persönliche Angaben wie Benutzername im Pfad schwärzen).

## 0. Vorbereitung
1. ZIP entpacken (nicht aus dem ZIP heraus starten), an einen beliebigen Ort, z. B. `Dokumente\Babierlos-Test`.
2. Tesseract mit deutschem Sprachpaket installieren (Link in `README.md`, Schritt 2). Das ist Pflicht für Test C.
3. Notieren: Windows-Version (Start → Einstellungen → System → Info), Edition (Home/Pro), 32/64 Bit, Virenprogramm, Smart App Control an/aus (Windows-Sicherheit → App- & Browsersteuerung).

## A. Start (Schweregrad hoch, wenn es scheitert)
| Schritt | Erwartung | Ergebnis |
|---|---|---|
| A1 | Wenn eine EXE im Ordner `EXE\` liegt: Doppelklick. Es erscheint eine Warnung, die Sie wegklicken können, **oder** das Programm startet. | Meldung wörtlich notieren |
| A2 | Blockiert Windows die EXE ganz: `start_babierlos.bat` doppelklicken, den Fragen folgen. | startet / startet nicht |
| A3 | Im Programm: Einstellungen → Versionen prüfen / aktualisieren. Alles „Vorhanden“ außer „Optional“? | Bildschirmfoto |

## B. Sicherung und Wiederherstellung (wichtigster Teil)
Vorbereitung: Archivordner wählen (Standard ist in Ordnung). 5 bis 10 Testdokumente importieren (PDF, Foto/JPG, eine Word-Datei nur falls LibreOffice installiert ist).

| Schritt | Erwartung | Ergebnis |
|---|---|---|
| B1 | Einstellungen → Sicherung: Ziel = **zweiter lokaler Ordner** (z. B. `C:\BabierlosSicherung`). „Speichern und jetzt sichern“. | Meldung „fertig“ ohne Fehler; Dateianzahl plausibel |
| B2 | „Sicherung prüfen“ (Abschnitt „Prüfen und Wiederherstellen“). | keine Abweichungen |
| B3 | Ziel = **USB-Stick** (Ordner darauf). Sichern, prüfen. Stick abziehen, ein weiteres Dokument importieren, „Speichern und jetzt sichern“. | **klare Fehlermeldung**, kein Absturz, keine halbe Sicherung ohne Hinweis |
| B4 | Stick wieder einstecken (wenn möglich anderer Laufwerksbuchstabe). Sichern. | Stick wird wiedergefunden oder klare Meldung |
| B5 | Ziel = **Netzlaufwerk oder Netzwerkordner** (`\\Rechner\Freigabe`), falls vorhanden. Sichern, prüfen. | wie B1/B2 oder klare Meldung |
| B6 | **Wiederherstellen** in einen **neuen, leeren Ordner**. Danach dieses Archiv als Archivordner öffnen (Einstellungen). | alle Dokumente da, Vorschau und Suche gehen |
| B7 | Pfadlänge: Archiv in einen tief verschachtelten Ordner legen (mehr als ca. 200 Zeichen Pfad). Sichern. | klare Meldung oder funktioniert; Absturz = Fehler |

Bei jedem Fehler: Datei `%LOCALAPPDATA%\Babierlos\babierlos.log` (mit Notepad öffnen, persönliche Angaben prüfen) mitschicken.

## C. Deutsche Texterkennung
1. Ein gescanntes oder fotografiertes deutsches Schreiben (Prospekt, Fahrplan, Kassenbon) importieren.
2. Im Dokument den erkannten Text lesen: Umlaute (ä ö ü ß) richtig? Suchen nach einem Wort, das nur im Bild steht.
3. Notieren: Anteil der Wörter, die falsch sind (grob: wenige / viele / unbrauchbar).

## D. HEIC-Fotos (nur wenn Sie ein iPhone-Foto haben)
1. Ein Foto im HEIC-Format importieren (iPhone: Einstellungen → Kamera → Formate → „Hohe Effizienz“; per Kabel oder Cloud auf den PC).
2. Erwartung: wird importiert und lesbar; bei der EXE ohne eingebautes pi-heif eine klare Meldung.

## E. Aufräumen
Archivordner, Sicherungsordner und Programmordner löschen, wenn Sie fertig sind. Unter Einstellungen „Mit Windows starten“ nicht eingeschaltet lassen (falls zum Test aktiviert: wieder ausschalten).

## Was dem Autor am meisten hilft
Konkrete Meldungen im Wortlaut, die Windows-Version, und ob Sie mit Ihrer eigenen Datensicherung zufrieden wären, wenn dies Ihr echtes Archiv wäre.
