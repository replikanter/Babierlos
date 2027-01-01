# Babierlos v1.14.1 – English summary (draft)

Document archive ("paperless office") for Windows – single user, local, open formats (PDF + JSON).
Author: Bernhard Lickert, developed with Claude (Anthropic) · © 2027 · Use at your own risk, no liability.  
The code was written by the AI Claude (Anthropic). Idea, requirements and practical tests: Bernhard Lickert. Its copyright status has not been conclusively clarified.

> **This English text is a draft** written by Claude; nobody with English as a mother tongue has read it. The German files (`README.md`, `Handbuch.html`) are the reference. A short guide is in `Handbuch.en.html`.

> **Please read first – what Babierlos is not:** A private archive for one person, **not a certified system**. The stored PDFs are searchable PDFs and by default **not PDF/A**; PDF/A-2b is available only on request and only with Ghostscript (own partial check, no PDF/A validator). The program does **not meet the GoBD requirements** (German rules for audit-proof archiving); for tax-relevant documents with statutory retention it does not replace the procedures intended for them. Destroy originals only after the digital version has been checked and backed up.

> **Test status and limits:** (1) Not GoBD-compliant; meant for private use, not for associations and not for bookkeeping subject to tax retention. (2) Tested only on the author's computer and in a fresh Windows sandbox; not tested on other computers or other Windows editions. (3) HEIC photos from real phones are untested. (4) The EXE is not signed; Windows may show SmartScreen or Smart App Control on first start (see `LIES-MICH-ZUERST.txt`, German). (5) A real network failure during the backup, an abort in the middle of copying and a USB stick with a different drive letter are untested. Please make a backup outside the program before using it with real documents.

## New in 1.14.1 – Revised examples
- “About Babierlos” now shows the license texts of the bundled packages. Otherwise the program is unchanged. Documents and settings stay unchanged.
- Examples in the manual, the rule help and the tests have been revised.
- The source code is prepared for publication on GitHub, with a start page and forms for bug reports.

## New in 1.14.0 – Faster with large collections
- **Importing and opening no longer wait for learning.** With several thousand documents, Babierlos often paused for seconds after saving because it was relearning types, topics and correspondents. It now learns in the background while you work.
- With large collections, suggestions for type, topic and correspondent appear shortly after you open the first document. Until relearning is finished, the previous state applies.
- With very large collections, `Inhaltsverzeichnis.html` is written less often. It is always up to date when you open the page from the program and when you exit.
- **Windows: “In system viewer” comes to the front.** Until now, the viewer only flashed in the taskbar if it was already open (for example Edge).

## New in 1.13.1 – Inbox and list corrected
- **Each document is in one place only:** in the inbox or under “All documents”. Saving moves it to “All documents”, “Undo” moves it back to the inbox. The search finds both.
- **Saving means done:** a document always leaves the inbox when you save it, even if you have not changed anything. If you set the tick “To check” yourself, it stays there.
- The list no longer shows a document twice when you change a date and then load more documents.
- Split e-mails: the attachments now appear only under the first part.
- Windows: “Open table of contents” now uses the browser that Babierlos runs in, as on Linux.
- A date of birth in the text no longer becomes the document date.

## New in 1.13.0 – Imported folders in the sidebar
- **New: section “Imported folders”** in the sidebar. One click shows the documents from that folder and its subfolders. The folder itself is neither read nor changed.
- **New: mark in the list.** A coloured stripe and the folder name show which documents come from an imported folder. Files dragged into the window stay unmarked because their folder is not known.
- This also applies to documents you imported from a folder earlier. For this, Babierlos rebuilds the search index once on the first start.
- The filter can be combined with the search and other filters and saved in a view.
- The status bar mentions Tesseract only if text recognition is missing. Point at the yellow warning to see the reason. Version and languages are still shown in the system check.
- Linux: the table of contents opens in another window of the browser that Babierlos uses. Until now it was added unnoticed as a tab in the default browser.

## New in 1.12.0 – Debian package, Linux view, narrow sidebar
- **New: Debian package (.deb) for Debian 13** (64-bit): download, double-click, “Install”. Start it from the application menu; an installation made by `install.sh` can be replaced on first start. See the manual, section on Linux.
- Under Linux the program no longer shows Windows installers, Windows downloads or Windows terms.
- Narrow sidebar: long headings such as “Correspondents” no longer cover the pencil; the horizontal scrollbar is gone.
- “Due dates” box: with a narrow list both buttons move to a new line together.
- Date fields have a calendar icon on the right: one click opens the calendar.
- File sizes follow the selected number format (English “1.4 MB”, German “1,4 MB”).
- “Free space” in the system check follows the number format you chose, and the kind of window is shown in proper words.
- Debian package: the start-up entry reads “Package installation”; the update folder text says that you install with the `.deb`.
- Hints name the menu item correctly: *Help → Quit Babierlos*.
- Inbox folder: if the files stay there (moving switched off), Babierlos no longer checks them again every few seconds.
- Settings → Import: the folder list “Earlier documents” is now called “Folders already imported”. It states clearly that an entry does not import anything and has a button that leads to the import.

