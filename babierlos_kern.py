# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""
babierlos_kern – Kern von Babierlos (Dokumentenarchiv / papierloses Büro)

Der Kern kennt keine Oberfläche und keinen Webserver. Er verwaltet:

* das Archiv (offene Formate: durchsuchbare PDF + JSON-Metadaten + Original),
* den Suchindex (SQLite/FTS5, reiner Zwischenspeicher – jederzeit aus dem
  Archiv neu aufbaubar),
* den Import (PDF, Bilder, E-Mail-Dateien .eml und Outlook-.msg) mit Texterkennung (Tesseract)
  und Übernahme eingebetteter Tags (PDF-Schlüsselwörter, XMP, EXIF/IPTC, Mail-Kopfzeilen),
* Regeln zur automatischen Zuordnung, Papierkorb, Massenänderungen.

Archivformat (Format-Version 1):

    <Archiv>/
        LIES_MICH.txt
        Inhaltsverzeichnis.html   (ab 0.15.0: Liste aller Dokumente für jeden Browser, vom Programm aktuell gehalten)
        konfig/einstellungen.json, konfig/regeln.json, konfig/themen.json,
        konfig/felder.json (eigene Felder), konfig/ansichten.json (gespeicherte Ansichten)
        konfig/korrespondenten.json (Namen und Kennzeichen von Korrespondenten, ab 0.2.43)
        konfig/archiv_id.json (Kennung des Archivs für die Sicherung, ab 0.2.27)
        dokumente/<Jahr>/<Datum>_<Korrespondent>_<Typ>_<ID>.pdf
        dokumente/<Jahr>/<Datum>_<Korrespondent>_<Typ>_<ID>.json
        originale/<Jahr>/<ID>.original.<Endung>
        versionen/<ID>/<Versions-ID>.json (+ .pdf)   frühere Stände eines Dokuments (ab 0.14.0, siehe Archive.versionen_liste)

Die JSON-Datei neben der PDF ist die "Wahrheit"; der Index wird daraus gebaut.

Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
Copyright 2026 – Nutzung auf eigene Gefahr, keine Haftung
"""

import copy
import csv
import datetime
import decimal
import collections
import contextlib
import email
import functools
import hashlib
import io
import json
import math
import mmap
import ntpath
import os
import random
import re
import secrets
import shutil
import sqlite3
import ssl
import struct
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import types
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Callable, Mapping
from email import policy
from html import escape as _html_escape
from pathlib import Path
from typing import Any
from urllib.parse import quote as _url_quote

import babierlos_sprache as SP        # 1.4.0 Entwurf: Meldungen aus Sprachdateien
import babierlos_msg as MSG                # 0.11.0: Outlook-.msg lesen
import babierlos_erechnung as ER        # 0.8.0: Betrag/Fälligkeit aus dem XML-Anhang von E-Rechnungen

VERSION = "1.14.1"
VERSION_LABEL = ""                 # 1.14.1: Beispiele in Handbuch und Tests überarbeitet, Vorbereitung für GitHub; 1.14.0: Lernen im Hintergrund, Import und Öffnen warten bei großen Beständen nicht mehr; „Im System-Viewer“ kommt unter Windows nach vorn. 1.13.1: „Speichern“ nimmt immer aus dem Posteingang; keine doppelten Zeilen in der Liste. 1.13.0: „Importierte Ordner“ in der Seitenleiste; Tesseract in der Statusleiste nur noch als Warnung. 1.12.0: Debian-Paket (.deb); Linux-Ansicht ohne Windows-Wege. 1.11.3: Fenster gleich nach dem Schließen neu öffnen beendet das Programm nicht mehr. 1.11.2: „Öffnen“ findet nur noch das eigene Fenster, Menü „Original“ folgt der Fensterbreite. 1.11.1: ein Löschkreuz im Suchfeld, Menü „Original“ nicht mehr abgeschnitten, Anleitung „Seite löschen“. 1.11.0: Vom Handy übergeben (optional, Heimnetz, verschlüsselt, Fotos zu einem PDF; neues Paket cryptography). 1.10.0: Knopf „Original“ mit Menü. 1.4.0: Linux (Debian/KDE) – Installer, Symbol im Infobereich, eigenes Browserprofil; Oberflächensprache Deutsch/Englisch, Sprache des Dokumentenordners, Datum/Zahlen; Scanner über IPv6, verständliche Verbindungsfehler; pypdf ab 7.3.1. 1.3.0: Suchbereich (Alles/Titel/Korrespondent/Tags/Notiz), Zähler „12 von 357“, zweizeilige Kopfleiste, Systemprüfung: dunkle Knöpfe nur bei Handlungsbedarf (enthält 1.2.0 und 1.2.1). 1.2.0: E-Mails (.eml) als Dokumentgruppe (Mail mit Bild-Anhängen als Seiten, übrige Anhänge eigene Dokumente), HTML-Mails ohne Leerseiten, Originalnamen-Paket (Links im Inhaltsverzeichnis, Abschnitt „Originale“, Starthilfe, Menüeinträge), Fenster „Systemprüfung – Versionen und Downloads“. 1.1.0: Fassungen von LibreOffice/Tesseract in den Einstellungen, gelbe Box bei veraltetem LibreOffice, Knopf „Versionen prüfen / aktualisieren“, Hinweis im Import-Fenster; Mindeststände wie 1.0.2. 1.0.2: Mindeststände pypdf 6.21.4 und LibreOffice 26.8.3, keine neue Funktion. 1.0.1: LibreOffice-Mindeststand 26.2.7 / 26.8.2, Handbuch-Hinweis zum Ende von 26.2, keine neue Funktion. 1.0.0: Fassung 1.0.0 – Texte „Teststand und Grenzen“, Musterordner archiv_1.0, Lizenzliste ergänzt, keine neue Funktion. 0.15.2: nur Testcode. 0.15.1: Knopf „Inhaltsverzeichnis öffnen“, richtig gebeugte Meldung zu nicht übernommenen Scans. 0.15.0: Inhaltsverzeichnis.html im Dokumentenordner, dauerhafter Hinweis auf nicht übernommene Scans (auch Systemprüfung), deutlicherer Umzugs-Hinweis, umbenannten Dokumentenordner erkennen, Index-Balken ohne Löschmarken; 0.14.9: Dokumentenordner fehlt – Sicherung legt nichts an, Hinweis „wird eingelesen“ beim neuen Index, Handbuch Löschmarken/Umziehen; 0.14.8: Scan-Fenster (Hintergrund, Reste aufbewahren), Dokumentenordner fehlt beim Start, Zurückspielen fremder Kopie, „1. Woher?“, Handbuch Umziehen/Wo liegt was; 0.14.7: Anrede „Sie“ durchgehend, Autostart nicht von Hand auf Temp-Ordner, ISC004; 0.14.6: Prüfbericht zu 0.14.5 abgearbeitet (keine Verhaltensänderung); 0.14.5: Review C2 (Formatzusage) und C3 (Update-Weg) – Datentypen absichern, unlesbare Konfiguration sichern, Rückfrage bei älterer Version, Sicherungsformat prüfen, LIES_MICH erneuern, geordnetes Beenden, neuere Fassung bleibt, Autostart nicht auf Temp-Ordner; 0.14.4: Prüfbericht zu 0.14.3 abgearbeitet (keine Verhaltensänderung); 0.14.3: Review C4 (Angriffsfläche) – markierte Kopie beim Öffnen im Standardprogramm, Systembefehle mit vollem Pfad, Einmal-Code der Startadresse, LibreOffice/Tesseract-Fassung prüfen, Ghostscript-Installer strenger; Auftragszeile, Feld Dokumentenordner; 0.14.2: Prüfbericht zu 0.14.1 abgearbeitet (nur Testcode); 0.14.1: Review C1 (Datenverlust) – Ordnerprüfung Eingang, Scan-Seiten bei Fehlschlag aufbewahren, Stände vor Texterkennung/PDF/A, Seiten bearbeiten ohne Teilzustand, doppelte Metadaten; 0.14.0: frühere Stände je Dokument (Versionierung), csv/tsv im Import-Fenster; 0.13.6: bei E-Rechnungen nur der Vorschlag aus den Rechnungsdaten; 0.13.5: Vorschläge für Betrag/Fälligkeit bei E-Rechnungen aus den Rechnungsdaten; 0.13.4: Abhakliste berichtigt (ein Eintrag aus 0.13.3 griff nicht); 0.13.3: Prüfbericht zu 0.13.2 abgearbeitet (nur Testcode); 0.13.2: Seitenleiste merkt zugeklappte Abschnitte, Filter-Dialog mit Jahr/Korrespondent/Typ/Tag; 0.13.1: Prüfbericht zu 0.13.0 abgearbeitet (nur Schreibweisen und Abhakliste); 0.13.0: reine E-Rechnung (XRechnung/ZUGFeRD-XML) importieren – XML als Original, lesbare PDF mit Positionen; 0.12.4: Spaltenkopf „+ MwSt.Betrag … Endbetrag“ wertet den Endbetrag nicht ab; 0.12.3: „Gesamt-Brutto“ (Bindestrich) wird als Endbetrag erkannt; 0.12.2: Duplikat-Meldung nennt Datei und vorhandenes Dokument; 0.12.1: Datum mit Bindestrichen (15-10-2025) und Endsumme aus der Summe der Positionen erkannt; 0.12.0: Regeln mit Herkunft, Marke für Regel-Tags, Anzeige der gegriffenen Regeln; 0.11.3: als Datei eingebettete Nachricht in .eml/.msg wird gemeldet statt still übergangen; 0.11.2: Beta-Hinweis in README und Handbuch nennt die Praxistests des Autors (Sicherung auf USB-Platte, USB-Stick, NAS), nur Text; 0.11.1: Prüfbericht zu 0.11.0 abgearbeitet (msg-Leser: Aufräumen, Typangaben, Fehlerkette), Outlook-Prüfung durch den Autor vermerkt; 0.11.0: Outlook-.msg-Dateien lassen sich importieren (eigener Leser, ohne Zusatzpaket); 0.10.32: Sicherungsfenster: Prüfen/Zurückspielen speichern das Ziel nicht still, Status nach Zielwechsel in Klartext; 0.10.31: Handbuch und Kommentar zu CVE-2026-101258 berichtigt (nur Text); 0.10.30: download_exe darf auch ein ZIP mit der EXE sein (Dialog mit Entpack-Schritt); 0.10.29: Prüfbericht zu 0.10.28 (Testcode, ein Kommentar); 0.10.28: Hinweis „Wichtiges Update“ umbricht in schmalen Fenstern; 0.10.27: Ordner öffnen im neuen Explorer-Fenster; 0.10.26: Ordner-Knöpfe im Update-Dialog melden, was sie öffnen; 0.10.25: Prüfbericht zu 0.10.24 (nur Test); 0.10.24: Prüfbericht zu 0.10.23 (nur Test); 0.10.23: Update-Dialog führt Schritt für Schritt; 0.10.22: Update-Anleitung im Dialog genauer; 0.10.21: wichtiges Update im Programm melden, Download-Knöpfe, keine pip-Hinweise; 0.10.20: Prüfbericht zu 0.10.19 abgearbeitet; 0.10.19: Update-Dienst unter Python 3.11/3.12 (Attribut _stop); 0.10.18: Themen-Chips alphabetisch; 0.10.17: Ordner per Klick auswählen, Muster-Themen, Tooltip Korrespondent; 0.10.16: Beta-Hinweis an den tatsächlichen Teststand angepasst (nur Texte); 0.10.15: Leerseiten-Schwelle auf 0,085 % gesenkt und einstellbar; 0.10.14: Tinten-Anteil je Seite in der Scan-Vorschau sichtbar; 0.10.13: genauerer Hinweis zu A5/A6 (am Epson nur Glasplatte); 0.10.12: Bildanpassung in der Scan-Vorschau auch je Seite; 0.10.11: Helligkeit/Kontrast/Gamma in der Scan-Vorschau statt vor dem Scan, Schwarzweiß erst beim Import; 0.10.10: Helligkeit/Kontrast mit negativem Bereich (Epson -100..100) werden erkannt; 0.10.9: Schwarzweiß-Scan als Graustufen mit lokaler Umwandlung (Epson lehnte BlackAndWhite1 ab); 0.10.8: nur Prüfbericht-Kleinigkeiten; 0.10.7: Symbol im sichtbaren Bereich des Infobereichs (Windows 11, Schalter); 0.10.6: Scanner suchen (mDNS); 0.10.5: Warnung beim Ausschalten des Scan-Moduls, Scanner-Eintrag löschen; 0.10.4: nur Prüfbericht-Kleinigkeiten; 0.10.3: Dokument-Link in Listen öffnet neuen Tab, Fenster bleibt; 0.10.2: Korrektur einer falschen Angabe aus 0.10.1, Sammelmeldung kennt E-Mail im Posteingang; 0.10.1: Eingangsordner heißt nicht mehr „Scanner“ (nur Beschriftung); 0.10.0: Scannen vom Netzwerkscanner (eSCL, optional, standardmäßig aus); 0.9.9: Sperre bei zu altem Ghostscript im Kern, Mindestfassung 10.08.0, Aktualisieren-Knopf; 0.9.8: Ghostscript-Download robuster, Setup-Fenster-Hinweis; 0.9.7: Standard-Adresse der Versionsdatei jetzt https; 0.9.6: Zertifikate für https-Downloads (certifi); 0.9.5: Fehler der Oberfläche im Protokoll; 0.9.4: eigene Lizenzangabe entfernt (Fremdlizenzen bleiben); 0.9.3: Härtungen aus dem Prüfbericht; 0.9.2: nur Testkorrekturen (Windows-Lauf); 0.9.1: Fehlerkorrektur Hilfe-Menü, Lizenz, Mindestversionen – ohne Beinamen, bis unter Windows geprüft; 0.9.0: PDF/A mit Ghostscript (optional); 0.8.1: E-Rechnung lesen (0.8.0) – ohne Beinamen, bis unter Windows geprüft; 0.7.0: neue Funktionen (Meldungen am Symbol) – ohne Beinamen, bis unter Windows geprüft; 0.6.x hieß „stabil“
APP_NAME = "Babierlos"
FORMAT_VERSION = 1
# 0.14.0 Versionen: welche Angaben eines Dokuments eine Version festhält (Papierkorb und Änderungszeit gehören nicht dazu)
# und welche zusätzlich, wenn sich die PDF geändert hat (Seitenbearbeitung).
VERSION_ANGABEN = ("titel", "datum", "datum_quelle", "korrespondent", "typ", "typ_auto", "korr_auto", "tags", "tags_auto",
                   "notiz", "pruefen", "faellig_erledigt", "felder", "felder_auto", "regeln_treffer")
VERSION_SEITENANGABEN = ("seiten", "ocr", "ocr_sprache", "text", "seitenfolge", "seitendrehung", "seiten_natur", "pdfa")
SCHEMA_VERSION = 6          # 6 (1.13.0): Tabelle doc_ordner (Importierte Ordner in der Seitenleiste); 2 (0.2.18): Tabelle doc_felder + Spalte docs.felder; 3 (0.2.20): Spalte docs.pruefen (Posteingang); 4 (0.2.30): Spalte docs.faellig_erledigt; 5 (1.2.0): Spalten docs.mail_rolle, docs.mail_gruppe (E-Mail-Gruppe in der Liste)
INDEX_TIMEOUT_S = 15        # so lange wartet das Programm auf eine gesperrte Index-Datei (dann klare Meldung)
INDEX_LANGSAM_S = 60        # Neuaufbau länger als das gilt als „ungewöhnlich lang“ (Hinweis in der Oberfläche)
INDEX_STILLSTAND_S = 20     # kein Fortschritt für so lange gilt ebenfalls als „ungewöhnlich lang“
MSG_INDEX_GESPERRT = "Index-Datei gesperrt, bitte andere Instanz beenden."
COPYRIGHT_YEAR = 2027
AUTHOR = "Bernhard Lickert, entwickelt mit Claude (Anthropic)"
LICENSE_NAME = "GPL-3.0-or-later"       # 1.8.1 (Entscheidung des Nutzers 18.12.2026); Text in der Datei LICENSE
LICENSE_URL = "https://www.gnu.org/licenses/gpl-3.0.html"
PROJEKT_WEBSITE = "https://replikant.net"
DISCLAIMER = (
    "Die Nutzung dieses Programms erfolgt ausschließlich auf eigene Gefahr. "
    "Der Autor und Claude (Anthropic) übernehmen keinerlei Haftung für Schäden, "
    "Datenverluste, fehlerhaft erkannte Texte, falsch zugeordnete Dokumente oder "
    "sonstige Folgen der Nutzung – gleich welcher Art. Das Programm ersetzt weder "
    "eine Datensicherung noch eine rechtssichere (revisionssichere) Archivierung; "
    "gesetzliche Aufbewahrungsfristen und Sicherungen liegen in der eigenen "
    "Verantwortung des Nutzers. Originaldokumente sollten erst vernichtet werden, "
    "wenn die digitale Fassung geprüft und gesichert ist."
)
SELBSTBESCHREIBUNG = (
    "Babierlos ist ein privates Dokumentenarchiv für den Einzelplatz, kein zertifiziertes System. "
    "Die erzeugten PDF-Dateien sind durchsuchbare PDF (Bild plus unsichtbarer Text) und standardmäßig kein PDF/A; "
    "PDF/A-2b gibt es nur auf Wunsch und nur mit Ghostscript (eigene Teilprüfung, kein PDF/A-Validator). "
    "Das Programm erfüllt nicht die Anforderungen der GoBD an eine revisionssichere Archivierung "
    "(unveränderbar, nachvollziehbar, nachprüfbar). Für steuerrelevante Unterlagen, die "
    "aufbewahrt werden müssen, ist es kein Ersatz für die dafür vorgesehenen Verfahren; "
    "bei Unsicherheit fragen Sie Ihre Steuerberatung. "
    "Es ist für die private Nutzung gedacht, nicht für Vereine und nicht für steuerlich aufbewahrungspflichtige Buchhaltung. "
    "Den Teststand und weitere Grenzen nennen README und Handbuch unter „Teststand und Grenzen“."
)

SUPPORTED_IMAGE_EXT = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".webp",
                       ".gif", ".heic", ".heif"}
# Office-Dateien (0.2.21): werden per LibreOffice in PDF umgewandelt; ohne LibreOffice klare Fehlermeldung.
# Bewusst ohne Makro-Formate (.docm, .xlsm …) – dort würde LibreOffice Makros laden dürfen.
OFFICE_EXT = {".doc", ".docx", ".odt", ".rtf", ".xls", ".xlsx", ".ods", ".ppt", ".pptx", ".odp"}
# Textdateien (0.2.35): werden zu einer durchsuchbaren PDF (Schreibmaschinenschrift) gesetzt, das Original bleibt unverändert im Archiv.
TEXT_EXT = {".csv", ".tsv", ".txt"}
TEXT_PDF_MAX_ZEICHEN = 400_000      # darüber wird die PDF-Darstellung gekürzt (das Original bleibt vollständig)
# Reine E-Rechnung als XML (0.13.0): XML bleibt das Original, dazu eine lesbare PDF (babierlos_erechnung.darstellung).
# Beim Ordnerimport zählen nur .xml-Dateien, die am Anfang wie eine E-Rechnung aussehen (is_importable).
XML_EXT = {".xml"}
SUPPORTED_EXT = (SUPPORTED_IMAGE_EXT | {".pdf", ".eml", ".msg"} | OFFICE_EXT | (TEXT_EXT - {".txt"})     # .txt nur als E-Mail-Anhang (sonst würden Ordnerimporte mit Hinweisdateien überflutet)
                 | XML_EXT)
_ANHANG_IGNORIEREN = {".p7s", ".p7m", ".asc", ".sig"}      # Signaturdateien: kein Inhalt, keine Fehlermeldung
_ANHANG_IGNORIEREN_CT = {"application/pkcs7-signature", "application/x-pkcs7-signature", "application/pgp-signature"}
# Anhänge ohne (brauchbare) Dateiendung: Endung aus dem Inhaltstyp bzw. den ersten Bytes (0.2.35)
_MIME_ENDUNG = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/jpg": ".jpg", "image/png": ".png", "image/tiff": ".tif",
                "image/bmp": ".bmp", "image/webp": ".webp", "image/gif": ".gif", "image/heic": ".heic", "image/heif": ".heif",
                "text/csv": ".csv", "text/tab-separated-values": ".tsv",
                "application/xml": ".xml", "text/xml": ".xml"}       # 0.13.0: XRechnung als Mailanhang ohne Dateinamen
OFFICE_TIMEOUT_S = 180          # längste Wartezeit für die Umwandlung einer Datei
QUELLEN = ("Datei", "Scanner", "Foto", "E-Mail", "Ordner")
# Herkünfte, deren neu importierte Dokumente im Posteingang landen (Standard: alles außer dem Import ganzer Ordner)
POSTEINGANG_STANDARD = ("Datei", "Scanner", "Foto", "E-Mail")
REGELN_TREFFER_MAX = 10              # 0.12.0: so viele Regelnamen höchstens je Dokument („Regeln beim Import“)
REGELN_TREFFER_NAME_MAX = 60


def posteingang_liste(v):
    """Herkünfte (Reihenfolge wie QUELLEN, ohne Doppelte) aus Text/Liste; Unbekanntes -> ValueError."""
    if isinstance(v, str):
        v = [x.strip() for x in v.split(",")]
    if not isinstance(v, (list, tuple, set)):
        raise ValueError(SP.t('pk.000'))
    wanted = {str(x).strip() for x in v if str(x).strip()}
    unbekannt = wanted - set(QUELLEN)
    if unbekannt:
        raise ValueError(SP.t('kn.posteingang_unbekannt', liste="”, “".join(sorted(unbekannt))))
    return [q for q in QUELLEN if q in wanted]

UPDATE_URL_STANDARD = "https://replikant.net/babierlos_bl_version.json"   # 0.5.0: Versionsdatei auf der Website; 0.9.7: https
UPDATE_URL_ALT_HTTP = "http://replikant.net/babierlos_bl_version.json"    # bis 0.9.6 gespeicherter Standard; wird beim Laden/Import zu https
SICHERUNG_WANN = ("immer", "stuendlich", "start", "ende")      # Reihenfolge in der Oberfläche
SICHERUNG_WANN_STANDARD = "ende"


def sicherung_wann_liste(v):
    """Zeitpunkte der automatischen Sicherung (Reihenfolge wie SICHERUNG_WANN, ohne Doppelte); Unbekanntes -> ValueError."""
    if isinstance(v, str):
        v = [x.strip() for x in re.split(r"[,;]", v)]
    if not isinstance(v, (list, tuple, set)):
        raise ValueError(SP.t('pk.001'))
    wanted = {str(x).strip().lower() for x in v if str(x).strip()}
    unbekannt = wanted - set(SICHERUNG_WANN)
    if unbekannt:
        raise ValueError("Sicherung: unbekannter Zeitpunkt „" + "“, „".join(sorted(unbekannt)) + "“")
    return [w for w in SICHERUNG_WANN if w in wanted]


MIN_TEXT_CHARS_PER_PAGE = 20      # darunter gilt eine PDF-Seite als "Scan ohne Text"
MAX_TEXT_CHARS = 2_000_000
MAX_IMAGE_LONG_SIDE = 3508        # A4 bei 300 dpi


# ────────────────────────────────────────────────────────────────────────────
#  Fehler
# ────────────────────────────────────────────────────────────────────────────

class ArchiveError(Exception):
    """Fehler mit verständlicher deutscher Meldung (wird dem Nutzer gezeigt)."""



class ImportProblem(Exception):
    """Eine einzelne Datei kann nicht importiert werden (Meldung für den Nutzer)."""


class Uebersprungen(ImportProblem):
    """0.13.0: Datei bewusst nicht importiert (z. B. XML, die keine E-Rechnung ist) – Status „übersprungen“, kein Fehler."""


class Cancelled(Exception):
    """Vorgang wurde vom Nutzer abgebrochen."""


class NotFound(ArchiveError):
    pass


# 0.14.5 (Review C2, F2): Konfigurationsdateien im Dokumentenordner und der Name ihrer Liste. 0.14.6: Modulkonstante statt
# veränderlichem Klassenattribut (Prüfbericht zu 0.14.5, ruff RUF012).
KONFIG_LISTEN = {"themen.json": "themen", "felder.json": "felder", "ansichten.json": "ansichten",
                 "korrespondenten.json": "korrespondenten"}


class OrdnerVonNeuererVersion(ArchiveError):
    """0.14.5 (Review C2, F3): Der Dokumentenordner wurde zuletzt mit einer neueren Programmversion geöffnet. Öffnen nur
    nach Rückfrage (Archive(..., aelter_bestaetigt=True)); `version` = die dort vermerkte Version."""

    def __init__(self, text, version):
        super().__init__(text)
        self.version = version


class OrdnerNeuAnlegen(ArchiveError):
    """1.9.1: Der eingetragene Dokumentenordner gibt es nicht; ein Tippfehler würde still einen neuen, leeren Ordner anlegen.
    Anlegen nur nach Rückfrage (`neu_bestaetigt` bzw. `archiv_neu_ok`); `pfad` = der eingetragene Pfad."""

    def __init__(self, text, pfad):
        super().__init__(text)
        self.pfad = pfad


class IndexGesperrt(ArchiveError):
    """Die Index-Datei ist von einem anderen Prozess gesperrt (meist läuft noch eine alte Instanz)."""


class IndexAbgebrochen(ArchiveError):
    """Der Index-Abgleich wurde abgebrochen (z. B. wegen „Index neu anlegen“)."""


# ────────────────────────────────────────────────────────────────────────────
#  Download-Links für benötigte Zusatzprogramme (Stand 30.09.2026)
# ────────────────────────────────────────────────────────────────────────────

LINK_PYTHON = "https://www.python.org/downloads/windows/"
LINK_TESSERACT_SEITE = "https://github.com/UB-Mannheim/tesseract/wiki"
LINK_TESSERACT_EXE = ("https://github.com/tesseract-ocr/tesseract/releases/download/5.5.3/"
                      "tesseract-ocr-w64-setup-5.5.3.20260724.exe")
LINK_DEU_DATEI = "https://github.com/tesseract-ocr/tessdata_fast/raw/main/deu.traineddata"
LINK_DEU_SEITE = "https://github.com/tesseract-ocr/tessdata_fast"
LINK_PYPI = "https://pypi.org/project/{}/"
LINK_LIBREOFFICE_SEITE = "https://de.libreoffice.org/download/download-libreoffice/"
# ────────────────────────────────────────────────────────────────────────────
#  Kleine Helfer
# ────────────────────────────────────────────────────────────────────────────

NEU_TAGE = 7                    # „Neu“ in der Seitenleiste: Dokumente, die in den letzten Tagen importiert wurden


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def data_dir():
    """Geräte-lokaler Ordner für Einstellungen, Index, Protokoll, Temp."""
    env = os.environ.get("BABIERLOS_DATA_DIR")
    if env:
        p = Path(env)
    elif os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        p = Path(base) / "Babierlos"
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
        p = Path(base) / "Babierlos"
    p.mkdir(parents=True, exist_ok=True)
    return p


def app_dir():
    """Ordner des Programms (bei PyInstaller: Ordner der EXE)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def resource_dir():
    """Ordner mit den mitgelieferten Dateien (bei PyInstaller: _MEIPASS)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


_log_lock = threading.Lock()


def log(msg, exc=False):
    """Einfaches Protokoll (max. ~1 MB, dann wird rotiert)."""
    try:
        p = data_dir() / "babierlos.log"
        with _log_lock:
            if p.exists() and p.stat().st_size > 1_000_000:
                old = p.with_suffix(".log.1")
                try:
                    if old.exists():
                        old.unlink()
                    p.replace(old)
                except OSError:
                    pass
            with open(p, "a", encoding="utf-8") as f:
                f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n")
                if exc:
                    f.write(traceback.format_exc() + "\n")
    except Exception:
        pass


# ── Fehler der Oberfläche (0.9.5) ───────────────────────────────────────────
# Unbehandelte JavaScript-Fehler der Browser-Oberfläche kommen über /api/oberflaeche/fehler hierher und stehen mit der
# Kennzeichnung „[Oberfläche]“ in babierlos.log. Meldungen können Pfade, Adressen mit Sitzungs-Schlüssel und Textstücke aus
# Dokumenten enthalten; all das wird vor dem Schreiben entfernt. Menge und Größe sind begrenzt.
OBERFLAECHE_MAX_ANFRAGE = 16 * 1024              # Größe der Anfrage des Browsers (Bytes)
OBERFLAECHE_MAX_JE_MINUTE = 30                   # alle Meldungen zusammen
OBERFLAECHE_GLEICHE_SEKUNDEN = 60                # dieselbe Meldung höchstens einmal je Minute
OBERFLAECHE_MAX_MELDUNG = 300
OBERFLAECHE_MAX_STAPEL = 600
_of_lock = threading.Lock()
_of_zeiten = {}                                  # Schlüssel der Meldung → Zeit der letzten Aufnahme
_of_gesamt = []                                  # Zeiten der aufgenommenen Meldungen (gleitende Minute)

_RE_OF_URL = re.compile(r"(?:https?|file)://[^\s/'\")\]]*(/[^\s?#'\")\]:]*)?(?:[?#][^\s'\")\]]*?(?=:\d+:\d+|[\s'\")\]]|$))?")
_RE_OF_DATEI = re.compile(r"file://[^\s'\")\]]*")
# Pfade dürfen Leerzeichen enthalten (z. B. „Proton Drive“): bis zum Zeilenende bzw. zum nächsten Trennzeichen entfernen –
# lieber etwas zu viel als ein Ordner- oder Dateiname im Protokoll
_RE_OF_WIN = re.compile(r"(?:[A-Za-z]:[\\/]|\\\\)[^:*?\"<>|\r\n]*")
_RE_OF_POSIX = re.compile(r"/(?:Users|home|mnt|media|Volumes)/[^:*?\"<>|\r\n]*")
_RE_OF_STEUER = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
# Meldungen des Browsers, die Textstücke der Daten enthalten: JSON.parse („Unexpected token 'M', "Mustermann …" is not valid
# JSON“) und ungültige reguläre Ausdrücke (das Suchmuster des Nutzers steht in der Meldung)
_RE_OF_JSON_TEXT = re.compile(r'"[^"]*"(?:\.\.\.)?(\s+is not valid JSON)', re.I)
_RE_OF_MUSTER = re.compile(r"(Invalid regular expression:\s*)/.*?/([a-z]*:\s)", re.I | re.S)


def oberflaeche_text_bereinigen(text, max_laenge):
    """Text aus der Oberfläche für eine Protokollzeile: Adressen nur mit Dateiname der Programmdatei (ohne Anfrageteil mit
    Schlüssel), Datei- und Ordnerpfade durch <Pfad> ersetzt, Textstücke aus JSON-/Muster-Fehlern entfernt,
    Zeilenumbrüche zu „ | “, Steuerzeichen entfernt, gekürzt."""
    t = str(text if isinstance(text, (str, int, float)) else "")

    def url(m):
        pfad = m.group(1) or ""
        name = pfad.rsplit("/", 1)[-1]
        return name if re.fullmatch(r"[A-Za-z0-9_.-]{1,40}\.(?:js|css|html)", name) else "<Adresse>"

    t = _RE_OF_DATEI.sub("<Pfad>", t)
    t = _RE_OF_URL.sub(url, t)
    t = _RE_OF_WIN.sub("<Pfad>", t)
    t = _RE_OF_POSIX.sub("<Pfad>", t)
    t = _RE_OF_JSON_TEXT.sub(r'"<Text>"\1', t)
    t = _RE_OF_MUSTER.sub(r"\1/<Muster>/\2", t)
    t = re.sub(r"\s*\r?\n\s*", " | ", t)
    t = _RE_OF_STEUER.sub("", t)
    t = re.sub(r"[ \t]{2,}", " ", t).strip()
    return t[:max_laenge]


def _of_zahl(wert):
    return str(wert) if isinstance(wert, int) and not isinstance(wert, bool) and 0 <= wert < 10_000_000 else ""


def oberflaeche_fehler_zuruecksetzen():
    with _of_lock:
        _of_zeiten.clear()
        _of_gesamt.clear()


def oberflaeche_fehler_loggen(daten, jetzt=None):
    """Eine vom Browser gemeldete Fehlermeldung ins Protokoll („[Oberfläche] …“). Rückgabe: True = geschrieben,
    False = verworfen (ungültig, dieselbe Meldung schon in der letzten Minute, oder zu viele Meldungen)."""
    if not isinstance(daten, dict):
        return False
    meldung = oberflaeche_text_bereinigen(daten.get("meldung"), OBERFLAECHE_MAX_MELDUNG)
    if not meldung:
        return False
    art = daten.get("art") if daten.get("art") in ("error", "unhandledrejection") else "error"
    quelle = oberflaeche_text_bereinigen(daten.get("quelle"), 60)
    if not re.fullmatch(r"[A-Za-z0-9_.-]*", quelle):
        quelle = ""
    ort = quelle
    zeile, spalte = _of_zahl(daten.get("zeile")), _of_zahl(daten.get("spalte"))
    if ort and zeile:
        ort += f":{zeile}" + (f":{spalte}" if spalte else "")
    stapel = oberflaeche_text_bereinigen(daten.get("stapel"), OBERFLAECHE_MAX_STAPEL)
    jetzt = time.time() if jetzt is None else jetzt
    schluessel = (art, meldung, ort)
    with _of_lock:
        vor = _of_zeiten.get(schluessel)
        if vor is not None and jetzt - vor < OBERFLAECHE_GLEICHE_SEKUNDEN:
            return False
        _of_gesamt[:] = [z for z in _of_gesamt if jetzt - z < 60]
        if len(_of_gesamt) >= OBERFLAECHE_MAX_JE_MINUTE:
            return False
        if len(_of_zeiten) > 500:
            _of_zeiten.clear()
        _of_zeiten[schluessel] = jetzt
        _of_gesamt.append(jetzt)
    text = f"[Oberfläche] {art}: {meldung}"
    if ort:
        text += f" @ {ort}"
    if stapel:
        text += f" | {stapel}"
    log(text)
    return True


def _retry(fn, tries=6, delay=0.15):
    """Windows: Virenscanner/Sync halten Dateien kurz fest -> kurz wiederholen."""
    for i in range(tries):
        try:
            return fn()
        except PermissionError:
            if i == tries - 1:
                raise
            time.sleep(delay * (i + 1))


def write_json_atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp" + secrets.token_hex(3))
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        _retry(lambda: os.replace(tmp, path))
    except Exception:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def nur_schreibweise_anders(a, b):
    """True, wenn zwei Pfade sich nur in der Groß-/Kleinschreibung unterscheiden (0.2.42). Unter Windows sind das
    DIESELBE Datei – „Amazon.json“ schreiben und danach „amazon.json“ löschen löscht die gerade geschriebene Datei."""
    a, b = os.path.abspath(str(a)), os.path.abspath(str(b))
    return a != b and os.path.normcase(a).casefold() == os.path.normcase(b).casefold()


def dieselbe_datei(a, b):
    """True, wenn a und b auf dieselbe Datei zeigen – auch bei anderer Schreibweise (Windows) oder über Verknüpfungen."""
    a, b = str(a), str(b)
    if os.path.abspath(a) == os.path.abspath(b):
        return True
    if os.path.exists(a) and os.path.exists(b):
        try:
            return os.path.samefile(a, b)        # maßgeblich, wenn beide da sind (auch auf Laufwerken mit Unterscheidung)
        except OSError:
            pass
    return nur_schreibweise_anders(a, b)         # sonst vorsichtig: nur andere Schreibweise = vermutlich dieselbe Datei


def umbenennen_sicher(alt, neu):
    """Datei umbenennen/verschieben. Unterscheiden sich die Namen nur in der Schreibweise, geht es über einen
    Zwischennamen – so stimmt die Schreibweise danach auch unter Windows, und nichts wird überschrieben."""
    alt, neu = Path(alt), Path(neu)
    if os.path.abspath(str(alt)) == os.path.abspath(str(neu)):
        return
    if nur_schreibweise_anders(alt, neu):
        zw = alt.with_name(alt.name + ".umbenennen" + secrets.token_hex(3))
        _retry(lambda: os.replace(alt, zw))
        try:
            _retry(lambda: os.replace(zw, neu))
        except Exception:
            try:
                os.replace(zw, alt)
            except OSError:
                pass
            raise
        return
    _retry(lambda: os.replace(alt, neu))


def loeschen_wenn_andere_datei(alt, neu):
    """Löscht `alt` nur, wenn es nicht dieselbe Datei wie `neu` ist (Schutz vor dem Fehler bis 0.2.41)."""
    if dieselbe_datei(alt, neu):
        return False
    try:
        Path(alt).unlink()
        return True
    except OSError:
        return False


def write_text_atomic(path, text):
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp" + secrets.token_hex(3))
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        _retry(lambda: os.replace(tmp, path))
    except Exception:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def copy_atomic(src, dst):
    """Kopiert src nach dst über eine temporäre Datei (nie halbfertige Ziele). 0.3.0: Inhalt wird vor dem Ersetzen
    auf den Datenträger geschrieben (fsync) – sonst kann ein Stromausfall eine leere oder halbe Datei hinterlassen."""
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".tmp" + secrets.token_hex(3))
    try:
        shutil.copy2(src, tmp)
        with open(tmp, "rb+") as f:
            os.fsync(f.fileno())
        _retry(lambda: os.replace(tmp, dst))
    except Exception:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def sha256_file(path, chunk=1024 * 1024):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


PDF_PRUEFSUMME_STAENDE = ("import", "geaendert", "nachtrag")      # 1.8.0: woher die Prüfsumme der PDF stammt
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def pdf_pruefsumme_setzen(meta, pdf_pfad, stand):
    """1.8.0: Prüfsumme (SHA-256) der PDF in die Angaben schreiben. `stand`: "import" (beim Ablegen), "geaendert" (nach einer
    Änderung der PDF durch das Programm) oder "nachtrag" (später berechnet, ohne Gewähr für den Zustand davor)."""
    if stand not in PDF_PRUEFSUMME_STAENDE:
        raise ValueError(stand)
    meta["pdf_sha256"] = sha256_file(pdf_pfad)
    meta["pdf_sha256_stand"] = stand
    return meta


def quell_pfad_norm(p):
    """Absoluter, bereinigter Quellpfad als Text (ohne Auflösen von Verknüpfungen); '' wenn leer."""
    p = str(p or "").strip().strip('"')
    if not p:
        return ""
    try:
        return os.path.abspath(p)
    except (OSError, ValueError):
        return p


def quell_ordner_liste(ordner):
    """Quellordner aus Text (eine Zeile je Ordner) oder Liste -> bereinigte, eindeutige Liste.
    Ordner, die in einem anderen angegebenen Ordner liegen, entfallen (werden ohnehin mit gelesen)."""
    if isinstance(ordner, (list, tuple)):
        roh = [str(x) for x in ordner]
    else:
        roh = str(ordner or "").splitlines()
    liste, gesehen = [], set()
    for x in roh:
        x = x.strip().strip('"').strip()
        if not x:
            continue
        k = os.path.normcase(os.path.abspath(x))
        if k not in gesehen:
            gesehen.add(k)
            liste.append(x)
    return [x for x in liste
            if not any(y is not x and pfad_unter(y, x) and os.path.normcase(os.path.abspath(y))
                       != os.path.normcase(os.path.abspath(x)) for y in liste)]


def pfad_schluessel(p):
    """Vergleichsform eines Pfads (absolut, Groß-/Kleinschreibung nach Betriebssystem); '' wenn leer."""
    return os.path.normcase(quell_pfad_norm(p))


def ordner_praefix(ordner):
    """Vergleichsform eines Ordners mit Trennzeichen am Ende: damit beginnen die Schlüssel aller Dateien darin
    („…/Briefe/“ trifft nicht „…/Briefe alt/“). '' wenn leer."""
    k = pfad_schluessel(ordner)
    return k.rstrip("\\/" if os.sep == "\\" else "/") + os.sep if k else ""


def pfad_unter(wurzel, pfad):
    """True, wenn pfad in (oder gleich) wurzel liegt; Groß-/Kleinschreibung nach Betriebssystem."""
    try:
        w = os.path.normcase(os.path.abspath(str(wurzel)))
        q = os.path.normcase(os.path.abspath(str(pfad)))
    except (OSError, ValueError):
        return False
    return q == w or q.startswith(w.rstrip("\\/") + os.sep)


_INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def slug(s, maxlen=40, default=""):
    """Dateinamen-tauglicher Teil (Windows-sicher, Umlaute bleiben erhalten)."""
    s = unicodedata.normalize("NFC", str(s or ""))
    s = _INVALID_CHARS.sub("", s)
    s = re.sub(r"\s+", "-", s.strip())
    s = s.strip(" .-_")
    s = s[:maxlen].strip(" .-_")
    return s or default


def _fold(s):
    """Für Regel-Vergleiche: klein, ohne Akzente, ä/ae -> a usw."""
    s = unicodedata.normalize("NFKD", str(s).casefold())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.replace("ae", "a").replace("oe", "o").replace("ue", "u")


def clean_text(t):
    t = (t or "").replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    t = re.sub(r"[ \t\f\v]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()[:MAX_TEXT_CHARS]


# ────────────────────────────────────────────────────────────────────────────
#  Datum / Titel aus dem Text
# ────────────────────────────────────────────────────────────────────────────

_MONATE = {
    "januar": 1, "jan": 1, "februar": 2, "feb": 2, "märz": 3, "maerz": 3, "marz": 3,
    "mär": 3, "april": 4, "apr": 4, "mai": 5, "juni": 6, "jun": 6, "juli": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sept": 9, "sep": 9, "oktober": 10,
    "okt": 10, "november": 11, "nov": 11, "dezember": 12, "dez": 12,
    # 1.6.0: englische Monatsnamen (Mar/Mär, May/Mai, Sep/Sept, Oct/Okt, Dec/Dez sind Doppelbelegungen mit gleichem Monat)
    "january": 1, "february": 2, "march": 3, "mar": 3, "may": 5, "june": 6, "july": 7,
    "october": 10, "oct": 10, "december": 12, "dec": 12,
}
_RE_DMY = re.compile(r"(?<![\d.])(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})(?!\d|\.\d)")
_RE_ISO = re.compile(r"(?<![\d-])(\d{4})-(\d{2})-(\d{2})(?![\d-])")
# TT-MM-JJJJ mit Bindestrichen (0.12.1, z. B. „Versanddatum 15-10-2025“): nur mit vierstelligem Jahr 19xx/20xx, kein Anschluss an weitere Ziffern oder Bindestriche
_RE_DMY_BINDESTRICH = re.compile(r"(?<![\d-])(\d{1,2})-(\d{1,2})-((?:19|20)\d{2})(?![\d-])")
_MON_ALT = "|".join(sorted(_MONATE, key=len, reverse=True))
# Tag Monat Jahr (15. Oktober 2026, 15 October 2026, 15th of October 2026, 15 Oct, 2026)
_RE_MON = re.compile(r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)?\.?\s*(?:of\s+)?(" + _MON_ALT + r")\.?,?\s*(\d{4})(?!\d)", re.I)
# Monat Tag, Jahr (October 15, 2026; Oct. 15th 2026) – englische Schreibweise
_RE_MON_US = re.compile(r"(?<![A-Za-z])(" + _MON_ALT + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})(?!\d)", re.I)
# 03/04/2026: je nach Formatwahl 3. April (de, en-GB) oder 4. März (en-US); Zahlen über 12 entscheiden selbst
_RE_SLASH = re.compile(r"(?<![\d/.])(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})(?![\d/])")


def _tag_monat(a, b, fmt):
    """Zwei Zahlen aus „a/b/Jahr“ als (Tag, Monat) nach Formatwahl; eine Zahl über 12 kann nur der Tag sein und gilt immer."""
    if fmt == "en-US":
        mo, d = a, b
        if mo > 12 >= d:
            mo, d = d, mo
    else:
        d, mo = a, b
        if mo > 12 >= d:
            d, mo = mo, d
    return d, mo


def _datum_treffer(text, fmt=None):
    """Alle Datumsangaben im Text als [(Position, Jahr, Monat, Tag)] (ungeprüft; der Aufrufer prüft Gültigkeit und Zeitraum).
    fmt (de | en-GB | en-US) entscheidet nur bei mehrdeutigen Zahlenfolgen (03/04/2026); ohne Angabe gilt das Programmformat."""
    fmt = fmt if fmt in SP.FORMATE else SP.aktives_format()
    text = text or ""
    out = []
    for m in _RE_DMY.finditer(text):
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        out.append((m.start(), y + 2000 if y < 100 else y, mo, d))
    for m in _RE_ISO.finditer(text):
        out.append((m.start(), int(m.group(1)), int(m.group(2)), int(m.group(3))))
    for m in _RE_DMY_BINDESTRICH.finditer(text):
        d, mo = _tag_monat(int(m.group(1)), int(m.group(2)), fmt)
        out.append((m.start(), int(m.group(3)), mo, d))
    for m in _RE_SLASH.finditer(text):
        d, mo = _tag_monat(int(m.group(1)), int(m.group(2)), fmt)
        y = int(m.group(3))
        out.append((m.start(), y + 2000 if y < 100 else y, mo, d))
    for m in _RE_MON.finditer(text):
        out.append((m.start(), int(m.group(3)), _MONATE[m.group(2).lower()], int(m.group(1))))
    for m in _RE_MON_US.finditer(text):
        out.append((m.start(), int(m.group(3)), _MONATE[m.group(1).lower()], int(m.group(2))))
    return out


# 1.13.1: Geburtsdaten sind nie das Dokumentdatum. Das Stichwort steht unmittelbar davor (auch in der Zeile darüber), mit einem Ort
# dazwischen („geboren in … am“) oder dahinter („am … in … geboren“). „geb. Müller“ und „geborene Müller“ sind Namen, kein Datum.
_RE_GEBURT_VOR = re.compile(r"(?:(?<![a-zäöü])(?:geboren|geb\.|geburtsdatum|geburtstag|date\s+of\s+birth|birth\s*date|dob|born)[\s:|]*(?:(?:am|den|on)\s+)?"
                            r"|(?<![a-zäöü])(?:geboren|geb\.|born)\s+in\s+[^\d\n,;]{1,40}?,?\s+(?:am|on)\s+)$", re.I)
_RE_GEBURT_NACH = re.compile(r"^[^\n\d,;.]{0,40}\sgeboren(?![a-zäöü])", re.I)
_RE_DATUM_ENDE = re.compile(r"[\d./-]+(?:(?:st|nd|rd|th)?\s*(?:of\s+)?[A-Za-zÄÖÜäöü]+\.?,?\s*\d{4})?")


def _ist_geburtsdatum(text, pos):
    if _RE_GEBURT_VOR.search(text[max(0, pos - 100):pos]):
        return True
    m = _RE_DATUM_ENDE.match(text, pos)
    return bool(m and _RE_GEBURT_NACH.match(text[m.end():m.end() + 60]))


def find_date(text, today=None, fmt=None):
    """Erstes plausibles Datum im Text (Format JJJJ-MM-TT) oder ''. fmt: Zahlenformat für mehrdeutige Angaben
    (03/04/2026), ohne Angabe das Programmformat (1.6.0). Geburtsdaten zählen nicht (1.13.1)."""
    text = text or ""
    today = today or datetime.date.today()
    limit = today + datetime.timedelta(days=7)
    cands = _datum_treffer(text, fmt)
    for pos, y, mo, d in sorted(cands):
        try:
            dt = datetime.date(y, mo, d)
        except ValueError:
            continue
        if 1990 <= dt.year and dt <= limit and not _ist_geburtsdatum(text, pos):
            return dt.isoformat()
    return ""


# Datum im Dateinamen (0.2.36): Kamera-/Scanner-/Handy-Dateien tragen das Aufnahmedatum im Namen
# (IMG_20220415_0009.pdf, PXL_20220415_123456789.jpg, Scan_2022-04-15.pdf, WhatsApp „IMG-20220415-WA0001“) –
# oft die einzige verlässliche Quelle, weil der Text kein Datum enthält. Nur eindeutige Formen:
# JJJJMMTT / JJJJ-MM-TT / JJJJ_MM_TT / JJJJ.MM.TT (gleiches Trennzeichen) und TT.MM.JJJJ (vierstelliges Jahr).
_RE_DN_JMT = re.compile(r"(?<!\d)((?:19|20)\d{2})([-_.]?)(0[1-9]|1[0-2])\2(0[1-9]|[12]\d|3[01])(?!\d)")
_RE_DN_TMJ = re.compile(r"(?<![\d.])(0?[1-9]|[12]\d|3[01])\.(0?[1-9]|1[0-2])\.((?:19|20)\d{2})(?!\d)")


def datum_aus_dateiname(name, today=None):
    """Erstes plausibles Datum im Dateinamen (JJJJ-MM-TT) oder ''. Nicht in der Zukunft (wie find_date: höchstens 7 Tage),
    nicht vor 1990. Nur der Name ohne Ordner und ohne Endung wird betrachtet."""
    today = today or datetime.date.today()
    limit = today + datetime.timedelta(days=7)
    stem = Path(str(name or "").replace("\\", "/")).stem
    cands = []
    for m in _RE_DN_JMT.finditer(stem):
        cands.append((m.start(), int(m.group(1)), int(m.group(3)), int(m.group(4))))
    for m in _RE_DN_TMJ.finditer(stem):
        cands.append((m.start(), int(m.group(3)), int(m.group(2)), int(m.group(1))))
    for _, y, mo, d in sorted(cands):
        try:
            dt = datetime.date(y, mo, d)
        except ValueError:
            continue
        if 1990 <= dt.year and dt <= limit:
            return dt.isoformat()
    return ""


_GENERIC_STEM = re.compile(
    r"(?i)(img|dsc[nf]?|pxl|scan(ned)?|image|bild|foto|photo|dok(ument)?|doc(ument)?|"
    r"screenshot|cam|mmexport|page|seite|unbenannt|untitled|neu|new)?[\W_]*[\d\W_]*")
_HEXISH = re.compile(r"[0-9a-fA-F\-_]{16,}")


# ── Textqualität (0.2.41) ──────────────────────────────────────────────────
# Manche Scanner (z. B. EPSON Scan, Canon IJ Scan Utility) legen eine eigene, oft unbrauchbare Textebene in die PDF.
# Das Maß unten bewertet einen Text danach, welcher Anteil seiner Zeichen zu „echten“ Wörtern gehört: Buchstabenfolgen
# mit Vokal und üblicher Groß-/Kleinschreibung, Zahlen/Beträge/Daten, Web-/Mail-Adressen. Sprachunabhängig, ohne
# Wörterbuch. Geeicht an einem echten Archiv mit rund 200 Dokumenten (06.10.2026): unbrauchbare Scanner-Textebenen
# 0,15–0,30 (EPSON Scan, Canon IJ Scan Utility), danach erst wieder 0,75; Tesseract-Ergebnisse 0,75–1,0 (Median 0,985),
# PDFs mit eigenem Text Median 0,97.
TEXTQ_UNBRAUCHBAR = 0.50     # darunter gilt eine vorhandene Textebene als unbrauchbar -> Tesseract
TEXTQ_SCAN = 0.85            # Scan-Seiten (ganzseitiges Bild) mit mäßiger Textebene darunter ebenfalls neu erkennen
TEXTQ_BESSER = 0.05          # beim Import ersetzt Tesseract die Textebene nur, wenn sein Ergebnis so viel besser ist
TEXTQ_MIN_ZEICHEN = 40       # kürzere Texte lassen sich nicht sicher bewerten

_TQ_LET = "A-Za-zÄÖÜäöüßÀ-ÖØ-öø-ÿ"
_TQ_WORT = re.compile(rf"[{_TQ_LET}]+(?:[-'’][{_TQ_LET}]+)*")
_TQ_VOKAL = re.compile(r"[aeiouyäöüàáâéèêíìîóòôúùûAEIOUYÄÖÜÀÁÂÉÈÊÍÌÎÓÒÔÚÙÛ]")
_TQ_ZAHL = re.compile(r"[+\-]?[\d.,:/%€$]*\d[\d.,:/%€$\-]*")
_TQ_ADRESSE = re.compile(r"(?i)(?:https?://|www\.)\S+|\S+@\S+\.\w+")
_TQ_RAND = " \t.,;:!?()[]{}<>\"'„“”‚‘’«»–—-/*•·…|™®©°"


_TQ_KAMEL = re.compile(r"[a-zäöüß]*(?:[A-ZÄÖÜ][a-zäöüß]+)+|[A-ZÄÖÜ][a-zäöüß]+[A-Z]{1,2}")     # OnePlus, iPhone, PgcEdit, GmbH
_TQ_KENNUNG = re.compile(r"(?=.*\d)(?=.*[A-Za-z])[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")   # AB-1234567890, C4099O, USB-C1, BWO36104_1 -> neutral
_TQ_KUERZEL = re.compile(r"[A-ZÄÖÜ][a-zäöüß]{1,3}[A-Z]{1,2}")      # GmbH, KfW (ohne Vokal) -> neutral
_TQ_TEILE = re.compile(r"(?<=[^\W\d_])\.|/")             # Muster.BIKE, On/Off, Co.KG, Port.-ID


def _tq_schreibung_ok(w):
    for teil in re.split(r"[-'’]", w):
        if not teil:
            continue
        if teil.islower() or teil.isupper() or (teil[0].isupper() and teil[1:].islower()) or _TQ_KAMEL.fullmatch(teil):
            continue
        return False
    return True


def _tq_wort(t):
    """True für ein „echtes“ Wort (nach Entfernen der Satzzeichen am Rand)."""
    return bool(_TQ_WORT.fullmatch(t) and _TQ_VOKAL.search(t) and _tq_schreibung_ok(t))


def _tq_bewerten(tok):
    """(gute, schlechte) Zeichen eines Leerzeichen-getrennten Stücks Text."""
    if _TQ_ADRESSE.fullmatch(tok.strip(_TQ_RAND)):
        return len(tok.strip(_TQ_RAND)), 0
    gut = schlecht = 0
    for teil in _TQ_TEILE.split(tok):
        t = teil.strip(_TQ_RAND)
        if len(t) < 2 or _TQ_KENNUNG.fullmatch(t.replace("_", "-")) or _TQ_KUERZEL.fullmatch(t):
            continue
        if _TQ_ZAHL.fullmatch(t) or _tq_wort(t):
            gut += len(t)
        else:
            schlecht += len(t)
    return gut, schlecht


def text_qualitaet(text):
    """(Anteil 0..1, bewertete Zeichen). Anteil = Zeichen in echten Wörtern/Zahlen/Adressen an allen bewerteten Zeichen.
    Einzelzeichen und Kennungen aus Buchstaben und Ziffern zählen nicht. Leerer Text -> (1.0, 0) – darüber entscheidet
    die Zeichenzahl, nicht die Qualität."""
    gut = schlecht = 0
    for tok in (text or "").split():
        g, b = _tq_bewerten(tok)
        gut += g
        schlecht += b
    n = gut + schlecht
    return (gut / n if n else 1.0), n


def text_unbrauchbar(text):
    """True, wenn genug Text da ist, um ihn zu bewerten, und er überwiegend aus Zeichensalat besteht."""
    q, n = text_qualitaet(text)
    return n >= TEXTQ_MIN_ZEICHEN and q < TEXTQ_UNBRAUCHBAR


def titel_brauchbar(line):
    """Taugt die Zeile als Titel? Mindestens ein echtes Wort mit 3+ Buchstaben und überwiegend echte Wörter
    (0.2.41: vorher genügten drei beliebige Buchstaben – Strichcode-Reste wie „lllllllm)Illl“ wurden Titel)."""
    line = (line or "").strip()
    if sum(c.isalpha() for c in line) < 3:
        return False
    toks = [t.strip(_TQ_RAND) for tok in line.split() for t in _TQ_TEILE.split(tok)]
    if not any(len(t) >= 3 and _tq_wort(t) for t in toks):
        return False
    q, _n = text_qualitaet(line)
    return q >= 0.6


def _guess_title_alt(stem, text):
    """Titelvorschlag wie bis 0.2.40 (nur noch, um alte automatische Titel zu erkennen)."""
    stem = (stem or "").strip()
    if len(stem) >= 3 and not _GENERIC_STEM.fullmatch(stem) and not _HEXISH.fullmatch(stem):
        return stem[:120]
    for line in (text or "").splitlines():
        line = line.strip(" \t-_=*#.,;:")
        if sum(c.isalpha() for c in line) >= 3:
            return line[:70]
    return "Dokument"


def guess_title(stem, text):
    stem = (stem or "").strip()
    if len(stem) >= 3 and not _GENERIC_STEM.fullmatch(stem) and not _HEXISH.fullmatch(stem):
        return stem[:120]
    for i, line in enumerate((text or "").splitlines()):
        if i >= 60:                                  # Titel steht oben – nicht den ganzen Text durchsuchen
            break
        line = line.strip(" \t-_=*#.,;:")
        if titel_brauchbar(line):
            return line[:70]
    return "Dokument"


# ────────────────────────────────────────────────────────────────────────────
#  Eingebettete Tags (PDF-Schlüsselwörter, XMP, EXIF/IPTC, Mail-Kopfzeilen)
# ────────────────────────────────────────────────────────────────────────────

MAX_TAGS = 30
MAX_TAG_LEN = 40
_TAG_SPLIT = re.compile(r"[;,\n\r\t|]+")
_XMP_MAX = 2 * 1024 * 1024
_NS_DC = "{http://purl.org/dc/elements/1.1/}"
_NS_RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
_NS_PDF = "{http://ns.adobe.com/pdf/1.3/}"
_NS_LR = "{http://ns.adobe.com/lightroom/1.0/}"
_NS_MP = "{http://ns.microsoft.com/photo/1.0/}"
_NS_DK = "{http://www.digikam.org/ns/1.0/}"


def normalize_tags(raw, limit=MAX_TAGS):
    """Beliebige Liste -> bereinigte, eindeutige Tags (Groß-/Kleinschreibung egal, Reihenfolge bleibt)."""
    out, seen = [], set()
    for t in raw or []:
        t = unicodedata.normalize("NFC", str(t if t is not None else ""))
        t = re.sub(r"[\x00-\x1f\x7f]", " ", t).replace(",", " ")
        t = re.sub(r"\s+", " ", t).strip()[:MAX_TAG_LEN].strip()
        if t and t.casefold() not in seen:
            seen.add(t.casefold())
            out.append(t)
            if len(out) >= limit:
                break
    return out


def split_keywords(text):
    """'a; b, c' -> ['a', 'b', 'c'] (Trennzeichen: ; , | Zeilenumbruch, Tab)."""
    return [p.strip() for p in _TAG_SPLIT.split(str(text or "")) if p.strip()]


def _xmp_tags(packet):
    """Tags aus einem XMP-Paket (dc:subject, pdf:Keywords). DOCTYPE/ENTITY werden abgelehnt."""
    if not packet or len(packet) > _XMP_MAX:
        return []
    if re.search(rb"<!\s*(?:DOCTYPE|ENTITY)", packet, re.I):
        return []
    try:
        root = ET.fromstring(packet)
    except Exception:
        return []
    out = []
    for el in root.iter(_NS_DC + "subject"):
        lis = list(el.iter(_NS_RDF + "li"))
        if lis:
            for li in lis:
                out += split_keywords(li.text)
        elif el.text and el.text.strip():
            out += split_keywords(el.text)
    for el in root.iter():
        v = el.attrib.get(_NS_PDF + "Keywords")
        if v:
            out += split_keywords(v)
    for el in root.iter(_NS_PDF + "Keywords"):
        out += split_keywords(el.text)
    # Lightroom-Hierarchie ("Orte|Italien|Rom" -> Endstück), Windows-Fotos/digiKam-Schlagwörter
    for ns, name, leaf in ((_NS_LR, "hierarchicalSubject", True), (_NS_MP, "LastKeywordXMP", False),
                           (_NS_DK, "TagsList", True)):
        for el in root.iter(ns + name):
            for li in (list(el.iter(_NS_RDF + "li")) or [el]):
                txt = (li.text or "").strip()
                if not txt:
                    continue
                if leaf and ("|" in txt or "/" in txt):
                    txt = re.split(r"[|/]", txt)[-1]
                    out.append(txt.strip())
                else:
                    out += split_keywords(txt)
    return out


def _raw_xmp_packet(path):
    """Sucht das (letzte) XMP-Paket in einer Bilddatei (JPEG/PNG/TIFF/WebP/HEIC ...)."""
    try:
        if os.path.getsize(path) <= 0:
            return None
        with open(path, "rb") as f:
            mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
            try:
                tag_end = b"</x:xmpmeta>"
                end = mm.rfind(tag_end)
                if end < 0:
                    return None
                start = mm.rfind(b"<x:xmpmeta", 0, end)
                if start < 0 or end - start > _XMP_MAX:
                    return None
                return bytes(mm[start:end + len(tag_end)])
            finally:
                mm.close()
    except (OSError, ValueError):
        return None


def _pdf_tags(path):
    from pypdf import PdfReader
    r = PdfReader(str(path), strict=False)
    if r.is_encrypted:
        try:
            if not r.decrypt(""):
                return []
        except Exception:
            return []
    out = []
    try:
        md = r.metadata
        kw = md.get("/Keywords") if md else None
        if kw:
            out += split_keywords(kw)
    except Exception:
        pass
    try:
        m = r.trailer["/Root"].get("/Metadata")
        if m is not None:
            out += _xmp_tags(m.get_object().get_data())
    except Exception:
        pass
    return out


def _decode_iptc(v):
    if isinstance(v, (bytes, bytearray)):
        try:
            return bytes(v).decode("utf-8")
        except UnicodeDecodeError:
            return bytes(v).decode("cp1252", "replace")
    return str(v)


def _image_tags(path):
    out = []
    try:
        Image = _open_pil()
    except ImportProblem:
        Image = None
    if Image is not None:
        if Path(path).suffix.lower() in (".heic", ".heif"):
            _register_heif()
        try:
            with Image.open(path) as im:
                try:                                    # Windows-„Tags“ (EXIF XPKeywords)
                    v = im.getexif().get(0x9C9E)
                    if isinstance(v, (tuple, list)):
                        v = bytes(v)
                    if isinstance(v, (bytes, bytearray)):
                        out += split_keywords(bytes(v).decode("utf-16-le", "ignore").rstrip("\x00"))
                    elif isinstance(v, str):
                        out += split_keywords(v)
                except Exception:
                    pass
                try:                                    # PNG-/GIF-Textfelder (z. B. "Keywords", "Subject")
                    for k, v in (im.info or {}).items():
                        if str(k).lower() in ("keywords", "subject", "tags") and isinstance(v, (str, bytes)):
                            out += split_keywords(v.decode("utf-8", "ignore") if isinstance(v, bytes) else v)
                except Exception:
                    pass
                try:                                    # IPTC-Schlüsselwörter (2:25)
                    from PIL import IptcImagePlugin
                    iptc = IptcImagePlugin.getiptcinfo(im) or {}
                    v = iptc.get((2, 25))
                    if v is not None:
                        for item in (v if isinstance(v, list) else [v]):
                            out += split_keywords(_decode_iptc(item))
                except Exception:
                    pass
        except Exception:
            pass
    out += _xmp_tags(_raw_xmp_packet(path))
    return out


def read_embedded_tags(path):
    """Tags, die in der Datei selbst stehen (PDF: Schlüsselwörter + XMP; Bild: EXIF-Tags, IPTC, XMP)."""
    ext = Path(path).suffix.lower()
    try:
        if ext == ".pdf":
            raw = _pdf_tags(path)
        elif ext in SUPPORTED_IMAGE_EXT:
            raw = _image_tags(path)
        else:
            return []
    except Exception as e:
        log(f"Tags aus {Path(path).name} nicht lesbar: {e.__class__.__name__}")
        return []
    return normalize_tags(raw)


# ── Tag-Vorschläge aus dem erkannten Text ─────────────────────────────────────
_STOP = frozenset("""
aber alle allem allen aller alles als also auch auf aus bei beim bin bis bist dabei dadurch dafür dagegen daher damit dann
dass daß dazu dein deine dem den der des dessen die dies diese diesem diesen dieser dieses doch dort durch eine einem einen
einer eines einmal euch euer eure für gegen gewesen hab habe haben hat hatte hatten hier hinter ich ihm ihn ihnen ihr ihre
ihrem ihren ihrer im immer in ins ist ja jede jedem jeden jeder jedes jetzt kann kein keine keinem keinen keiner können
könnte machen man mehr mein meine mit muss müssen nach nicht nichts noch nun nur ob oder ohne sehr sein seine seinem seinen
seiner seit sich sie sind so soll sollen sollte sondern sonst über um und uns unser unsere unter viel vom von vor während
war waren warst was weil weiter welche welchen wenn wer werden wie wieder wir wird wirst wo wollen wurde wurden zu zum zur
zwischen sowie bzw etwa ca circa siehe bitte danke sehr gerne wurde worden wäre würde
the and for that with this from have are was were will would could should their there which about into than then them
they you your our not but can all any has had its his her she him who how what when where been being more most other some
such only over also these those
seite seiten datum nummer betrag kunden kundennummer rechnung rechnungsnummer
uhr tag tage jahr jahre jahren monat monate minuten stunden
""".split())
_WORT = re.compile(r"[A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß\-]{3,39}")


def _stamm(w):
    """Grobe Gruppierung von Beugungsformen (Teigling/Teiglinge/Teiglingen)."""
    x = w.casefold()
    for suf in ("ungen", "innen", "en", "er", "es", "e", "n", "s"):
        if x.endswith(suf) and len(x) - len(suf) >= 4:
            return x[: -len(suf)]
    return x


def suggest_tags(text, vorhandene=(), bekannte=(), n=10, df_func=None, n_docs=0):
    """Tag-Vorschläge aus dem Text eines Dokuments.
    Reihenfolge: zuerst schon im Archiv verwendete Tags, die im Text vorkommen, dann häufige Hauptwörter
    (groß geschrieben, keine Füllwörter). `df_func(wort)` liefert, in wie vielen Dokumenten das Wort steht
    (seltene Wörter werden bevorzugt). Rückgabe: Liste {"tag", "anzahl", "bekannt"}."""
    text = str(text or "")
    if len(text.strip()) < 40:
        return []
    have = {t.casefold() for t in vorhandene}
    low = text.casefold()
    out, seen = [], set()
    for t in bekannte:
        tc = str(t).casefold()
        if tc in have or tc in seen or len(tc) < 3:
            continue
        c = len(re.findall(r"(?<![A-Za-zÄÖÜäöüß])" + re.escape(tc) + r"(?![A-Za-zÄÖÜäöüß])", low))
        if c:
            out.append({"tag": str(t), "anzahl": c, "bekannt": True})
            seen.add(tc)
    out.sort(key=lambda d: -d["anzahl"])
    out = out[:5]
    groups = {}
    head = text[:200]
    for m in _WORT.finditer(text):
        w = m.group(0).strip("-")
        if len(w) < 4 or w.casefold() in _STOP:
            continue
        if w.isupper():                                    # ÜBERSCHRIFT -> Überschrift
            w = w.capitalize()
        g = groups.setdefault(_stamm(w), {"forms": {}, "tf": 0, "gross": 0, "kopf": 0})
        g["tf"] += 1
        g["forms"][w] = g["forms"].get(w, 0) + 1
        if w[0].isupper():
            g["gross"] += 1
        if m.start() < len(head):
            g["kopf"] += 1
    cands = []
    for st, g in groups.items():
        if st in seen or st in have:
            continue
        form = max(g["forms"].items(), key=lambda kv: kv[1])[0]
        if form.casefold() in have or form.casefold() in seen:
            continue
        if g["gross"] * 2 < g["tf"]:                       # überwiegend klein geschrieben: kein Hauptwort
            continue
        if g["tf"] < 2 and g["kopf"] == 0:
            continue
        sc = g["tf"] + 2 * g["kopf"]
        cands.append([sc, form, g["tf"]])
    cands.sort(key=lambda c: (-c[0], c[1].casefold()))
    cands = cands[:40]
    if df_func and n_docs >= 20:
        import math
        for c in cands:
            try:
                df = int(df_func(c[1]))
            except Exception:
                df = 0
            c[0] = c[0] * math.log((n_docs + 1) / (df + 1) + 1)
        cands.sort(key=lambda c: (-c[0], c[1].casefold()))
    for sc, form, tf in cands:
        if len(out) >= n:
            break
        out.append({"tag": form, "anzahl": tf, "bekannt": False})
    return out[:n]


def _kurz(v, n=160):
    t = str(v).replace("\r", " ").replace("\n", " ").strip()
    return t if len(t) <= n else t[:n] + " …"


def inspect_metadata(path):
    """Diagnose: welche Metadatenfelder stehen in der Datei und welche Tags ergibt das?
    Rückgabe {"name", "typ", "zeilen": [[Quelle, Wert], ...], "tags": [...]}."""
    p = Path(path)
    ext = p.suffix.lower()
    z = []
    try:
        z.append([SP.t('kn.md.groesse'), f"{p.stat().st_size:,} Bytes".replace(",", ".")])
    except OSError:
        z.append([SP.t('kn.md.datei'), SP.t('kn.md.nicht_lesbar_oder_fehlt')])
        return {"name": p.name, "typ": ext.lstrip("."), "zeilen": z, "tags": []}
    if ext == ".pdf":
        try:
            from pypdf import PdfReader
            r = PdfReader(str(p), strict=False)
            if r.is_encrypted:
                z.append(["PDF", SP.t('kn.md.pdf_verschluesselt')])
            else:
                md = r.metadata or {}
                shown = False
                for k in ("/Title", "/Author", "/Subject", "/Keywords", "/Creator", "/Producer"):
                    v = md.get(k) if md else None
                    z.append(["PDF-Feld " + k.lstrip("/"), _kurz(v) if v else SP.t('kn.md.leer')])
                    shown = shown or bool(v)
                try:
                    m = r.trailer["/Root"].get("/Metadata")
                    pk = m.get_object().get_data() if m is not None else None
                except Exception:
                    pk = None
                if pk:
                    t = _xmp_tags(pk)
                    z.append(["XMP-Paket", SP.t('kn.md.xmp_da', anz=len(pk), tags=(", ".join(t) if t else SP.t('kn.md.keine')))])
                else:
                    z.append(["XMP-Paket", SP.t('kn.md.nicht_vorhanden')])
        except Exception as e:
            z.append(["PDF", SP.t('kn.md.nicht_lesbar_fehler', e=e.__class__.__name__)])
    elif ext in SUPPORTED_IMAGE_EXT:
        try:
            Image = _open_pil()
            if ext in (".heic", ".heif"):
                _register_heif()
            with Image.open(p) as im:
                z.append([SP.t('kn.md.bild'), f"{im.format} {im.size[0]}×{im.size[1]}"])
                try:
                    ex = im.getexif()
                    for code, name in ((0x9C9E, SP.t('kn.md.exif_xpkw')), (0x9C9F, "EXIF XPSubject"),
                                       (0x9C9C, "EXIF XPComment"), (0x9C9B, "EXIF XPTitle"),
                                       (0x010E, SP.t('kn.md.exif_beschr')), (0x013B, SP.t('kn.md.exif_kuenstler'))):
                        v = ex.get(code)
                        if isinstance(v, (tuple, list)):
                            v = bytes(v)
                        if isinstance(v, (bytes, bytearray)):
                            v = bytes(v).decode("utf-16-le", "ignore").rstrip("\x00") if code >= 0x9C9B else bytes(v).decode("utf-8", "ignore")
                        if v:
                            z.append([name, _kurz(v)])
                    if not ex:
                        z.append(["EXIF", SP.t('kn.md.keine_exif')])
                except Exception:
                    z.append(["EXIF", SP.t('kn.md.nicht_lesbar')])
                try:
                    from PIL import IptcImagePlugin
                    iptc = IptcImagePlugin.getiptcinfo(im) or {}
                    v = iptc.get((2, 25))
                    if v is not None:
                        items = v if isinstance(v, list) else [v]
                        z.append([SP.t('kn.md.iptc_kw'), ", ".join(_decode_iptc(i) for i in items)])
                    else:
                        z.append([SP.t('kn.md.iptc_kw'), SP.t('kn.md.keine') if not iptc else SP.t('kn.md.iptc_keine_andere', anz=len(iptc))])
                except Exception:
                    z.append(["IPTC", SP.t('kn.md.nicht_lesbar')])
                txt = [k for k in (im.info or {}) if isinstance(k, str) and isinstance(im.info[k], (str, bytes))
                       and k.lower() not in ("xmp", "xml:com.adobe.xmp", "icc_profile", "exif", "photoshop")]
                if txt:
                    z.append([SP.t('kn.md.textfelder'), ", ".join(_kurz(k, 40) for k in txt[:12])])
        except Exception as e:
            z.append([SP.t('kn.md.bild'), SP.t('kn.md.nicht_lesbar_fehler', e=e.__class__.__name__)])
        pk = _raw_xmp_packet(p)
        if pk:
            t = _xmp_tags(pk)
            z.append(["XMP-Paket", SP.t('kn.md.xmp_da', anz=len(pk), tags=(", ".join(t) if t else SP.t('kn.md.keine')))])
        else:
            z.append(["XMP-Paket", SP.t('kn.md.nicht_vorhanden')])
    elif ext in (".eml", ".msg"):
        z.append(["E-Mail", SP.t('kn.md.mail_kopf')])
    else:
        z.append([SP.t('kn.md.typ'), SP.t('kn.md.typ_nicht')])
    return {"name": p.name, "typ": ext.lstrip("."), "zeilen": z, "tags": read_embedded_tags(p)}


_MAIL_TAG_HEADERS = ("Keywords", "X-Keywords", "Categories", "X-Categories",
                     "X-Gmail-Labels", "X-Mozilla-Keys")
_MAIL_SYSTEM_LABELS = {
    "inbox", "sent", "sent mail", "drafts", "draft", "spam", "trash", "starred", "important",
    "unread", "opened", "chat", "chats", "archived", "muted", "posteingang", "gesendet",
    "entwürfe", "entwurf", "papierkorb", "markiert", "wichtig", "ungelesen", "geöffnet",
    "geoeffnet", "gelesen", "archiviert", "nonjunk", "junk", "forwarded", "redirected"}


def mail_header_tags(msg):
    """Tags aus Kopfzeilen einer E-Mail (Keywords, Categories, Gmail-Labels, Thunderbird-Schlagwörter);
    Systemlabels wie Posteingang/Gesendet werden ausgelassen."""
    out = []
    for hname in _MAIL_TAG_HEADERS:
        try:
            values = msg.get_all(hname) or []
        except Exception:
            continue
        for v in values:
            v = str(v)
            if hname == "X-Gmail-Labels":
                try:
                    items = next(csv.reader([v]), [])
                except csv.Error:
                    items = split_keywords(v)
            elif hname == "X-Mozilla-Keys":
                items = v.split()
            else:
                items = split_keywords(v)
            for it in items:
                it = it.strip()
                low = it.casefold()
                if (not it or it[0] in "$\\" or low in _MAIL_SYSTEM_LABELS
                        or low.startswith(("category ", "kategorie"))):
                    continue
                out.append(it)
    return out


def folder_tags(base, path):
    """Namen der Unterordner zwischen `base` und der Datei (base selbst zählt nicht)."""
    try:
        rel = Path(path).resolve().relative_to(Path(base).resolve())
    except (ValueError, OSError):
        return []
    return normalize_tags(list(rel.parent.parts))


# ────────────────────────────────────────────────────────────────────────────
#  Einstellungen (geräte-lokal)
# ────────────────────────────────────────────────────────────────────────────

DEFAULT_SETTINGS = {
    "archiv_pfad": "",
    "eingang_pfad": "",
    "eingang_aktiv": False,
    "eingang_verschieben": True,
    "eingang_melden": True,         # 0.7.0: nach dem Import aus dem Eingangsordner am Symbol im Infobereich melden (nur ohne offenes Fenster)
    "tesseract_pfad": "",
    "libreoffice_pfad": "",         # leer = LibreOffice automatisch suchen (Office-Import)
    "gs_pfad": "",                  # 0.9.0: leer = Ghostscript automatisch suchen (PDF/A)
    "pdfa_import": False,           # 0.9.0: beim Import in PDF/A umwandeln (nur mit Ghostscript; Original bleibt erhalten)
    "ocr_sprache": "deu+eng",
    "render_dpi": 300,
    "theme": "system",
    "sprache": "system",            # Entwurf 1.4.0: Sprache der Oberfläche (system, de, en); wirkt nach dem Neustart
    "zahlformat": "system",         # 1.6.0: Datum und Zahlen in Anzeige und Eingabe (system = wie die Oberfläche, de, en-GB, en-US)
    "waehrung": "EUR",              # 1.6.0: Standardwährung für Betragsfelder und Vorschläge (ISO-Code, siehe SP.WAEHRUNGEN)
    "browser": "auto",
    "browser_pfad": "",             # optional: eigene Programmdatei des gewählten Browsers (z. B. portables Chromium)
    "autoexit": True,
    "tray_sichtbar": True,          # 0.10.7: Symbol im Infobereich von Windows 11 nicht im zugeklappten Bereich verstecken (Eintrag „hervorgehoben“)
    "tags_auslesen": True,          # Tags aus PDF/Bild/E-Mail beim Import übernehmen
    "tags_aus_ordnern": False,      # Unterordnernamen (Ordner-/Eingangsimport) als Tags
    "bilder_seitenordner_ueberspringen": True,   # Ordner gespeicherter Webseiten (Seite_files) nicht importieren
    "bilder_varianten_zusammenfassen": True,     # Größenvarianten (name-300x200.jpg) -> nur die größte importieren
    "bilder_min_px": 400,           # Bilder, deren lange Seite kürzer ist, nicht importieren (0 = aus)
    "quellabgleich_ordner": "",     # Quellordner für „Quelle abgleichen“ (ein Ordner je Zeile; Ordnerimport ergänzt automatisch)
    "quellabgleich_eingang": "",    # Eingangsordner, der zuletzt automatisch in die Quellordner-Liste kam
    "archiv_kennung": "",           # 0.15.0: Kennung (konfig/archiv_id.json) des zuletzt geöffneten Dokumentenordners – findet ihn nach Umbenennen wieder
    "scan_reste_ausgeblendet": "",  # 0.15.0: Hinweis „nicht übernommene Scans“ für genau diesen Inhalt ausgeblendet (Prüfsumme); neue Scans zeigen ihn wieder
    "quellabgleich_alle": True,     # auch Dokumente ohne/mit anderem Quellpfad nach Inhalt prüfen
    "ansicht": "standard",          # standard | vier (Filter | Liste | Vorschau | Angaben)
    "filter_sichtbar": True,        # Filterleiste (Jahre, Korrespondenten, Typen, Tags) links
    "layout_seite": 0,              # Breite der Seitenleiste in px (0 = Standard)
    "layout_detail": 0,             # Breite des Dokumentbereichs rechts in px (0 = Standard)
    "layout_viewer": 0,             # Höhe der PDF-Vorschau in px (0 = Standard)
    "layout_vorschau": 0,           # Breite der PDF-Vorschau in der Vier-Spalten-Ansicht in px (0 = Standard)
    "layout_detail_anteil": 0,      # 0.9.26: Breite des Dokumentbereichs als Anteil der Fensterbreite in Promille (0 = Standard)
    "layout_vorschau_anteil": 0,    # 0.9.26: Breite der Vorschau als Anteil des Dokumentbereichs in Promille (0 = Standard)
    "dichte": "normal",             # Dokumentliste: normal | kompakt (Titel und Chips in einer Zeile)
    "liste_tags": True,             # Dokumentliste: Tags (Themen) je Dokument anzeigen (aus = übersichtlichere Liste; Tags bleiben im Dokument und im Filter)
    "korr_erkennen": True,          # 0.2.43: Korrespondent beim Import über Namen/Kennzeichen erkennen (nur bei eindeutigem Treffer)
    "felder_vorbelegen": True,      # 0.2.43: Betrag/Fälligkeit bei Rechnungen/Mahnungen mit eindeutigem Ergebnis beim Import eintragen
    "versionen_max": 10,            # 0.14.0: so viele frühere Stände je Dokument bleiben erhalten (1–99)
    "typ_lernen": True,             # 0.2.40: Dokumenttyp beim Import aus den von Ihnen bestätigten Dokumenten lernen (mit Sicherheitsstufe); aus = nur Regeln wie bisher
    "suche_papierkorb": False,      # Suche: Dokumente im Papierkorb mitsuchen (nur mit Suchbegriff; Treffer aus dem Papierkorb sind gekennzeichnet)
    "kopf_nur_symbole": False,      # 1.3.0: obere Kopfzeile nur mit Symbolen (Standard: mit Beschriftung)
    "zoom": 100,                    # Größe der gesamten Oberfläche in Prozent (60–160)
    "themen_offen": False,          # Tag-Feld: alle Themen zeigen (sonst höchstens zwei Zeilen)
    "seite_zu": "",                 # 0.13.2: zugeklappte Abschnitte der Seitenleiste (kommagetrennt, siehe SEITE_ABSCHNITTE)
    "posteingang_quellen": ",".join(POSTEINGANG_STANDARD),   # Herkünfte, deren neue Dokumente „zu prüfen“ sind
    "sicherung_ordner": "",         # Zielordner der Archiv-Sicherung (lokal, Netzwerk/UNC oder USB-Stick); leer = keine Sicherung
    "sicherung_wann": SICHERUNG_WANN_STANDARD,   # automatisch: immer (nach Änderungen), stuendlich, start, ende (kommagetrennt, leer = nur manuell)
    "sicherung_alt_tage": 30,       # Tage (nicht Anzahl!): ersetzte/gelöschte Dateien im Sicherungsziel (Ordner _alt) so lange aufheben, 0 = nie
    "erinnerung_tage": 7,           # Vorlauf der Fälligkeits-Erinnerung in Tagen (0 = nur Überfälliges und heute Fälliges)
    "erinnerung_start": True,       # beim Start (und nach dem Öffnen eines Archivs) auf überfällige/bald fällige Dokumente hinweisen
    "update_pruefen": True,         # 0.5.0: nach neuen Versionen sehen (Ordner und/oder Website), nur melden – nie selbst installieren
    "update_ordner": "",            # 0.5.0: Ordner, in dem neue Versionen als Babierlos_vX.Y.Z.zip abgelegt werden (leer = keiner)
    "update_web": True,             # 0.5.0: zusätzlich die Versionsdatei auf der Website abfragen (höchstens einmal täglich)
    "update_url": UPDATE_URL_STANDARD,   # 0.5.0: Adresse der Versionsdatei (JSON)
    "scan_aktiv": False,            # 0.10.0: Scan-Modul (eSCL/AirScan). Aus = das Modul wird nicht geladen, kein Netzwerkverkehr
    "scan_adresse": "",             # 0.10.0: Adresse des Scanners im Netz (Name oder IP)
    "scan_port": 443,               # 0.10.0: Anschluss des Scanners (HTTPS 443, unverschlüsselt meist 80)
    "scan_https": True,             # 0.10.0: verschlüsselte Verbindung (nur mit festgehaltenem Zertifikat)
    "scan_zertifikat": "",          # 0.10.0: festgehaltenes Zertifikat des Scanners (PEM, öffentlich); nur gegen dieses wird geprüft
    "scan_zertifikat_fp": "",       # 0.10.0: SHA-256-Fingerabdruck dazu (Anzeige)
    "scan_quelle": "einzug",        # 0.10.0: flachbett (Glasplatte) | einzug (Papiereinzug)
    "scan_duplex": False,           # 0.10.0: beidseitig scannen (nur Einzug)
    "scan_farbe": "farbe",          # 0.10.0: farbe | grau | sw
    "scan_dpi": 300,                # 0.10.0: Auflösung (50–1200)
    "scan_format": "a4",            # 0.10.0: Seitengröße: auto (volle Fläche) | a4 | a5 | a6
    "scan_zweck": "",               # 0.10.0: Verwendungszweck für das Gerät: "" (nicht senden) | dokument | text_bild | foto
    "scan_helligkeit": 0,           # 0.10.0: Bildeinstellungen in Prozent gegen den Normalwert des Geräts (-100..100); 0 = nicht senden
    "scan_kontrast": 0,
    "scan_gamma": 0,
    "scan_rueckseiten_drehen": True,    # 0.10.0: Rückseiten beim beidseitigen Scan um 180° drehen (manche Geräte liefern sie kopfstehend)
    "scan_leerseiten": True,        # 0.10.0: Leerseiten erkennen (Vorschau: vorab zum Entfernen markiert; ohne Vorschau: weglassen)
    "scan_leer_schwelle": 0.085,    # 0.10.15: Leerseiten: unter diesem Tinten-Anteil (in Prozent) gilt eine Seite als leer
    "scan_vorschau": True,          # 0.10.0: nach dem Scan eine Vorschau zum Drehen/Entfernen zeigen, bevor importiert wird
    "handy_aktiv": False,           # 1.11.0: Handy-Übergabe (Dokumente per HTTPS im Heimnetz vom Handy). Aus = kein Modul geladen, kein Port offen
    "handy_minuten": 15,            # 1.11.0: Gültigkeit einer Übergabe-Sitzung in Minuten (5, 10, 15 oder 30); jede Aktivität startet sie neu
}

BROWSER_CHOICES = ("auto", "chromium", "chrome", "edge", "firefox", "standard")


SEITE_ABSCHNITTE = {"ansichten", "ordner", "jahre", "korr", "typ", "tag"}     # 0.13.2: aufklappbare Abschnitte der Seitenleiste (web/app.js)


class Settings:
    def __init__(self, path=None):
        self.path = Path(path) if path else data_dir() / "einstellungen.json"
        self.data = dict(DEFAULT_SETTINGS)
        self._lock = threading.Lock()
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                self._merge(raw, strict=False)
        except FileNotFoundError:
            pass
        except Exception:
            log("Einstellungen nicht lesbar – Standardwerte", exc=True)

    def _merge(self, raw, strict):
        for k, default in DEFAULT_SETTINGS.items():
            if k not in raw:
                continue
            v = raw[k]
            try:
                self.data[k] = self._validate(k, v, default)
            except ValueError:
                if strict:
                    raise

    @staticmethod
    def _validate(k, v, default):
        if isinstance(default, bool):
            if not isinstance(v, bool):
                raise ValueError(f"{k}: Ja/Nein erwartet")
            return v
        if k == "archiv_kennung":             # 0.15.0
            if not isinstance(v, str) or (v and not re.fullmatch(r"[0-9a-f]{32}", v)):
                raise ValueError(SP.t('pk.002'))
            return v
        if k == "scan_reste_ausgeblendet":    # 0.15.0
            if not isinstance(v, str) or (v and not re.fullmatch(r"[0-9a-f]{16,64}", v)):
                raise ValueError(SP.t('pk.003'))
            return v
        if k == "render_dpi":
            v = int(v)
            if not 150 <= v <= 600:
                raise ValueError(SP.t('pk.004'))
            return v
        if k == "bilder_min_px":
            v = int(v)
            if not 0 <= v <= 5000:
                raise ValueError(SP.t('pk.005'))
            return v
        if k == "quellabgleich_ordner":
            if not isinstance(v, (str, list, tuple)):
                raise ValueError(SP.t('pk.006'))
            return "\n".join(quell_ordner_liste(v))
        if k == "posteingang_quellen":
            return ",".join(posteingang_liste(v))
        if k == "seite_zu":                 # 0.13.2: nur bekannte Abschnitte, sortiert, ohne Doppel
            if isinstance(v, str):
                teile = v.split(",")
            elif isinstance(v, (list, tuple)) and all(isinstance(x, str) for x in v):
                teile = list(v)
            else:
                raise ValueError(SP.t('pk.007'))
            return ",".join(sorted({t.strip() for t in teile} & SEITE_ABSCHNITTE))
        if k == "sicherung_wann":
            return ",".join(sicherung_wann_liste(v))
        if k == "versionen_max":            # 0.14.0
            if isinstance(v, bool):
                raise ValueError(SP.t('pk.008'))
            v = int(v)
            if not 1 <= v <= 99:
                raise ValueError(SP.t('pk.009'))
            return v
        if k == "sicherung_alt_tage":
            if isinstance(v, bool):
                raise ValueError(SP.t('pk.010'))
            v = int(v)
            if not 0 <= v <= 3650:
                raise ValueError(SP.t('pk.011'))
            return v
        if k == "erinnerung_tage":
            if isinstance(v, bool):
                raise ValueError(SP.t('pk.012'))
            v = int(v)
            if not 0 <= v <= 365:
                raise ValueError(SP.t('pk.013'))
            return v
        if k == "sicherung_ordner":
            if not isinstance(v, str):
                raise ValueError(SP.t('pk.014'))
            v = v.strip().strip('"')
            if v and not (Path(v).is_absolute() or v.startswith("\\\\") or re.match(r"^[A-Za-z]:[\\/]", v)):
                raise ValueError(SP.t('pk.015'))
            return v
        if k == "update_ordner":
            if not isinstance(v, str):
                raise ValueError(SP.t('pk.016'))
            v = v.strip().strip('"')
            if v and not (Path(v).is_absolute() or v.startswith("\\\\") or re.match(r"^[A-Za-z]:[\\/]", v)):
                raise ValueError(SP.t('pk.017'))
            return v
        if k == "update_url":
            if not isinstance(v, str):
                raise ValueError("Update-Adresse: Text erwartet")
            v = v.strip()
            if v and (len(v) > 500 or not re.match(r"^https?://[A-Za-z0-9.-]+(:\d+)?/\S*$", v)):
                raise ValueError(SP.t('pk.018', update_url_standard=UPDATE_URL_STANDARD))
            if v == UPDATE_URL_ALT_HTTP:                  # 0.9.7: alter Standard (http) -> neuer Standard (https)
                v = UPDATE_URL_STANDARD
            return v
        if k == "ansicht":
            if v not in ("standard", "vier"):
                raise ValueError(SP.t('kn.val.ansicht'))
            return v
        if k == "dichte":
            if v not in ("normal", "kompakt"):
                raise ValueError(SP.t('kn.val.dichte'))
            return v
        if k == "zoom":
            if isinstance(v, bool):
                raise ValueError(SP.t('pk.019'))
            v = int(v)
            if not 60 <= v <= 160:
                raise ValueError(SP.t('pk.020'))
            return v
        if k.endswith("_anteil") and k.startswith("layout_"):
            if isinstance(v, bool):
                raise ValueError(SP.t('pk.021'))
            v = int(v)
            if v != 0 and not 50 <= v <= 950:
                raise ValueError(SP.t('pk.022'))
            return v
        if k.startswith("layout_"):
            v = int(v)
            if v != 0 and not 120 <= v <= 4000:
                raise ValueError(SP.t('pk.023'))
            return v
        if k == "theme":
            if v not in ("system", "hell", "dunkel"):
                raise ValueError(SP.t('kn.val.theme'))
            return v
        if k == "sprache":
            if v not in ("system", "de", "en"):
                raise ValueError(SP.t('pk.024'))
            return v
        if k == "zahlformat":
            if v not in ("system",) + SP.FORMATE:
                raise ValueError(SP.t('kn.val.zahlformat'))
            return v
        if k == "waehrung":
            if v not in SP.WAEHRUNGEN:
                raise ValueError(SP.t('kn.val.waehrung'))
            return v
        if k == "browser":
            if v not in BROWSER_CHOICES:
                raise ValueError(SP.t('kn.val.browser'))
            return v
        if k == "browser_pfad":
            v = str(v).strip().strip('"')
            if v and not Path(v).is_file():
                raise ValueError(SP.t('pk.025', v=v))
            return v
        if k == "ocr_sprache":
            v = str(v).strip()
            if not re.fullmatch(r"[A-Za-z_]+(\+[A-Za-z_]+)*", v):
                raise ValueError("OCR-Sprache: z. B. deu+eng")
            return v
        if k == "tesseract_pfad":
            v = str(v).strip().strip('"')
            if v and not Path(v).is_file():
                raise ValueError(SP.t('pk.026', v=v))
            return v
        if k == "libreoffice_pfad":
            v = str(v).strip().strip('"')
            if v and not Path(v).is_file():
                raise ValueError(SP.t('pk.027', v=v))
            return v
        if k == "gs_pfad":
            v = str(v).strip().strip('"')
            if v and not Path(v).is_file():
                raise ValueError(SP.t('pk.028', v=v))
            return v
        if k == "scan_adresse":
            if not isinstance(v, str):
                raise ValueError("Scanner-Adresse: Text erwartet")
            v = v.strip()
            if not re.fullmatch(r"[A-Za-z0-9._:\-\[\]%]{0,253}", v):        # 1.4.0: „%“ für link-lokale IPv6-Adressen (fe80::1%wlan0)
                raise ValueError(SP.t('pk.029'))
            return v
        if k == "scan_port":
            if isinstance(v, bool):
                raise ValueError(SP.t('pk.030'))
            v = int(v)
            if not 1 <= v <= 65535:
                raise ValueError(SP.t('pk.031'))
            return v
        if k == "handy_minuten":              # 1.11.0
            if isinstance(v, bool) or v not in (5, 10, 15, 30):
                raise ValueError(SP.t('handy.fehler_minuten'))
            return v
        if k == "scan_dpi":
            if isinstance(v, bool):
                raise ValueError(SP.t('pk.032'))
            v = int(v)
            if not 50 <= v <= 1200:
                raise ValueError(SP.t('pk.033'))
            return v
        if k == "scan_format":
            if v not in ("auto", "a4", "a5", "a6"):
                raise ValueError(SP.t('pk.034'))
            return v
        if k == "scan_zweck":
            if v not in ("", "dokument", "text_bild", "foto"):
                raise ValueError(SP.t('kn.val.scan_zweck'))
            return v
        if k in ("scan_helligkeit", "scan_kontrast", "scan_gamma"):
            if isinstance(v, bool):
                raise ValueError(SP.t('pk.035'))
            v = int(v)
            if not -100 <= v <= 100:
                raise ValueError(SP.t('pk.036'))
            return v
        if k == "scan_leer_schwelle":
            if isinstance(v, bool):
                raise ValueError(SP.t('pk.037'))
            try:
                v = float(str(v).replace(",", ".")) if isinstance(v, str) else float(v)
            except (TypeError, ValueError):
                raise ValueError(SP.t('pk.038')) from None
            if not 0 <= v <= 5:                      # NaN fällt hier ebenfalls durch (Vergleich ist falsch)
                raise ValueError(SP.t('pk.039'))
            return round(v, 4)
        if k == "scan_quelle":
            if v not in ("flachbett", "einzug"):
                raise ValueError(SP.t('kn.val.scan_quelle'))
            return v
        if k == "scan_farbe":
            if v not in ("farbe", "grau", "sw"):
                raise ValueError(SP.t('kn.val.scan_farbe'))
            return v
        if k == "scan_zertifikat":
            if not isinstance(v, str):
                raise ValueError("Scanner-Zertifikat: Text erwartet")
            v = v.strip().replace("\r\n", "\n")
            if v and not (v.startswith("-----BEGIN CERTIFICATE-----") and v.endswith("-----END CERTIFICATE-----")
                          and len(v) <= 8000):
                raise ValueError(SP.t('pk.040'))
            return v
        if k == "scan_zertifikat_fp":
            if not isinstance(v, str):
                raise ValueError("Zertifikat-Fingerabdruck: Text erwartet")
            v = v.strip().lower()
            if v and not re.fullmatch(r"[0-9a-f]{64}", v):
                raise ValueError("Zertifikat-Fingerabdruck: 64 Hexziffern erwartet")
            return v
        if not isinstance(v, str):
            raise ValueError(f"{k}: Text erwartet")
        return v.strip().strip('"')

    def update(self, changes):
        with self._lock:
            new = dict(self.data)
            old = self.data
            self.data = new
            try:
                self._merge(changes, strict=True)
            except Exception:
                self.data = old
                raise
            write_json_atomic(self.path, self.data)

    def __getitem__(self, k):
        return self.data[k]


# ────────────────────────────────────────────────────────────────────────────
#  Einstellungen exportieren / importieren (0.2.41) – Übertragung auf einen anderen Rechner
# ────────────────────────────────────────────────────────────────────────────

EINST_FORMAT = "Babierlos-BL-Einstellungen"
EINST_FORMAT_VERSION = 1

# Klartext-Namen (Vorschau beim Import, Meldungen)
class _EinstNamen(Mapping):
    """Klartext-Namen der Einstellungen in der Sprache der Oberfläche (1.5.0: aus den Sprachdateien, nicht beim Laden festgelegt)."""
    _KEYS = ('archiv_pfad', 'eingang_pfad', 'eingang_aktiv', 'eingang_verschieben', 'eingang_melden', 'tesseract_pfad', 'libreoffice_pfad', 'gs_pfad', 'pdfa_import', 'ocr_sprache', 'render_dpi', 'theme', 'sprache', 'zahlformat', 'waehrung', 'browser', 'browser_pfad', 'autoexit', 'tray_sichtbar', 'tags_auslesen', 'tags_aus_ordnern', 'bilder_seitenordner_ueberspringen', 'bilder_varianten_zusammenfassen', 'bilder_min_px', 'quellabgleich_ordner', 'quellabgleich_alle', 'ansicht', 'filter_sichtbar', 'layout_seite', 'layout_detail', 'layout_viewer', 'layout_vorschau', 'layout_detail_anteil', 'layout_vorschau_anteil', 'dichte', 'liste_tags', 'typ_lernen', 'versionen_max', 'korr_erkennen', 'felder_vorbelegen', 'suche_papierkorb', 'kopf_nur_symbole', 'zoom', 'themen_offen', 'seite_zu', 'posteingang_quellen', 'sicherung_ordner', 'sicherung_wann', 'sicherung_alt_tage', 'erinnerung_tage', 'erinnerung_start', 'update_pruefen', 'update_ordner', 'update_web', 'update_url', 'scan_aktiv', 'scan_adresse', 'scan_port', 'scan_https', 'scan_zertifikat', 'scan_zertifikat_fp', 'scan_quelle', 'scan_duplex', 'scan_farbe', 'scan_dpi', 'scan_format', 'scan_zweck', 'scan_helligkeit', 'scan_kontrast', 'scan_gamma', 'scan_rueckseiten_drehen', 'scan_leerseiten', 'scan_leer_schwelle', 'scan_vorschau', 'handy_aktiv', 'handy_minuten')

    def __getitem__(self, k):
        if k not in self._KEYS:
            raise KeyError(k)
        if ist_linux() and k in ('tesseract_pfad', 'libreoffice_pfad', 'gs_pfad'):
            return SP.t(f'kn.einst.{k}_lin')
        return SP.t('kn.einst.' + k)

    def __iter__(self):
        return iter(self._KEYS)

    def __len__(self):
        return len(self._KEYS)


EINST_NAMEN = _EinstNamen()

# Nie übernehmen: gehört zu diesem Rechner (Archiv liegt lokal, Programme sind je Rechner anders installiert)
EINST_GERAET = ("archiv_pfad", "tesseract_pfad", "libreoffice_pfad", "gs_pfad", "browser_pfad",
               "scan_aktiv", "scan_adresse", "scan_port", "scan_https", "scan_zertifikat", "scan_zertifikat_fp", "handy_aktiv", "handy_minuten")
# Nur auf Wunsch übernehmen (Haken „auch Ansicht und Fenster“): Bildschirmgröße und Geschmack je Rechner
EINST_ENTFALLEN = ("kopf_zweizeilig", "kopf_design_knopf")     # 1.3.0: ersetzt durch „kopf_nur_symbole“; Dateien aus 1.0 enthalten sie noch
EINST_ANSICHT = ("theme", "sprache", "zahlformat", "browser", "ansicht", "filter_sichtbar", "layout_seite", "layout_detail", "layout_viewer",
                 "layout_vorschau", "layout_detail_anteil", "layout_vorschau_anteil", "dichte", "liste_tags", "kopf_nur_symbole", "zoom", "themen_offen",
                 "seite_zu")
# Interner Zustand, wird neu bestimmt
EINST_INTERN = ("quellabgleich_eingang", "archiv_kennung", "scan_reste_ausgeblendet")   # 0.15.0: Kennung, ausgeblendeter Hinweis
EINST_ORDNER = ("eingang_pfad", "sicherung_ordner", "quellabgleich_ordner", "update_ordner")


def einstellungen_export(daten, programm="", rechner=""):
    """Inhalt der Exportdatei (dict). Alle Einstellungen außer internem Zustand; beim Import entscheidet die
    Gruppe, was übernommen wird."""
    return {"format": EINST_FORMAT, "format_version": EINST_FORMAT_VERSION,
            "programm": programm or f"{APP_NAME} {VERSION}", "rechner": rechner,
            "exportiert_am": now_iso(),
            "hinweis": SP.t('kn.einst_export_hinweis'),
            "einstellungen": {k: daten.get(k, d) for k, d in DEFAULT_SETTINGS.items() if k not in EINST_INTERN}}


def _einst_anzeige(k, v):
    if isinstance(v, bool):
        return SP.t('kn.ja') if v else SP.t('kn.nein')
    if k == "quellabgleich_ordner":
        zeilen = quell_ordner_liste(v)
        return "; ".join(zeilen) if zeilen else SP.t('kn.keine_klammer')
    v = str(v)
    return v if v != "" else SP.t('kn.md.leer')


def _ordner_da(pfad):
    try:
        return Path(pfad).is_dir()
    except OSError:
        return False


def einstellungen_import_plan(daten, aktuell, mit_ansicht=False):
    """Was ein Import ändern würde – ohne etwas zu ändern.
    daten: Inhalt der Exportdatei; aktuell: jetzige Einstellungen (dict).
    Rückgabe: aenderungen (Schlüssel, Name, alt, neu, Rohwert), gleich (Anzahl), uebersprungen (ungültig/unbekannt),
    nicht_uebernommen (gerätebezogen bzw. Ansicht), ordner_fehlen (Ordner gibt es auf diesem Rechner nicht), herkunft."""
    if not isinstance(daten, dict) or daten.get("format") != EINST_FORMAT or not isinstance(daten.get("einstellungen"), dict):
        raise ArchiveError(SP.t('pk.041'))
    try:
        fv = int(daten.get("format_version") or 1)
    except (TypeError, ValueError):
        fv = 1
    if fv > EINST_FORMAT_VERSION:
        raise ArchiveError(SP.t('pk.042', w=daten.get('programm') or 'unbekannt'))
    ein = daten["einstellungen"]
    aenderungen, uebersprungen, nicht, ordner_fehlen = [], [], [], []
    gleich = 0
    for k, v in ein.items():
        if k in EINST_ENTFALLEN:                      # 1.3.0: Einstellungen aus 1.0 – gibt es nicht mehr, kein Grund zur Meldung
            continue
        if k not in DEFAULT_SETTINGS:
            uebersprungen.append({"schluessel": str(k)[:60], "name": str(k)[:60],
                                  "grund": SP.t('kn.einst_unbekannt')})
            continue
        name = EINST_NAMEN.get(k, k)
        if k in EINST_INTERN:
            continue
        if k in EINST_GERAET or (k in EINST_ANSICHT and not mit_ansicht):
            if v != aktuell.get(k, DEFAULT_SETTINGS[k]):
                nicht.append({"schluessel": k, "name": name, "neu": _einst_anzeige(k, v),
                              "art": "geraet" if k in EINST_GERAET else "ansicht"})
            continue
        try:
            wert = Settings._validate(k, v, DEFAULT_SETTINGS[k])
        except (ValueError, TypeError) as e:
            uebersprungen.append({"schluessel": k, "name": name, "grund": str(e) or SP.t('kn.ungueltiger_wert')})
            continue
        if wert == aktuell.get(k, DEFAULT_SETTINGS[k]):
            gleich += 1
            continue
        aenderungen.append({"schluessel": k, "name": name, "alt": _einst_anzeige(k, aktuell.get(k, DEFAULT_SETTINGS[k])),
                            "neu": _einst_anzeige(k, wert), "wert": wert})
    for a in aenderungen:
        k = a["schluessel"]
        if k not in EINST_ORDNER:
            continue
        pfade = quell_ordner_liste(a["wert"]) if k == "quellabgleich_ordner" else [str(a["wert"] or "").strip()]
        for pf in pfade:
            if pf and not _ordner_da(pf):
                ordner_fehlen.append({"schluessel": k, "name": a["name"], "pfad": pf})
    return {"aenderungen": aenderungen, "gleich": gleich, "uebersprungen": uebersprungen,
            "nicht_uebernommen": nicht, "ordner_fehlen": ordner_fehlen,
            "herkunft": {"rechner": str(daten.get("rechner") or "")[:100],
                         "programm": str(daten.get("programm") or "")[:100],
                         "exportiert_am": str(daten.get("exportiert_am") or "")[:40]}}


# ────────────────────────────────────────────────────────────────────────────
#  Regeln
# ────────────────────────────────────────────────────────────────────────────

DEFAULT_RULES = {
    "format": 1,
    "hinweis": ("Regeln werden beim Import auf den erkannten Text (und den Dateinamen) "
                "angewandt. Korrespondent und Typ: die erste passende Regel gewinnt; "
                "Tags aller passenden Regeln werden hinzugefügt. Suchbegriffe passen "
                "am Wortanfang, Groß-/Kleinschreibung und Umlaute spielen keine Rolle."),
    "regeln": [
        {"name": "Mahnung", "suchbegriffe": ["mahnung", "zahlungserinnerung"], "typ": "Mahnung"},
        {"name": "Kündigung", "suchbegriffe": ["kündigung", "kündigungsbestätigung"], "typ": "Kündigung"},
        {"name": "Kontoauszug", "suchbegriffe": ["kontoauszug"], "typ": "Kontoauszug"},
        {"name": "Lohnabrechnung",
         "suchbegriffe": ["lohnabrechnung", "gehaltsabrechnung", "entgeltabrechnung",
                          "verdienstabrechnung"], "typ": "Lohnabrechnung"},
        {"name": "Bescheid", "suchbegriffe": ["bescheid"], "typ": "Bescheid"},
        {"name": "Versicherungsschein", "suchbegriffe": ["versicherungsschein"], "typ": "Versicherung"},
        {"name": "Vertrag",
         "suchbegriffe": ["mietvertrag", "kaufvertrag", "arbeitsvertrag", "dienstvertrag",
                          "vertragsurkunde"], "typ": "Vertrag"},
        {"name": "Angebot", "suchbegriffe": ["angebotsnummer", "unser angebot"], "typ": "Angebot"},
        {"name": "Quittung", "suchbegriffe": ["quittung", "kassenbon", "kassenbeleg"], "typ": "Quittung"},
        {"name": "Rechnung",
         "suchbegriffe": ["rechnung", "rechnungsnummer", "rechnungsdatum", "invoice"],
         "typ": "Rechnung"},
    ],
}

DEFAULT_TYPES = ["Rechnung", "Mahnung", "Vertrag", "Kündigung", "Kontoauszug", "Bescheid",
                 "Versicherung", "Lohnabrechnung", "Angebot", "Quittung", "Brief", "Sonstiges"]

# Entwurf 1.4.0: Sprache des Dokumentenordners (de/en). Wird beim Anlegen gewählt, steht danach unveränderlich in
# konfig/einstellungen.json ("ordnersprache"); ohne Vermerk gilt "de". Die Werte (Typen, Themen, Felder, Regeln) werden
# nur beim Anlegen in den Ordner geschrieben, beim Anzeigen wird nie übersetzt.
ORDNERSPRACHEN = ("de", "en")
# 1.6.0: Ersatzwörter im Dateinamen für fehlendes Datum / fehlenden Korrespondenten / fehlenden Typ, je Ordnersprache.
# Namen sind Daten im Ordner: vorhandene Dateien werden nicht umbenannt, das Rücklesen kennt beide Sprachen.
ERSATZWOERTER = {"de": ("ohne-Datum", "Unbekannt", "Dokument"), "en": ("no-date", "Unknown", "Document")}
_TYP_SCHLUESSEL = ["rechnung", "mahnung", "vertrag", "kuendigung", "kontoauszug", "bescheid",
                   "versicherung", "lohnabrechnung", "angebot", "quittung", "brief", "sonstiges"]
_REGEL_SCHLUESSEL = ["mahnung", "kuendigung", "kontoauszug", "lohnabrechnung", "bescheid", "versicherungsschein",
                     "vertrag", "angebot", "quittung", "rechnung"]


def ordnersprache_pruefen(code):
    """Gültiger Code ("de"/"en") oder ValueError. None/leer -> "de" (alte Ordner ohne Vermerk)."""
    if code in (None, ""):
        return "de"
    if code not in ORDNERSPRACHEN:
        raise ValueError(SP.t('pk.043', w=', '.join(ORDNERSPRACHEN)))
    return code


def ordner_vorgaben(code="de"):
    """Typen, Themen, Standardfelder und Regeln für einen NEUEN Dokumentenordner in der Sprache `code`.
    Deutsch = die festen Vorgaben des Programms (unverändert); andere Sprachen kommen aus sprachen/<code>.json."""
    code = ordnersprache_pruefen(code)
    if code == "de":
        return {"typen": list(DEFAULT_TYPES), "themen": list(THEMEN_MUSTER),
                "felder": copy.deepcopy(STANDARD_FELDER), "regeln": copy.deepcopy(DEFAULT_RULES)}
    t = SP.lade(code)
    regeln = []
    for de_regel, key in zip(DEFAULT_RULES["regeln"], _REGEL_SCHLUESSEL):
        typ_key = _TYP_SCHLUESSEL[DEFAULT_TYPES.index(de_regel["typ"])]
        regeln.append({"name": t[f"ordner.regel.{key}.name"],
                       "suchbegriffe": t[f"ordner.regel.{key}.suchbegriffe"].split("|"),
                       "typ": t[f"ordner.typ.{typ_key}"]})
    return {"typen": [t[f"ordner.typ.{k}"] for k in _TYP_SCHLUESSEL],
            "themen": [t[f"ordner.thema.{i:02d}"] for i in range(1, len(THEMEN_MUSTER) + 1)],
            "felder": [{"id": f["id"], "name": t[f"ordner.feld.{f['id']}"], "art": f["art"]} for f in STANDARD_FELDER],
            "regeln": {"format": 1, "hinweis": t["ordner.regel_hinweis"], "regeln": regeln}}


def herkunft_pruefen(wert, wo=None):
    """Herkunft einer Regel (0.12.0): leer = alle, sonst genau eine der Herkünfte aus QUELLEN; Unbekanntes -> ArchiveError."""
    q = str(wert or "").strip()
    if q and q not in QUELLEN:
        raise ArchiveError(SP.t('kn.herkunft_unbekannt', wo=wo or SP.t('kn.regel'), q=q[:40], erlaubt=", ".join(QUELLEN)))
    return q


def validate_rules(data):
    """Prüft/normalisiert eine Regelliste; wirft ArchiveError bei Fehlern."""
    if not isinstance(data, dict) or not isinstance(data.get("regeln"), list):
        raise ArchiveError(SP.t('pk.044'))
    out = []
    for i, r in enumerate(data["regeln"], 1):
        if not isinstance(r, dict):
            raise ArchiveError(SP.t('pk.045', i=i))
        terms = [str(t).strip() for t in (r.get("suchbegriffe") or []) if str(t).strip()]
        rx = str(r.get("regex") or "").strip()
        if not terms and not rx:
            raise ArchiveError(SP.t('pk.046', i=i))
        if rx:
            try:
                re.compile(rx)
            except re.error as e:
                raise ArchiveError(SP.t('pk.047', i=i, w=regex_fehlertext(e)))
        tags = [str(t).strip() for t in (r.get("tags") or []) if str(t).strip()]
        korr = str(r.get("korrespondent") or "").strip()[:80]
        typ = str(r.get("typ") or "").strip()[:60]
        if not (korr or typ or tags):
            raise ArchiveError(f"Regel {i}: setzt weder Korrespondent, Typ noch Tags.")
        quelle = herkunft_pruefen(r.get("quelle"), SP.t('kn.regel_nr', i=i))
        out.append({"name": str(r.get("name") or f"Regel {i}").strip()[:60],
                    "suchbegriffe": terms, **({"regex": rx} if rx else {}),
                    **({"quelle": quelle} if quelle else {}),
                    "korrespondent": korr, "typ": typ, "tags": tags})
    return {"format": 1, "hinweis": DEFAULT_RULES["hinweis"], "regeln": out}


REGEX_FLAGS = re.I | re.S          # Groß-/Kleinschreibung egal; „.“ trifft auch Zeilenumbrüche


def _regel_kompilieren(r):
    """(Suchbegriff-Muster, RegEx|None) einer geprüften Regel – gemeinsam für Anwendung und Test."""
    rx = re.compile(r["regex"], REGEX_FLAGS) if r.get("regex") else None
    terms = [re.compile(r"(?<!\w)" + re.escape(_fold(t))) for t in r["suchbegriffe"]]
    return terms, rx


def _sha1(daten):
    """SHA-1 nur als Kennung/Prüfsumme (Ordnerschlüssel, Änderungserkennung) – nicht für Sicherheit; Ausgabe unverändert.
    `usedforsecurity=False` sagt das ausdrücklich (0.9.3, Prüfbericht B324)."""
    return hashlib.sha1(daten, usedforsecurity=False)


def _regel_trifft(terms, rx, text, filename=""):
    hay_raw = f"{filename}\n{text or ''}"
    return any(t.search(_fold(hay_raw)) for t in terms) or (rx is not None and rx.search(hay_raw) is not None)


# Beispiele für das Regeldialog-Feld „RegEx“: Name, Muster, Beispieltext (passt), Gegenbeispiel (passt nicht), Erklärung.
# Muster und Beispieltexte gehören zu deutschen Dokumenten und bleiben deutsch; Name und Erklärung zeigt regex_beispiele() in der Oberflächensprache.
REGEX_BEISPIELE = (
    {"name": "Datum", "muster": r"\b\d{1,2}\.\d{1,2}\.\d{4}\b",
     "text": "Rechnung vom 15.10.2026, Lieferung am 3.11.2026", "nicht": "Version 1.2.3 (ohne Jahr)",
     "info": "1–2 Ziffern, Punkt, 1–2 Ziffern, Punkt, 4 Ziffern: 15.10.2026"},
    {"name": "Betrag in Euro", "muster": r"\d{1,3}(?:\.\d{3})*,\d{2}\s*(?:€|EUR)",
     "text": "Gesamtbetrag 1.234,56 €", "nicht": "Telefon 030 123456",
     "info": "Tausenderpunkte, Komma, zwei Cent-Stellen, dann € oder EUR"},
    {"name": "Rechnungsnummer", "muster": r"Rechnungs?\s*-?\s*(?:Nr\.?|nummer)\s*:?\s*\d+",
     "text": "Rechnungsnummer: 4711", "nicht": "Rechnung ohne Nummer",
     "info": "„Rechnung Nr.“, „Rechnungs-Nr“ oder „Rechnungsnummer“, dann Ziffern"},
    {"name": "Kundennummer", "muster": r"Kunden-?(?:Nr\.?|nummer)\s*:?\s*\d+",
     "text": "Kunden-Nr.: 123456", "nicht": "Kunde seit 2019",
     "info": "„Kundennummer“ oder „Kunden-Nr.“, dann Ziffern"},
    {"name": "IBAN (Deutschland)", "muster": r"\bDE\d{2}(?:\s?\d{4}){4}\s?\d{2}\b",
     "text": "IBAN: DE02 1203 0000 0000 2020 51", "nicht": "DE-Nummer 12",
     "info": "DE, 2 Prüfziffern, dann Vierergruppen (Leerzeichen erlaubt)"},
    {"name": "E-Mail-Adresse", "muster": r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+",
     "text": "Kontakt: service@stadtwerke-musterstadt.de", "nicht": "Kontakt: Herr Meier",
     "info": "Name, @, Domain mit Punkt"},
)

_RE_FEHLER = (
    ('missing )', 'kn.rxf.0'),
    ('unbalanced parenthesis', 'kn.rxf.1'),
    ('nothing to repeat', 'kn.rxf.2'),
    ('multiple repeat', 'kn.rxf.3'),
    ('unterminated character set', 'kn.rxf.4'),
    ('bad character range', 'kn.rxf.5'),
    ('end of pattern', 'kn.rxf.6'),
    ('bad escape', 'kn.rxf.7'),
    ('incomplete escape', 'kn.rxf.8'),
    ('look-behind requires fixed-width', 'kn.rxf.9'),
    ('unknown extension', 'kn.rxf.10'),
    ('missing group name', 'kn.rxf.11'),
    ('unterminated subpattern', 'kn.rxf.12'),
    ('min repeat greater than max repeat', 'kn.rxf.13'),
    ('nothing to repeat at position', 'kn.rxf.14'),
)


def regex_beispiele():
    """REGEX_BEISPIELE mit Name und Erklärung in der Sprache der Oberfläche (1.5.0)."""
    return [dict(b, name=SP.t(f'kn.rxb.{i}.name'), info=SP.t(f'kn.rxb.{i}.info')) for i, b in enumerate(REGEX_BEISPIELE)]


def regex_fehlertext(e):
    """Text zu einem re.error (mit Position) in der Sprache der Oberfläche, Originalmeldung als Rückfall."""
    msg = str(getattr(e, "msg", e))
    de = next((SP.t(sk) for k, sk in _RE_FEHLER if k in msg), None)
    pos = getattr(e, "pos", None)
    return (de or msg) + (SP.t('kn.rx_zeichen', n=pos + 1) if isinstance(pos, int) else "")


REGEX_TEST_MAX_TEXT = 20_000
REGEX_TEST_MAX_MUSTER = 500


def regex_testen(muster, text, max_treffer=100):
    """Wendet ein RegEx-Muster wie eine Regel an (ohne Groß-/Kleinschreibung, „.“ auch über Zeilen).
    {"ok": True, "anzahl": n, "treffer": [{"start", "ende", "text"}…]} (Positionen in UTF-16-Einheiten wie in JavaScript)
    oder {"ok": False, "fehler": "…"}. Leere Treffer (z. B. bei „x*“) werden nicht gezählt."""
    muster, text = str(muster or ""), str(text or "")
    if not muster.strip():
        return {"ok": False, "fehler": "Kein Muster eingegeben."}
    if len(muster) > REGEX_TEST_MAX_MUSTER:
        return {"ok": False, "fehler": SP.t('kn.rx_muster_zu_lang', max=REGEX_TEST_MAX_MUSTER)}
    if len(text) > REGEX_TEST_MAX_TEXT:
        return {"ok": False, "fehler": SP.t('kn.rx_text_zu_lang', max=REGEX_TEST_MAX_TEXT)}
    try:
        rx = re.compile(muster.strip(), REGEX_FLAGS)
    except re.error as e:
        return {"ok": False, "fehler": SP.t('kn.rx_muster_fehler', w=regex_fehlertext(e))}
    u16 = lambda s: len(s.encode("utf-16-le", "surrogatepass")) // 2     # noqa: E731
    treffer, anzahl = [], 0
    for m in rx.finditer(text):
        if m.end() == m.start():
            continue
        anzahl += 1
        if len(treffer) < max_treffer:
            a = u16(text[:m.start()])
            treffer.append({"start": a, "ende": a + u16(m.group(0)), "text": m.group(0)[:200]})
    return {"ok": True, "anzahl": anzahl, "treffer": treffer, "gekuerzt": anzahl > len(treffer)}


def _regel_pruefen(regel):
    """Prüft eine Regel für Test/Zählung (nur Suchbegriffe und RegEx); gibt (Suchbegriffe, RegEx-Text) zurück."""
    if not isinstance(regel, dict):
        raise ArchiveError(SP.t('pk.048'))
    terms = [str(x).strip() for x in (regel.get("suchbegriffe") or []) if str(x).strip()]
    rx = str(regel.get("regex") or "").strip()
    if not terms and not rx:
        raise ArchiveError(SP.t('kn.regel_ohne_inhalt'))
    if len(rx) > REGEX_TEST_MAX_MUSTER:
        raise ArchiveError(SP.t('pk.049', regex_test_max_muster=REGEX_TEST_MAX_MUSTER))
    if rx:
        try:
            re.compile(rx, REGEX_FLAGS)
        except re.error as e:
            raise ArchiveError(SP.t('kn.rx_muster_fehler', w=regex_fehlertext(e)))
    return terms, rx


def regel_trefferzahl_aus(dokumente, regel, zeit_s=8.0, text_max=300_000, max_beispiele=5):
    """Zählt, auf wie viele der (id, titel, text)-Dokumente eine Regel passt (Suchbegriffe ODER RegEx wie beim Import).
    {"anzahl", "gesamt", "beispiele": [{"id","titel"}…], "abgebrochen": bool}. Reine Funktion – läuft im Hilfsprozess."""
    terms, rx = _regel_pruefen(regel)
    kompiliert = _regel_kompilieren({"suchbegriffe": terms, "regex": rx})
    ende = time.monotonic() + zeit_s
    anzahl = gesamt = 0
    beispiele, abgebrochen = [], False
    for did, titel, text in dokumente:
        if time.monotonic() > ende:
            abgebrochen = True
            break
        gesamt += 1
        if _regel_trifft(*kompiliert, (text or "")[:text_max]):
            anzahl += 1
            if len(beispiele) < max_beispiele:
                beispiele.append({"id": did, "titel": titel or SP.t('kn.ohne_titel')})
    return {"anzahl": anzahl, "gesamt": gesamt, "beispiele": beispiele, "abgebrochen": abgebrochen}


# RegEx-Auswertung im Hilfsprozess: Pythons „re“ hält die Interpretersperre; ein Muster mit katastrophalem Rückverfolgen
# (z. B. „(a+)+$“) würde sonst das ganze Programm einfrieren. Der Hilfsprozess wird nach dem Zeitlimit beendet.
def regex_worker_main(in_pfad, out_pfad):
    """Einstieg des Hilfsprozesses (Aufruf: --regex-worker <Eingabe.json> <Ausgabe.json>)."""
    try:
        with open(in_pfad, "r", encoding="utf-8") as f:
            job = json.load(f)
        if job.get("op") == "test":
            res = regex_testen(job.get("muster"), job.get("text"))
        elif job.get("op") == "count":
            res = regel_trefferzahl_aus(job.get("dokumente") or [], job.get("regel"), zeit_s=float(job.get("zeit_s") or 8.0))
        else:
            raise ArchiveError(SP.t('kn.unbekannte_aufgabe'))
        out = {"ok": res}
    except ArchiveError as e:
        out = {"arch_fehler": str(e)}
    except BaseException as e:                                       # noqa: BLE001
        out = {"fehler": f"{type(e).__name__}: {e}"}
    with open(out_pfad, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    return 0


def _worker_befehl(in_pfad, out_pfad):
    if getattr(sys, "frozen", False):                                # EXE: dieselbe Programmdatei mit Sonderparameter
        return [sys.executable, "--regex-worker", str(in_pfad), str(out_pfad)]
    return [sys.executable, str(Path(__file__).resolve().with_name("babierlos.py")), "--regex-worker", str(in_pfad), str(out_pfad)]


def regex_isoliert(job, zeit_s):
    """Führt eine RegEx-Aufgabe in einem Hilfsprozess aus. Nach `zeit_s` Sekunden wird er beendet →
    ArchiveError („Zeitüberschreitung …“). Rückgabe: das Ergebnis der Aufgabe."""
    tmp = Path(tempfile.mkdtemp(prefix="bb_rx_"))
    try:
        ein, aus = tmp / "ein.json", tmp / "aus.json"
        ein.write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
        kw = _subprocess_kwargs()
        if os.name != "nt":
            kw["start_new_session"] = True
        try:
            proc = subprocess.Popen(_worker_befehl(ein, aus), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, **kw)
        except OSError as e:
            raise ArchiveError(SP.t('pk.050', e=e))
        try:
            proc.wait(timeout=zeit_s)
        except subprocess.TimeoutExpired:
            proc.kill()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            raise ArchiveError(SP.t('pk.051'))
        try:
            out = json.loads(aus.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise ArchiveError(SP.t('pk.052'))
        if "arch_fehler" in out:
            raise ArchiveError(out["arch_fehler"])
        if "fehler" in out:
            raise ArchiveError(SP.t('kn.rx_test_fehler', w=out["fehler"]))
        return out["ok"]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def regex_testen_sicher(muster, text, zeit_s=3.0):
    """Wie `regex_testen`, aber im Hilfsprozess mit Zeitlimit (für die Oberfläche)."""
    return regex_isoliert({"op": "test", "muster": muster, "text": text}, zeit_s)


class Rules:
    def __init__(self, data):
        self.rules = []
        for r in validate_rules(data)["regeln"]:
            terms, rx = _regel_kompilieren(r)
            self.rules.append((r, terms, rx))

    def suggest(self, text, filename="", quelle=""):
        """Vorschlag aus den Regeln. Eine Regel mit Herkunft (0.12.0) gilt nur, wenn `quelle` gleich ist; ohne Angabe von
        `quelle` trifft sie nie."""
        hay_raw = f"{filename}\n{text or ''}"
        hay = _fold(hay_raw)
        res = {"korrespondent": "", "typ": "", "tags": [], "regeln": []}
        for r, terms, rx in self.rules:
            if r.get("quelle") and r["quelle"] != quelle:
                continue
            hit = any(t.search(hay) for t in terms) or (rx is not None and rx.search(hay_raw))
            if not hit:
                continue
            res["regeln"].append(r["name"])
            if r["korrespondent"] and not res["korrespondent"]:
                res["korrespondent"] = r["korrespondent"]
            if r["typ"] and not res["typ"]:
                res["typ"] = r["typ"]
            for t in r["tags"]:
                if t.casefold() not in [x.casefold() for x in res["tags"]]:
                    res["tags"].append(t)
        return res


# ────────────────────────────────────────────────────────────────────────────
#  Dokumenttyp lernen (0.2.40)
# ────────────────────────────────────────────────────────────────────────────
#  Das Programm lernt aus den Dokumenten, die Sie selbst bestätigt haben (Typ gesetzt oder im Dokument gespeichert),
#  welche Wörter zu welchem Typ gehören (TF-IDF-Schwerpunktverfahren, Kosinus-Ähnlichkeit). Wie sicher eine Entscheidung ist,
#  zeigt der Abstand zwischen bester und zweitbester Wahl. Die Schwelle, ab der ein Typ automatisch gesetzt wird, bestimmt das
#  Programm selbst: zehnfache Kreuzvalidierung (jedes Dokument wird von einem Modell bewertet, das es nie gesehen hat) –
#  gewählt wird die niedrigste Schwelle, bei der die automatisch gesetzten Typen in dieser Prüfung mindestens
#  TYP_LERN_ZIEL richtig waren. Darunter wird nur vorgeschlagen. Regel-Typen gelten nur noch, wenn das Gelernte sie bestätigt.

TYP_LERN_TEXT_MIN = 40            # kürzerer erkannter Text zählt nicht als Lernmaterial
TYP_LERN_TEXT_MAX = 300_000       # höchstens so viele Zeichen je Dokument werden gelesen (wie bei den Regeln)
TYP_LERN_MIN_DOKUMENTE = 30       # darunter wird nichts gelernt: zu wenig Beispiele für eine verlässliche Schwelle
TYP_LERN_MIN_KLASSE = 3           # ein Typ zählt erst ab so vielen bestätigten Dokumenten als gelernt
TYP_LERN_MIN_TYPEN = 2            # mindestens so viele gelernte Typen
TYP_LERN_ZIEL = 0.95              # gewünschte Trefferquote der automatisch gesetzten Typen (in der Kreuzvalidierung)
TYP_LERN_MIN_SICHER = 10          # mindestens so viele Prüf-Dokumente müssen die Schwelle erreichen, sonst nur Vorschläge
TYP_LERN_FALTEN = 10
TYP_LERN_MIN_AEHNLICHKEIT = 0.05  # schwächere Ähnlichkeit wird weder vorgeschlagen noch zur Bestätigung einer Regel genutzt (reines Rauschen)
LERN_SOFORT_S = 0.5               # 1.14.0: dauert das Lernen höchstens so lange, geschieht es sofort, sonst im Hintergrund
LERN_ABSTAND = 20                 # … und dann frühestens nach dem 20-Fachen seiner Dauer erneut
LERN_WARTE_S = 0.4                # … so lange wartet die Oberfläche beim allerersten Mal auf Vorschläge
LERN_VORBEREITEN_AB = 1000        # … ab so vielen Dokumenten wird gleich nach dem Öffnen des Dokumentenordners gelernt
TYP_LERN_BEARBEITET_S = 5         # geaendert_am muss mehr als so viele Sekunden nach importiert_am liegen
_LERN_WORT_RE = re.compile(r"[^\W_]+")          # Buchstaben/Ziffern; „_“ trennt (Dateinamen wie scan_rechnung)


@functools.lru_cache(maxsize=300_000)
def _fold_gecacht(w):
    return _fold(w)


def _lern_woerter(text, dateiname=""):
    """Lernmerkmale eines Dokuments: gefaltete Wörter (3–30 Buchstaben) aus Dateiname (ohne Endung) und erkanntem Text."""
    hay = f"{Path(dateiname).stem if dateiname else ''}\n{(text or '')[:TYP_LERN_TEXT_MAX]}"
    out = set()
    for w in set(_LERN_WORT_RE.findall(hay)):
        f = _fold_gecacht(w)
        if f.isalpha() and 3 <= len(f) <= 30:
            out.add(f)
    return frozenset(out)


class _Schwerpunkt:
    """TF-IDF-Schwerpunktverfahren (Rocchio): jede Klasse ist der Mittelpunkt ihrer Dokumente, die Ähnlichkeit der Kosinus.
    Wörter, die im Lernmaterial nur in einem Dokument stehen, zählen nicht."""

    def fit(self, mengen, etiketten):
        n = len(mengen)
        df = collections.Counter()
        for m in mengen:
            df.update(m)
        self.idf = {t: math.log((n + 1) / (c + 1)) + 1.0 for t, c in df.items() if c >= 2}
        summen = collections.defaultdict(collections.Counter)
        for m, c in zip(mengen, etiketten):
            sm = summen[c]
            for t, x in self._vektor(m).items():
                sm[t] += x
        self.klassen = sorted(summen)
        self.index = collections.defaultdict(list)          # Wort -> [(Klassenindex, normiertes Gewicht)]
        for ci, c in enumerate(self.klassen):
            sm = summen[c]
            nr = math.sqrt(sum(x * x for x in sm.values())) or 1.0
            for t, x in sm.items():
                self.index[t].append((ci, x / nr))
        return self

    def _vektor(self, menge):
        v = {t: self.idf[t] for t in menge if t in self.idf}
        nr = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / nr for t, x in v.items()}

    def predict(self, menge):
        """[(Klasse, Ähnlichkeit 0–1), …], beste zuerst; leer, wenn kein einziges Wort des Dokuments bekannt ist."""
        v = self._vektor(menge)
        if not v:
            return []
        s = [0.0] * len(self.klassen)
        for t, x in v.items():
            for ci, w in self.index.get(t, ()):
                s[ci] += x * w
        return sorted(zip(self.klassen, s), key=lambda z: (-z[1], z[0]))


def _lern_abstand(pr):
    """Sicherheit einer Entscheidung: Abstand der besten zur zweitbesten Wahl (nichts bekannt = -1)."""
    if not pr:
        return -1.0
    return pr[0][1] - pr[1][1] if len(pr) > 1 else 1.0


def _lern_falten(ids, falten=TYP_LERN_FALTEN, seed=11):
    n = len(ids)
    k = max(2, min(falten, n // 3 if n >= 6 else 2))
    order = sorted(range(n), key=lambda i: str(ids[i]))
    random.Random(seed).shuffle(order)
    return k, {i: j % k for j, i in enumerate(order)}


def _lern_schwelle(zeilen, ziel=TYP_LERN_ZIEL, min_n=TYP_LERN_MIN_SICHER):
    """zeilen: [(Abstand, richtig)] aus der Kreuzvalidierung. Niedrigste Schwelle, ab der mindestens `ziel` richtig waren
    (und mindestens `min_n` Dokumente sie erreichen): (schwelle, erwartete Trefferquote, Anzahl) oder None."""
    z = sorted(zeilen, key=lambda t: -t[0])
    best, ok, n, i = None, 0, 0, 0
    while i < len(z):
        a = z[i][0]
        while i < len(z) and z[i][0] == a:          # gleiche Abstände immer gemeinsam: die Schwelle trennt scharf
            n += 1
            ok += 1 if z[i][1] else 0
            i += 1
        if a <= 0:
            break                                   # Abstand 0 = keine Aussage
        if n >= min_n and ok / n >= ziel:
            best = (a, ok / n, n)
    return best


class TypModell:
    """Gelerntes Typ-Modell. `bereit` False: zu wenig Lernmaterial (siehe `grund`); dann bleibt alles beim Alten."""

    def __init__(self):
        self.bereit = False
        self.grund = ""
        self.dokumente = 0
        self.anzahl = {}            # Schlüssel (kleingeschrieben) -> Anzahl Dokumente
        self.namen = {}             # Schlüssel -> meistgenutzte Schreibweise
        self.auto = False           # gibt es eine Schwelle für automatisches Setzen?
        self.schwelle = None
        self.erwartet = None        # Trefferquote der Dokumente oberhalb der Schwelle (Kreuzvalidierung)
        self.anteil = None          # Anteil der Dokumente oberhalb der Schwelle
        self.genauigkeit = None     # beste Wahl insgesamt (Kreuzvalidierung)
        self._sp = None

    @staticmethod
    def _key(typ):
        return str(typ or "").strip().casefold()

    @classmethod
    def trainieren(cls, beispiele):
        """beispiele: [(id, typ, text, dateiname)] – nur bestätigte Dokumente."""
        m = cls()
        ds, spelling = [], collections.defaultdict(collections.Counter)
        for did, typ, text, name in beispiele:
            typ = str(typ or "").strip()
            if not typ or len((text or "").strip()) < TYP_LERN_TEXT_MIN:
                continue
            k = cls._key(typ)
            spelling[k][typ] += 1
            ds.append((str(did), k, _lern_woerter(text, name)))
        m.dokumente = len(ds)
        for k, c in spelling.items():
            m.anzahl[k] = sum(c.values())
            m.namen[k] = sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        gelernt = [k for k, n in m.anzahl.items() if n >= TYP_LERN_MIN_KLASSE]
        if m.dokumente < TYP_LERN_MIN_DOKUMENTE:
            m.grund = SP.t('kn.lern.typ_material', min=TYP_LERN_MIN_DOKUMENTE, jetzt=m.dokumente)
            return m
        if len(gelernt) < TYP_LERN_MIN_TYPEN:
            m.grund = SP.t('kn.lern.typ_vielfalt', typen=TYP_LERN_MIN_TYPEN, min=TYP_LERN_MIN_KLASSE)
            return m
        k_falten, fold = _lern_falten([d[0] for d in ds])
        zeilen, treffer = [], 0
        for f in range(k_falten):
            train = [i for i in range(len(ds)) if fold[i] != f]
            test = [i for i in range(len(ds)) if fold[i] == f]
            sp = _Schwerpunkt().fit([ds[i][2] for i in train], [ds[i][1] for i in train])
            for i in test:
                pr = sp.predict(ds[i][2])
                ok = bool(pr) and pr[0][0] == ds[i][1]
                treffer += ok
                zeilen.append((_lern_abstand(pr), ok))
        m.genauigkeit = treffer / len(ds)
        best = _lern_schwelle(zeilen)
        if best:
            m.auto, m.schwelle, m.erwartet = True, best[0], best[1]
            m.anteil = best[2] / len(zeilen)
        else:
            m.grund = SP.t('kn.lern.typ_schwelle', prozent=round(TYP_LERN_ZIEL * 100))
        m._sp = _Schwerpunkt().fit([d[2] for d in ds], [d[1] for d in ds])
        m.bereit = True
        return m

    def vorhersage(self, text, dateiname=""):
        """[(Typ, Ähnlichkeit), …], beste zuerst; leer, wenn nichts zu sagen ist."""
        if not self.bereit:
            return []
        return [(self.namen[k], s) for k, s in self._sp.predict(_lern_woerter(text, dateiname))]

    def entscheide(self, text, dateiname="", regel_typ=""):
        """Entscheidung für ein Dokument. {"typ", "quelle": "gelernt"|"regel bestätigt"|"", "sicher", "abstand",
        "vorschlaege": [Typ…≤3], "regel_verworfen": Typ|""}. Ein Regel-Typ gilt nur, wenn die beste gelernte Wahl derselbe Typ ist."""
        res = {"typ": "", "quelle": "", "sicher": False, "abstand": None, "vorschlaege": [], "regel_verworfen": ""}
        pr = self.vorhersage(text, dateiname)
        if pr:
            res["abstand"] = round(_lern_abstand(pr), 4)
            res["vorschlaege"] = [n for n, s in pr[:3] if s >= TYP_LERN_MIN_AEHNLICHKEIT]
            top = pr[0][0]
            if self.auto and _lern_abstand(pr) >= self.schwelle:
                res.update(typ=top, quelle="gelernt", sicher=True)
            elif regel_typ and self._key(regel_typ) == self._key(top) and pr[0][1] >= TYP_LERN_MIN_AEHNLICHKEIT:
                res.update(typ=top, quelle="regel bestätigt")
        if regel_typ and self._key(regel_typ) != self._key(res["typ"]):
            res["regel_verworfen"] = regel_typ
        return res

    def status(self):
        typen = [{"typ": self.namen[k], "anzahl": n, "gelernt": n >= TYP_LERN_MIN_KLASSE}
                 for k, n in sorted(self.anzahl.items(), key=lambda kv: (-kv[1], self.namen[kv[0]].casefold()))]
        return {"bereit": self.bereit, "grund": self.grund, "dokumente": self.dokumente, "typen": typen,
                "auto": self.auto, "schwelle": None if self.schwelle is None else round(self.schwelle, 4),
                "erwartet": None if self.erwartet is None else round(self.erwartet, 4),
                "anteil": None if self.anteil is None else round(self.anteil, 4),
                "genauigkeit": None if self.genauigkeit is None else round(self.genauigkeit, 4),
                "ziel": TYP_LERN_ZIEL, "min_dokumente": TYP_LERN_MIN_DOKUMENTE}


# ────────────────────────────────────────────────────────────────────────────
#  Korrespondent über Namen und Kennzeichen erkennen (0.2.43)
# ────────────────────────────────────────────────────────────────────────────
#  Gemessen an einem echten Archiv (05./06.10.2026): Lernen taugt für den Korrespondenten nicht (64 %), aber der Name steht
#  meist im Dateinamen, im Titel oder im Kopf des Dokuments („… - DER SPIEGEL.pdf“, „ct.21 …“, „Rechnung, Stefan Haberl“).
#  Gesucht werden die Namen der bereits vergebenen Korrespondenten und ihre Kennzeichen (frei ergänzbar, z. B. „heise online“,
#  „ZEIT ONLINE“), als ganzes Wort, Groß-/Kleinschreibung und Umlaute egal. Stufen: 3 = Dateiname oder Titel, 2 = Kopf des
#  Textes (erste Zeilen), 1 = irgendwo im Text (zu unsicher: „Welt“, „Zeit“, „amazon“ stehen in vielen Artikeln).
#  Gesetzt wird nur, wenn genau EIN Korrespondent die höchste Stufe erreicht und diese mindestens 2 ist; sonst Vorschlag.
#  Eichung am echten Archiv: 60 richtig, 0 falsch, 16 bisher leere Dokumente zusätzlich (Stichproben alle richtig).
#  Zusätzlich prüft das Programm jeden Namen an den von Ihnen bestätigten Dokumenten: Wer dort oft danebenliegt
#  (mindestens KORR_PRUEF_MIN Treffer, weniger als KORR_PRUEF_ZIEL richtig), wird nur noch vorgeschlagen.

KORR_PLATZHALTER = frozenset({"divers", "diverse", "unbekannt", "sonstige", "sonstiges", "verschiedene", "verschieden",
                              "keiner", "keine", "kein", "n/a", "na", "-", "?", "x", "allgemein", "privat"})
KORR_KOPF_ZEILEN = 8              # „Kopf“ des Textes: so viele Zeilen …
KORR_KOPF_ZEICHEN = 400           # … höchstens so viele Zeichen
KORR_MIN_TEXT = 3                 # kürzere Namen (z. B. „ct“, „SZ“) nur im Dateinamen/Titel – im Text zu oft zufällig („5 ct“)
KORR_PRUEF_MIN = 3                # ab so vielen Treffern in bestätigten Dokumenten wird ein Name überprüft
KORR_PRUEF_ZIEL = 0.9             # darunter (Anteil richtig) setzt der Name nicht mehr selbst
KORR_KENNZEICHEN_MAX = 20         # Kennzeichen je Korrespondent


def korr_platzhalter(name):
    """True für Platzhalter wie „divers“ oder „Unbekannt“ – sie werden nie erkannt oder gesetzt."""
    return _fold(str(name or "")).strip() in KORR_PLATZHALTER


def _korr_muster(begriff):
    """Suchmuster für einen Namen/ein Kennzeichen: ganzes Wort bzw. ganze Wortfolge, gefaltet (Groß/klein, Umlaute egal)."""
    teile = re.findall(r"[^\W_]+", _fold(str(begriff or "")))
    if not teile:
        return None
    # Wortteile in Reihenfolge, dazwischen bis zu fünf Satz-/Leerzeichen: „Dr. Mustermann“ = „Dr Mustermann“ = „dr.-mustermann“
    return re.compile(r"(?<![^\W_])" + r"[\W_]{1,5}".join(re.escape(t) for t in teile) + r"(?![^\W_])")


def korr_kopf(text):
    zeilen = str(text or "").split("\n")[:KORR_KOPF_ZEILEN]
    return "\n".join(zeilen)[:KORR_KOPF_ZEICHEN]


def korr_heuhaufen(text, dateiname="", titel=""):
    """Gefaltete Suchbereiche eines Dokuments: (Dateiname+Titel, Kopf, ganzer Text)."""
    stem = Path(str(dateiname or "")).stem if dateiname else ""
    return (_fold(f"{stem}\n{titel or ''}"), _fold(korr_kopf(text)), _fold(str(text or "")[:TYP_LERN_TEXT_MAX]))


def _korr_stufe(muster, kurz, hay, wort=""):
    """wort (1.14.0): längstes Wort des Begriffs. Ohne dieses Wort kann das Muster nicht treffen; die einfache Suche danach ist
    um ein Vielfaches schneller als das Muster."""
    name_titel, kopf, text = hay
    if wort in name_titel and muster.search(name_titel):
        return 3
    if kurz:
        return 0
    if wort in kopf and muster.search(kopf):
        return 2
    if wort in text and muster.search(text):
        return 1
    return 0


class KorrErkennung:
    """Erkennung eines Korrespondenten aus Namen und Kennzeichen.
    eintraege: {Name: {"kennzeichen": [..], "nie_automatisch": bool}} – Namen ohne Konfiguration haben leere Kennzeichen."""

    def __init__(self, eintraege, unsicher=()):
        self.eintraege = {}
        for name, cfg in (eintraege or {}).items():
            name = str(name or "").strip()
            if not name or korr_platzhalter(name):
                continue
            cfg = cfg if isinstance(cfg, dict) else {}
            begriffe = [name] + [str(k).strip() for k in (cfg.get("kennzeichen") or []) if str(k).strip()]
            muster = []
            for b in dict.fromkeys(begriffe):
                rx = _korr_muster(b)
                if rx is not None:
                    kurz = len(re.sub(r"[\W_]", "", _fold(b))) < KORR_MIN_TEXT
                    muster.append((b, rx, kurz, max(re.findall(r"[^\W_]+", _fold(b)), key=len)))
            if muster:
                self.eintraege[name] = {"muster": muster, "nie": bool(cfg.get("nie_automatisch"))}
        self.unsicher = {str(u).casefold() for u in unsicher}

    def treffer(self, text, dateiname="", titel="", hay=None):
        """{Name: (Stufe, Begriff)} – je Name die höchste Stufe."""
        hay = hay or korr_heuhaufen(text, dateiname, titel)
        out = {}
        for name, e in self.eintraege.items():
            best = (0, "")
            for b, rx, kurz, wort in e["muster"]:
                s = _korr_stufe(rx, kurz, hay, wort)
                if s > best[0]:
                    best = (s, b)
                    if s == 3:
                        break
            if best[0]:
                out[name] = best
        return out

    def entscheide(self, text, dateiname="", titel="", hay=None):
        """{"korrespondent": Name|"", "sicher": bool, "grund": Text, "vorschlaege": [{"name","stufe","begriff","wo"}…≤3]}"""
        t = self.treffer(text, dateiname, titel, hay)
        rang = sorted(t.items(), key=lambda kv: (-kv[1][0], kv[0].casefold()))
        res = {"korrespondent": "", "sicher": False, "grund": "", "vorschlaege": [
            {"name": n, "stufe": s, "begriff": b, "wo": SP.t(f'kn.korr.stufe.{s}')} for n, (s, b) in rang[:3]]}
        if not rang:
            return res
        top = rang[0][1][0]
        beste = [n for n, (s, _b) in rang if s == top]
        if top < 2:
            res["grund"] = SP.t('kn.korr.nur_text')
        elif len(beste) > 1:
            res["grund"] = SP.t('kn.korr.gleich_stark', namen=", ".join(beste))
        elif self.eintraege[beste[0]]["nie"]:
            res["grund"] = SP.t('kn.korr.nie_auto', name=beste[0])
        elif beste[0].casefold() in self.unsicher:
            res["grund"] = SP.t('kn.korr.daneben', name=beste[0])
        else:
            res.update(korrespondent=beste[0], sicher=True, grund=SP.t('kn.korr.treffer', begriff=rang[0][1][1], wo=SP.t(f'kn.korr.stufe.{top}')))
        return res


def korr_pruefen(erkennung, dokumente):
    """Prüft jeden Namen an bestätigten Dokumenten. dokumente: [(soll_korrespondent, hay)] – soll darf ein Platzhalter
    sein (zählt als „anderer Korrespondent“). Rückgabe {Name: {"treffer", "richtig", "anteil"}} (nur Stufe ≥ 2)."""
    stat = {n: {"treffer": 0, "richtig": 0} for n in erkennung.eintraege}
    for soll, hay in dokumente:
        for n, (s, _b) in erkennung.treffer("", hay=hay).items():
            if s >= 2:
                stat[n]["treffer"] += 1
                stat[n]["richtig"] += 1 if str(soll).casefold() == n.casefold() else 0
    for v in stat.values():
        v["anteil"] = round(v["richtig"] / v["treffer"], 4) if v["treffer"] else None
    return stat


class KorrPruefung:
    """1.14.0: Ergebnis wie `korr_pruefen`, aber mit Gedächtnis: Nach einem Import oder Speichern werden nur geänderte Dokumente
    gelesen und nur neue Namen an allen Dokumenten geprüft. Vorher lief bei jedem Import alles von vorn (Bremse bei großen
    Beständen)."""

    def __init__(self):
        self.dok: dict[str, tuple] = {}       # ID -> (Schlüssel, bestätigter Korrespondent oder None = zählt nicht, Suchbereiche)
        self.treffer: dict[str, tuple] = {}   # Name -> (Begriffe, IDs mit Stufe ≥ 2)
        self.gelesen = 0                      # beim letzten Lauf gelesene Dokumente

    def pruefen(self, erkennung, belege, lesen):
        """belege: [(ID, …)] – das ganze Tupel ist der Schlüssel; lesen(Beleg) -> (Korrespondent|None, Suchbereiche) oder None
        (nicht lesbar: zählt nicht und wird beim nächsten Mal erneut versucht)."""
        neu, anders = {}, []
        self.gelesen = 0
        for b in belege:
            alt = self.dok.get(b[0])
            if alt is not None and alt[0] == b:
                neu[b[0]] = alt
                continue
            self.gelesen += 1
            erg = lesen(b)
            if erg is not None:
                neu[b[0]] = (b, *erg)
                anders.append(b[0])
        weg = {i for i in self.dok if i not in neu}.union(anders)
        self.dok = neu
        treffer, stat = {}, {}
        for name, e in erkennung.eintraege.items():
            begriffe = tuple(m[0] for m in e["muster"])
            alt = self.treffer.get(name)
            bekannt = alt is not None and alt[0] == begriffe
            ids = alt[1] - weg if bekannt else set()
            for i in (anders if bekannt else neu):
                _b, soll, hay = neu[i]
                if soll is not None and any(_korr_stufe(rx, kurz, hay, wort) >= 2 for _t, rx, kurz, wort in e["muster"]):
                    ids.add(i)
            treffer[name] = (begriffe, ids)
            richtig = sum(1 for i in ids if str(neu[i][1]).casefold() == name.casefold())
            stat[name] = {"treffer": len(ids), "richtig": richtig, "anteil": round(richtig / len(ids), 4) if ids else None}
        self.treffer = treffer
        return stat


def korr_konfig_pruefen(data, code="de"):
    """Prüft/normalisiert konfig/korrespondenten.json. Wirft ArchiveError bei Fehlern."""
    if not isinstance(data, dict) or not isinstance(data.get("korrespondenten"), list):
        raise ArchiveError(SP.t('pk.053'))
    out, seen = [], set()
    for i, e in enumerate(data["korrespondenten"], 1):
        if not isinstance(e, dict):
            raise ArchiveError(SP.t('pk.054', i=i))
        name = str(e.get("name") or "").strip()[:80]
        if not name:
            raise ArchiveError(f"Korrespondent {i}: Name fehlt.")
        if name.casefold() in seen:
            raise ArchiveError(SP.t('pk.055', name=name))
        seen.add(name.casefold())
        roh = e.get("kennzeichen") or []
        if isinstance(roh, str):
            roh = re.split(r"[\n;]", roh)
        kz, kseen = [], set()
        for k in roh:
            k = re.sub(r"\s+", " ", str(k)).strip()[:60]
            if not k or k.casefold() in kseen or k.casefold() == name.casefold():
                continue
            if _korr_muster(k) is None:
                raise ArchiveError(SP.t('pk.056', k=k, name=name))
            kseen.add(k.casefold())
            kz.append(k)
        if len(kz) > KORR_KENNZEICHEN_MAX:
            raise ArchiveError(SP.t('pk.057', korr_kennzeichen_max=KORR_KENNZEICHEN_MAX, name=name))
        nie = bool(e.get("nie_automatisch"))
        if kz or nie:                                 # nur Einträge mit Inhalt speichern
            out.append({"name": name, "kennzeichen": kz, "nie_automatisch": nie})
    return {"format": 1, "hinweis": SP.t_in(code, "ordner.hinweis.korrespondenten"),
            "korrespondenten": out}


# ────────────────────────────────────────────────────────────────────────────
#  Themen vorschlagen (0.2.43) – gelernt, nur Vorschlag
# ────────────────────────────────────────────────────────────────────────────
#  Gleiches Verfahren wie beim Typ (TF-IDF-Schwerpunkt), aber ein Dokument kann mehrere Themen haben: es zählt für jedes
#  seiner Themen. Gemessen an einem echten Archiv (rund 200 Dokumente mit Themen, Kreuzvalidierung): beste Wahl 68 %, mindestens
#  ein richtiges Thema unter den ersten drei 81 % – gut genug für Vorschläge, nicht zum selbst Setzen.

THEMEN_LERN_MIN_DOKUMENTE = 20
THEMEN_LERN_MIN_KLASSE = 3
THEMEN_LERN_MIN_THEMEN = 2
THEMEN_VORSCHLAEGE = 3
# 0.10.17: Muster-Themen für einen neuen Dokumentenordner (Verwalten → Themen: jederzeit ergänzen, umbenennen, entfernen;
# „Muster-Themen ergänzen“ holt fehlende nach, nimmt nie etwas weg)
THEMEN_MUSTER = ["Bank & Geldanlage", "Steuer", "Versicherung", "Rente", "Recht", "Gesundheit", "Haus & Grundstück",
                 "Heizung & Energie", "Auto & Fahrrad", "Kinder & Schule", "Alter & Pflege", "Persönliche Dokumente",
                 "Computer & Internet", "Handy", "Geräte & Anleitungen", "Garten", "Urlaub", "Verein & Ehrenamt",
                 "Ernährung & Rezepte", "Hobby", "Politik & Gesellschaft"]
THEMEN_MIN_AEHNLICHKEIT = 0.10    # gemessen: darunter waren nur 15 % der Vorschläge richtig (darüber 21–100 %)


class ThemenModell:
    def __init__(self):
        self.bereit = False
        self.grund = ""
        self.dokumente = 0
        self.anzahl = {}
        self._sp = None

    @classmethod
    def trainieren(cls, beispiele, themen):
        """beispiele: [(id, tags, text, dateiname)]; themen: Liste der Themen (nur diese Tags zählen)."""
        m = cls()
        th = {t.casefold(): t for t in themen}
        mengen, etiketten = [], []
        for _did, tags, text, name in beispiele:
            eig = list(dict.fromkeys(th[t.casefold()] for t in (tags or []) if isinstance(t, str) and t.casefold() in th))
            if not eig or len((text or "").strip()) < TYP_LERN_TEXT_MIN:
                continue
            m.dokumente += 1
            w = _lern_woerter(text, name)
            for t in eig:
                mengen.append(w)
                etiketten.append(t)
                m.anzahl[t] = m.anzahl.get(t, 0) + 1
        gelernt = [t for t, n in m.anzahl.items() if n >= THEMEN_LERN_MIN_KLASSE]
        if not themen:
            m.grund = SP.t('kn.lern.thema_keine_liste')
        elif m.dokumente < THEMEN_LERN_MIN_DOKUMENTE:
            m.grund = SP.t('kn.lern.thema_material', min=THEMEN_LERN_MIN_DOKUMENTE, jetzt=m.dokumente)
        elif len(gelernt) < THEMEN_LERN_MIN_THEMEN:
            m.grund = SP.t('kn.lern.thema_vielfalt', themen=THEMEN_LERN_MIN_THEMEN, min=THEMEN_LERN_MIN_KLASSE)
        else:
            keep = [i for i, t in enumerate(etiketten) if m.anzahl[t] >= THEMEN_LERN_MIN_KLASSE]
            m._sp = _Schwerpunkt().fit([mengen[i] for i in keep], [etiketten[i] for i in keep])
            m.bereit = True
        return m

    def vorschlaege(self, text, dateiname="", vorhanden=(), n=THEMEN_VORSCHLAEGE):
        """[{"thema", "aehnlichkeit"}…≤n] ohne bereits gesetzte Themen; leer ohne Lernmaterial."""
        if not self.bereit:
            return []
        have = {str(t).casefold() for t in vorhanden}
        pr = self._sp.predict(_lern_woerter(text, dateiname))
        if not pr:
            return []
        beste = pr[0][1]
        out = []
        for t, s in pr:
            if t.casefold() in have:
                continue
            if s < THEMEN_MIN_AEHNLICHKEIT or (out and s < 0.5 * beste):
                break
            out.append({"thema": t, "aehnlichkeit": round(s, 4)})
            if len(out) >= n:
                break
        return out


# ────────────────────────────────────────────────────────────────────────────
#  Betrag und Fälligkeit beim Import vorbelegen (0.2.43)
# ────────────────────────────────────────────────────────────────────────────
#  Nur bei Rechnungen/Mahnungen und nur bei eindeutigem Ergebnis; das Dokument trägt dann die Marke „automatisch“, bis Sie
#  es speichern. Eichung am echten Archiv (26 Rechnungen): die Regel greift bei 14, bei allen 7 davon mit von Ihnen
#  eingetragenem Betrag stimmte er; bei der einzigen Rechnung mit falschem Vorschlag (Punkte 54) greift sie nicht.
VORBELEGEN_TYPEN = ("rechnung", "mahnung")      # Typ enthält eines dieser Wörter
VORBELEGEN_BETRAG_PUNKTE = 100                   # bester Betragsvorschlag mindestens so viele Punkte …
VORBELEGEN_BETRAG_ABSTAND = 25                   # … und so viele Punkte vor dem zweitbesten
VORBELEGEN_FAELLIG_PUNKTE = 90                   # Fälligkeit nur mit klarer Angabe („zahlbar bis …“), nicht hergeleitet


def vorbelegen_typ_passt(typ):
    t = _fold(str(typ or ""))
    return any(w in t for w in VORBELEGEN_TYPEN)


def betrag_eindeutig(vorschlaege):
    """Der beste Betragsvorschlag, wenn er eindeutig ist (sonst None)."""
    if not vorschlaege:
        return None
    a = vorschlaege[0]
    if a["wert"] <= 0 or a["punkte"] < VORBELEGEN_BETRAG_PUNKTE:
        return None
    if len(vorschlaege) > 1 and vorschlaege[1]["punkte"] > a["punkte"] - VORBELEGEN_BETRAG_ABSTAND:
        return None
    return a


def faelligkeit_eindeutig(vorschlaege, heute):
    """Die beste Fälligkeit, wenn sie ausdrücklich im Text steht und nicht schon vorbei ist (sonst None) – bei alten
    Rechnungen würde eine vergangene Fälligkeit sonst als „überfällig“ gemeldet."""
    if not vorschlaege:
        return None
    a = vorschlaege[0]
    if a.get("hergeleitet") or a["punkte"] < VORBELEGEN_FAELLIG_PUNKTE:
        return None
    if len(vorschlaege) > 1 and vorschlaege[1]["punkte"] >= a["punkte"] and vorschlaege[1]["wert"] != a["wert"]:
        return None
    if a["wert"] < heute.isoformat():
        return None
    return a


# ────────────────────────────────────────────────────────────────────────────
#  Texterkennung (Tesseract)
# ────────────────────────────────────────────────────────────────────────────

def _subprocess_kwargs():
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
    return kw


def systembefehl(name):
    """0.14.3 (Review C4, F2): Windows-Systemprogramm mit vollem Pfad (…\\System32\\<name>). Ohne Pfad sucht Windows zuerst
    im Ordner der EXE und im aktuellen Ordner – liegt die EXE z. B. in „Downloads“, könnte dort eine gleichnamige fremde
    Datei starten. Außerhalb von Windows: der Name unverändert."""
    if os.name != "nt":
        return name
    return ntpath.join(os.environ.get("SystemRoot") or r"C:\Windows", "System32", name)


def programm_suchen(name):
    """0.14.3 (Review C4, F2): Ersatz für shutil.which – sucht nur in den absoluten Ordnern aus PATH, nie im aktuellen
    Ordner (shutil.which nimmt ihn unter Windows standardmäßig hinzu). Rückgabe: Pfad oder None."""
    endungen = [""]
    if os.name == "nt":
        endungen = [e for e in (os.environ.get("PATHEXT") or ".COM;.EXE;.BAT;.CMD").lower().split(";") if e]
        if Path(name).suffix.lower() in endungen:
            endungen = [""]
    for eintrag in (os.environ.get("PATH") or "").split(os.pathsep):
        ordner = eintrag.strip().strip('"')
        if not ordner or not os.path.isabs(ordner):
            continue
        for e in endungen:
            p = os.path.join(ordner, name + e)
            try:
                if os.path.isfile(p) and (os.name == "nt" or os.access(p, os.X_OK)):
                    return p
            except OSError:
                continue
    return None


def find_libreoffice(custom=""):
    """Pfad zu soffice(.exe) oder None. Gesucht wird bei jedem Aufruf neu (Nachinstallation ohne Neustart)."""
    cands = []
    if custom:
        cands.append(custom)
    ad = app_dir()
    for sub in ("LibreOffice", "libreoffice"):
        for name in ("soffice.exe", "soffice"):
            cands.append(ad / sub / "program" / name)
    for name in ("soffice", "libreoffice"):
        w = programm_suchen(name)
        if w:
            cands.append(w)
    if os.name == "nt":
        for env in ("ProgramFiles", "ProgramFiles(x86)"):
            base = os.environ.get(env)
            if base:
                cands.append(Path(base) / "LibreOffice" / "program" / "soffice.exe")
        la = os.environ.get("LOCALAPPDATA")
        if la:
            cands.append(Path(la) / "Programs" / "LibreOffice" / "program" / "soffice.exe")
    for c in cands:
        try:
            if c and Path(c).is_file():
                return str(c)
        except OSError:
            continue
    return None


# ────────────────────────────────────────────────────────────────────────────
#  PDF/A mit Ghostscript (0.9.0)
# ────────────────────────────────────────────────────────────────────────────
#  Ghostscript ist eine eigene Installation (AGPL, wird nicht mitgeliefert) und wird wie LibreOffice gesucht. Die Archiv-
#  PDF eines Dokuments wird in PDF/A-2b umgewandelt; das Original im Ordner „originale“ bleibt unberührt. Das Ergebnis wird
#  nur übernommen, wenn die eigenen Prüfungen bestehen (Seitenzahl, Text, Kennzeichnung, Farbprofil, eingebettete Schriften).
#  Es ist KEINE Prüfung mit einem PDF/A-Validator (z. B. veraPDF) und keine revisionssichere Archivierung.
LINK_GHOSTSCRIPT_SEITE = "https://ghostscript.com/releases/gsdnld.html"
GS_MINDEST = "10.08.0"          # 0.9.9: bis 0.9.8 „10.05.0“; ältere Fassungen haben bekannte Sicherheitslücken beim Öffnen
                                # präparierter PDFs (Artifex-CVE-Liste: Fixes in 10.06.0 und 10.08.0; Quelle im CHANGELOG 0.9.9)
                                # 0.10.31: CVE-2026-101258 (-dSAFER-Umgehung, PostScript): bestätigt betroffen 10.00.0–10.07.1; Debian-Tracker (08.11.2026) nennt
                                # die Korrekturen (Ghostscript-Bugs 709461 und 709462) im Quelltext von ghostpdl-10.08.0; die Artifex-CVE-Liste führt die Kennung nicht,
                                # Quelltext nicht selbst geprüft. Vorabfassung 10.08.0rc1 meldet dieselbe Nummer (bei CVE-2026-39919 noch verwundbar). Früher: „erst 10.09.0“, unbelegt.
GS_TIMEOUT_S = 300
PDFA_TEXT_MIN_ANTEIL = 0.8      # so viel vom bisherigen Text muss in der umgewandelten PDF noch stehen
PDFA_STUFE = "2b"
_PDFA_NAMEN = ("gswin64c.exe", "gswin32c.exe", "gs")


def _gs_ordner_version(pfad):
    """„…\\gs10.06.0\\bin\\gswin64c.exe“ → (10, 6, 0); sonst (0,)."""
    m = re.search(r"gs(\d+(?:\.\d+)*)", Path(pfad).parent.parent.name)
    return tuple(int(x) for x in m.group(1).split(".")) if m else (0,)


def _windows():
    return os.name == "nt"


def _ist_pe(pfad):
    """Hat die Datei den Kopf eines Windows-Programms (MZ, dann PE-Kennung an der im Kopf genannten Stelle)?"""
    try:
        with open(pfad, "rb") as f:
            kopf = f.read(64)
            if len(kopf) < 64 or kopf[:2] != b"MZ":
                return False
            stelle = int.from_bytes(kopf[60:64], "little")
            if stelle < 64 or stelle > 16 * 1024 * 1024:
                return False
            f.seek(stelle)
            return f.read(4) == b"PE\0\0"
    except OSError:
        return False


def gs_startbar(gs):
    """0.9.12: Darf diese Ghostscript-Datei gestartet werden? Unter Windows nur, wenn eine .exe einen gültigen Programmkopf
    hat: Eine beschädigte oder nur benannte .exe (z. B. Inhalt „x“) löst sonst Windows' Meldung „Nicht unterstützte
    16 Bit-Anwendung“ aus, die sich nicht abfangen lässt. Andere Dateitypen (.bat, Skripte) entscheidet Windows selbst."""
    if not _windows() or Path(str(gs)).suffix.lower() != ".exe":
        return True
    return _ist_pe(gs)


def find_ghostscript(custom=""):
    """Pfad zur Ghostscript-Konsolenfassung (gswin64c.exe / gswin32c.exe / gs) oder None. Gesucht wird bei jedem Aufruf neu
    (Nachinstallation ohne Neustart): Einstellung, Ordner „Ghostscript“ neben dem Programm, Suchpfad, Standardorte."""
    cands = []
    if custom:
        cands.append(custom)
    ad = app_dir()
    for sub in ("Ghostscript", "ghostscript"):
        for name in _PDFA_NAMEN:
            cands.append(ad / sub / "bin" / name)
            cands.append(ad / sub / name)
    for name in ("gswin64c", "gswin32c", "gs"):
        w = programm_suchen(name)
        if w:
            cands.append(w)
    if os.name == "nt":
        wurzeln = []
        for env in ("ProgramFiles", "ProgramFiles(x86)"):
            if os.environ.get(env):
                wurzeln.append(Path(os.environ[env]))
        if os.environ.get("LOCALAPPDATA"):
            wurzeln.append(Path(os.environ["LOCALAPPDATA"]) / "Programs")
        gefunden = []
        for w in wurzeln:
            try:
                gefunden += [x for pat in ("gswin64c.exe", "gswin32c.exe") for x in (w / "gs").glob("gs*/bin/" + pat)]
            except OSError:
                pass
        cands += sorted(gefunden, key=lambda x: (_gs_ordner_version(x), x.name.startswith("gswin64")), reverse=True)
    taugliche: list[str] = []                                       # 0.14.4: eigener Name (mypy: Liste oben enthält Path)
    for c in cands:
        try:
            if c and Path(c).is_file() and gs_startbar(c):          # 0.9.12: ungültige .exe zählt als nicht vorhanden
                taugliche.append(str(c))
        except OSError:
            continue
    return waehle_ghostscript(taugliche, gs_version)


def waehle_ghostscript(kandidaten, version_von):
    """0.9.9: Aus den gefundenen Ghostscript-Dateien (in der Suchreihenfolge) die erste mit tauglicher Fassung wählen.
    Bis 0.9.8 galt der erste Treffer: Ein alter Eintrag im Suchpfad oder in den Einstellungen verdeckte dann eine frisch
    installierte neue Fassung, und die „Aktualisieren“-Schaltfläche änderte nichts.
    - Ein einziger Treffer: wird ohne Versionsabfrage zurückgegeben (nichts zu wählen).
    - Unbekannte Fassung (Abfrage scheitert) gilt wie bisher als tauglich: kein Fehlalarm.
    - Ist keine Fassung tauglich: die neueste, damit die Oberfläche „Version X ist zu alt“ statt „nicht gefunden“ sagt."""
    eindeutig = []
    gesehen = set()
    for k in kandidaten:
        schluessel = os.path.normcase(os.path.abspath(str(k)))
        if schluessel not in gesehen:
            gesehen.add(schluessel)
            eindeutig.append(str(k))
    if not eindeutig:
        return None
    if len(eindeutig) == 1:
        return eindeutig[0]
    versionen = [(k, version_von(k)) for k in eindeutig]
    for k, v in versionen:
        if not gs_zu_alt(v, k):
            return k
    return max(versionen, key=lambda kv: version_tupel(kv[1]))[0]


def gs_version(gs):
    """Versionsangabe von Ghostscript („10.06.0“) oder None."""
    if not gs_startbar(gs):
        return None
    try:
        r = subprocess.run([str(gs), "--version"], capture_output=True, timeout=20, stdin=subprocess.DEVNULL,
                           **_subprocess_kwargs())
        t = (r.stdout or b"").decode("ascii", "replace").strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return t if re.fullmatch(r"\d+\.\d+(?:\.\d+)?", t) else None


# 0.14.3 (Review C4, F4): LibreOffice und Tesseract – Fassung erkennen und „veraltet“ melden (nur melden, nie sperren).
# LibreOffice pflegt zwei Zweige; Mindeststand je Zweig laut https://www.libreoffice.org/security/ (15.11.2026:
# CVE-2026-76181, behoben in 26.2.6 und 26.8.1). 1.0.1: Advisories vom 16.11.2026 (19 Lücken, u. a. CVE-2026-104007 und
# CVE-2026-104692, Codeausführung über JDBC/HSQLDB) sind erst in 26.2.7 bzw. 26.8.2 behoben. Ältere Zweige als
# LO_AELTESTER_ZWEIG gelten immer als veraltet. 1.0.2: Advisory vom 30.11.2026 (CVE-2026-126796, eingebettete Datenbank wird als
# vertrauenswürdig registriert) ist im Zweig 26.8 erst in 26.8.3 behoben; für 26.2 nennt die Seite keine weitere Fassung.
LO_MINDEST = {"26.2": "26.2.7", "26.8": "26.8.3"}
LO_AELTESTER_ZWEIG = (26, 2)
TESS_MINDEST = "5.0.0"            # Hauptversion 5 ist seit 2021 die aktuelle; 4.x und älter gelten als veraltet
_LO_VERSIONEN: dict = {}          # (Pfad, Änderungszeit) → Fassung; soffice --version dauert einige Sekunden


# 1.12.0: Die .deb legt das Programm in einen festen Ordner. Daran erkennt es, dass Pakete und Zusatzprogramme von der
# Paketverwaltung kommen (kein pip, keine Windows-Downloads, neue Fassung als .deb).
SYSTEMPAKET_ORDNER = "/usr/lib/babierlos"


def ist_linux():
    return os.name != "nt"


def ist_systempaket(ordner=None):
    o = Path(ordner) if ordner is not None else Path(__file__).resolve().parent
    return ist_linux() and o.as_posix() == SYSTEMPAKET_ORDNER


def mb_text(byte):
    """Ganze Megabyte mit dem Tausenderzeichen des eingestellten Zahlenformats (de „1.500“, sonst „1,500“)."""
    s = f"{byte / 1e6:,.0f}"
    return s.replace(",", ".") if SP.aktives_format() == "de" else s


def lo_zu_alt(version):
    t = version_tupel(version)
    if len(t) < 2:
        return False
    if (t[0], t[1]) < LO_AELTESTER_ZWEIG:
        return True
    mindest = LO_MINDEST.get(f"{t[0]}.{t[1]}")
    return bool(mindest) and t < version_tupel(mindest)


def lo_mindest_text(version):
    """„26.2.7“ für den Zweig der Fassung, sonst die Mindeststände aller Zweige („26.2.7 oder 26.8.3“)."""
    t = version_tupel(version)
    if len(t) >= 2 and f"{t[0]}.{t[1]}" in LO_MINDEST:
        return LO_MINDEST[f"{t[0]}.{t[1]}"]
    return SP.t("lo.oder").join(LO_MINDEST.values())


def lo_version(soffice):
    """Fassung von LibreOffice („26.2.5“) oder None. Zuerst aus program/version.ini (Windows) bzw. versionrc, sonst über
    `soffice --version` (Windows: soffice.com, das in die Konsole schreibt). Ergebnis je Datei zwischengespeichert."""
    try:
        p = Path(str(soffice))
        schluessel = (str(p), p.stat().st_mtime)
    except (OSError, ValueError):
        return None
    if schluessel in _LO_VERSIONEN:
        return _LO_VERSIONEN[schluessel]
    v = None
    for name in ("version.ini", "versionrc"):
        try:
            text = (p.parent / name).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        m = re.search(r"^MsiProductVersion=(\d+\.\d+\.\d+)", text, re.MULTILINE)
        if m:
            v = m.group(1)
            break
    if v is None:
        exe = p.with_name("soffice.com") if os.name == "nt" and p.with_name("soffice.com").is_file() else p
        try:
            r = subprocess.run([str(exe), "--version"], capture_output=True, timeout=30, stdin=subprocess.DEVNULL,
                               check=False, **_subprocess_kwargs())
            m = re.search(r"LibreOffice\s+(\d+\.\d+\.\d+)", (r.stdout or b"").decode("utf-8", "replace"))
            v = m.group(1) if m else None
        except (OSError, subprocess.SubprocessError):
            v = None
    _LO_VERSIONEN[schluessel] = v
    return v


def tess_fassung(text):
    """„tesseract v5.5.0.20241111“ → „5.5.0“; sonst ""."""
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", str(text or ""))
    return ".".join(m.groups()) if m else ""


def tess_zu_alt(text):
    f = tess_fassung(text)
    return bool(f) and version_tupel(f) < version_tupel(TESS_MINDEST)


# 1.4.0 (Linux): Debian behebt Sicherheitslücken in der alten Fassung, ohne die Versionsnummer zu ändern. Darum gilt Ghostscript dort
# nicht als zu alt, wenn das Debian-Paket aktuell ist – ohne dass jemand eine Liste pflegen muss: Debian selbst sagt über seine
# Paketquellen („apt-cache policy“), ob eine neuere Paketfassung bereitsteht. Bedingungen (alle zusammen, sonst bleibt die Sperre):
#  - Debian ab Ausgabe 13 (/etc/os-release), die Datei gs liegt unter /usr/bin oder /bin (Systempaket, nicht selbst gebaut);
#  - das Paket ist installiert und gehört zur gemeldeten Fassung (Paketstand beginnt mit der Nummer, die gs meldet);
#  - der Paketstand ist mindestens der bekannte Stand mit den Korrekturen (Debian-Tracker, DSA-6550-1, 10.12.2026: trixie behebt
#    CVE-2026-101258 und CVE-2026-103226 in 10.05.1~dfsg-1+deb13u3) – Untergrenze gegen eine veraltete Paketliste;
#  - installiert == Kandidat: Debian bietet nichts Neueres an, und die Paketliste ist höchstens 7 Tage alt (sonst unbestätigt).
GS_DEBIAN_AB = 13
GS_DEBIAN_UNTERGRENZE = "10.05.1~dfsg-1+deb13u3"
GS_DEBIAN_LISTE_MAX_TAGE = 7
_GS_APT_CACHE = {"zeit": 0.0, "wert": None}
_APT_STEMPEL = ("/var/lib/apt/periodic/update-success-stamp", "/var/lib/apt/lists")


def _debian_ausgabe():
    """Hauptnummer von Debian als Zahl (13 für Debian 13), sonst None (auch auf Ubuntu, Mint usw.: dort gilt die Ausnahme nicht)."""
    try:
        with open("/etc/os-release", encoding="utf-8") as f:
            werte = dict(z.strip().split("=", 1) for z in f if "=" in z)
    except OSError:
        return None
    if werte.get("ID", "").strip('"') != "debian":
        return None
    m = re.match(r"\d+", werte.get("VERSION_ID", "").strip('"'))
    return int(m.group()) if m else None


def _apt_liste_frisch():
    """True, wenn die Paketliste in den letzten GS_DEBIAN_LISTE_MAX_TAGE Tagen aktualisiert wurde."""
    for pfad in _APT_STEMPEL:
        try:
            if time.time() - os.path.getmtime(pfad) <= GS_DEBIAN_LISTE_MAX_TAGE * 86400:
                return True
        except OSError:
            continue
    return False


def _apt_ghostscript_stand():
    """(installiert, Kandidat) des Pakets „ghostscript“ laut apt-cache policy, oder None. 5 Minuten zwischengespeichert."""
    if time.time() - _GS_APT_CACHE["zeit"] < 300:
        return _GS_APT_CACHE["wert"]
    wert = None
    try:
        r = subprocess.run(["apt-cache", "policy", "ghostscript"], capture_output=True, timeout=15, stdin=subprocess.DEVNULL,
                           env={**os.environ, "LC_ALL": "C"})
        t = (r.stdout or b"").decode("utf-8", "replace")
        mi = re.search(r"^\s*Installed:\s*(\S+)", t, re.M)
        mc = re.search(r"^\s*Candidate:\s*(\S+)", t, re.M)
        if r.returncode == 0 and mi and mc and "(none)" not in (mi.group(1), mc.group(1)):
            wert = (mi.group(1), mc.group(1))
    except (OSError, subprocess.SubprocessError):
        wert = None
    _GS_APT_CACHE.update(zeit=time.time(), wert=wert)
    return wert


def _dpkg_mindestens(stand, mindest):
    try:
        return subprocess.run(["dpkg", "--compare-versions", stand, "ge", mindest], timeout=10,
                              stdin=subprocess.DEVNULL, capture_output=True).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def gs_debian_gepatcht(version, gs):
    """True nur, wenn alle Bedingungen von oben zutreffen. Jede Unsicherheit ergibt False (Sperre bleibt)."""
    if os.name == "nt" or not gs or not version:
        return False
    ausgabe = _debian_ausgabe()
    if not ausgabe or ausgabe < GS_DEBIAN_AB:
        return False
    try:
        pfad = os.path.realpath(str(gs))
    except OSError:
        return False
    if not pfad.startswith(("/usr/bin/", "/bin/")):
        return False
    stand = _apt_ghostscript_stand()
    if not stand:
        return False
    installiert, kandidat = stand
    if not re.match(re.escape(version) + r"(?![\d.])", installiert):          # Paket gehört nicht zur gemeldeten Fassung
        return False
    if installiert != kandidat or not _apt_liste_frisch():
        return False
    return _dpkg_mindestens(installiert, GS_DEBIAN_UNTERGRENZE)


def gs_zu_alt(version, gs=None):
    """gs (Pfad der Datei) ist nur für die Debian-Ausnahme nötig; ohne ihn gilt allein die Versionsnummer."""
    if not (bool(version) and version_tupel(version) < version_tupel(GS_MINDEST)):
        return False
    return not gs_debian_gepatcht(version, gs)


def gs_zu_alt_text(version, mit_weg=True):
    """0.9.9: Der eine Text für Sperre, Meldungen und Oberfläche – erklärt, warum die Aktualisierung wichtig ist.
    mit_weg=False lässt den letzten Satz (wo man aktualisiert) weg: Die Oberfläche zeigt dort selbst den Knopf."""
    text = SP.t('kn.gs.alt', version=version, mindest=GS_MINDEST)
    if mit_weg:
        if os.name == "nt":
            text += " " + SP.t('kn.gs.weg_windows')
        else:                                           # 1.4.0 (Linux): dort gibt es keinen Installer im Programm
            text += " " + SP.t('kn.gs.weg_linux')
    if os.name != "nt":
        # Debian-Sicherheitstracker (10.12.2026): trixie behebt CVE-2026-101258 und CVE-2026-103226 in 10.05.1~dfsg-1+deb13u3
        # (DSA-6550-1), ohne die Versionsnummer zu ändern. Seit 1.4.0 prüft das Programm unter Debian den Paketstand (gs_debian_gepatcht).
        text += " " + SP.t('kn.gs.hinweis_linux')
    return text


_UNGEPRUEFT = object()


def gs_sperre_grund(gs, version=_UNGEPRUEFT):
    """0.9.9: None, wenn mit diesem Ghostscript umgewandelt werden darf; sonst der erklärende Text. Eine nicht lesbare
    Fassung sperrt nicht (wie bisher: kein Fehlalarm). Jeder Weg zur Umwandlung läuft über pdfa_umwandeln und damit hierher –
    bis 0.9.8 prüfte nur die Oberfläche, Import und Eingangsordner nicht."""
    v = gs_version(gs) if version is _UNGEPRUEFT else version
    return gs_zu_alt_text(v) if gs_zu_alt(v, gs) else None


def _gs_icc(gs):
    """sRGB-Farbprofil von Ghostscript (liegt bei jeder Installation im Ordner „iccprofiles“) oder None."""
    g = Path(gs).resolve()
    wurzeln = [g.parent.parent, g.parent]
    try:
        wurzeln += list(Path("/usr/share/ghostscript").glob("*"))
    except OSError:
        pass
    wurzeln.append(Path("/usr/share/color/icc/ghostscript"))
    for w in wurzeln:
        for sub in ("iccprofiles", "."):
            for name in ("srgb.icc", "default_rgb.icc"):
                f = w / sub / name
                try:
                    if f.is_file():
                        return f
                except OSError:
                    continue
    return None


def _ps_text(s):
    return "(" + str(s).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ")"


def pdfa_hindernis(pdf):
    """Grund, warum eine PDF nicht umgewandelt wird (sonst None): verschlüsselt oder mit eingebetteten Dateien (z. B. der
    XML-Anhang einer E-Rechnung – PDF/A-2 erlaubt nur PDF/A-Anhänge, der Anhang ginge verloren)."""
    try:
        from pypdf import PdfReader
        r = PdfReader(str(pdf))
        if r.is_encrypted:
            return SP.t('kn.pdf.verschluesselt_punkt')
        if any(True for _ in r.attachment_list):
            return SP.t('kn.pdf.anhaenge')
    except Exception:
        return SP.t('kn.pdf.nicht_lesbar_punkt')
    return None


def _schrift_eingebettet(f):
    try:
        f = f.get_object()
        if f.get("/Subtype") == "/Type3":
            return True
        if f.get("/Subtype") == "/Type0":
            d = f.get("/DescendantFonts")
            return all(_schrift_eingebettet(x) for x in d) if d else False
        fd = f.get("/FontDescriptor")
        if fd is None:
            return False
        fd = fd.get_object()
        return any(k in fd for k in ("/FontFile", "/FontFile2", "/FontFile3"))
    except Exception:
        return False


def pdfa_pruefen(pdf):
    """Eigene Teilprüfung einer PDF/A-Datei: Kennzeichnung (pdfaid) in den Metadaten, Farbprofil (OutputIntent), alle
    Schriften eingebettet, nicht verschlüsselt, keine eingebetteten Dateien. Kein Ersatz für einen PDF/A-Validator.
    Rückgabe {"ok": bool, "stufe": "2b"|None, "probleme": [Text, …]}."""
    probleme, stufe = [], None
    try:
        from pypdf import PdfReader
        r = PdfReader(str(pdf))
        if r.is_encrypted:
            return {"ok": False, "stufe": None, "probleme": [SP.t('kn.pdfa.verschluesselt')]}
        wurzel = r.trailer["/Root"]
        md = wurzel.get("/Metadata")
        xmp = md.get_object().get_data().decode("utf-8", "replace") if md is not None else ""
        t = re.search(r"""pdfaid:part\s*(?:>|=\s*["'])\s*(\d)""", xmp)
        c = re.search(r"""pdfaid:conformance\s*(?:>|=\s*["'])\s*([A-Za-z])""", xmp)
        if not t or not c:
            probleme.append(SP.t('kn.pdfa.kennzeichnung'))
        else:
            stufe = t.group(1) + c.group(1).lower()
        oi = wurzel.get("/OutputIntents")
        if not oi or not any("/DestOutputProfile" in x.get_object() for x in oi):
            probleme.append(SP.t('kn.pdfa.farbprofil'))
        if any(True for _ in r.attachment_list):
            probleme.append(SP.t('kn.pdfa.eingebettet'))
        for i, page in enumerate(r.pages, 1):
            fonts = (page.get("/Resources") or {}).get("/Font")
            for name, f in (fonts.get_object().items() if fonts else []):
                if not _schrift_eingebettet(f):
                    probleme.append(SP.t('kn.pdfa.schrift', i=i, name=name))
                    break
    except Exception as e:
        probleme.append(SP.t('kn.pdfa.nicht_lesbar', fehler=type(e).__name__))
    return {"ok": not probleme, "stufe": stufe if not probleme else None, "probleme": probleme}


def pdfa_umwandeln(src, dst, gs, work, cancel=None, timeout=GS_TIMEOUT_S):
    """Wandelt die PDF src mit Ghostscript in PDF/A-2b um und schreibt sie nach dst – nur, wenn die Prüfungen bestehen.
    Wirft ImportProblem (mit verständlichem Text) oder Cancelled; src und dst bleiben dann unberührt/ungeschrieben.
    Rückgabe {"stufe": "2b", "vorher": Bytes, "nachher": Bytes}."""
    if not gs_startbar(gs):                        # 0.9.12: nie eine ungültige .exe starten
        raise ImportProblem(SP.t('pk.058', name=Path(str(gs)).name))
    sperre = gs_sperre_grund(gs)                  # 0.9.9: zu altes Ghostscript wird nie gestartet, egal woher der Aufruf kommt
    if sperre:
        raise ImportProblem(sperre)
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    grund = pdfa_hindernis(src)
    if grund:
        raise ImportProblem(grund)
    icc = _gs_icc(gs)
    if not icc:
        raise ImportProblem(SP.t('pk.059'))
    ein, aus, profil = work / "pdfa_in.pdf", work / "pdfa_out.pdf", work / "pdfa_srgb.icc"
    shutil.copyfile(src, ein)                      # ASCII-Namen: Umlaute im Pfad machen den Aufruf unter Windows fehleranfällig
    shutil.copyfile(icc, profil)
    defdatei = work / "pdfa_def.ps"
    defdatei.write_text(
        "%!\n"
        "[/_objdef {icc_PDFA} /type /stream /OBJ pdfmark\n"
        "[{icc_PDFA} << /N 3 >> /PUT pdfmark\n"
        "[{icc_PDFA} " + _ps_text(profil.as_posix()) + " (r) file /PUT pdfmark\n"
        "[/_objdef {OutputIntent_PDFA} /type /dict /OBJ pdfmark\n"
        "[{OutputIntent_PDFA} << /Type /OutputIntent /S /GTS_PDFA1 /DestOutputProfile {icc_PDFA} "
        "/OutputConditionIdentifier (sRGB) /Info (sRGB IEC61966-2.1) >> /PUT pdfmark\n"
        "[{Catalog} << /OutputIntents [ {OutputIntent_PDFA} ] >> /PUT pdfmark\n", encoding="ascii")
    args = [str(gs), "-dPDFA=2", "-dPDFACompatibilityPolicy=1", "-dBATCH", "-dNOPAUSE", "-dQUIET", "-dNOOUTERSAVE",
            "-dSAFER", "-sDEVICE=pdfwrite", "-sColorConversionStrategy=RGB", "-dEmbedAllFonts=true",
            "--permit-file-read=" + profil.as_posix(), "-sOutputFile=" + aus.as_posix(), defdatei.as_posix(),
            ein.as_posix()]
    kw = _subprocess_kwargs()
    if os.name != "nt":
        kw["start_new_session"] = True
    with open(work / "gs.log", "wb") as log_f:
        try:
            proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=log_f, stderr=subprocess.STDOUT,
                                    cwd=str(work), **kw)
        except OSError as e:
            raise ImportProblem(SP.t('pk.060', name=e.__class__.__name__))
        t0 = time.monotonic()
        while proc.poll() is None:
            if cancel and cancel():
                _lo_beenden(proc)
                raise Cancelled()
            if time.monotonic() - t0 > timeout:
                _lo_beenden(proc)
                raise ImportProblem(SP.t('pk.061', w=int(timeout)))
            time.sleep(0.15)
    if proc.returncode != 0 or not aus.is_file() or aus.stat().st_size == 0:
        try:
            meldung = (work / "gs.log").read_text(encoding="utf-8", errors="replace").strip().splitlines()[-1][:200]
        except (OSError, IndexError):
            meldung = ""
        raise ImportProblem(SP.t('pk.062', w=f': {meldung}' if meldung else '.'))
    try:
        if pdf_seitenzahl(aus) != pdf_seitenzahl(src):
            raise ImportProblem(SP.t('pk.063'))
        alt_text, neu_text = pdf_text(src), pdf_text(aus)
    except ImportProblem:
        raise
    except Exception:
        raise ImportProblem(SP.t('pk.064'))
    if len(alt_text) >= 50 and len(neu_text) < PDFA_TEXT_MIN_ANTEIL * len(alt_text):
        raise ImportProblem(SP.t('pk.065'))
    pr = pdfa_pruefen(aus)
    if not pr["ok"]:
        raise ImportProblem(SP.t('pk.066', w='; '.join(pr['probleme'][:3])))
    vorher = Path(src).stat().st_size
    copy_atomic(aus, dst)
    return {"stufe": pr["stufe"], "vorher": vorher, "nachher": Path(dst).stat().st_size}



_ZIP_ENDUNGEN = {".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp"}


def _plausibles_datum(text):
    """ISO-Datum (YYYY-MM-DD) aus Anfang eines Zeitstempels – nur 1990 bis heute, sonst ''."""
    t = str(text or "").strip()[:10]
    try:
        d = datetime.date.fromisoformat(t)
    except ValueError:
        return ""
    return t if datetime.date(1990, 1, 1) <= d <= datetime.date.today() else ""


def office_eigenschaft_datum(path, name=None):
    """Datum aus den Dokumenteigenschaften einer Office-Datei (zuletzt gespeichert, sonst erstellt) oder ''.
    docx/xlsx/pptx: docProps/core.xml; odt/ods/odp: meta.xml; rtf: \\revtim/\\creatim; doc/xls/ppt: SummaryInformation."""
    ext = Path(name or path).suffix.lower()
    try:
        if ext in (".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp"):
            import zipfile
            with zipfile.ZipFile(path) as z:
                if ext in (".docx", ".xlsx", ".pptx"):
                    info, tags = "docProps/core.xml", ("modified", "created")
                else:
                    info, tags = "meta.xml", ("date", "creation-date")
                if z.getinfo(info).file_size > 1_000_000:
                    return ""
                data = z.read(info).decode("utf-8", "replace")
            for tag in tags:
                m = re.search(r"<[A-Za-z0-9]+:%s(?:\s[^>]*)?>([^<]+)</[A-Za-z0-9]+:%s>" % (tag, tag), data)
                if m:
                    d = _plausibles_datum(m.group(1))
                    if d:
                        return d
        elif ext in (".doc", ".xls", ".ppt"):
            return _ole_eigenschaft_datum(path)
        elif ext == ".rtf":
            with open(path, "rb") as f:
                kopf = f.read(20000).decode("latin-1")
            for tag in ("revtim", "creatim"):
                m = re.search(r"\\%s\\yr(\d{4})\\mo(\d{1,2})\\dy(\d{1,2})" % tag, kopf)
                if m:
                    d = _plausibles_datum("%s-%02d-%02d" % (m.group(1), int(m.group(2)), int(m.group(3))))
                    if d:
                        return d
    except Exception:
        return ""
    return ""


def office_signatur_pruefen(path, name):
    """LibreOffice öffnet unlesbare Dateien notfalls als Text – dann entstünde ein PDF mit Zeichenmüll.
    Deshalb vorab: ZIP-basierte Formate müssen als ZIP beginnen, RTF mit {\\rtf. (.doc/.xls/.ppt bleiben
    ungeprüft: dahinter stecken oft HTML-, CSV- oder Textdateien, die LibreOffice richtig liest.)"""
    ext = Path(name).suffix.lower()
    try:
        with open(path, "rb") as f:
            kopf = f.read(16)
    except OSError:
        raise ImportProblem(SP.t('pk.067'))
    if ext in _ZIP_ENDUNGEN and not kopf.startswith(b"PK\x03\x04"):
        raise ImportProblem(SP.t('pk.068', name=name, ext=ext))
    if ext == ".rtf" and not kopf.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"{\\rtf"):
        raise ImportProblem(SP.t('pk.069', name=name))


_ODF_ENDUNGEN = {".odt", ".ods", ".odp"}
_RE_ODF_FELD = re.compile(r"<text:(date|time)\b([^>]*?)(/>|>(.*?)</text:\1>)", re.S)
_RE_ODF_FORMEL = re.compile(r"""\s+table:formula=(["'])[^"']*?\b(?:TODAY|NOW)\s*\([^"']*?\1""", re.I)
_RE_DOCX_INSTR = re.compile(r"(<w:instrText\b[^>]*>)(\s*)(DATE|TIME)\b")
_RE_DOCX_SIMPLE = re.compile(r'(w:instr=")(\s*)(DATE|TIME)\b')
_RE_RTF_FELD = re.compile(r"(\\fldinst[\s{]*)(DATE|TIME)\b")
_RE_XLSX_FORMEL = re.compile(r"<f\b[^>]*?(?:/>|>[^<]*?\b(?:TODAY|NOW)\s*\([^<]*?</f>)", re.I)
_RE_PPTX_FELD = re.compile(r'(<a:fld\b[^>]*?\btype=")datetime\w*(")')


def _odf_feld_ersetzen(m):
    art, attrs, innen = m.group(1), m.group(2), m.group(4)
    if innen is not None and re.sub(r"<[^>]*>", "", innen).strip():
        return innen                                   # gespeicherter Anzeigetext bleibt als fester Text
    wert = re.search(r'text:%s-value="([^"]*)"' % art, attrs)
    if wert:
        v = wert.group(1)
        d = re.match(r"(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?", v)
        if d:
            return (f"{d.group(3)}.{d.group(2)}.{d.group(1)}" if art == "date"
                    else f"{d.group(4) or '00'}:{d.group(5) or '00'}")
    return ""


def datumsfelder_entschaerfen(pfad):
    """Ersetzt in einer ARBEITSKOPIE automatische Datums-/Zeitfelder durch ihren gespeicherten Wert.
    LibreOffice berechnet solche Felder beim Laden neu – das PDF zeigte dann das Umwandlungsdatum statt
    des Datums im Dokument. Unterstützt: ODF (.odt/.ods/.odp), .docx/.xlsx/.pptx, .rtf, .doc (Felder),
    .xls (Zellen mit genau =HEUTE()). .ppt bleibt unverändert (PowerPoint speichert das Datum nicht). Gibt True zurück, wenn etwas geändert wurde; Fehler → False
    (die Datei bleibt dann unangetastet)."""
    pfad = Path(pfad)
    ext = pfad.suffix.lower()
    try:
        if ext == ".rtf":
            roh = pfad.read_bytes()
            neu = _RE_RTF_FELD.sub(lambda m: m.group(1) + "XFIXED_" + m.group(2), roh.decode("latin-1")).encode("latin-1")
            if neu != roh:
                pfad.write_bytes(neu)
                return True
            return False
        if ext == ".doc":
            return _doc_felder_entschaerfen(pfad)
        if ext == ".xls":
            return _xls_heute_entschaerfen(pfad)
        if ext not in _ODF_ENDUNGEN and ext not in (".docx", ".xlsx", ".pptx"):
            return False        # .ppt: PowerPoint speichert kein Datum, nichts festzuschreiben
        import zipfile

        def umbauen(name, t):
            n = name.lower()
            if ext in _ODF_ENDUNGEN and n in ("content.xml", "styles.xml"):
                t = _RE_ODF_FELD.sub(_odf_feld_ersetzen, t)
                return _RE_ODF_FORMEL.sub("", t)
            if ext == ".docx" and n.startswith("word/") and n.endswith(".xml"):
                t = _RE_DOCX_INSTR.sub(lambda m: m.group(1) + m.group(2) + "XFIXED_" + m.group(3), t)
                return _RE_DOCX_SIMPLE.sub(lambda m: m.group(1) + m.group(2) + "XFIXED_" + m.group(3), t)
            if ext == ".xlsx" and n.startswith("xl/worksheets/") and n.endswith(".xml"):
                return _RE_XLSX_FORMEL.sub("", t)
            if ext == ".pptx" and n.startswith("ppt/") and n.endswith(".xml"):
                return _RE_PPTX_FELD.sub(lambda m: m.group(1) + "xfixed" + m.group(2), t)
            return None

        tmp = pfad.with_name(pfad.name + ".tmp")
        geaendert = False
        with zipfile.ZipFile(pfad) as zi, zipfile.ZipFile(tmp, "w") as zo:
            for it in zi.infolist():
                daten = zi.read(it.filename)
                if not it.filename.endswith("/") and it.file_size < 50_000_000:
                    try:
                        t = daten.decode("utf-8")
                    except UnicodeDecodeError:
                        t = None
                    if t is not None:
                        n = umbauen(it.filename, t)
                        if n is not None and n != t:
                            daten = n.encode("utf-8")
                            geaendert = True
                zo.writestr(it, daten)
        if geaendert:
            os.replace(tmp, pfad)
        else:
            tmp.unlink()
        return geaendert
    except Exception:
        try:
            pfad.with_name(pfad.name + ".tmp").unlink()
        except Exception:
            pass
        return False


# ---------------------------------------------------------------------------------------------
# Binäre Office-Formate (.doc/.xls/.ppt) = OLE2-Container. Minimaler Leser mit Überschreiben an Ort
# und Stelle (gleiche Länge, nichts verschiebt sich) – ohne Zusatzpaket.
# ---------------------------------------------------------------------------------------------
class _Ole:
    MAX = 80_000_000

    def __init__(self, daten):
        if len(daten) > self.MAX or daten[:8] != b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
            raise ValueError("kein OLE-Container")
        self.d = bytearray(daten)
        d = self.d
        self.ss = 1 << struct.unpack_from("<H", d, 30)[0]
        self.mss = 1 << struct.unpack_from("<H", d, 32)[0]
        if not (128 <= self.ss <= 65536 and 16 <= self.mss <= self.ss):
            raise ValueError("Sektorgröße")
        nfat, self.dir0 = struct.unpack_from("<II", d, 44)
        self.cutoff, self.mfat0, nmfat, difat0, ndifat = struct.unpack_from("<IIIII", d, 56)
        je = self.ss // 4
        difat = list(struct.unpack_from("<109I", d, 76))
        s, n = difat0, 0
        while s < 0xFFFFFFFA and n < min(ndifat, 4096):
            v = struct.unpack_from("<%dI" % je, d, self._off(s))
            difat += list(v[:-1])
            s = v[-1]
            n += 1
        self.fat = []
        for s in difat[:nfat]:
            if s >= 0xFFFFFFFA:
                break
            self.fat += struct.unpack_from("<%dI" % je, d, self._off(s))
        self.eintraege = {}
        for s in self._kette(self.dir0):
            o = self._off(s)
            for k in range(self.ss // 128):
                e = o + 128 * k
                nl = struct.unpack_from("<H", d, e + 64)[0]
                if nl < 2 or nl > 64:
                    continue
                name = bytes(d[e:e + nl - 2]).decode("utf-16-le", "replace")
                start, size = struct.unpack_from("<II", d, e + 116)
                self.eintraege.setdefault(name, (start, size))
        self.mfat = []
        for s in self._kette(self.mfat0):
            self.mfat += struct.unpack_from("<%dI" % je, d, self._off(s))
        root = self.eintraege.get("Root Entry")
        self.mini = self._seg_regulaer(*root) if root else []

    def _off(self, s):
        o = (s + 1) * self.ss
        if o + self.ss > len(self.d):
            raise ValueError("Sektor außerhalb der Datei")
        return o

    def _kette(self, s):
        out, gesehen = [], set()
        while s < 0xFFFFFFFA:
            if s >= len(self.fat) or s in gesehen:
                raise ValueError("FAT-Kette ungültig (außerhalb oder Schleife)")
            gesehen.add(s)
            out.append(s)
            s = self.fat[s]
        return out

    def _seg_regulaer(self, start, size):
        segs, rest = [], size
        for s in self._kette(start):
            if rest <= 0:
                break
            n = min(self.ss, rest)
            segs.append((self._off(s), n))
            rest -= n
        if rest > 0:
            raise ValueError("Sektorkette kürzer als der Strom")
        return segs

    def hat(self, name):
        return name in self.eintraege

    def segmente(self, name):
        start, size = self.eintraege[name]
        if size >= self.cutoff:
            return self._seg_regulaer(start, size)
        segs, rest, s, gesehen = [], size, start, set()
        while s < 0xFFFFFFFA and rest > 0:
            if s in gesehen:
                raise ValueError("Ministream-Kette mit Schleife")
            gesehen.add(s)
            pos, acc = s * self.mss, 0
            for off, n in self.mini:
                if pos < acc + n:
                    segs.append((off + pos - acc, min(self.mss, rest)))
                    break
                acc += n
            else:
                raise ValueError("Ministream")
            rest -= self.mss
            s = self.mfat[s] if s < len(self.mfat) else 0xFFFFFFFE
        if rest > 0:
            raise ValueError("Ministream-Kette kürzer als der Strom (oder Schleife)")
        return segs

    def lesen(self, name):
        return b"".join(bytes(self.d[o:o + n]) for o, n in self.segmente(name))

    def schreiben(self, name, pos, daten):
        """Überschreibt Bytes ab Strompos. pos – Länge bleibt gleich."""
        acc = 0
        for off, n in self.segmente(name):
            lo, hi = max(pos, acc), min(pos + len(daten), acc + n)
            if lo < hi:
                self.d[off + lo - acc:off + hi - acc] = daten[lo - pos:hi - pos]
            acc += n

    def bytes(self):
        return bytes(self.d)


_DOC_FLT_DATUM = (0x1F, 0x20)      # DATE, TIME (Feldtyp im PlcfFld)
_DOC_FLT_NEUTRAL = 0x37            # unbekannter Typ: LibreOffice zeigt nur den gespeicherten Ergebnistext
# Feldtabellen in FibRgFcLcb97: Haupttext, Kopf-/Fußzeilen, Fußnoten, Kommentare, Endnoten, Textfelder,
# Textfelder in Kopf-/Fußzeilen (Briefköpfe stehen oft in Textfeldern – 0.2.24 übersah diese)
_DOC_FELDTABELLEN = (16, 17, 18, 19, 48, 57, 59)


# Word 6/95 (nFib 101–105, Kennung 0xA5DC): kein eigener Tabellenstrom – die Feldtabellen liegen im
# WordDocument-Strom; feste FIB-Positionen (fc/lcb je 4 Byte), Aufbau wie in LibreOffice ww8scan.cxx (WW8Fib):
# Haupttext, Kopf-/Fußzeilen, Fußnoten, Kommentare, Endnoten, Textfelder, Textfelder in Kopf-/Fußzeilen
_DOC95_FELDTABELLEN = (0xD8, 0xE0, 0xE8, 0xF0, 0x1E2, 0x22A, 0x23A)


def _doc_feldtabellen_neutralisieren(ole, strom, daten, positionen):
    """Gemeinsamer Kern: in den Feldtabellen (PlcFld: n+1 CPs, dann n × 2 Byte) DATE/TIME-Felder mit
    gespeichertem Ergebnis auf den neutralen Typ setzen. positionen = Liste (fc, lcb). True = geändert."""
    geaendert = False
    for fc, lcb in positionen:
        if lcb < 10 or fc + lcb > len(daten):
            continue
        n = (lcb - 4) // 6
        basis = fc + 4 * (n + 1)
        for i in range(n):
            q = basis + 2 * i
            if daten[q] & 0x1F == 0x13 and daten[q + 1] in _DOC_FLT_DATUM:
                if i + 1 < n and daten[q + 2] & 0x1F == 0x14:
                    ole.schreiben(strom, q + 1, bytes([_DOC_FLT_NEUTRAL]))
                    geaendert = True
    return geaendert


def _doc_felder_entschaerfen(pfad):
    """Word-Binärformat: Datums-/Zeitfelder der Arbeitskopie auf einen neutralen Feldtyp umstellen
    (Text, Kopf-/Fußzeilen, Fußnoten, Endnoten, Kommentare, Textfelder). LibreOffice rechnet DATE/TIME beim
    Laden neu; mit neutralem Typ bleibt der gespeicherte Ergebnistext stehen. Nur Felder mit gespeichertem
    Ergebnis (Trennzeichen direkt dahinter). Word 97–2003 und (ab 0.2.26) Word 6/95. True = etwas geändert."""
    pfad = Path(pfad)
    ole = _Ole(pfad.read_bytes())
    wd = ole.lesen("WordDocument")
    if len(wd) < 0x200:
        return False
    kennung, nfib = struct.unpack_from("<HH", wd, 0)
    flags = struct.unpack_from("<H", wd, 0x0A)[0]
    if flags & 0x0100:                       # verschlüsselt
        return False
    if kennung == 0xA5DC and 101 <= nfib <= 105:          # Word 6.0 / Word 95
        if len(wd) < max(_DOC95_FELDTABELLEN) + 8:
            return False
        pos = [struct.unpack_from("<II", wd, o) for o in _DOC95_FELDTABELLEN]
        geaendert = _doc_feldtabellen_neutralisieren(ole, "WordDocument", wd, pos)
    elif kennung == 0xA5EC:                                # Word 97–2003
        csw = struct.unpack_from("<H", wd, 32)[0]
        p = 34 + csw * 2
        cslw = struct.unpack_from("<H", wd, p)[0]
        p += 2 + cslw * 4
        anzahl = struct.unpack_from("<H", wd, p)[0]
        p += 2                                # ab hier FibRgFcLcb97 (Paare fc/lcb)
        tname = "1Table" if flags & 0x0200 else "0Table"
        if not ole.hat(tname):
            return False
        tb = ole.lesen(tname)
        pos = [struct.unpack_from("<II", wd, p + idx * 8) for idx in _DOC_FELDTABELLEN
               if idx < anzahl and p + idx * 8 + 8 <= len(wd)]
        geaendert = _doc_feldtabellen_neutralisieren(ole, tname, tb, pos)
    else:
        return False
    if geaendert:
        pfad.write_bytes(ole.bytes())
    return geaendert


def _xls_heute_entschaerfen(pfad):
    """Excel-Binärformat (BIFF8): Zellen, deren Formel genau =HEUTE() ist, durch den gespeicherten Wert ersetzen
    (LibreOffice rechnet HEUTE/TODAY beim Laden neu). Nicht erfasst: HEUTE() innerhalb längerer Formeln, JETZT()."""
    pfad = Path(pfad)
    ole = _Ole(pfad.read_bytes())
    name = "Workbook" if ole.hat("Workbook") else None
    if not name:
        return False
    wb = bytearray(ole.lesen(name))
    if len(wb) < 8 or struct.unpack_from("<H", wb, 0)[0] != 0x0809 or struct.unpack_from("<H", wb, 4)[0] != 0x0600:
        return False                          # nur BIFF8 (Excel 97–2003)
    pos, geaendert = 0, False
    while pos + 4 <= len(wb):
        rid, ln = struct.unpack_from("<HH", wb, pos)
        daten = pos + 4
        if daten + ln > len(wb):
            break
        if rid == 0x0006 and ln >= 20 + 3:
            cce = struct.unpack_from("<H", wb, daten + 20)[0]
            tok = bytes(wb[daten + 22:daten + 22 + cce])
            # Excel schreibt flüchtige Funktionen mit vorangestelltem ptgAttr(Volatile) = 19 01 00 00
            kern = tok[4:] if tok[:4] == b"\x19\x01\x00\x00" else tok
            ok = ((len(kern) == 3 and kern[0] in (0x21, 0x41, 0x61) and kern[1:] == b"\xdd\x00") or
                  (len(kern) == 4 and kern[0] in (0x22, 0x42, 0x62) and kern[1] & 0x7F == 0 and kern[2:] == b"\xdd\x00"))
            res = bytes(wb[daten + 6:daten + 14])
            if ok and res[6:8] != b"\xff\xff":
                wert = struct.unpack("<d", res)[0]
                if wert == int(wert) and 1 <= wert <= 65535:
                    neu = b"\x1e" + struct.pack("<H", int(wert))
                    neu += b"\x15" * (cce - len(neu))          # ptgParen = ohne Wirkung; Länge bleibt gleich
                    wb[daten + 22:daten + 22 + cce] = neu
                    geaendert = True
        pos = daten + ln
    if geaendert:
        ole.schreiben(name, 0, bytes(wb))
        pfad.write_bytes(ole.bytes())
    return geaendert


def _ole_eigenschaft_datum(path):
    """Datum (ISO) aus SummaryInformation einer .doc/.xls/.ppt: zuletzt gespeichert, sonst erstellt; sonst ''."""
    ole = _Ole(Path(path).read_bytes())
    name = "\x05SummaryInformation"
    if not ole.hat(name):
        return ""
    s = ole.lesen(name)
    if len(s) < 48 or struct.unpack_from("<H", s, 0)[0] != 0xFFFE:
        return ""
    nsets = struct.unpack_from("<I", s, 24)[0]
    if not 1 <= nsets <= 4:
        return ""
    werte = {}
    off = struct.unpack_from("<I", s, 44)[0]
    anz = struct.unpack_from("<I", s, off + 4)[0]
    for i in range(min(anz, 64)):
        pid, poff = struct.unpack_from("<II", s, off + 8 + 8 * i)
        if pid in (12, 13) and off + poff + 12 <= len(s):
            vt, ft = struct.unpack_from("<IQ", s, off + poff)
            if vt == 0x40 and ft:
                try:
                    werte[pid] = (datetime.datetime(1601, 1, 1) + datetime.timedelta(microseconds=ft // 10)).date().isoformat()
                except (OverflowError, ValueError):
                    pass
    for pid in (13, 12):
        d = _plausibles_datum(werte.get(pid, ""))
        if d:
            return d
    return ""


_LO_LOCK = threading.Lock()     # LibreOffice-Profil verträgt keine gleichzeitigen Läufe


def _lo_beenden(proc):
    """Beendet LibreOffice samt Kindprozessen (soffice startet soffice.bin)."""
    try:
        if os.name == "nt":
            subprocess.run([systembefehl("taskkill.exe"), "/F", "/T", "/PID", str(proc.pid)], capture_output=True, check=False,
                           timeout=15, **_subprocess_kwargs())
        else:
            import signal
            os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
    try:
        proc.wait(timeout=10)
    except Exception:
        pass


# 0.3.0: LibreOffice-Profil gehärtet – Makros vollständig aus, Verknüpfungen (Bilder, Tabellen, OLE aus anderen Dateien
# oder dem Netz) werden beim Laden nie aktualisiert. Namen und Werte aus dem Konfigurationsschema von LibreOffice (main.xcd):
# Writer Content/Update/Link 0=immer 1=auf Nachfrage 2=nie; Calc Content/Update/Link 0=immer 1=nie 2=auf Nachfrage.
LO_HAERTUNG = (
    ("/org.openoffice.Office.Common/Security/Scripting", "MacroSecurityLevel", "3"),
    ("/org.openoffice.Office.Common/Security/Scripting", "DisableMacrosExecution", "true"),
    ("/org.openoffice.Office.Common/Security/Scripting", "BlockUntrustedRefererLinks", "true"),
    ("/org.openoffice.Office.Writer/Content/Update", "Link", "2"),
    ("/org.openoffice.Office.Calc/Content/Update", "Link", "1"),
)


def _lo_profil_haerten(profil):
    """Schreibt die Härtung in registrymodifications.xcu des (eigenen) LibreOffice-Profils – vor jedem Lauf, denn
    LibreOffice schreibt die Datei beim Beenden neu. Vorhandene Einträge werden ersetzt, alles andere bleibt."""
    datei = Path(profil) / "user" / "registrymodifications.xcu"
    datei.parent.mkdir(parents=True, exist_ok=True)
    try:
        alt = datei.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        alt = ""
    if "</oor:items>" not in alt:
        alt = ('<?xml version="1.0" encoding="UTF-8"?>\n<oor:items xmlns:oor="http://openoffice.org/2001/registry" '
               'xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">\n'
               '</oor:items>\n')
    neu = alt
    for pfad, name, wert in LO_HAERTUNG:
        neu = re.sub(r'<item oor:path="%s"><prop oor:name="%s"[^>]*>.*?</prop></item>\n?' % (re.escape(pfad), re.escape(name)),
                     "", neu, flags=re.S)
    zeilen = "".join(f'<item oor:path="{pfad}"><prop oor:name="{name}" oor:op="fuse"><value>{wert}</value></prop></item>\n'
                     for pfad, name, wert in LO_HAERTUNG)
    neu = neu.replace("</oor:items>", zeilen + "</oor:items>", 1)
    if neu != alt or not datei.exists():
        write_text_atomic(datei, neu)


def _lo_lauf(soffice, quelle, ziel, profil, cancel, timeout):
    """Ein Umwandlungslauf; gibt (pdf-Pfad oder None, Abbruchgrund) zurück."""
    Path(profil).mkdir(parents=True, exist_ok=True)
    _lo_profil_haerten(profil)
    args = [soffice, "--headless", "--norestore", "--nologo", "--nodefault", "--nolockcheck",
            "-env:UserInstallation=" + Path(profil).resolve().as_uri(),
            "--convert-to", "pdf", "--outdir", str(ziel), str(quelle)]
    kw = _subprocess_kwargs()
    if os.name != "nt":
        kw["start_new_session"] = True
    proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, **kw)
    t0 = time.monotonic()
    while proc.poll() is None:
        if cancel and cancel():
            _lo_beenden(proc)
            raise Cancelled()
        if time.monotonic() - t0 > timeout:
            _lo_beenden(proc)
            return None, "zeit"
        time.sleep(0.15)
    pdf = Path(ziel) / (Path(quelle).stem + ".pdf")
    if pdf.is_file() and pdf.stat().st_size > 0:
        return pdf, ""
    return None, "fehler"


OFFICE_ZIP_MAX_ENTPACKT = 500_000_000     # Office-Dateien sind ZIP-Archive: so viel darf entpackt insgesamt herauskommen …
OFFICE_ZIP_MAX_EINTRAG = 200_000_000      # … je Teildatei …
OFFICE_ZIP_MAX_FAKTOR = 200               # … und so stark darf eine große Teildatei gepackt sein (Zip-Bombe)
OFFICE_ZIP_MAX_EINTRAEGE = 20_000


def office_zip_pruefen(pfad, name=""):
    """0.3.0: ZIP-basierte Office-Dateien (docx, xlsx, pptx, odt, ods, odp) vor jeder Verarbeitung auf „Zip-Bomben“ prüfen –
    eine winzige Datei, die beim Entpacken den Speicher füllt. Wirft ImportProblem; andere Dateiarten werden nicht geprüft."""
    ext = Path(name or pfad).suffix.lower()
    if ext not in (".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp"):
        return
    import zipfile
    try:
        with zipfile.ZipFile(pfad) as z:
            infos = z.infolist()
    except (zipfile.BadZipFile, OSError, ValueError):
        return                              # die Signaturprüfung bzw. LibreOffice melden das verständlicher
    gesamt = sum(i.file_size for i in infos)
    if (len(infos) > OFFICE_ZIP_MAX_EINTRAEGE or gesamt > OFFICE_ZIP_MAX_ENTPACKT
            or any(i.file_size > OFFICE_ZIP_MAX_EINTRAG for i in infos)
            or any(i.file_size > 10_000_000 and i.file_size > OFFICE_ZIP_MAX_FAKTOR * max(i.compress_size, 1) for i in infos)):
        raise ImportProblem(SP.t('kn.office.zip', name=Path(name or pfad).name, mb=mb_text(gesamt)))


def office_zu_pdf(src, name, workdir, soffice, progress=None, cancel=None, timeout=None):
    """Wandelt eine Office-Datei per LibreOffice (ohne Fenster) in PDF um; Rückgabe: Pfad der PDF."""
    office_zip_pruefen(src, name)
    timeout = timeout or OFFICE_TIMEOUT_S
    work = Path(workdir) / "office"
    work.mkdir(parents=True, exist_ok=True)
    # ASCII-Arbeitskopie: Umlaute/Sonderzeichen im Namen machen LibreOffice-Aufrufe unnötig fehleranfällig
    quelle = work / ("quelle" + (Path(name).suffix.lower() or Path(src).suffix.lower()))
    shutil.copy2(src, quelle)
    datumsfelder_entschaerfen(quelle)      # nur die Arbeitskopie; das Original wird unverändert archiviert
    if progress:
        progress(SP.t('kn.office.umwandeln', name=name))
    with _LO_LOCK:
        dauerprofil = data_dir() / "libreoffice-profil"     # bleibt erhalten: spart den langsamen Erststart
        pdf, grund = _lo_lauf(soffice, quelle, work, dauerprofil, cancel, timeout)
        if pdf is None and grund == "fehler":
            # beschädigtes Dauerprofil ausschließen: einmal mit frischem Profil wiederholen
            pdf, grund = _lo_lauf(soffice, quelle, work, work / "profil", cancel, timeout)
    if pdf is None:
        if grund == "zeit":
            raise ImportProblem(SP.t('pk.076', timeout=timeout))
        raise ImportProblem(SP.t('pk.077'))
    return pdf


class Ocr:
    """Dünne Hülle um die Tesseract-Kommandozeile."""

    def __init__(self, exe, lang_pref="deu+eng"):
        self.exe = str(exe)
        self.lang_pref = lang_pref
        self._langs = None
        self._version = None
        self._osd = False

    @staticmethod
    def find_exe(custom=""):
        cands = []
        if custom:
            cands.append(custom)
        ad = app_dir()
        for sub in ("tesseract", "Tesseract-OCR"):
            for name in ("tesseract.exe", "tesseract"):
                cands.append(ad / sub / name)
        w = programm_suchen("tesseract")
        if w:
            cands.append(w)
        if os.name == "nt":
            for env in ("ProgramFiles", "ProgramFiles(x86)"):
                base = os.environ.get(env)
                if base:
                    cands.append(Path(base) / "Tesseract-OCR" / "tesseract.exe")
            la = os.environ.get("LOCALAPPDATA")
            if la:
                cands.append(Path(la) / "Programs" / "Tesseract-OCR" / "tesseract.exe")
        for c in cands:
            try:
                if c and Path(c).is_file():
                    return str(c)
            except OSError:
                continue
        return None

    def _run(self, args, cwd=None, timeout=120):
        return subprocess.run([self.exe] + args, cwd=cwd, capture_output=True,
                              timeout=timeout, **_subprocess_kwargs())

    def langs(self):
        if self._langs is None:
            try:
                p = self._run(["--list-langs"], timeout=30)
                out = (p.stdout or b"").decode("utf-8", "replace") + (p.stderr or b"").decode("utf-8", "replace")
                langs = set()
                for line in out.splitlines():
                    line = line.strip()
                    if line and not line.lower().startswith("list of") and " " not in line:
                        langs.add(line)
                self._osd = "osd" in langs           # Ausrichtungserkennung (0.2.41: verkehrt eingelegte Blätter)
                langs.discard("osd")
                self._langs = langs
            except Exception:
                log("Tesseract --list-langs fehlgeschlagen", exc=True)
                self._langs = set()
        return self._langs

    def version(self):
        if self._version is None:
            try:
                p = self._run(["--version"], timeout=30)
                out = (p.stdout or b"").decode("utf-8", "replace") + (p.stderr or b"").decode("utf-8", "replace")
                self._version = (out.strip().splitlines() or ["?"])[0].strip()
            except Exception:
                self._version = "?"
        return self._version

    def pick_lang(self):
        """Gewünschte Sprachen, soweit installiert; sonst irgendeine; sonst None."""
        have = self.langs()
        want = [x for x in self.lang_pref.split("+") if x in have]
        if not want and have:
            want = [sorted(have)[0]]
        return "+".join(want) if want else None

    def hat_osd(self):
        self.langs()
        return bool(self._osd)

    def ausrichtung(self, image_name, workdir, dpi):
        """Tesseract-Ausrichtungserkennung (--psm 0): (Drehung im Uhrzeigersinn, Sicherheit) oder None."""
        if not self.hat_osd():
            return None
        try:
            p = self._run([image_name, "-", "--psm", "0", "--dpi", str(int(dpi))], cwd=str(workdir), timeout=120)
        except (subprocess.TimeoutExpired, OSError):
            return None
        out = (p.stdout or b"").decode("utf-8", "replace") + (p.stderr or b"").decode("utf-8", "replace")
        m1 = re.search(r"Rotate:\s*(\d+)", out)
        m2 = re.search(r"Orientation confidence:\s*([\d.]+)", out)
        if not m1:
            return None
        return int(m1.group(1)) % 360, float(m2.group(1)) if m2 else 0.0

    def ocr_image(self, image_name, workdir, dpi, lang):
        """image_name liegt in workdir. Rückgabe: (Pfad der Seiten-PDF, Text)."""
        base = Path(image_name).stem + "_ocr"
        p = self._run([image_name, base, "-l", lang, "--dpi", str(int(dpi)), "pdf", "txt"],
                      cwd=str(workdir), timeout=900)
        pdf = Path(workdir) / (base + ".pdf")
        if p.returncode != 0 or not pdf.exists():
            err = (p.stderr or b"").decode("utf-8", "replace").strip()[-300:]
            raise ImportProblem(SP.t('kn.tess.fehler', w=(err or SP.t('kn.tess.code', code=p.returncode))))
        txt = Path(workdir) / (base + ".txt")
        text = ""
        if txt.exists():
            text = txt.read_text(encoding="utf-8", errors="replace")
        return pdf, text


# ────────────────────────────────────────────────────────────────────────────
#  PDF erzeugen (Bilder / gescannte PDF -> durchsuchbare PDF)
# ────────────────────────────────────────────────────────────────────────────

def text_dekodieren(data):
    """Bytes einer Textdatei lesen: UTF-8 (auch mit BOM), sonst Windows-1252 (Excel/Deutschland)."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        try:
            return data.decode("utf-16")
        except UnicodeError:
            pass
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def html_zu_text(html):
    """Sichtbaren Text aus HTML gewinnen (E-Mail ohne Nur-Text-Teil).
    1.2.0: Wie im Browser gilt jede Folge von Leerraum (auch die Zeilenumbrüche, mit denen Mail-Vorlagen ihr HTML
    formatieren) als ein Leerzeichen; Zeilenwechsel entstehen nur durch Block-Elemente. Mehrere Leerzeilen werden zu
    einer, Zellen einer Tabellenzeile stehen in einer Zeile (zwei Leerzeichen Abstand). Vorher füllten Beleg-Mails
    mit verschachtelten Tabellen zehn und mehr Seiten mit Leerzeilen."""
    from html.parser import HTMLParser
    import html as _html
    zelle = "\ue000"           # Zellentrenner (wird am Ende zu zwei Leerzeichen)

    class _P(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.out, self.skip, self.pre = [], 0, 0

        def handle_starttag(self, tag, attrs):
            if tag in ("script", "style", "head", "title"):
                self.skip += 1
            elif tag == "pre":
                self.pre += 1
                self.out.append("\n")
            elif tag in ("br", "p", "div", "tr", "li", "h1", "h2", "h3", "h4", "table"):
                self.out.append("\n")
            elif tag in ("td", "th"):
                self.out.append(zelle)

        def handle_endtag(self, tag):
            if tag in ("script", "style", "head", "title"):
                self.skip = max(0, self.skip - 1)
            elif tag == "pre":
                self.pre = max(0, self.pre - 1)
                self.out.append("\n")
            elif tag in ("p", "div", "tr", "li", "table"):
                self.out.append("\n")

        def handle_data(self, data):
            if not self.skip:
                self.out.append(data if self.pre else re.sub(r"\s+", " ", data))
    p = _P()
    try:
        p.feed(html or "")
        p.close()
    except Exception:
        return _html.unescape(re.sub(r"<[^>]+>", " ", html or ""))
    t = "".join(p.out)
    zeilen = []
    for z in t.split("\n"):
        z = re.sub(r"[ \t\xa0]+", " ", z).strip(" " + zelle)
        zeilen.append(re.sub(r" ?" + zelle + r"[ " + zelle + r"]*", "  ", z))
    t = "\n".join(zeilen)
    return re.sub(r"\n{3,}", "\n\n", t)


def text_zu_pdf(text, ziel, quer=False, kopf=None, umbruch_woerter=False, max_zeichen=None):
    """Setzt Text in Schreibmaschinenschrift (Courier, echte Textebene → durchsuchbar) in eine PDF. Ohne Zeitstempel, damit
    gleicher Text gleiche Datei ergibt. Rückgabe: (Seitenzahl, gekürzt). Zeichen außerhalb Windows-1252 erscheinen als „?“."""
    import textwrap
    max_zeichen = max_zeichen or TEXT_PDF_MAX_ZEICHEN
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    gekuerzt = len(text) > max_zeichen
    text = text[:max_zeichen]
    if quer:
        w, hh, rand, gr, lead = 842, 595, 40, 8, 10
    else:
        w, hh, rand, gr, lead = 595, 842, 50, 10, 13
    cols = max(20, int((w - 2 * rand) / (0.6 * gr)))
    zeilen_pro_seite = max(10, int((hh - 2 * rand) / lead))
    lines = []
    for roh in ([*(kopf or []), ""] if kopf else []) + text.split("\n"):
        roh = roh.expandtabs(8)
        roh = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", roh)
        if len(roh) <= cols:
            lines.append(roh)
        elif umbruch_woerter:
            lines.extend(textwrap.wrap(roh, cols, drop_whitespace=False, replace_whitespace=False, break_long_words=True) or [""])
        else:
            lines.extend(roh[i:i + cols] for i in range(0, len(roh), cols))
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        lines = [""]
    seiten = [lines[i:i + zeilen_pro_seite] for i in range(0, len(lines), zeilen_pro_seite)]
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>"]
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(seiten)))
    objs.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(seiten)} >>".encode())
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>")
    for i, sz in enumerate(seiten):
        teile = [f"BT /F1 {gr} Tf {lead} TL {rand} {hh - rand} Td"]
        for ln in sz:
            hexs = ln.encode("cp1252", "replace").hex()
            teile.append(f"<{hexs}> Tj T*" if hexs else "T*")
        teile.append("ET")
        cb = " ".join(teile).encode("ascii")
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {w} {hh}] /Contents {5 + 2 * i} 0 R "
                    f"/Resources << /Font << /F1 3 0 R >> >> >>".encode())
        objs.append(b"<< /Length %d >>\nstream\n" % len(cb) + cb + b"\nendstream")
    out = bytearray(b"%PDF-1.4\n")
    offs = []
    for n, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{n} 0 obj\n".encode() + o + b"\nendobj\n"
    xr = len(out)
    out += f"xref\n0 {len(objs) + 1}\n".encode() + b"0000000000 65535 f \n"
    for o in offs:
        out += f"{o:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xr}\n%%EOF\n".encode()
    Path(ziel).write_bytes(bytes(out))
    return len(seiten), gekuerzt


def anhang_endung(fn, content_type, payload):
    """Endung eines E-Mail-Anhangs: aus dem Dateinamen, sonst Inhaltstyp, sonst erste Bytes. '' = unbekannt."""
    ext = Path(fn or "").suffix.lower()
    if ext in (SUPPORTED_EXT | TEXT_EXT) - {".eml", ".msg"}:
        return ext
    ct = (content_type or "").split(";")[0].strip().lower()
    if ct in _MIME_ENDUNG:
        return _MIME_ENDUNG[ct]
    kopf = payload[:8]
    if kopf.startswith(b"%PDF-"):
        return ".pdf"
    if kopf.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if kopf.startswith(b"\x89PNG"):
        return ".png"
    if kopf[:4] in (b"II*\x00", b"MM\x00*"):
        return ".tif"
    return ""


class PdfResult:
    def __init__(self, pdf, text, pages, ocr, lang, warnings=None):
        self.pdf = Path(pdf)
        self.text = text
        self.pages = pages
        self.ocr = ocr            # ok | vorhanden | fehlt | fehler
        self.lang = lang or ""
        self.warnings = warnings or []


# ────────────────────────────────────────────────────────────────────────────
#  Verschlüsselte Verbindungen (0.9.6)
# ────────────────────────────────────────────────────────────────────────────
# Anlass: Beim ersten Start in der Windows-Sandbox (frisches Windows, kein Python) scheiterte der Ghostscript-Download mit
# „Die Release-Liste ist nicht erreichbar ([SSL: CERTIFICATE_VERIFY_FAILED] unable to get local issuer certificate)“.
# Pythons ssl liest nur den Windows-Zertifikatsspeicher, wie er gerade ist; Windows lädt fehlende Wurzelzertifikate erst bei
# Bedarf nach (das löst z. B. Edge aus). Deshalb prüft Babierlos gegen Windows-Speicher UND certifi. Die Prüfung
# (Zertifikat und Rechnername) bleibt immer an. Gleiche Lösung wie Photma-BL 0.10.30.

_ssl_ctx = None
_ssl_lock = threading.Lock()
SSL_QUELLE = ""             # woher die Wurzelzertifikate stammen (Protokoll, Tests)


def _ssl_kontext_bauen():
    ctx = ssl.create_default_context()                      # Zertifikat + Rechnername prüfen, Windows-Speicher laden
    quelle = "Windows-Zertifikatsspeicher"
    try:
        import certifi
        ctx.load_verify_locations(cafile=certifi.where())
        quelle = f"certifi {getattr(certifi, '__version__', '?')} und Windows-Zertifikatsspeicher"
    except (ImportError, OSError, ssl.SSLError) as e:
        log(f"certifi nicht verwendbar ({e.__class__.__name__}: {e}) - nur Windows-Zertifikatsspeicher")
    if ctx.verify_mode != ssl.CERT_REQUIRED or not ctx.check_hostname:     # Poka-Yoke: nie ungeprüft verbinden
        raise RuntimeError(SP.t('pk.078'))
    return ctx, quelle


def ssl_kontext():
    """Gemeinsamer SSL-Kontext für alle ausgehenden https-Verbindungen (einmal gebaut, danach wiederverwendet)."""
    global _ssl_ctx, SSL_QUELLE
    with _ssl_lock:
        if _ssl_ctx is None:
            _ssl_ctx, SSL_QUELLE = _ssl_kontext_bauen()
            log(f"Zertifikate für Internetverbindungen: {SSL_QUELLE}")
        return _ssl_ctx


def url_oeffnen(anfrage, timeout=60):
    """Ersatz für urllib.request.urlopen mit dem gemeinsamen SSL-Kontext. Alle Netzaufrufe nach außen laufen hierüber."""
    return urllib.request.urlopen(anfrage, timeout=timeout, context=ssl_kontext())


def _zertifikatsfehler_finden(fehler):
    """Der ssl.SSLCertVerificationError in der Fehlerkette (URLError.reason, __cause__, __context__) oder None."""
    e = fehler
    for _ in range(6):
        if isinstance(e, ssl.SSLCertVerificationError):
            return e
        if not isinstance(e, BaseException):
            return None
        e = getattr(e, "reason", None) or e.__cause__ or e.__context__
        if e is None:
            return None
    return None


def ist_zertifikatsfehler(fehler):
    if _zertifikatsfehler_finden(fehler) is not None:
        return True
    return "CERTIFICATE_VERIFY_FAILED" in str(fehler) or "CERTIFICATE_VERIFY_FAILED" in str(getattr(fehler, "reason", ""))


def netzfehler_grund(fehler):
    """Text für den Nutzer: bei Zertifikatsfehlern die Erklärung, sonst der übliche Grund (reason, HTTP-Code, Fehler)."""
    if ist_zertifikatsfehler(fehler):
        z = _zertifikatsfehler_finden(fehler)
        technisch = str(getattr(z, "verify_message", "") or "").strip()
        return SP.t('kn.zertifikat') + (" " + SP.t('kn.zertifikat_technisch', technisch=technisch) if technisch else "")
    return getattr(fehler, "reason", None) or getattr(fehler, "code", None) or fehler


# 0.3.0: Mindestversionen der Python-Pakete. Ältere Fassungen haben bekannte Sicherheitslücken beim Öffnen präparierter
# Dateien (pypdf u. a. CVE-2026-59935/-59937/-57204, Pillow u. a. CVE-2026-54060/-59203). Gleiche Werte wie requirements.txt.
# 0.9.1: Pillow 13.0.0 (16.10.2026, behebt u. a. CVE-2026-96639/-112398/-112403; braucht Python 3.11+), pypdf 6.21.2 (21.10.2026;
# 6.18.0/6.18.1 beheben CVE-2026-102994 und GHSA-g9cg-prrw-2r8q, 6.20.x/6.21.x weitere Grenzen; laut Snyk ohne bekannte Lücke).
# 1.0.2: pypdf 6.21.4 (Snyk/Debian-Tracker: CVE-2026-119207 erst in 6.21.3, CVE-2026-119204/-119205 und Endlosschleife bei beschädigter
# xref-Tabelle erst in 6.21.4; Speicherverbrauch bzw. Endlosschleife beim Lesen präparierter PDFs).
# 1.4.0: pypdf 7.3.1 (Sicherheitslauf-Übergabe 10.12.2026: mindestens 7.1.1, besser 7.3.1; die Lücken dahinter sind nicht einzeln belegt,
# das Changelog der 7er-Reihe war nicht lesbar). Geprüft: Hauptfassung 7 verlangt Python ≥ 3.10 (Programm: ≥ 3.11) und die Tests laufen
# mit 7.3.1 unverändert durch (alle Aufrufe sind PdfReader/PdfWriter).
PAKET_MINDEST = {"Pillow": "13.0.0", "pypdf": "7.3.1", "pypdfium2": "5.13.0"}
_PAKET_MODUL = {"Pillow": "PIL", "pypdf": "pypdf", "pypdfium2": "pypdfium2"}


def version_tupel(v):
    """„12.3.0“, „6.14.2.post1“, „5.13“ → (12, 3, 0) … ; Unlesbares → ()."""
    teile = []
    for t in str(v or "").strip().split(".")[:3]:
        m = re.match(r"\d+", t)
        if not m:
            break
        teile.append(int(m.group()))
    while len(teile) < 3 and teile:
        teile.append(0)
    return tuple(teile)


def paket_version(name):
    """Version des Pakets, das tatsächlich geladen wird (None = nicht installiert). Zuerst das Modul selbst fragen
    (gilt auch in der EXE, wo Paket-Metadaten fehlen können), erst danach die Installationsdaten."""
    try:
        m = __import__(_PAKET_MODUL.get(name, name))
    except Exception:
        return None
    v = getattr(m, "__version__", None)
    if v is None and name == "pypdfium2":
        try:
            import pypdfium2.version as pv
            v = getattr(pv, "PYPDFIUM_INFO", None)
        except Exception:
            v = None
    if v is None:
        try:
            from importlib import metadata
            v = metadata.version(name)
        except Exception:
            v = None
    return str(v) if v is not None else "?"


def pakete_pruefen():
    """Liste je Pflichtpaket: name, installiert, mindest, status ("ok" | "fehlt" | "veraltet" | "unbekannt")."""
    out = []
    for name, mindest in PAKET_MINDEST.items():
        v = paket_version(name)
        if v is None:
            st = "fehlt"
        else:
            t = version_tupel(v)
            st = "unbekannt" if not t else ("ok" if t >= version_tupel(mindest) else "veraltet")
        out.append({"name": name, "installiert": v, "mindest": mindest, "status": st})
    return out


def _open_pil():
    try:
        from PIL import Image, ImageOps, ImageSequence  # noqa: F401
    except ImportError:
        raise ImportProblem(SP.t('pk.079'))
    import PIL.Image
    PIL.Image.MAX_IMAGE_PIXELS = 400_000_000
    _pil_formate_beschraenken(PIL.Image)
    return PIL.Image


# 0.3.0: Pillow erkennt das Format am Inhalt, nicht an der Endung – eine als .jpg getarnte Datei würde sonst in einem der
# rund 40 übrigen Leser landen (darunter EPS, das Ghostscript startet, falls installiert). Zugelassen sind nur die Formate,
# die das Programm braucht (MPO = JPEG mit Zusatzbild, wie es viele Handys schreiben; HEIF kommt über pi-heif dazu).
PIL_FORMATE = ("JPEG", "MPO", "PNG", "TIFF", "BMP", "DIB", "WEBP", "GIF", "HEIF", "AVIF")


def _pil_formate_beschraenken(Image):
    try:
        Image.init()
        for name in [n for n in list(Image.OPEN) if n.upper() not in PIL_FORMATE]:
            Image.OPEN.pop(name, None)
        Image.ID[:] = [n for n in Image.ID if n.upper() in PIL_FORMATE]
    except Exception:                       # Beschränkung ist Schutz, kein Muss: Bilder gehen dann wie bisher
        log("Pillow-Formate konnten nicht beschränkt werden", exc=True)


def _register_heif():
    """0.7.2: bevorzugt pi-heif (nur Lesen, nur LGPL/BSD – das ist in der EXE eingebaut). Hat jemand in der
    Python-Variante stattdessen pillow-heif installiert, geht das weiterhin; der Name steht absichtlich als Text,
    damit PyInstaller es nicht in die EXE zieht (dessen Räder enthalten GPL-Code)."""
    import importlib
    for name in ("pi_heif", "pillow_heif"):
        try:
            importlib.import_module(name).register_heif_opener()
            return True
        except Exception:
            continue
    return False


def _iter_image_frames(path):
    """Liefert alle Seiten (Frames) einer Bilddatei als PIL-Bilder."""
    Image = _open_pil()
    from PIL import ImageSequence
    ext = Path(path).suffix.lower()
    if ext in (".heic", ".heif") and not _register_heif():
        raise ImportProblem((SP.t('kn.heic.exe') if getattr(sys, "frozen", False) else SP.t('kn.heic.paket'))
                            + " – " + SP.t('kn.heic.jpg'))
    try:
        im = Image.open(path)
        im.load() if getattr(im, "n_frames", 1) == 1 else None
    except Image.DecompressionBombError:
        raise ImportProblem(SP.t('pk.081'))
    except Exception as e:
        raise ImportProblem(SP.t('pk.082', name=e.__class__.__name__))
    try:
        n = getattr(im, "n_frames", 1)
        if n <= 1:
            yield im
        else:
            for i, fr in enumerate(ImageSequence.Iterator(im)):
                if i >= 500:
                    break
                yield fr.copy()
    finally:
        try:
            im.close()
        except Exception:
            pass


def _prepare_page(img, workdir, n, fixed_dpi=None):
    """Bild normalisieren und als JPEG ablegen. Rückgabe: (Dateiname, dpi)."""
    Image = _open_pil()
    from PIL import ImageOps
    try:
        img = ImageOps.exif_transpose(img) or img
    except Exception:
        pass
    mode = img.mode
    if mode in ("RGBA", "LA") or (mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, "white")
        bg.paste(rgba, mask=rgba.split()[-1])
        img = bg
    elif mode in ("I;16", "I;16L", "I;16B", "I"):
        img = img.point(lambda v: v * (1 / 256)).convert("L")
    elif mode not in ("RGB", "L"):
        img = img.convert("RGB")
    if fixed_dpi:
        dpi = int(fixed_dpi)
    else:
        long_side = max(img.size)
        if long_side > MAX_IMAGE_LONG_SIDE:
            f = MAX_IMAGE_LONG_SIDE / long_side
            img = img.resize((max(1, round(img.size[0] * f)), max(1, round(img.size[1] * f))),
                             Image.Resampling.LANCZOS)
        dpi = max(72, min(600, round(max(img.size) / 11.69)))
    name = f"p{n}.jpg"
    img.save(Path(workdir) / name, "JPEG", quality=85, dpi=(dpi, dpi), optimize=True)
    return name, dpi


def _image_pdf_without_ocr(workdir, jpg_name, dpi, n):
    Image = _open_pil()
    out = Path(workdir) / f"p{n}_plain.pdf"
    with Image.open(Path(workdir) / jpg_name) as im:
        im.load()
        im.save(out, "PDF", resolution=float(dpi), quality=85)
    return out


def _merge_pdfs(page_pdfs, out_path):
    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError:
        raise ImportProblem(SP.t('pk.083'))
    w = PdfWriter()
    for p in page_pdfs:
        r = PdfReader(str(p))
        for pg in r.pages:
            w.add_page(pg)
    with open(out_path, "wb") as f:
        w.write(f)


def make_pdf_from_images(sources, ocr, workdir, progress=None, cancel=None):
    """Bilder (eine oder mehrere Dateien, ggf. mehrseitig) -> eine durchsuchbare PDF."""
    lang = ocr.pick_lang() if ocr else None
    use_ocr = bool(ocr and lang)
    page_pdfs, texts, failed, gedreht = [], [], 0, []
    n = 0
    for src in sources:
        for frame in _iter_image_frames(src):
            if cancel and cancel():
                raise Cancelled()
            n += 1
            if progress:
                progress(SP.t('kn.ocr.seite_ocr' if use_ocr else 'kn.ocr.seite_pdf', n=n))
            if use_ocr:
                try:
                    pdf, text, grad, jpg, dpi = _ocr_mit_drehung(ocr, frame, workdir, n, None, lang)
                    page_pdfs.append(pdf)
                    texts.append(text)
                    if grad:
                        gedreht.append((n, grad))
                    continue
                except ImportProblem as e:
                    failed += 1
                    log(f"OCR Seite {n} fehlgeschlagen: {e}")
                except subprocess.TimeoutExpired:
                    failed += 1
                    log(f"OCR Seite {n}: Zeitüberschreitung")
            jpg, dpi = _prepare_page(frame, workdir, n)
            page_pdfs.append(_image_pdf_without_ocr(workdir, jpg, dpi, n))
            texts.append("")
    if not page_pdfs:
        raise ImportProblem(SP.t('pk.084'))
    out = Path(workdir) / "ergebnis.pdf"
    if len(page_pdfs) == 1:
        shutil.copy2(page_pdfs[0], out)
    else:
        _merge_pdfs(page_pdfs, out)
    warnings = []
    if not use_ocr:
        status = "fehlt"
    elif failed == n:
        status = "fehler"
    else:
        status = "ok"
        if failed:
            warnings.append(SP.t('kn.ocr.fehl_von', failed=failed, n=n))
    if gedreht:
        warnings.append(SP.t('kn.ocr.gedreht', liste=", ".join(SP.t('kn.ocr.s_grad', i=i, g=g) for i, g in gedreht)))
    return PdfResult(out, clean_text("\n\n".join(texts)), n, status, lang if use_ocr else "", warnings)


def _seite_bildanteil(page):
    """Anteil der Seitenfläche, den das größte Bild bedeckt (0..1). Scans: ~1,0. Fehler -> 0."""
    try:
        import pypdfium2.raw as pdfium_c
        w, h = page.get_size()
        if not (w > 0 and h > 0):
            return 0.0
        best = 0.0
        for o in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE], max_depth=2):
            grenzen = getattr(o, "get_bounds", None) or getattr(o, "get_pos")     # pypdfium2 5.x / 4.x
            left, bottom, right, top = grenzen()
            best = max(best, max(0.0, right - left) * max(0.0, top - bottom) / (w * h))
        return min(best, 1.0)
    except Exception:
        return 0.0


SCAN_BILDANTEIL = 0.85       # eine Seite gilt als Scan, wenn ein Bild mindestens so viel der Fläche bedeckt


def _ocr_mit_drehung(ocr, pil, workdir, nr, dpi, lang):
    """Texterkennung einer Seite (PIL-Bild; dpi=None -> aus der Bildgröße bestimmt).
    0.2.41: Liest sich das Ergebnis schlecht, wird geprüft, ob das Blatt verkehrt herum oder quer eingelegt war:
    zuerst mit der Ausrichtungserkennung von Tesseract (falls installiert), bei unbrauchbarem Ergebnis zusätzlich durch
    Ausprobieren von 180°, 90° und 270°. Eine Drehung wird nur übernommen, wenn der Text damit deutlich besser wird.
    Rückgabe: (Seiten-PDF, Text, Drehung in Grad im Uhrzeigersinn, Seitenbild-JPEG, dpi)."""
    jpg, d = _prepare_page(pil, workdir, nr, fixed_dpi=dpi)
    pdf, text = ocr.ocr_image(jpg, workdir, d, lang)
    q, n = text_qualitaet(text)
    if n < TEXTQ_MIN_ZEICHEN or q >= 0.8:
        return pdf, text, 0, jpg, d          # gut lesbar – oder (fast) leere Seite: Drehen hilft dann nicht
    Image = _open_pil()
    best = [q, pdf, text, 0, jpg]
    versucht = set()

    def versuch(grad, mindestens):
        versucht.add(grad)
        name = f"p{nr}r{grad}.jpg"
        try:
            with Image.open(Path(workdir) / jpg) as im:
                im.load()
                im.rotate(-grad, expand=True).save(Path(workdir) / name, "JPEG", quality=85, dpi=(d, d))
            pdf2, text2 = ocr.ocr_image(name, workdir, d, lang)
        except (ImportProblem, subprocess.TimeoutExpired, OSError) as e:
            log(f"OCR Seite {nr} gedreht ({grad}°) fehlgeschlagen: {e}")
            return
        q2, n2 = text_qualitaet(text2)
        if n2 >= TEXTQ_MIN_ZEICHEN and q2 >= best[0] + mindestens:
            best[:] = [q2, pdf2, text2, grad, name]

    aus = ocr.ausrichtung(jpg, workdir, d) if hasattr(ocr, "ausrichtung") else None
    if aus and aus[0] in (90, 180, 270) and aus[1] >= 1.5:
        versuch(aus[0], 0.10)
    if best[3] == 0 and best[0] < TEXTQ_UNBRAUCHBAR:
        for grad in (180, 90, 270):
            if grad not in versucht:
                versuch(grad, 0.15)
                if best[0] >= 0.8:
                    break
    return best[1], best[2], best[3], best[4], d


def _seite_render_dpi(page, dpi):
    """Auflösung zum Rendern einer Seite für die Texterkennung: Bei einer Scan-Seite nicht über die Auflösung des
    eingebetteten Bildes hinaus (Hochrechnen macht Schwarzweiß-Scans unschärfer – 200-dpi-EPSON-Scan: „3 0,95“ statt
    „30,95“), aber nicht unter 150 dpi."""
    try:
        import pypdfium2.raw as pdfium_c
        w, h = page.get_size()
        best = None
        for o in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE], max_depth=2):
            grenzen = getattr(o, "get_bounds", None) or getattr(o, "get_pos")
            left, bottom, right, top = grenzen()
            flaeche = max(0.0, right - left) * max(0.0, top - bottom)
            if flaeche < SCAN_BILDANTEIL * w * h:
                continue
            groesse = getattr(o, "get_px_size", None) or getattr(o, "get_size")
            px_w, px_h = groesse()
            nativ = min(px_w / ((right - left) / 72.0), px_h / ((top - bottom) / 72.0))
            best = nativ if best is None else max(best, nativ)
        if best and 140 <= best < dpi - 1:            # Rundung der Bildgröße: 150 dpi ergibt rechnerisch z. B. 149,99
            return max(150, int(round(best)))
    except Exception:
        pass
    return dpi


def _seiten_text(doc, i):
    t = ""
    page = doc[i]
    try:
        tp = page.get_textpage()
        try:
            t = tp.get_text_range() or ""
        finally:
            tp.close()
    except Exception:
        t = ""
    finally:
        try:
            page.close()
        except Exception:
            pass
    return t


def textebene_bewerten(text, bildanteil):
    """Warum (und ob) eine vorhandene Textebene neu erkannt werden soll: '' (gut), 'leer', 'unbrauchbar', 'maessig'."""
    if len(re.sub(r"\s+", "", text or "")) < MIN_TEXT_CHARS_PER_PAGE:
        return "leer"
    q, n = text_qualitaet(text)
    if q < TEXTQ_UNBRAUCHBAR:
        return "unbrauchbar"
    if n >= TEXTQ_MIN_ZEICHEN and q < TEXTQ_SCAN and bildanteil >= SCAN_BILDANTEIL:
        return "maessig"
    return ""


def make_pdf_from_pdf(src, ocr, workdir, dpi=300, progress=None, cancel=None, erzwingen=False):
    """PDF übernehmen; Seiten ohne Text per OCR durchsuchbar machen.
    0.2.41: Auch eine vorhandene, aber unbrauchbare Textebene (manche Scanner legen Zeichensalat in die PDF) wird
    erkannt und durch Tesseract ersetzt, ebenso eine mäßige Textebene auf Scan-Seiten, wenn Tesseract deutlich
    besser liest. erzwingen=True (Knopf „Texterkennung“): jede Seite neu erkennen; die vorhandene Textebene bleibt
    nur, wo sie nachweislich besser ist als das Ergebnis von Tesseract."""
    try:
        import pypdfium2 as pdfium
    except ImportError:
        raise ImportProblem(SP.t('pk.085'))
    try:
        doc = pdfium.PdfDocument(str(src))
    except Exception:
        raise ImportProblem(SP.t('pk.086'))
    try:
        n = len(doc)
        if n == 0:
            raise ImportProblem(SP.t('pk.087'))
        texts, grund = [], {}
        for i in range(n):
            t = _seiten_text(doc, i)
            texts.append(t)
            leer = len(re.sub(r"\s+", "", t)) < MIN_TEXT_CHARS_PER_PAGE
            if erzwingen:
                grund[i] = "leer" if leer else "erzwungen"
            elif leer:
                grund[i] = "leer"
            elif ocr is not None:
                anteil = 0.0
                q, nz = text_qualitaet(t)
                if nz >= TEXTQ_MIN_ZEICHEN and TEXTQ_UNBRAUCHBAR <= q < TEXTQ_SCAN:
                    page = doc[i]
                    try:
                        anteil = _seite_bildanteil(page)
                    finally:
                        try:
                            page.close()
                        except Exception:
                            pass
                g = textebene_bewerten(t, anteil)
                if g:
                    grund[i] = g
        out = Path(workdir) / "ergebnis.pdf"
        shutil.copy2(src, out)
        if not grund:
            return PdfResult(out, clean_text("\n\n".join(texts)), n, "vorhanden", "")
        lang = ocr.pick_lang() if ocr else None
        if not (ocr and lang):
            seiten_leer = any(g == "leer" for g in grund.values())
            return PdfResult(out, clean_text("\n\n".join(texts)), n, "fehlt" if seiten_leer else "vorhanden", "")
        need = sorted(grund)
        ocr_pdfs, failed, behalten, ersetzt, gedreht = {}, 0, [], [], []
        for k, i in enumerate(need, 1):
            if cancel and cancel():
                raise Cancelled()
            if progress:
                progress(SP.t('kn.ocr.seite_von', i=i + 1, n=n, k=k, m=len(need)))
            page = doc[i]
            try:
                seiten_dpi = _seite_render_dpi(page, dpi)
                pil = page.render(scale=seiten_dpi / 72.0).to_pil()
            finally:
                try:
                    page.close()
                except Exception:
                    pass
            try:
                pdf, text, grad, _jpg, _d = _ocr_mit_drehung(ocr, pil, workdir, i + 1, seiten_dpi, lang)
            except (ImportProblem, subprocess.TimeoutExpired) as e:
                failed += 1
                log(f"OCR Seite {i + 1} fehlgeschlagen: {e}")
                continue
            if grund[i] != "leer":
                q_alt, n_alt = text_qualitaet(texts[i])
                q_neu, n_neu = text_qualitaet(text)
                if n_neu < TEXTQ_MIN_ZEICHEN // 2:
                    q_neu = 0.0                      # Tesseract fand praktisch nichts – vorhandenen Text nicht wegwerfen
                spanne = -TEXTQ_BESSER if grund[i] == "erzwungen" else TEXTQ_BESSER
                if q_neu < q_alt + spanne:
                    behalten.append(i)
                    continue
                ersetzt.append((i, q_alt))
            ocr_pdfs[i] = pdf
            texts[i] = text
            if grad:
                gedreht.append((i, grad))
        warnings = []
        unbr = [(i, q) for i, q in ersetzt if q < TEXTQ_UNBRAUCHBAR]
        if unbr:
            warnings.append(SP.t('kn.ocr.unbrauchbar', seiten=_seiten_liste([i for i, _q in unbr]),
                                 q=round(min(q for _i, q in unbr) * 100)))
        mae = [i for i, q in ersetzt if grund[i] == "maessig"]
        if mae:
            warnings.append(SP.t('kn.ocr.maessig', seiten=_seiten_liste(mae)))
        neu = [i for i, q in ersetzt if grund[i] == "erzwungen" and q >= TEXTQ_UNBRAUCHBAR]
        if neu:
            warnings.append(SP.t('kn.ocr.ersetzt', seiten=_seiten_liste(neu)))
        if gedreht:
            warnings.append(SP.t('kn.ocr.gedreht', liste=", ".join(SP.t('kn.ocr.s_grad', i=i + 1, g=g) for i, g in gedreht)))
        if erzwingen and behalten:
            warnings.append(SP.t('kn.ocr.behalten', seiten=_seiten_liste(behalten)))
        if not ocr_pdfs:
            if failed:
                return PdfResult(out, clean_text("\n\n".join(texts)), n,
                                 "fehler" if any(grund[i] == "leer" for i in need) else "vorhanden", "",
                                 [SP.t('kn.ocr.fehlgeschlagen')])
            return PdfResult(out, clean_text("\n\n".join(texts)), n, "vorhanden", "", warnings)
        try:
            from pypdf import PdfReader, PdfWriter
            reader = PdfReader(str(src))
            w = PdfWriter()
            for i in range(n):
                if i in ocr_pdfs:
                    w.add_page(PdfReader(str(ocr_pdfs[i])).pages[0])
                else:
                    w.add_page(reader.pages[i])
            merged = Path(workdir) / "merged.pdf"
            with open(merged, "wb") as f:
                w.write(f)
            out = merged
        except Exception as e:
            log("PDF-Zusammenbau fehlgeschlagen", exc=True)
            return PdfResult(out, clean_text("\n\n".join(_seiten_text_alle(src) or texts)), n, "fehler", "",
                             [SP.t('kn.ocr.pdf_aufbau', e=e.__class__.__name__)])
        if failed:
            warnings.append(SP.t('kn.ocr.fehl', failed=failed))
        return PdfResult(out, clean_text("\n\n".join(texts)), n, "ok", lang, warnings)
    finally:
        try:
            doc.close()
        except Exception:
            pass


def _seiten_liste(idx):
    nrn = [i + 1 for i in sorted(idx)]
    return SP.t_n('kn.seiten_liste', len(nrn), liste=", ".join(map(str, nrn)))


def _seiten_text_alle(src):
    """Texte aller Seiten einer PDF (für den Rückfall, wenn der Neuaufbau scheitert); Fehler -> []."""
    try:
        import pypdfium2 as pdfium
        d = pdfium.PdfDocument(str(src))
        try:
            return [_seiten_text(d, i) for i in range(len(d))]
        finally:
            d.close()
    except Exception:
        return []


# ────────────────────────────────────────────────────────────────────────────
#  Import-Hilfen für Ordner / Eingang
# ────────────────────────────────────────────────────────────────────────────

_SKIP_NAMES = {"thumbs.db", "desktop.ini", ".ds_store"}
_SKIP_SUFFIX = (".tmp", ".part", ".crdownload", ".lnk")

def _combine_ocr_state(states):
    states = [x for x in states if x]
    if not states:
        return "vorhanden"
    for bad in ("fehlt", "fehler"):
        if bad in states:
            return bad
    return "vorhanden" if all(x == "vorhanden" for x in states) else "ok"


def concat_pdfs(pdfs, out):
    """Hängt PDF-Dateien zu einer zusammen; Rückgabe: Seitenzahl."""
    from pypdf import PdfReader, PdfWriter
    w = PdfWriter()
    for p in pdfs:
        r = PdfReader(str(p))
        if r.is_encrypted:
            raise ImportProblem(SP.t('pk.088', name=Path(p).name))
        for page in r.pages:
            w.add_page(page)
    with open(out, "wb") as f:
        w.write(f)
    return len(w.pages)


def pdf_seiten_ordnen(src, reihenfolge, out):
    """Schreibt die Seiten von src in der Reihenfolge reihenfolge (0-basierte Seitennummern) nach out."""
    from pypdf import PdfReader, PdfWriter
    r = PdfReader(str(src))
    if r.is_encrypted:
        raise ArchiveError(SP.t('pk.089'))
    n = len(r.pages)
    if sorted(reihenfolge) != list(range(n)):
        raise ArchiveError(SP.t('pk.090', n=n))
    w = PdfWriter()
    for i in reihenfolge:
        w.add_page(r.pages[i])
    with open(out, "wb") as f:
        w.write(f)
    return n


def pdf_seiten_auswahl(src, seiten, out):
    """Schreibt ausgewählte Seiten von src nach out. seiten: [(seitennummer 0-basiert, drehung 0/90/180/270), …]
    in der gewünschten Reihenfolge; die Drehung kommt zur vorhandenen Drehung der Seite hinzu."""
    from pypdf import PdfReader, PdfWriter
    r = PdfReader(str(src))
    if r.is_encrypted:
        raise ArchiveError(SP.t('pk.091'))
    n = len(r.pages)
    if not seiten:
        raise ArchiveError(SP.t('kn.seite_bleibt'))
    w = PdfWriter()
    for nr, rot in seiten:
        if not 0 <= nr < n:
            raise ArchiveError(SP.t('pk.092', w=nr + 1, n=n))
        if rot % 90:
            raise ArchiveError(SP.t('kn.drehung_90'))
        page = w.add_page(r.pages[nr])
        if rot % 360:
            page.rotate(rot % 360)
    with open(out, "wb") as f:
        w.write(f)
    return len(seiten)


def pdf_text(path):
    """Text aller Seiten (Textebene der PDF), Seiten durch Leerzeile getrennt."""
    try:
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(str(path))
    except Exception:
        return ""
    out = []
    try:
        for i in range(len(doc)):
            page = doc[i]
            try:
                tp = page.get_textpage()
                try:
                    out.append(tp.get_text_range() or "")
                finally:
                    tp.close()
            except Exception:
                out.append("")
            finally:
                page.close()
    finally:
        doc.close()
    return clean_text("\n\n".join(out))


def pdf_seitenzahl(path):
    from pypdf import PdfReader
    return len(PdfReader(str(path)).pages)


def make_pdf_merged(sources, ocr, workdir, dpi=300, progress=None, cancel=None, erzwingen=False):
    """PDF- und Bilddateien (in dieser Reihenfolge) -> EINE durchsuchbare PDF."""
    parts, group, n = [], [], 0

    def flush_images():
        nonlocal n
        if group:
            n += 1
            sub = Path(workdir) / f"teil{n}"
            sub.mkdir()
            parts.append(make_pdf_from_images(list(group), ocr, sub, progress, cancel))
            group.clear()

    for src in sources:
        if Path(src).suffix.lower() == ".pdf":
            flush_images()
            n += 1
            sub = Path(workdir) / f"teil{n}"
            sub.mkdir()
            parts.append(make_pdf_from_pdf(src, ocr, sub, dpi, progress, cancel, erzwingen=erzwingen))
        else:
            group.append(src)
    flush_images()
    out = Path(workdir) / "ergebnis.pdf"
    pages = concat_pdfs([x.pdf for x in parts], out)
    warnings = [w for x in parts for w in x.warnings]
    return PdfResult(out, clean_text("\n\n".join(x.text for x in parts if x.text)), pages,
                     _combine_ocr_state([x.ocr for x in parts]),
                     next((x.lang for x in parts if x.lang), ""), warnings)



def is_importable(path):
    n = Path(path).name
    low = n.lower()
    if n.startswith((".", "~$")) or low in _SKIP_NAMES or low.endswith(_SKIP_SUFFIX):
        return False
    ext = Path(path).suffix.lower()
    if ext in XML_EXT:              # 0.13.0: andere XML-Dateien (Einstellungen, Exporte) im Ordner nicht melden
        return ER.sieht_nach_erechnung_aus(path)
    return ext in SUPPORTED_EXT


_SEITENORDNER_SUFFIX = ("_files", "_dateien", "-dateien")
_SEITEN_HTML = (".html", ".htm", ".xhtml", ".mhtml", ".mht")


def is_seitenordner(path):
    """True für den Ressourcenordner einer gespeicherten Webseite: 'Seite_files' (auch
    '_Dateien'/'-Dateien') mit der zugehörigen 'Seite.html' daneben. Ohne die HTML-Datei
    gilt ein Ordner nicht als Webseitenordner (damit eigene Ordner nie versehentlich fehlen)."""
    p = Path(path)
    low = p.name.lower()
    for suf in _SEITENORDNER_SUFFIX:
        if low.endswith(suf) and len(p.name) > len(suf):
            base = p.name[:-len(suf)]
            for ext in _SEITEN_HTML:
                if (p.parent / (base + ext)).exists():
                    return True
    return False


def list_import_files(folder, recursive=True, skip_seitenordner=False, skipped=None):
    """Alle importierbaren Dateien; Unterordner, die mit '_' beginnen, werden übersprungen.
    skip_seitenordner: Ordner gespeicherter Webseiten auslassen (gemeldet in 'skipped')."""
    folder = Path(folder)
    out = []
    if not folder.is_dir():
        return out
    for dirpath, dirnames, filenames in os.walk(folder):
        keep = []
        for d in sorted(dirnames):
            if d.startswith(("_", ".")):
                continue
            if skip_seitenordner and is_seitenordner(Path(dirpath) / d):
                if skipped is not None:
                    skipped.append(Path(dirpath) / d)
                continue
            keep.append(d)
        dirnames[:] = keep
        for fn in sorted(filenames):
            p = Path(dirpath) / fn
            if is_importable(p):
                out.append(p)
        if not recursive:
            break
    return out


def stable_files(folder, state, min_age=5.0, now=None, skip_seitenordner=False):
    """Dateien, die seit >= min_age Sekunden unverändert sind und in zwei
    aufeinanderfolgenden Prüfungen dieselbe Größe hatten (Scanner schreibt noch?)."""
    now = time.time() if now is None else now
    ready, seen = [], {}
    for p in list_import_files(folder, skip_seitenordner=skip_seitenordner):
        try:
            st = p.stat()
        except OSError:
            continue
        key = str(p)
        sig = (st.st_size, st.st_mtime_ns)
        seen[key] = sig
        if st.st_size > 0 and now - st.st_mtime >= min_age and state.get(key) == sig:
            try:
                with open(p, "rb") as f:
                    f.read(1)
            except OSError:
                continue
            ready.append(p)
    state.clear()
    state.update(seen)
    return ready


def move_processed(base_folder, path, sub="_verarbeitet"):
    """Verschiebt eine Eingangsdatei in <Eingang>/<sub>/<relativer Pfad> (nie überschreiben)."""
    base_folder, path = Path(base_folder), Path(path)
    try:
        rel = path.relative_to(base_folder)
    except ValueError:
        rel = Path(path.name)
    dst = base_folder / sub / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        stem, suf = dst.stem, dst.suffix
        k = 2
        while dst.exists():
            dst = dst.with_name(f"{stem}_{k}{suf}")
            k += 1
    _retry(lambda: shutil.move(str(path), str(dst)))
    return dst


# ────────────────────────────────────────────────────────────────────────────
#  Archiv
# ────────────────────────────────────────────────────────────────────────────

_ID_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"
_ID_RE = re.compile(r"^[a-z0-9]{4,16}$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MAX_PATH = 235   # Windows-Grenze ohne Langpfad-Unterstützung: 260, mit Reserve

# ────────────────────────────────────────────────────────────────────────────
#  Eigene Felder (0.2.18): Betrag, Fälligkeit, … je Dokument
# ────────────────────────────────────────────────────────────────────────────

FELD_ARTEN = {"betrag": "Betrag (€)", "zahl": "Zahl", "datum": "Datum", "ja_nein": "Ja/Nein", "text": "Text"}
STANDARD_FELDER = [{"id": "betrag", "name": "Betrag", "art": "betrag"},
                   {"id": "faelligkeit", "name": "Fälligkeit", "art": "datum"}]
FELDER_MAX = 20
FELD_NAME_MAX = 30
FELD_TEXT_MAX = 200
_FELD_ID_RE = re.compile(r"^[a-z0-9_]{1,30}$")
_BEREICH_GRENZEN = (("von", ">="), ("bis", "<="))      # Bereichsfilter: Schlüssel der Bedingung und SQL-Vergleich
DATUM_FILTER_ID = "_datum"         # 1.7.0: reservierte Kennung für den Filter auf das Dokumentdatum (eigene Felder beginnen nie mit „_“)
_DATUM_DE_RE = re.compile(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$")
_REL_RE = re.compile(r"^heute(?:([+-])(\d{1,5}))?$")


_WAEHR_ALLE = "|".join(dict.fromkeys(t for _sym, a in SP.WAEHRUNGEN.values() for t in a.split("|")))
_ZAHL_PRAEFIX = re.compile(r"(?i)^(?:" + _WAEHR_ALLE + r")\s*")
_ZAHL_SUFFIX = re.compile(r"(?i)\s*(?:" + _WAEHR_ALLE + r")$")


def parse_zahl(v, fmt=None):
    """Liest eine Zahl in deutscher oder englischer Schreibweise: „1.234,56 €“, „12,5“, „1234.56“, „$1,234.56“,
    „-7,00“, „EUR 3,20“. Beide Trennzeichen: das letzte ist die Dezimalstelle. Nur eines (1.6.0, nach Formatwahl fmt, ohne Angabe
    das Programmformat): de „1.234“ = 1234 und „1,5“ = 1,5; en „1,234“ = 1234 und „1.234“ = 1,234 (ein Komma, das keine
    Dreiergruppe einleitet, gilt wie bisher als Dezimalkomma). ValueError bei Unlesbarem."""
    fmt = fmt if fmt in SP.FORMATE else SP.aktives_format()
    if isinstance(v, bool):
        raise ValueError(SP.t('pk.093'))
    if isinstance(v, (int, float)):
        x = float(v)
    else:
        s = str(v or "").replace(" ", " ").strip()
        s = _ZAHL_PRAEFIX.sub("", s)
        s = _ZAHL_SUFFIX.sub("", s)
        s = s.replace(" ", "").replace("'", "").replace("’", "")
        m = re.fullmatch(r"([+-]?)(\d[\d.,]*|[.,]\d+)", s)
        if not m:
            raise ValueError(SP.t('pk.094'))
        neg, body = m.group(1) == "-", m.group(2)
        englisch = fmt != "de"
        if "," in body and "." in body:
            dez = "," if body.rfind(",") > body.rfind(".") else "."
            tau = "." if dez == "," else ","
            body = body.replace(tau, "").replace(dez, ".")
        elif "," in body:
            if body.count(",") > 1:
                if not re.fullmatch(r"\d{1,3}(,\d{3})+", body):
                    raise ValueError(SP.t('pk.095'))
                body = body.replace(",", "")
            elif englisch and re.fullmatch(r"\d{1,3},\d{3}", body):
                body = body.replace(",", "")
            else:
                body = body.replace(",", ".")
        elif "." in body:
            if body.count(".") > 1:
                if not re.fullmatch(r"\d{1,3}(\.\d{3})+", body):
                    raise ValueError(SP.t('pk.096'))
                body = body.replace(".", "")
            elif not englisch and re.fullmatch(r"\d{1,3}(\.\d{3})+", body):
                body = body.replace(".", "")
        try:
            x = float(body)
        except ValueError:
            raise ValueError(SP.t('pk.097'))
        if neg:
            x = -x
    if not math.isfinite(x) or abs(x) >= 1e12:
        raise ValueError(SP.t('pk.098'))
    return x


_DATUM_SCHRAEG_RE = re.compile(r"^(\d{1,2})([/-])(\d{1,2})\2(\d{4})$")


def parse_datum(v, fmt=None):
    """„2026-10-15“ oder „15.10.2026“ → „2026-10-15“; ValueError bei Unlesbarem/Ungültigem. Mit Schrägstrich oder Bindestrich
    (1.6.0): „03/04/2026“ je nach Formatwahl fmt (ohne Angabe das Programmformat) 3. April (de, en-GB) oder 4. März (en-US);
    eine Zahl über 12 entscheidet selbst."""
    fmt = fmt if fmt in SP.FORMATE else SP.aktives_format()
    s = str(v or "").strip()
    m = _DATUM_DE_RE.match(s)
    if m:
        s = f"{int(m.group(3)):04d}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    else:
        m = _DATUM_SCHRAEG_RE.match(s)
        if m:
            d, mo = _tag_monat(int(m.group(1)), int(m.group(3)), fmt)
            s = f"{int(m.group(4)):04d}-{mo:02d}-{d:02d}"
    if not _DATE_RE.match(s):
        raise ValueError(SP.t('pk.099'))
    try:
        dt = datetime.date.fromisoformat(s)
    except ValueError:
        raise ValueError(SP.t('pk.100'))
    if dt.year < 1900 or dt.year > 2200:
        raise ValueError(SP.t('pk.101'))
    return s


def feld_id_aus_name(name, vorhandene=()):
    """Stabile technische Kennung aus dem Anzeigenamen („Fälligkeit“ → „faelligkeit“), eindeutig."""
    s = str(name or "").lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")[:24] or "feld"
    basis, n = s, 2
    while s in vorhandene:
        s = f"{basis}_{n}"
        n += 1
    return s


# ────────────────────────────────────────────────────────────────────────────
#  Fälligkeit und Vorschläge für Betrag/Fälligkeit aus dem Text (0.2.30)
# ────────────────────────────────────────────────────────────────────────────

def faellig_status(datum_iso, erledigt, heute, tage):
    """Status einer Fälligkeit: None (kein Datum), „erledigt“, „ueberfaellig“ (vor heute), „bald“ (heute bis heute+tage),
    sonst „spaeter“. Rückgabe: {"status": …, "tage": Tage bis zur Fälligkeit (negativ = überfällig seit …)}."""
    if not isinstance(datum_iso, str) or not _DATE_RE.match(datum_iso):
        return None
    try:
        d = datetime.date.fromisoformat(datum_iso)
    except ValueError:
        return None
    diff = (d - heute).days
    if erledigt:
        status = "erledigt"
    elif diff < 0:
        status = "ueberfaellig"
    elif diff <= tage:
        status = "bald"
    else:
        status = "spaeter"
    return {"status": status, "tage": diff}


def _lc(s):
    """Klein, ä→ae usw. – für Schlüsselwort-Vergleiche in Vorschlägen."""
    return str(s or "").lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")


_LEER_TAU = "   "          # Leerzeichen, geschütztes und schmales geschütztes Leerzeichen als Tausendertrenner
_BETRAG_DE = re.compile(r"(?<![\w.,])(?:(€|eur(?:o)?\b)\s*)?(-?\d{1,3}(?:[   ]\d{3})+,\d{2}|-?\d{1,3}(?:\.\d{3})+,\d{2}|-?\d+,\d{2})(?![\d])(?:\s*(€|eur(?:o)?\b))?", re.I)
_BETRAG_PUNKT = re.compile(r"(?<![\w.,])(?:(€|eur(?:o)?\b)\s*(\d{1,7}\.\d{2})(?![\d.,])|(\d{1,7}\.\d{2})(?![\d.,])\s*(€|eur(?:o)?\b))", re.I)
# schwächere Formen (nur mit Schlüsselwort, Abzug im Ergebnis): Punktformat ohne Euro-Zeichen, OCR-Leerzeichen nach dem Komma,
# ganze Euro-Beträge („119 €“, „119,-“, „119,– EUR“)
_BETRAG_PUNKT_OHNE = re.compile(r"(?<![\w.,])(\d{1,7}\.\d{2})(?![\d.,])")
_BETRAG_OCR_KOMMA = re.compile(r"(?<![\w.,])(\d{1,3}(?:\.\d{3})+|\d{1,7}),[  ]{1,2}(\d{2})(?![\d])")
_BETRAG_GANZ = re.compile(r"(?<![\w.,])(\d{1,3}(?:\.\d{3})+|\d{1,7})\s*(?:,\s?[-–—]{1,2}\s*(?:€|eur(?:o)?\b)?|(?:€|eur(?:o)?\b))(?![\d,])", re.I)
_BETRAG_ZEILE_BETRAG = re.compile(r"(?<![\w.,])(?:€|eur(?:o)?\b)?\s*-?(?:\d{1,3}(?:[   .]\d{3})*|\d+)(?:[.,]\s?\d{2}|,\s?[-–—]{1,2})?\s*(?:€|eur(?:o)?\b)?(?![\w])", re.I)

# 1.6.0: Die Muster oben gelten für Euro (Vorgabe). Für die Standardwährung des Programms (Einstellungen → Darstellung) werden
# sie aus demselben Quelltext abgeleitet, indem die Euro-Erkennung („€“ oder „EUR“) durch die der gewählten Währung ersetzt wird;
# für Euro ergibt das genau die obigen Muster. Dazu kommt die englische Schreibweise mit Tausenderkomma („1,234.56“) und je
# Währung die Erkennung fremder Währungszeichen neben einem Betrag (solche Beträge werden nie vorgeschlagen).
_EUR_ALT = "€|eur(?:o)?\\b"
_BETRAG_EN = (r"(?<![\w.,])(?:(\x00)\s*)?(-?\d{1,3}(?:[,'’]\d{3})+\.\d{2})(?![\d.,])(?:\s*(\x00))?")
_betrag_rx_cache = {}


def _betrag_muster(code=None):
    """Mustersatz für die Währung `code` (Vorgabe: Standardwährung des Programms), zwischengespeichert."""
    code = code or SP.aktive_waehrung()
    r = _betrag_rx_cache.get(code)
    if r is None:
        w = SP.WAEHRUNGEN[code][1]
        eigene = set(w.split("|"))
        andere = "|".join(dict.fromkeys(t for c, (_sym, a) in SP.WAEHRUNGEN.items() if c != code
                                        for t in a.split("|") if t not in eigene))

        def ab(rx):
            return re.compile(rx.pattern.replace(_EUR_ALT, "\x00").replace("\x00", w), re.I)
        r = {"de": ab(_BETRAG_DE), "punkt": ab(_BETRAG_PUNKT), "ganz": ab(_BETRAG_GANZ),
             "en": re.compile(_BETRAG_EN.replace("\x00", w), re.I),
             "ocr_w": re.compile(r"\s*(?:" + w + r")", re.I),
             "w_sub": re.compile("|".join(("\\b" + t if t[:1].isalpha() else t) for t in w.split("|")), re.I),
             "pre": re.compile(r"(?:" + andere + r")\s*$", re.I), "post": re.compile(r"^\s*(?:" + andere + r")", re.I)}
        _betrag_rx_cache[code] = r
    return r


def _fremde_waehrung(zeile, von, bis, rx):
    """True, wenn direkt vor oder nach dem Betrag das Zeichen einer anderen als der Standardwährung steht."""
    return bool(rx["pre"].search(zeile[max(0, von - 12):von]) or rx["post"].match(zeile[bis:bis + 12]))


# (Muster, Punkte, Bezeichnung) – das nächste/stärkste Schlüsselwort im Zeilenumfeld bestimmt die Bewertung
_BETRAG_PLUS = (
    (r"gesamtbetrag", 100, "Gesamtbetrag"), (r"rechnungsbetrag", 100, "Rechnungsbetrag"),
    (r"endbetrag", 100, "Endbetrag"), (r"zahlbetrag", 100, "Zahlbetrag"),
    (r"zu\s+zahlende[rn]?\s+betrag", 100, "zu zahlender Betrag"), (r"zu\s+zahlen", 95, "zu zahlen"),
    (r"gesamtsumme", 95, "Gesamtsumme"), (r"rechnungssumme", 95, "Rechnungssumme"), (r"endsumme", 95, "Endsumme"),
    (r"ueberweisungsbetrag", 95, "Überweisungsbetrag"), (r"offene[rn]?\s+betrag", 95, "offener Betrag"),
    (r"offene\s+forderung", 90, "offene Forderung"), (r"summe\s+brutto", 90, "Summe brutto"),
    (r"brutto\s*-?\s*gesamt", 90, "Brutto gesamt"), (r"gesamt\s*-?\s*brutto", 90, "Gesamt brutto"),
    (r"bruttobetrag", 75, "Bruttobetrag"), (r"gesamt(?![a-z])", 70, "Gesamt"), (r"total(?![a-z])", 70, "Total"),
    (r"insgesamt", 70, "insgesamt"), (r"forderung", 70, "Forderung"), (r"saldo", 60, "Saldo"),
    (r"brutto(?![a-z])", 55, "Brutto"), (r"summe", 55, "Summe"), (r"betrag", 45, "Betrag"),
    (r"zahlbar", 40, "zahlbar"), (r"faellig", 40, "fällig"),
    # 1.6.0: englische Stichwörter (Bezeichnung = das gefundene Stichwort)
    (r"amount\s+due", 100, "amount due"), (r"balance\s+due", 100, "balance due"), (r"total\s+due", 100, "total due"),
    (r"grand\s+total", 100, "grand total"), (r"invoice\s+total", 100, "invoice total"),
    (r"amount\s+payable", 100, "amount payable"), (r"total\s+payable", 100, "total payable"),
    (r"total\s+amount(?:\s+(?:due|payable))?", 95, "total amount"), (r"amount\s+to\s+pay", 95, "amount to pay"),
    (r"(?:please\s+)?pay\s+(?:this\s+amount|the\s+amount)?", 90, "please pay"), (r"total\s+invoice", 90, "total invoice"),
    (r"balance", 60, "balance"), (r"amount", 45, "amount"), (r"payable", 40, "payable"),
    (r"(?<![a-z])due(?![a-z])", 40, "due"),
)
_BETRAG_MINUS = (
    (r"netto", -45), (r"zwischensumme", -60), (r"mwst", -35), (r"mehrwertsteuer", -35), (r"umsatzsteuer", -35),
    (r"(?<![a-z])ust(?![a-z])", -35), (r"steuerbetrag", -35), (r"rabatt", -40), (r"skonto", -40),
    (r"anzahlung", -30), (r"einzelpreis", -50), (r"stueckpreis", -50), (r"pro\s+stueck", -50),
    (r"bereits\s+bezahlt", -40), (r"abzueglich", -30), (r"zinsen", -25), (r"mahngebuehr", -25),
    # 1.6.0: englisch
    (r"sub\s*-?\s*total", -60), (r"(?<![a-z])net(?![a-z])", -45), (r"(?<![a-z])vat(?![a-z])", -35),
    (r"(?<![a-z])gst(?![a-z])", -35), (r"sales\s+tax", -35), (r"(?<![a-z])tax(?![a-z])(?!\s+invoice)", -35),
    (r"discount", -40), (r"deposit", -30), (r"down\s+payment", -30), (r"unit\s+price", -50), (r"price\s+per", -50),
    (r"per\s+unit", -50), (r"(?<![a-z])each(?![a-z])", -50), (r"already\s+paid", -40), (r"interest", -25),
    (r"late\s+fee", -25),
)
_STEUER_WORT = r"(?:mwst|mehrwertsteuer|umsatzsteuer|ust|steuer|vat|gst|tax)"
# „Gesamtbetrag incl. MwSt“ = Bruttobetrag (Zahlbetrag); „zzgl./ohne MwSt“ = Nettobetrag
_BETRAG_BRUTTO_HINWEIS = re.compile(r"(?:incl(?:uding)?|inkl|einschl|inklusive|einschliesslich|mit|with)\.?\s*(?:der\s+)?(?:gesetzl\w*\s+)?(?:\d{1,2}\s*%\s*)?" + _STEUER_WORT)
_BETRAG_NETTO_HINWEIS = re.compile(r"(?:zzgl|exkl|excl(?:uding)?|ohne|plus|zuzueglich|exklusive|before|less)\.?\s*(?:der\s+)?(?:gesetzl\w*\s+)?(?:\d{1,2}\s*%\s*)?" + _STEUER_WORT)
_BETRAG_STEUER_MINUS = {r"mwst", r"mehrwertsteuer", r"umsatzsteuer", r"(?<![a-z])ust(?![a-z])", r"steuerbetrag",
                        r"(?<![a-z])vat(?![a-z])", r"(?<![a-z])gst(?![a-z])", r"sales\s+tax", r"(?<![a-z])tax(?![a-z])(?!\s+invoice)"}
_BETRAG_PLUS_RE = [(re.compile(p), s, b) for p, s, b in _BETRAG_PLUS]
_BETRAG_MINUS_RE = [(re.compile(p), s) for p, s in _BETRAG_MINUS]
_BETRAG_MINUS_OHNE_STEUER_RE = [(re.compile(p), s) for p, s in _BETRAG_MINUS if p not in _BETRAG_STEUER_MINUS]


def _betrag_float(s):
    try:
        return parse_zahl(s)
    except ValueError:
        return None


def _betrag_zeilenart(zeile):
    """'leer' | 'betrag' (Zeile besteht fast nur aus einem Betrag) | 'label' (Buchstaben, kein Betrag) | 'misch'."""
    z = zeile.strip()
    if not z:
        return "leer"
    buchst = sum(c.isalpha() for c in z)
    rest = _betrag_muster()["w_sub"].sub("", z)
    hat_zahl = bool(re.search(r"\d", rest))
    if hat_zahl and sum(c.isalpha() for c in rest) < 2:
        return "betrag"
    if buchst >= 3 and not re.search(r"\d+[.,]\s?\d{2}(?!\d)", z):
        return "label"
    return "misch"


def _betrag_spalten_label(zeilen):
    """Tabellen-/Spaltenlayout: stehen die Bezeichnungen („Netto“, „MwSt“, „Gesamtbetrag“) als Block über einem Block reiner
    Betragszeilen (so liefern manche PDF-Textebenen und OCR-Ergebnisse Tabellen), gehört der k-te Betrag zur k-ten Bezeichnung
    (von unten ausgerichtet). Ergebnis: {Zeilenindex: Bezeichnungstext}."""
    arten = [_betrag_zeilenart(z) for _, z in zeilen]
    out, i, n = {}, 0, len(zeilen)
    while i < n:
        if arten[i] != "betrag":
            i += 1
            continue
        betr, j = [], i                                       # Block aus Betragszeilen (Leerzeilen dazwischen erlaubt)
        while j < n and arten[j] in ("betrag", "leer"):
            if arten[j] == "betrag":
                betr.append(j)
            j += 1
        labels, k = [], i - 1                                 # Block aus Bezeichnungszeilen direkt darüber
        while k >= 0 and arten[k] in ("label", "leer") and len(labels) < 14:
            if arten[k] == "label":
                labels.append(k)
            k -= 1
        labels.reverse()
        if len(betr) >= 2 and len(labels) >= len(betr):
            for pos, idx in enumerate(betr):
                out[idx] = zeilen[labels[len(labels) - len(betr) + pos]][1]
        i = j
    return out


POSITIONSSUMME_PUNKTE = 100                      # Betrag = Summe der Positionszeilen darüber (0.12.1)


def _betrag_positionssummen(zeilen):
    """{Zeilenindex: Betrag} für Zeilen, deren letzter Euro-Betrag der Summe der letzten Beträge von mindestens zwei
    unmittelbar davorstehenden Betragszeilen entspricht (Positionen einer Rechnung; höchstens 30 Zeilen zurück).
    Zeilen ohne Euro-Betrag (leere Zeilen, „ - €“) werden übersprungen. Gleiche Positionen zählen mehrfach."""
    letzte = {}
    rx_de = _betrag_muster()["de"]
    for idx, (_, zeile) in enumerate(zeilen):
        werte = [(m.start(), _betrag_float(m.group(2))) for m in rx_de.finditer(zeile)
                 if (m.group(1) or m.group(3)) and not re.match(r"\s*%", zeile[m.end():m.end() + 3])]
        werte = [(a, w) for a, w in werte if w is not None and w > 0]
        if werte:
            letzte[idx] = round(werte[-1][1], 2)
    out = {}
    for idx, wert in letzte.items():
        summe, n = 0.0, 0
        for j in range(idx - 1, max(-1, idx - 31), -1):
            if j not in letzte:
                continue
            summe += letzte[j]
            n += 1
            if n >= 2 and abs(summe - wert) < 0.005:
                out[idx] = wert
                break
            if summe > wert + 0.005:
                break
    return out


def betrag_vorschlaege(text, max_n=3):
    """Mögliche Gesamt-/Rechnungsbeträge aus dem Text (deutsche Schreibweise „1.234,56 €“). Beste zuerst:
    [{"wert": 1234.56, "anzeige": "1.234,56 €", "grund": "Gesamtbetrag", "punkte": 100}, …]. Heuristik –
    ein Vorschlag ist nie sicher; gespeichert wird erst, wenn der Nutzer ihn übernimmt.
    Erkannt werden auch: Tausenderleerzeichen („1 234,56“), Beträge in der Zeile unter der Bezeichnung (auch nach Leerzeilen),
    Tabellen mit getrennten Spalten, Punktformat ohne €, OCR-Leerzeichen („119, 00“) und ganze Euro-Beträge („119 €“, „119,-“)."""
    text = str(text or "")
    if not text.strip():
        return []
    zeilen, pos = [], 0
    for z in text.split("\n"):
        zeilen.append((pos, z))
        pos += len(z) + 1
    gesamt = max(len(text), 1)
    spalten = _betrag_spalten_label(zeilen)
    rx = _betrag_muster()
    kandidaten = {}
    possumme = _betrag_positionssummen(zeilen)
    kandidaten = {}
    for idx, (start, zeile) in enumerate(zeilen):
        treffer, belegt = [], []                               # (von, bis, roh, mit_euro, abzug, stark_noetig)

        def frei(v, b):
            return all(b <= v2 or v >= b2 for v2, b2 in belegt)

        for m in rx["de"].finditer(zeile):
            if re.match(r"\s*%", zeile[m.end():m.end() + 3]):
                continue                                       # Prozentangabe, kein Betrag
            treffer.append((m.start(), m.end(), m.group(2), bool(m.group(1) or m.group(3)), 0, False))
            belegt.append((m.start(), m.end()))
        for m in rx["en"].finditer(zeile):                     # 1.6.0: „1,234.56“ (Tausenderkomma); ohne Währungszeichen schwach
            if frei(m.start(), m.end()) and not re.match(r"\s*%", zeile[m.end():m.end() + 3]):
                mit = bool(m.group(1) or m.group(3))
                treffer.append((m.start(), m.end(), m.group(2), mit, 0 if mit else -10, False))
                belegt.append((m.start(), m.end()))
        for m in rx["punkt"].finditer(zeile):
            if frei(m.start(), m.end()):
                treffer.append((m.start(), m.end(), m.group(2) or m.group(3), True, 0, False))
                belegt.append((m.start(), m.end()))
        for m in _BETRAG_OCR_KOMMA.finditer(zeile):
            if frei(m.start(), m.end()) and not re.match(r"\s*(%|stk|st[uü]ck|x\b)", zeile[m.end():m.end() + 7], re.I):
                treffer.append((m.start(), m.end(), m.group(1) + "," + m.group(2), bool(rx["ocr_w"].match(zeile[m.end():m.end() + 5])), -10, True))
                belegt.append((m.start(), m.end()))
        for m in rx["ganz"].finditer(zeile):
            if frei(m.start(), m.end()):
                treffer.append((m.start(), m.end(), m.group(1), True, -5, True))
                belegt.append((m.start(), m.end()))
        for m in _BETRAG_PUNKT_OHNE.finditer(zeile):
            if (frei(m.start(), m.end()) and not re.search(r"\d\.\d{2}\.\d", zeile[max(0, m.start() - 1):m.end() + 3])
                    and not re.match(r"\s*(%|stk\b|st[uü]ck|kg\b|mm\b|cm\b|m\b|l\b|h\b|std\b|x\b|uhr)", zeile[m.end():m.end() + 7], re.I)):
                treffer.append((m.start(), m.end(), m.group(1), False, -10, False))
                belegt.append((m.start(), m.end()))
        vorher_ende = 0
        # 1.6.0: Betrag mit dem Zeichen einer anderen Währung als der Standardwährung daneben wird nie vorgeschlagen
        treffer = [t for t in treffer if t[3] or not _fremde_waehrung(zeile, t[0], t[1], rx)]
        for s, e, roh, mit_euro, abzug, stark_noetig in sorted(treffer):
            # Umfeld: ganze Zeile; stehen mehrere Beträge in der Zeile, zählt die Bezeichnung direkt vor dem Betrag;
            # steht außer dem Betrag fast nichts in der Zeile, zählt die Bezeichnung darüber
            # (Tabellenblock, sonst die nächste nichtleere Zeile davor, höchstens 3 Zeilen zurück)
            rest = (zeile[:s] + " " + zeile[e:])
            segment = zeile[vorher_ende:s]
            umfeld = _lc(segment) if len(treffer) >= 2 and sum(c.isalpha() for c in segment) >= 3 else _lc(zeile)
            vorher_ende = e
            ueber = False                                      # Bezeichnung stammt aus der Zeile darüber (Spaltenkopf)
            if idx in spalten:
                umfeld = _lc(spalten[idx]) + " " + umfeld
            elif sum(c.isalpha() for c in rest) < 3:
                for j in range(idx - 1, max(-1, idx - 4), -1):
                    vor = zeilen[j][1]
                    if not vor.strip():
                        continue
                    if _betrag_zeilenart(vor) in ("label", "misch"):
                        umfeld = _lc(vor) + " " + umfeld
                        ueber = True
                    break
            plus = max(((p, b) for rx, p, b in _BETRAG_PLUS_RE if rx.search(umfeld)), default=None)
            if ueber and plus is not None and plus[0] >= 95:
                # 0.12.4: Spaltenkopf „+ MwSt.Betrag … Endbetrag“: Was VOR dem starken Stichwort steht, sind andere Spalten
                # und wertet den Betrag unter „Endbetrag“ nicht ab; „Endbetrag netto“ (danach) schon.
                umfeld = umfeld[min(m.start() for rx, p, b in _BETRAG_PLUS_RE if b == plus[1] for m in [rx.search(umfeld)] if m):]
            if _BETRAG_BRUTTO_HINWEIS.search(umfeld):
                # „Gesamtbetrag incl. MwSt“ ist der Bruttobetrag: das Wort MwSt wertet hier nicht ab, sondern auf
                minus = min((p for rx, p in _BETRAG_MINUS_OHNE_STEUER_RE if rx.search(umfeld)), default=0) + 15
            else:
                minus = min((p for rx, p in _BETRAG_MINUS_RE if rx.search(umfeld)), default=0)
                if _BETRAG_NETTO_HINWEIS.search(umfeld):
                    minus -= 20                                # „zzgl. MwSt“: Nettobetrag
            if plus is None and not mit_euro:
                continue                                       # ohne Stichwort nur Beträge mit Euro-Zeichen
            if stark_noetig and (plus is None or plus[0] < 70):
                continue                                       # schwache Schreibweise nur bei eindeutigem Schlüsselwort
            if plus is None and abzug < 0:
                continue
            if roh and any(c in _LEER_TAU for c in roh):
                # „2 100,00“ kann „2100,00“ oder Menge 2 + „100,00“ sein: zusammenfügen nur bei eindeutigem Schlüsselwort
                if plus is not None and plus[0] >= 70:
                    roh = re.sub("[" + _LEER_TAU + "]", "", roh)
                else:
                    roh = re.split("[" + _LEER_TAU + "]", roh)[-1]
            wert = _betrag_float(roh)
            if wert is None or abs(wert) < 0.01 or abs(wert) >= 10_000_000:
                continue
            punkte = (plus[0] if plus else 5) + minus + (10 if mit_euro else 0) + abzug + round(10 * (start + s) / gesamt)
            grund = plus[1] if plus else SP.t('kn.erk.betrag_euro' if SP.aktive_waehrung() == "EUR" else 'kn.erk.betrag_waehrung')
            schluessel = round(wert, 2)
            alt = kandidaten.get(schluessel)
            if alt is None:
                alt = kandidaten[schluessel] = {"wert": schluessel, "punkte": punkte, "grund": grund, "n": 1, "pos": False}
            else:
                alt["n"] += 1
                if punkte > alt["punkte"]:
                    alt["punkte"], alt["grund"] = punkte, grund
            if possumme.get(idx) == schluessel and mit_euro:
                alt["pos"] = True
    # Beziehung Netto → Brutto: Ein Betrag, der einem anderen plus 19 % bzw. 7 % entspricht, ist der Bruttobetrag (Zahlbetrag);
    # steht beides unter „Gesamtbetrag“, soll der Brutto-Betrag gewinnen (z. B. „Gesamtbetrag 120,00“ / „Gesamtbetrag incl. MwSt 142,80“)
    werte = [k["wert"] for k in kandidaten.values()]
    for k in kandidaten.values():
        if any(w > 0 and k["wert"] > 0 and abs(k["wert"] - w * f) <= 0.02 for w in werte for f in (1.19, 1.07)):
            k["punkte"] += 25
            k["grund"] += " (netto + MwSt)"
        elif any(w > 0 and k["wert"] > 0 and abs(w - k["wert"] * f) <= 0.02 for w in werte for f in (1.19, 1.07)):
            k["punkte"] -= 10
    # 0.12.1: Entspricht ein Betrag der Summe der Positionszeilen darüber, ist er sehr wahrscheinlich die Endsumme – auch wenn nur
    # „Zwischensumme“ oder „Netto“ davorsteht (Händler ohne Steuerausweis, kein „Gesamtbetrag“). Nur wenn kein anderer Betrag
    # ähnlich stark bewertet ist (sonst entscheidet das Schlüsselwort); mehrere solche Beträge bleiben gleich stark (= nicht eindeutig).
    pos_summe = [k for k in kandidaten.values() if k["pos"]]
    if pos_summe and not any(not k["pos"] and k["punkte"] >= POSITIONSSUMME_PUNKTE - 10 for k in kandidaten.values()):
        for k in pos_summe:
            if k["punkte"] < POSITIONSSUMME_PUNKTE:
                k["punkte"], k["grund"] = POSITIONSSUMME_PUNKTE, "Summe der Positionen"
            else:
                k["grund"] += " (= Summe der Positionen)"
    elif pos_summe:
        for k in pos_summe:
            k["grund"] += " (= Summe der Positionen)"
    for k in kandidaten.values():
        k["punkte"] += min(6, 2 * (k["n"] - 1))               # Gesamtbeträge stehen oft mehrfach (Rechnung, Überweisungsträger)
    rang = sorted(kandidaten.values(), key=lambda k: (-k["punkte"], -abs(k["wert"])))
    out = []
    beste = rang[0]["punkte"] if rang else 0
    for k in rang[:max_n]:
        # weitere Vorschläge nur, wenn sie nicht weit abgeschlagen sind (weniger Rauschen)
        if k["punkte"] <= 0 or (out and k["punkte"] < max(40, 0.5 * beste)):
            continue
        out.append({"wert": k["wert"], "anzeige": SP.betrag_anzeige(k["wert"]),
                    "grund": k["grund"], "punkte": k["punkte"]})
    return out


_FAELLIG_PLUS = (
    (r"faelligkeitsdatum", 100, "Fälligkeitsdatum"), (r"faelligkeit", 95, "Fälligkeit"),
    (r"faellig(?:\s+(?:am|bis|zum|ab|spaetestens))?", 95, "fällig"),
    (r"zahlbar\s+(?:bis|spaetestens)(?:\s+zum)?", 100, "zahlbar bis"),
    (r"zahlung\s+(?:bis|spaetestens|erbeten\s+bis)", 95, "Zahlung bis"),
    (r"zahlungsziel", 95, "Zahlungsziel"), (r"zahlungsfrist", 95, "Zahlungsfrist"), (r"zahlungstermin", 90, "Zahlungstermin"),
    (r"zahlen\s+sie\s+(?:bitte\s+)?(?:den\s+betrag\s+)?(?:bis|spaetestens)(?:\s+zum)?", 95, "zahlen Sie bis"),
    (r"ueberweisen\s+sie[^.\n]{0,50}?(?:bis|spaetestens)(?:\s+zum)?", 90, "überweisen Sie bis"),
    (r"begleichen[^.\n]{0,50}?(?:bis|spaetestens)(?:\s+zum)?", 90, "begleichen bis"),
    (r"spaetestens(?:\s+(?:bis|zum|am))?", 80, "spätestens"), (r"frist", 70, "Frist"),
    # 1.6.0: englische Stichwörter (Bezeichnung = das gefundene Stichwort)
    (r"due\s+date", 100, "due date"), (r"payment\s+due(?:\s+(?:date|by|on))?", 100, "payment due"),
    (r"payable\s+(?:by|on|before)", 100, "payable by"), (r"balance\s+due(?:\s+(?:on|by|date))?", 95, "balance due"),
    (r"(?<![a-z])due\s+(?:on|by)", 95, "due on"), (r"pay\s+(?:by|before)", 95, "pay by"),
    (r"pay(?:ment)?\s+no\s+later\s+than", 95, "no later than"), (r"no\s+later\s+than", 80, "no later than"),
    (r"paid\s+(?:by|before|within)", 80, "paid by"), (r"deadline", 70, "deadline"),
    (r"(?<![a-z])due(?![a-z])", 85, "due"),
)
_FAELLIG_MINUS = (
    r"rechnungsdatum", r"datum\s+der\s+rechnung", r"lieferdatum", r"leistungsdatum", r"leistungszeitraum",
    r"abrechnungszeitraum", r"zeitraum", r"geboren", r"geburtsdatum", r"vertragsbeginn", r"vertragsende",
    r"kuendigung", r"kuendigungsfrist", r"ausstellungsdatum", r"belegdatum", r"bestelldatum", r"auftragsdatum",
    r"(?:war|wurde)\s+faellig(?:\s+(?:am|bis|zum|seit))?", r"faellig\s+(?:war|gewesen)(?:\s+(?:am|bis|zum|seit))?",
    r"seit\s+dem", r"vom\s*$",
    # 1.6.0: englisch
    r"invoice\s+date", r"date\s+of\s+invoice", r"issue\s+date", r"date\s+of\s+issue", r"(?<![a-z])issued", r"order\s+date",
    r"date\s+of\s+order", r"delivery\s+date", r"date\s+of\s+delivery", r"shipping\s+date", r"service\s+date",
    r"date\s+of\s+service", r"service\s+period", r"billing\s+period", r"statement\s+(?:date|period)", r"(?<![a-z])period",
    r"date\s+of\s+birth", r"birth\s*date", r"(?<![a-z])born", r"start\s+date", r"end\s+date", r"effective\s+date",
    r"contract\s+(?:start|end)", r"(?:was|were)\s+due(?:\s+(?:on|by|since))?", r"due\s+since", r"since\s*$", r"from\s*$",
    r"(?<![a-z])dated", r"expir\w*", r"valid\s+(?:until|through|from)", r"as\s+of",
)
_FAELLIG_PLUS_RE = [(re.compile(p), s, b) for p, s, b in _FAELLIG_PLUS]
_FAELLIG_MINUS_RE = [re.compile(p) for p in _FAELLIG_MINUS]
_RE_DM_OHNE_JAHR = re.compile(r"(?<![\d.])(\d{1,2})\.(\d{1,2})\.(?![\d.]\d|\d)")
_RE_REL_TAGE = (
    re.compile(r"zahlbar\s+(?:innerhalb\s+von|binnen|in)\s+(\d{1,3})\s+(kalender|werk|bank)?(?:arbeits)?tag"),
    re.compile(r"(?:zahlungsziel|zahlungsfrist)\s*:?\s*(\d{1,3})\s+(kalender|werk|bank)?(?:arbeits)?tag"),
    re.compile(r"(?:innerhalb\s+von|binnen)\s+(\d{1,3})\s+(kalender|werk|bank)?(?:arbeits)?tage?n?\s+(?:netto|nach|ab|ohne\s+abzug)"),
    re.compile(r"(\d{1,3})\s+()tage\s+netto"), re.compile(r"netto\s+(?:zahlbar\s+)?(?:innerhalb\s+von\s+)?(\d{1,3})\s+()tage"),
    # 1.6.0: englisch („payable within 14 days“, „net 30“, „30 days net“, „payment terms: 30 days“)
    re.compile(r"(?:payable|payment\s+due|due)\s+(?:within|in)\s+(\d{1,3})\s+(calendar\s+|working\s+|business\s+)?days?"),
    re.compile(r"payment\s+terms?\s*:?\s*(?:net\s*)?(\d{1,3})\s+()days?"),
    re.compile(r"(?<![a-z])net\s*(\d{1,3})()(?![\d%])(?![.,]\d)(?!\s*(?:%|eur|usd|gbp|chf|[€$£]))"),
    re.compile(r"(\d{1,3})\s+()days?\s+net"),
)
_SKONTO_EN = re.compile(r"early[\s-]*payment|cash\s+discount|prompt\s+payment|settlement\s+discount")


def faelligkeit_vorschlaege(text, basis="", heute=None, max_n=3, fmt=None):
    """Mögliche Fälligkeitsdaten aus dem Text („zahlbar bis 15.10.2026“, „fällig am …“, „innerhalb von 14 Tagen“ –
    Letzteres ab dem Dokumentdatum `basis`). Beste zuerst:
    [{"wert": "2026-10-15", "anzeige": "15.10.2026", "grund": "zahlbar bis", "hergeleitet": False, "punkte": 100}, …].
    Rechnungs-, Liefer- und Zeitraumdaten werden nicht vorgeschlagen. Heuristik – gespeichert wird nichts von selbst."""
    text = str(text or "")
    if not text.strip():
        return []
    heute = heute or datetime.date.today()
    try:
        basis_d = datetime.date.fromisoformat(basis) if basis and _DATE_RE.match(basis) else None
    except ValueError:
        basis_d = None
    lo = (basis_d or heute) - datetime.timedelta(days=(1 if basis_d else 1100))
    hi = (basis_d or heute) + datetime.timedelta(days=(800 if basis_d else 1100))
    kandidaten = {}

    def vormerken(dt, punkte, grund, hergeleitet=False):
        if not (lo <= dt <= hi):
            return
        alt = kandidaten.get(dt)
        if alt is None or punkte > alt["punkte"]:
            kandidaten[dt] = {"wert": dt.isoformat(), "anzeige": SP.datum_anzeige(dt), "grund": grund,
                              "hergeleitet": hergeleitet, "punkte": punkte}

    zeilen, pos = [], 0
    for z in text.split("\n"):
        zeilen.append((pos, z))
        pos += len(z) + 1

    def umfeld_vor(idx, spalte):
        z = _lc(zeilen[idx][1][:spalte])
        if len(z.strip()) < 3 and idx > 0:
            z = _lc(zeilen[idx - 1][1]) + " " + z
        return z[-120:]

    def bestes_stichwort(u):
        """Nächstes Schlüsselwort vor dem Datum (größte Endposition) – ein Negativwort davor verwirft das Datum."""
        beste = None
        for rx, p, b in _FAELLIG_PLUS_RE:
            for m in rx.finditer(u):
                if beste is None or m.end() > beste[0] or (m.end() == beste[0] and p > beste[1]):
                    beste = (m.end(), p, b, False)
        for rx in _FAELLIG_MINUS_RE:
            for m in rx.finditer(u):
                if beste is None or m.end() >= beste[0]:        # bei Gleichstand gewinnt das Negativwort („war fällig am“)
                    beste = (m.end(), -1, "", True)
        return beste

    for idx, (start, zeile) in enumerate(zeilen):
        gefunden = [(s, y, mo, d, False) for s, y, mo, d in _datum_treffer(zeile, fmt)
                    if not _RE_DMY_BINDESTRICH.match(zeile, s)]          # TT-MM-JJJJ galt hier bisher nicht (Rechnungsnummern)
        for m in _RE_DM_OHNE_JAHR.finditer(zeile):
            if basis_d:
                gefunden.append((m.start(), basis_d.year, int(m.group(2)), int(m.group(1)), True))
        for s, y, mo, d, ohne_jahr in gefunden:
            try:
                dt = datetime.date(y, mo, d)
            except ValueError:
                continue
            if ohne_jahr and basis_d and dt < basis_d:
                try:
                    dt = datetime.date(y + 1, mo, d)
                except ValueError:
                    continue
            u = umfeld_vor(idx, s)
            st = bestes_stichwort(u)
            if not st or st[3] or (ohne_jahr and st[1] < 90):
                continue
            punkte, grund = st[1], st[2]
            naechste = [g[0] for g in gefunden if g[0] > s]
            nach = _lc(zeile[s + 6:min(naechste) if naechste else s + 50])[:50]
            if "skonto" in u or "skonto" in nach or _SKONTO_EN.search(u) or _SKONTO_EN.search(nach):   # Skonto-Frist ist nicht die eigentliche Fälligkeit
                punkte, grund = punkte - 50, "Skontofrist"
            vormerken(dt, punkte, grund + (SP.t('kn.erk.jahr_ergaenzt') if ohne_jahr else ""), hergeleitet=ohne_jahr)
    if basis_d:
        voll = _lc(text)
        for rx in _RE_REL_TAGE:
            for m in rx.finditer(voll):
                art = (m.group(2) or "")
                if art.strip() in ("werk", "bank", "working", "business"):
                    continue                                   # Werktage: Feiertage/Wochenenden machen das unzuverlässig
                n = int(m.group(1))
                if 1 <= n <= 120:
                    vormerken(basis_d + datetime.timedelta(days=n), 60, SP.t('kn.erk.tage_nach', n=n), hergeleitet=True)
    rang = sorted(kandidaten.items(), key=lambda kv: (-kv[1]["punkte"], kv[0]))
    return [v for _, v in rang[:max_n]]


LOESCHMARKE_ENDUNG = ".geloescht.json"       # 0.15.0: Löschmarke eines endgültig gelöschten Dokuments (siehe Archive.purge)

README_TEXT = """Babierlos – Archivordner (Format-Version 1)
================================================

KURZ GESAGT (für das Wiederfinden ohne Programm)
  * Am einfachsten: "Inhaltsverzeichnis.html" doppelt anklicken.
  * Ihre Dokumente liegen im Ordner "dokumente", je Jahr ein Unterordner.
    Dateiname: Datum_Korrespondent_Typ_Kennung.pdf - jedes PDF-Programm öffnet sie,
    nach Namen sortiert stehen sie in zeitlicher Reihenfolge.
  * Titel, Tags, Notiz und erkannter Text stehen in der .json-Datei gleichen
    Namens (reiner Text, jeder Editor öffnet sie).
  * "originale" enthält die Dateien so, wie sie importiert wurden - nur zur Sicherheit.
  * Bitte hier nichts umbenennen oder verschieben; das Programm führt die Namen selbst.
  * Die Dateien in "originale" heißen nach der Kennung. Den ursprünglichen Namen zeigt
    "Inhaltsverzeichnis.html" (Spalte "Ursprünglicher Dateiname", Abschnitt "Originale").
  * E-Mails (.eml): Die Mail ist ein eigenes Dokument (Mailtext, Bild-Anhänge als Seiten); ihre
    Original-.eml liegt in "originale". PDF-, Office- und andere Anhänge sind eigene Dokumente
    und tragen in der JSON-Datei unter "herkunft" die Angaben "mail_gruppe", "mail_rolle"
    ("mail" oder "anhang") und "mail_id".

AUFBAU
Dieser Ordner ist ein Dokumentenarchiv. Er besteht ausschließlich aus offenen
Standardformaten und ist auch OHNE das Programm lesbar:

  Inhaltsverzeichnis.html                                    Liste aller Dokumente (Browser, auch ohne Programm)
  dokumente\\<Jahr>\\<Datum>_<Korrespondent>_<Typ>_<ID>.pdf   durchsuchbare PDF
  dokumente\\<Jahr>\\<Datum>_<Korrespondent>_<Typ>_<ID>.json  Metadaten + erkannter Text
  originale\\<Jahr>\\<ID>.original.<Endung>                   unveränderte Originaldatei
  konfig\\einstellungen.json, konfig\\regeln.json             Einstellungen, Zuordnungsregeln
  konfig\\themen.json, felder.json, ansichten.json            Themenliste, eigene Felder, gespeicherte Ansichten
  konfig\\korrespondenten.json                              Namen und Kennzeichen zum Erkennen von Korrespondenten
  konfig\\archiv_id.json                                      Kennung des Archivs (ordnet die Sicherung zu)
  versionen\\<ID>\\<Versions-ID>.json (+ .pdf)                 frühere Stände eines Dokuments (ab 0.14.0, nur zum Zurückholen)

Die JSON-Datei ist die maßgebliche Quelle. Der Suchindex liegt NICHT hier, sondern
lokal auf dem Rechner, und wird bei Bedarf aus diesen Dateien neu aufgebaut.

In konfig\\einstellungen.json steht unter "format" das Archivformat (hier 1) und unter
"zuletzt_mit" die Programmversion, die den Ordner zuletzt geöffnet hat. Eine ältere
Programmversion fragt vor dem Öffnen nach. Diese Datei (LIES_MICH.txt) erneuert das
Programm beim Öffnen, wenn sie veraltet ist.

Eigene Felder (z. B. Betrag, Fälligkeit) stehen in der JSON-Datei unter "felder" als {Kennung: Wert};
Betrag/Zahl als Zahl, Datum als JJJJ-MM-TT, Ja/Nein als true/false. Die Felddefinitionen stehen in
konfig\\felder.json. "faellig_erledigt": true markiert eine Fälligkeit als erledigt (bezahlt);
fehlt das Feld, gilt sie als offen.

In der JSON-Datei steht unter "originale" je Original u. a. "name" (Dateiname), "sha256" und,
wenn beim Import bekannt, "quell_pfad" (Pfad der Quelldatei auf dem Rechner, auf dem importiert
wurde). Der Pfad dient nur dem Quellabgleich; er ist keine Zusicherung, dass die Datei noch existiert.

Sicherung: den ganzen Ordner kopieren (z. B. auf die NAS). Dokumente im Papierkorb
sind in der JSON-Datei mit "geloescht": true markiert und weiterhin vorhanden.

Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic). Nutzung auf eigene Gefahr.
"""


ORIGINALE_HILFE_TEXT = """Babierlos - Ordner "originale"
================================

Hier liegen die Dateien genau so, wie sie importiert wurden (Scans, PDFs, Bilder, Office-Dateien, E-Mails).
Sie heißen nach der Kennung des Dokuments (z. B. "k3f9a2.original.pdf"), nicht nach dem ursprünglichen Namen.

Welche Datei zu welchem ursprünglichen Namen gehört:
  * Doppelklick auf "Inhaltsverzeichnis.html" im übergeordneten Ordner. Die Spalte "Ursprünglicher Dateiname"
    ist ein Link auf die Datei hier; der Abschnitt "Originale" am Ende der Seite ordnet jeden ursprünglichen
    Namen seiner Datei zu.
  * In Babierlos: im Dokument "Original öffnen" bzw. "Original speichern" (speichert unter dem ursprünglichen Namen),
    im Menü "Verwalten" der Eintrag "Originale öffnen".

Bitte hier nichts umbenennen, verschieben oder löschen - das Programm führt die Namen selbst.
"""


def liesmich_text(code="de"):
    """LIES_MICH.txt für die Sprache des Dokumentenordners (Deutsch = README_TEXT, sonst aus sprachen/<code>.json)."""
    return README_TEXT if code == "de" else SP.t_in(code, "ordner.liesmich")


def originale_hilfe_text(code="de"):
    """Starthilfe im Ordner „originale“ für die Sprache des Dokumentenordners."""
    return ORIGINALE_HILFE_TEXT if code == "de" else SP.t_in(code, "ordner.originale_hilfe")


# ────────────────────────────────────────────────────────────────────────────
#  Inhaltsverzeichnis.html (0.15.0) – Dokumente ohne das Programm wiederfinden
# ────────────────────────────────────────────────────────────────────────────
# Entscheidung Nutzer 17.11.2026: Eine Seite oben im Dokumentenordner, die jeder Browser öffnet – auch wenn es Babierlos
# nicht mehr gibt. Die Tabelle steht fest im HTML (lesbar ohne Skript, Suche dann mit Strg+F); ein kleines eingebettetes Skript
# ergänzt Suchfeld (auch im erkannten Text), Filter nach Korrespondent und Sortieren. Nichts wird aus dem Internet geladen
# (Content-Security-Policy), alle Angaben werden maskiert. Links zeigen relativ auf die PDF-Dateien – die Seite funktioniert
# deshalb auch in der Sicherungskopie, auf der NAS und an einem anderen PC. Geschrieben wird atomar (Zwischendatei, dann
# ersetzen) und nur, wenn sich der Inhalt geändert hat (keine unnötige Änderung für die Sicherung „nach jeder Änderung“).

INHALTSVERZEICHNIS = "Inhaltsverzeichnis.html"
INHALT_TEXT_MAX = 20000          # Zeichen erkannter Text je Dokument im Suchfeld (begrenzt die Größe der Seite)
_INHALT_STAND = "\x00STAND\x00"
_INHALT_HASH = "\x00HASH\x00"
_INHALT_HASH_RE = re.compile(r'<meta name="babierlos-inhalt" content="([0-9a-f]{64})">')

_INHALT_CSS = """
:root{color-scheme:light dark;--bg:#fbfaf7;--fg:#222;--mut:#666;--lin:#d9d4c7;--kopf:#efe9db;--akz:#8a4b08;--pk:#f4e3e3;--rot:#a33}
@media (prefers-color-scheme:dark){:root{--bg:#1d1f22;--fg:#e8e6e1;--mut:#a8a49b;--lin:#3a3d42;--kopf:#2a2d31;--akz:#e3a35a;--pk:#3b2a2a;--rot:#ff9a9a}}
*{box-sizing:border-box}body{margin:0;padding:18px 22px 40px;background:var(--bg);color:var(--fg);font:14px/1.45 "Segoe UI",system-ui,sans-serif}
h1{font-size:20px;margin:0 0 4px}h2{font-size:17px;margin:26px 0 8px;padding-top:6px;border-top:2px solid var(--lin)}
.mut{color:var(--mut)}a{color:var(--akz)}nav p{margin:6px 0;line-height:1.9}nav a{white-space:nowrap}
#suche{width:min(520px,100%);padding:7px 10px;font-size:15px;border:1px solid var(--lin);border-radius:7px;background:var(--bg);color:var(--fg)}
#filter{margin-left:8px}#filter button{margin-left:6px}
table{border-collapse:collapse;width:100%;margin:4px 0 6px;table-layout:fixed}th,td{text-align:left;vertical-align:top;padding:4px 8px;border-bottom:1px solid var(--lin);overflow-wrap:anywhere}
th:nth-child(1){width:7.5em}th:nth-child(2){width:28%}th:nth-child(3){width:17%}th:nth-child(4){width:11%}th:nth-child(5){width:14%}
th{background:var(--kopf);font-weight:600;white-space:nowrap}th.s{cursor:pointer}th.s:hover{text-decoration:underline}
td.d{white-space:nowrap}tr.pk td{background:var(--pk)}tr.anh td:nth-child(2){padding-left:1.8em}.einr{color:var(--mut)}.marke.gr{color:var(--mut);font-weight:400}.marke{font-size:11px;font-weight:600;color:var(--rot);margin-left:6px}
footer{margin-top:30px;font-size:12px}@media print{#suche,#filter,nav{display:none}}
"""

_INHALT_JS = r"""
(function () {
  var q = document.getElementById('suche'), info = document.getElementById('treffer'), fb = document.getElementById('filter');
  var korr = '';
  function norm(s) { return (s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, ''); }
  var zeilen = Array.prototype.slice.call(document.querySelectorAll('tr.dok'));
  zeilen.forEach(function (z) { z._t = norm(z.textContent + ' ' + (z.getAttribute('data-t') || '')); });
  function anwenden() {
    var w = norm(q.value).split(/\s+/).filter(Boolean), n = 0;
    var gruppen = {};
    zeilen.forEach(function (z) {
      z._ok = (!korr || z.getAttribute('data-k') === korr) && w.every(function (x) { return z._t.indexOf(x) >= 0; });
      var g = z.getAttribute('data-g'); if (g && z._ok) gruppen[g] = true;
    });
    zeilen.forEach(function (z) {
      var g = z.getAttribute('data-g'), ok = g ? !!gruppen[g] : z._ok;
      z.hidden = !ok; if (ok) n++;
    });
    Array.prototype.forEach.call(document.querySelectorAll('section.jahr'), function (s) {
      s.hidden = s.id === 'originale' ? !!(w.length || korr) : !s.querySelector('tr.dok:not([hidden])');
    });
    var aktiv = w.length || korr;
    info.textContent = aktiv ? T.treffer.replace('{n}', n) : '';
    fb.hidden = !korr;
    if (korr) fb.firstChild.textContent = T.nurKorr + korr;
  }
  q.hidden = false; document.getElementById('korr').hidden = false;
  q.addEventListener('input', anwenden);
  Array.prototype.forEach.call(document.querySelectorAll('#korr a[data-k]'), function (a) {
    a.addEventListener('click', function (e) { e.preventDefault(); korr = a.getAttribute('data-k'); anwenden(); window.scrollTo(0, 0); });
  });
  fb.querySelector('button').addEventListener('click', function () { korr = ''; anwenden(); });
  Array.prototype.forEach.call(document.querySelectorAll('table.liste'), function (t) {
    Array.prototype.forEach.call(t.tHead.rows[0].cells, function (th, i) {
      th.className = 's'; th.title = T.sortieren;
      th.addEventListener('click', function () {
        var auf = th.getAttribute('data-auf') !== '1', body = t.tBodies[0];
        Array.prototype.forEach.call(t.tHead.rows[0].cells, function (x) { x.removeAttribute('data-auf'); });
        th.setAttribute('data-auf', auf ? '1' : '0');
        var einh = [];
        Array.prototype.forEach.call(body.rows, function (z) {
          if (z.classList.contains('anh') && einh.length) einh[einh.length - 1].push(z); else einh.push([z]);
        });
        einh.sort(function (a, b) {
          var x = a[0].cells[i].getAttribute('data-v') || a[0].cells[i].textContent, y = b[0].cells[i].getAttribute('data-v') || b[0].cells[i].textContent;
          return (auf ? 1 : -1) * x.localeCompare(y, T.lang, { sensitivity: 'base', numeric: true });
        });
        einh.forEach(function (u) { u.forEach(function (z) { body.appendChild(z); }); });
      });
    });
  });
  anwenden();
})();
"""


def _ie(s):
    """Text für HTML maskieren (auch Anführungszeichen – für Attribute)."""
    return _html_escape(str(s if s is not None else ""), quote=True)


def _inhalt_link(pdf_rel, bereiche=("dokumente/",)):
    """Relativer Link auf die PDF (1.2.0: mit bereiche=("originale/",) auf ein Original) – nur für harmlose Pfade
    unter dokumente/ bzw. originale/ (sonst kein Link)."""
    if not isinstance(pdf_rel, str) or not pdf_rel.startswith(tuple(bereiche)) or "\\" in pdf_rel or ":" in pdf_rel:
        return ""
    if any(t in ("", ".", "..") for t in pdf_rel.split("/")) or any(ord(c) < 32 for c in pdf_rel):
        return ""
    return _url_quote(pdf_rel, safe="/")


def _inhalt_datum(d, code="de"):
    if isinstance(d, str) and _DATE_RE.match(d):
        if code == "de":
            return f"{d[8:10]}.{d[5:7]}.{d[0:4]}"
        try:
            return SP.datum_anzeige(datetime.date(int(d[0:4]), int(d[5:7]), int(d[8:10])), code)
        except ValueError:
            return f"{d[8:10]}.{d[5:7]}.{d[0:4]}"
    return ""


def inhaltsverzeichnis_html(eintraege, code="de"):
    """HTML der Seite Inhaltsverzeichnis.html aus Einträgen {id, datum, titel, korrespondent, typ, tags, original, pdf,
    geloescht, text}. Stand und Prüfsumme stehen als Platzhalter darin (siehe Archive.inhaltsverzeichnis_schreiben).
    `code`: Sprache des Dokumentenordners (die Seite steht im Ordner und wird nie beim Anzeigen übersetzt)."""
    def T(schluessel, **a):
        return SP.t_in(code, schluessel, **a)
    pk_marke = f'<span class="marke">{T("iv.papierkorb")}</span>'
    aktiv = [e for e in eintraege if not e.get("geloescht")]
    pk = [e for e in eintraege if e.get("geloescht")]

    def jahr(e):
        d = e.get("datum") or ""
        return d[:4] if _inhalt_datum(d) else ""
    def gruppiere(liste):
        """1.2.0: Anhänge einer E-Mail stehen eingerückt unter ihrer Mail (nur wenn die Mail in derselben Liste steht)."""
        mails = {e["gruppe"] for e in liste if e.get("gruppe") and e.get("rolle") == "mail"}
        anh: dict[str, list] = {}
        rest: list[dict] = []
        belegt: set[str] = set()
        for e in liste:
            if e.get("gruppe") in mails and e.get("rolle") == "mail":      # 1.13.1: Anhänge nur unter einer Mail (vor 1.13.1 geteilte E-Mails)
                if e["gruppe"] in belegt:
                    e = dict(e, rolle="", gruppe="")
                else:
                    belegt.add(e["gruppe"])
            if e.get("gruppe") in mails and e.get("rolle") == "anhang":
                anh.setdefault(e["gruppe"], []).append(e)
            else:
                rest.append(e)
        for liste_g in anh.values():
            liste_g.sort(key=lambda e: (e.get("titel") or "").casefold())
        return rest, anh

    def einheiten(e, anh):
        return 1 + len(anh.get(e.get("gruppe"), [])) if e.get("rolle") == "mail" else 1
    aktiv_oben, aktiv_anh = gruppiere(aktiv)
    reihen = sorted(aktiv_oben, key=lambda e: (e.get("datum") or "", (e.get("titel") or "").casefold()), reverse=True)
    jahre: dict[str, list] = {}
    for e in reihen:
        jahre.setdefault(jahr(e), []).append(e)
    jahr_folge = sorted((j for j in jahre if j), reverse=True) + ([""] if "" in jahre else [])
    korr = collections.Counter(e.get("korrespondent") or "" for e in aktiv if e.get("korrespondent"))
    korr_folge = sorted(korr, key=lambda k: (unicodedata.normalize("NFKD", k).casefold(), k))

    def original_zelle(e):
        """1.2.0: Ursprüngliche Dateinamen als Links auf die Dateien in originale/ (öffnen bzw. speichern)."""
        teile = []
        for o in e.get("originale") or []:
            link = _inhalt_link(o.get("datei"), ("originale/",))
            teile.append(f'<a href="{_ie(link)}">{_ie(o.get("name") or "")}</a>' if link else _ie(o.get("name") or ""))
        return ", ".join(teile) if teile else _ie(e.get("original") or "")

    def zeile(e, im_pk=False, anh=None, unter=False):
        titel = e.get("titel") or T("iv.ohne_titel")
        link = _inhalt_link(e.get("pdf"))
        n_anh = len((anh or {}).get(e.get("gruppe"), [])) if e.get("rolle") == "mail" else 0
        zelle_titel = (("<span class=\"einr\">↳</span> " if unter else "")
                       + (f'<a href="{_ie(link)}">{_ie(titel)}</a>' if link else _ie(titel))
                       + (f'<span class="marke gr">{T("iv.mail_mit." + ("eins" if n_anh == 1 else "viele"), n=n_anh)}</span>' if n_anh else "")
                       + (f'<span class="marke gr">{T("iv.anhang")}</span>' if e.get("rolle") == "anhang" and not unter else "")
                       + (pk_marke if im_pk else ""))
        text = " ".join(str(e.get("text") or "").split())[:INHALT_TEXT_MAX]
        such = " ".join([text, str(e.get("notiz") or "")]).strip()
        gattr = f' data-g="{_ie(e["gruppe"])}"' if e.get("gruppe") and (n_anh or unter) else ""
        kl = "dok" + (" pk" if im_pk else "") + (" anh" if unter else "")
        z = (f'<tr class="{kl}"{gattr} data-k="{_ie(e.get("korrespondent") or "")}" data-t="{_ie(such)}">'
             f'<td class="d" data-v="{_ie(e.get("datum") or "")}">{_ie(_inhalt_datum(e.get("datum"), code))}</td>'
             f"<td>{zelle_titel}</td><td>{_ie(e.get('korrespondent') or '')}</td><td>{_ie(e.get('typ') or '')}</td>"
             f"<td>{_ie(', '.join(e.get('tags') or []))}</td><td>{original_zelle(e)}</td></tr>")
        if n_anh:
            z += "".join(zeile(a, im_pk, unter=True) for a in anh[e["gruppe"]])
        return z

    kopf = (f"<thead><tr><th>{T('iv.th.datum')}</th><th>{T('iv.th.titel')}</th><th>{T('iv.th.korr')}</th><th>{T('iv.th.typ')}</th>"
            f"<th>{T('iv.th.tags')}</th><th>{T('iv.th.orig')}</th></tr></thead>")
    t: list[str] = []
    t.append('<!DOCTYPE html>\n<html lang="' + code + '"><head><meta charset="utf-8">'
             '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; '
             'script-src \'unsafe-inline\'">'
             '<meta name="viewport" content="width=device-width, initial-scale=1">'
             f'<meta name="generator" content="{_ie(APP_NAME)} {_ie(VERSION)}">'
             f'<meta name="babierlos-inhalt" content="{_INHALT_HASH}">'
             f"<title>{T('iv.titel.' + ('eins' if len(aktiv) == 1 else 'viele'), n=len(aktiv))}</title><style>{_INHALT_CSS}</style></head><body>")
    t.append(f'<header><h1>{T("iv.h1")}</h1>'
             f'<p class="mut">{T("iv.stand." + ("eins" if len(aktiv) == 1 else "viele"), stand=_INHALT_STAND, n=len(aktiv))}'
             + (T("iv.im_papierkorb", n=len(pk)) if pk else "") + "</p>"
             f"<p>{T('iv.einleitung')}</p>"
             f'<p><input id="suche" type="search" placeholder="{_ie(T("iv.suche_ph"))}" '
             'autocomplete="off" hidden> <span id="treffer" class="mut"></span>'
             f'<span id="filter" hidden><b></b><button type="button">{T("iv.filter_aufheben")}</button></span></p></header>')
    t.append("<nav>")
    if jahr_folge:
        t.append(f"<p><b>{T('iv.jahre')}</b> " + " · ".join(
            f'<a href="#j{_ie(j or "ohne")}">{_ie(j or T("iv.ohne_datum_klein"))}</a>&nbsp;({sum(einheiten(e, aktiv_anh) for e in jahre[j])})' for j in jahr_folge)
            + (f' · <a href="#papierkorb">{T("iv.papierkorb")}</a>' if pk else "")
            + (f' · <a href="#originale">{T("iv.originale")}</a>' if any(e.get("originale") for e in eintraege) else "") + "</p>")
    if korr_folge:
        t.append(f'<p id="korr" hidden><b>{T("iv.korr_az")}</b> ' + " · ".join(
            f'<a href="#" data-k="{_ie(k)}">{_ie(k)}</a>&nbsp;({korr[k]})' for k in korr_folge) + "</p>")
    t.append("</nav><main>")
    if not aktiv:
        t.append(f"<p>{T('iv.keine')}</p>")
    t.extend(f'<section class="jahr" id="j{_ie(j or "ohne")}"><h2>{_ie(j or T("iv.ohne_datum_gross"))} '
             f'<span class="mut">({sum(einheiten(e, aktiv_anh) for e in jahre[j])})</span></h2><table class="liste">{kopf}<tbody>'
             + "".join(zeile(e, anh=aktiv_anh) for e in jahre[j]) + "</tbody></table></section>" for j in jahr_folge)
    if pk:
        pk_oben, pk_anh = gruppiere(pk)
        pk_r = sorted(pk_oben, key=lambda e: (e.get("datum") or "", (e.get("titel") or "").casefold()), reverse=True)
        t.append(f'<section class="jahr" id="papierkorb"><h2>{T("iv.papierkorb")} <span class="mut">(' + str(len(pk)) + ")</span></h2>"
                 f"<p>{T('iv.pk_text')}</p>"
                 f'<table class="liste">{kopf}<tbody>' + "".join(zeile(e, True, anh=pk_anh) for e in pk_r) + "</tbody></table></section>")
    orig = []                                    # 1.2.0: Abschnitt „Originale“ – ursprünglicher Name → Datei im Ordner originale
    for e in eintraege:
        for o in e.get("originale") or []:
            if o.get("name"):
                orig.append((o["name"], _inhalt_link(o.get("datei"), ("originale/",)), e))
    if orig:
        orig.sort(key=lambda x: (x[0].casefold(), x[2].get("datum") or ""))
        zl = []
        for name, link, e in orig:
            dl = _inhalt_link(e.get("pdf"))
            titel = e.get("titel") or T("iv.ohne_titel")
            zl.append("<tr><td>" + (f'<a href="{_ie(link)}">{_ie(name)}</a>' if link else _ie(name)) + "</td><td>"
                      + (f'<a href="{_ie(dl)}">{_ie(titel)}</a>' if dl else _ie(titel))
                      + (pk_marke if e.get("geloescht") else "") + "</td>"
                      f'<td class="d">{_ie(_inhalt_datum(e.get("datum"), code))}</td></tr>')
        t.append(f'<section class="jahr" id="originale"><h2>{T("iv.originale")} <span class="mut">(' + str(len(orig)) + ")</span></h2>"
                 f"<p>{T('iv.orig_text')}</p>"
                 f'<table class="liste orig"><thead><tr><th>{T("iv.th.orig")}</th><th>{T("iv.th.dokument")}</th><th>{T("iv.th.datum")}</th></tr></thead><tbody>'
                 + "".join(zl) + "</tbody></table></section>")
    js_t = "var T = " + json.dumps({"treffer": T("iv.js_treffer"), "nurKorr": T("iv.js_nur_korr"), "sortieren": T("iv.js_sortieren"),
                                    "lang": T("iv.js_lang")}, ensure_ascii=False).replace("<", "\\u003c") + ";"
    t.append(f"</main><footer class=\"mut\"><p>{T('iv.fuss')}</p>"
             f"<p>{T('iv.erstellt', app=_ie(APP_NAME), ver=_ie(VERSION), autor=_ie(T('autor.text')))}</p></footer>"
             f"<script>{js_t}{_INHALT_JS}</script></body></html>\n")
    return "".join(t)


# ────────────────────────────────────────────────────────────────────────────
#  Bilder aussortieren (Größenvarianten, Webseiten-Bilder, Aufräumen)
# ────────────────────────────────────────────────────────────────────────────

_VARIANTE_RE = re.compile(r"^(?P<base>.+?)-(?P<w>\d{2,5})x(?P<h>\d{2,5})$")
_FEIN = 48                       # Kantenlänge des Graustufen-Vergleichsbildes


def variante_basis(stem):
    """'KI3-768x419' -> ('ki3', 768, 419); sonst None (Größenvarianten wie bei WordPress)."""
    m = _VARIANTE_RE.match(stem)
    return (m.group("base").lower(), int(m.group("w")), int(m.group("h"))) if m else None


def _gray(path, dim):
    """(Graustufenwerte als Liste in der Größe dim=(b, h), Originalgröße) oder None."""
    try:
        Image = _open_pil()
        with Image.open(path) as im:
            size = im.size
            try:
                im.draft("L", (dim[0] * 4, dim[1] * 4))
            except Exception:
                pass
            if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
                rgba = im.convert("RGBA")
                bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                bg.alpha_composite(rgba)
                g = bg.convert("L")
            else:
                g = im.convert("L")
            return list(g.resize(dim, Image.Resampling.LANCZOS).tobytes()), size
    except Exception:
        return None


def bild_groesse(path):
    """(Breite, Höhe) eines Bildes oder None (unlesbar, HEIC ohne Zusatzpaket …)."""
    try:
        Image = _open_pil()
        with Image.open(path) as im:
            return im.size
    except Exception:
        return None


def bild_dhash(path):
    """(64-Bit-Differenz-Hash, (Breite, Höhe)) oder None."""
    r = _gray(path, (9, 8))
    if not r:
        return None
    px, size = r
    bits = 0
    for row in range(8):
        for col in range(8):
            bits = (bits << 1) | (1 if px[row * 9 + col] > px[row * 9 + col + 1] else 0)
    return bits, size


def _hamming(a, b):
    return bin(a ^ b).count("1")


def _korrelation(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    sa = sum((x - ma) ** 2 for x in a)
    sb = sum((y - mb) ** 2 for y in b)
    if sa < 1e-6 or sb < 1e-6:
        return 1.0 if (sa < 1e-6 and sb < 1e-6 and abs(ma - mb) < 3) else 0.0
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    return cov / math.sqrt(sa * sb)


class _Vergleich:
    """Vergleicht Bilder auf 'dasselbe Bild in anderer Größe' (Seitenverhältnis, Hash, Feinvergleich)."""

    def __init__(self):
        self._fein = {}

    def fein(self, path):
        k = str(path)
        if k not in self._fein:
            r = _gray(path, (_FEIN, _FEIN))
            self._fein[k] = r[0] if r else None
        return self._fein[k]

    def gleich(self, a, b, schwelle=0.95, max_hamming=10):
        """a, b: dict(path, w, h, dh). True, wenn es sehr wahrscheinlich dasselbe Bild ist."""
        if not (a.get("w") and b.get("w") and a.get("h") and b.get("h")):
            return False
        ra, rb = a["w"] / a["h"], b["w"] / b["h"]
        if abs(ra - rb) / max(ra, rb) > 0.02:
            return False
        if a.get("dh") is not None and b.get("dh") is not None and _hamming(a["dh"], b["dh"]) > max_hamming:
            return False
        fa, fb = self.fein(a["path"]), self.fein(b["path"])
        if not fa or not fb:
            return False
        return _korrelation(fa, fb) >= schwelle


class Journaltext(str):
    """Text für „Rückgängig“ (Oberflächensprache, nur für diese Sitzung). Das Attribut `anlass` ist derselbe Text in der
    Sprache des Dokumentenordners; er wird in der Versionsliste im Ordner gespeichert (gespeicherte Wörter werden nie
    beim Anzeigen übersetzt). Ohne `anlass` gilt der Text selbst."""
    anlass = None


class _Aufzeichnung:
    """Siehe Archive.aufzeichnen()."""

    def __init__(self, archiv, text, ids):
        self.a = archiv
        self.text = str(text)
        self.anlass = str(getattr(text, "anlass", None) or text)
        self.ids = list(dict.fromkeys(ids))
        self.neu = []
        self.pdf = {}
        self.vorher = {}
        self.konfig_vorher = {}

    def __enter__(self):
        self.a.lock.acquire()
        for i in self.ids:
            try:
                self.vorher[i] = copy.deepcopy(self.a.get(i))
            except (NotFound, ArchiveError):
                pass
        return self

    def regeln_sichern(self):
        self.konfig_vorher["regeln"] = copy.deepcopy(self.a.load_rules_data())

    def felder_sichern(self):
        self.konfig_vorher["felder"] = copy.deepcopy(self.a.load_felder())

    def ansichten_sichern(self):
        self.konfig_vorher["ansichten"] = copy.deepcopy(self.a.load_ansichten())

    def themen_sichern(self):
        self.konfig_vorher["themen"] = list(self.a.load_themen())

    def korr_sichern(self):
        self.konfig_vorher["korrespondenten"] = copy.deepcopy(self.a.load_korr_konfig())

    def pdf_sichern(self, doc_id):
        if doc_id in self.pdf:
            return
        src = self.a.pdf_path(doc_id)
        ziel = self.a._verlauf_dir() / f"{doc_id}-{secrets.token_hex(4)}.pdf"
        shutil.copy2(src, ziel)
        self.pdf[doc_id] = str(ziel)
        if doc_id not in self.vorher:
            self.vorher[doc_id] = copy.deepcopy(self.a.get(doc_id))

    def __exit__(self, exc_type, exc, tb):
        try:
            nach, vorher = {}, {}
            for i, alt in self.vorher.items():
                try:
                    cur = self.a.get(i)
                except (NotFound, ArchiveError):
                    continue
                fp = self.a._fingerabdruck(cur)
                pdf_geaendert = False
                if i in self.pdf:
                    try:
                        pdf_geaendert = sha256_file(self.pdf[i]) != sha256_file(self.a.pdf_path(i))
                    except (OSError, ArchiveError):
                        pdf_geaendert = True
                if fp != self.a._fingerabdruck(alt) or pdf_geaendert:
                    nach[i], vorher[i] = fp, alt
                    self.a._version_festhalten(i, self.anlass, alt, cur, self.pdf.get(i) if pdf_geaendert else None)
            neu = {}
            for i in self.neu:
                try:
                    neu[i] = self.a._fingerabdruck(self.a.get(i))
                except (NotFound, ArchiveError):
                    pass
            pdf = {i: p for i, p in self.pdf.items() if i in vorher}
            for i, p in self.pdf.items():
                if i not in pdf:
                    try:
                        Path(p).unlink()
                    except OSError:
                        pass
            konfig = {}
            for name, alt in self.konfig_vorher.items():
                jetzt = self.a._konfig_laden(name)
                if jetzt != alt:
                    konfig[name] = {"vorher": alt, "nach": jetzt}
            if nach or neu or konfig:
                self.a.verlauf.append({"text": self.text, "zeit": now_iso(), "vorher": vorher,
                                       "nach": nach, "neu": neu, "pdf": pdf, "konfig": konfig})
                self.a._verlauf_trim()
        finally:
            self.a.lock.release()
        return False


class Archive:
    def __init__(self, root, index_dir=None, tmp_dir=None, aelter_bestaetigt=False, ordnersprache=None):
        self.root = Path(root)
        self.ordnersprache = ordnersprache_pruefen(ordnersprache)   # Entwurf 1.4.0: gilt nur beim Anlegen; sonst Vermerk im Ordner
        self.aelter_bestaetigt = bool(aelter_bestaetigt)   # 0.14.5: Rückfrage „ältere Version“ ist bestätigt
        self.lock = threading.RLock()
        base = Path(index_dir) if index_dir else data_dir() / "index"
        base.mkdir(parents=True, exist_ok=True)
        key = _sha1(str(self.root.resolve()).lower().encode("utf-8", "replace")).hexdigest()[:10]
        self.index_path = base / f"index-{key}.db"
        self.tmp_dir = Path(tmp_dir) if tmp_dir else data_dir() / "tmp"
        self.tmp_dir.mkdir(parents=True, exist_ok=True)
        self.ocr = None
        self.render_dpi = 300
        self.read_tags = True
        self.bild_min_px = 0
        self.posteingang_quellen = set(POSTEINGANG_STANDARD)
        self.libreoffice_pfad = ""
        self.versionen_max = 10                    # 0.14.0: frühere Stände je Dokument (Einstellung „versionen_max“)
        self.typ_lernen = True                     # 0.2.40: Typ lernen (Einstellung „typ_lernen“, je Rechner)
        self._typ_lock = threading.Lock()
        self._typ_cache = None                     # (Signatur des Lernmaterials, TypModell)
        self.korr_erkennen = True                  # 0.2.43: Korrespondent über Namen/Kennzeichen erkennen (Einstellung „korr_erkennen“)
        self.gs_pfad = ""                          # 0.9.0: Ghostscript (PDF/A); leer = automatisch suchen
        self.pdfa_import = False                   # 0.9.0: beim Import in PDF/A umwandeln (Standard: aus)
        self.felder_vorbelegen = True              # 0.2.43: Betrag/Fälligkeit bei eindeutigen Rechnungen vorbelegen („felder_vorbelegen“)
        self._korr_lock = threading.Lock()
        self._korr_cache = None
        self._korr_pruefung = KorrPruefung()       # 1.14.0: schon geprüfte Dokumente (unter _korr_lock)
        self._lern_lk = threading.Lock()           # 1.14.0: Lernen im Hintergrund, je Art ("typ", "korr", "themen") höchstens ein Faden
        self._lern_laeuft: dict[str, threading.Event] = {}
        self._lern_zeit: dict[str, tuple[float, float]] = {}      # Art -> (Dauer des letzten Aufbaus, Ende)
        self._themen_lock = threading.Lock()
        self._themen_cache = None
        self.warnings = []
        # 0.14.5 (Review C2, F2): unlesbare Konfigurationsdateien – bleibt bis zum Programmende, die Oberfläche zeigt sie oben
        self.konfig_meldungen: list[dict] = []
        self._lese_tl = threading.local()          # 0.14.5: Typprobleme beim Lesen einer Dokument-JSON (je Faden)
        self._st_lock = threading.Lock()           # nur für index_status (die große Sperre `lock` hält der Abgleich)
        self._abbruch = threading.Event()          # Index-Abgleich abbrechen
        self.index_status = {"state": "leer", "voll": False, "phase": "", "done": 0, "total": 0,
                             "geaendert": 0, "start": None, "letzter": None, "ende": None,
                             "dauer": 0.0, "meldung": ""}
        self.verlauf = []          # Rückgängig: jüngster Eintrag zuletzt (nur für diese Sitzung)
        self.wiederhergestellt = []  # 0.2.42: in dieser Sitzung wiederhergestellte Metadaten-Dateien (Hinweis in der Oberfläche)
        self.angeglichen = []        # 0.2.43: in dieser Sitzung an die Schreibweise angeglichene Dateinamen
        # 0.15.0: wird nach jeder Änderung an einem Dokument im Index aufgerufen (Inhaltsverzeichnis.html neu schreiben, entprellt)
        self.bei_aenderung: Callable[..., object] | None = None
        shutil.rmtree(self.tmp_dir / "rueckgaengig", ignore_errors=True)   # Sicherungen früherer Sitzungen
        self._open_or_create()
        self._init_db()

    # ── Einrichten ──────────────────────────────────────────────────────────
    def _open_or_create(self):
        cfg = self.root / "konfig" / "einstellungen.json"
        if cfg.exists():
            try:
                with open(cfg, "r", encoding="utf-8") as f:
                    data = json.load(f)
                fmt = int(data.get("format", 1))
            except Exception as exc:
                raise ArchiveError(SP.t('pk.102', cfg=str(cfg))) from exc
            if fmt > FORMAT_VERSION:
                raise ArchiveError(SP.t('pk.103', fmt=fmt))
            zuletzt = data.get("zuletzt_mit") if isinstance(data, dict) else None
            vermerk = data.get("ordnersprache") if isinstance(data, dict) else None
            self.ordnersprache = vermerk if vermerk in ORDNERSPRACHEN else "de"      # ohne Vermerk: Deutsch
            zt = version_tupel(zuletzt) if isinstance(zuletzt, str) else ()
            if zt and zt > version_tupel(VERSION) and not self.aelter_bestaetigt:
                raise OrdnerVonNeuererVersion(
                    SP.t('pk.104', zuletzt=zuletzt, version=VERSION, zuletzt2=zuletzt), zuletzt)
            for sub in ("dokumente", "originale"):
                (self.root / sub).mkdir(parents=True, exist_ok=True)
            if zuletzt != VERSION:
                self._version_vermerken(cfg, data)
            self._lies_mich_erneuern()
            return
        if self.root.exists():
            if not self.root.is_dir():
                raise ArchiveError(SP.t('pk.105'))
            if any(self.root.iterdir()):
                raise ArchiveError(SP.t('pk.106'))
        try:
            for sub in ("dokumente", "originale", "konfig"):
                (self.root / sub).mkdir(parents=True, exist_ok=True)
            vorg = ordner_vorgaben(self.ordnersprache)
            daten = {"format": FORMAT_VERSION, "erstellt": now_iso(),
                     "erstellt_mit": f"{APP_NAME} {VERSION}", "zuletzt_mit": VERSION,
                     "dokumenttypen": vorg["typen"]}
            if self.ordnersprache != "de":
                daten["ordnersprache"] = self.ordnersprache          # Deutsch bleibt ohne Vermerk (Format unverändert)
            write_json_atomic(cfg, daten)
            write_json_atomic(self.root / "konfig" / "regeln.json", vorg["regeln"])
            write_json_atomic(self.root / "konfig" / "themen.json",
                              {"format": 1, "hinweis": SP.t_in(self.ordnersprache, "ordner.hinweis.themen_neu"), "themen": vorg["themen"]})
            if self.ordnersprache != "de":
                write_json_atomic(self.root / "konfig" / "felder.json", {"format": 1, "felder": vorg["felder"]})
            (self.root / "LIES_MICH.txt").write_text(liesmich_text(self.ordnersprache), encoding="utf-8", newline="\r\n")
            self._originale_hilfe_schreiben()
        except OSError as e:
            raise ArchiveError(SP.t('pk.107', e=e)) from e

    @staticmethod
    def _version_vermerken(cfg, data):
        """0.14.5 (Review C2, F3): zuletzt benutzte Programmversion in konfig/einstellungen.json (Formatregel 1: nur ein
        zusätzliches Feld). Fehler hier verhindern das Öffnen nie."""
        try:
            neu = dict(data) if isinstance(data, dict) else {}
            neu["zuletzt_mit"] = VERSION
            write_json_atomic(cfg, neu)
        except OSError as e:
            log(f"Programmversion im Dokumentenordner nicht vermerkt: {e}")

    def _originale_hilfe_schreiben(self):
        """1.2.0: kurze Starthilfe im Ordner „originale“ – die Dateien heißen dort nach der Kennung; die Zuordnung zum
        ursprünglichen Namen steht im Inhaltsverzeichnis. Fehler verhindern das Öffnen nie."""
        ziel = self.root / "originale" / "LIES_MICH.txt"
        try:
            if ziel.is_file() and ziel.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n") == originale_hilfe_text(self.ordnersprache):
                return
            if not ziel.parent.is_dir():
                return
            tmp = ziel.with_name(ziel.name + ".tmp" + secrets.token_hex(3))
            tmp.write_text(originale_hilfe_text(self.ordnersprache), encoding="utf-8", newline="\r\n")
            os.replace(tmp, ziel)
        except OSError as e:
            log(f"originale\\LIES_MICH.txt nicht geschrieben: {e}")

    def _lies_mich_erneuern(self):
        """0.14.5 (Review C2, F6): LIES_MICH.txt ist die Formatbeschreibung für das Lesen ohne Programm. Bis 0.14.4 wurde sie
        nur beim Anlegen geschrieben; ältere Ordner behielten eine veraltete Beschreibung. Jetzt: beim Öffnen erneuern,
        wenn sie fehlt oder abweicht."""
        lm = self.root / "LIES_MICH.txt"
        self._originale_hilfe_schreiben()
        try:
            if lm.is_file() and lm.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n") == liesmich_text(self.ordnersprache):
                return
            tmp = lm.with_name(lm.name + ".tmp" + secrets.token_hex(3))
            tmp.write_text(liesmich_text(self.ordnersprache), encoding="utf-8", newline="\r\n")
            os.replace(tmp, lm)
        except OSError as e:
            log(f"LIES_MICH.txt nicht erneuert: {e}")

    def configure(self, ocr=None, render_dpi=300, tags_auslesen=True, bild_min_px=0, posteingang_quellen=None,
                  libreoffice_pfad=None, typ_lernen=None, korr_erkennen=None, felder_vorbelegen=None,
                  gs_pfad=None, pdfa_import=None, versionen_max=None):
        self.ocr = ocr
        if versionen_max is not None:
            self.versionen_max = max(1, min(99, int(versionen_max)))
        if gs_pfad is not None:
            self.gs_pfad = str(gs_pfad)
        if pdfa_import is not None:
            self.pdfa_import = bool(pdfa_import)
        if typ_lernen is not None:
            self.typ_lernen = bool(typ_lernen)
        if korr_erkennen is not None:
            self.korr_erkennen = bool(korr_erkennen)
        if felder_vorbelegen is not None:
            self.felder_vorbelegen = bool(felder_vorbelegen)
        self.render_dpi = render_dpi
        self.read_tags = bool(tags_auslesen)
        self.bild_min_px = int(bild_min_px or 0)
        if posteingang_quellen is not None:
            self.posteingang_quellen = set(posteingang_liste(posteingang_quellen))
        if libreoffice_pfad is not None:
            self.libreoffice_pfad = str(libreoffice_pfad)

    # ── Datenbank ───────────────────────────────────────────────────────────
    @staticmethod
    def _ist_gesperrt(e):
        t = str(e).lower()
        return isinstance(e, sqlite3.OperationalError) and ("locked" in t or "busy" in t)

    def _gesperrt_meldung(self):
        return SP.t('kn.index.gesperrt', datei=self.index_path)

    def _db(self, timeout=None):
        """Öffnet den Suchindex. Ist die Datei gesperrt, kommt nach INDEX_TIMEOUT_S eine klare Meldung
        (IndexGesperrt) statt stillem Warten."""
        con = None
        try:
            con = sqlite3.connect(str(self.index_path), timeout=timeout or INDEX_TIMEOUT_S)
            con.row_factory = sqlite3.Row
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("PRAGMA synchronous=NORMAL")
            return con
        except sqlite3.Error as e:
            if con is not None:
                try:
                    con.close()
                except sqlite3.Error:
                    pass
            if self._ist_gesperrt(e):
                log(f"Index: Datei gesperrt ({e}) – {self.index_path}")
                raise IndexGesperrt(self._gesperrt_meldung()) from e
            raise ArchiveError(SP.t('pk.108', e=e)) from e

    def _init_db(self):
        con = self._db()
        try:
            ver = con.execute("PRAGMA user_version").fetchone()[0]
            if ver != SCHEMA_VERSION:
                for t in ("docs", "doc_tags", "doc_felder", "doc_ordner", "hashes", "fts"):
                    con.execute(f"DROP TABLE IF EXISTS {t}")
                con.execute(
                    "CREATE TABLE docs(id TEXT PRIMARY KEY, json_rel TEXT, pdf_rel TEXT, titel TEXT,"
                    " datum TEXT, korrespondent TEXT, typ TEXT, tags TEXT, quelle TEXT, seiten INTEGER,"
                    " ocr TEXT, geloescht INTEGER, importiert_am TEXT, geaendert_am TEXT,"
                    " json_mtime_ns INTEGER, json_size INTEGER, textlaenge INTEGER, felder TEXT,"
                    " pruefen INTEGER DEFAULT 0, faellig_erledigt INTEGER DEFAULT 0, mail_rolle TEXT DEFAULT '', mail_gruppe TEXT DEFAULT '')")
                con.execute("CREATE INDEX docs_datum ON docs(datum)")
                con.execute("CREATE INDEX docs_mailgruppe ON docs(mail_gruppe)")
                con.execute("CREATE INDEX docs_pruefen ON docs(pruefen)")
                con.execute("CREATE UNIQUE INDEX docs_json ON docs(json_rel)")
                con.execute("CREATE TABLE doc_tags(id TEXT, tag TEXT COLLATE NOCASE, PRIMARY KEY(id, tag))")
                con.execute("CREATE INDEX doc_tags_tag ON doc_tags(tag)")
                con.execute("CREATE TABLE doc_felder(id TEXT, feld TEXT, zahl REAL, text TEXT, PRIMARY KEY(id, feld))")
                con.execute("CREATE INDEX doc_felder_feld ON doc_felder(feld, zahl, text)")
                # 1.13.0: Quellpfade der Originale in Vergleichsform – nur für den Filter „Importierte Ordner“
                con.execute("CREATE TABLE doc_ordner(id TEXT, pfad TEXT, PRIMARY KEY(id, pfad))")
                con.execute("CREATE TABLE hashes(sha256 TEXT, id TEXT, PRIMARY KEY(sha256, id))")
                try:
                    con.execute(
                        "CREATE VIRTUAL TABLE fts USING fts5(id UNINDEXED, titel, korrespondent, typ,"
                        " tags, notiz, text, tokenize='unicode61 remove_diacritics 2')")
                except sqlite3.OperationalError:
                    raise ArchiveError(SP.t('pk.109'))
                con.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
            con.commit()
        except sqlite3.OperationalError as e:
            if self._ist_gesperrt(e):
                log(f"Index: Datei gesperrt beim Anlegen der Tabellen ({e}) – {self.index_path}")
                raise IndexGesperrt(self._gesperrt_meldung()) from e
            raise
        finally:
            con.close()

    # ── Pfade ───────────────────────────────────────────────────────────────
    def path(self, rel):
        """Absoluter Pfad einer Archivdatei; Pfade außerhalb des Archivs werden abgelehnt.
        0.5.1: Nur der ORDNER wird aufgelöst, der Dateiname bleibt so, wie er verlangt wird. Unter Windows liefert
        resolve() bei einer vorhandenen Datei deren Schreibweise auf dem Datenträger („…_AMAZON_…pdf“ statt des
        verlangten „…_amazon_…pdf“) – dann ließ sich eine Datei nie nur in der Groß-/Kleinschreibung umbenennen
        (gefunden im ersten Testlauf unter Windows, 09.10.2026; unter Linux nicht sichtbar)."""
        q = self.root / rel
        if q.name in ("", ".", "..") or os.path.islink(q):
            p = q.resolve()                     # Sonderfälle und Verknüpfungen: wie bisher vollständig auflösen
        else:
            p = Path(os.path.normpath(str(q.parent.resolve() / q.name)))
        try:
            p.relative_to(self.root.resolve())
        except ValueError as exc:
            raise ArchiveError(SP.t('pk.110')) from exc
        return p

    # ── Metadaten lesen/schreiben ───────────────────────────────────────────
    # 0.14.5 (Review C2, F1): Felder, die Index und Oberfläche benutzen, mit erwartetem Datentyp. Falscher Typ → Standardwert
    # und Warnung; die Datei selbst wird beim Lesen nicht umgeschrieben (erst ein Speichern schreibt die berichtigten Werte).
    _TEXT_FELDER = ("titel", "datum", "datum_quelle", "korrespondent", "typ", "notiz", "quelle", "ocr", "ocr_sprache",
                    "pdf", "importiert_am", "geaendert_am", "text")

    @staticmethod
    def _typen_absichern(m, probleme):
        def falsch(k):
            if probleme is not None:
                probleme.append(k)
        for k in Archive._TEXT_FELDER:
            v = m.get(k)
            if isinstance(v, str):
                continue
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                m[k] = str(v)                         # Zahl statt Text: Inhalt behalten
            else:
                m[k] = "" if k not in ("quelle", "ocr") else ("Datei" if k == "quelle" else "fehlt")
            falsch(k)
        s = m.get("seiten")
        if isinstance(s, bool) or not isinstance(s, (int, float)) or not math.isfinite(s) or s < 0:
            if isinstance(s, str) and s.strip().isdigit():
                m["seiten"] = int(s.strip())
            else:
                m["seiten"] = 0
            falsch("seiten")
        elif not isinstance(s, int):
            m["seiten"] = int(s)
        o = m.get("originale")
        if not isinstance(o, list):
            m["originale"] = []
            falsch("originale")
        elif not all(isinstance(e, dict) for e in o):
            m["originale"] = [e for e in o if isinstance(e, dict)]
            falsch("originale")
        if m.get("geloescht_am") is not None and not isinstance(m["geloescht_am"], str):
            m["geloescht_am"] = None
            falsch("geloescht_am")
        if m.get("herkunft") is not None and not isinstance(m["herkunft"], dict):
            m["herkunft"] = None
            falsch("herkunft")
        if not isinstance(m.get("tags"), list):
            if "tags" in m:
                falsch("tags")
            m["tags"] = []
        elif not all(isinstance(t, str) for t in m["tags"]):
            m["tags"] = [str(t) for t in m["tags"] if isinstance(t, (str, int, float)) and not isinstance(t, bool)]
            falsch("tags")
        # Seitenangaben (seiten_bearbeiten, _natur): unbrauchbare Angaben entfallen – es gilt dann die PDF, wie sie ist
        if "seitenfolge" in m and not (isinstance(m["seitenfolge"], list)
                                       and all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in m["seitenfolge"])):
            m.pop("seitenfolge")
            falsch("seitenfolge")
        if "seitendrehung" in m and not (isinstance(m["seitendrehung"], dict) and all(
                isinstance(k, str) and k.isdigit() and isinstance(v, int) and not isinstance(v, bool)
                for k, v in m["seitendrehung"].items())):
            m.pop("seitendrehung")
            falsch("seitendrehung")
        if "seiten_natur" in m and not (isinstance(m["seiten_natur"], int) and not isinstance(m["seiten_natur"], bool)
                                        and m["seiten_natur"] > 0):
            m.pop("seiten_natur")
            falsch("seiten_natur")

    @staticmethod
    def _normalize(meta, probleme=None):
        m = dict(meta)
        m.setdefault("format", FORMAT_VERSION)
        m.setdefault("titel", "")
        m.setdefault("datum", "")
        m.setdefault("datum_quelle", "")
        m.setdefault("korrespondent", "")
        m.setdefault("typ", "")
        m.setdefault("tags", [])
        m.setdefault("notiz", "")
        m.setdefault("quelle", "Datei")
        m.setdefault("seiten", 0)
        m.setdefault("ocr", "fehlt")
        m.setdefault("ocr_sprache", "")
        m.setdefault("pdf", "")
        m.setdefault("originale", [])
        m.setdefault("importiert_am", "")
        m.setdefault("geaendert_am", m["importiert_am"])
        m.setdefault("geloescht", False)
        m.setdefault("geloescht_am", None)
        m.setdefault("herkunft", None)
        m.setdefault("text", "")
        # 1.8.0: Prüfsumme der PDF nur, wenn sie gültig ist (64 Hex-Zeichen und bekannter Stand), sonst beide Felder weg
        ps = m.get("pdf_sha256")
        if not (isinstance(ps, str) and _HEX64.match(ps) and m.get("pdf_sha256_stand") in PDF_PRUEFSUMME_STAENDE):
            m.pop("pdf_sha256", None)
            m.pop("pdf_sha256_stand", None)
        Archive._typen_absichern(m, probleme)
        # Posteingang (0.2.20): nur ein ausdrücklich gesetztes True zählt; Altbestand ohne Feld = erledigt
        m["pruefen"] = m.get("pruefen") is True
        # Fälligkeit erledigt (0.2.30): „bezahlt/erledigt“ – das Dokument erscheint nicht mehr unter „Fällig“
        m["faellig_erledigt"] = m.get("faellig_erledigt") is True
        # Typ automatisch gesetzt (0.2.40): Marke nur, solange Sie den Typ nicht selbst gesetzt/bestätigt haben – solche
        # Dokumente zählen nicht als Lernmaterial (sonst würde das Programm von seinen eigenen Entscheidungen lernen)
        if m.get("typ_auto") is True and m.get("typ"):
            m["typ_auto"] = True
        else:
            m.pop("typ_auto", None)
        if not isinstance(m.get("felder"), dict):
            m["felder"] = {}
        # 0.2.43: Korrespondent bzw. Felder (Betrag, Fälligkeit) automatisch gesetzt – Marke bis Sie das Dokument speichern
        if m.get("korr_auto") is True and m.get("korrespondent"):
            m["korr_auto"] = True
        else:
            m.pop("korr_auto", None)
        # 0.9.0: Archiv-PDF ist PDF/A (nur „2b“ u. ä.); jede Änderung der PDF (Texterkennung, Seiten) entfernt die Angabe
        if not (isinstance(m.get("pdfa"), str) and re.fullmatch(r"[1-3][abu]", m["pdfa"])):
            m.pop("pdfa", None)
        fa = m.get("felder_auto")
        fa = [f for f in fa if isinstance(f, str) and f in m["felder"]] if isinstance(fa, list) else []
        if fa:
            m["felder_auto"] = list(dict.fromkeys(fa))
        else:
            m.pop("felder_auto", None)
        # 0.12.0: Tags, die eine Regel gesetzt hat – Marke „automatisch“ bis Sie das Dokument speichern (kein Lernmaterial)
        ta = m.get("tags_auto")
        ta = [t for t in ta if isinstance(t, str) and t in m["tags"]] if isinstance(ta, list) else []
        if ta:
            m["tags_auto"] = list(dict.fromkeys(ta))
        else:
            m.pop("tags_auto", None)
        # 0.12.0: Namen der Regeln, die beim Import (oder bei „Regeln anwenden“) gegriffen haben (Stand zu dem Zeitpunkt)
        rt = m.get("regeln_treffer")
        rt = [x.strip()[:REGELN_TREFFER_NAME_MAX] for x in rt if isinstance(x, str) and x.strip()] if isinstance(rt, list) else []
        if rt:
            m["regeln_treffer"] = list(dict.fromkeys(rt))[:REGELN_TREFFER_MAX]
        else:
            m.pop("regeln_treffer", None)
        return m

    def _read_meta(self, path):
        """Liest eine Dokument-JSON. 0.14.5: Felder mit falschem Datentyp stehen danach in `lese_probleme()` (je Faden)."""
        probleme: list[str] = []
        self._lese_tl.probleme = probleme
        with open(path, "r", encoding="utf-8") as f:
            m = json.load(f)
        if not isinstance(m, dict) or not isinstance(m.get("id"), str) or not _ID_RE.match(m["id"]):
            raise ValueError(SP.t('pk.111'))
        return self._normalize(m, probleme)

    def lese_probleme(self):
        """Felder mit falschem Datentyp beim letzten `_read_meta` dieses Fadens (0.14.5, Review C2, F1)."""
        return list(getattr(self._lese_tl, "probleme", []))

    # ── Metadaten-Dateien wiederherstellen (0.2.42) ─────────────────────────
    _PDF_NAME_RE = re.compile(r"^(\d{4}-\d{2}-\d{2}|ohne-Datum|no-date)_(.+)_(.+)_([a-z0-9]{6})\.pdf$", re.I)

    def _originale_suchen(self, doc_id):
        """Originaldateien eines Dokuments im Ordner originale (<ID>.original.<Endung>, weitere: -2, -3 …)."""
        base = self.root / "originale"
        out = []
        if base.exists():
            for p in base.glob(f"*/{doc_id}.original*"):
                if p.is_file() and not re.search(r"\.tmp[0-9a-f]*$", p.name):
                    out.append(p)

        def nr(p):
            m = re.match(rf"{doc_id}\.original(?:-(\d+))?", p.name)
            return int(m.group(1)) if m and m.group(1) else 1
        out.sort(key=lambda p: (nr(p), p.name))
        return [{"datei": p.relative_to(self.root).as_posix(), "name": p.name, "sha256": sha256_file(p),
                 "groesse": p.stat().st_size} for p in out]

    def _meta_wiederherstellen_aus_index(self, con, r):
        """Metadaten aus dem Suchindex zusammensetzen (Titel, Datum, Korrespondent, Typ, Tags, Notiz, Felder,
        Posteingang, Text …). Nicht im Index stehen: Herkunft des Datums, Herkunft einer E-Mail, OCR-Sprache,
        eigene Seitenreihenfolge und die ursprünglichen Dateinamen der Originale."""
        f = con.execute("SELECT notiz, text FROM fts WHERE id=?", (r["id"],)).fetchone()
        try:
            tags = json.loads(r["tags"] or "[]")
        except ValueError:
            tags = []
        try:
            felder = json.loads(r["felder"] or "{}")
        except ValueError:
            felder = {}
        jetzt = now_iso()
        return self._normalize({
            "id": r["id"], "erzeugt_mit": f"{APP_NAME} {VERSION} (wiederhergestellt aus dem Suchindex)",
            "titel": r["titel"] or "", "datum": r["datum"] or "", "datum_quelle": "",
            "korrespondent": r["korrespondent"] or "", "typ": r["typ"] or "", "tags": tags if isinstance(tags, list) else [],
            "notiz": (f["notiz"] if f else "") or "", "quelle": r["quelle"] or "Datei", "seiten": int(r["seiten"] or 0),
            "ocr": r["ocr"] or "vorhanden", "ocr_sprache": "", "pdf": r["pdf_rel"],
            "originale": self._originale_suchen(r["id"]),
            "importiert_am": r["importiert_am"] or jetzt, "geaendert_am": jetzt,
            "geloescht": bool(r["geloescht"]), "geloescht_am": jetzt if r["geloescht"] else None, "herkunft": None,
            "felder": felder if isinstance(felder, dict) else {}, "pruefen": bool(r["pruefen"]),
            "faellig_erledigt": bool(r["faellig_erledigt"]), "text": (f["text"] if f else "") or "",
            "wiederhergestellt": {"am": jetzt, "aus": "Suchindex"}})

    def _meta_wiederherstellen_aus_pdf(self, pdf):
        """Letzter Ausweg (kein Indexeintrag mehr): Datum, Korrespondent und Typ aus dem Dateinamen, Text aus der PDF."""
        m = self._PDF_NAME_RE.match(pdf.name)
        if not m:                                    # 0.9.3: Aufrufer prüft das schon; hier nicht mit AttributeError abstürzen
            raise ValueError(SP.t('pk.112', name=pdf.name))
        datum, korr, typ, doc_id = m.groups()
        # 1.6.0: Ersatzwörter der Ordnersprache; die deutschen gelten immer (Dateien aus 1.5.0 und früher), die englischen nur im
        # englischen Ordner (in einem deutschen Ordner wäre „Unknown“ ein echter Name).
        _d, _k, _t = ERSATZWOERTER["de"]
        _ed, _ek, _et = ERSATZWOERTER["en"]
        en = self.ordnersprache == "en"
        korr = "" if korr == _k or (en and korr == _ek) else korr.replace("-", " ")
        typ = "" if typ == _t or (en and typ == _et) else typ.replace("-", " ")
        try:
            text = pdf_text(pdf)
        except Exception:
            text = ""
        try:
            seiten = pdf_seitenzahl(pdf)
        except Exception:
            seiten = 0
        jetzt = now_iso()
        imp = datetime.datetime.fromtimestamp(pdf.stat().st_mtime, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return self._normalize({
            "id": doc_id.lower(), "erzeugt_mit": f"{APP_NAME} {VERSION} (wiederhergestellt aus der PDF)",
            "titel": guess_title("", text) if text else pdf.stem, "datum": "" if datum.lower() in (_d.lower(), _ed.lower()) else datum,
            "datum_quelle": "", "korrespondent": korr, "typ": typ, "tags": [], "notiz": "", "quelle": "Datei",
            "seiten": seiten, "ocr": "vorhanden" if text.strip() else "fehlt", "pdf": pdf.relative_to(self.root).as_posix(),
            "originale": self._originale_suchen(doc_id.lower()), "importiert_am": imp, "geaendert_am": jetzt,
            "pruefen": True, "text": text, "wiederhergestellt": {"am": jetzt, "aus": "PDF"}})

    def metadateien_pruefen(self, reparieren=False, con=None, automatisch=False):
        """Findet Dokumente, deren Metadaten-Datei (JSON) fehlt, obwohl die PDF noch da ist, und stellt sie auf
        Wunsch wieder her: zuerst aus dem Suchindex (vollständig bis auf wenige Angaben), sonst aus der PDF.
        Anlass: Bis 0.2.41 löschte eine Änderung nur der Groß-/Kleinschreibung (z. B. „Amazon“ → „AMAZON“) unter
        Windows die Metadaten-Datei. Rückgabe: Liste {id, titel, pdf, aus, ok, fehler}."""
        with self.lock:
            return self._metadateien_pruefen(reparieren, con, automatisch)

    def _metadateien_pruefen(self, reparieren, con, automatisch=False):
        eigene = con is None
        if eigene:
            con = self._db()
        out = []
        try:
            ids_json = set()
            base = self.root / "dokumente"
            if base.exists():
                for jp in base.rglob("*.json"):
                    m = re.search(r"([a-z0-9]{6})(?:\.geloescht)?\.json$", jp.name)
                    if m:
                        ids_json.add(m.group(1))
            im_index = set()
            for r in con.execute("SELECT * FROM docs").fetchall():
                im_index.add(r["id"])
                if self.path(r["json_rel"]).exists() or r["id"] in ids_json:
                    continue
                pdf = self.path(r["pdf_rel"]) if r["pdf_rel"] else None
                if not (pdf and pdf.exists()):
                    continue                         # PDF auch weg: wirklich gelöscht – nichts wiederherzustellen
                out.append({"id": r["id"], "titel": r["titel"], "pdf": r["pdf_rel"], "aus": "Suchindex",
                            "json_rel": r["json_rel"], "_row": r})
            if base.exists():
                for pdf in base.rglob("*.pdf"):
                    m = self._PDF_NAME_RE.match(pdf.name)
                    if not m:
                        continue
                    i = m.group(4).lower()
                    if i in ids_json or i in im_index:
                        continue
                    out.append({"id": i, "titel": pdf.stem, "pdf": pdf.relative_to(self.root).as_posix(), "aus": "PDF",
                                "json_rel": pdf.relative_to(self.root).with_suffix(".json").as_posix(), "_pdf": pdf})
            if reparieren:
                for e in out:
                    try:
                        meta = (self._meta_wiederherstellen_aus_index(con, e["_row"]) if e["aus"] == "Suchindex"
                                else self._meta_wiederherstellen_aus_pdf(e["_pdf"]))
                        jp = self.path(e["json_rel"])
                        write_json_atomic(jp, meta)
                        st = jp.stat()
                        self._upsert(con, meta, e["json_rel"], st.st_mtime_ns, st.st_size)
                        e.update(ok=True, titel=meta["titel"], automatisch=bool(automatisch))
                        log(f"Metadaten-Datei wiederhergestellt ({e['aus']}): {e['json_rel']}")
                    except Exception as ex:
                        e.update(ok=False, fehler=f"{ex.__class__.__name__}: {ex}")
                        log(f"Metadaten-Datei {e['json_rel']} nicht wiederherstellbar", exc=True)
                con.commit()
                if out:
                    self.wiederhergestellt.extend({k: v for k, v in e.items() if not k.startswith("_")}
                                                  for e in out if e.get("ok"))
        finally:
            if eigene:
                con.close()
        return [{k: v for k, v in e.items() if not k.startswith("_")} for e in out]

    def _upsert(self, con, meta, json_rel, mtime_ns, size, frisch=False):
        """Schreibt ein Dokument in den Index. `frisch=True`: die Tabellen sind leer (Neuaufbau) – die
        Löschschritte entfallen. Das spart bei großen Archiven viel Zeit, denn ein DELETE auf der
        Volltexttabelle liest sie jedes Mal vollständig durch."""
        self._aenderung_melden()
        i = meta["id"]
        # 0.14.5 (Review C2, F1): erst alle Werte berechnen (hier kann ein falscher Datentyp scheitern), dann schreiben –
        # so bleibt bei einem Fehler nichts halb im Index stehen, und der Aufrufer überspringt nur dieses Dokument.
        tags = [str(t) for t in meta["tags"]]
        felder, f_rows = {}, []
        for k, v in (meta.get("felder") or {}).items():
            if not (isinstance(k, str) and _FELD_ID_RE.match(k)):
                continue
            if isinstance(v, bool):
                f_rows.append((i, k, 1.0 if v else 0.0, None))
            elif isinstance(v, (int, float)) and math.isfinite(v):
                f_rows.append((i, k, float(v), None))
            elif isinstance(v, str) and v.strip():
                f_rows.append((i, k, None, v))
            else:
                continue
            felder[k] = v
        txt = {k: meta[k] for k in ("pdf", "titel", "datum", "korrespondent", "typ", "quelle", "ocr", "importiert_am",
                                    "geaendert_am", "notiz", "text")}
        for k, v in txt.items():
            if not isinstance(v, str):
                raise TypeError(SP.t('kn.feld_datentyp', k=k, typ=type(v).__name__))
        seiten = int(meta["seiten"] or 0)
        hashes = [o["sha256"] for o in meta["originale"] if isinstance(o, dict) and isinstance(o.get("sha256"), str) and o["sha256"]]
        pfade = {pfad_schluessel(o["quell_pfad"]) for o in meta["originale"] if isinstance(o, dict) and isinstance(o.get("quell_pfad"), str) and o["quell_pfad"]}
        werte: tuple[Any, ...] = (i, json_rel, txt["pdf"], txt["titel"], txt["datum"], txt["korrespondent"], txt["typ"],
                 json.dumps(tags, ensure_ascii=False), txt["quelle"], seiten, txt["ocr"],
                 1 if meta["geloescht"] else 0, txt["importiert_am"], txt["geaendert_am"],
                 mtime_ns, size, len(txt["text"]), json.dumps(felder, ensure_ascii=False),
                 1 if meta["pruefen"] else 0, 1 if meta["faellig_erledigt"] else 0)
        her = meta.get("herkunft") if isinstance(meta.get("herkunft"), dict) else {}
        mail_rolle = str(her.get("mail_rolle") or "") if her.get("mail_rolle") in ("mail", "anhang") else ""
        werte += (mail_rolle, str(her.get("mail_gruppe") or "")[:40] if mail_rolle else "")
        if not frisch and con.execute("SELECT 1 FROM docs WHERE id=?", (i,)).fetchone():
            for t in ("docs", "fts", "doc_tags", "doc_felder", "doc_ordner", "hashes"):
                con.execute(f"DELETE FROM {t} WHERE id=?", (i,))
        con.execute(
            "INSERT INTO docs(id,json_rel,pdf_rel,titel,datum,korrespondent,typ,tags,quelle,seiten,ocr,"
            "geloescht,importiert_am,geaendert_am,json_mtime_ns,json_size,textlaenge,felder,pruefen,faellig_erledigt,"
            "mail_rolle,mail_gruppe) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", werte)
        for t in tags:
            con.execute("INSERT OR IGNORE INTO doc_tags(id,tag) VALUES(?,?)", (i, t))
        for row in f_rows:
            con.execute("INSERT OR REPLACE INTO doc_felder(id,feld,zahl,text) VALUES(?,?,?,?)", row)
        for p in sorted(pfade):
            con.execute("INSERT OR IGNORE INTO doc_ordner(id,pfad) VALUES(?,?)", (i, p))
        for h in hashes:
            con.execute("INSERT OR IGNORE INTO hashes(sha256,id) VALUES(?,?)", (h, i))
        con.execute("INSERT INTO fts(id,titel,korrespondent,typ,tags,notiz,text) VALUES(?,?,?,?,?,?,?)",
                    (i, txt["titel"], txt["korrespondent"], txt["typ"], " ".join(tags), txt["notiz"], txt["text"]))

    def _drop_from_index(self, con, doc_id):
        self._aenderung_melden()
        for t in ("docs", "fts", "doc_tags", "doc_felder", "doc_ordner", "hashes"):
            con.execute(f"DELETE FROM {t} WHERE id=?", (doc_id,))

    def _aenderung_melden(self):
        """0.15.0: Jede Änderung an einem Dokument läuft über den Index (_upsert/_drop_from_index) – hier wird sie gemeldet,
        damit das Programm Inhaltsverzeichnis.html gesammelt neu schreibt. Fehler im Empfänger stören die Änderung nie."""
        cb = self.bei_aenderung
        if cb is not None:
            try:
                cb()
            except Exception:                       # noqa: BLE001 – die Änderung selbst ist geschehen, die Meldung ist Zusatz
                log("Meldung „Dokument geändert“ fehlgeschlagen", exc=True)

    # ── Inhaltsverzeichnis.html (0.15.0) ─────────────────────────────────────
    def inhaltsverzeichnis_eintraege(self):
        """Alle Dokumente (auch Papierkorb, ohne Löschmarken) direkt aus den JSON-Dateien – nicht aus dem Index: Die Seite soll
        zeigen, was wirklich im Ordner liegt, auch wenn der Index gerade aufgebaut wird."""
        base = self.root / "dokumente"
        out, gesehen = [], set()
        try:
            dateien = sorted(base.rglob("*.json")) if base.is_dir() else []
        except OSError:
            dateien = []
        for jp in dateien:
            if jp.name.lower().endswith(LOESCHMARKE_ENDUNG):
                continue
            try:
                m = self._read_meta(jp)
            except (OSError, ValueError, TypeError, AttributeError, KeyError):
                continue
            if m.get("endgueltig") or m["id"] in gesehen:
                continue
            gesehen.add(m["id"])
            namen = [str(o.get("name") or "") for o in m.get("originale") or [] if isinstance(o, dict) and o.get("name")]
            out.append({"id": m["id"], "datum": m.get("datum") or "", "titel": m.get("titel") or "",
                        "korrespondent": m.get("korrespondent") or "", "typ": m.get("typ") or "",
                        "tags": [str(x) for x in (m.get("tags") or [])], "original": ", ".join(namen),
                        "pdf": m.get("pdf") or "", "geloescht": bool(m.get("geloescht")),
                        "notiz": m.get("notiz") or "", "text": m.get("text") or "",
                        "originale": [{"name": str(o.get("name") or ""), "datei": str(o.get("datei") or "")}
                                      for o in m.get("originale") or [] if isinstance(o, dict) and o.get("name")],
                        "gruppe": str((m.get("herkunft") or {}).get("mail_gruppe") or "") if isinstance(m.get("herkunft"), dict) else "",
                        "rolle": str((m.get("herkunft") or {}).get("mail_rolle") or "") if isinstance(m.get("herkunft"), dict) else ""})
        return out

    def inhaltsverzeichnis_schreiben(self, sperre_s=30.0):
        """Schreibt Inhaltsverzeichnis.html oben in den Dokumentenordner. Rückgabe: "geschrieben", "unveraendert" (Inhalt gleich –
        Datei bleibt unberührt) oder "belegt" (das Archiv war `sperre_s` Sekunden gesperrt, z. B. großer Index-Abgleich).
        Atomar: erst eine Zwischendatei (….tmp<hex>, die Sicherung übergeht sie), dann ersetzen – bricht etwas ab, bleibt die
        bisherige Seite vollständig erhalten. OSError geht an den Aufrufer."""
        if not self.lock.acquire(timeout=sperre_s):
            return "belegt"
        try:
            eintraege = self.inhaltsverzeichnis_eintraege()
        finally:
            self.lock.release()                 # 1.14.0: nur das Lesen braucht die Sperre; Speichern und Import warten nicht mehr auf die Seite
        roh = inhaltsverzeichnis_html(eintraege, self.ordnersprache)
        pruef = hashlib.sha256(roh.replace(_INHALT_HASH, "").encode("utf-8")).hexdigest()
        ziel = self.root / INHALTSVERZEICHNIS
        try:
            alt = ziel.read_text(encoding="utf-8", errors="replace")[:4000]
            m = _INHALT_HASH_RE.search(alt)
            if m and m.group(1) == pruef:
                return "unveraendert"
        except OSError:
            pass
        jetzt = datetime.datetime.now()
        stand = SP.t_in(self.ordnersprache, "iv.stand_wert", datum=SP.datum_anzeige(jetzt, self.ordnersprache),
                        zeit=f"{jetzt.hour:02d}:{jetzt.minute:02d}")
        text = roh.replace(_INHALT_HASH, pruef).replace(_INHALT_STAND, stand)
        tmp = ziel.with_name(ziel.name + ".tmp" + secrets.token_hex(3))
        try:
            with open(tmp, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
            _retry(lambda: os.replace(tmp, ziel))
        except BaseException:
            with contextlib.suppress(OSError):
                tmp.unlink()
            raise
        return "geschrieben"

    # ── Index-Abgleich mit Fortschritt, Zeitmessung und Abbruch (0.2.19) ─────
    def _status(self, **kw):
        with self._st_lock:
            self.index_status.update(kw)

    def index_info(self):
        """Zustand des Index-Abgleichs für die Oberfläche: Fortschritt, Dauer, „ungewöhnlich lang“."""
        with self._st_lock:
            st = dict(self.index_status)
        jetzt = time.monotonic()
        laeuft = st["state"] == "laeuft"
        dauer = (jetzt - st["start"]) if (laeuft and st["start"] is not None) else st["dauer"]
        still = (jetzt - st["letzter"]) if (laeuft and st["letzter"] is not None) else 0.0
        langsam = bool(laeuft and st["voll"] and (dauer >= INDEX_LANGSAM_S or still >= INDEX_STILLSTAND_S))
        return {"state": st["state"], "voll": st["voll"], "phase": st["phase"], "done": st["done"],
                "total": st["total"], "geaendert": st["geaendert"], "dauer_s": round(dauer, 1),
                "stillstand_s": round(still, 1), "langsam": langsam, "meldung": st["meldung"]}

    def abbrechen(self):
        """Bricht einen laufenden Index-Abgleich ab (er bricht beim nächsten Dokument ab)."""
        self._abbruch.set()

    def sync_index(self, full=False):
        """Gleicht den Index mit den JSON-Dateien im Archiv ab (neu/geändert/entfernt).
        Fortschritt und Zeiten stehen in `index_status` (`index_info()`) und im Protokoll."""
        with self.lock:
            self.warnings = []
            self._abbruch.clear()
            art = "Neuaufbau" if full else "Abgleich"
            t0 = time.monotonic()
            t_lesen = t_schreiben = 0.0
            self._status(state="laeuft", voll=bool(full), phase="Dateien suchen", done=0, total=0, geaendert=0,
                         start=t0, letzter=t0, ende=None, dauer=0.0, meldung="")
            con = None
            try:
                con = self._db()
                try:                                 # 0.2.42: fehlende Metadaten-Dateien zuerst aus dem Index retten
                    rep = self.metadateien_pruefen(reparieren=True, con=con, automatisch=True)
                    for e in rep:
                        self.warnings.append(SP.t('kn.index.meta_fehlte_ok', rel=e['json_rel'], aus=SP.t('kn.index.aus_pdf' if e["aus"] == "PDF" else 'kn.index.aus_suchindex'))
                                             if e.get("ok") else SP.t('kn.index.meta_fehlte_nein', rel=e['json_rel'], fehler=e.get("fehler", "")))
                except Exception:
                    log("Index: Prüfung auf fehlende Metadaten-Dateien fehlgeschlagen", exc=True)
                try:                                 # 0.2.43: Dateinamen an die Schreibweise angleichen („AMAZON“ → „amazon“)
                    ang = self.dateinamen_pruefen(reparieren=True, con=con)
                    self.angeglichen.extend(e for e in ang if e.get("ok"))
                except Exception:
                    log("Index: Angleichen der Dateinamen fehlgeschlagen", exc=True)
                if full:
                    for t in ("docs", "fts", "doc_tags", "doc_felder", "doc_ordner", "hashes"):
                        con.execute(f"DELETE FROM {t}")
                known = {r["json_rel"]: (r["id"], r["json_mtime_ns"], r["json_size"])
                         for r in con.execute("SELECT id,json_rel,json_mtime_ns,json_size FROM docs")}
                seen: set[str] = set()
                ids_seen: dict[str, str] = {}
                base = self.root / "dokumente"
                files = sorted(base.rglob("*.json")) if base.exists() else []
                # 0.15.0 (Windows-Fund 17.11.2026, „733 statt 331“): Löschmarken (<ID>.geloescht.json) sind keine Dokumente. Bis 0.14.9
                # zählten sie im Fortschritt mit; in den Index kamen sie nie (endgueltig → nur entfernen). Deshalb hier übergehen.
                marken = sum(1 for f in files if f.name.lower().endswith(LOESCHMARKE_ENDUNG))
                files = [f for f in files if not f.name.lower().endswith(LOESCHMARKE_ENDUNG)]
                total = len(files)
                log(f"Index: {art} gestartet – {total} Dokument-Dateien ({marken} Löschmarken übergangen), bisher im Index: {len(known)}")
                self._status(phase="Dokumente einlesen", total=total, letzter=time.monotonic())
                changed = 0
                for n, jp in enumerate(files, 1):
                    if self._abbruch.is_set():
                        raise IndexAbgebrochen("Index-Abgleich abgebrochen.")
                    rel = jp.relative_to(self.root).as_posix()
                    try:
                        st = jp.stat()
                    except OSError:
                        continue
                    seen.add(rel)
                    k = known.get(rel)
                    if k and k[1] == st.st_mtime_ns and k[2] == st.st_size:
                        if k[0] in ids_seen and ids_seen[k[0]] != rel:          # 0.14.1 (F5)
                            ids_seen[k[0]] = self._doppelt_aufloesen(con, k[0], ids_seen[k[0]], rel)
                            changed += 1
                        else:
                            ids_seen[k[0]] = rel
                    else:
                        ta = time.monotonic()
                        self._lese_tl.probleme = []
                        try:
                            meta = self._read_meta(jp)
                        except Exception as e:
                            self.warnings.append(SP.t('kn.index.nicht_lesbar', rel=rel, e=e))
                            meta = None
                        probleme = self.lese_probleme()
                        if meta is not None and probleme:          # 0.14.5 (Review C2, F1)
                            self.warnings.append(SP.t('kn.index.datentyp', rel=rel, felder=', '.join(probleme)))
                        tb = time.monotonic()
                        t_lesen += tb - ta
                        if meta is not None:
                            if meta.get("endgueltig"):
                                if k:
                                    self._drop_from_index(con, k[0])
                            elif meta["id"] in ids_seen and ids_seen[meta["id"]] != rel:
                                # 0.14.1 (F5): bis 0.14.0 „– ignoriert“, oft die richtige Datei (Absturz beim Umbenennen)
                                ids_seen[meta["id"]] = self._doppelt_aufloesen(con, meta["id"], ids_seen[meta["id"]], rel)
                                changed += 1
                            else:
                                ids_seen[meta["id"]] = rel
                                if meta["pdf"] and not (self.root / meta["pdf"]).exists():
                                    if self._pdf_wiederfinden(meta, rel):
                                        st = jp.stat()
                                    else:
                                        self.warnings.append(SP.t('kn.index.pdf_fehlt', rel=rel, pdf=meta['pdf']))
                                try:
                                    self._upsert(con, meta, rel, st.st_mtime_ns, st.st_size, frisch=bool(full))
                                    changed += 1
                                except (TypeError, ValueError, AttributeError, KeyError, OverflowError) as e:
                                    # 0.14.5 (Review C2, F1): bis 0.14.4 brach hier der ganze Abgleich ab („Index-Fehler“)
                                    self.warnings.append(SP.t('kn.index.uebersprungen', rel=rel, e=e))
                                    log(f"Index: {rel} übersprungen – {e.__class__.__name__}: {e}")
                                t_schreiben += time.monotonic() - tb
                    jetzt = time.monotonic()
                    self._status(done=n, geaendert=changed, letzter=jetzt)
                    if n % 100 == 0:
                        log(f"Index: {n} von {total} ({jetzt - t0:.1f} s)")
                for rel, (i, _, _) in known.items():
                    if rel not in seen:
                        self._drop_from_index(con, i)
                        changed += 1
                self._status(phase="Speichern")
                tc = time.monotonic()
                con.commit()
                t_commit = time.monotonic() - tc
                dauer = time.monotonic() - t0
                self._status(state="fertig", phase="", geaendert=changed, dauer=dauer, ende=time.monotonic())
                log(f"Index: {art} fertig – {total} Dateien, {changed} geändert, {dauer:.1f} s "
                    f"(Einlesen {t_lesen:.1f} s, Schreiben {t_schreiben:.1f} s, Speichern {t_commit:.1f} s)"
                    + (f", {len(self.warnings)} Warnung(en)" if self.warnings else ""))
                return changed
            except IndexAbgebrochen:
                self._status(state="abgebrochen", dauer=time.monotonic() - t0, meldung="abgebrochen")
                log(f"Index: {art} abgebrochen nach {time.monotonic() - t0:.1f} s")
                raise
            except sqlite3.OperationalError as e:
                msg = self._gesperrt_meldung() if self._ist_gesperrt(e) else SP.t('kn.index.fehler', e=e)
                self._status(state="fehler", dauer=time.monotonic() - t0, meldung=msg)
                log(f"Index: {art} fehlgeschlagen nach {time.monotonic() - t0:.1f} s – "
                    + ("Index-Datei gesperrt (" + str(e) + ")" if self._ist_gesperrt(e) else str(e)))
                if self._ist_gesperrt(e):
                    raise IndexGesperrt(msg) from e
                raise
            except Exception as e:
                self._status(state="fehler", dauer=time.monotonic() - t0, meldung=f"{e.__class__.__name__}: {e}")
                log(f"Index: {art} fehlgeschlagen nach {time.monotonic() - t0:.1f} s – {e.__class__.__name__}: {e}")
                raise
            finally:
                if con is not None:
                    con.close()

    def _pdf_wiederfinden(self, meta, json_rel):
        """0.14.1 (F5): Fehlt die PDF unter dem eingetragenen Namen, liegt sie nach einem Absturz beim Umbenennen
        (update_meta) unter dem neuen Namen. Gesucht wird genau eine PDF „…_<ID>.pdf“ in „dokumente“; gefunden →
        Eintrag in der Metadaten-Datei berichtigen. Rückgabe: True, wenn berichtigt."""
        doc_id = meta.get("id")
        if not isinstance(doc_id, str) or not _ID_RE.match(doc_id):
            return False
        basis = self.root / "dokumente"
        treffer = [q for q in basis.rglob(f"*_{doc_id}.pdf") if q.is_file()] if basis.is_dir() else []
        if len(treffer) != 1:
            return False
        neu_rel = treffer[0].relative_to(self.root).as_posix()
        alt_rel = meta.get("pdf")
        meta["pdf"] = neu_rel
        write_json_atomic(self.path(json_rel), meta)
        self.warnings.append(SP.t('kn.index.neuer_name', rel=json_rel, neu=neu_rel, alt=alt_rel))
        log(f"{doc_id}: PDF unter neuem Namen wiedergefunden: {alt_rel} -> {neu_rel}")
        return True

    def _doppelt_aufloesen(self, con, doc_id, rel_a, rel_b):
        """0.14.1 (F5): Zwei Metadaten-Dateien mit derselben ID (Absturz zwischen Schreiben der neuen und Löschen der alten
        Datei in update_meta). Es gilt die Datei, deren PDF vorhanden ist, dann die, deren Name zur PDF passt, sonst die
        zuletzt geänderte. Die andere wird
        nicht gelöscht, sondern in „<Name>.doppelt-<Zeit>“ umbenannt (zählt dann nicht mehr als Metadaten-Datei).
        Rückgabe: json_rel der gültigen Datei."""
        def bewertung(rel):
            try:
                m = self._read_meta(self.path(rel))
            except Exception:                   # noqa: BLE001 – unlesbar verliert
                return (False, False, False, ""), None
            pdf = str(m.get("pdf") or "")
            return (True, bool(pdf) and self.path(pdf).is_file(),
                    rel[:-5] == pdf[:-4],         # Name der Metadaten-Datei passt zur PDF (wie update_meta beide anlegt)
                    str(m.get("geaendert_am") or "")), m
        (wa, ma), (wb, mb) = bewertung(rel_a), bewertung(rel_b)
        sieger, verlierer, meta = (rel_a, rel_b, ma) if wa >= wb else (rel_b, rel_a, mb)
        if meta is None:
            self.warnings.append(SP.t('kn.index.doppelt_nichts', rel_b=rel_b, id=doc_id, rel_a=rel_a))
            return rel_a
        stempel = time.strftime("%Y%m%d-%H%M%S")
        alt_p = self.path(verlierer)
        neu_p = alt_p.with_name(alt_p.name + ".doppelt-" + stempel)
        try:
            umbenennen_sicher(alt_p, neu_p)
            was, was_de = SP.t('kn.index.beiseite', name=neu_p.name), SP.t_in('de', 'kn.index.beiseite', name=neu_p.name)
        except OSError as e:
            was, was_de = SP.t('kn.index.beiseite_fehler', e=e), SP.t_in('de', 'kn.index.beiseite_fehler', e=e)
        st = self.path(sieger).stat()
        self._upsert(con, meta, sieger, st.st_mtime_ns, st.st_size)
        self.warnings.append(SP.t('kn.index.doppelt', verlierer=verlierer, id=doc_id, sieger=sieger, was=was))
        log(f"Index: ID {doc_id} doppelt – gültig {sieger}, {was_de}")
        return sieger

    def index_loeschen(self):
        """Löscht die Index-Datei (samt -wal/-shm) und legt sie leer neu an. Ist sie gesperrt
        (anderer Prozess), kommt eine klare Meldung. Die Dokumente selbst bleiben unberührt."""
        with self.lock:
            for suffix in ("-wal", "-shm", ""):
                f = Path(str(self.index_path) + suffix)
                try:
                    f.unlink()
                except FileNotFoundError:
                    pass
                except OSError as e:
                    log(f"Index: {f.name} lässt sich nicht löschen ({e})")
                    raise IndexGesperrt(self._gesperrt_meldung()) from e
            self._init_db()
            self._status(state="leer", voll=False, phase="", done=0, total=0, geaendert=0, meldung="")
            log("Index: Datei gelöscht und leer neu angelegt")

    def rebuild_index(self):
        return self.sync_index(full=True)

    # ── Lesen ───────────────────────────────────────────────────────────────
    def _row(self, doc_id):
        con = self._db()
        try:
            r = con.execute("SELECT * FROM docs WHERE id=?", (doc_id,)).fetchone()
        finally:
            con.close()
        if not r:
            raise NotFound(SP.t('pk.113'))
        return r

    def get(self, doc_id):
        r = self._row(doc_id)
        try:
            return self._read_meta(self.path(r["json_rel"]))
        except FileNotFoundError as exc:
            raise NotFound(SP.t('pk.114')) from exc
        except ArchiveError:
            raise
        except Exception as e:
            raise ArchiveError(SP.t('pk.115', e=e))

    def pdf_path(self, doc_id):
        meta = self.get(doc_id)
        p = self.path(meta["pdf"])
        if not p.exists():
            with self.lock:                     # 0.14.1 (F5): nach Absturz beim Umbenennen unter neuem Namen suchen
                row = self._row(doc_id)
                if self._pdf_wiederfinden(meta, row["json_rel"]):
                    self._write_meta_and_index(meta, row["json_rel"])
                    return self.path(meta["pdf"])
            raise NotFound(SP.t('pk.116'))
        return p

    def original_paths(self, doc_id):
        meta = self.get(doc_id)
        return [(o.get("name", ""), self.path(o["datei"])) for o in meta["originale"]
                if isinstance(o, dict) and o.get("datei")]

    # ── Rückgängig ──────────────────────────────────────────────────────────
    VERLAUF_MAX = 30

    @staticmethod
    def _fingerabdruck(meta):
        """Inhalt der Metadaten ohne Änderungszeitpunkt – erkennt spätere Änderungen sicher."""
        m = {k: v for k, v in meta.items() if k not in ("geaendert_am", "pdf_sha256", "pdf_sha256_stand")}
        return _sha1(json.dumps(m, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()

    def _verlauf_dir(self):
        d = self.tmp_dir / "rueckgaengig"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def aufzeichnen(self, text, ids=()):
        """Kontext für eine Aktion, die sich rückgängig machen lässt:
            with archiv.aufzeichnen("…", ids) as v:
                v.pdf_sichern(id)    # vor Änderungen an der PDF-Datei
                …                    # Änderung
                v.neu.append(id)     # dabei neu angelegte Dokumente
        Geänderte Dokumente werden danach erkannt; ohne Änderung entsteht kein Eintrag."""
        return _Aufzeichnung(self, text, ids)

    def _verlauf_trim(self):
        while len(self.verlauf) > self.VERLAUF_MAX:
            alt = self.verlauf.pop(0)
            for p in alt.get("pdf", {}).values():
                try:
                    Path(p).unlink()
                except OSError:
                    pass

    def rueckgaengig_info(self):
        if not self.verlauf:
            return {"anzahl": 0, "text": ""}
        return {"anzahl": len(self.verlauf), "text": self.verlauf[-1]["text"]}

    def rueckgaengig(self):
        """Macht die jüngste aufgezeichnete Aktion rückgängig. Rückgabe: Beschreibung der Aktion.
        Wurde ein betroffenes Dokument danach anderweitig verändert, wird nichts angefasst."""
        with self.lock:
            if not self.verlauf:
                raise ArchiveError(SP.t('pk.117'))
            e = self.verlauf[-1]
            pruefen = dict(e["nach"])
            pruefen.update(e["neu"])
            konflikt = any(self._konfig_laden(k) != v["nach"] for k, v in (e.get("konfig") or {}).items())
            for i, fp in ([] if konflikt else pruefen.items()):
                try:
                    cur = self.get(i)
                except (NotFound, ArchiveError):
                    cur = None
                if cur is None or self._fingerabdruck(cur) != fp:
                    konflikt = True
                    break
            if konflikt:
                self.verlauf.pop()
                for p in e.get("pdf", {}).values():
                    try:
                        Path(p).unlink()
                    except OSError:
                        pass
                raise ArchiveError(SP.t('pk.118', w=e['text']))
            for i in e["neu"]:
                self._entfernen_ohne_spur(i)
            for i, alt in e["vorher"].items():
                self._wiederherstellen_aus(alt, e.get("pdf", {}).get(i))
            for k, v in (e.get("konfig") or {}).items():
                self._konfig_speichern(k, v["vorher"])
            self.verlauf.pop()
            for p in e.get("pdf", {}).values():
                try:
                    Path(p).unlink()
                except OSError:
                    pass
            return e["text"]

    # ── Versionen (0.14.0) ──────────────────────────────────────────────────
    # Je Bearbeitung eines Dokuments (Angaben oder Seiten) entsteht im Dokumentenordner ein früherer Stand:
    #     versionen/<Dokument-ID>/<Versions-ID>.json   Angaben vorher (+ bei Seitenbearbeitung die Seiten-Angaben)
    #     versionen/<Dokument-ID>/<Versions-ID>.pdf    nur wenn sich die PDF geändert hat
    # Das Original (originale/) wird nie angefasst. Sicherungskopie und Zurückspielen nehmen den Ordner mit,
    # „Endgültig löschen“ löscht ihn mit dem Dokument. Ältere Programmversionen ignorieren ihn.
    VERSIONEN_ORDNER = "versionen"
    _ID_RE = re.compile(r"[a-z0-9]{4,16}")
    _VID_RE = re.compile(r"\d{8}-\d{6}-[0-9a-f]{4}")

    def _versionen_pfad(self, doc_id):
        if not isinstance(doc_id, str) or not self._ID_RE.fullmatch(doc_id):
            raise ArchiveError(SP.t('pk.119'))
        return self.root / self.VERSIONEN_ORDNER / doc_id

    @staticmethod
    def _angaben_aus(meta):
        return {k: copy.deepcopy(meta[k]) for k in VERSION_ANGABEN if k in meta}

    @staticmethod
    def _seitenangaben_aus(meta):
        return {k: copy.deepcopy(meta[k]) for k in VERSION_SEITENANGABEN if k in meta}

    def _version_festhalten(self, doc_id, anlass, alt, aktuell, pdf_sicherung):
        """Hält den Stand `alt` (vor der Bearbeitung) als Version fest. Nur wenn sich Angaben oder PDF wirklich geändert
        haben (Papierkorb, Änderungszeit u. Ä. zählen nicht). Ein Fehler hier darf die Bearbeitung nie abbrechen."""
        try:
            alt_a, neu_a = self._angaben_aus(alt), self._angaben_aus(aktuell)
            if alt_a == neu_a and not pdf_sicherung:
                return
            d = self._versionen_pfad(doc_id)
            vid = self._neue_versions_id(d)
            rec = {"format": 1, "id": doc_id, "version": vid, "zeit": now_iso(), "anlass": str(anlass)[:300],
                   "titel": str(alt.get("titel") or ""), "angaben": alt_a, "pdf": False}
            if pdf_sicherung and Path(pdf_sicherung).is_file():
                copy_atomic(pdf_sicherung, d / (vid + ".pdf"))
                rec.update({"pdf": True, "pdf_sha256": sha256_file(d / (vid + ".pdf")),
                            "seiten_angaben": self._seitenangaben_aus(alt), "seiten": alt.get("seiten")})
            write_json_atomic(d / (vid + ".json"), rec)
            self._versionen_kuerzen(doc_id)
        except Exception:                      # noqa: BLE001 – Sicherheitsnetz, siehe Docstring
            log(f"Version von {doc_id} konnte nicht festgehalten werden", exc=True)

    def _neue_versions_id(self, d):
        """<Datum>-<Uhrzeit>-<Zähler hex>. Der Zähler zählt innerhalb derselben Sekunde hoch: Die Reihenfolge der Versionen
        bleibt auch bei Änderungen im selben Augenblick eindeutig (Sortierung nach Namen)."""
        stempel = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        vorhanden = {p.stem for p in d.glob("*.json")} if d.is_dir() else set()
        n = 0
        while f"{stempel}-{n:04x}" in vorhanden or any(v > f"{stempel}-{n:04x}" for v in vorhanden if v.startswith(stempel)):
            n += 1
        return f"{stempel}-{n:04x}"

    def _versionen_kuerzen(self, doc_id):
        d = self._versionen_pfad(doc_id)
        ids = sorted(p.stem for p in d.glob("*.json") if self._VID_RE.fullmatch(p.stem))
        for vid in ids[:max(0, len(ids) - max(1, int(self.versionen_max)))]:
            for ext in (".pdf", ".json"):            # JSON zuletzt: bricht das Löschen ab, bleibt die Version lesbar
                try:
                    (d / (vid + ext)).unlink()
                except FileNotFoundError:
                    pass

    def versionen_liste(self, doc_id):
        """Frühere Stände eines Dokuments, jüngster zuerst. Beschädigte Einträge werden übergangen."""
        d = self._versionen_pfad(doc_id)
        out = []
        if not d.is_dir():
            return out
        for jp in d.glob("*.json"):
            if not self._VID_RE.fullmatch(jp.stem):
                continue
            try:
                rec = json.loads(jp.read_text(encoding="utf-8"))
                if not isinstance(rec, dict) or rec.get("id") != doc_id or rec.get("version") != jp.stem:
                    continue
                roh_a = rec.get("angaben")
                a = roh_a if isinstance(roh_a, dict) else {}
                mit_pdf = bool(rec.get("pdf")) and (d / (jp.stem + ".pdf")).is_file()
                out.append({"id": jp.stem, "zeit": str(rec.get("zeit") or ""), "anlass": str(rec.get("anlass") or ""),
                            "pdf": mit_pdf, "seiten": rec.get("seiten") if mit_pdf else None,
                            "titel": str(a.get("titel") or rec.get("titel") or ""), "datum": str(a.get("datum") or ""),
                            "korrespondent": str(a.get("korrespondent") or ""), "typ": str(a.get("typ") or ""),
                            "tags": [t for t in (a.get("tags") or []) if isinstance(t, str)] if isinstance(a.get("tags"), list) else []})
            except (OSError, ValueError):
                continue
        out.sort(key=lambda r: r["id"], reverse=True)
        return out

    def _version_lesen(self, doc_id, vid):
        if not isinstance(vid, str) or not self._VID_RE.fullmatch(vid):
            raise ArchiveError(SP.t('pk.120'))
        jp = self._versionen_pfad(doc_id) / (vid + ".json")
        try:
            rec = json.loads(jp.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise NotFound(SP.t('pk.121')) from exc
        if not isinstance(rec, dict) or rec.get("id") != doc_id or rec.get("version") != vid:
            raise NotFound(SP.t('pk.122'))
        return rec

    def version_pdf_pfad(self, doc_id, vid):
        rec = self._version_lesen(doc_id, vid)
        p = self._versionen_pfad(doc_id) / (vid + ".pdf")
        if not rec.get("pdf") or not p.is_file():
            raise NotFound(SP.t('pk.123'))
        return p

    def _angaben_pruefen(self, a):
        """Angaben aus einer Versionsdatei (Datenträger, nicht blind vertrauen): nur bekannte Schlüssel mit passendem Typ."""
        if not isinstance(a, dict):
            raise ArchiveError(SP.t('pk.124'))
        out = {}
        for k in ("titel", "korrespondent", "typ", "notiz", "datum_quelle"):
            if k in a:
                if not isinstance(a[k], str):
                    raise ArchiveError(SP.t('pk.125'))
                out[k] = a[k].replace("\x00", "")[:5000 if k == "notiz" else 200]
        if "datum" in a:
            d = a["datum"]
            if not isinstance(d, str) or (d and not _DATE_RE.match(d)):
                raise ArchiveError(SP.t('pk.126'))
            if d:
                try:
                    datetime.date.fromisoformat(d)
                except ValueError as exc:
                    raise ArchiveError(SP.t('pk.127')) from exc
            out["datum"] = d
        for k in ("typ_auto", "korr_auto", "pruefen", "faellig_erledigt"):
            if k in a:
                if not isinstance(a[k], bool):
                    raise ArchiveError(SP.t('pk.128'))
                out[k] = a[k]
        for k in ("tags", "tags_auto", "regeln_treffer", "felder_auto"):
            if k in a:
                if not isinstance(a[k], list) or not all(isinstance(t, str) for t in a[k]) or len(a[k]) > 200:
                    raise ArchiveError(SP.t('pk.129'))
                out[k] = list(a[k])
        if "felder" in a:
            if not isinstance(a["felder"], dict):
                raise ArchiveError(SP.t('pk.130'))
            bekannt = {d["id"] for d in self.load_felder()}
            out["felder"] = {k: v for k, v in a["felder"].items()
                             if k in bekannt and (v is None or isinstance(v, (str, int, float, bool)))}
        return out

    @staticmethod
    def _seitenangaben_pruefen(sa):
        """0.14.5 (Review C2, F1): Seitenangaben aus einer Versionsdatei (Datenträger) wie die Angaben prüfen – bis 0.14.4
        wurden sie ungeprüft übernommen; ein falscher Typ setzte den Fehler dauerhaft in das Dokument."""
        def kaputt():
            return ArchiveError(SP.t('kn.versionsdatei_kaputt'))
        if not isinstance(sa, dict):
            raise kaputt()
        if "seiten" in sa and (isinstance(sa["seiten"], bool) or not isinstance(sa["seiten"], int) or sa["seiten"] < 0):
            raise kaputt()
        for k in ("ocr", "ocr_sprache", "text"):
            if k in sa and not isinstance(sa[k], str):
                raise kaputt()
        if "pdfa" in sa and not (isinstance(sa["pdfa"], str) and re.fullmatch(r"[1-3][abu]", sa["pdfa"])):
            raise kaputt()
        sf = sa.get("seitenfolge")
        if "seitenfolge" in sa and not (isinstance(sf, list) and all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in sf)):
            raise kaputt()
        sd = sa.get("seitendrehung")
        if "seitendrehung" in sa and not (isinstance(sd, dict) and all(
                isinstance(k, str) and k.isdigit() and isinstance(v, int) and not isinstance(v, bool) for k, v in sd.items())):
            raise kaputt()
        sn = sa.get("seiten_natur")
        if "seiten_natur" in sa and not (isinstance(sn, int) and not isinstance(sn, bool) and sn > 0):
            raise kaputt()
        return sa

    def version_wiederherstellen(self, doc_id, vid):
        """Setzt das Dokument auf den Stand der Version zurück (Angaben; bei Versionen mit PDF-Kopie auch die Seiten).
        Den heutigen Stand hält der Aufrufer über `aufzeichnen` selbst als neue Version fest.
        Beim Teilen entstandene neue Dokumente bleiben bestehen. Rückgabe: Metadaten."""
        with self.lock:
            rec = self._version_lesen(doc_id, vid)
            cur = self.get(doc_id)
            if cur.get("geloescht"):
                raise ArchiveError(SP.t('pk.131'))
            alt_a = self._angaben_pruefen(rec.get("angaben"))
            neu = copy.deepcopy(cur)
            for k in VERSION_ANGABEN:
                if k in alt_a:
                    neu[k] = alt_a[k]
                else:
                    neu.pop(k, None)
            pdf_kopie = None
            if rec.get("pdf"):
                pdf_kopie = self.version_pdf_pfad(doc_id, vid)
                if rec.get("pdf_sha256") and sha256_file(pdf_kopie) != rec["pdf_sha256"]:
                    raise ArchiveError(SP.t('pk.132'))
                sa = self._seitenangaben_pruefen(rec.get("seiten_angaben"))
                for k in VERSION_SEITENANGABEN:
                    if k in sa:
                        neu[k] = copy.deepcopy(sa[k])
                    else:
                        neu.pop(k, None)
            alt_pdf = neu.get("pdf")
            year = self._year_dir(neu.get("datum", ""), alt_pdf)
            neu["pdf"] = f"dokumente/{year}/{self._basename(neu.get('datum', ''), neu.get('korrespondent', ''), neu.get('typ', ''), doc_id, year, alt_pdf)}.pdf"
            self._wiederherstellen_aus(neu, pdf_kopie)
            return self.get(doc_id)

    def _pdf_vor_ersetzen(self, meta, work):
        """0.14.1 (F3): Kopie der heutigen Archiv-PDF in den Arbeitsordner, bevor ein Auftrag sie ersetzt (Texterkennung,
        PDF/A). Daraus hält `_version_festhalten` danach den früheren Stand fest. Fehlt die PDF: None."""
        quelle = self.path(meta["pdf"])
        if not quelle.is_file():
            return None
        ziel = Path(work) / ("vorher-" + secrets.token_hex(3) + ".pdf")
        shutil.copy2(quelle, ziel)
        return ziel

    def versionen_entfernen(self, doc_id):
        """Löscht alle Versionen eines Dokuments (beim endgültigen Löschen). Fehler hier brechen nichts ab."""
        try:
            shutil.rmtree(self._versionen_pfad(doc_id), ignore_errors=True)
        except ArchiveError:
            pass

    def _entfernen_ohne_spur(self, doc_id):
        """Entfernt ein durch die rückgängig gemachte Aktion neu angelegtes Dokument (PDF, Kopien der
        Originale, JSON). Es war nur ein Ableitungsprodukt; seine Originale liegen weiter im Archiv."""
        row = self._row(doc_id)
        meta = self.get(doc_id)
        for rel in [meta["pdf"]] + [o.get("datei") for o in meta["originale"] if isinstance(o, dict)]:
            if rel:
                try:
                    self.path(rel).unlink()
                except FileNotFoundError:
                    pass
        try:
            self.path(row["json_rel"]).unlink()
        except FileNotFoundError:
            pass
        self.versionen_entfernen(doc_id)
        con = self._db()
        try:
            self._drop_from_index(con, doc_id)
            con.commit()
        finally:
            con.close()

    def _wiederherstellen_aus(self, alt, pdf_sicherung=None):
        """Schreibt einen früheren Stand eines Dokuments zurück (Metadaten, Dateiname, ggf. PDF)."""
        doc_id = alt["id"]
        row = self._row(doc_id)
        cur = self.get(doc_id)
        neu = copy.deepcopy(alt)
        neu["geaendert_am"] = now_iso()
        ziel_pdf = self.path(alt["pdf"])
        jetzt_pdf = self.path(cur["pdf"])
        ziel_pdf.parent.mkdir(parents=True, exist_ok=True)
        if pdf_sicherung and Path(pdf_sicherung).exists():
            if str(jetzt_pdf) != str(ziel_pdf) and jetzt_pdf.exists() and nur_schreibweise_anders(jetzt_pdf, ziel_pdf):
                umbenennen_sicher(jetzt_pdf, ziel_pdf)
            copy_atomic(pdf_sicherung, ziel_pdf)
            if str(jetzt_pdf) != str(ziel_pdf):
                loeschen_wenn_andere_datei(jetzt_pdf, ziel_pdf)
        elif str(jetzt_pdf) != str(ziel_pdf) and jetzt_pdf.exists():
            umbenennen_sicher(jetzt_pdf, ziel_pdf)
        # 1.8.0: Prüfsumme gehört zur PDF-Datei, nicht zum Stand der Angaben – PDF zurückgeholt: neu berechnen, sonst die der
        # aktuellen PDF behalten (auch wenn der alte Stand ohne oder mit anderer Prüfsumme gespeichert war)
        neu.pop("pdf_sha256", None)
        neu.pop("pdf_sha256_stand", None)
        if pdf_sicherung and Path(pdf_sicherung).exists():
            pdf_pruefsumme_setzen(neu, ziel_pdf, "geaendert")
        elif cur.get("pdf_sha256"):
            neu["pdf_sha256"], neu["pdf_sha256_stand"] = cur["pdf_sha256"], cur.get("pdf_sha256_stand", "nachtrag")
        json_rel = alt["pdf"][:-4] + ".json" if alt["pdf"].endswith(".pdf") else row["json_rel"]
        alt_json, neu_json = self.path(row["json_rel"]), self.path(json_rel)
        if nur_schreibweise_anders(alt_json, neu_json) and alt_json.exists():
            umbenennen_sicher(alt_json, neu_json)
        self._write_meta_and_index(neu, json_rel)
        if json_rel != row["json_rel"]:
            loeschen_wenn_andere_datei(alt_json, neu_json)

    # ── Seiten umsortieren ──────────────────────────────────────────────────
    def seitenzahl(self, doc_id):
        return pdf_seitenzahl(self.pdf_path(doc_id))

    def seiten_umsortieren(self, doc_id, reihenfolge):
        """Nur Reihenfolge ändern (alle Seiten bleiben). reihenfolge: bisherige Seitennummern (0-basiert)."""
        try:
            reihenfolge = [int(x) for x in reihenfolge]
        except (TypeError, ValueError):
            raise ArchiveError(SP.t('pk.133'))
        n = self.seitenzahl(doc_id)
        if sorted(reihenfolge) != list(range(n)):
            raise ArchiveError(SP.t('pk.134', n=n))
        return self.seiten_bearbeiten(doc_id, [{"nr": i} for i in reihenfolge])["meta"]

    def _natur(self, meta, n_aktuell):
        """(seitenfolge, drehung, seiten_natur) eines Dokuments – bezogen auf die aus den Originalen
        erzeugte („natürliche“) PDF. Ohne Vermerk: aktuelle PDF = natürliche PDF."""
        sf = meta.get("seitenfolge")
        nat = meta.get("seiten_natur")
        if not (isinstance(nat, int) and nat > 0):
            nat = n_aktuell if not isinstance(sf, list) else max([n_aktuell] + [x + 1 for x in sf if isinstance(x, int)])
        if not (isinstance(sf, list) and len(sf) == n_aktuell and len(set(sf)) == len(sf)
                and all(isinstance(x, int) and 0 <= x < nat for x in sf)):
            sf, nat = list(range(n_aktuell)), max(nat, n_aktuell)
        rot = meta.get("seitendrehung")
        rot = {int(k): int(v) % 360 for k, v in rot.items()} if isinstance(rot, dict) else {}
        return sf, rot, nat

    @staticmethod
    def _natur_setzen(meta, sf, rot, nat):
        rot = {k: v % 360 for k, v in rot.items() if k in sf and v % 360}
        if sf == list(range(nat)) and not rot:
            for k in ("seitenfolge", "seitendrehung", "seiten_natur"):
                meta.pop(k, None)
            return
        meta["seitenfolge"] = list(sf)
        meta["seiten_natur"] = nat
        if rot:
            meta["seitendrehung"] = {str(k): v for k, v in sorted(rot.items())}
        else:
            meta.pop("seitendrehung", None)

    def seiten_bearbeiten(self, doc_id, seiten, teilen=()):
        """Seiten umsortieren, drehen, löschen und das Dokument teilen.
        seiten: neue Seitenliste [{"nr": bisherige Seitennummer (0-basiert), "drehung": 0/90/180/270}, …] –
                nicht genannte Seiten werden entfernt.
        teilen: Positionen (1 … len(seiten)-1), an denen ein neues Dokument beginnt.
        Die Originale bleiben unverändert; Seitenauswahl/Drehung werden vermerkt, damit eine spätere
        Texterkennung (Neuaufbau aus den Originalen) sie übernimmt. Rückgabe {"meta", "neu": [ids]}."""
        try:
            liste = [(int(x["nr"]), int(x.get("drehung") or 0)) for x in seiten]
            teilen = sorted({int(t) for t in (teilen or [])})
        except (TypeError, ValueError, KeyError, AttributeError):
            raise ArchiveError(SP.t('pk.135'))
        with self.lock:
            row = self._row(doc_id)
            meta = self.get(doc_id)
            src = self.pdf_path(doc_id)
            n = pdf_seitenzahl(src)
            nrs = [nr for nr, _ in liste]
            if not liste:
                raise ArchiveError(SP.t('pk.136'))
            if len(set(nrs)) != len(nrs) or not all(0 <= x < n for x in nrs):
                raise ArchiveError(SP.t('pk.137', n=n))
            if any(r % 90 for _, r in liste):
                raise ArchiveError(SP.t('kn.drehung_90'))
            if any(not 0 < t < len(liste) for t in teilen):
                raise ArchiveError(SP.t('pk.138'))
            if [x for x, _ in liste] == list(range(n)) and not any(r % 360 for _, r in liste) and not teilen:
                return {"meta": meta, "neu": []}
            sf_alt, rot_alt, nat = self._natur(meta, n)
            grenzen = [0] + teilen + [len(liste)]
            teile = [liste[a:b] for a, b in zip(grenzen, grenzen[1:])]
            entfernt = len(liste) < n
            work = self._workdir()
            neu_ids = []
            vorher_meta = copy.deepcopy(meta)
            vorher_pdf = Path(work) / "vorher.pdf"           # 0.14.1 (F4): Rückfallebene, falls danach etwas scheitert
            pdf_ersetzt = False
            try:
                shutil.copy2(src, vorher_pdf)
                pdfs = []
                for k, teil in enumerate(teile):
                    out = Path(work) / f"teil{k}.pdf"
                    pdf_seiten_auswahl(src, teil, out)
                    sf = [sf_alt[nr] for nr, _ in teil]
                    rot = {sf_alt[nr]: (rot_alt.get(sf_alt[nr], 0) + r) % 360 for nr, r in teil}
                    pdfs.append((out, sf, rot))
                # weitere Teile als neue Dokumente (Originale werden mitkopiert)
                if len(pdfs) > 1:
                    eintraege = [o for o in (meta.get("originale") or []) if isinstance(o, dict) and o.get("datei")]
                    origs = [(p, nm, o.get("quell_pfad") or "", {"aus_mail": bool(o.get("aus_mail"))})
                             for (nm, p), o in zip(self.original_paths(doc_id), eintraege)]
                    if any(not Path(p).exists() for p, *_ in origs):
                        raise ArchiveError(SP.t('pk.139'))
                    her = meta.get("herkunft")
                    if isinstance(her, dict) and her.get("mail_rolle") == "mail":
                        # 1.13.1: Die Anhänge gehören weiter nur zum ersten Teil; sonst stehen sie unter jedem Teil (wie beim Zusammenfügen)
                        her = {k: v for k, v in her.items() if k not in ("mail_rolle", "mail_id", "anhang_ids")}
                    for k, (out, sf, rot) in enumerate(pdfs[1:], 2):
                        res = PdfResult(out, pdf_text(out), len(sf), meta.get("ocr", "fehlt"), meta.get("ocr_sprache", ""))
                        seed = {"datum": meta.get("datum", ""), "datum_quelle": meta.get("datum_quelle", ""),
                                "titel": f"{meta.get('titel') or doc_id} (Teil {k})",
                                "korrespondent": meta.get("korrespondent", ""), "typ": meta.get("typ", ""),
                                "typ_auto": bool(meta.get("typ_auto")), "korr_auto": bool(meta.get("korr_auto")),
                                "tags": list(meta.get("tags") or []), "quelle": meta.get("quelle", "Datei"),
                                "herkunft": her, "pruefen": bool(meta.get("pruefen"))}
                        m_neu = self._commit_new(res, origs, seed)
                        m_neu = self.get(m_neu["id"])
                        self._natur_setzen(m_neu, sf, rot, nat)
                        m_neu["notiz"] = SP.t_in(self.ordnersprache, 'kn.abgetrennt', titel=meta.get('titel') or doc_id, id=doc_id)
                        self._write_meta_and_index(m_neu, self._row(m_neu["id"])["json_rel"])
                        neu_ids.append(m_neu["id"])
                out, sf, rot = pdfs[0]
                copy_atomic(out, src)
                pdf_ersetzt = True
                meta.pop("pdfa", None)                       # 0.9.0: Seiten neu geschrieben – nicht mehr PDF/A
                if entfernt or len(pdfs) > 1:
                    meta["text"] = pdf_text(src) if meta.get("text") else ""
                if len(pdfs) > 1:
                    meta["titel"] = f"{meta.get('titel') or doc_id} (Teil 1)"
                # 0.14.1 (F4): Angaben noch im try schreiben – scheitert das (z. B. Platte voll), kommt unten die alte PDF
                # zurück. Bis 0.14.0 passten PDF und Angaben (Seitenzahl, Seitenfolge) danach nicht mehr zusammen.
                self._natur_setzen(meta, sf, rot, nat)
                meta["seiten"] = len(sf)
                meta["geaendert_am"] = now_iso()
                pdf_pruefsumme_setzen(meta, src, "geaendert")
                self._write_meta_and_index(meta, row["json_rel"])
            except Exception:
                if pdf_ersetzt:
                    try:
                        copy_atomic(vorher_pdf, src)
                        self._write_meta_and_index(vorher_meta, row["json_rel"])
                    except Exception:                   # noqa: BLE001 – Rückfall bestmöglich, der Fehler oben zählt
                        log(f"{doc_id}: Zustand vor dem Bearbeiten der Seiten nicht vollständig wiederhergestellt", exc=True)
                for i in neu_ids:                       # halbfertiges Teilen zurücknehmen
                    try:
                        self._entfernen_ohne_spur(i)
                    except Exception:
                        pass
                raise
            finally:
                shutil.rmtree(work, ignore_errors=True)
            return {"meta": meta, "neu": neu_ids}

    def seite_bild(self, doc_id, nr, size=220):
        """JPEG einer Seite der Archiv-PDF (0-basiert)."""
        return self._pdf_thumb(doc_id, size, nr)

    # ── Tags, Korrespondenten, Typen verwalten ──────────────────────────────
    STAMM_ARTEN = {"tag": 40, "korrespondent": 80, "typ": 60}

    def stammdaten(self, art):
        """[{name, n (aktive Dokumente), papierkorb}] für tag | korrespondent | typ."""
        if art not in self.STAMM_ARTEN:
            raise ArchiveError("Unbekannte Art.")
        con = self._db()
        try:
            if art == "tag":
                rows = con.execute("SELECT t.tag AS name, SUM(d.geloescht=0) AS n, SUM(d.geloescht=1) AS k "
                                   "FROM doc_tags t JOIN docs d ON d.id=t.id GROUP BY t.tag COLLATE NOCASE "
                                   "ORDER BY n DESC, t.tag COLLATE NOCASE").fetchall()
            else:
                rows = con.execute(f"SELECT {art} AS name, SUM(geloescht=0) AS n, SUM(geloescht=1) AS k FROM docs "
                                   f"WHERE {art}<>'' GROUP BY {art} COLLATE NOCASE "
                                   f"ORDER BY n DESC, {art} COLLATE NOCASE").fetchall()
        finally:
            con.close()
        th = {t.casefold() for t in self.load_themen()} if art == "tag" else set()
        return [{"name": r["name"], "n": int(r["n"] or 0), "papierkorb": int(r["k"] or 0),
                 **({"thema": r["name"].casefold() in th} if art == "tag" else {})} for r in rows]

    def stammdaten_betroffen(self, art, alte):
        alte = [str(a) for a in alte if str(a).strip()]
        if art not in self.STAMM_ARTEN or not alte:
            return []
        con = self._db()
        try:
            ph = ",".join("?" * len(alte))
            if art == "tag":
                q = f"SELECT DISTINCT id FROM doc_tags WHERE tag COLLATE NOCASE IN ({ph})"
            else:
                q = f"SELECT id FROM docs WHERE {art} COLLATE NOCASE IN ({ph})"
            return [r["id"] for r in con.execute(q, alte).fetchall()]
        finally:
            con.close()

    def stammdaten_aendern(self, art, alte, neu):
        """Umbenennen (ein alter Name), Zusammenführen (mehrere) oder Löschen (neu = '') – in allen
        Dokumenten (auch im Papierkorb) und in den Regeln. Rückgabe: Zusammenfassung."""
        if art not in self.STAMM_ARTEN:
            raise ArchiveError("Unbekannte Art.")
        alte = list(dict.fromkeys(str(a).strip() for a in (alte or []) if str(a).strip()))
        if not alte:
            raise ArchiveError(SP.t('pk.140'))
        neu = self._clean_field(str(neu or "").replace(",", " ") if art == "tag" else neu, 10_000)
        if len(neu) > self.STAMM_ARTEN[art]:
            raise ArchiveError(SP.t('pk.141', w=self.STAMM_ARTEN[art]))
        weg = {a.casefold() for a in alte}
        if neu and len(alte) == 1 and alte[0] == neu:
            return {"dokumente": 0, "regeln_geaendert": 0, "regeln_entfernt": []}
        ids = self.stammdaten_betroffen(art, alte)
        n, fehler = 0, []
        with self.lock:
            for i in ids:
                try:
                    meta = self.get(i)
                    if art == "tag":
                        tags, seen, hit = [], set(), False
                        for t in meta["tags"]:
                            if t.casefold() in weg:
                                hit = True
                                t = neu
                            if t and t.casefold() not in seen:
                                seen.add(t.casefold())
                                tags.append(t)
                        if hit:
                            self.update_meta(i, {"tags": tags})
                            n += 1
                    elif str(meta.get(art) or "").casefold() in weg:
                        self.update_meta(i, {art: neu}, typ_marke="behalten")
                        n += 1
                except ArchiveError as e:
                    fehler.append(f"{i}: {e}")
            # Regeln mitziehen
            data = self.load_rules_data()
            geaendert, entfernt, regeln = 0, [], []
            for r in data["regeln"]:
                r2 = dict(r)
                if art == "tag":
                    tags, seen = [], set()
                    for t in r.get("tags") or []:
                        t = neu if t.casefold() in weg else t
                        if t and t.casefold() not in seen:
                            seen.add(t.casefold())
                            tags.append(t)
                    r2["tags"] = tags
                elif str(r.get(art) or "").casefold() in weg:
                    r2[art] = neu
                if r2 != r:
                    if not (r2.get("korrespondent") or r2.get("typ") or r2.get("tags")):
                        entfernt.append(r2.get("name") or "Regel")
                        continue
                    geaendert += 1
                regeln.append(r2)
            if geaendert or entfernt:
                self.save_rules({"regeln": regeln})
            if art == "korrespondent":                          # 0.2.43: Kennzeichen mitziehen
                try:
                    self._korr_konfig_umbenennen(alte, neu)
                except ArchiveError as e:
                    fehler.append(f"Kennzeichen: {e}")
            if art == "tag":                                    # Themenliste mitziehen
                th = self.load_themen()
                th2 = []
                for t in th:
                    if t.casefold() in weg:
                        t = neu
                    if t and t.casefold() not in {x.casefold() for x in th2}:
                        th2.append(t)
                if th2 != th:
                    self.save_themen(th2)
        return {"dokumente": n, "fehler": fehler, "regeln_geaendert": geaendert, "regeln_entfernt": entfernt}

    # ── Themen (feste, erweiterbare Tag-Liste) ──────────────────────────────
    THEMEN_MAX = 200

    def _konfig_laden(self, name):
        if name == "regeln":
            return self.load_rules_data()
        if name == "felder":
            return self.load_felder()
        if name == "ansichten":
            return self.load_ansichten()
        if name == "korrespondenten":
            return self.load_korr_konfig()
        return list(self.load_themen())

    def _konfig_speichern(self, name, data):
        if name == "regeln":
            self.save_rules(data)
        elif name == "felder":
            self.save_felder(data)
        elif name == "ansichten":
            self.save_ansichten(data)
        elif name == "korrespondenten":
            self.save_korr_konfig(data)
        else:
            self.save_themen(data)

    # ── Unlesbare Konfigurationsdateien (0.14.5, Review C2, F2) ─────────────
    # Bis 0.14.4 galt bei einer unlesbaren themen/felder/ansichten/korrespondenten.json still der Standard (bzw. eine leere
    # Liste), und das nächste Speichern schrieb die verkürzte Liste über die Datei. Jetzt: melden, und vor dem ersten
    # Überschreiben eine Kopie <name>.json.unlesbar-<Zeit> anlegen. regeln.json war schon richtig gelöst (Fehler statt leer).
    def _konfig_melden(self, name, grund, kopie=""):
        with self._st_lock:
            for m in self.konfig_meldungen:
                if m["datei"] == name:
                    if kopie:
                        m["kopie"] = kopie
                    break
            else:
                self.konfig_meldungen.append({"datei": name, "grund": str(grund)[:200], "kopie": kopie})
        text = SP.t('kn.konfig.nicht_lesbar', name=name, grund=grund,
                    folge=SP.t('kn.konfig.gesichert', kopie=kopie) if kopie else SP.t('kn.konfig.standard'))
        if text not in self.warnings:
            self.warnings.append(text)
        log(text)

    def _konfig_lesbar(self, pfad):
        """True, wenn die Datei fehlt oder als JSON mit der erwarteten Liste lesbar ist."""
        try:
            with open(pfad, "r", encoding="utf-8") as f:
                d = json.load(f)
        except FileNotFoundError:
            return True
        except (OSError, ValueError):
            return False
        return isinstance(d, dict) and isinstance(d.get(KONFIG_LISTEN.get(pfad.name, "")), list)

    def _konfig_vor_ueberschreiben(self, name):
        """Sichert eine vorhandene, aber unlesbare Konfigurationsdatei, bevor sie überschrieben wird. Gelingt die
        Sicherung nicht, wird nicht gespeichert (lieber eine Fehlermeldung als verlorene Angaben)."""
        pfad = self.root / "konfig" / name
        if self._konfig_lesbar(pfad):
            return None
        ziel = pfad.with_name(f"{name}.unlesbar-{time.strftime('%Y%m%d-%H%M%S')}")
        n = 2
        while ziel.exists():
            ziel = pfad.with_name(f"{name}.unlesbar-{time.strftime('%Y%m%d-%H%M%S')}-{n}")
            n += 1
        try:
            shutil.copy2(pfad, ziel)
        except OSError as e:
            raise ArchiveError(SP.t('pk.142', name=name, e=e)) from e
        self._konfig_melden(name, SP.t('kn.md.nicht_lesbar'), ziel.name)
        return ziel

    def load_themen(self):
        try:
            with open(self.root / "konfig" / "themen.json", "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict) or not isinstance(data.get("themen"), list):
                raise TypeError("Liste „themen“ fehlt")
            return self._themen_bereinigen(data.get("themen"), streng=False)
        except FileNotFoundError:
            return []
        except Exception as e:
            self._konfig_melden("themen.json", e)
            return []

    def _themen_bereinigen(self, liste, streng=True):
        out, seen = [], set()
        for t in liste or []:
            t = self._clean_field(str(t or "").replace(",", " "), 10_000)
            if not t:
                continue
            if len(t) > MAX_TAG_LEN:
                if streng:
                    raise ArchiveError(SP.t('pk.143', max_tag_len=MAX_TAG_LEN, w=t[:60]))
                t = t[:MAX_TAG_LEN].strip()
            if t.casefold() not in seen:
                seen.add(t.casefold())
                out.append(t)
        if len(out) > self.THEMEN_MAX:
            raise ArchiveError(SP.t('pk.144', themen_max=self.THEMEN_MAX))
        return out

    def save_themen(self, liste):
        clean = self._themen_bereinigen(liste)
        self._konfig_vor_ueberschreiben("themen.json")
        write_json_atomic(self.root / "konfig" / "themen.json",
                          {"format": 1, "hinweis": SP.t_in(self.ordnersprache, "ordner.hinweis.themen"), "themen": clean})
        return clean

    def alle_ids(self):
        con = self._db()
        try:
            return [r["id"] for r in con.execute("SELECT id FROM docs").fetchall()]
        finally:
            con.close()

    def themen_info(self):
        """Themen mit Anzahl aktiver Dokumente."""
        th = self.load_themen()
        n = {e["name"].casefold(): e["n"] for e in self.stammdaten("tag")}
        return [{"name": t, "n": n.get(t.casefold(), 0)} for t in th]

    @staticmethod
    def themen_zuordnung_lesen(data):
        """Liest eine Zuordnung „Thema;alter Tag (n), alter Tag (n), …“ (CSV, ; oder Tab, UTF-8 oder
        Windows-1252, z. B. aus Excel). Zeilen ohne Thema, Kopfzeile und „(entfällt)“ werden übergangen.
        Rückgabe: {Thema: [alte Tags]} in Dateireihenfolge."""
        if isinstance(data, bytes):
            for enc in ("utf-8-sig", "cp1252"):
                try:
                    text = data.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
        else:
            text = str(data or "")
        out = {}
        for line in text.splitlines():
            if not line.strip():
                continue
            sep = ";" if ";" in line else ("\t" if "\t" in line else None)
            if not sep:
                continue
            thema, rest = line.split(sep, 1)
            thema = thema.strip().strip('"').strip()
            if not thema or thema.startswith("(") or thema.lower().startswith("thema"):
                continue
            rest = rest.strip().strip('"')
            alte = []
            for t in rest.split(","):
                t = re.sub(r"\s*\(\d+\)\s*$", "", t).strip().strip('"').strip()
                if t:
                    alte.append(t)
            out.setdefault(thema, [])
            out[thema] += [t for t in alte if t not in out[thema]]
        if not out:
            raise ArchiveError(SP.t('pk.145'))
        return out

    def _themen_plan(self, zuordnung, rest="loeschen"):
        if rest not in ("loeschen", "behalten"):
            raise ArchiveError(SP.t('pk.146'))
        themen = self._themen_bereinigen(list(self.load_themen()) + list(zuordnung))
        th_fold = {t.casefold(): t for t in themen}
        ziel = {}
        for thema, alte in zuordnung.items():
            tn = th_fold[self._clean_field(thema.replace(",", " "), 10_000).casefold()]
            for a in alte:
                ziel.setdefault(a.casefold(), [])
                if tn not in ziel[a.casefold()]:
                    ziel[a.casefold()].append(tn)

        def neu_tags(tags):
            out, seen = [], set()
            for t in tags:
                k = t.casefold()
                if k in th_fold:
                    kandidaten = [th_fold[k]] + ziel.get(k, [])
                elif k in ziel:
                    kandidaten = ziel[k]
                else:
                    kandidaten = [t] if rest == "behalten" else []
                for x in kandidaten:
                    if x.casefold() not in seen:
                        seen.add(x.casefold())
                        out.append(x)
            return out[:MAX_TAGS]
        con = self._db()
        try:
            rows = con.execute("SELECT id, tags, geloescht FROM docs").fetchall()
        finally:
            con.close()
        aenderungen, ohne_thema, entfallen = {}, 0, set()
        for r in rows:
            alt = json.loads(r["tags"] or "[]")
            neu = neu_tags(alt)
            if neu != alt:
                aenderungen[r["id"]] = neu
            entfallen |= {t for t in alt if t.casefold() not in {x.casefold() for x in neu}
                          and t.casefold() not in ziel and t.casefold() not in th_fold}
            if alt and not any(x.casefold() in th_fold for x in neu) and not r["geloescht"]:
                ohne_thema += 1
        return {"themen": themen, "aenderungen": aenderungen, "neu_tags": neu_tags,
                "entfallen": sorted(entfallen, key=str.casefold), "ohne_thema": ohne_thema}

    def themen_umstellen_vorschau(self, zuordnung, rest="loeschen"):
        p = self._themen_plan(zuordnung, rest)
        alle = {e["name"] for e in self.stammdaten("tag")}
        vorher_n = len(alle)
        nachher = set()
        con = self._db()
        try:
            for r in con.execute("SELECT id, tags FROM docs").fetchall():
                tags = p["aenderungen"].get(r["id"], json.loads(r["tags"] or "[]"))
                nachher |= {t.casefold() for t in tags}
        finally:
            con.close()
        neue_themen = [t for t in p["themen"] if t.casefold() not in {x.casefold() for x in self.load_themen()}]
        return {"themen": p["themen"], "neue_themen": neue_themen, "dokumente": len(p["aenderungen"]),
                "tags_vorher": vorher_n, "tags_nachher": len(nachher), "entfallen": p["entfallen"],
                "ohne_thema": p["ohne_thema"]}

    def themen_umstellen(self, zuordnung, rest="loeschen"):
        """Stellt alle Dokumente (inkl. Papierkorb) und Regeln auf die Themen um und speichert die Themenliste."""
        with self.lock:
            p = self._themen_plan(zuordnung, rest)
            n, fehler = 0, []
            for i, tags in p["aenderungen"].items():
                try:
                    self.update_meta(i, {"tags": tags})
                    n += 1
                except ArchiveError as e:
                    fehler.append(f"{i}: {e}")
            data = self.load_rules_data()
            regeln, entfernt, geaendert = [], [], 0
            for r in data["regeln"]:
                r2 = dict(r)
                r2["tags"] = p["neu_tags"](r.get("tags") or [])
                if r2 != r:
                    if not (r2.get("korrespondent") or r2.get("typ") or r2.get("tags")):
                        entfernt.append(r2.get("name") or "Regel")
                        continue
                    geaendert += 1
                regeln.append(r2)
            if geaendert or entfernt:
                self.save_rules({"regeln": regeln})
            self.save_themen(p["themen"])
            return {"dokumente": n, "fehler": fehler, "themen": len(p["themen"]),
                    "regeln_geaendert": geaendert, "regeln_entfernt": entfernt}

    # ── Eigene Felder (Betrag, Fälligkeit, …) ───────────────────────────────
    def _felder_standard(self):
        return copy.deepcopy(STANDARD_FELDER)

    def load_felder(self):
        """Felddefinitionen [{id, name, art}]. Ohne Datei gelten Betrag und Fälligkeit als Standard."""
        try:
            with open(self.root / "konfig" / "felder.json", "r", encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            return self._felder_standard()
        except Exception as e:
            self._konfig_melden("felder.json", e)
            return self._felder_standard()
        liste = data.get("felder") if isinstance(data, dict) else None
        if not isinstance(liste, list):
            self._konfig_melden("felder.json", "Liste „felder“ fehlt")
            return self._felder_standard()
        try:
            return self._felder_bereinigen(liste, streng=False)
        except ArchiveError:
            return self._felder_standard()

    def _felder_bereinigen(self, liste, streng=True):
        out, namen, ids = [], set(), set()
        for d in liste or []:
            if not isinstance(d, dict):
                continue
            name = self._clean_field(d.get("name"), 10_000)
            art = d.get("art")
            if not name:
                if streng:
                    raise ArchiveError(SP.t('kn.feld_name'))
                continue
            if len(name) > FELD_NAME_MAX:
                if streng:
                    raise ArchiveError(SP.t('pk.147', feld_name_max=FELD_NAME_MAX, w=name[:40]))
                name = name[:FELD_NAME_MAX].strip()
            if art not in FELD_ARTEN:
                if streng:
                    raise ArchiveError(f"Unbekannte Feldart bei „{name}“.")
                continue
            if name.casefold() in namen:
                if streng:
                    raise ArchiveError(SP.t('pk.148', name=name))
                continue
            fid = d.get("id")
            if not (isinstance(fid, str) and _FELD_ID_RE.match(fid)) or fid in ids:
                fid = feld_id_aus_name(name, ids)
            namen.add(name.casefold())
            ids.add(fid)
            out.append({"id": fid, "name": name, "art": art})
        if len(out) > FELDER_MAX:
            if streng:
                raise ArchiveError(SP.t('pk.149', felder_max=FELDER_MAX))
            out = out[:FELDER_MAX]
        return out

    def save_felder(self, liste):
        clean = self._felder_bereinigen(liste, streng=True)
        self._konfig_vor_ueberschreiben("felder.json")
        write_json_atomic(self.root / "konfig" / "felder.json",
                          {"format": 1, "hinweis": SP.t_in(self.ordnersprache, "ordner.hinweis.felder"), "felder": clean})
        return clean

    def felder_info(self):
        """Felder mit Anzahl der Dokumente, die einen Wert haben (aktiv / im Papierkorb)."""
        con = self._db()
        try:
            n = {r["feld"]: (int(r["a"] or 0), int(r["k"] or 0)) for r in con.execute(
                "SELECT x.feld AS feld, SUM(d.geloescht=0) AS a, SUM(d.geloescht=1) AS k FROM doc_felder x "
                "JOIN docs d ON d.id=x.id GROUP BY x.feld")}
        finally:
            con.close()
        return [{**d, "n": n.get(d["id"], (0, 0))[0], "papierkorb": n.get(d["id"], (0, 0))[1],
                 "art_name": FELD_ARTEN[d["art"]]} for d in self.load_felder()]

    def feld_betroffen(self, fid):
        """IDs aller Dokumente (auch im Papierkorb), die für dieses Feld einen Wert haben."""
        con = self._db()
        try:
            return [r["id"] for r in con.execute("SELECT id FROM doc_felder WHERE feld=?", (str(fid),)).fetchall()]
        finally:
            con.close()

    def feld_anlegen(self, name, art):
        name = self._clean_field(name, 10_000)
        if not name:
            raise ArchiveError(SP.t('pk.150'))
        if art not in FELD_ARTEN:
            raise ArchiveError("Unbekannte Feldart.")
        with self.lock:
            defs = self.load_felder()
            if len(defs) >= FELDER_MAX:
                raise ArchiveError(SP.t('pk.151', felder_max=FELDER_MAX))
            neu = {"id": feld_id_aus_name(name, {d["id"] for d in defs}), "name": name, "art": art}
            self.save_felder(defs + [neu])
            return neu

    def feld_umbenennen(self, fid, name):
        name = self._clean_field(name, 10_000)
        with self.lock:
            defs = self.load_felder()
            if not any(d["id"] == fid for d in defs):
                raise ArchiveError(SP.t('pk.152'))
            for d in defs:
                if d["id"] == fid:
                    d["name"] = name
            self.save_felder(defs)

    def feld_reihenfolge(self, ids):
        with self.lock:
            defs = self.load_felder()
            nach_id = {d["id"]: d for d in defs}
            if sorted(ids or []) != sorted(nach_id):
                raise ArchiveError(SP.t('pk.153'))
            self.save_felder([nach_id[i] for i in ids])

    def feld_loeschen(self, fid):
        """Entfernt das Feld und seine Werte aus allen Dokumenten (auch im Papierkorb)."""
        with self.lock:
            defs = self.load_felder()
            if not any(d["id"] == fid for d in defs):
                raise ArchiveError(SP.t('pk.154'))
            n, fehler = 0, []
            for i in self.feld_betroffen(fid):
                try:
                    row, meta = self._row(i), self.get(i)
                    if fid in (meta.get("felder") or {}):
                        meta["felder"].pop(fid, None)
                        meta["geaendert_am"] = now_iso()
                        self._write_meta_and_index(meta, row["json_rel"])
                        n += 1
                except ArchiveError as e:
                    fehler.append(f"{i}: {e}")
            self.save_felder([d for d in defs if d["id"] != fid])
            return {"dokumente": n, "fehler": fehler}

    def feld_wert_pruefen(self, d, roh):
        """Prüft/normalisiert einen eingegebenen Wert für die Felddefinition d. None = leer (Wert entfernen)."""
        if roh is None or (isinstance(roh, str) and not roh.strip()):
            return None
        art = d["art"]
        try:
            if art == "betrag":
                return float(decimal.Decimal(repr(parse_zahl(roh))).quantize(decimal.Decimal("0.01"),
                                                                              rounding=decimal.ROUND_HALF_UP))
            if art == "zahl":
                x = round(parse_zahl(roh), 6)
                return int(x) if x == int(x) else x
            if art == "datum":
                return parse_datum(roh)
            if art == "ja_nein":
                if isinstance(roh, bool):
                    return roh
                s = str(roh).strip().lower()
                if s in ("ja", "j", "true", "1", "yes", "wahr"):
                    return True
                if s in ("nein", "n", "false", "0", "no", "falsch"):
                    return False
                raise ValueError(SP.t('pk.155'))
            t = self._clean_field(roh, FELD_TEXT_MAX)
            return t or None
        except (ValueError, ArithmeticError, decimal.DecimalException) as e:
            raise ArchiveError(f"Feld „{d['name']}“: {e}")

    # ── Fälligkeit, Erinnerungen, Vorschläge aus dem Text (0.2.30) ──────────
    ERINNERUNG_STANDARD_TAGE = 7

    def faelligkeitsfeld(self, defs=None):
        """Kennung des Datumsfelds, das als Fälligkeit gilt: das Feld „faelligkeit“ (Standard) oder ein anderes
        Datumsfeld, dessen Name „fällig …“ enthält. None, wenn es keins gibt (dann entfallen die Erinnerungen)."""
        defs = self.load_felder() if defs is None else defs
        for d in defs:
            if d["id"] == "faelligkeit" and d["art"] == "datum":
                return d["id"]
        for d in defs:
            if d["art"] == "datum" and "faellig" in _lc(d["name"]):
                return d["id"]
        return None

    def betragsfeld(self, defs=None):
        """Kennung des Betragsfelds: „betrag“ (Standard) oder das erste Feld der Art Betrag; sonst None."""
        defs = self.load_felder() if defs is None else defs
        for d in defs:
            if d["id"] == "betrag" and d["art"] == "betrag":
                return d["id"]
        return next((d["id"] for d in defs if d["art"] == "betrag"), None)

    def faellig_zaehlen(self, tage=None):
        """Anzahl der Dokumente mit offener Fälligkeit: überfällig (vor heute) und bald (heute bis heute+tage).
        Papierkorb und als erledigt markierte Dokumente zählen nicht."""
        tage = self.ERINNERUNG_STANDARD_TAGE if tage is None else max(0, int(tage))
        ff = self.faelligkeitsfeld()
        heute = self._heute()
        leer = {"feld": ff, "tage": tage, "ueberfaellig": 0, "bald": 0, "heute": heute.isoformat()}
        if not ff:
            return leer
        bis = (heute + datetime.timedelta(days=tage)).isoformat()
        con = self._db()
        try:
            r = con.execute(
                "SELECT COALESCE(SUM(x.text < ?), 0), COALESCE(SUM(x.text >= ? AND x.text <= ?), 0) FROM docs d "
                "JOIN doc_felder x ON x.id=d.id AND x.feld=? WHERE d.geloescht=0 AND d.faellig_erledigt=0 "
                "AND x.text IS NOT NULL", (heute.isoformat(), heute.isoformat(), bis, ff)).fetchone()
        finally:
            con.close()
        leer.update(ueberfaellig=int(r[0]), bald=int(r[1]))
        return leer

    def feld_vorschlaege(self, doc_id):
        """Vorschläge für Betrag und Fälligkeit aus dem erkannten Text (nichts wird gespeichert).
        {"betrag": [{wert, anzeige, grund}…], "faelligkeit": […], "betrag_feld": Kennung|None, "faelligkeit_feld": …,
         "hat_text": bool}"""
        meta = self.get(doc_id)
        text = meta.get("text") or ""
        defs = self.load_felder()
        bf, ff = self.betragsfeld(defs), self.faelligkeitsfeld(defs)
        betrag = betrag_vorschlaege(text) if bf else []
        faellig = faelligkeit_vorschlaege(text, meta.get("datum") or "", self._heute()) if ff else []
        # 0.13.5: Bei einer E-Rechnung sind die Rechnungsdaten genau (Anlass: lesbare PDF einer XML-Rechnung, die Texterkennung
        # schlug die Zeile „Zuschlag“ vor). 0.13.6: Dann gibt es für dieses Feld NUR den Vorschlag aus der E-Rechnung – die
        # Oberfläche blendet einen Vorschlag aus, der schon im Feld steht, und zeigte sonst nur den falschen Text-Vorschlag.
        v = None
        if bf or ff:
            try:
                v = ER.vorbelegung(self._erechnung_des_dokuments(meta))
            except Exception:
                log("E-Rechnung für Vorschläge lesen fehlgeschlagen", exc=True)
        if v and bf:
            wert = round(float(v["betrag"]), 2)
            betrag = [{"wert": wert, "anzeige": SP.betrag_anzeige(wert), "grund": SP.t('kn.erk.aus_erechnung'), "punkte": 1000}]
        if v and ff and v.get("faellig"):
            d = v["faellig"]
            faellig = [{"wert": d, "anzeige": f"{d[8:10]}.{d[5:7]}.{d[:4]}", "grund": SP.t('kn.erk.aus_erechnung'), "hergeleitet": False,
                        "punkte": 1000}]
        return {"betrag": betrag, "faelligkeit": faellig,
                "betrag_feld": bf, "faelligkeit_feld": ff, "hat_text": len(text.strip()) >= 40}

    def _erechnung_des_dokuments(self, meta):
        """0.13.5: Rechnungsdaten (ER.xml_lesen) aus dem Original eines Dokuments – reine XML-Rechnung oder PDF mit XML-Anhang.
        None, wenn keines der Originale eine lesbare E-Rechnung ist. Liest nur, ändert nichts."""
        for o in meta.get("originale") or []:
            if not isinstance(o, dict) or not o.get("datei"):
                continue
            p = self.path(o["datei"])
            try:
                ext = p.suffix.lower()
                if ext in XML_EXT:
                    if p.stat().st_size > ER.XML_DATEI_MAX_BYTES:
                        continue
                    er = ER.xml_lesen(p.read_bytes(), max_bytes=ER.XML_DATEI_MAX_BYTES)
                elif ext == ".pdf":
                    er = ER.lies_erechnung(p)
                else:
                    continue
            except OSError:
                continue
            if er:
                return er
        return None

    REGEL_TREFFER_ZEIT_S = 8.0
    REGEL_TREFFER_TEXT_MAX = 300_000

    def regel_trefferzahl(self, regel, zeit_s=None):
        """Auf wie viele (nicht gelöschte) Dokumente passt eine Regel (Suchbegriffe und/oder RegEx) – nach dem erkannten Text,
        wie beim Import. Nichts wird verändert. {"anzahl", "gesamt", "beispiele": [{"id","titel"}…≤5], "abgebrochen": bool}.
        Die Auswertung läuft im Hilfsprozess (siehe `regex_isoliert`); Zeitlimit `zeit_s` (Standard 8 s) gilt für die Zählung,
        der Hilfsprozess wird nach zeit_s + 5 s hart beendet."""
        zeit_s = self.REGEL_TREFFER_ZEIT_S if zeit_s is None else zeit_s
        terms, rx = _regel_pruefen(regel)
        quelle = herkunft_pruefen(regel.get("quelle"), SP.t('kn.regel'))      # 0.12.0: nur Dokumente dieser Herkunft zählen
        con = self._db()
        try:
            dok = [(did, titel, (text or "")[:self.REGEL_TREFFER_TEXT_MAX]) for did, titel, text, q in con.execute(
                "SELECT d.id, d.titel, f.text, d.quelle FROM docs d JOIN fts f ON f.id = d.id WHERE d.geloescht = 0 "
                "ORDER BY d.datum DESC") if not quelle or q == quelle]
        finally:
            con.close()
        return regex_isoliert({"op": "count", "regel": {"suchbegriffe": terms, "regex": rx}, "dokumente": dok,
                               "zeit_s": zeit_s}, max(zeit_s, 0) + 5)

    # ── Gespeicherte Ansichten ──────────────────────────────────────────────
    ANSICHTEN_MAX = 50
    _ANSICHT_F = ("korr", "typ", "tag", "jahr", "ocr", "pruefen", "faellig", "neu", "ordner")

    def load_ansichten(self):
        try:
            with open(self.root / "konfig" / "ansichten.json", "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict) or not isinstance(data.get("ansichten"), list):
                raise TypeError("Liste „ansichten“ fehlt")
            return self._ansichten_bereinigen(data.get("ansichten"), streng=False)
        except FileNotFoundError:
            return []
        except Exception as e:
            self._konfig_melden("ansichten.json", e)
            return []

    def _ansicht_sortierung_ok(self, s):
        return s in self._SORTS or s == "relevanz" or bool(re.fullmatch(r"feld:[a-z0-9_]{1,30}", s or ""))

    def _felder_filter_bereinigen(self, conds, streng):
        out = []
        for c in conds or []:
            if not isinstance(c, dict):
                if streng:
                    raise ArchiveError(SP.t('pk.156'))
                continue
            fid, modus = str(c.get("feld") or ""), str(c.get("modus") or "bereich")
            if not _FELD_ID_RE.match(fid) or modus not in ("gesetzt", "leer", "bereich", "ja", "nein", "enthaelt"):
                if streng:
                    raise ArchiveError(SP.t('pk.157'))
                continue
            e = {"feld": fid, "modus": modus}
            if modus in ("bereich", "enthaelt"):
                for k in ("von", "bis"):
                    v = c.get(k)
                    if v not in (None, ""):
                        e[k] = str(v)[:40]
            out.append(e)
        if len(out) > 20:
            raise ArchiveError("Zu viele Feldfilter.")
        return out

    def _ansichten_bereinigen(self, liste, streng=True):
        out, namen, ids = [], set(), set()
        for a in liste or []:
            if not isinstance(a, dict):
                if streng:
                    raise ArchiveError(SP.t('pk.158'))
                continue
            name = self._clean_field(a.get("name"), 10_000)
            if not name:
                if streng:
                    raise ArchiveError(SP.t('kn.ansicht_name'))
                continue
            if len(name) > 40:
                if streng:
                    raise ArchiveError(SP.t('pk.159', w=name[:30]))
                name = name[:40].strip()
            if name.casefold() in namen:
                if streng:
                    raise ArchiveError(SP.t('pk.160', name=name))
                continue
            aid = a.get("id")
            if not (isinstance(aid, str) and re.fullmatch(r"[a-f0-9]{8}", aid)) or aid in ids:
                aid = secrets.token_hex(4)
            f = a.get("f") if isinstance(a.get("f"), dict) else {}
            sort = str(a.get("sort") or "datum")
            out.append({"id": aid, "name": name, "q": str(a.get("q") or "")[:200],
                        "f": {k: str(f.get(k) or "")[:1000 if k == "ordner" else 100] for k in self._ANSICHT_F if f.get(k)},
                        "felder": self._felder_filter_bereinigen(a.get("felder"), streng),
                        "sort": sort if self._ansicht_sortierung_ok(sort) else "datum",
                        "desc": a.get("desc") is not False,
                        **({"b": str(a.get("b")).lower()} if str(a.get("b") or "").lower() in self.FTS_BEREICHE
                           and str(a.get("b")).lower() != "alles" else {})})
            namen.add(name.casefold())
            ids.add(aid)
        if len(out) > self.ANSICHTEN_MAX:
            if streng:
                raise ArchiveError(SP.t('pk.161', ansichten_max=self.ANSICHTEN_MAX))
            out = out[:self.ANSICHTEN_MAX]
        return out

    def save_ansichten(self, liste):
        clean = self._ansichten_bereinigen(liste, streng=True)
        self._konfig_vor_ueberschreiben("ansichten.json")
        write_json_atomic(self.root / "konfig" / "ansichten.json",
                          {"format": 1, "hinweis": SP.t_in(self.ordnersprache, "ordner.hinweis.ansichten"),
                           "ansichten": clean})
        return clean

    # ── Quellpfad / Quellabgleich ───────────────────────────────────────────
    def quell_pfad_nachtragen(self, doc_id, sha, pfad):
        """Trägt bei einem bereits archivierten Dokument den Quellpfad nach (nur wenn für dieses
        Original noch keiner gespeichert ist). True, wenn etwas geändert wurde."""
        pfad = quell_pfad_norm(pfad)
        if not pfad:
            return False
        try:
            with self.lock:
                row = self._row(doc_id)
                meta = self.get(doc_id)
                geaendert = False
                for o in meta.get("originale") or []:
                    if isinstance(o, dict) and o.get("sha256") == sha and not o.get("quell_pfad"):
                        o["quell_pfad"] = pfad
                        geaendert = True
                        break
                if geaendert:
                    self._write_meta_and_index(meta, row["json_rel"])
                return geaendert
        except Exception:
            log(f"Quellpfad für {doc_id} nicht nachgetragen", exc=True)
            return False

    def _mail_gruppe_nachtragen(self, doc_id, her):
        """1.2.0: Ordnet ein früher (vor der E-Mail-Gruppe) importiertes Anhang-Dokument der Mail zu, wenn dieselbe .eml
        erneut importiert wird. Vorhandene Herkunftsangaben bleiben; nur die Gruppenangaben kommen dazu."""
        try:
            with self.lock:
                row = self._row(doc_id)
                meta = self.get(doc_id)
                alt = meta.get("herkunft") if isinstance(meta.get("herkunft"), dict) else {}
                if alt.get("mail_gruppe"):
                    self._mail_anhang_vermerken(alt.get("mail_id") or her.get("mail_id"), doc_id)
                    return False
                neu = dict(alt)
                for k in ("art", "von", "betreff", "datum", "mail_datei"):
                    neu.setdefault(k, her.get(k, ""))
                for k in ("mail_gruppe", "mail_rolle", "mail_id"):
                    if her.get(k):
                        neu[k] = her[k]
                meta["herkunft"] = neu
                self._write_meta_and_index(meta, row["json_rel"])
            self._mail_anhang_vermerken(her.get("mail_id"), doc_id)
            return True
        except Exception:
            log(f"Mail-Gruppe für {doc_id} nicht nachgetragen", exc=True)
            return False

    def _mail_anhang_vermerken(self, mail_id, anhang_id):
        """1.2.0: Das Mail-Dokument merkt sich die IDs seiner Anhang-Dokumente (herkunft.anhang_ids)."""
        if not mail_id or not anhang_id or mail_id == anhang_id:
            return
        try:
            with self.lock:
                row = self._row(mail_id)
                meta = self.get(mail_id)
                her = dict(meta.get("herkunft") or {}) if isinstance(meta.get("herkunft"), dict) else {}
                ids = [i for i in her.get("anhang_ids") or [] if isinstance(i, str)]
                if anhang_id in ids:
                    return
                her["anhang_ids"] = ids + [anhang_id]
                meta["herkunft"] = her
                self._write_meta_and_index(meta, row["json_rel"])
        except Exception:
            log(f"Anhang {anhang_id} nicht bei Mail {mail_id} vermerkt", exc=True)

    def mail_beziehung(self, doc_id):
        """1.2.0: {"anhaenge": [{id, titel, geloescht}], "mail": {id, titel, geloescht} | None} – leer bei Dokumenten ohne Mail-Gruppe."""
        out: dict[str, Any] = {"anhaenge": [], "mail": None, "zusammenfuegbar": []}
        her = (self.get(doc_id).get("herkunft") or {})
        if not isinstance(her, dict):
            return out

        def kurz(i):
            try:
                m = self.get(i)
                return {"id": i, "titel": m.get("titel") or i, "geloescht": bool(m.get("geloescht"))}
            except Exception:
                return None
        if her.get("mail_rolle") == "mail":
            out["anhaenge"] = [k for k in (kurz(i) for i in her.get("anhang_ids") or [] if isinstance(i, str)) if k]
        elif her.get("mail_rolle") == "anhang" and isinstance(her.get("mail_id"), str):
            out["mail"] = kurz(her["mail_id"])
        # 1.2.0: Mail und ihre aktiven Anhänge lassen sich zu einem Dokument zusammenfügen (nur wenn alle aktiv sind)
        mail = (kurz(doc_id) if her.get("mail_rolle") == "mail" else out["mail"])
        if mail and not mail["geloescht"]:
            mail_her = self.get(mail["id"]).get("herkunft") or {}
            akt = [k["id"] for k in (kurz(i) for i in mail_her.get("anhang_ids") or [] if isinstance(i, str)) if k and not k["geloescht"]]
            if akt:
                out["zusammenfuegbar"] = [mail["id"]] + akt
        return out

    def quellabgleich(self, ordner, alle=True, progress=None, cancel=None):
        """Zeigt, welche Archivdokumente in der Quelle nicht mehr vorkommen. Ändert NICHTS.
        ordner: ein Ordner, mehrere (Text mit einer Zeile je Ordner) oder eine Liste – jeweils samt
        Unterordnern. Ein Dokument gilt nur dann als fehlend, wenn es in KEINEM der Ordner vorkommt.
        progress(done, total, text).
        Je Original wird geprüft: Ist eine Datei mit gleichem Inhalt (SHA-256) in einem der Ordner?
        (Umbenennen und Verschieben sind unkritisch.) Ist ein Quellpfad gespeichert und liegt er in
        einem der Ordner, wird zusätzlich dieser Pfad geprüft.
        alle=True: auch Dokumente ohne oder mit abweichendem Quellpfad prüfen (Abgleich nur nach Inhalt);
        alle=False: nur Dokumente, deren gespeicherter Quellpfad in einem der Ordner liegt.
        Gruppen: fehlt (kein Original mehr in der Quelle), teilweise (nur ein Teil der Originale
        fehlt), geaendert (gleicher Dateiname noch da, Inhalt aber anders – evtl. nachbearbeitet)."""
        liste = quell_ordner_liste(ordner)
        if not liste:
            raise ArchiveError(SP.t('pk.162'))
        arch_root = self.root.resolve()
        wurzeln = []
        for o in liste:
            w = Path(o)
            if not w.is_dir():
                raise ArchiveError(SP.t('pk.163', w=str(w)))
            if pfad_unter(arch_root, w.resolve()):
                raise ArchiveError(SP.t('pk.164', w=str(w)))
            wurzeln.append(quell_pfad_norm(w))
        arch_norm = os.path.normcase(os.path.abspath(str(arch_root)))

        # 1. Dokumente und Originale lesen
        con = self._db()
        try:
            rows = con.execute("SELECT id,titel,datum FROM docs WHERE geloescht=0 ORDER BY datum, id").fetchall()
        finally:
            con.close()
        docs, groessen, alle_groessen = [], set(), False
        for k, r in enumerate(rows, 1):
            if cancel and cancel():
                raise Cancelled()
            if progress and (k % 25 == 0 or k == len(rows)):
                progress(k, len(rows), SP.t('kn.prog.ordner_lesen'))
            try:
                meta = self.get(r["id"])
            except Exception:
                log(f"Quellabgleich: {r['id']} nicht lesbar", exc=True)
                continue
            origs = [o for o in (meta.get("originale") or []) if isinstance(o, dict) and o.get("sha256")]
            if not origs:
                continue
            her = meta.get("herkunft")
            docs.append({"id": r["id"], "titel": r["titel"] or r["id"], "datum": r["datum"] or "",
                         "mail": isinstance(her, dict) and her.get("art") == "E-Mail", "origs": origs})
            for o in origs:
                if isinstance(o.get("groesse"), int):
                    groessen.add(o["groesse"])
                else:
                    alle_groessen = True

        # 2. Quellordner einlesen (Archivordner wird ausgespart); nur Dateien passender Größe werden gehasht
        namen, hashes, dateien, je_ordner = {}, set(), [], []
        for w in wurzeln:
            n_vorher = len(dateien)
            for dirpath, dirnames, filenames in os.walk(w, onerror=lambda e: None):
                dirnames[:] = [d for d in dirnames
                               if os.path.normcase(os.path.abspath(os.path.join(dirpath, d))) != arch_norm]
                for fn in filenames:
                    fp = os.path.join(dirpath, fn)
                    try:
                        sz = os.path.getsize(fp)
                    except OSError:
                        continue
                    dateien.append((fp, sz))
                    namen.setdefault(fn.lower(), []).append(fp)
            n = len(dateien) - n_vorher
            if n == 0:
                raise ArchiveError(SP.t('pk.165', w=w))
            je_ordner.append({"ordner": w, "dateien": n})
        todo = [fp for fp, sz in dateien if alle_groessen or sz in groessen]
        for k, fp in enumerate(todo, 1):
            if cancel and cancel():
                raise Cancelled()
            if progress and (k % 10 == 0 or k == len(todo)):
                progress(k, len(todo), "Quelle lesen")
            try:
                hashes.add(sha256_file(fp))
            except OSError:
                continue

        # 3. Abgleich
        ok = skip_ohne = skip_andere = nicht_pruefbar = 0
        gruppen = {"fehlt": [], "teilweise": [], "geaendert": []}
        for d in docs:
            stati, pfade = [], []
            for o in d["origs"]:
                qp = quell_pfad_norm(o.get("quell_pfad"))
                name = str(o.get("name") or "")
                innen = bool(qp) and any(pfad_unter(w, qp) for w in wurzeln)
                if d["mail"] or o.get("aus_mail") or qp.lower().endswith((".eml", ".msg")):
                    # Anhang einer E-Mail: Prüfsumme gehört zum Anhang, nicht zur .eml – nur über den Quellpfad
                    if not qp:
                        stati.append("nicht_pruefbar")
                    elif not innen and not alle:
                        stati.append("andere")
                    elif not innen:
                        stati.append("nicht_pruefbar")
                    else:
                        da = os.path.isfile(qp) or Path(qp).name.lower() in namen
                        stati.append("da" if da else "fehlt")
                    pfade.append(qp)
                    continue
                if not alle and not innen:
                    stati.append("andere" if qp else "ohne")
                    pfade.append(qp)
                    continue
                if o["sha256"] in hashes:
                    stati.append("da")
                elif (innen and os.path.isfile(qp)) or name.lower() in namen:
                    stati.append("geaendert")
                else:
                    stati.append("fehlt")
                pfade.append(qp)
            gepr = [x for x in stati if x in ("da", "fehlt", "geaendert")]
            if not gepr:
                if all(x == "andere" for x in stati):
                    skip_andere += 1
                elif any(x == "nicht_pruefbar" for x in stati):
                    nicht_pruefbar += 1
                else:
                    skip_ohne += 1
                continue
            da, fe, ge = gepr.count("da"), gepr.count("fehlt"), gepr.count("geaendert")
            if fe == 0 and ge == 0:
                ok += 1
                continue
            if da > 0:
                art = "teilweise"
            elif ge > 0:
                art = "geaendert"
            else:
                art = "fehlt"
            gruppen[art].append({"id": d["id"], "titel": d["titel"], "datum": d["datum"],
                                 "namen": [str(o.get("name") or "") for o in d["origs"]],
                                 "pfade": [x for x in pfade if x]})
        geprueft = ok + sum(len(v) for v in gruppen.values())
        warnung = ""
        if geprueft >= 5 and ok / geprueft < 0.1:
            warnung = SP.t_n('kn.quell.warnung', len(wurzeln), ok=ok, geprueft=geprueft)
        texte = {a: (SP.t(f'kn.quell.{a}.titel'), SP.t(f'kn.quell.{a}.text')) for a in ("fehlt", "teilweise", "geaendert")}
        out = []
        for art in ("fehlt", "teilweise", "geaendert"):
            if gruppen[art]:
                out.append({"art": art, "titel": texte[art][0], "text": texte[art][1],
                            "eintraege": gruppen[art]})
        return {"ordner": wurzeln, "je_ordner": je_ordner, "geprueft": geprueft, "ok": ok, "kandidaten": sum(len(v) for v in gruppen.values()),
                "ohne_pfad": skip_ohne, "andere_quelle": skip_andere, "nicht_pruefbar": nicht_pruefbar,
                "dateien_quelle": len(dateien), "gruppen": out, "warnung": warnung}

    # ── Bilder aussortieren ─────────────────────────────────────────────────
    def filter_bilder(self, items, *, varianten=True, min_px=0, progress=None, cancel=None):
        """Sortiert vor dem Import Bilder aus, die keine eigenen Dokumente sein sollen.
        items: [{'path', 'name', ...}]. Rückgabe: (zu importierende Einträge, [(Eintrag, Grund)]).
        - varianten: 'name-300x200.jpg' & Co. gelten als Größenvarianten desselben Bildes; nur die
          größte bleibt. Nur, wenn der Bildinhalt wirklich übereinstimmt (Feinvergleich).
        - min_px: Bilder, deren lange Seite kürzer ist, werden nicht importiert (0 = aus)."""
        imgs = [it for it in items if Path(it["name"]).suffix.lower() in SUPPORTED_IMAGE_EXT]
        if not imgs or not (varianten or min_px):
            return list(items), []
        removed = {}
        sizes = {id(it): bild_groesse(it["path"]) for it in imgs}
        px = lambda it: (sizes[id(it)][0] * sizes[id(it)][1]) if sizes[id(it)] else 0      # noqa: E731
        if varianten:
            groups = {}
            for it in imgs:
                stem = Path(it["name"]).stem
                v = variante_basis(stem)
                groups.setdefault((str(Path(it["path"]).parent).lower(), v[0] if v else stem.lower()),
                                  []).append((it, bool(v)))
            vg, cache = _Vergleich(), {}

            def info(it):
                if id(it) not in cache:
                    d = bild_dhash(it["path"])
                    cache[id(it)] = {"path": it["path"], "w": sizes[id(it)][0], "h": sizes[id(it)][1],
                                     "dh": d[0] if d else None}
                return cache[id(it)]
            n = len(groups)
            for k, (key, mem) in enumerate(groups.items(), 1):
                if cancel and cancel():
                    raise Cancelled()
                if len(mem) < 2 or not any(v for _, v in mem):
                    continue
                if any(sizes[id(it)] is None for it, _ in mem):
                    continue
                if progress and (k % 5 == 0 or k == n):
                    progress(SP.t('kn.bild.pruefen', k=k, n=n))
                mem.sort(key=lambda t: (-px(t[0]), t[1]))          # größtes zuerst; bei Gleichstand das ohne Größenzusatz
                keeper = mem[0][0]
                for it, _ in mem[1:]:
                    if px(it) < px(keeper) and vg.gleich(info(keeper), info(it)):
                        removed[id(it)] = SP.t('kn.bild.variante_von', name=keeper['name'])
        if min_px:
            for it in imgs:
                s_ = sizes[id(it)]
                if id(it) not in removed and s_ and max(s_) < min_px:
                    removed[id(it)] = f"Zu klein ({s_[0]}×{s_[1]} Pixel, Grenze {min_px})"
        keep = [it for it in items if id(it) not in removed]
        skipped = [(it, removed[id(it)]) for it in items if id(it) in removed]
        return keep, skipped

    def thumb(self, doc_id, size=220):
        """Kleine JPEG-Vorschau (Bytes): Originalbild eines Bild-Dokuments, sonst erste Seite der PDF."""
        origs = self.original_paths(doc_id)
        bild = len(origs) == 1 and Path(origs[0][0] or origs[0][1].name).suffix.lower() in SUPPORTED_IMAGE_EXT \
            and origs[0][1].exists()
        if not bild:
            return self._pdf_thumb(doc_id, size)
        name, p = origs[0]
        try:
            Image = _open_pil()
            with Image.open(p) as im:
                try:
                    im.draft("RGB", (size * 2, size * 2))
                except Exception:
                    pass
                if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
                    rgba = im.convert("RGBA")
                    bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                    bg.alpha_composite(rgba)
                    rgb = bg.convert("RGB")
                else:
                    rgb = im.convert("RGB")
            rgb.thumbnail((size, size))
            buf = io.BytesIO()
            rgb.save(buf, "JPEG", quality=72)
            return buf.getvalue()
        except Exception:
            raise NotFound(SP.t('pk.166'))

    def _pdf_thumb(self, doc_id, size=220, nr=0):
        """JPEG einer Seite (Standard: erste) der Archiv-PDF (lange Seite ≈ size Pixel)."""
        p = self.pdf_path(doc_id)
        try:
            import pypdfium2 as pdfium
        except ImportError:
            raise NotFound(SP.t('pk.167'))
        try:
            doc = pdfium.PdfDocument(str(p))
            try:
                if not 0 <= nr < len(doc):
                    raise NotFound(SP.t('pk.168'))
                page = doc[nr]
                try:
                    w, h = page.get_size()
                    scale = max(0.05, min(4.0, size / max(w, h, 1)))
                    im = page.render(scale=scale).to_pil().convert("RGB")
                finally:
                    page.close()
            finally:
                doc.close()
            im.thumbnail((size, size))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=72)
            return buf.getvalue()
        except NotFound:
            raise
        except Exception:
            raise NotFound(SP.t('pk.169'))

    def _bildhash_load(self):
        con = self._db()
        try:
            con.execute("CREATE TABLE IF NOT EXISTS bildhash(sha TEXT PRIMARY KEY, dh TEXT, w INTEGER, h INTEGER)")
            con.commit()
            return {r["sha"]: (int(r["dh"], 16), r["w"], r["h"]) for r in con.execute("SELECT * FROM bildhash")}
        finally:
            con.close()

    def _bildhash_save(self, rows):
        if not rows:
            return
        con = self._db()
        try:
            con.executemany("INSERT OR REPLACE INTO bildhash(sha,dh,w,h) VALUES (?,?,?,?)",
                            [(sha, format(dh, "016x"), w, h) for sha, (dh, w, h) in rows.items()])
            con.commit()
        finally:
            con.close()

    def aufraeumen_analyse(self, min_px=0, progress=None, cancel=None):
        """Sucht in vorhandenen Bild-Dokumenten Kandidaten zum Aussortieren (ändert nichts).
        progress(done, total, text). Gruppen (jedes Dokument höchstens einmal):
        varianten  – Größenvarianten (Dateiname 'x-300x200') desselben Bildes, nur größte behalten
        aehnlich   – dasselbe Bild in deutlich anderer Größe unter anderem Dateinamen
        klein      – lange Seite kürzer als min_px
        wenig_text – Texterkennung fand (fast) keinen Text (nur wenn Texterkennung lief)"""
        con = self._db()
        try:
            rows = con.execute("SELECT id,titel,datum,textlaenge,ocr FROM docs WHERE geloescht=0 "
                               "ORDER BY datum, id").fetchall()
        finally:
            con.close()
        total = len(rows)
        cache = self._bildhash_load()
        neu, entries = {}, []
        for k, r in enumerate(rows, 1):
            if cancel and cancel():
                raise Cancelled()
            if progress and (k % 10 == 0 or k == total):
                progress(k, total, "Bilder lesen")
            try:
                meta = self.get(r["id"])
                origs = meta.get("originale") or []
                if len(origs) != 1:
                    continue
                o = origs[0]
                name = o.get("name") or ""
                if Path(name).suffix.lower() not in SUPPORTED_IMAGE_EXT:
                    continue
                path = self.path(o["datei"])
                if not path.exists():
                    continue
            except Exception:
                continue
            sha = o.get("sha256") or ""
            c = cache.get(sha) if sha else None
            if c is None:
                d = bild_dhash(path)
                if not d:
                    continue
                c = (d[0], d[1][0], d[1][1])
                if sha:
                    neu[sha] = c
            entries.append({"id": r["id"], "titel": r["titel"] or name, "datum": r["datum"] or "", "name": name,
                            "path": path, "dh": c[0], "w": c[1], "h": c[2], "px": c[1] * c[2],
                            "text": r["textlaenge"] or 0, "ocr": r["ocr"] or ""})
        self._bildhash_save(neu)

        def kurz(e):
            return {"id": e["id"], "titel": e["titel"], "datum": e["datum"], "name": e["name"],
                    "w": e["w"], "h": e["h"]}
        vg, used = _Vergleich(), set()

        # 1) Größenvarianten (Dateiname + Bildinhalt)
        bybase = {}
        for e in entries:
            stem = Path(e["name"]).stem
            v = variante_basis(stem)
            bybase.setdefault(v[0] if v else stem.lower(), []).append((e, bool(v)))
        varianten = []
        for k, (base, mem) in enumerate(bybase.items(), 1):
            if cancel and cancel():
                raise Cancelled()
            if len(mem) < 2 or not any(v for _, v in mem):
                continue
            mem.sort(key=lambda t: (-t[0]["px"], t[1]))
            keeper = mem[0][0]
            rem = [e for e, _ in mem[1:] if e["px"] < keeper["px"] and vg.gleich(keeper, e)]
            if rem:
                varianten.append({"behalten": kurz(keeper), "entfernen": [kurz(e) for e in rem]})
                used |= {e["id"] for e in rem}
        if progress:
            progress(total, total, SP.t('kn.bild.vergleichen'))

        # 2) dasselbe Bild in deutlich anderer Größe (bewusst streng: Größenunterschied Pflicht,
        #    damit gleichartige Scans desselben Absenders nicht verwechselt werden)
        rest = sorted((e for e in entries if e["id"] not in used), key=lambda e: -e["px"])
        aehnlich, assigned = [], set()
        for i, big in enumerate(rest):
            if cancel and cancel() and i % 20 == 0:
                raise Cancelled()
            if big["id"] in assigned:
                continue
            match = [m for m in rest[i + 1:] if m["id"] not in assigned and big["px"] >= 1.3 * m["px"]
                     and vg.gleich(big, m, schwelle=0.985, max_hamming=8)]
            if match:
                aehnlich.append({"behalten": kurz(big), "entfernen": [kurz(m) for m in match]})
                assigned |= {m["id"] for m in match}
        used |= assigned

        # 3) kleine Bilder
        klein = []
        if min_px:
            for e in entries:
                if e["id"] not in used and max(e["w"], e["h"]) < min_px:
                    klein.append({"entfernen": [kurz(e)]})
                    used.add(e["id"])
        # 4) Bilder ohne erkennbaren Text (nur, wenn die Texterkennung gelaufen ist)
        wenig = []
        for e in entries:
            if e["id"] not in used and e["ocr"] in ("vorhanden", "ok") and e["text"] < 80:
                wenig.append({"entfernen": [kurz(e)]})
        gruppen = [
            {"art": "varianten", "titel": SP.t('kn.bg.varianten.titel'),
             "text": SP.t('kn.bg.varianten.text'),
             "vorgewaehlt": True, "eintraege": varianten},
            {"art": "aehnlich", "titel": SP.t('kn.bg.aehnlich.titel'),
             "text": SP.t('kn.bg.aehnlich.text'),
             "vorgewaehlt": False, "eintraege": aehnlich},
            {"art": "klein", "titel": SP.t('kn.bg.klein.titel', min_px=min_px),
             "text": SP.t('kn.bg.klein.text'),
             "vorgewaehlt": True, "eintraege": klein},
            {"art": "wenig_text", "titel": SP.t('kn.bg.wenig_text.titel'),
             "text": SP.t('kn.bg.wenig_text.text'),
             "vorgewaehlt": False, "eintraege": wenig},
        ]
        return {"gruppen": [g for g in gruppen if g["eintraege"]], "geprueft": total, "bilder": len(entries),
                "kandidaten": sum(len(c["entfernen"]) for g in gruppen for c in g["eintraege"])}

    def find_hash(self, sha):
        con = self._db()
        try:
            r = con.execute("SELECT d.id, d.geloescht, d.titel FROM hashes h JOIN docs d ON d.id=h.id "
                            "WHERE h.sha256=? ORDER BY d.geloescht LIMIT 1", (sha,)).fetchone()
        finally:
            con.close()
        return dict(r) if r else None

    # 1.3.0: Suchbereich – die Spalten der Volltextsuche (fts), in denen gesucht wird. „alles“ = alle Spalten (bisheriges Verhalten).
    FTS_BEREICHE = types.MappingProxyType({"alles": None, "titel": "titel", "korrespondent": "korrespondent", "typ": "typ",
                                           "tags": "tags", "notiz": "notiz", "text": "text"})

    @staticmethod
    def _fts_query(q, bereich=None):
        toks = re.findall(r"\w+", q or "", re.UNICODE)
        toks = [t for t in toks if t]
        teile = " ".join('"' + t.replace('"', '""') + '"*' for t in toks)
        spalte = Archive.FTS_BEREICHE.get(str(bereich or "alles").lower())
        if teile and spalte:
            return f"{spalte} : ({teile})"
        return teile

    _SORTS = {
        "datum": "CASE WHEN d.datum='' THEN 1 ELSE 0 END, d.datum {o}, d.importiert_am {o}",
        "importiert": "d.importiert_am {o}",
        "titel": "d.titel COLLATE NOCASE {o}",
        "korrespondent": "d.korrespondent COLLATE NOCASE {o}, d.datum DESC",
        "typ": "d.typ COLLATE NOCASE {o}, d.datum DESC",
    }

    def _heute(self):
        return datetime.date.today()

    def _datum_relativ(self, v):
        """Datumsgrenze eines Feldfilters: absolutes Datum oder „heute“, „heute+14“, „heute-1“,
        „monatsanfang“, „monatsende“ (damit gespeicherte Ansichten dynamisch bleiben)."""
        v = str(v or "").strip().lower()
        h = self._heute()
        m = _REL_RE.match(v)
        if m:
            d = datetime.timedelta(days=int(m.group(2) or 0))
            return (h - d if m.group(1) == "-" else h + d).isoformat()
        if v == "monatsanfang":
            return h.replace(day=1).isoformat()
        if v == "monatsende":
            nxt = (h.replace(day=28) + datetime.timedelta(days=4)).replace(day=1)
            return (nxt - datetime.timedelta(days=1)).isoformat()
        try:
            return parse_datum(v)
        except ValueError as e:
            raise ArchiveError(f"Feldfilter: {e}")

    def _datum_bedingung(self, c, where, params):
        """1.7.0: Filter auf das Dokumentdatum (Kennung „_datum“ in der Feldfilter-Liste): hat ein Datum, hat keins, oder Bereich
        von … bis … (ein einzelner Tag = beide Grenzen gleich). Dokumente ohne Datum fallen aus jedem Bereich heraus."""
        modus = c["modus"]
        if modus == "gesetzt":
            where.append("d.datum <> ''")
        elif modus == "leer":
            where.append("d.datum = ''")
        elif modus == "bereich":
            grenzen = [(op, self._datum_relativ(c[k])) for k, op in _BEREICH_GRENZEN if c.get(k)]
            if len(grenzen) == 2 and grenzen[0][1] > grenzen[1][1]:
                raise ArchiveError(SP.t('kn.datum_umgekehrt', a=grenzen[0][1], b=grenzen[1][1]))
            if grenzen:
                where.append("d.datum <> ''" + "".join(f" AND d.datum {op} ?" for op, _ in grenzen))
                params += [v for _, v in grenzen]

    def _felder_bedingungen(self, conds, where, params):
        defs = {d["id"]: d for d in self.load_felder()}
        for c in self._felder_filter_bereinigen(conds, streng=True):
            if c["feld"] == DATUM_FILTER_ID:
                self._datum_bedingung(c, where, params)
                continue
            d = defs.get(c["feld"])
            if not d:
                continue                    # Feld wurde gelöscht (z. B. in einer alten Ansicht) – ignorieren
            base = "SELECT 1 FROM doc_felder x WHERE x.id=d.id AND x.feld=?"
            modus = c["modus"]
            if modus == "gesetzt":
                where.append(f"EXISTS ({base})")
                params.append(d["id"])
            elif modus == "leer":
                where.append(f"NOT EXISTS ({base})")
                params.append(d["id"])
            elif modus in ("ja", "nein"):
                where.append(f"EXISTS ({base} AND x.zahl=?)")
                params += [d["id"], 1.0 if modus == "ja" else 0.0]
            elif modus == "enthaelt":
                t = c.get("von") or ""
                if t:
                    esc = t.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                    where.append(f"EXISTS ({base} AND x.text LIKE ? ESCAPE '\\')")
                    params += [d["id"], f"%{esc}%"]
            else:                           # bereich
                numerisch = d["art"] in ("betrag", "zahl")
                col = "x.zahl" if numerisch else "x.text"
                grenzen = []
                for k, op in _BEREICH_GRENZEN:
                    v = c.get(k)
                    if v in (None, ""):
                        continue
                    if numerisch:
                        try:
                            v = parse_zahl(v)
                        except ValueError:
                            raise ArchiveError(SP.t('pk.170', w=d['name'], v=v))
                    elif d["art"] == "datum":
                        v = self._datum_relativ(v)
                    grenzen.append((op, v))
                if not grenzen:
                    continue
                where.append(f"EXISTS ({base}" + "".join(f" AND {col}{op}?" for op, _ in grenzen) + ")")
                params.append(d["id"])
                params += [v for _, v in grenzen]
        return defs

    @staticmethod
    def _neu_grenze():
        """Zeitpunkt (UTC, wie importiert_am), ab dem ein Dokument als „neu“ gilt."""
        return (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=NEU_TAGE)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def search(self, q="", *, korr=None, typ=None, tag=None, jahr=None, ocr=None, felder=None,
               papierkorb=False, sort="datum", desc=True, offset=0, limit=100, pruefen=False,
               faellig=False, faellig_tage=None, neu=False, mit_papierkorb=False, bereich=None, ordner=None, ohne_posteingang=False):
        where, params, join, snip = [], [], "", "''"
        if bereich and str(bereich).lower() not in self.FTS_BEREICHE:
            raise ArchiveError(f"Unbekannter Suchbereich: „{str(bereich)[:30]}“.")
        match = self._fts_query(q, bereich)
        # 0.2.39: Papierkorb mitsuchen – nur mit Suchbegriff und nur in der normalen Liste; Papierkorb-Ansicht,
        # Posteingang, Neu, Fällig und „Ohne Text“ behalten ihre Bedeutung (dort zählt der Papierkorb nie mit)
        mit = bool(mit_papierkorb) and bool(match) and not papierkorb and not (pruefen or neu or faellig or ocr == "fehlt")
        if match:
            join = "JOIN fts ON fts.id = d.id"
            where.append("fts MATCH ?")
            params.append(match)
            snip = "snippet(fts, -1, char(1), char(2), '…', 14)"
        if not mit:
            where.append("d.geloescht = ?")
            params.append(1 if papierkorb else 0)
        if korr:
            where.append("d.korrespondent = ? COLLATE NOCASE")
            params.append(korr)
        if typ:
            where.append("d.typ = ? COLLATE NOCASE")
            params.append(typ)
        if tag:
            where.append("EXISTS (SELECT 1 FROM doc_tags t WHERE t.id=d.id AND t.tag=?)")
            params.append(tag)
        if jahr:
            if str(jahr) == "ohne":
                where.append("d.datum = ''")
            else:
                where.append("substr(d.datum,1,4) = ?")
                params.append(str(jahr))
        if ordner:                              # 1.13.0: Quelldatei lag in diesem Ordner oder einem Unterordner
            pre = ordner_praefix(ordner)
            where.append("EXISTS (SELECT 1 FROM doc_ordner q WHERE q.id=d.id AND substr(q.pfad,1,?)=?)")
            params += [len(pre), pre]
        if ocr == "fehlt":
            where.append("d.ocr IN ('fehlt','fehler')")
        if pruefen:
            where.append("d.pruefen = 1")
        elif ohne_posteingang and not match and not papierkorb:      # 1.13.1: „Alle Dokumente“ ohne Suche und Filter – was im Posteingang steht, erscheint nur dort
            where.append("d.pruefen = 0")
        if neu:
            where.append("d.importiert_am >= ?")
            params.append(self._neu_grenze())
        tage = self.ERINNERUNG_STANDARD_TAGE if faellig_tage is None else max(0, int(faellig_tage))
        heute = self._heute()
        ff = self.faelligkeitsfeld()
        if faellig:
            # „Fällig“: offene Fälligkeit bis heute+tage (überfällige eingeschlossen), nicht erledigt
            if ff:
                where.append("d.faellig_erledigt = 0 AND EXISTS (SELECT 1 FROM doc_felder x WHERE x.id=d.id AND x.feld=? "
                             "AND x.text IS NOT NULL AND x.text <= ?)")
                params += [ff, (heute + datetime.timedelta(days=tage)).isoformat()]
            else:
                where.append("0")
        fdefs = self._felder_bedingungen(felder, where, params)
        w = " AND ".join(where)
        o = "DESC" if desc else "ASC"
        mf = re.fullmatch(r"feld:([a-z0-9_]{1,30})", sort or "")
        if sort == "relevanz" and match:
            order = "rank"
        elif mf and mf.group(1) in fdefs:
            fd = fdefs[mf.group(1)]
            col = "x.zahl" if fd["art"] in ("betrag", "zahl", "ja_nein") else "x.text COLLATE NOCASE"
            wert = f"(SELECT {col} FROM doc_felder x WHERE x.id=d.id AND x.feld='{fd['id']}')"
            order = f"{wert} IS NULL, {wert} {o}, d.datum DESC"
        else:
            order = self._SORTS.get(sort, self._SORTS["datum"]).format(o=o)
        limit = max(1, min(int(limit), 500))
        offset = max(0, int(offset))
        con = self._db()
        try:
            total = con.execute(f"SELECT COUNT(*) FROM docs d {join} WHERE {w}", params).fetchone()[0]
            n_pk = con.execute(f"SELECT COUNT(*) FROM docs d {join} WHERE {w} AND d.geloescht = 1", params).fetchone()[0] if mit else 0
            rows = con.execute(
                f"SELECT d.*, {snip} AS snip, CASE WHEN d.mail_rolle='mail' THEN (SELECT COUNT(*) FROM docs a WHERE "  # nosec B608 – nur feste Teile, Werte als Parameter
                f"a.mail_gruppe=d.mail_gruppe AND a.mail_rolle='anhang' AND a.geloescht=d.geloescht) ELSE 0 END AS mail_n "
                f"FROM docs d {join} WHERE {w} ORDER BY {order}, d.id LIMIT ? OFFSET ?",      # 1.13.1: d.id hält gleichrangige Dokumente beim Nachladen in fester Folge
                params + [limit, offset]).fetchall()
            summen = {}
            zahlfelder = [d["id"] for d in fdefs.values() if d["art"] in ("betrag", "zahl")]
            if zahlfelder:
                ph = ",".join("?" * len(zahlfelder))
                for r in con.execute(
                        f"SELECT x.feld AS feld, SUM(x.zahl) AS s, COUNT(*) AS n FROM docs d {join} "
                        f"JOIN doc_felder x ON x.id=d.id WHERE {w}{' AND d.geloescht = 0' if mit else ''} AND x.feld IN ({ph}) GROUP BY x.feld",
                        params + zahlfelder):
                    summen[r["feld"]] = {"summe": round(float(r["s"] or 0), 2), "anzahl": int(r["n"])}
        except sqlite3.OperationalError as e:
            raise ArchiveError(SP.t('kn.suche_fehler', e=e))
        finally:
            con.close()
        items = []
        for r in rows:
            fe = json.loads(r["felder"] or "{}")
            items.append({"id": r["id"], "titel": r["titel"], "datum": r["datum"],
                          "korrespondent": r["korrespondent"], "typ": r["typ"],
                          "tags": json.loads(r["tags"] or "[]"), "seiten": r["seiten"],
                          "ocr": r["ocr"], "quelle": r["quelle"], "geloescht": bool(r["geloescht"]),
                          "geaendert_am": r["geaendert_am"], "snippet": r["snip"] or "",
                          "pruefen": bool(r["pruefen"]),
                          "mail_rolle": r["mail_rolle"] or "", "mail_gruppe": r["mail_gruppe"] or "",
                          "mail_anhaenge": int(r["mail_n"] or 0),
                          "faellig_erledigt": bool(r["faellig_erledigt"]),
                          "faellig": faellig_status(fe.get(ff), bool(r["faellig_erledigt"]), heute, tage) if ff else None,
                          "felder": fe})
        return {"total": total, "items": items, "offset": offset, "summen": summen,
                "mit_papierkorb": mit, "papierkorb_treffer": n_pk}

    def facets(self, faellig_tage=None):
        con = self._db()
        try:
            def rows(sql):
                return [{"name": r[0], "n": r[1]} for r in con.execute(sql)]
            f = {
                "korrespondenten": rows("SELECT korrespondent, COUNT(*) n FROM docs WHERE geloescht=0 "
                                        "AND korrespondent<>'' GROUP BY korrespondent COLLATE NOCASE "
                                        "ORDER BY n DESC, korrespondent COLLATE NOCASE"),
                "typen": rows("SELECT typ, COUNT(*) n FROM docs WHERE geloescht=0 AND typ<>'' "
                              "GROUP BY typ COLLATE NOCASE ORDER BY n DESC, typ COLLATE NOCASE"),
                "tags": rows("SELECT t.tag, COUNT(*) n FROM doc_tags t JOIN docs d ON d.id=t.id "
                             "WHERE d.geloescht=0 GROUP BY t.tag COLLATE NOCASE "
                             "ORDER BY n DESC, t.tag COLLATE NOCASE"),
                "jahre": rows("SELECT substr(datum,1,4), COUNT(*) n FROM docs WHERE geloescht=0 "
                              "AND datum<>'' GROUP BY substr(datum,1,4) ORDER BY 1 DESC"),
            }
            f["ohne_datum"] = con.execute("SELECT COUNT(*) FROM docs WHERE geloescht=0 AND datum=''").fetchone()[0]
            f["gesamt"] = con.execute("SELECT COUNT(*) FROM docs WHERE geloescht=0").fetchone()[0]
            f["papierkorb"] = con.execute("SELECT COUNT(*) FROM docs WHERE geloescht=1").fetchone()[0]
            f["ohne_text"] = con.execute("SELECT COUNT(*) FROM docs WHERE geloescht=0 "
                                         "AND ocr IN ('fehlt','fehler')").fetchone()[0]
            f["pruefen"] = con.execute("SELECT COUNT(*) FROM docs WHERE geloescht=0 AND pruefen=1").fetchone()[0]
            f["neu"] = con.execute("SELECT COUNT(*) FROM docs WHERE geloescht=0 AND importiert_am >= ?", (self._neu_grenze(),)).fetchone()[0]
            f["neu_tage"] = NEU_TAGE
        finally:
            con.close()
        f["faellig"] = self.faellig_zaehlen(faellig_tage)
        return f

    def ordner_zaehlen(self, ordner):
        """1.13.0: Dokumente je importiertem Ordner (samt Unterordnern, ohne Papierkorb): [{"name": Pfad, "n": Anzahl}].
        ordner: Text (eine Zeile je Ordner) oder Liste. Liest nur den Index, nie die Ordner selbst."""
        out = []
        con = self._db()
        try:
            for o in quell_ordner_liste(ordner):
                pre = ordner_praefix(o)
                n = con.execute("SELECT COUNT(DISTINCT q.id) FROM doc_ordner q JOIN docs d ON d.id=q.id "
                                "WHERE d.geloescht=0 AND substr(q.pfad,1,?)=?", (len(pre), pre)).fetchone()[0]
                out.append({"name": o, "n": n})
        finally:
            con.close()
        return out

    def ordner_je_dokument(self, ids, ordner):
        """1.13.0: {Dokument-ID: importierter Ordner} für die Kennzeichnung in der Liste; Dokumente ohne passenden Ordner fehlen.
        Liest nur den Index."""
        praefixe = [(ordner_praefix(o), o) for o in quell_ordner_liste(ordner)]
        out, ids = {}, list(ids)
        if not praefixe or not ids:
            return out
        con = self._db()
        try:
            for i in range(0, len(ids), 500):
                teil = ids[i:i + 500]
                for r in con.execute(f"SELECT id, pfad FROM doc_ordner WHERE id IN ({','.join('?' * len(teil))}) ORDER BY id, pfad", teil):  # nosec B608 – nur Platzhalter
                    o = next((o for pre, o in praefixe if pre and r["pfad"].startswith(pre)), None)
                    if o:
                        out.setdefault(r["id"], o)
        finally:
            con.close()
        return out

    def known_types(self):
        """Vorschläge für den Dokumenttyp: zuerst die im Archiv am häufigsten vergebenen, dann die
        übrigen Standardtypen."""
        seen, out = set(), []
        try:
            with open(self.root / "konfig" / "einstellungen.json", "r", encoding="utf-8") as f:
                base = json.load(f).get("dokumenttypen") or DEFAULT_TYPES
        except Exception:
            base = DEFAULT_TYPES
        used = [x["name"] for x in self.facets()["typen"]]      # meistvergebene zuerst (Anzahl absteigend)
        for t in used + list(base):
            if isinstance(t, str) and t.casefold() not in seen:
                seen.add(t.casefold())
                out.append(t)
        return out

    # ── Lernen im Hintergrund (1.14.0) ──────────────────────────────────────
    @staticmethod
    def _nach_import_bearbeitet(r):
        """Wurde das Dokument später als TYP_LERN_BEARBEITET_S nach dem Import geändert? Ungültige Zeitangaben: nein."""
        try:
            imp, ger = (datetime.datetime.fromisoformat(z) if len(z) == 19 and z[10] == "T" else None
                        for z in (str(r["importiert_am"])[:19], str(r["geaendert_am"])[:19]))
        except ValueError:
            return False
        return imp is not None and ger is not None and (ger - imp).total_seconds() > TYP_LERN_BEARBEITET_S

    def _lern_modell(self, art, warten):
        """Gelerntes Modell für art ("typ", "korr", "themen"), ohne bei großen Beständen nach jedem Speichern zu warten:
        Dauerte der letzte Aufbau höchstens LERN_SOFORT_S, wird sofort und genau neu gelernt. Dauerte er länger, gilt das bisherige
        Modell weiter und ein Faden lernt im Hintergrund neu, höchstens 1/LERN_ABSTAND der Zeit. Gibt es noch gar kein Modell:
        warten=True (Import) wartet darauf, warten=False (Oberfläche) höchstens LERN_WARTE_S, dann None."""
        bauen = {"typ": self.typ_modell, "korr": self.korr_modell, "themen": self.themen_modell}[art]
        cache = getattr(self, f"_{art}_cache")
        dauer, ende = self._lern_zeit.get(art, (0.0, 0.0))
        if cache is None:
            if warten:
                return bauen()
            self._lern_anstossen(art).wait(LERN_WARTE_S)
            cache = getattr(self, f"_{art}_cache")
            return cache[1] if cache else None
        if art == "korr" or dauer <= LERN_SOFORT_S:          # Korrespondenten: seit 1.14.0 nur noch das Geänderte
            return bauen()
        if time.monotonic() >= ende + LERN_ABSTAND * dauer:
            self._lern_anstossen(art)
        return cache[1]

    def _lern_anstossen(self, art):
        """Lernt art in einem eigenen Faden, falls das nicht schon läuft. Rückgabe: Ereignis „fertig“."""
        with self._lern_lk:
            ev = self._lern_laeuft.get(art)
            if ev is not None:
                return ev
            ev = self._lern_laeuft[art] = threading.Event()

        def lauf():
            try:
                {"typ": self.typ_modell, "korr": self.korr_modell, "themen": self.themen_modell}[art]()
            except Exception:                       # noqa: BLE001 – Vorschläge sind ein Zusatz
                log(f"Lernen im Hintergrund fehlgeschlagen ({art})", exc=True)
            finally:
                with self._lern_lk:
                    self._lern_laeuft.pop(art, None)
                ev.set()
        threading.Thread(target=lauf, daemon=True, name=f"lernen-{art}").start()
        return ev

    def _lern_gebaut(self, art, t0):
        jetzt = time.monotonic()
        self._lern_zeit[art] = (jetzt - t0, jetzt)

    def lernen_vorbereiten(self):
        """Nach dem Öffnen eines großen Bestands schon einmal lernen, damit weder der erste Import noch das erste Dokument wartet."""
        con = self._db()
        try:
            n = con.execute("SELECT COUNT(*) FROM docs WHERE geloescht=0").fetchone()[0]
        finally:
            con.close()
        if n < LERN_VORBEREITEN_AB:
            return []
        arten = (["korr"] if self.korr_erkennen else []) + (["typ"] if self.typ_lernen else []) + ["themen"]
        for art in arten:
            self._lern_anstossen(art)
        return arten

    # ── Typ lernen (0.2.40) ─────────────────────────────────────────────────
    def _typ_kandidaten(self):
        """Dokumente, die als Lernmaterial in Frage kommen: aktiv, mit Typ und Text, nach dem Import von Ihnen geändert.
        [(id, json_rel, typ, geaendert_am, Datei-Zeitstempel, Dateigröße)] – ob der Typ ausdrücklich bestätigt ist, zeigt erst
        die JSON-Datei; Zeitstempel und Größe der Datei gehören zur Signatur, damit auch eine Änderung innerhalb derselben
        Sekunde (z. B. die Marke „automatisch“ entfällt) das Modell neu bauen lässt."""
        con = self._db()
        try:
            rows = con.execute("SELECT id, json_rel, typ, importiert_am, geaendert_am, json_mtime_ns, json_size FROM docs "
                               "WHERE geloescht=0 AND typ<>'' AND textlaenge>=? ORDER BY id",
                               (TYP_LERN_TEXT_MIN,)).fetchall()
        finally:
            con.close()
        out = []
        for r in rows:
            if self._nach_import_bearbeitet(r):
                out.append((r["id"], r["json_rel"], r["typ"], r["geaendert_am"], r["json_mtime_ns"], r["json_size"]))
        return out

    def typ_modell(self):
        """Das gelernte Typ-Modell (immer ein Objekt; `bereit` sagt, ob es genug Lernmaterial gab). Neu gebaut wird nur,
        wenn sich das Lernmaterial geändert hat."""
        with self._typ_lock:
            kand = self._typ_kandidaten()
            sig = _sha1(json.dumps(kand, ensure_ascii=False).encode("utf-8", "replace")).hexdigest()
            if self._typ_cache and self._typ_cache[0] == sig:
                return self._typ_cache[1]
            t0 = time.monotonic()
            beispiele = []
            for did, rel, *_rest in kand:
                try:
                    m = self._read_meta(self.path(rel))
                except (OSError, ValueError, ArchiveError):
                    continue
                if m.get("geloescht") or m.get("typ_auto") is True:
                    continue
                orig = [o for o in (m.get("originale") or []) if isinstance(o, dict)]
                beispiele.append((did, m.get("typ"), m.get("text"), str(orig[0].get("name") or "") if orig else ""))
            modell = TypModell.trainieren(beispiele)
            self._typ_cache = (sig, modell)
            self._lern_gebaut("typ", t0)
            return modell

    def typ_entscheiden(self, text, dateiname="", regel_typ=""):
        """Typ für ein neues oder leeres Dokument. Ohne Lernen (aus oder zu wenig Material) gilt der Regel-Typ wie bisher.
        {"typ", "quelle", "sicher", "abstand", "vorschlaege", "regel_verworfen"}"""
        leer = {"typ": regel_typ or "", "quelle": "regel" if regel_typ else "", "sicher": False, "abstand": None,
                "vorschlaege": [], "regel_verworfen": ""}
        if not self.typ_lernen:
            return leer
        try:
            modell = self._lern_modell("typ", warten=True)
        except ArchiveError as e:
            log(f"Typ lernen nicht möglich: {e}")
            return leer
        if not modell.bereit:
            return leer
        return modell.entscheide(text, dateiname, regel_typ)

    def typ_lernen_status(self):
        """Zustand des Lernens für Einstellungen und Regeldialog."""
        st = self._lern_modell("typ", warten=True).status()
        st["aktiv"] = bool(self.typ_lernen)
        return st

    def typ_vorschlaege(self, doc_id):
        """Gelernte Typ-Vorschläge für ein Dokument (nichts wird gespeichert):
        {"typ": aktueller Typ, "vorschlaege": [{"typ", "sicher"}…≤3], "aktiv", "bereit"}"""
        meta = self.get(doc_id)
        res = {"typ": meta.get("typ") or "", "vorschlaege": [], "aktiv": bool(self.typ_lernen), "bereit": False}
        if not self.typ_lernen:
            return res
        modell = self._lern_modell("typ", warten=False)
        if modell is None:
            res["laeuft"] = True                    # 1.14.0: Lernen läuft noch, die Oberfläche fragt später erneut
            return res
        res["bereit"] = modell.bereit
        if not modell.bereit:
            return res
        orig = [o for o in (meta.get("originale") or []) if isinstance(o, dict)]
        ent = modell.entscheide(meta.get("text") or "", str(orig[0].get("name") or "") if orig else "")
        res["vorschlaege"] = [{"typ": t, "sicher": bool(i == 0 and ent["sicher"])} for i, t in enumerate(ent["vorschlaege"])]
        return res

    # ── Korrespondent über Namen/Kennzeichen (0.2.43) ───────────────────────
    def load_korr_konfig(self):
        """Gespeicherte Kennzeichen: {"format", "hinweis", "korrespondenten": [{"name","kennzeichen","nie_automatisch"}]}."""
        try:
            with open(self.root / "konfig" / "korrespondenten.json", "r", encoding="utf-8") as f:
                return korr_konfig_pruefen(json.load(f), self.ordnersprache)
        except FileNotFoundError:
            return korr_konfig_pruefen({"korrespondenten": []}, self.ordnersprache)
        except (ArchiveError, ValueError, OSError) as e:
            self._konfig_melden("korrespondenten.json", e)
            return korr_konfig_pruefen({"korrespondenten": []}, self.ordnersprache)

    def save_korr_konfig(self, data):
        data = korr_konfig_pruefen(data, self.ordnersprache)
        self._konfig_vor_ueberschreiben("korrespondenten.json")
        write_json_atomic(self.root / "konfig" / "korrespondenten.json", data)
        with self._korr_lock:
            self._korr_cache = None
        return data

    def _korr_namen(self, con=None):
        """Vergebene Korrespondenten (aktive Dokumente) mit Anzahl, meistgenutzte Schreibweise je Name."""
        eigene = con is None
        con = self._db() if eigene else con
        try:
            rows = con.execute("SELECT korrespondent AS k, count(*) AS n FROM docs WHERE geloescht=0 AND korrespondent<>'' "
                               "GROUP BY korrespondent").fetchall()
        finally:
            if eigene:
                con.close()
        namen = {}
        for r in rows:
            k = r["k"].strip()
            alt = namen.get(k.casefold())
            if alt is None:
                namen[k.casefold()] = [k, int(r["n"]), int(r["n"])]
            else:
                alt[2] += int(r["n"])
                if int(r["n"]) > alt[1]:
                    alt[0], alt[1] = k, int(r["n"])
        return {v[0]: v[2] for v in namen.values()}

    def _korr_belege(self):
        """Von Ihnen bestätigte Dokumente für die Prüfung der Namen: aktiv, Korrespondent gesetzt (auch „divers“), nach dem
        Import bearbeitet, nicht automatisch gesetzt. [(id, json_rel, korrespondent, geaendert_am, mtime_ns, size)]"""
        con = self._db()
        try:
            rows = con.execute("SELECT id, json_rel, korrespondent, importiert_am, geaendert_am, json_mtime_ns, json_size FROM docs "
                               "WHERE geloescht=0 AND korrespondent<>'' ORDER BY id").fetchall()
        finally:
            con.close()
        out = []
        for r in rows:
            if self._nach_import_bearbeitet(r):
                out.append((r["id"], r["json_rel"], r["korrespondent"], r["geaendert_am"], r["json_mtime_ns"], r["json_size"]))
        return out

    def korr_modell(self):
        """(KorrErkennung, Prüfstatistik je Name, Namen mit Anzahl). Neu gebaut nur bei geänderten Namen, Kennzeichen oder
        bestätigten Dokumenten; gelesen werden dabei nur geänderte Dokumente (1.14.0, `KorrPruefung`)."""
        with self._korr_lock:
            namen = self._korr_namen()
            konf = self.load_korr_konfig()
            belege = self._korr_belege()
            sig = _sha1(json.dumps([sorted(namen.items()), konf, belege], ensure_ascii=False, default=str)
                               .encode("utf-8", "replace")).hexdigest()
            if self._korr_cache and self._korr_cache[0] == sig:
                return self._korr_cache[1]
            cfg = {e["name"]: e for e in konf["korrespondenten"]}
            eintraege = {}
            for n in namen:
                c = next((v for k, v in cfg.items() if k.casefold() == n.casefold()), {})
                eintraege[n] = c
            for k, v in cfg.items():                       # Kennzeichen für Korrespondenten ohne Dokument (noch) erlaubt
                if not any(k.casefold() == n.casefold() for n in eintraege):
                    eintraege[k] = v
            erk = KorrErkennung(eintraege)

            def lesen(beleg):
                try:
                    m = self._read_meta(self.path(beleg[1]))
                except (OSError, ValueError, ArchiveError):
                    return None
                if m.get("geloescht") or m.get("korr_auto") is True:
                    return None, ()
                stem = Path(self._dok_dateiname(m)).stem
                return m.get("korrespondent") or beleg[2], (_fold(f"{stem}\n{m.get('titel') or ''}"), _fold(korr_kopf(m.get("text") or "")), "")
            stat = self._korr_pruefung.pruefen(erk, belege, lesen)
            unsicher = [n for n, v in stat.items() if v["treffer"] >= KORR_PRUEF_MIN and v["anteil"] < KORR_PRUEF_ZIEL]
            erk.unsicher = {u.casefold() for u in unsicher}
            res = (erk, stat, namen)
            self._korr_cache = (sig, res)
            return res

    def korr_entscheiden(self, text, dateiname="", titel=""):
        leer = {"korrespondent": "", "sicher": False, "grund": "", "vorschlaege": []}
        if not self.korr_erkennen:
            return leer
        try:
            erk = self.korr_modell()[0]
        except ArchiveError as e:
            log(f"Korrespondent-Erkennung nicht möglich: {e}")
            return leer
        return erk.entscheide(text, dateiname, titel)

    def _dok_dateiname(self, meta):
        orig = [o for o in (meta.get("originale") or []) if isinstance(o, dict)]
        return str(orig[0].get("name") or "") if orig else ""

    def korr_vorschlaege(self, doc_id):
        """Vorschläge für das Feld Korrespondent eines Dokuments (nichts wird gespeichert)."""
        meta = self.get(doc_id)
        res = {"korrespondent": meta.get("korrespondent") or "", "auto": meta.get("korr_auto") is True,
               "aktiv": bool(self.korr_erkennen), "vorschlaege": [], "sicher": False, "grund": ""}
        if not self.korr_erkennen:
            return res
        modell = self._lern_modell("korr", warten=False)
        if modell is None:
            res["laeuft"] = True
            return res
        ent = modell[0].entscheide(meta.get("text") or "", self._dok_dateiname(meta), meta.get("titel") or "")
        res.update(sicher=ent["sicher"], grund=ent["grund"],
                   vorschlaege=[dict(v, sicher=bool(ent["sicher"] and v["name"] == ent["korrespondent"])) for v in ent["vorschlaege"]])
        return res

    def korr_info(self):
        """Übersicht für Verwalten → Korrespondent-Erkennung."""
        erk, stat, namen = self.korr_modell()
        cfg = {e["name"].casefold(): e for e in self.load_korr_konfig()["korrespondenten"]}
        liste = []
        alle = dict(namen)
        for k, e in cfg.items():
            if not any(n.casefold() == k for n in alle):
                alle[e["name"]] = 0
        for n, anz in sorted(alle.items(), key=lambda kv: (-kv[1], kv[0].casefold())):
            c = cfg.get(n.casefold(), {})
            st = stat.get(n) or {"treffer": 0, "richtig": 0, "anteil": None}
            liste.append({"name": n, "dokumente": anz, "kennzeichen": list(c.get("kennzeichen") or []),
                          "nie_automatisch": bool(c.get("nie_automatisch")), "platzhalter": korr_platzhalter(n),
                          "kurz": len(re.sub(r"[\W_]", "", _fold(n))) < KORR_MIN_TEXT,
                          "pruef_treffer": st["treffer"], "pruef_richtig": st["richtig"], "pruef_anteil": st["anteil"],
                          "unsicher": n.casefold() in erk.unsicher})
        return {"aktiv": bool(self.korr_erkennen), "korrespondenten": liste, "pruef_min": KORR_PRUEF_MIN,
                "pruef_ziel": KORR_PRUEF_ZIEL, "kennzeichen_max": KORR_KENNZEICHEN_MAX}

    def korr_nachtragen_vorschau(self, mit_papierkorb=False):
        """Dokumente ohne Korrespondent, für die die Erkennung einen Namen sicher findet (nichts wird gespeichert).
        [{"id","titel","datum","korrespondent","grund"}]"""
        erk = self.korr_modell()[0]
        con = self._db()
        try:
            rows = con.execute("SELECT id, json_rel FROM docs WHERE korrespondent='' " + ("" if mit_papierkorb else "AND geloescht=0 ")
                               + "ORDER BY datum DESC").fetchall()
        finally:
            con.close()
        out = []
        for r in rows:
            try:
                m = self._read_meta(self.path(r["json_rel"]))
            except (OSError, ValueError, ArchiveError):
                continue
            ent = erk.entscheide(m.get("text") or "", self._dok_dateiname(m), m.get("titel") or "")
            if ent["sicher"]:
                out.append({"id": m["id"], "titel": m.get("titel") or "", "datum": m.get("datum") or "",
                            "korrespondent": ent["korrespondent"], "grund": ent["grund"]})
        return out

    def korr_nachtragen(self, zuordnung):
        """Setzt Korrespondenten nach Ihrer Auswahl aus der Vorschau – nur, wenn das Dokument noch keinen hat.
        zuordnung: {id: Name}. Rückgabe {"geaendert", "fehler"}."""
        done, fehler = 0, []
        for i, name in (zuordnung or {}).items():
            try:
                m = self.get(i)
                if (m.get("korrespondent") or "").strip():
                    continue
                self.update_meta(i, {"korrespondent": str(name)}, typ_marke="behalten")
                done += 1
            except ArchiveError as e:
                fehler.append(f"{i}: {e}")
        return {"geaendert": done, "fehler": fehler}

    def _korr_konfig_umbenennen(self, alte, neu):
        """Verwalten → Korrespondenten umbenennen/zusammenführen/löschen: Kennzeichen ziehen mit."""
        data = self.load_korr_konfig()
        weg = {a.casefold() for a in alte}
        liste, ziel = [], None
        for e in data["korrespondenten"]:
            if e["name"].casefold() in weg or (neu and e["name"].casefold() == neu.casefold()):
                if neu:
                    if ziel is None:
                        ziel = {"name": neu, "kennzeichen": [], "nie_automatisch": False}
                    for k in e["kennzeichen"] + ([e["name"]] if e["name"].casefold() != neu.casefold() else []):
                        if k.casefold() not in {x.casefold() for x in ziel["kennzeichen"]} and k.casefold() != neu.casefold():
                            ziel["kennzeichen"].append(k)
                    ziel["nie_automatisch"] = ziel["nie_automatisch"] or e["nie_automatisch"]
                continue
            liste.append(e)
        if ziel is not None:
            ziel["kennzeichen"] = ziel["kennzeichen"][:KORR_KENNZEICHEN_MAX]
            liste.append(ziel)
        if liste != data["korrespondenten"]:
            self.save_korr_konfig({"korrespondenten": liste})

    # ── Themen vorschlagen (0.2.43) ─────────────────────────────────────────
    def themen_modell(self):
        """Gelerntes Themen-Modell (nur Vorschläge). Lernmaterial: aktive, nach dem Import bearbeitete Dokumente mit Thema."""
        with self._themen_lock:
            themen = self.load_themen()
            con = self._db()
            try:
                rows = con.execute("SELECT id, json_rel, tags, importiert_am, geaendert_am, json_mtime_ns, json_size FROM docs "
                                   "WHERE geloescht=0 AND tags<>'[]' AND textlaenge>=? ORDER BY id", (TYP_LERN_TEXT_MIN,)).fetchall()
            finally:
                con.close()
            th = {t.casefold() for t in themen}
            kand = []
            for r in rows:
                try:
                    tags = json.loads(r["tags"] or "[]")
                except (ValueError, TypeError):
                    continue
                if self._nach_import_bearbeitet(r) and any(isinstance(t, str) and t.casefold() in th for t in tags):
                    kand.append((r["id"], r["json_rel"], r["tags"], r["json_mtime_ns"], r["json_size"]))
            sig = _sha1(json.dumps([themen, kand], ensure_ascii=False).encode("utf-8", "replace")).hexdigest()
            if self._themen_cache and self._themen_cache[0] == sig:
                return self._themen_cache[1]
            t0 = time.monotonic()
            beispiele = []
            for did, rel, *_r in kand:
                try:
                    m = self._read_meta(self.path(rel))
                except (OSError, ValueError, ArchiveError):
                    continue
                if m.get("tags_auto"):
                    continue               # 0.12.0: von einer Regel gesetzte, noch nicht bestätigte Tags: kein Lernmaterial
                beispiele.append((did, m.get("tags"), m.get("text"), self._dok_dateiname(m)))
            modell = ThemenModell.trainieren(beispiele, themen)
            self._themen_cache = (sig, modell)
            self._lern_gebaut("themen", t0)
            return modell

    def themen_vorschlaege(self, doc_id):
        """Gelernte Themen-Vorschläge (≤ 3) für ein Dokument; nichts wird gespeichert."""
        meta = self.get(doc_id)
        modell = self._lern_modell("themen", warten=False)
        if modell is None:
            return {"bereit": False, "grund": "", "dokumente": 0, "vorschlaege": [], "laeuft": True}
        return {"bereit": modell.bereit, "grund": modell.grund, "dokumente": modell.dokumente,
                "vorschlaege": modell.vorschlaege(meta.get("text") or "", self._dok_dateiname(meta), meta.get("tags") or [])}

    # ── Betrag/Fälligkeit vorbelegen (0.2.43) ───────────────────────────────
    def felder_vorbelegen_fuer(self, text, typ, datum="", erechnung=None):
        """Werte für Betrag und Fälligkeit, die beim Import eingetragen werden. {Feldkennung: Wert} (leer, wenn nichts
        eindeutig ist oder die Einstellung aus ist).
        erechnung (0.8.0): gelesene Daten einer E-Rechnung (babierlos_erechnung.lies_erechnung). Dann zählen diese
        exakten Werte und nicht der Text; der Typ spielt keine Rolle. Gibt die E-Rechnung nichts her (Gutschrift,
        andere Währung, Betrag 0), wird auch aus dem Text nichts geraten.
        Ohne E-Rechnung: nur bei Rechnung/Mahnung und eindeutigem Ergebnis aus dem Text."""
        if not self.felder_vorbelegen:
            return {}
        if erechnung:
            return self._felder_aus_erechnung(erechnung, text, datum)
        if not vorbelegen_typ_passt(typ) or len(str(text or "").strip()) < 40:
            return {}
        defs = self.load_felder()
        bf, ff = self.betragsfeld(defs), self.faelligkeitsfeld(defs)
        out = {}
        if bf:
            b = betrag_eindeutig(betrag_vorschlaege(text))
            if b:
                out[bf] = b["wert"]
        if ff and out:                                   # Fälligkeit nur zusammen mit einem eindeutigen Betrag
            f = faelligkeit_eindeutig(faelligkeit_vorschlaege(text, datum, self._heute()), self._heute())
            if f:
                out[ff] = f["wert"]
        return out

    def _rechnungsnummernfeld(self):
        """Kennung des Textfelds „Rechnungsnummer“ (0.9.10), '' wenn es keines gibt. Das Feld wird nie automatisch angelegt:
        Wer es gelöscht hat, will es nicht; wer es braucht, legt es einmal unter Verwalten → Felder an."""
        return next((d["id"] for d in self.load_felder()
                     if d.get("art") == "text" and str(d.get("name") or "").strip().casefold() == "rechnungsnummer"), "")

    def _korr_aus_aussteller(self, name):
        """Korrespondent aus dem Aussteller der E-Rechnung (0.9.10): Gibt es den Namen (ohne Rücksicht auf Groß/klein)
        schon als Korrespondent oder in den Korrespondent-Einstellungen, gilt dessen Schreibweise."""
        name = self._clean_field(name, 80)
        if not name:
            return ""
        bekannt = list(self._korr_namen()) + [str(e.get("name") or "") for e in self.load_korr_konfig().get("korrespondenten", [])]
        return next((b for b in bekannt if b and b.casefold() == name.casefold()), name)

    def _felder_aus_erechnung(self, erechnung, text, datum=""):
        """Betrag und Fälligkeit aus den Daten einer E-Rechnung (0.8.0). Die Fälligkeit nur, wenn sie noch nicht vorbei
        ist (wie bei Text-Vorschlägen: sonst würde eine alte Rechnung als „überfällig“ gemeldet); fehlt sie in den
        Rechnungsdaten, gilt eine eindeutige Angabe im Text."""
        v = ER.vorbelegung(erechnung)
        if not v:
            return {}
        defs = self.load_felder()
        bf, ff = self.betragsfeld(defs), self.faelligkeitsfeld(defs)
        if not bf:
            return {}
        out = {bf: v["betrag"]}
        if ff:
            heute = self._heute()
            if v["faellig"]:
                if v["faellig"] >= heute.isoformat():
                    out[ff] = v["faellig"]
            elif len(str(text or "").strip()) >= 40:
                f = faelligkeit_eindeutig(faelligkeit_vorschlaege(text, datum, heute), heute)
                if f:
                    out[ff] = f["wert"]
        return out

    # ── Dateinamen an die Schreibweise angleichen (0.2.43) ──────────────────
    @staticmethod
    def _echter_name(pfad, cache):
        """Name der Datei so, wie er auf dem Datenträger steht (unter Windows kann er sich in der Groß-/Kleinschreibung vom
        gesuchten unterscheiden). None, wenn es keine Datei mit diesem Namen (ohne Rücksicht auf Groß/klein) gibt."""
        d = os.path.dirname(str(pfad))
        if d not in cache:
            try:
                cache[d] = os.listdir(d)
            except OSError:
                cache[d] = []
        ziel = os.path.basename(str(pfad))
        if ziel in cache[d]:
            return ziel
        return next((n for n in cache[d] if n.casefold() == ziel.casefold()), None)

    def dateinamen_pruefen(self, reparieren=False, con=None):
        """Findet Dokumente, deren PDF- oder Metadaten-Datei nur in der Groß-/Kleinschreibung vom Korrespondenten/Typ abweicht
        (bis 0.2.41 wurde bei so einer Änderung nicht umbenannt, z. B. „…_AMAZON_…pdf“ für Korrespondent „amazon“) und
        benennt sie auf Wunsch um. Andere Abweichungen (z. B. gekürzte Namen bei langem Archivpfad) bleiben unberührt.
        Rückgabe [{"id","titel","vorher","nachher","ok","fehler"}]."""
        with self.lock:
            eigene = con is None
            con = self._db() if eigene else con
            out, cache = [], {}
            try:
                for r in con.execute("SELECT id, json_rel, pdf_rel, titel, datum, korrespondent, typ FROM docs").fetchall():
                    try:
                        year = self._year_dir(r["datum"] or "", r["pdf_rel"])
                        base = self._basename(r["datum"] or "", r["korrespondent"] or "", r["typ"] or "", r["id"], year, r["pdf_rel"])
                    except ArchiveError:
                        continue
                    soll_pdf, soll_json = f"dokumente/{year}/{base}.pdf", f"dokumente/{year}/{base}.json"
                    aenderung = []
                    for ist_rel, soll_rel in ((r["pdf_rel"], soll_pdf), (r["json_rel"], soll_json)):
                        if not ist_rel or ist_rel.casefold() != soll_rel.casefold():
                            continue                       # anderer Name (nicht nur Schreibweise) – nicht unsere Sache
                        echt = self._echter_name(self.path(ist_rel), cache)
                        if echt is None:
                            continue
                        if echt != os.path.basename(soll_rel) or ist_rel != soll_rel:
                            aenderung.append((ist_rel, soll_rel, echt))
                    if aenderung:
                        out.append({"id": r["id"], "titel": r["titel"], "vorher": [a[2] for a in aenderung],
                                    "nachher": [os.path.basename(a[1]) for a in aenderung], "_a": aenderung,
                                    "_json": r["json_rel"], "_soll_json": soll_json, "_soll_pdf": soll_pdf})
                if reparieren:
                    for e in out:
                        try:
                            self._dateinamen_angleichen(con, e)
                            e["ok"] = True
                            log(f"Dateiname an die Schreibweise angeglichen: {e['vorher']} -> {e['nachher']}")
                        except Exception as ex:
                            e.update(ok=False, fehler=f"{ex.__class__.__name__}: {ex}")
                            log(f"Dateiname nicht angeglichen ({e['id']})", exc=True)
                    con.commit()
            finally:
                if eigene:
                    con.close()
            return [{k: v for k, v in e.items() if not k.startswith("_")} for e in out]

    def _dateinamen_angleichen(self, con, e):
        for ist_rel, soll_rel, echt in e["_a"]:
            echt_pfad = os.path.join(os.path.dirname(str(self.path(ist_rel))), echt)
            soll_pfad = str(self.path(soll_rel))
            if echt != os.path.basename(soll_pfad):
                umbenennen_sicher(echt_pfad, soll_pfad)
        jp = self.path(e["_soll_json"])
        meta = self._read_meta(jp)
        if meta.get("pdf") != e["_soll_pdf"] and str(meta.get("pdf") or "").casefold() == e["_soll_pdf"].casefold():
            meta["pdf"] = e["_soll_pdf"]
            write_json_atomic(jp, meta)
        st = jp.stat()
        if e["_json"] != e["_soll_json"]:
            con.execute("DELETE FROM docs WHERE json_rel=? AND id<>?", (e["_soll_json"], e["id"]))
        self._upsert(con, meta, e["_soll_json"], st.st_mtime_ns, st.st_size)

    # ── Regeln ──────────────────────────────────────────────────────────────
    def load_rules_data(self):
        try:
            with open(self.root / "konfig" / "regeln.json", "r", encoding="utf-8") as f:
                return validate_rules(json.load(f))
        except FileNotFoundError:
            return validate_rules(DEFAULT_RULES)
        except ArchiveError:
            raise
        except Exception as e:
            raise ArchiveError(SP.t('pk.171', e=e))

    def load_rules(self):
        try:
            return Rules(self.load_rules_data())
        except ArchiveError as e:
            log("Regeln fehlerhaft: " + str(e))
            self.warnings.append(SP.t('kn.regeln_fehlerhaft', e=e))
            return Rules({"regeln": []})

    def save_rules(self, data):
        clean = validate_rules(data)
        write_json_atomic(self.root / "konfig" / "regeln.json", clean)
        return clean

    # ── Namen / Ablage ──────────────────────────────────────────────────────
    def _ersatzwoerter(self, alt_rel=None):
        """(Datum, Korrespondent, Typ) für fehlende Angaben im Dateinamen. Neu angelegte Namen folgen der Ordnersprache
        (1.6.0); trägt der bisherige Name (alt_rel) noch die deutschen Wörter, bleiben sie, damit vorhandene Dateien nicht
        beim bloßen Speichern umbenannt werden (Chesterton's Fence)."""
        w = list(ERSATZWOERTER[self.ordnersprache])
        if self.ordnersprache != "de" and alt_rel:
            alt = ERSATZWOERTER["de"]
            m = re.match(r"^(\d{4}-\d{2}-\d{2}|ohne-Datum|no-date)_(.+)_(.+)_[a-z0-9]{6}$",
                         os.path.splitext(os.path.basename(str(alt_rel)))[0], re.I)
            teile = m.groups() if m else ()
            for i, n in enumerate(teile[:3]):
                if n == alt[i]:
                    w[i] = alt[i]
        return tuple(w)

    def _basename(self, datum, korr, typ, doc_id, year_dir, alt_rel=None):
        """<Datum>_<Korrespondent>_<Typ>_<ID>, so kurz, dass der Pfad unter der Windows-Grenze bleibt."""
        klen, tlen = 40, 30
        root_len = len(str(self.root.resolve()))
        w_datum, w_korr, w_typ = self._ersatzwoerter(alt_rel)
        while True:
            base = "_".join([datum or w_datum, slug(korr, klen, w_korr),
                             slug(typ, tlen, w_typ), doc_id])
            total = root_len + len("/dokumente/") + len(year_dir) + 1 + len(base) + len(".json")
            if total <= _MAX_PATH:
                return base
            if klen > 6:
                klen -= 6
                tlen = max(6, tlen - 4)
            else:
                raise ArchiveError(SP.t('pk.172'))

    def _year_dir(self, datum, alt_rel=None):
        """Jahresordner; ohne Datum je Ordnersprache („ohne-Datum“ / „no-date“). Ein vorhandener Ordner „ohne-Datum“ wird im
        englischen Ordner weiterverwendet (1.6.0), ebenso bei einer Datei, die schon darin liegt."""
        if datum:
            return datum[:4]
        if self.ordnersprache == "de" or (self.root / "dokumente" / ERSATZWOERTER["de"][0]).is_dir():
            return ERSATZWOERTER["de"][0]
        if alt_rel and "/" + ERSATZWOERTER["de"][0] + "/" in "/" + str(alt_rel).replace("\\", "/"):
            return ERSATZWOERTER["de"][0]
        return ERSATZWOERTER[self.ordnersprache][0]

    def _new_id(self):
        con = self._db()
        try:
            for _ in range(200):
                i = "".join(secrets.choice(_ID_ALPHABET) for _ in range(6))
                if not con.execute("SELECT 1 FROM docs WHERE id=?", (i,)).fetchone():
                    return i
        finally:
            con.close()
        raise ArchiveError(SP.t('pk.173'))

    # ── Import ──────────────────────────────────────────────────────────────
    def _commit_new(self, res, originals, seed):
        """Legt Originale, PDF und JSON an (JSON zuletzt = Bestätigung) und indiziert."""
        with self.lock:
            doc_id = self._new_id()
            datum = seed.get("datum", "")
            year = self._year_dir(datum)
            base = self._basename(datum, seed.get("korrespondent", ""), seed.get("typ", ""), doc_id, year)
            pdf_rel = f"dokumente/{year}/{base}.pdf"
            json_rel = f"dokumente/{year}/{base}.json"
            created = []
            try:
                orig_meta = []
                for n, orig in enumerate(originals):
                    src, name = orig[0], orig[1]
                    qp = quell_pfad_norm(orig[2]) if len(orig) > 2 else ""
                    extra = orig[3] if len(orig) > 3 and isinstance(orig[3], dict) else {}
                    ext = Path(name).suffix.lower() or Path(src).suffix.lower()
                    rel = f"originale/{year}/{doc_id}.original{'' if n == 0 else '-' + str(n + 1)}{ext}"
                    dst = self.path(rel)
                    copy_atomic(src, dst)
                    created.append(dst)
                    eintrag = {"datei": rel, "name": name, "sha256": sha256_file(src),
                               "groesse": Path(src).stat().st_size}
                    if qp:
                        eintrag["quell_pfad"] = qp
                    if extra.get("aus_mail") or (isinstance(seed.get("herkunft"), dict)
                                                 and seed["herkunft"].get("art") == "E-Mail"):
                        eintrag["aus_mail"] = True      # Anhang einer E-Mail (Prüfsumme gehört zum Anhang)
                    orig_meta.append(eintrag)
                pdf_dst = self.path(pdf_rel)
                copy_atomic(res.pdf, pdf_dst)
                created.append(pdf_dst)
                meta = self._normalize({
                    "id": doc_id, "erzeugt_mit": f"{APP_NAME} {VERSION}",
                    "titel": seed.get("titel", ""), "datum": datum,
                    "datum_quelle": seed.get("datum_quelle", ""),
                    "korrespondent": seed.get("korrespondent", ""), "typ": seed.get("typ", ""),
                    "tags": seed.get("tags", []), "notiz": "", "quelle": seed.get("quelle", "Datei"),
                    "seiten": res.pages, "ocr": res.ocr, "ocr_sprache": res.lang, "pdf": pdf_rel,
                    "originale": orig_meta, "importiert_am": now_iso(), "geaendert_am": now_iso(),
                    "geloescht": False, "geloescht_am": None, "herkunft": seed.get("herkunft"),
                    "felder": dict(seed.get("felder") or {}), "pruefen": bool(seed.get("pruefen")),
                    "faellig_erledigt": bool(seed.get("faellig_erledigt")),
                    "typ_auto": bool(seed.get("typ_auto")),
                    "korr_auto": bool(seed.get("korr_auto")),
                    "felder_auto": list(seed.get("felder_auto") or []), "pdfa": seed.get("pdfa"),
                    "tags_auto": list(seed.get("tags_auto") or []), "regeln_treffer": list(seed.get("regeln_treffer") or []),
                    "text": res.text})
                pdf_pruefsumme_setzen(meta, pdf_dst, "import")
                jp = self.path(json_rel)
                write_json_atomic(jp, meta)
                created.append(jp)
                st = jp.stat()
                con = self._db()
                try:
                    self._upsert(con, meta, json_rel, st.st_mtime_ns, st.st_size)
                    con.commit()
                finally:
                    con.close()
                return meta
            except Exception:
                for p in created:
                    try:
                        p.unlink()
                    except OSError:
                        pass
                raise

    def _seed_from(self, res, primary_name, mtime, quelle, hint=None):
        hint = hint or {}
        rules = self.load_rules()
        sug = rules.suggest(res.text, primary_name, quelle=quelle)
        typ_ent = self.typ_entscheiden(res.text, primary_name, sug["typ"])
        datum = find_date(res.text)
        if datum and datum == hint.get("text_datum_verwerfen"):
            datum = ""      # Office: Datumsfeld, das erst bei der Umwandlung auf „heute“ gesprungen ist
        dq = "text" if datum else ""
        if not datum and hint.get("datum"):
            datum, dq = hint["datum"], hint.get("datum_quelle") or "mail"
        if not datum:
            datum = datum_aus_dateiname(primary_name)       # 0.2.36: Aufnahmedatum im Namen (IMG_20220415_0009) vor dem Dateidatum
            dq = "dateiname" if datum else ""
        if not datum and mtime:
            datum = datetime.date.fromtimestamp(mtime).isoformat()
            dq = "datei"
        er = hint.get("erechnung") or {}
        er_datum = er.get("datum") or ""
        if er_datum and er_datum <= self._heute().isoformat():      # 0.9.10: Rechnungsdatum aus den Rechnungsdaten (exakt) – nie in der Zukunft
            datum, dq = er_datum, "erechnung"
        else:
            er_datum = ""
        stem = Path(primary_name).stem
        titel = hint.get("titel") or guess_title(stem, res.text)
        tags = normalize_tags(list(sug["tags"]) + list(hint.get("tags") or []))
        regel_tags = {t.casefold() for t in normalize_tags(list(sug["tags"]))}
        tags_auto = [t for t in tags if t.casefold() in regel_tags]       # 0.12.0: nur, was eine Regel gesetzt hat
        korr, korr_auto = sug["korrespondent"] or hint.get("korrespondent", ""), False
        if not korr:                                    # 0.2.43: Name/Kennzeichen in Dateiname, Titel oder Kopf
            try:
                ke = self.korr_entscheiden(res.text, primary_name, titel)
            except Exception:
                log("Korrespondent-Erkennung fehlgeschlagen", exc=True)
                ke = {"sicher": False}
            if ke.get("sicher"):
                korr, korr_auto = ke["korrespondent"], True
        er_korr = False
        if not korr and er.get("aussteller") and self.korr_erkennen:   # 0.9.10: Aussteller der E-Rechnung (nach Regeln und sicherer Erkennung)
            try:
                korr, korr_auto, er_korr = self._korr_aus_aussteller(er["aussteller"]), True, True
            except Exception:
                log("Aussteller der E-Rechnung übernehmen fehlgeschlagen", exc=True)
        try:                                            # 0.2.43: Betrag/Fälligkeit nur bei eindeutigen Rechnungen
            felder = self.felder_vorbelegen_fuer(res.text, typ_ent["typ"], datum, hint.get("erechnung"))
        except Exception:
            log("Betrag/Fälligkeit vorbelegen fehlgeschlagen", exc=True)
            felder = {}
        er_nummer = False
        try:                                            # 0.9.10: Rechnungsnummer in ein vorhandenes Textfeld „Rechnungsnummer“
            nr = str(er.get("nummer") or "")
            fid = self._rechnungsnummernfeld() if nr else ""
            if fid:
                felder[fid] = nr[:FELD_TEXT_MAX]
                er_nummer = True
        except Exception:
            log("Rechnungsnummer übernehmen fehlgeschlagen", exc=True)
        er_stufen = [(SP.t('kn.er.betrag'), "betrag" in felder), (SP.t('kn.er.faellig'), "faelligkeit" in felder), (SP.t('kn.er.nummer'), er_nummer),
                     (SP.t('kn.er.aussteller'), er_korr), (SP.t('kn.er.datum'), bool(er_datum))]
        er_labels = [n for n, ok in er_stufen if ok] if er else []
        return {"datum": datum, "datum_quelle": dq, "titel": titel,
                "korrespondent": korr, "korr_auto": korr_auto,
                "typ": typ_ent["typ"], "typ_auto": bool(typ_ent["typ"]), "tags": tags, "quelle": quelle,
                "pruefen": quelle in self.posteingang_quellen,
                "felder": felder, "felder_auto": list(felder), "erechnung_uebernommen": er_labels,
                "tags_auto": tags_auto, "regeln_treffer": list(sug["regeln"]),
                "herkunft": hint.get("herkunft")}

    def _workdir(self):
        return Path(tempfile.mkdtemp(prefix="bb_", dir=str(self.tmp_dir)))

    def _import_sources(self, paths, names, quelle, progress, cancel, hint=None, extra_tags=None,
                        quell_pfade=None, konv_pdf=None, konv_text=None, konv_teile=None):
        """Gemeinsamer Ablauf für eine Datei oder mehrere zusammengefasste Bilder.
        extra_tags: zusätzliche Tags des Aufrufers (z. B. Ordnernamen, Mail-Kopfzeilen).
        quell_pfade: Pfade der Quelldateien (parallel zu paths; None/leer = unbekannt)."""
        shas = [sha256_file(p) for p in paths]
        dups = [self.find_hash(s) for s in shas]
        qps = list(quell_pfade or [])
        qps += [""] * (len(paths) - len(qps))
        if all(dups):
            d = dups[0]
            nachgetragen = 0
            for sha, qp, dd in zip(shas, qps, dups):
                if qp and self.quell_pfad_nachtragen(dd["id"], sha, qp):
                    nachgetragen += 1
            return {"status": "duplikat", "name": names[0], "id": d["id"],
                    "im_papierkorb": bool(d["geloescht"]),
                    "meldung": SP.t('kn.dup.vorhanden') + (SP.t('kn.dup.papierkorb') if d["geloescht"] else "")
                               + f": {d['titel'] or d['id']}"
                               + (SP.t('kn.dup.quellpfad') if nachgetragen else "")}
        work = self._workdir()
        try:
            exts = {Path(p).suffix.lower() for p in paths}
            tag_quellen = list(paths)
            office_datum = ""
            xml_er = None
            if exts & XML_EXT and len(paths) != 1:
                raise ImportProblem(SP.t('pk.174'))
            if konv_pdf is not None:
                # fertig erzeugte Textdarstellung (Mailtext): Original (.eml) bleibt im Archiv, Text ist durchsuchbar
                res = make_pdf_from_pdf(konv_pdf, None, work, self.render_dpi, progress, cancel)
                res.ocr, res.text, tag_quellen = "vorhanden", clean_text(konv_text or res.text), []
            elif konv_teile:
                # 1.2.0: Mailtext-PDF plus Bild-Anhänge als Seiten desselben Mail-Dokuments (Original bleibt die .eml)
                res = make_pdf_merged(list(konv_teile), self.ocr, work, self.render_dpi, progress, cancel)
                tag_quellen = []
            elif exts == XML_EXT:
                res, xml_er = self._xml_rechnung_pdf(paths[0], names[0], work, progress, cancel)
                tag_quellen = []
            elif exts and exts <= TEXT_EXT:
                if len(paths) != 1:
                    raise ImportProblem(SP.t('pk.175'))
                if Path(paths[0]).stat().st_size > 50 * 1024 * 1024:
                    raise ImportProblem(SP.t('pk.176'))
                if progress:
                    progress(SP.t('kn.imp.in_pdf', name=names[0]))
                roh = text_dekodieren(Path(paths[0]).read_bytes())
                tpdf = Path(work) / "text.pdf"
                _n, gekuerzt = text_zu_pdf(roh, tpdf, quer=(exts != {".txt"}))
                res = make_pdf_from_pdf(tpdf, None, work, self.render_dpi, progress, cancel)
                res.ocr, res.text, tag_quellen = "vorhanden", clean_text(roh), []
                if gekuerzt:
                    res.warnings = list(res.warnings or []) + [
                        SP.t('kn.imp.textlang', n=f"{TEXT_PDF_MAX_ZEICHEN:,}".replace(",", "."))]
            elif exts & OFFICE_EXT:
                if len(paths) != 1:
                    raise ImportProblem(SP.t('pk.177'))
                soffice = find_libreoffice(self.libreoffice_pfad)
                if not soffice:
                    raise ImportProblem(SP.t('kn.lo_fehlt', link=LINK_LIBREOFFICE_SEITE if SP.aktive_sprache() == 'de' else LINK_LIBREOFFICE_SEITE.replace('de.libreoffice.org', 'www.libreoffice.org')))
                office_signatur_pruefen(paths[0], names[0])
                konv = office_zu_pdf(paths[0], names[0], work, soffice, progress, cancel)
                res = make_pdf_from_pdf(konv, self.ocr, work, self.render_dpi, progress, cancel)
                tag_quellen = [konv]        # Schlüsselwörter der Office-Datei stehen in der erzeugten PDF
                office_datum = office_eigenschaft_datum(paths[0], names[0])
            elif len(paths) == 1 and exts == {".pdf"}:
                res = make_pdf_from_pdf(paths[0], self.ocr, work, self.render_dpi, progress, cancel)
            elif ".pdf" in exts:
                res = make_pdf_merged(paths, self.ocr, work, self.render_dpi, progress, cancel)
            else:
                res = make_pdf_from_images(paths, self.ocr, work, progress, cancel)
            mtime = max(Path(p).stat().st_mtime for p in paths)
            hint = dict(hint or {})
            if office_datum and not hint.get("datum"):
                hint["datum"], hint["datum_quelle"] = office_datum, "eigenschaft"
            if exts & OFFICE_EXT:
                # Automatische Datumsfelder (Writer/Word „Datum einfügen“, nicht fest) zeigen beim Umwandeln das
                # heutige Datum. Steht im Text das heutige Datum, die Datei wurde aber früher gespeichert,
                # ist es kein Dokumentdatum – dann gilt Eigenschaft bzw. Dateidatum.
                heute = datetime.date.today().isoformat()
                bezug = hint.get("datum") or (datetime.date.fromtimestamp(mtime).isoformat() if mtime else "")
                if bezug and bezug != heute and find_date(res.text) == heute:
                    hint["text_datum_verwerfen"] = heute
                    res.warnings = list(res.warnings or []) + [
                        SP.t('kn.imp.heute_datum')]
            tags = list(hint.get("tags") or []) + list(extra_tags or [])
            if self.read_tags:
                for p in tag_quellen:
                    tags += read_embedded_tags(p)
            hint["tags"] = tags
            if xml_er is not None:
                if self.felder_vorbelegen:
                    hint["erechnung"] = xml_er
                if not hint.get("titel"):          # Dateinamen reiner XML-Rechnungen sagen meist nichts
                    hint["titel"] = " ".join(x for x in (SP.t_in(self.ordnersprache, 'er.rechnung'), xml_er.get("nummer") or "",
                                                         ("– " + xml_er["aussteller"]) if xml_er.get("aussteller") else "") if x)
            if len(paths) == 1 and exts == {".pdf"} and self.felder_vorbelegen:
                try:                                    # 0.8.0: E-Rechnung (ZUGFeRD/Factur-X/XRechnung) im PDF-Anhang
                    er = ER.lies_erechnung(paths[0])
                except Exception:
                    log("E-Rechnung lesen fehlgeschlagen", exc=True)
                    er = None
                if er:
                    hint["erechnung"] = er
            pdfa_stufe = ""
            if self.pdfa_import:                        # 0.9.0: PDF/A beim Import (nur mit Ghostscript, sonst Hinweis)
                gs = find_ghostscript(self.gs_pfad)
                if not gs:
                    res.warnings = list(res.warnings or []) + [SP.t('kn.imp.pdfa_kein_gs')]
                else:
                    try:
                        if progress:
                            progress(SP.t('kn.imp.in_pdfa', name=names[0]))
                        neu_pdf = Path(work) / "pdfa_ergebnis.pdf"
                        pdfa_umwandeln(res.pdf, neu_pdf, gs, Path(work) / "pdfa", cancel)
                        res.pdf, pdfa_stufe = neu_pdf, PDFA_STUFE
                    except Cancelled:
                        raise
                    except ImportProblem as e:
                        res.warnings = list(res.warnings or []) + [SP.t('kn.imp.pdfa_nicht', e=e)]
                    except Exception:
                        log("PDF/A beim Import fehlgeschlagen", exc=True)
                        res.warnings = list(res.warnings or []) + [SP.t('kn.imp.pdfa_fehler')]
            seed = self._seed_from(res, names[0], mtime, quelle, hint)
            if pdfa_stufe:
                seed["pdfa"] = pdfa_stufe
            if seed.get("erechnung_uebernommen"):
                teile = seed["erechnung_uebernommen"]
                res.warnings = list(res.warnings or []) + [
                    SP.t('kn.er.erkannt_xml' if xml_er is not None else 'kn.er.erkannt_pdf',
                         liste=(", ".join(teile[:-1]) + SP.t('kn.er.und') + teile[-1] if len(teile) > 1 else teile[0]))]
            meta = self._commit_new(res, list(zip(paths, names, qps)), seed)
            out = {"status": "importiert", "name": names[0], "id": meta["id"], "ocr": meta["ocr"],
                   "seiten": meta["seiten"], "titel": meta["titel"], "tags": list(meta["tags"])}
            if res.warnings:
                out["meldung"] = " ".join(res.warnings)
            if any(dups):
                out["meldung"] = (out.get("meldung", "") + " Ein Teil der Bilder war schon vorhanden.").strip()
            return out
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def _xml_rechnung_pdf(self, pfad, name, work, progress, cancel):
        """0.13.0: Reine E-Rechnung (XRechnung/ZUGFeRD-XML, CII oder UBL) → lesbare PDF. Die XML-Datei selbst wird vom Aufrufer
        unverändert als Original gespeichert (sie ist der Beleg). Rückgabe: (PdfResult, Ergebnis von ER.xml_lesen).
        Keine E-Rechnung → Uebersprungen (Status „übersprungen“, nichts geht verloren)."""
        groesse = Path(pfad).stat().st_size
        if groesse > ER.XML_DATEI_MAX_BYTES:
            raise Uebersprungen(SP.t('pk.178', w=groesse // (1024 * 1024), w2=ER.XML_DATEI_MAX_BYTES // (1024 * 1024)))
        daten = Path(pfad).read_bytes()
        er = ER.xml_lesen(daten, max_bytes=ER.XML_DATEI_MAX_BYTES)
        if not er:
            if ER.wurzelname_kopf(daten) == "CreditNote":
                raise Uebersprungen(SP.t('pk.179'))
            raise Uebersprungen(SP.t('pk.180'))
        if progress:
            progress(SP.t('kn.er.lesbar', name=name))
        zeilen = ER.darstellung(er, ER.details_lesen(daten), self.ordnersprache)
        tpdf = Path(work) / "erechnung.pdf"
        _n, gekuerzt = text_zu_pdf("\n".join(zeilen), tpdf, umbruch_woerter=True)
        res = make_pdf_from_pdf(tpdf, None, work, self.render_dpi, progress, cancel)
        res.ocr, res.text = "vorhanden", clean_text("\n".join(zeilen))
        res.warnings = list(res.warnings or []) + [
            SP.t('kn.er.rein_xml')]
        if gekuerzt:
            res.warnings.append(SP.t('kn.er.lang'))
        return res, er

    def import_file(self, path, *, quelle="Datei", name=None, progress=None, cancel=None, tags=None,
                    quell_pfad=None):
        """Importiert eine Datei; Ergebnis: Liste von Ergebnis-Dicts (eml -> mehrere).
        quell_pfad: ursprünglicher Pfad der Datei (wird im Archiv vermerkt; None = unbekannt)."""
        path = Path(path)
        name = name or path.name
        ext = Path(name).suffix.lower() or path.suffix.lower()
        try:
            if not path.is_file():
                raise ImportProblem(SP.t('pk.181'))
            if path.stat().st_size == 0:
                raise ImportProblem(SP.t('pk.182'))
            if ext == ".eml":
                return self._import_eml(path, name, progress, cancel, tags, quell_pfad)
            if ext == ".msg":
                try:
                    msg_obj = MSG.lies_msg(path)
                except MSG.MsgFehler as e:
                    raise ImportProblem(str(e)) from e
                return self._import_eml(path, name, progress, cancel, tags, quell_pfad, msg=msg_obj)
            if ext not in SUPPORTED_EXT:
                return [{"status": "uebersprungen", "name": name, "meldung": SP.t('kn.imp.typ_nicht')}]
            if progress:
                progress(SP.t('kn.imp.wird_geprueft', name=name))
            return [self._import_sources([path], [name], quelle, progress, cancel, extra_tags=tags,
                                         quell_pfade=[quell_pfad] if quell_pfad else None)]
        except Cancelled:
            return [{"status": "abgebrochen", "name": name, "meldung": "Abgebrochen"}]
        except Uebersprungen as e:
            return [{"status": "uebersprungen", "name": name, "meldung": str(e)}]
        except ImportProblem as e:
            return [{"status": "fehler", "name": name, "meldung": str(e)}]
        except ArchiveError as e:
            return [{"status": "fehler", "name": name, "meldung": str(e)}]
        except Exception as e:
            log(f"Import von {name} fehlgeschlagen", exc=True)
            return [{"status": "fehler", "name": name,
                     "meldung": SP.t('kn.imp.unerwartet', e=f"{e.__class__.__name__}: {e}")}]

    def import_images_merged(self, paths, names, *, quelle="Foto", progress=None, cancel=None, tags=None,
                             quell_pfade=None):
        try:
            for p, n in zip(paths, names):
                if Path(n).suffix.lower() not in SUPPORTED_IMAGE_EXT | {".pdf"}:
                    raise ImportProblem(SP.t('pk.183', n=n))
            label = f"{names[0]} (+{len(names) - 1} weitere)" if len(names) > 1 else names[0]
            r = self._import_sources([Path(p) for p in paths], list(names), quelle, progress, cancel,
                                     extra_tags=tags, quell_pfade=quell_pfade)
            r["name"] = label
            return [r]
        except Cancelled:
            return [{"status": "abgebrochen", "name": names[0], "meldung": "Abgebrochen"}]
        except (ImportProblem, ArchiveError) as e:
            return [{"status": "fehler", "name": names[0], "meldung": str(e)}]
        except Exception as e:
            log("Zusammengefasster Bildimport fehlgeschlagen", exc=True)
            return [{"status": "fehler", "name": names[0],
                     "meldung": SP.t('kn.imp.unerwartet', e=f"{e.__class__.__name__}: {e}")}]

    @staticmethod
    def _eingebettete_nachricht_meldung(part, dateiname):
        """Ergebniseintrag für eine als Datei eingebettete Nachricht (0.11.3). Status „übersprungen“, kein Fehler: der Rest
        der Mail wurde ja importiert."""
        betreff = ""
        try:
            betreff = str(part.get_payload(0).get("subject") or "").strip()
        except Exception:
            pass
        name = dateiname or (f"Eingebettete Nachricht „{betreff[:80]}“" if betreff else "Eingebettete Nachricht")
        return {"status": "uebersprungen", "name": name,
                "meldung": SP.t('kn.mail.eingebettet_nicht') + " "
                           + SP.t('kn.eingebettet_hinweis')}

    def _import_eml(self, path, name, progress, cancel, extra_tags=None, quell_pfad=None, msg=None):
        if msg is None:
            try:
                with open(path, "rb") as f:
                    msg = email.message_from_binary_file(f, policy=policy.default)
            except Exception:
                raise ImportProblem(SP.t('pk.184'))
        betreff = str(msg.get("subject") or "").strip()
        von = str(msg.get("from") or "").strip()
        datum = ""
        try:
            d = email.utils.parsedate_to_datetime(str(msg.get("date")))
            datum = d.date().isoformat()
        except Exception:
            pass
        korr = ""
        try:
            from email.utils import parseaddr
            disp, addr = parseaddr(von)
            korr = (disp or addr.split("@")[-1].split(".")[0] if addr else disp).strip()
            if korr.lower() in ("gmail", "gmx", "web", "outlook", "hotmail", "yahoo", "t-online", "icloud"):
                korr = disp.strip() if disp else ""
        except Exception:
            pass
        mail_tags = list(extra_tags or [])
        if self.read_tags:
            mail_tags += mail_header_tags(msg)
        html_cids = set()
        for part in msg.walk():
            if part.get_content_type() == "text/html" and not part.get_filename():
                try:
                    html = part.get_content()
                except Exception:
                    html = ""
                html_cids |= {c.lower() for c in re.findall(r"cid:([^\"'>\s)]+)", html, re.I)}
        results, skipped, fehler_anhang, eingebettet, work = [], [], [], [], self._workdir()
        try:
            # 1.2.0 (E-Mail-Gruppe): Die .eml ist immer das Original eines Mail-Dokuments. Es enthält Mailtext und die
            # Bild-Anhänge als Seiten; PDF-, Office- und sonstige Anhänge werden eigene Dokumente. Alle tragen dieselbe
            # `mail_gruppe` (und `mail_rolle`) im Block `herkunft` – ältere Versionen ignorieren die Angaben.
            gruppe = sha256_file(path)[:16]
            her = {"art": "E-Mail", "von": von[:200], "betreff": betreff[:200], "datum": datum, "mail_datei": name,
                   "mail_gruppe": gruppe}
            bilder: list[Any] = []
            anhaenge: list[Any] = []
            n = 0
            for part in msg.walk():
                fn = part.get_filename()
                if part.get_content_type() == "message/rfc822":   # 0.11.3: als Datei eingebettete Nachricht nie still übergehen
                    eingebettet.append(self._eingebettete_nachricht_meldung(part, fn))
                if part.is_multipart():
                    continue
                ct = part.get_content_type()
                if not fn and not (ct in _MIME_ENDUNG and not ct.startswith("text/")) and part.get_content_disposition() != "attachment":
                    continue        # kein Anhang (Mailtext) – Anhänge ohne Namen werden über den Inhaltstyp erkannt (0.2.35)
                payload = part.get_payload(decode=True) or b""
                if not payload:
                    continue
                ext = anhang_endung(fn, ct, payload)
                if not ext or ext == ".eml":
                    # ausdrücklicher Anhang, aber nicht erkennbar/unterstützt: nie still übergehen (0.2.35) –
                    # Signaturdateien (S/MIME, PGP) sind kein Inhalt und werden ignoriert
                    if Path(fn or "").suffix.lower() not in _ANHANG_IGNORIEREN and ct not in _ANHANG_IGNORIEREN_CT:
                        fehler_anhang.append({"status": "fehler", "name": fn or f"Anhang ({ct})",
                                              "meldung": SP.t('kn.mail.anhang_unbekannt', ct=ct, extra=SP.t('kn.mail.extra_eml') if ext == ".eml" else "")})
                    continue
                if not fn:
                    fn = f"Anhang{n + 1}{ext}"
                elif Path(fn).suffix.lower() != ext:
                    fn += ext
                if ext in SUPPORTED_IMAGE_EXT:
                    cid = str(part.get("Content-ID") or "").strip().strip("<>").lower()
                    if cid and (cid in html_cids or len(payload) < 30_000):
                        continue  # im Mailtext angezeigtes Bild (Signatur, Logo, Banner)
                n += 1
                safe = f"anhang{n}{ext}"
                fp = work / safe
                fp.write_bytes(payload)
                if ext in SUPPORTED_IMAGE_EXT and self.bild_min_px:
                    sz = bild_groesse(fp)
                    if sz and max(sz) < self.bild_min_px:
                        skipped.append({"status": "uebersprungen", "name": fn,
                                        "meldung": f"Zu klein ({sz[0]}×{sz[1]} Pixel, Grenze {self.bild_min_px})"})
                        continue
                (bilder if ext in SUPPORTED_IMAGE_EXT else anhaenge).append((fp, fn))
            try:
                body = msg.get_body(preferencelist=("plain", "html"))
                inhalt = body.get_content() if body is not None else ""
                if body is not None and body.get_content_type() == "text/html":
                    inhalt = html_zu_text(inhalt)
            except Exception:
                inhalt = ""
            inhalt = (inhalt or "").strip()
            if not inhalt and not bilder and not anhaenge:
                if fehler_anhang:
                    return fehler_anhang + eingebettet + skipped
                if eingebettet:
                    raise ImportProblem(SP.t('pk.185', eingebettet_hinweis=SP.t('kn.eingebettet_hinweis')))
                raise ImportProblem(SP.t('pk.186', w=SP.t('kn.bilder_klein_uebersprungen', n=len(skipped)) if skipped else ''))
            # Mail-Dokument: Kopfzeilen + Mailtext (+ Bild-Anhänge als weitere Seiten), Original = die .eml
            kopf = [f"Von:     {von}", f"An:      {str(msg.get('to') or '').strip()}", f"Datum:   {str(msg.get('date') or '').strip()}",
                    f"Betreff: {betreff}"]
            tpdf = work / "mailtext.pdf"
            _n, gekuerzt = text_zu_pdf(inhalt, tpdf, kopf=kopf, umbruch_woerter=True)
            hint = {"datum": datum, "titel": betreff or Path(name).stem, "korrespondent": korr, "tags": mail_tags,
                    "herkunft": dict(her, mail_rolle="mail")}
            kopf_text = "\n".join(kopf) + "\n\n" + inhalt
            quell = [quell_pfad] if quell_pfad else None
            try:
                r = self._import_sources([path], [name], "E-Mail", progress, cancel, hint, quell_pfade=quell,
                                         konv_pdf=None if bilder else tpdf, konv_teile=[tpdf] + [b[0] for b in bilder] if bilder else None,
                                         konv_text=kopf_text)
            except ImportProblem as e:
                if not bilder:
                    raise
                # Bild-Anhänge nicht lesbar: der Mailtext wird trotzdem archiviert, die Bilder werden gemeldet
                for _fp, bfn in bilder:
                    fehler_anhang.append({"status": "fehler", "name": bfn,
                                          "meldung": SP.t('kn.mail.bild_anhang', e=e)})
                bilder = []
                r = self._import_sources([path], [name], "E-Mail", progress, cancel, hint, quell_pfade=quell,
                                         konv_pdf=tpdf, konv_text=kopf_text)
            if r.get("status") == "duplikat":
                return [r] + eingebettet + skipped          # dieselbe Mail ist schon archiviert (samt Anhängen)
            if r.get("status") == "importiert":
                if bilder:
                    mt = " " + SP.t_n('kn.mail.text_bilder', len(bilder))
                else:
                    mt = " " + SP.t('kn.mail.nur_text')
                r["meldung"] = (r.get("meldung", "") + (" " + SP.t('kn.mail.ohne_anhang') if not bilder and not anhaenge
                                                       else mt)
                                + (" " + SP.t_n('kn.mail.anhaenge', len(anhaenge)) if anhaenge else "")
                                + (" " + SP.t('kn.mail.gekuerzt') if gekuerzt else "")).strip()
            mail_id = r.get("id") if r.get("status") == "importiert" else ""
            for fp, fn in anhaenge:
                her_a = dict(her, mail_rolle="anhang")
                if mail_id:
                    her_a["mail_id"] = mail_id
                hint = {"datum": datum, "titel": (f"{betreff} – Anhang: {fn}" if betreff else Path(fn).stem)[:200],
                        "korrespondent": korr, "tags": mail_tags, "herkunft": her_a}      # 1.2.0: Anhang erkennbar vom Mail-Dokument unterscheiden
                try:
                    ra = self._import_sources([fp], [fn], "E-Mail", progress, cancel, hint, quell_pfade=quell)
                    if ra.get("status") == "duplikat" and ra.get("id"):
                        self._mail_gruppe_nachtragen(ra["id"], her_a)      # früher (ohne Gruppe) importierter Anhang
                    elif ra.get("status") == "importiert" and ra.get("id"):
                        self._mail_anhang_vermerken(mail_id, ra["id"])
                    results.append(ra)
                except Uebersprungen as e:          # 0.13.0: XML-Anhang, der keine E-Rechnung ist
                    skipped.append({"status": "uebersprungen", "name": fn, "meldung": str(e)})
                except ImportProblem as e:
                    results.append({"status": "fehler", "name": fn, "meldung": str(e)})
            return [r] + results + fehler_anhang + eingebettet + skipped
        finally:
            shutil.rmtree(work, ignore_errors=True)

    # ── Ändern ──────────────────────────────────────────────────────────────
    @staticmethod
    def _clean_field(v, maxlen):
        v = re.sub(r"[\x00-\x1f\x7f]", " ", str(v or ""))
        return re.sub(r"\s+", " ", v).strip()[:maxlen]

    def _tag_pruefen(self, t):
        """Bereinigt einen eingegebenen Tag; zu lange Tags werden abgewiesen statt still gekürzt."""
        t = self._clean_field(str(t or "").replace(",", " "), 10_000)
        if len(t) > MAX_TAG_LEN:
            raise ArchiveError(SP.t('pk.187', max_tag_len=MAX_TAG_LEN, w=t[:60]))
        return t

    def _validated_changes(self, changes):
        out = {}
        if "titel" in changes:
            out["titel"] = self._clean_field(changes["titel"], 200)
        if "datum" in changes:
            d = str(changes["datum"] or "").strip()
            if d:
                if not _DATE_RE.match(d):
                    raise ArchiveError(SP.t('pk.188'))
                try:
                    dt = datetime.date.fromisoformat(d)
                except ValueError:
                    raise ArchiveError(SP.t('pk.189'))
                if dt.year < 1900 or dt.year > 2200:
                    raise ArchiveError(SP.t('pk.190'))
            out["datum"] = d
        if "korrespondent" in changes:
            out["korrespondent"] = self._clean_field(changes["korrespondent"], 80)
        if "typ" in changes:
            out["typ"] = self._clean_field(changes["typ"], 60)
        if "tags" in changes:
            raw = changes["tags"]
            if isinstance(raw, str):
                raw = raw.split(",")
            elif raw is None:
                raw = []
            elif not isinstance(raw, list):           # 0.3.0: Zahl/Ja-Nein/Objekt → klare Meldung statt „Interner Fehler“
                raise ArchiveError(SP.t('pk.191'))
            tags, seen = [], set()
            for t in raw:
                t = self._tag_pruefen(t)
                if t and t.casefold() not in seen:
                    seen.add(t.casefold())
                    tags.append(t)
            if len(tags) > 30:
                raise ArchiveError(SP.t('pk.192'))
            out["tags"] = tags
        if "notiz" in changes:
            out["notiz"] = str(changes["notiz"] or "").replace("\x00", "")[:5000]
        if "pruefen" in changes:
            if not isinstance(changes["pruefen"], bool):
                raise ArchiveError(SP.t('pk.193'))
            out["pruefen"] = changes["pruefen"]
        if "faellig_erledigt" in changes:
            if not isinstance(changes["faellig_erledigt"], bool):
                raise ArchiveError(SP.t('pk.194'))
            out["faellig_erledigt"] = changes["faellig_erledigt"]
        if "felder" in changes:
            fa = changes["felder"]
            if not isinstance(fa, dict):
                raise ArchiveError(SP.t('pk.195'))
            defs = {d["id"]: d for d in self.load_felder()}
            werte = {}
            for k, v in fa.items():
                if k not in defs:
                    raise ArchiveError(SP.t('pk.196', k=k))
                werte[k] = self.feld_wert_pruefen(defs[k], v)
            out["felder"] = werte           # None = Wert entfernen; nicht genannte Felder bleiben unverändert
        return out

    def _write_meta_and_index(self, meta, json_rel):
        jp = self.path(json_rel)
        write_json_atomic(jp, meta)
        st = jp.stat()
        con = self._db()
        try:
            self._upsert(con, meta, json_rel, st.st_mtime_ns, st.st_size)
            con.commit()
        finally:
            con.close()

    def update_meta(self, doc_id, changes, typ_marke=None, korr_marke=None, tags_auto_neu=None, regeln_neu=None):
        """typ_marke: None = ein mitgeschickter Typ gilt als von Ihnen gesetzt/bestätigt (Marke „automatisch“ entfällt);
        "auto" = der Typ wurde automatisch gesetzt (Marke setzen); "behalten" = Marke unverändert (z. B. Umbenennen).
        Gilt ab 0.2.43 ebenso für Korrespondent (korr_marke, "behalten" auch über typ_marke) und Felder (Betrag/Fälligkeit).
        0.12.0: `tags_auto_neu` = Tags, die gerade eine Regel gesetzt hat (kommen zu `tags_auto` dazu); `regeln_neu` = Namen der
        gegriffenen Regeln (kommen zu `regeln_treffer` dazu). Ohne `tags_auto_neu` entfällt `tags_auto`, sobald Tags
        mitgeschickt werden (Sie haben gespeichert), außer bei typ_marke "behalten"."""
        with self.lock:
            row = self._row(doc_id)
            meta = self.get(doc_id)
            upd = self._validated_changes(changes)
            if not upd:
                return meta
            f_neu = upd.pop("felder", None)
            datum_alt = meta.get("datum", "")
            meta.update(upd)
            if "typ" in upd:
                if typ_marke == "auto" and meta.get("typ"):
                    meta["typ_auto"] = True
                elif typ_marke != "behalten":
                    meta.pop("typ_auto", None)
            if "korrespondent" in upd:                 # 0.2.43: gleiche Logik für den automatisch erkannten Korrespondenten
                if korr_marke == "auto" and meta.get("korrespondent"):
                    meta["korr_auto"] = True
                elif korr_marke != "behalten" and typ_marke != "behalten":
                    meta.pop("korr_auto", None)
            if "tags" in upd:                          # 0.12.0: Marke für Regel-Tags
                if tags_auto_neu:
                    meta["tags_auto"] = list(meta.get("tags_auto") or []) + [t for t in tags_auto_neu]
                elif typ_marke != "behalten":
                    meta.pop("tags_auto", None)
            if regeln_neu:
                meta["regeln_treffer"] = list(meta.get("regeln_treffer") or []) + list(regeln_neu)
            if f_neu is not None and typ_marke != "behalten":
                fa = [f for f in (meta.get("felder_auto") or []) if f not in f_neu]
                if fa:
                    meta["felder_auto"] = fa
                else:
                    meta.pop("felder_auto", None)
            if f_neu is not None:
                felder = dict(meta.get("felder") or {})
                for k, v in f_neu.items():
                    if v is None:
                        felder.pop(k, None)
                    else:
                        felder[k] = v
                meta["felder"] = felder
            if "datum" in upd and upd["datum"] != datum_alt:
                meta["datum_quelle"] = "manuell"       # 0.2.36: nur bei geändertem Datum (die Oberfläche sendet es bei jedem Speichern mit)
            meta["geaendert_am"] = now_iso()
            old_json_rel, old_pdf_rel = row["json_rel"], meta["pdf"]
            year = self._year_dir(meta["datum"], old_pdf_rel)
            base = self._basename(meta["datum"], meta["korrespondent"], meta["typ"], doc_id, year, old_pdf_rel)
            new_pdf_rel = f"dokumente/{year}/{base}.pdf"
            new_json_rel = f"dokumente/{year}/{base}.json"
            if new_pdf_rel == old_pdf_rel and new_json_rel == old_json_rel:
                self._write_meta_and_index(meta, old_json_rel)
                return meta
            old_pdf, new_pdf = self.path(old_pdf_rel), self.path(new_pdf_rel)
            old_json, new_json = self.path(old_json_rel), self.path(new_json_rel)
            new_pdf.parent.mkdir(parents=True, exist_ok=True)
            moved = json_moved = False
            try:
                if old_pdf.exists() and str(old_pdf) != str(new_pdf):
                    umbenennen_sicher(old_pdf, new_pdf)          # 0.2.42: auch reine Änderung der Schreibweise
                    moved = True
                if nur_schreibweise_anders(old_json, new_json) and old_json.exists():
                    umbenennen_sicher(old_json, new_json)        # dieselbe Datei unter Windows: erst umbenennen
                    json_moved = True
                meta["pdf"] = new_pdf_rel
                self._write_meta_and_index(meta, new_json_rel)
            except Exception:
                if json_moved:
                    try:
                        umbenennen_sicher(new_json, old_json)
                    except OSError:
                        pass
                if moved:
                    try:
                        umbenennen_sicher(new_pdf, old_pdf)
                    except OSError:
                        pass
                raise
            if new_json_rel != old_json_rel:
                loeschen_wenn_andere_datei(old_json, new_json)   # bis 0.2.41 hier: „Amazon“ → „AMAZON“ löschte die neue Datei
            return meta

    def set_deleted(self, doc_id, deleted=True):
        with self.lock:
            row = self._row(doc_id)
            meta = self.get(doc_id)
            meta["geloescht"] = bool(deleted)
            meta["geloescht_am"] = now_iso() if deleted else None
            meta["geaendert_am"] = now_iso()
            self._write_meta_and_index(meta, row["json_rel"])
            return meta

    BELEGE_LISTE_MAX = 200      # 1.8.0: je Befund so viele Einträge im Ergebnis, der Rest steht nur als Zahl

    def belege_pruefen(self, progress=None, cancel=None, nachtragen=False):
        """1.8.0: Prüft die PDF jedes Dokuments gegen die in der JSON gespeicherte Prüfsumme (SHA-256) und die Originale gegen
        ihre Prüfsumme. Nur lesend – außer mit `nachtragen=True`: Dokumente ohne Prüfsumme bekommen dann die der jetzigen PDF
        (Stand "nachtrag"; sagt nichts über den Zustand davor). `geaendert_am` bleibt dabei unberührt.
        Ergebnis: Zahlen und je Befund eine Liste (höchstens BELEGE_LISTE_MAX Einträge).
        Befunde: ok, abweichend (Prüfsumme passt nicht), fehlt (PDF nicht da), nicht_lesbar, ohne (keine Prüfsumme),
        original_abweichend, original_fehlt, json_unlesbar."""
        res = {"geprueft": 0, "ok": 0, "nachgetragen": 0, "abgebrochen": False}
        listen = {k: [] for k in ("abweichend", "fehlt", "nicht_lesbar", "ohne_summe", "original_abweichend", "original_fehlt",
                                  "json_unlesbar")}
        zahlen = {k: 0 for k in listen}
        t0 = time.time()

        def merke(art, doc_id, titel="", extra=""):
            zahlen[art] += 1
            if len(listen[art]) < self.BELEGE_LISTE_MAX:
                listen[art].append({"id": doc_id, "titel": titel, "info": extra})

        base = self.root / "dokumente"
        dateien = sorted(f for f in base.rglob("*.json") if not f.name.endswith(LOESCHMARKE_ENDUNG)) if base.exists() else []
        gesamt = len(dateien)
        for k, jp in enumerate(dateien, 1):
            if cancel and cancel():
                res["abgebrochen"] = True
                break
            if progress:
                progress(k, gesamt)
            try:
                meta = self._read_meta(jp)
            except Exception:       # noqa: BLE001 – unlesbare JSON ist ein Befund, kein Abbruch
                merke("json_unlesbar", jp.stem, "", jp.name)
                continue
            doc_id, titel = meta["id"], meta.get("titel") or ""
            res["geprueft"] += 1
            pdf = self.path(meta["pdf"]) if meta.get("pdf") else None
            soll = meta.get("pdf_sha256")
            if pdf is None or not pdf.exists():
                merke("fehlt", doc_id, titel, meta.get("pdf") or "")
            else:
                try:
                    ist = sha256_file(pdf)
                except OSError as e:
                    merke("nicht_lesbar", doc_id, titel, str(e))
                    ist = None
                if ist is not None:
                    if not soll:
                        if nachtragen:
                            with self.lock:
                                frisch = self._read_meta(jp)
                                if not frisch.get("pdf_sha256") and frisch.get("pdf") == meta.get("pdf"):
                                    frisch["pdf_sha256"], frisch["pdf_sha256_stand"] = ist, "nachtrag"
                                    self._write_meta_and_index(frisch, jp.relative_to(self.root).as_posix())
                                    res["nachgetragen"] += 1
                        else:
                            merke("ohne_summe", doc_id, titel)
                    elif ist == soll:
                        res["ok"] += 1
                    else:
                        merke("abweichend", doc_id, titel, meta.get("pdf_sha256_stand") or "")
            for o in meta.get("originale") or []:
                if not (isinstance(o, dict) and o.get("sha256") and o.get("datei")):
                    continue
                op = self.path(o["datei"])
                if not op.exists():
                    merke("original_fehlt", doc_id, titel, o["datei"])
                else:
                    try:
                        if sha256_file(op) != o["sha256"]:
                            merke("original_abweichend", doc_id, titel, o["datei"])
                    except OSError:
                        merke("original_abweichend", doc_id, titel, o["datei"])
        res["anzahl"] = zahlen
        res["listen"] = listen
        res["gesamt"] = gesamt
        res["dauer_s"] = round(time.time() - t0, 1)
        return res

    def purge(self, doc_id):
        """Endgültig löschen: PDF und Originale werden entfernt, eine schlanke
        Löschmarke (ohne Text) bleibt für den späteren Abgleich zwischen Rechnern."""
        with self.lock:
            row = self._row(doc_id)
            meta = self.get(doc_id)
            if not meta["geloescht"]:
                raise ArchiveError(SP.t('pk.197'))
            for rel in [meta["pdf"]] + [o.get("datei") for o in meta["originale"] if isinstance(o, dict)]:
                if rel:
                    try:
                        self.path(rel).unlink()
                    except FileNotFoundError:
                        pass
            self.versionen_entfernen(doc_id)            # 0.14.0: frühere Stände gehören zum Dokument
            tomb = {"format": FORMAT_VERSION, "id": doc_id, "geloescht": True, "endgueltig": True,
                    "geloescht_am": now_iso(), "geaendert_am": now_iso()}
            jp = self.path(row["json_rel"])
            year = Path(row["json_rel"]).parent.as_posix()
            tomb_rel = f"{year}/{doc_id}.geloescht.json"
            write_json_atomic(self.path(tomb_rel), tomb)
            if self.path(tomb_rel) != jp:
                try:
                    jp.unlink()
                except OSError:
                    pass
            con = self._db()
            try:
                self._drop_from_index(con, doc_id)
                con.commit()
            finally:
                con.close()

    def bulk_update(self, ids, *, add_tags=(), remove_tags=(), korrespondent=None, typ=None, felder=None,
                    pruefen=None, faellig_erledigt=None):
        done, errors = 0, []
        for i in ids:
            try:
                meta = self.get(i)
                ch = {}
                if add_tags or remove_tags:
                    rm = {t.casefold() for t in remove_tags}
                    tags = [t for t in meta["tags"] if t.casefold() not in rm]
                    have = {t.casefold() for t in tags}
                    for t in add_tags:
                        if t.casefold() not in have:
                            tags.append(t)
                            have.add(t.casefold())
                    ch["tags"] = tags
                if korrespondent is not None:
                    ch["korrespondent"] = korrespondent
                if typ is not None:
                    ch["typ"] = typ
                if felder:
                    ch["felder"] = felder
                if pruefen is not None:
                    ch["pruefen"] = bool(pruefen)
                if faellig_erledigt is not None:
                    ch["faellig_erledigt"] = bool(faellig_erledigt)
                self.update_meta(i, ch)
                done += 1
            except ArchiveError as e:
                errors.append(f"{i}: {e}")
        return {"geaendert": done, "fehler": errors}

    def apply_rules(self, ids):
        """Füllt leere Felder anhand der Regeln und (ab 0.2.40) des Gelernten (überschreibt nie Vorhandenes)."""
        rules = self.load_rules()
        done = 0
        for i in ids:
            try:
                meta = self.get(i)
                dn = Path(meta["originale"][0]["name"]).name if meta["originale"] else ""
                sug = rules.suggest(meta["text"], dn, quelle=meta.get("quelle") or "")
                ch, auto_typ, auto_korr = {}, False, False
                if not meta["korrespondent"] and sug["korrespondent"]:
                    ch["korrespondent"] = sug["korrespondent"]
                elif not meta["korrespondent"]:                 # 0.2.43: Name/Kennzeichen
                    ke = self.korr_entscheiden(meta["text"], dn, meta.get("titel") or "")
                    if ke["sicher"]:
                        ch["korrespondent"] = ke["korrespondent"]
                        auto_korr = True
                if not meta["typ"]:
                    ent = self.typ_entscheiden(meta["text"], dn, sug["typ"])
                    if ent["typ"]:
                        ch["typ"] = ent["typ"]
                        auto_typ = True
                new_tags = [t for t in sug["tags"] if t.casefold() not in {x.casefold() for x in meta["tags"]}]
                if new_tags:
                    ch["tags"] = meta["tags"] + new_tags
                neue_regeln = [n for n in sug["regeln"] if n not in (meta.get("regeln_treffer") or [])]
                if ch:
                    self.update_meta(i, ch, typ_marke="auto" if auto_typ else "behalten",
                                     korr_marke="auto" if auto_korr else "behalten",
                                     tags_auto_neu=new_tags, regeln_neu=neue_regeln)
                    done += 1
            except ArchiveError:
                continue
        return done

    def merge_documents(self, ids, titel="", alte_in_papierkorb=True, progress=None):
        """Fügt vorhandene Dokumente (in der angegebenen Reihenfolge) zu einem neuen Dokument zusammen.
        Die Ursprungsdokumente kommen (Standard) in den Papierkorb und bleiben wiederherstellbar."""
        ids = list(dict.fromkeys(ids))
        if len(ids) < 2:
            raise ArchiveError(SP.t('pk.198'))
        metas = [self.get(i) for i in ids]
        if any(m.get("geloescht") for m in metas):
            raise ArchiveError(SP.t('pk.199'))
        pdfs = [self.pdf_path(i) for i in ids]
        originals = []
        for i, m in zip(ids, metas):
            eintraege = [o for o in (m.get("originale") or []) if isinstance(o, dict) and o.get("datei")]
            mail_doc = isinstance(m.get("herkunft"), dict) and m["herkunft"].get("art") == "E-Mail"
            for (name, p), o in zip(self.original_paths(i), eintraege):
                if not Path(p).exists():
                    raise ArchiveError(SP.t('pk.200', i=i))
                originals.append((p, name, o.get("quell_pfad") or "",
                                  {"aus_mail": bool(o.get("aus_mail") or mail_doc)}))
        work = self._workdir()
        try:
            if progress:
                progress(SP.t('kn.merge.progress', n=len(ids)))
            out = Path(work) / "ergebnis.pdf"
            pages = concat_pdfs(pdfs, out)
            res = PdfResult(out, clean_text("\n\n".join(m.get("text", "") for m in metas if m.get("text"))), pages,
                            _combine_ocr_state([m.get("ocr") for m in metas]),
                            next((m.get("ocr_sprache") for m in metas if m.get("ocr_sprache")), ""))
            first = metas[0]
            hers = [m.get("herkunft") if isinstance(m.get("herkunft"), dict) else {} for m in metas]
            mail_h = next((h for h in hers if h.get("mail_rolle") == "mail"), None)
            if mail_h and all(h.get("mail_gruppe") == mail_h.get("mail_gruppe") for h in hers):
                # 1.2.0: Mail und ihre Anhänge – das neue Dokument bleibt als E-Mail erkennbar (Absender, Betreff) ohne Gruppenrolle;
                # Typ und Korrespondent: der erste vorhandene Wert (die Mail hat oft keinen Typ, der Anhang schon)
                herkunft_neu = {k: v for k, v in mail_h.items() if k not in ("mail_rolle", "mail_id", "anhang_ids", "mail_gruppe")}
                typ_q = next((m for m in metas if m.get("typ")), first)
                korr_q = next((m for m in metas if m.get("korrespondent")), first)
            else:
                herkunft_neu = None
                typ_q = korr_q = first
            tags = normalize_tags([t for m in metas for t in m.get("tags", [])])
            seed = {"datum": first.get("datum", ""), "datum_quelle": first.get("datum_quelle", ""),
                    "titel": (titel or "").strip() or first.get("titel", ""),
                    "korrespondent": korr_q.get("korrespondent", ""), "typ": typ_q.get("typ", ""),
                    "typ_auto": bool(typ_q.get("typ_auto")), "korr_auto": bool(korr_q.get("korr_auto")),
                    "tags": tags, "quelle": "Zusammengefügt", "herkunft": herkunft_neu,
                    "tags_auto": [t for m in metas for t in (m.get("tags_auto") or [])],     # 0.12.0: _normalize behält nur Tags des neuen Dokuments
                    "regeln_treffer": [n for m in metas for n in (m.get("regeln_treffer") or [])],
                    "pruefen": any(m.get("pruefen") for m in metas),
                    "felder": {k: v for m in reversed(metas) for k, v in (m.get("felder") or {}).items()}}
            # „Fälligkeit erledigt“ folgt dem Ursprungsdokument, dessen Fälligkeit übernommen wird (erster vorhandener Wert)
            ff = self.faelligkeitsfeld()
            quelle_ff = next((m for m in metas if ff and (m.get("felder") or {}).get(ff)), None)
            seed["faellig_erledigt"] = bool(quelle_ff and quelle_ff.get("faellig_erledigt"))
            meta = self._commit_new(res, originals, seed)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        # Seitenfolge: Quellen, deren Seiten umsortiert waren, behalten ihre Reihenfolge auch beim Neuaufbau
        sf, rot, off = [], {}, 0
        for m in metas:
            f, r, nat = self._natur(m, int(m.get("seiten") or 0))
            sf += [off + x for x in f]
            rot.update({off + k: v for k, v in r.items()})
            off += nat
        if len(sf) == int(meta.get("seiten") or 0):
            with self.lock:
                m2 = self.get(meta["id"])
                self._natur_setzen(m2, sf, rot, off)
                if m2 != meta:
                    self._write_meta_and_index(m2, self._row(meta["id"])["json_rel"])
        note = SP.t_in(self.ordnersprache, 'kn.merge.notiz', liste=", ".join(f"{m.get('titel') or m['id']} ({m['id']})" for m in metas))
        try:
            meta = self.update_meta(meta["id"], {"notiz": note})
        except ArchiveError:
            pass
        if alte_in_papierkorb:
            for i in ids:
                self.set_deleted(i, True)
        return meta

    def reread_tags(self, ids):
        """Liest Tags erneut aus den gespeicherten Originaldateien und ergänzt sie (nie Entfernen).
        Rückgabe: Anzahl geänderter Dokumente."""
        done = 0
        for i in ids:
            try:
                meta = self.get(i)
                found = []
                for _, p in self.original_paths(i):
                    if Path(p).exists():
                        found += read_embedded_tags(p)
                have = {t.casefold() for t in meta["tags"]}
                new = [t for t in normalize_tags(found) if t.casefold() not in have]
                if new:
                    self.update_meta(i, {"tags": (meta["tags"] + new)[:MAX_TAGS]})
                    done += 1
            except ArchiveError:
                continue
        return done

    def tag_suggestions(self, doc_id, n=10):
        """Tag-Vorschläge aus dem erkannten Text (nichts wird gespeichert)."""
        meta = self.get(doc_id)
        con = self._db()
        try:
            n_docs = con.execute("SELECT count(*) FROM docs WHERE geloescht=0").fetchone()[0]
            bekannt = [r[0] for r in con.execute(
                "SELECT tag FROM doc_tags GROUP BY tag ORDER BY count(*) DESC LIMIT 300")]

            def df(word):
                q = '"' + word.replace('"', '""') + '"'
                return con.execute("SELECT count(*) FROM fts WHERE fts MATCH ?", ("text : " + q,)).fetchone()[0]
            res = suggest_tags(meta.get("text", ""), meta["tags"], bekannt, n, df, n_docs)
        finally:
            con.close()
        themen = self.load_themen()
        th = {t.casefold() for t in themen}
        have = {t.casefold() for t in meta["tags"]}
        for v in res:
            v["thema"] = v["tag"].casefold() in th
        # Themen, deren Wörter im Text vorkommen (z. B. „Heizung & Energie“ bei „Heizung“)
        hay = _fold(meta.get("text", ""))
        treffer = []
        for t in themen:
            if t.casefold() in have or any(v["tag"].casefold() == t.casefold() for v in res):
                continue
            woerter = [w for w in re.split(r"[\s&/,+-]+", t) if len(w) >= 4]
            k = sum(len(re.findall(r"(?<!\w)" + re.escape(_fold(w)), hay)) for w in woerter)
            if k:
                treffer.append({"tag": t, "anzahl": k, "bekannt": True, "thema": True})
        treffer.sort(key=lambda v: -v["anzahl"])
        res = treffer + sorted(res, key=lambda v: (not v["thema"], not v["bekannt"]))
        return {"vorschlaege": res, "hat_text": len((meta.get("text") or "").strip()) >= 40,
                "themen_aktiv": bool(themen)}

    def tag_report(self, doc_id):
        """Diagnose für „Tags aus Datei“: Metadaten jeder Originaldatei und was daraus als Tag gelesen würde."""
        meta = self.get(doc_id)
        have = {t.casefold() for t in meta["tags"]}
        files = []
        for name, p in self.original_paths(doc_id):
            r = inspect_metadata(p)
            r["name"] = name or r["name"]
            r["neu"] = [t for t in r["tags"] if t.casefold() not in have]
            files.append(r)
        return {"dateien": files, "vorhanden": list(meta["tags"])}

    def reocr(self, doc_id, progress=None, cancel=None, hinweise=None):
        """Texterkennung für ein Dokument (erneut) ausführen; eigene Angaben bleiben.
        0.2.41: erkennt wirklich neu – eine vorhandene Textebene in der PDF wird nicht mehr einfach übernommen
        (sie bleibt nur auf Seiten, auf denen sie nachweislich besser ist). Ein automatisch vergebener Titel, der aus
        Zeichensalat stammte, wird durch einen Titel aus dem neuen Text ersetzt.
        hinweise: optionale Liste, an die Meldungen für den Auftrag angehängt werden."""
        with self.lock:
            meta = self.get(doc_id)
        srcs = [(n, p) for n, p in self.original_paths(doc_id)]
        if not srcs or not all(p.exists() for _, p in srcs):
            raise ArchiveError(SP.t('pk.201'))
        if not (self.ocr and self.ocr.pick_lang()):
            raise ArchiveError(SP.t('pk.202'))
        work = self._workdir()
        try:
            paths = [p for _, p in srcs]
            exts = {p.suffix.lower() for p in paths}
            if exts & (OFFICE_EXT | TEXT_EXT | {".eml", ".msg"}):         # 0.3.0: vor dem PDF-Fall (zusammengefügte Dokumente)
                raise ArchiveError(SP.t('pk.203', w=SP.t('kn.dok_enthaelt_datei') if len(paths) > 1 else '.'))
            if len(paths) == 1 and exts == {".pdf"}:
                res = make_pdf_from_pdf(paths[0], self.ocr, work, self.render_dpi, progress, cancel, erzwingen=True)
            elif ".pdf" in exts:
                # mehrere Originale mit PDF (z. B. zusammengefügt): alle Teile in Reihenfolge
                res = make_pdf_merged(paths, self.ocr, work, self.render_dpi, progress, cancel, erzwingen=True)
            else:
                res = make_pdf_from_images(paths, self.ocr, work, progress, cancel)
            with self.lock:
                meta = self.get(doc_id)
                vorher_meta = copy.deepcopy(meta)               # 0.14.1 (F3): Stand vor der Texterkennung als Version
                alt_text = meta.get("text") or ""
                ergebnis, text, seiten = res.pdf, res.text, res.pages
                if isinstance(meta.get("seitenfolge"), list) or meta.get("seitendrehung"):
                    sf, rot, nat = self._natur(meta, len(meta.get("seitenfolge") or []) or res.pages)
                    if nat == res.pages and all(0 <= x < res.pages for x in sf):
                        ergebnis = Path(work) / "geordnet.pdf"        # eigene Seitenauswahl/-drehung beibehalten
                        pdf_seiten_auswahl(res.pdf, [(x, rot.get(x, 0)) for x in sf], ergebnis)
                        seiten = len(sf)
                        if len(sf) < res.pages:
                            text = pdf_text(ergebnis)
                    else:
                        for k in ("seitenfolge", "seitendrehung", "seiten_natur"):
                            meta.pop(k, None)
                        log(f"{doc_id}: Seitenangaben passen nicht zur neu erzeugten PDF – verworfen")
                        if hinweise is not None:             # 0.14.1 (F3): bis 0.14.0 nur im Protokoll
                            hinweise.append(SP.t('kn.reocr.seitenbearbeitung'))
                vorher_pdf = self._pdf_vor_ersetzen(meta, work)
                copy_atomic(ergebnis, self.path(meta["pdf"]))
                meta.pop("pdfa", None)                       # 0.9.0: die PDF ist neu erzeugt – nicht mehr PDF/A
                meta["text"], meta["seiten"] = text, seiten
                meta["ocr"], meta["ocr_sprache"] = res.ocr, res.lang
                stem = Path(srcs[0][0] or srcs[0][1].name).stem
                neuer_titel = guess_title(stem, text)
                automatisch = {_guess_title_alt(stem, alt_text), guess_title(stem, alt_text)}   # bis 0.2.40 / ab 0.2.41
                if (neuer_titel != meta.get("titel") and neuer_titel != "Dokument"
                        and (not titel_brauchbar(meta.get("titel") or "") or meta.get("titel") in automatisch)):
                    if hinweise is not None:
                        hinweise.append(f"Titel „{meta.get('titel') or ''}“ → „{neuer_titel}“.")
                    meta["titel"] = neuer_titel
                meta["geaendert_am"] = now_iso()
                pdf_pruefsumme_setzen(meta, self.path(meta["pdf"]), "geaendert")
                self._write_meta_and_index(meta, self._row(doc_id)["json_rel"])
                self._version_festhalten(doc_id, SP.t_in(self.ordnersprache, 'pj.reocr'), vorher_meta, meta, vorher_pdf)
            if hinweise is not None:
                hinweise.extend(res.warnings or [])
            self.apply_rules([doc_id])
            return self.get(doc_id)
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def pdfa_dokument(self, doc_id, progress=None, cancel=None):
        """0.9.0: Die Archiv-PDF eines Dokuments mit Ghostscript in PDF/A-2b umwandeln. Das Original (Ordner „originale“)
        und alle Angaben bleiben; die Archiv-PDF wird nur ersetzt, wenn die Prüfungen in pdfa_umwandeln bestehen.
        Rückgabe {"meta": …, "vorher": Bytes, "nachher": Bytes} oder {"meta": …, "schon": True}."""
        with self.lock:
            meta = self.get(doc_id)
        if meta.get("pdfa"):
            return {"meta": meta, "schon": True}
        gs = find_ghostscript(self.gs_pfad)
        if not gs:
            raise ArchiveError(SP.t('pk.204'))
        quelle = self.path(meta["pdf"])
        if not quelle.exists():
            raise ArchiveError(SP.t('pk.205'))
        if pdfa_hindernis(quelle) == SP.t('kn.pdf.anhaenge'):       # 1.5.0: bewusst unverändert (E-Rechnung) – kein Fehler
            return {"meta": meta, "uebersprungen": SP.t('kn.pdf.anhaenge')}
        stand = (meta["pdf"], quelle.stat().st_mtime_ns, quelle.stat().st_size)
        work = self._workdir()
        try:
            if progress:
                progress(SP.t('kn.pdfa.progress'))
            ziel = Path(work) / "ergebnis.pdf"
            try:
                info = pdfa_umwandeln(quelle, ziel, gs, Path(work) / "pdfa", cancel)
            except ImportProblem as e:
                raise ArchiveError(str(e))
            with self.lock:
                meta = self.get(doc_id)
                jetzt = self.path(meta["pdf"])
                if (meta["pdf"], jetzt.stat().st_mtime_ns, jetzt.stat().st_size) != stand or meta.get("pdfa"):
                    raise ArchiveError(SP.t('pk.206'))
                vorher_meta = copy.deepcopy(meta)
                vorher_pdf = self._pdf_vor_ersetzen(meta, work)     # 0.14.1 (F3): PDF vor der Umwandlung als Version
                copy_atomic(ziel, self.path(meta["pdf"]))
                meta["pdfa"] = info["stufe"]
                meta["geaendert_am"] = now_iso()
                pdf_pruefsumme_setzen(meta, self.path(meta["pdf"]), "geaendert")
                self._write_meta_and_index(meta, self._row(doc_id)["json_rel"])
                self._version_festhalten(doc_id, SP.t_in(self.ordnersprache, 'pj.pdfa'), vorher_meta, meta, vorher_pdf)
            return {"meta": self.get(doc_id), "vorher": info["vorher"], "nachher": info["nachher"]}
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def textqualitaet_pruefen(self, progress=None):
        """0.2.41: Dokumente suchen, deren Text aus einer schlechten Scanner-Textebene stammt (Tesseract lief beim
        Import nicht, weil die PDF schon „Text“ enthielt). Nur lesend.
        bewertung: 'unbrauchbar' (überwiegend Zeichensalat) oder 'maessig' (Scan-Seite, Text spürbar fehlerhaft –
        Tesseract liest solche Scans erfahrungsgemäß besser). Office-, Text- und E-Mail-Dokumente zählen nicht mit
        (ihr Text kommt direkt aus der Datei)."""
        con = self._db()
        try:
            rows = con.execute("SELECT d.id, d.titel, d.datum, d.seiten, d.pdf_rel, f.text FROM docs d "
                               "JOIN fts f ON f.id = d.id WHERE d.geloescht = 0 AND d.ocr = 'vorhanden'").fetchall()
        finally:
            con.close()
        nicht_ocr = OFFICE_EXT | TEXT_EXT | {".eml", ".msg"}
        treffer = []
        for k, r in enumerate(rows, 1):
            if progress and k % 20 == 0:
                progress(SP.t('kn.pruef.progress', k=k, n=len(rows)))
            q, n = text_qualitaet(r["text"] or "")
            if n < TEXTQ_MIN_ZEICHEN or q >= TEXTQ_SCAN:
                continue
            try:
                meta = self.get(r["id"])
            except ArchiveError:
                continue
            namen = [str(o.get("name") or o.get("datei") or "") for o in meta.get("originale") or [] if isinstance(o, dict)]
            if not namen or all(Path(x).suffix.lower() in nicht_ocr for x in namen):
                continue
            if q < TEXTQ_UNBRAUCHBAR:
                bewertung = "unbrauchbar"
            else:
                if not self._ist_scan(r["pdf_rel"]):
                    continue
                bewertung = "maessig"
            treffer.append({"id": r["id"], "titel": r["titel"], "datum": r["datum"], "seiten": r["seiten"],
                            "qualitaet": round(q, 3), "bewertung": bewertung, "original": namen[0]})
        treffer.sort(key=lambda x: (x["qualitaet"], x["datum"] or ""))
        return {"dokumente": treffer, "geprueft": len(rows),
                "tesseract": bool(self.ocr and self.ocr.pick_lang()),
                "grenzen": {"unbrauchbar": TEXTQ_UNBRAUCHBAR, "maessig": TEXTQ_SCAN}}

    def _ist_scan(self, pdf_rel, seiten=3):
        """True, wenn eine der ersten Seiten der Archiv-PDF ein ganzseitiges Bild ist (gescannte Seite)."""
        try:
            import pypdfium2 as pdfium
            d = pdfium.PdfDocument(str(self.path(pdf_rel)))
        except Exception:
            return False
        try:
            for i in range(min(len(d), seiten)):
                page = d[i]
                try:
                    if _seite_bildanteil(page) >= SCAN_BILDANTEIL:
                        return True
                finally:
                    page.close()
            return False
        finally:
            d.close()

    def stats(self):
        f = self.facets()
        return {"gesamt": f["gesamt"], "papierkorb": f["papierkorb"], "ohne_text": f["ohne_text"]}
