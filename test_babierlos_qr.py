# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests des QR-Encoders (Stufe 2, 1.11.0): Byte-Modus, Fehlerkorrektur M, Versionen 1-10.

Die Erwartungswerte (SHA-256 der Modulmatrix) stammen aus einem unabhaengigen Erzeuger (python-qrcode 8.3.1, Byte-Modus ohne Moduswechsel,
nur zum Pruefen benutzt, nicht Teil des Programms). Sind qrcode bzw. OpenCV installiert, laufen zusaetzlich der Vergleich fuer
jede Laenge 1 bis 213 und das Auslesen des Bildes; sonst werden diese Pruefungen uebersprungen.
segno 1.6.6 weicht im Fuellmuster nach dem Abschluss ab und dient hier nicht als Referenz.
Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
"""
import hashlib
import unittest

import babierlos_qr as QR

try:
    import qrcode
    import qrcode.util
    from qrcode.constants import ERROR_CORRECT_M
except ImportError:
    qrcode = None
try:
    import cv2
    import numpy
except ImportError:
    cv2 = None

# Laenge der Eingabe -> (erwartete Version, SHA-256 der Zeilen als 0/1-Text, durch Zeilenumbruch getrennt)
FIXTURE = {
    1: (1, "848f621f7ecfca7e8abac5667957ac0b8ca2bcec6a91aa72d50e535501840768"),
    14: (1, "f1bbaab8741cecaab9c139eb06b7d5b8200bf96b9cab8c6cdfec7c570f3526a0"),
    15: (2, "cd380261404afc0a60b6416c06777742453a27049a9e4d1f91fb0b1795c1a1c5"),
    26: (2, "1f8b4de183decb3f813afb1211c574b06f72a22df39ae07e5130637e83d09fcb"),
    27: (3, "8448d827c0399ac885949cb05c10d59c71c27bb5775d20b71390818393498960"),
    42: (3, "74f2f1099c1650e9455cdb0f239988b4a7f29e1bbf164f8c26c03c0084e62fc8"),
    43: (4, "5f58a50b8e18333df055d2edc92d6131476b717680ac72894604ba18d3807c27"),
    62: (4, "81214edb38e7d900689dabb39eeb0a2b66274d05c5bea459d948afde5a7ad8ad"),
    63: (5, "a594719bee610f899d476c1f07c751505dabf796954da00e1a8646fa90e503f0"),
    84: (5, "537329d59b71c42afdc4439c596f512389c6734723fc880ed9dd1ff661f0201f"),
    85: (6, "8a7554d1381dca77929eebb449e1c26d621ce5e5643665e0476f40122191aa78"),
    106: (6, "8bd27a47760ac05df8925915d43de7cac3076d91eef27ddbba73dd4accb0097f"),
    107: (7, "4f498d9082cf9c81caba07a014a609cd921f5d3a4a39fd06866979d54f495672"),
    122: (7, "728483e92af087d3af336283f5ae07f86ce7bc3838a96de262161b905adcf4c1"),
    123: (8, "23c10e7a41dac7616cd38840c6c4c5a060367a5db96bd3eebd5fa231be4b4d27"),
    152: (8, "f7db7c5573bf374626d85d34f369a54fa8525d9631bd0915ecb712e50bf13491"),
    153: (9, "97d92c028329eb0aa89939f83cfb2f2725539508407d6e3d6b7bdff8c3e82eab"),
    180: (9, "faa9dbc9c7d7f6929c6bdef7ecf547fdfecc341cba683ab960a08a62ee10df21"),
    181: (10, "e7bb1634dcb84ffcfec0e13fa905c6cc5249d41b381fa191f2c8a47a0a1beda9"),
    213: (10, "99f16a489ad81e7bbe6072c2bf89c4fcf032edc8694697670a47f25ef6b8766d"),
}


def _eingabe(n):
    return ("https://192.168.178.123:51234/?m=AbC-_0123456789" * 6)[:n]


def _hash(m):
    return hashlib.sha256("\n".join("".join("1" if c else "0" for c in z) for z in m).encode()).hexdigest()


class TestFest(unittest.TestCase):
    def test_vektoren(self):
        for n, (version, h) in FIXTURE.items():
            m = QR.matrix(_eingabe(n))
            self.assertEqual(len(m), 17 + 4 * version, n)
            self.assertEqual(_hash(m), h, n)

    def test_formatinfo_tabelle(self):
        # ISO/IEC 18004 Tabelle C.1: Fehlerkorrektur M, Maske 0 und 1
        self.assertEqual(QR._formatbits(0), 0b101010000010010)
        self.assertEqual(QR._formatbits(1), 0b101000100100101)
        self.assertEqual(QR._formatbits(5), 0b100000011001110)
        self.assertEqual(QR._formatbits(6), 0b100111110010111)
        self.assertEqual(QR._formatbits(7), 0b100101010100000)

    def test_versionsinfo_tabelle(self):
        # ISO/IEC 18004 Tabelle D.1: Version 7 und 10
        self.assertEqual(QR._versionsbits(7), 0b000111110010010100)
        self.assertEqual(QR._versionsbits(10), 0b001010010011010011)

    def test_grundmuster(self):
        m = QR.matrix("abc")
        n = len(m)
        for (z, s) in ((0, 0), (0, n - 7), (n - 7, 0)):
            for i in range(7):
                for j in range(7):
                    rand = i in (0, 6) or j in (0, 6)
                    kern = 2 <= i <= 4 and 2 <= j <= 4
                    self.assertEqual(bool(m[z + i][s + j]), rand or kern, (z, s, i, j))
        self.assertTrue(m[n - 8][8])                      # dunkles Einzelmodul
        for i in range(8, n - 8):                          # Zeitmuster
            self.assertEqual(bool(m[6][i]), i % 2 == 0)
            self.assertEqual(bool(m[i][6]), i % 2 == 0)

    def test_version_minimal_und_grenzen(self):
        self.assertEqual(len(QR.matrix(b"x" * 14)), 21)
        self.assertEqual(len(QR.matrix(b"x" * 15)), 25)
        self.assertEqual(len(QR.matrix("x" * 213)), 57)
        with self.assertRaises(ValueError):
            QR.matrix("x" * 214)

    def test_text_und_bytes_gleich_und_stabil(self):
        self.assertEqual(QR.matrix("https://a.b/"), QR.matrix(b"https://a.b/"))
        self.assertEqual(QR.matrix("abc"), QR.matrix("abc"))

    def test_leer_ist_fehler(self):
        with self.assertRaises(ValueError):
            QR.matrix("")

    def test_svg(self):
        svg = QR.svg("https://192.168.178.23:1/")
        self.assertTrue(svg.startswith("<svg"))
        self.assertIn('viewBox="0 0 ', svg)
        self.assertIn("</svg>", svg)
        for verboten in ("<script", "href=", "onload", "<image"):
            self.assertNotIn(verboten, svg)
        n = len(QR.matrix("https://192.168.178.23:1/"))
        self.assertIn('viewBox="0 0 %d %d"' % (n + 8, n + 8), svg)     # 4 Module Ruhezone je Seite

    def test_kein_netz_im_modul(self):
        from pathlib import Path
        q = Path(QR.__file__).read_text(encoding="utf-8")
        for v in ("import socket", "import ssl", "urllib", "subprocess", "import os"):
            self.assertNotIn(v, q)


def _referenz(daten):
    """(Modulgitter, gewählte Maske) der Bibliothek `qrcode`. Die Maske wird mitgegeben, weil `qrcode` bis 8.2 bei der
    Strafberechnung (Regel 2) Blöcke überspringt und deshalb teils eine andere Maske wählt als die Norm; Gitter, Fehlerkorrektur
    und Formatinformation sind davon unabhängig und werden mit derselben Maske verglichen. Die eigene Maskenwahl sichert FIXTURE ab."""
    q = qrcode.QRCode(error_correction=ERROR_CORRECT_M, border=0)
    q.add_data(qrcode.util.QRData(daten, mode=qrcode.util.MODE_8BIT_BYTE))
    q.make(fit=True)
    maske = q.best_mask_pattern()               # `q.mask_pattern` bleibt nach make() leer; die Wahl der Bibliothek selbst abfragen
    q.makeImpl(False, maske)                     # und das Gitter mit genau dieser Maske neu aufbauen
    return [[bool(c) for c in z] for z in q.modules], maske


@unittest.skipIf(qrcode is None, "qrcode nicht installiert")
class TestVergleich(unittest.TestCase):
    def test_jede_laenge_gleich_wie_referenz(self):
        for n in range(1, 214):
            t = _eingabe(n)
            ref, maske = _referenz(t.encode())
            self.assertEqual([[bool(c) for c in z] for z in QR.matrix(t, maske)], ref, n)

    def test_verschiedene_inhalte(self):
        for t in ("a", "ÄÖÜ ß €", "\x00\x01\xff".encode("latin-1"), "https://[fe80::1]:8443/?m=_-_-", "0" * 100, "A" * 50):
            b = t.encode("utf-8") if isinstance(t, str) else t
            ref, maske = _referenz(b)
            self.assertEqual([[bool(c) for c in z] for z in QR.matrix(b, maske)], ref, t)


@unittest.skipIf(cv2 is None, "OpenCV nicht installiert")
class TestAuslesen(unittest.TestCase):
    def test_bild_wird_gelesen(self):
        for t in ("https://192.168.178.23:51234/?m=Zm9vYmFyLWJhei1xdXV4LTEyMzQ1Ng", "https://10.0.0.5:40000/?m=" + "q" * 100):
            m = QR.matrix(t)
            n = len(m)
            bild = numpy.full(((n + 8) * 8, (n + 8) * 8), 255, dtype=numpy.uint8)
            for y, z in enumerate(m):
                for x, c in enumerate(z):
                    if c:
                        bild[(y + 4) * 8:(y + 5) * 8, (x + 4) * 8:(x + 5) * 8] = 0
            text, _, _ = cv2.QRCodeDetector().detectAndDecode(bild)
            self.assertEqual(text, t)

    def test_viele_laengen_werden_gelesen(self):
        for n in (1, 14, 15, 26, 27, 42, 62, 63, 84, 106, 107, 122, 123, 152, 153, 180, 181, 213):
            t = "".join(chr(97 + (i * 7) % 26) for i in range(n))
            m = QR.matrix(t)
            k = len(m)
            bild = numpy.full(((k + 8) * 8, (k + 8) * 8), 255, dtype=numpy.uint8)
            for y, z in enumerate(m):
                for x, c in enumerate(z):
                    if c:
                        bild[(y + 4) * 8:(y + 5) * 8, (x + 4) * 8:(x + 5) * 8] = 0
            text, _, _ = cv2.QRCodeDetector().detectAndDecode(bild)
            self.assertEqual(text, t, n)


if __name__ == "__main__":
    unittest.main()