## New in 1.11.3 – Bug fix
- Closing the window and opening it again right away (within about 8 seconds) showed “127.0.0.1 refused to connect”, and Babierlos had quit. The program now waits for the new window. The same applies to the manual and to clicking a notification.

## New in 1.11.2 – Bug fixes
- **Open** (icon in the notification area or second start) now brings only the program window to the front. Before, any browser window whose title started with “Babierlos” counted as the program window, so seemingly nothing happened.
- The **Original** menu is no longer cut off, not even if the window gets narrower while the menu is open.
- The search field has only one clear button.
- Manual: new instructions **Delete (remove) a single page**.

## New in 1.11.1 – Small fixes
- The search field now has only one clear button.
- The **Original** menu is no longer cut off on the right.
- Manual: new instructions **Delete (remove) a single page**; the tooltip of the “Edit pages” button now says “delete”.

## New in 1.11.0 – Hand over from phone (first experiment)
- **New, optional, off by default:** The **From phone** button in the header opens an encrypted connection on your home network for a few minutes. Point the phone camera at the QR code, open the page, photograph a document or choose a PDF, tap **Done** at the end. Several photos become **one** PDF; it goes into the `handy` subfolder of the inbox folder and is imported from there with the origin “Photo”.
- The phone does not operate Babierlos; it can only deliver photos (JPEG, PNG, HEIC), PDFs and email files (.eml) (at most 30 files, 25 MB per file, 150 MB per handover). Home network only, not from outside. The port is open only during the handover (5, 10, 15 or 30 minutes, adjustable, default 15; any activity starts the time again).
- **Warning page in the phone's browser:** The connection is encrypted, but the certificate comes from your own PC (new for each handover). That is why the browser warns; the manual (section “Hand over from phone”) explains step by step how to continue on Android (Chrome) and iPhone (Safari).
- Requirements: the inbox folder is monitored (*Settings → Import*); the Python package `cryptography` (new in `requirements.txt`, built into the EXE). Switch on under *Settings → Import → Phone handover (optional)* or via the button itself.
- **Test status:** Tested by the author with the Windows EXE and an Android phone (Chrome) on the home network, also with a VPN switched on: photo and PDF handed over and imported. Likewise on Debian 13 with KDE (update with `install.sh`). **Not** tested: iPhone, other Android devices, other Linux systems, email files (.eml) from a real phone. It is a first experiment.

## New in 1.10.0 – One “Original” button with a menu
- In an opened document, one **Original** button with a menu replaces the three buttons per original (open, in folder, save; six with two originals). With several originals the menu shows one group per original with its number and file name. Nothing else changes.

## New in 1.9.1 – Asking before a new document folder, Linux: switching and installer
- **Only if you switched on Linux from Babierlos-BL (1.8.1 and older):** the old menu entry "Babierlos-BL" and the folder `~/.local/share/Babierlos-BL` of the old version remain. The old menu entry still starts the old version (observed by the author).
- Back up before removing: in the old version, note the document folder, the program paths and the scanner under *Settings*, and export the settings (*Transfer settings*). You may also copy the document folder somewhere else for the time being. The uninstall does not touch it; the copy needs as much space as the folder itself.
- Remove: in the folder of the old version, run `./install.sh --deinstallieren` (if the folder is gone, unpack its ZIP again). This removes program, menu entry and autostart entry of the old version. Answer "No" to the question whether the old settings should be deleted too until the backup is complete.
- `install.sh`: if you cancel (Ctrl+C, closing the window), the installer writes an entry to its log (`installer.log`) and says how far it got. Before you agree to the steps this means nothing was installed. The log also records which optional programs you chose.
- Document folder: if you enter a path that does not exist (for example through a typo), the program now asks whether a new, empty document folder should be created there. Before, it was created silently. An existing folder and the unchanged suggestion in the welcome window are not asked about.

## New in 1.9.0 – Name "Babierlos", clearer notes in the manual
- The program is now called **Babierlos** (formerly Babierlos-BL): in windows, messages, file names and folders.
- **Only if you used an earlier version (Babierlos-BL, 1.8.1 and older):** because of the name change, the three following points on switching apply to you. If you set up Babierlos for the first time, skip them.
- Switching, folder: the folder for settings and search index is now called `Babierlos`. At the first start you choose your previous **document folder**; it is not changed. The search index is rebuilt.
- Switching, settings: to keep them, export them in the old version (*Settings → Transfer settings*) and import them in the new one. Set up the document folder, program paths and scanner again. Paths with "Babierlos-BL" in the name are taken over unchanged.
- Switching, autostart: check your autostart. An entry "Babierlos-BL" from the old version may remain and can be removed by hand.
- "Check documents" now says what was checked: "For m, the PDF matches its stored checksum."
- Manual: new boxes "Three places", "Which way fits my scanner?" (also for scanner programs that fix the target folder themselves) and "What is an e-invoice, and can Babierlos handle it?".
- New in this file: section "How the program is tested", one sentence on AI assistance in the source code. The third-party licences are updated in `THIRD-PARTY-NOTICES.txt`.

