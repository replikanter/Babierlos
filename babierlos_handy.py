# SPDX-License-Identifier: GPL-3.0-or-later
"""babierlos_handy.py - Kern der Handy-Übergabe von Babierlos (1.11.0, Stufe 1).

Reine Logik ohne Netzwerk: Sitzung mit Zufallsmarke, Prüfung des Dateityps nach Inhalt (Fotos, PDF, E-Mail-Dateien .eml), Grenzen, Dateinamen vom
Server, Zusammensetzen mehrerer Fotos zu einer PDF. Der Zuhörer (HTTPS), der QR-Code und die Oberfläche folgen in
späteren Stufen und rufen nur diese Funktionen auf.

Grundsätze (Entwurf Bedrohungslage, 21.12.2026):
  * Der Name einer Datei kommt nie vom Handy, sondern vom Server (Sitzungskennung + Zähler).
  * Der Typ wird am Inhalt erkannt (JPEG, PNG, HEIC, PDF, .eml), nicht am Namen.
  * Empfangenes liegt zuerst in einem Zwischenordner außerhalb des Eingangsordners und gelangt erst bei "fertig" hinein.
  * Fehlversuche mit falscher Marke sperren die Sitzung.

Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
"""

from __future__ import annotations

import io
import ipaddress
import re
import secrets
import shutil
import tempfile
import threading
import time
from collections import namedtuple
from pathlib import Path

DAUER_S = 900                    # Lebensdauer einer Sitzung (15 Minuten); jede Aktivität (Seite geöffnet, Datei angekommen) startet sie neu
MAX_DATEIEN = 30                 # Dateien je Sitzung
MAX_DATEI = 25_000_000           # Bytes je Datei
MAX_GESAMT = 150_000_000         # Bytes je Sitzung
MAX_PIXEL = 50_000_000           # je Bild (der Import erlaubt bis 400 Mio.; für Uploads aus dem Netz deutlich weniger)
MAX_FEHL = 5                     # falsche Marken, danach ist die Sitzung gesperrt

Ergebnis = namedtuple("Ergebnis", "code name")

# Marken im ftyp-Kasten, die Handys für Fotos schreiben (HEIC/HEIF).
_HEIC_MARKEN = {b"heic", b"heix", b"heim", b"heis", b"hevc", b"hevx", b"hevm", b"hevs", b"mif1", b"msf1"}

_PRIVAT = tuple(ipaddress.ip_network(n) for n in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16", "127.0.0.0/8",
    "::1/128", "fe80::/10", "fc00::/7"))


_EML_KOPF = re.compile(r"^[A-Za-z][A-Za-z0-9-]{0,40}:")
_EML_KERN = {"from", "to", "subject", "date", "message-id", "received", "mime-version", "return-path", "delivered-to"}


def _ist_eml(daten: bytes) -> bool:
    """Sieht der Anfang aus wie eine E-Mail-Datei (RFC 5322)? Reiner Text ohne NUL-Bytes, danach Kopfzeilen („Name: Wert“,
    Fortsetzungszeilen mit Leerraum) bis zur ersten Leerzeile, mindestens zwei, darunter eine übliche (From, To, Subject, Date,
    Message-ID, Received, MIME-Version, Return-Path, Delivered-To). Geprüft werden nur die ersten 16 KB."""
    kopf = bytes(daten[:16384])
    if not kopf or b"\x00" in kopf:
        return False
    text = kopf.decode("latin-1")
    zeilen = []
    for z in text.replace("\r\n", "\n").split("\n"):
        if z == "":
            break
        zeilen.append(z)
    if len(zeilen) < 2 or not _EML_KOPF.match(zeilen[0]):
        return False
    namen = set()
    for z in zeilen:
        if z[0] in " \t":
            continue
        if not _EML_KOPF.match(z):
            return False
        namen.add(z.split(":", 1)[0].strip().lower())
    return len(namen) >= 2 and bool(namen & _EML_KERN)


def erkenne_typ(daten: bytes) -> str | None:
    """Erkennt den Typ am Inhalt: 'jpeg', 'png', 'heic', 'pdf', 'eml' (E-Mail-Datei) oder None."""
    if not isinstance(daten, (bytes, bytearray)):
        return None
    kopf = bytes(daten[:16])
    if kopf.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if kopf.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if kopf.startswith(b"%PDF-"):
        return "pdf"
    if kopf[4:8] == b"ftyp" and kopf[8:12] in _HEIC_MARKEN:
        return "heic"
    if _ist_eml(daten):
        return "eml"
    return None


