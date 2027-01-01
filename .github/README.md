<p align="center">
  <img src="/.github/bilder/logo.png" width="110" alt="Babierlos-Logo: drei bunte Blätter">
</p>
<h1 align="center">Babierlos</h1>
<p align="center">
  <b>Papierloses Büro für den eigenen PC.</b><br>
  Dokumente scannen, mit dem Handy fotografieren oder importieren.<br>
  Per Volltext durchsuchen und wiederfinden.<br>
  Kein Server, kein Konto, keine Cloud.
</p>
<p align="center">
  <b>Deutsch</b> · <a href="/.github/README.en.md">English</a>
</p>
<p align="center">
  <a href="https://replikant.net/#babierlos_bl"><img src="/.github/bilder/knopf_windows.svg" height="56" alt="Für Windows laden (EXE-Paket, Windows 11)"></a>
  <a href="https://replikant.net/#babierlos_bl"><img src="/.github/bilder/knopf_debian.svg" height="56" alt="Für Debian laden (.deb-Paket, Debian 13)"></a>
  <a href="https://replikant.net/handbuecher/babierlos_handbuch.html"><img src="/.github/bilder/knopf_handbuch.svg" height="56" alt="Handbuch lesen"></a>
</p>
<p align="center">Für einen Download bitte diese Buttons verwenden. „Download ZIP“ neben „About“ liefert nur den Quellcode.</p>
<p align="center"><sub>Version 1.14.1 · Beta · kostenlos · GPL-3.0-or-later · Oberfläche und Handbuch Deutsch und Englisch</sub></p>

![Hauptfenster: links Filter, in der Mitte die Dokumentliste, rechts eine geöffnete Stromrechnung mit ihren Angaben](/.github/bilder/babierlos.png)

<p align="center"><sub>Alle Bilder zeigen erfundene Beispieldokumente.</sub></p>

## Warum Babierlos?

<table>
  <tr>
    <td width="50%" valign="top"><b>🔒 Ihre Daten bleiben bei Ihnen</b><br>Die Dokumente liegen als normale PDF in normalen Ordnern auf Ihrem Rechner. Sie kommen auch ohne Babierlos daran.</td>
    <td width="50%" valign="top"><b>🔎 Alles ist durchsuchbar</b><br>Die Texterkennung liest auch gescannte Briefe und fotografierte Belege.</td>
  </tr>
  <tr>
    <td width="50%" valign="top"><b>🗂️ Weniger Tipparbeit</b><br>Babierlos schlägt Datum, Absender, Dokumenttyp, Betrag und Fälligkeit vor. Sie bestätigen oder ändern.</td>
    <td width="50%" valign="top"><b>↩️ Fehler sind umkehrbar</b><br>Rückgängig, Papierkorb, frühere Stände und eine Sicherungskopie, die sich prüfen und zurückspielen lässt.</td>
  </tr>
</table>

## Einblicke

| Suchen | Fälliges im Blick, hier dunkel |
|---|---|
| [![Suche nach „heiz“: drei Treffer mit markierter Fundstelle, darunter ein gescannter Brief](/.github/bilder/suche.png)](/.github/bilder/suche.png) | [![Ansicht „Fällig“ im dunklen Design: drei Rechnungen nach Fälligkeit sortiert](/.github/bilder/faellig.png)](/.github/bilder/faellig.png) |
| Wortanfang genügt. Die Fundstelle ist markiert, auch im Text gescannter Briefe. | Offene Rechnungen mit Betrag und Frist, die früheste zuerst. |

<details>
<summary><b>Importfenster ansehen</b></summary>

![Importfenster: Dateien oder Ordner hineinziehen oder auswählen](/.github/bilder/import.png)

</details>

## Was es kann
- **Erfassen mit Scanner:** Netzwerkscanner (AirScan/eSCL) direkt aus dem Programm
- **Erfassen mit dem Handy:** Beleg fotografieren oder PDF wählen und im Heimnetz an den PC geben, ohne Kabel und ohne Konto (mit Android geprüft, mit iPhone noch nicht)
- **Importieren:** PDF, Bilder, Office-Dateien und E-Mails (.eml, .msg)
- **E-Rechnungen lesen:** ZUGFeRD und XRechnung
- **Ordnen:** Tags, Themen, eigene Felder, Regeln, gespeicherte Ansichten
- **PDF/A-2b:** auf Wunsch, mit Ghostscript

## Installieren

