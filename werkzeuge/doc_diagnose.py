# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Babierlos – Word-Diagnose (gehört zu v1.14.1)
Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic) · Copyright © 2026
Haftungsausschluss: Benutzung auf eigene Gefahr, ohne jede Gewähr oder Haftung.

Zeigt NUR den inneren Aufbau einer .doc-Datei (Version, Größen, Feldtypen) – KEINEN Text, keine Namen,
keine Inhalte. Die Datei wird nur gelesen, nie verändert. Die Ausgabe kann gefahrlos weitergegeben werden.
Aufruf: Datei auf doc_diagnose.bat ziehen oder:  py doc_diagnose.py "Brief.doc"
"""
import struct
import sys
from pathlib import Path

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


WORD_VERSION = {101: "Word 6", 104: "Word 95", 105: "Word 95", 193: "Word 97", 217: "Word 2000",
                257: "Word 2002", 268: "Word 2003", 274: "Word 2007", 275: "Word 2007 (SP)"}
FELDTYP = {0x1F: "DATE (Datum)", 0x20: "TIME (Uhrzeit)", 0x15: "CREATEDATE", 0x16: "SAVEDATE",
           0x17: "PRINTDATE", 0x21: "PAGE (Seitenzahl)", 0x37: "neutral (schon entschärft)"}
TABELLEN = {16: "Haupttext", 17: "Kopf-/Fußzeilen", 18: "Fußnoten", 19: "Kommentare", 48: "Endnoten",
            57: "Textfelder", 59: "Textfelder in Kopf-/Fußzeilen"}


def diagnose(pfad):
    p = Path(pfad)
    print("Datei:        (Name ausgeblendet)  Endung", p.suffix.lower(), " Größe", p.stat().st_size, "Byte")
    try:
        ole = _Ole(p.read_bytes())
    except Exception as e:
        print("OLE-Container: NICHT lesbar –", e)
        return
    print("OLE-Container: ok, Sektorgröße", ole.ss, " Ministream-Grenze", ole.cutoff)
    for name, (start, size) in sorted(ole.eintraege.items()):
        art = "normal" if size >= ole.cutoff else "Ministream"
        print("   Strom %-30r %8d Byte (%s)" % (name, size, art))
    if not ole.hat("WordDocument"):
        print("Kein WordDocument-Strom – keine Word-Datei.")
        return
    try:
        wd = ole.lesen("WordDocument")
    except Exception as e:
        print("WordDocument nicht lesbar –", e)
        return
    ident, nfib = struct.unpack_from("<HH", wd, 0)
    flags = struct.unpack_from("<H", wd, 0x0A)[0]
    print("Kennung: 0x%04X  nFib: %d (%s)" % (ident, nfib, WORD_VERSION.get(nfib, "unbekannt")))
    print("Verschlüsselt:", bool(flags & 0x0100))
    if ident == 0xA5DC and 101 <= nfib <= 105:
        # Word 6/95: Feldtabellen im WordDocument-Strom an festen FIB-Positionen
        print("Format: Word 6/95 – wird ab Babierlos 0.2.26 bearbeitet")
        tb = wd
        paare = {idx: struct.unpack_from("<II", wd, off) if off + 8 <= len(wd) else (0, 0)
                 for idx, off in zip(TABELLEN, (0xD8, 0xE0, 0xE8, 0xF0, 0x1E2, 0x22A, 0x23A))}
    elif ident == 0xA5EC:
        print("Format: Word 97–2003")
        csw = struct.unpack_from("<H", wd, 32)[0]
        q = 34 + csw * 2
        cslw = struct.unpack_from("<H", wd, q)[0]
        q += 2 + cslw * 4
        anzahl = struct.unpack_from("<H", wd, q)[0]
        q += 2
        tname = "1Table" if flags & 0x0200 else "0Table"
        tb = ole.lesen(tname) if ole.hat(tname) else b""
        print("Tabellenstrom:", tname, "  Größe:", len(tb), "  FibRgFcLcb-Einträge:", anzahl)
        paare = {idx: struct.unpack_from("<II", wd, q + idx * 8) if idx < anzahl else None for idx in TABELLEN}
    else:
        print("=> Unbekannte Kennung/Version: wird von Babierlos NICHT bearbeitet.")
        return
    datum_gesamt = 0
    for idx, titel in TABELLEN.items():
        if paare.get(idx) is None:
            print("  %-32s (nicht vorhanden)" % titel)
            continue
        fc, lcb = paare[idx]
        if lcb < 10:
            print("  %-32s keine Felder" % titel)
            continue
        if fc + lcb > len(tb):
            print("  %-32s Tabelle außerhalb des Stroms (fc=%d lcb=%d)" % (titel, fc, lcb))
            continue
        n = (lcb - 4) // 6
        basis = fc + 4 * (n + 1)
        felder = []
        for i in range(n):
            b = basis + 2 * i
            if tb[b] & 0x1F == 0x13:
                mit = i + 1 < n and tb[b + 2] & 0x1F == 0x14
                felder.append((tb[b + 1], mit))
        txt = ", ".join("%s%s" % (FELDTYP.get(t, "Typ 0x%02X" % t), "" if m else " [ohne gespeicherten Wert]") for t, m in felder)
        print("  %-32s %d Feld(er): %s" % (titel, len(felder), txt or "-"))
        datum_gesamt += sum(1 for t, m in felder if t in (0x1F, 0x20))
    print("Datums-/Zeitfelder gesamt (DATE/TIME):", datum_gesamt)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
    for a in sys.argv[1:]:
        print("=" * 70)
        try:
            diagnose(a)
        except Exception as e:
            print("Fehler bei der Diagnose:", e)
    print("=" * 70)
    print("Diese Ausgabe enthält keinen Dokumenttext. Bitte komplett kopieren und an Claude geben.")