def ist_privat(adresse) -> bool:
    """True nur für Adressen aus privaten Netzbereichen (auch IPv4 in IPv6). Alles andere und Unsinn: False."""
    if not isinstance(adresse, str) or not adresse or "/" in adresse:
        return False
    try:
        ip = ipaddress.ip_address(adresse.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return any(ip.version == n.version and ip in n for n in _PRIVAT)


def _bildgroesse(daten: bytes, typ: str):
    """(Breite, Höhe) aus dem Kopf des Bildes oder None, wenn es kein lesbares Bild des erwarteten Formats ist.
    'heic_fehlt', wenn pi-heif nicht vorhanden ist."""
    try:
        from PIL import Image
    except ImportError:
        return None
    formate = {"jpeg": ["JPEG", "MPO"], "png": ["PNG"], "heic": ["HEIF"]}[typ]
    if typ == "heic":
        import babierlos_kern as K
        if not K._register_heif():
            return "heic_fehlt"
    try:
        with Image.open(io.BytesIO(daten), formats=formate) as im:
            return im.size
    except Exception:
        return None


class Sitzung:
    """Eine Übergabe-Sitzung: Marke, Grenzen, Zwischenordner. Thread-sicher (mehrere Uploads gleichzeitig)."""

    def __init__(self, basis, *, dauer_s=DAUER_S, max_dateien=MAX_DATEIEN, max_datei=MAX_DATEI, max_gesamt=MAX_GESAMT,
                 max_pixel=MAX_PIXEL, max_fehl=MAX_FEHL, uhr=time.monotonic):
        self.basis = Path(basis)
        self.marke = secrets.token_urlsafe(24)            # 192 Bit
        self.kennung = secrets.token_hex(8)
        self._dauer, self._uhr, self._start = dauer_s, uhr, uhr()
        self._max_dateien, self._max_datei, self._max_gesamt = max_dateien, max_datei, max_gesamt
        self._max_pixel, self._max_fehl = max_pixel, max_fehl
        self._lock = threading.Lock()
        self._abschluss = threading.Lock()       # hält beenden() an, solange fertig() noch Dateien im Zwischenordner braucht
        self._dateien: list[tuple[Path, str]] = []
        self._bytes = 0
        self._beendet = False
        self.fehlversuche = 0
        self.fehler = ""                                   # Text, wenn die Fotos nicht zu einer PDF wurden (dann einzeln abgelegt)
        self.zwischenordner = Path(tempfile.mkdtemp(prefix="babierlos_handy_"))

    # --- Zustand ---
    def _abgelaufen(self) -> bool:
        return self._beendet or (self._uhr() - self._start) >= self._dauer

    @property
    def offen(self) -> bool:
        return not self._abgelaufen() and self.fehlversuche < self._max_fehl

    def belebe(self) -> None:
        """Aktivität (Seite mit gültigem Code geöffnet, Datei angenommen): die Restzeit beginnt wieder voll (Wunsch des Nutzers,
        21.12.2026: beim ersten Mal lief die Zeit ab, bevor er senden konnte). Eine beendete Sitzung bleibt beendet."""
        if not self._abgelaufen():
            self._start = self._uhr()

    def verbleibend(self) -> int:
        """Restzeit der Sitzung in Sekunden (abgerundet, 0 wenn vorbei oder beendet)."""
        if self._beendet:
            return 0
        return max(0, int(self._dauer - (self._uhr() - self._start)))

    @property
    def zaehler(self) -> int:
        return len(self._dateien)

    def _marke_pruefen(self, marke) -> str:
        """Ohne Sperre aufgerufen; gibt 'ok', 'abgelaufen', 'gesperrt' oder 'falsch' zurück."""
        if self._abgelaufen():
            return "abgelaufen"
        if self.fehlversuche >= self._max_fehl:
            return "gesperrt"
        if isinstance(marke, str) and marke and secrets.compare_digest(marke.encode(), self.marke.encode()):
            return "ok"
        self.fehlversuche += 1
        return "falsch"

    def pruefe_marke(self, marke) -> str:
        with self._lock:
            return self._marke_pruefen(marke)

    # --- Annahme ---
    def annehmen(self, daten: bytes, marke) -> Ergebnis:
        """Prüft Marke, Größe, Typ und Pixel und legt die Datei im Zwischenordner ab.
        Codes: ok, marke, abgelaufen, gesperrt, leer, zu_gross, zu_viele, gesamt_zu_gross, typ, pixel, heic_fehlt."""
        with self._lock:
            st = self._marke_pruefen(marke)
            if st != "ok":
                return Ergebnis("marke" if st == "falsch" else st, None)
            if not daten:
                return Ergebnis("leer", None)
            if len(daten) > self._max_datei:
                return Ergebnis("zu_gross", None)
            if len(self._dateien) >= self._max_dateien:
                return Ergebnis("zu_viele", None)
            if self._bytes + len(daten) > self._max_gesamt:
                return Ergebnis("gesamt_zu_gross", None)
            typ = erkenne_typ(daten)
            if typ is None:
                return Ergebnis("typ", None)
            if typ not in ("pdf", "eml"):
                groesse = _bildgroesse(daten, typ)
                if groesse == "heic_fehlt":
                    return Ergebnis("heic_fehlt", None)
                if groesse is None:
                    return Ergebnis("typ", None)
                if groesse[0] * groesse[1] > self._max_pixel:
                    return Ergebnis("pixel", None)
            nr = len(self._dateien) + 1
            name = f"{self.kennung}_{nr:03d}.{'jpg' if typ == 'jpeg' else typ}"
            pfad = self.zwischenordner / name
            pfad.write_bytes(daten)
            self._dateien.append((pfad, typ))
            self._bytes += len(daten)
            self.belebe()
            return Ergebnis("ok", name)

    # --- Abschluss ---
    def fertig(self) -> list[Path]:
        """Setzt alle Fotos zu EINER PDF zusammen; PDFs bleiben eigene Dokumente. Legt die Ergebnisse im Ordner
        'basis' ab, räumt den Zwischenordner auf und schließt die Sitzung. Ein zweiter Aufruf liefert []."""
        with self._abschluss:
            return self._fertig_im_abschluss()

    def _fertig_im_abschluss(self) -> list[Path]:
        with self._lock:
            if self._beendet:
                return []
            dateien = list(self._dateien)
            self._beendet = True
        ergebnis: list[Path] = []
        try:
            if dateien:
                self.basis.mkdir(parents=True, exist_ok=True)
                fotos = [p for p, t in dateien if t not in ("pdf", "eml")]
                pdfs = [p for p, t in dateien if t == "pdf"]
                mails = [p for p, t in dateien if t == "eml"]
                if fotos:
                    try:
                        ergebnis.append(self._fotos_zu_pdf(fotos))
                    except Exception as e:                       # Fotos nie verlieren: dann einzeln ablegen, der Import nimmt sie
                        self.fehler = f"{type(e).__name__}: {e}"[:300]
                        for i, p in enumerate(fotos, 1):
                            ziel = self.basis / f"Handy_{self.kennung}_foto{i}{p.suffix}"
                            shutil.move(str(p), str(ziel))
                            ergebnis.append(ziel)
                for i, p in enumerate(pdfs, 1):
                    ziel = self.basis / f"Handy_{self.kennung}_pdf{i}.pdf"
                    shutil.move(str(p), str(ziel))
                    ergebnis.append(ziel)
                for i, p in enumerate(mails, 1):                     # jede Mail bleibt eine eigene Datei (der Import macht daraus je ein Dokument)
                    ziel = self.basis / f"Handy_{self.kennung}_eml{i}.eml"
                    shutil.move(str(p), str(ziel))
                    ergebnis.append(ziel)
        finally:
            shutil.rmtree(self.zwischenordner, ignore_errors=True)
        return ergebnis

    def _fotos_zu_pdf(self, fotos) -> Path:
        import babierlos_kern as K
        arbeit = self.zwischenordner / "pdf"
        arbeit.mkdir(exist_ok=True)
        seiten, n = [], 0
        for foto in fotos:
            for bild in K._iter_image_frames(foto):
                n += 1
                name, dpi = K._prepare_page(bild, arbeit, n)
                seiten.append(K._image_pdf_without_ocr(arbeit, name, dpi, n))
        fertig = self.zwischenordner / f"Handy_{self.kennung}.pdf"
        K._merge_pdfs(seiten, fertig)
        ziel = self.basis / fertig.name
        shutil.move(str(fertig), str(ziel))
        return ziel

    def beenden(self):
        """Schließt die Sitzung und löscht den Zwischenordner (auch ohne 'fertig'). Läuft gerade fertig(), wird erst
        dessen Ende abgewartet: Sonst löschte das Beenden die Fotos, während sie noch zur PDF werden (Fund im Protokoll
        des Nutzers, 21.12.2026: 2 Dateien angenommen, nach „Fertig“ 0 im Eingangsordner, FileNotFoundError)."""
        with self._lock:
            self._beendet = True
        with self._abschluss:
            shutil.rmtree(self.zwischenordner, ignore_errors=True)
