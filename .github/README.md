# Babierlos (Beta)

**Papierloses Büro für den eigenen PC: Dokumente scannen, importieren, durchsuchen und wiederfinden.** Alles bleibt auf Ihrem Rechner, abgelegt als normale PDF in normalen Ordnern. Kein Server, kein Konto, keine Cloud.

*English: local document archive for one person on Windows and Debian 13. Interface and manual in German and English. See [README.en.md](/README.en.md).*

![Programmfenster mit erfundenen Beispieldokumenten](/.github/bilder/babierlos.png)

> **Beta:** Babierlos ist bisher nur auf Rechnern des Autors und in einer Windows-Sandbox geprüft, noch nicht von fremden Personen. Legen Sie vor dem Einsatz mit echten Unterlagen eine Sicherung außerhalb des Programms an. Vernichten Sie Originale erst, wenn die digitale Fassung geprüft und gesichert ist.

> **Freizeitprojekt:** Babierlos entsteht in der Freizeit eines Einzelnen. Fehlermeldungen sind willkommen. Ob und wann eine Antwort kommt, ist nicht zugesagt.

## Was es kann
- Scannen über Netzwerkscanner (AirScan/eSCL), Import von PDF, Bildern, Office-Dateien und E-Mails (.eml, .msg)
- Texterkennung mit Tesseract und Volltextsuche
- Vorschläge für Datum, Absender, Dokumenttyp, Betrag und Fälligkeit; E-Rechnungen (ZUGFeRD, XRechnung)
- Tags, Themen, eigene Felder, Regeln, gespeicherte Ansichten
- Papierkorb, frühere Stände, Sicherungskopie mit Prüfen und Zurückspielen
- Auf Wunsch: Dokumente vom Handy im Heimnetz übergeben (erster Versuch)

## Was es nicht ist
- **Nicht GoBD-konform.** Für aufbewahrungspflichtige steuerliche Unterlagen ersetzt es die vorgesehenen Verfahren nicht.
- Kein Mehrbenutzer-System und kein Server.
- Standardmäßig kein PDF/A. PDF/A-2b gibt es nur auf Wunsch und mit Ghostscript.

## Installieren
Downloads: [replikant.net](https://replikant.net/)

| System | Datei | So geht es |
|---|---|---|
| **Windows 11** | EXE (empfohlen) | ZIP entpacken, EXE doppelklicken. Python ist nicht nötig, [Tesseract](https://github.com/UB-Mannheim/tesseract/wiki) für die Texterkennung schon. |
| **Debian 13, 64 Bit** | `.deb` | Doppelklicken, „Installieren“ wählen. Tesseract kommt mit. |
| Andere Linux-Systeme | Quellcode | `bash install.sh` (nur unter Debian 13 mit KDE geprüft) |
| Aus dem Quellcode | dieses Repository | Python 3.11 oder neuer, unter Windows `start_babierlos.bat` |

**Windows warnt beim ersten Start**, weil die EXE nicht signiert ist. Bei SmartScreen hilft „Weitere Informationen“, dann „Trotzdem ausführen“. Ist **Smart App Control** eingeschaltet, läuft Babierlos derzeit gar nicht. Einzelheiten: [LIES-MICH-ZUERST.txt](/LIES-MICH-ZUERST.txt).

Das Handbuch liegt als `Handbuch.html` bei und öffnet sich im Programm unter *Hilfe → Handbuch öffnen*. GitHub zeigt HTML-Dateien nur als Quelltext.

## Internetverbindungen
Ihre Dokumente verlassen den Rechner nicht. Ins Internet geht das Programm nur für zwei Dinge:
- **Versionsprüfung:** höchstens einmal täglich eine kleine Datei von replikant.net, abschaltbar.
- **Ghostscript unter Windows:** Download von GitHub, nur nach Ihrer Zustimmung.

Im Heimnetz spricht es mit Ihrem Scanner und, wenn Sie die Handy-Übergabe starten, mit Ihrem Handy.

## Wie es geprüft ist
Version 1.14.1 (01.01.2027), 2161 automatische Tests ohne Fehler: unter Linux 27 übersprungen, unter Windows 147, weil die Browsertests nur unter Linux laufen. Dazu Handtests des Autors unter Windows 11 und Debian 13 mit KDE. Bekannte Lücken stehen in der ausführlichen [README.md](/README.md) und je Version im [CHANGELOG.md](/CHANGELOG.md).

Tests selbst starten: unter Windows `run_test.bat`, sonst `python3 -m unittest`. Die Tests erwarten ein deutsch eingestelltes System und einen festen Ordner. Auf einem englischen System oder unter `/tmp` schlagen einige fehl, ohne dass das Programm defekt ist.

Die Meldungen der Prüfwerkzeuge (Ruff, mypy, Pylint, Bandit), die Claude als harmlos eingestuft hat, stehen mit Begründung in `codepruefer_geprueft.json`.

## Mit KI entwickelt
Der Code wurde von der KI Claude (Anthropic) geschrieben. Idee, Anforderungen und Praxistests: Bernhard Lickert. Die urheberrechtliche Einordnung ist nicht abschließend geklärt. Im Programm selbst arbeitet keine KI.

## Mitmachen
Fehler und Testberichte bitte als [Issue](https://github.com/replikanter/babierlos/issues) melden, **ohne echte Dokumente und ohne persönliche Angaben**. Fremder Programmcode wird nicht angenommen, siehe [CONTRIBUTING.md](/.github/CONTRIBUTING.md). Sicherheitslücken: [SECURITY.md](/.github/SECURITY.md).

## Lizenz und Haftung
© 2026–2027 Bernhard Lickert, [GPL-3.0-or-later](/LICENSE). Fremdbestandteile: [THIRD-PARTY-NOTICES.txt](/THIRD-PARTY-NOTICES.txt). Nutzung auf eigene Gefahr. Der Autor und Claude (Anthropic) haften nicht für Schäden, Datenverlust, falsch erkannten Text oder falsch zugeordnete Dokumente.