## New in 1.8.1 – License GPL-3.0-or-later
- Babierlos-BL is now licensed under the GPL (version 3 or later). The file `LICENSE` is in the program folder and in the EXE; the "About Babierlos-BL" dialog shows the license and links to the license text.
- The statement about the cost of a signature in `LIES-MICH-ZUERST.txt` and in the manual was wrong and is corrected: a signature can only be obtained from a recognised body after a check and under certain conditions. This EXE is still not signed; **Smart App Control** (Windows 11) can therefore block it – see `LIES-MICH-ZUERST.txt` and the manual, section "The program does not start?".
- Otherwise nothing changes in the behaviour of the program.

## New in 1.8.0 – PDF checksum and "Check documents"
- When a document is filed, the program stores a SHA-256 checksum of the PDF in its metadata file (`pdf_sha256`) and recalculates it when the program itself changes the PDF.
- New in the dialog "Check and repair document folder": **Check documents**. It compares PDFs and originals with the stored checksums, **changes nothing** and can be cancelled. "Differs" does not mean "wrong" (see the manual, section "Checking documents").
- Documents from earlier versions have no checksum yet and are only reported; the button "Add missing checksums and check" writes them (it records only today's state).
- **No certificate and no assurance under GoBD.** The document folder stays freely editable; the checksum notices changes, it does not prevent them.

## Quick start
1. Start the EXE `EXE\babierlos_v1_14_1.exe` (no Python needed), or use the Python version: install Python 3.11+ and double-click `start_babierlos.bat`.
2. Install Tesseract OCR (with the German language pack for German documents) for text recognition; LibreOffice only for Word/Excel/PowerPoint/OpenDocument files; Ghostscript only for PDF/A.
3. On first start choose the document folder (on a local, BitLocker-protected drive). The interface opens in its own browser window.
4. Import documents (button **Import**, drag and drop, or an inbox folder), search, sort, set up the backup copy (Settings).

## Languages (draft in 1.4.0)
Interface language: Settings → "Language of the interface" (System default, German, English; takes effect after a restart). The language of the document folder is chosen once when the folder is created and never changes; stored words are never translated on display. A folder from an older version counts as German. Dates and numbers: `15 Oct 2026` and `€1,234.56` in the English interface; what is stored is unchanged. Texts inside the folder (`LIES_MICH.txt`, `Inhaltsverzeichnis.html`, hints in `konfig\*.json`) follow the folder language.

## Linux (draft)
On Debian 13 (64-bit) install the `.deb` package (since 1.12.0): double-click the file and choose “Install”. Other systems use `install.sh` as before.

Checked by the author on one computer with Debian 13 and KDE Plasma (Wayland): installer (`bash install.sh`), start, tray icon, raising the window, scanning over the network (also IPv6), e-mail import (last with version 1.7.2). After unpacking run once `chmod +x install.sh start_babierlos.sh`. Other systems are not checked. The installer offers Chromium; with it the window uses its own profile (`browser-profil`), without it a Firefox window with tabs opens. Extra programs via the package manager (`tesseract-ocr tesseract-ocr-deu chromium libreoffice ghostscript xdg-utils`). See `Handbuch.en.html` and `LIES-MICH-LINUX.txt` (German).

## How the program is tested
- **Automatic tests:** Babierlos comes with automatic tests (`run_test.bat`). They run on Windows before every release. The number of tests and the result of each version are given in `CHANGELOG.md`.
- **Skipped tests:** Some tests only run if a prerequisite is present (Linux or macOS, Node.js, Chromium, Outlook sample files). If it is missing, the run reports "skipped". That is not an error, but that part has then not been tested.
- **Source code check:** The source code is checked with the tool CodePruefer-BL. Findings that Claude has reviewed and judged harmless are listed with a reason in `codepruefer_geprueft.json`. New findings still appear.
- **Checked by hand:** On the author's computer under Windows and under Debian 13 with KDE Plasma (Wayland). Confirmed for Linux: setup, scanning via eSCL, full-text search, tray icon. Not confirmed: watched folder under Linux.
- **Not tested:** Other people's computers, other Windows editions, and how the EXE behaves with Smart App Control on other devices.

## Licences and liability
Licence: Babierlos is licensed under the GNU General Public License, version 3 or (at your option) any later version (GPL-3.0-or-later). The licence text is in the file `LICENSE`. You may use, modify and redistribute the program; if you distribute a modified version, you must offer it under the GPL as well and provide the source code. There is no warranty. Third-party licences: `THIRD-PARTY-NOTICES.txt`. Use of this program is entirely at your own risk. The author and Claude (Anthropic) accept no liability for damage, data loss, wrongly recognised text, wrongly assigned documents or other consequences.