| System | Datei | So geht es |
|---|---|---|
| **Windows 11** | EXE-Paket (empfohlen) | ZIP entpacken, EXE doppelklicken. Für die Texterkennung zusätzlich [Tesseract](https://github.com/UB-Mannheim/tesseract/wiki) installieren. Python ist nicht nötig. |
| **Debian 13, 64 Bit** | `.deb` | Doppelklicken, „Installieren“ wählen. Tesseract kommt mit. |
| Andere Linux-Systeme | Quellcode | `bash install.sh` (nur unter Debian 13 mit KDE geprüft) |
| Aus dem Quellcode | dieses Repository | Python 3.11 oder neuer, unter Windows `start_babierlos.bat` |

Alle Downloads mit Prüfsummen: **[replikant.net](https://replikant.net/#babierlos_bl)**

> [!NOTE]
> **Windows warnt beim ersten Start**, weil die EXE nicht signiert ist. Bei SmartScreen hilft „Weitere Informationen“, dann „Trotzdem ausführen“. Ist **Smart App Control** eingeschaltet, läuft Babierlos derzeit gar nicht. Einzelheiten: [LIES-MICH-ZUERST.txt](/LIES-MICH-ZUERST.txt).

## Vor dem Einsatz lesen

> [!IMPORTANT]
> **Beta:** Babierlos ist bisher nur auf Rechnern des Autors und in einer Windows-Sandbox geprüft, noch nicht von fremden Personen. Legen Sie vor dem Einsatz mit echten Unterlagen eine Sicherung außerhalb des Programms an. Vernichten Sie Originale erst, wenn die digitale Fassung geprüft und gesichert ist.

- **Nicht GoBD-konform.** Für Privatpersonen ist das in aller Regel ohne Bedeutung. Wichtig ist es für Selbstständige, Betriebe und alle anderen mit steuerlichen Aufbewahrungspflichten: Für solche Unterlagen ersetzt Babierlos die vorgesehenen Verfahren nicht. Auch Privatpersonen müssen Rechnungen für Arbeiten an Haus oder Grundstück zwei Jahre aufbewahren. Heben Sie dafür das Original auf, ob Papier oder Datei.
- Gedacht für eine Person an einem Rechner, kein Mehrbenutzer-System.
- **Freizeitprojekt** eines Einzelnen. Ob und wann eine Antwort kommt, ist nicht zugesagt.

<details>
<summary><b>Welche Internetverbindungen gibt es?</b></summary>

Ihre Dokumente verlassen den Rechner nicht. Ins Internet geht das Programm nur für zwei Dinge:
- **Versionsprüfung:** höchstens einmal täglich eine kleine Datei von replikant.net, abschaltbar.
- **Ghostscript unter Windows:** Download von GitHub, nur nach Ihrer Zustimmung.

Im Heimnetz spricht es mit Ihrem Scanner und, wenn Sie die Handy-Übergabe starten, mit Ihrem Handy.

</details>

<details>
<summary><b>Wie ist es geprüft?</b></summary>

Version 1.14.1 (01.01.2027), 2161 automatische Tests ohne Fehler: unter Linux 27 übersprungen, unter Windows 147, weil die Browsertests nur unter Linux laufen. Dazu Handtests des Autors unter Windows 11 und Debian 13 mit KDE. Bekannte Lücken stehen in der ausführlichen [README.md](/README.md) und je Version im [CHANGELOG.md](/CHANGELOG.md).

Tests selbst starten: unter Windows `run_test.bat`, sonst `python3 -m unittest`. Die Tests erwarten ein deutsch eingestelltes System und einen festen Ordner. Auf einem englischen System oder unter `/tmp` schlagen einige fehl, ohne dass das Programm defekt ist.

Die Meldungen der Prüfwerkzeuge (Ruff, mypy, Pylint, Bandit), die Claude als harmlos eingestuft hat, stehen mit Begründung in `codepruefer_geprueft.json`.

</details>

## Mitmachen
Fehler und Testberichte bitte als [Issue](https://github.com/replikanter/babierlos/issues/new/choose) melden, **ohne echte Dokumente und ohne persönliche Angaben**. Fremder Programmcode wird nicht angenommen, siehe [CONTRIBUTING.md](/.github/CONTRIBUTING.md). Sicherheitslücken: [SECURITY.md](/.github/SECURITY.md).

## Mit KI entwickelt
Der Code wurde von der KI Claude (Anthropic) geschrieben. Idee, Anforderungen und Praxistests: Bernhard Lickert. Die urheberrechtliche Einordnung ist nicht abschließend geklärt. Im Programm selbst arbeitet keine KI.

## Lizenz und Haftung
© 2026–2027 Bernhard Lickert, [GPL-3.0-or-later](/LICENSE). Fremdbestandteile: [THIRD-PARTY-NOTICES.txt](/THIRD-PARTY-NOTICES.txt). Nutzung auf eigene Gefahr. Der Autor und Claude (Anthropic) haften nicht für Schäden, Datenverlust, falsch erkannten Text oder falsch zugeordnete Dokumente.
