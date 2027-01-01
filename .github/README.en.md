<p align="center">
  <img src="/.github/bilder/logo.png" width="110" alt="Babierlos logo: three colourful sheets">
</p>
<h1 align="center">Babierlos</h1>
<p align="center">
  <b>A paperless office on your own PC.</b><br>
  Scan documents, photograph them with your phone or import them.<br>
  Search their full text and find them again.<br>
  No server, no account, no cloud.
</p>
<p align="center">
  <a href="/.github/README.md">Deutsch</a> · <b>English</b>
</p>
<p align="center">
  <a href="https://replikant.net/#babierlos_bl"><img src="/.github/bilder/knopf_windows_en.svg" height="56" alt="Download for Windows (EXE package, Windows 11)"></a>
  <a href="https://replikant.net/#babierlos_bl"><img src="/.github/bilder/knopf_debian_en.svg" height="56" alt="Download for Debian (.deb package, Debian 13)"></a>
  <a href="https://replikant.net/handbuecher/babierlos_handbuch_en.html"><img src="/.github/bilder/knopf_handbuch_en.svg" height="56" alt="Read the manual"></a>
</p>
<p align="center">To download Babierlos, please use these buttons. “Download ZIP” next to “About” only gives you the source code.</p>
<p align="center"><sub>Version 1.14.1 · beta · free of charge · GPL-3.0-or-later · interface and manual in English and German</sub></p>

![Main window: filters on the left, the document list in the middle, an open electricity bill with its details on the right](/.github/bilder/babierlos_en.png)

<p align="center"><sub>All pictures show invented German sample documents.</sub></p>

## Why Babierlos?

<table>
  <tr>
    <td width="50%" valign="top"><b>🔒 Your data stays with you</b><br>Documents are stored as ordinary PDF files in ordinary folders on your computer. You can open them without Babierlos.</td>
    <td width="50%" valign="top"><b>🔎 Everything is searchable</b><br>Text recognition also reads scanned letters and photographed receipts.</td>
  </tr>
  <tr>
    <td width="50%" valign="top"><b>🗂️ Less typing</b><br>Babierlos suggests date, sender, document type, amount and due date. You confirm or change them.</td>
    <td width="50%" valign="top"><b>↩️ Mistakes can be undone</b><br>Undo, trash, earlier versions and a backup that you can check and restore.</td>
  </tr>
</table>

## A closer look

| Search | What is due, here in dark mode |
|---|---|
| [![Search for “heiz”: two hits with the match highlighted, one of them a scanned letter](/.github/bilder/suche_en.png)](/.github/bilder/suche_en.png) | [![“Due” view in dark mode: three invoices sorted by due date](/.github/bilder/faellig_en.png)](/.github/bilder/faellig_en.png) |
| The beginning of a word is enough. The match is highlighted, even in scanned letters. | Open invoices with amount and deadline, the earliest first. |

<details>
<summary><b>Show the import window</b></summary>

![Import window: drag files or folders into it or choose them](/.github/bilder/import_en.png)

</details>

## What it can do
- **Capture with a scanner:** network scanners (AirScan/eSCL) directly from the program
- **Capture with your phone:** photograph a receipt or choose a PDF and send it to the PC within your home network, without a cable or an account (tested with Android, not yet with iPhone)
- **Import:** PDF, images, Office files and e-mails (.eml, .msg)
- **Read e-invoices:** ZUGFeRD and XRechnung
- **Organise:** tags, topics, custom fields, rules, saved views
- **PDF/A-2b:** on request, with Ghostscript

## Install

| System | File | How to |
|---|---|---|
| **Windows 11** | EXE package (recommended) | Unpack the ZIP, double-click the EXE. For text recognition, also install [Tesseract](https://github.com/UB-Mannheim/tesseract/wiki). Python is not needed. |
| **Debian 13, 64-bit** | `.deb` | Double-click, choose “Install”. Tesseract is included. |
| Other Linux systems | source code | `bash install.sh` (tested only on Debian 13 with KDE) |
| From source | this repository | Python 3.11 or newer, on Windows `start_babierlos.bat` |

All downloads with checksums: **[replikant.net](https://replikant.net/#babierlos_bl)** (page in German)

> [!NOTE]
> **Windows shows a warning on first start** because the EXE is not signed. In SmartScreen, choose “More info”, then “Run anyway”. If **Smart App Control** is switched on, Babierlos currently does not run at all.

## Please read before use

> [!IMPORTANT]
> **Beta:** So far Babierlos has been tested only on the author's computers and in a Windows sandbox, not by other people. Before you use it with real documents, make a backup outside the program. Destroy originals only after you have checked and backed up the digital version.

- **Not GoBD-compliant** (German rules for audit-proof archiving). For private individuals this hardly ever matters. It does matter for the self-employed, businesses and anyone else with a legal duty to keep tax records: for such documents, Babierlos does not replace the required procedures. In Germany, private individuals must also keep invoices for work on a house or land for two years. Keep the original for this, whether paper or file.
- Made for one person on one computer, not a multi-user system.
- **Spare-time project** of one person. No reply or response time is promised.

<details>
<summary><b>Which internet connections are there?</b></summary>

Your documents do not leave your computer. The program goes online for two things only:
- **Version check:** a small file from replikant.net, at most once a day; can be switched off.
- **Ghostscript on Windows:** download from GitHub, only with your consent.

Within your home network it talks to your scanner and, if you start the phone transfer, to your phone.

</details>

<details>
<summary><b>How is it tested?</b></summary>

Version 1.14.1 (1 January 2027): 2161 automated tests without errors; 27 skipped on Linux and 147 on Windows, because the browser tests run on Linux only. In addition, manual tests by the author on Windows 11 and Debian 13 with KDE. Known gaps are listed in the longer [English summary](/README.en.md) and in the German [CHANGELOG.md](/CHANGELOG.md).

</details>

## Contribute
Please report bugs and test results as an [issue](https://github.com/replikanter/babierlos/issues/new/choose), **without real documents or personal details**. Code contributions are not accepted, see [CONTRIBUTING.md](/.github/CONTRIBUTING.md). Security problems: [SECURITY.md](/.github/SECURITY.md).

## Developed with AI
The code was written by the AI Claude (Anthropic). Idea, requirements and practical tests: Bernhard Lickert. Its copyright status has not been conclusively clarified. The program itself does not use AI. This English text was also written by Claude; nobody with English as a mother tongue has read it.

## License and liability
© 2026–2027 Bernhard Lickert, [GPL-3.0-or-later](/LICENSE). Third-party components: [THIRD-PARTY-NOTICES.txt](/THIRD-PARTY-NOTICES.txt). Use at your own risk. The author and Claude (Anthropic) are not liable for damage, data loss, misread text or wrongly assigned documents.
