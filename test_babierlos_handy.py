# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests fuer den Kern der Handy-Uebergabe (Stufe 1, 1.11.0): Marke, Typpruefung nach Inhalt, Grenzen, Zusammensetzen.

Reine Funktionen und Dateien in temporaeren Ordnern, kein Netzwerk (der Zuhoerer folgt in Stufe 4).
Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
"""
import io
import re
import shutil
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import babierlos_handy as HD
import babierlos_kern as K


def _jpeg(w=20, h=10, farbe=(200, 30, 30)):
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (w, h), farbe).save(b, "JPEG")
    return b.getvalue()


def _png(w=20, h=10):
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGBA", (w, h), (0, 0, 255, 128)).save(b, "PNG")
    return b.getvalue()


def _pdf(seiten=1):
    from pypdf import PdfWriter
    w = PdfWriter()
    for _ in range(seiten):
        w.add_blank_page(width=200, height=200)
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()


def _seitenzahl(pfad):
    from pypdf import PdfReader
    return len(PdfReader(str(pfad)).pages)


class Uhr:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class TestTyp(unittest.TestCase):
    def test_erkennt_jpeg_png_pdf(self):
        self.assertEqual(HD.erkenne_typ(_jpeg()), "jpeg")
        self.assertEqual(HD.erkenne_typ(_png()), "png")
        self.assertEqual(HD.erkenne_typ(_pdf()), "pdf")

    def test_erkennt_heic_marken(self):
        for marke in (b"heic", b"heix", b"mif1", b"msf1", b"hevc"):
            kopf = b"\x00\x00\x00\x18ftyp" + marke + b"\x00\x00\x00\x00" + marke + b"mif1"
            self.assertEqual(HD.erkenne_typ(kopf + b"\x00" * 20), "heic", marke)

    def test_anderes_ist_unbekannt(self):
        for inhalt in (b"", b"MZ\x90\x00\x03", b"PK\x03\x04", b"<html>", b"GIF89a....", b"hallo", b"\xff\xd8",
                       b" %PDF-1.4", b"x" * 50 + b"%PDF-1.4"):
            self.assertIsNone(HD.erkenne_typ(inhalt), inhalt[:12])

    def test_ftyp_mit_fremder_marke_ist_unbekannt(self):
        self.assertIsNone(HD.erkenne_typ(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 20))


class TestAdresse(unittest.TestCase):
    def test_private_adressen_erlaubt(self):
        for a in ("192.168.1.5", "10.0.0.1", "172.16.5.5", "172.31.255.255", "169.254.1.1", "127.0.0.1", "::1",
                  "fe80::1", "fd00::1", "fc12::5", "::ffff:192.168.1.5"):
            self.assertTrue(HD.ist_privat(a), a)

    def test_fremde_und_kaputte_adressen_abgewiesen(self):
        for a in ("8.8.8.8", "172.32.0.1", "172.15.0.1", "11.0.0.1", "192.169.0.1", "2001:4860:4860::8888",
                  "::ffff:8.8.8.8", "", "abc", "999.1.1.1", "192.168.1", None, "192.168.1.1/24"):
            self.assertFalse(HD.ist_privat(a), repr(a))


class Basis(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="bl_handy_test_"))
        self.basis = self.tmp / "eingang" / "handy"
        self.uhr = Uhr()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def sitzung(self, **kw):
        s = HD.Sitzung(self.basis, uhr=self.uhr, **kw)
        self.addCleanup(s.beenden)
        return s


class TestMarke(Basis):
    def test_marke_lang_und_zufaellig(self):
        a, b = self.sitzung(), self.sitzung()
        self.assertGreaterEqual(len(a.marke), 32)
        self.assertRegex(a.marke, r"^[A-Za-z0-9_-]+$")
        self.assertNotEqual(a.marke, b.marke)
        self.assertNotEqual(a.kennung, b.kennung)
        self.assertRegex(a.kennung, r"^[a-f0-9]{16}$")

    def test_pruefung(self):
        s = self.sitzung()
        self.assertEqual(s.pruefe_marke(s.marke), "ok")
        self.assertEqual(s.pruefe_marke("falsch"), "falsch")
        self.assertEqual(s.pruefe_marke(""), "falsch")
        self.assertEqual(s.pruefe_marke(None), "falsch")
        self.assertEqual(s.pruefe_marke(s.marke + "x"), "falsch")

    def test_ablauf(self):
        s = self.sitzung(dauer_s=600)
        self.uhr.t += 599
        self.assertEqual(s.pruefe_marke(s.marke), "ok")
        self.uhr.t += 2
        self.assertEqual(s.pruefe_marke(s.marke), "abgelaufen")
        self.assertFalse(s.offen)

    def test_verbleibende_zeit(self):
        s = self.sitzung(dauer_s=600)
        self.assertEqual(s.verbleibend(), 600)
        self.uhr.t += 100.5
        self.assertEqual(s.verbleibend(), 499)          # abgerundet
        self.uhr.t += 1000
        self.assertEqual(s.verbleibend(), 0)
        s2 = self.sitzung()
        s2.beenden()
        self.assertEqual(s2.verbleibend(), 0)

    def test_fehlversuche_sperren_auch_die_richtige_marke(self):
        s = self.sitzung(max_fehl=3)
        for _ in range(3):
            self.assertEqual(s.pruefe_marke("x"), "falsch")
        self.assertEqual(s.pruefe_marke(s.marke), "gesperrt")
        self.assertFalse(s.offen)
        self.assertEqual(s.fehlversuche, 3)

    def test_beenden_schliesst(self):
        s = self.sitzung()
        s.beenden()
        self.assertEqual(s.pruefe_marke(s.marke), "abgelaufen")
        self.assertFalse(s.offen)


class TestAnnehmen(Basis):
    def test_jpeg_wird_angenommen_name_vom_server(self):
        s = self.sitzung()
        e = s.annehmen(_jpeg(), s.marke)
        self.assertEqual(e.code, "ok")
        self.assertEqual(s.zaehler, 1)
        self.assertRegex(e.name, r"^[a-f0-9]{16}_001\.jpg$")
        e2 = s.annehmen(_png(), s.marke)
        self.assertRegex(e2.name, r"^[a-f0-9]{16}_002\.png$")
        self.assertEqual(s.zaehler, 2)

    def test_falsche_marke_speichert_nichts(self):
        s = self.sitzung()
        e = s.annehmen(_jpeg(), "falsch")
        self.assertEqual(e.code, "marke")
        self.assertEqual(s.zaehler, 0)
        self.assertEqual(s.fehlversuche, 1)

    def test_leer_und_fremder_typ(self):
        s = self.sitzung()
        self.assertEqual(s.annehmen(b"", s.marke).code, "leer")
        self.assertEqual(s.annehmen(b"MZ" + b"\x00" * 100, s.marke).code, "typ")
        self.assertEqual(s.annehmen(b"PK\x03\x04" + b"\x00" * 50, s.marke).code, "typ")
        self.assertEqual(s.zaehler, 0)

    def test_jpeg_kopf_ohne_bild_ist_kein_bild(self):
        s = self.sitzung()
        self.assertEqual(s.annehmen(b"\xff\xd8\xff\xe0" + b"\x00" * 30, s.marke).code, "typ")
        self.assertEqual(s.zaehler, 0)

    def test_grenzen(self):
        s = self.sitzung(max_datei=len(_jpeg()) - 1)
        self.assertEqual(s.annehmen(_jpeg(), s.marke).code, "zu_gross")
        s = self.sitzung(max_dateien=2)
        self.assertEqual(s.annehmen(_jpeg(), s.marke).code, "ok")
        self.assertEqual(s.annehmen(_jpeg(), s.marke).code, "ok")
        self.assertEqual(s.annehmen(_jpeg(), s.marke).code, "zu_viele")
        n = len(_jpeg())
        s = self.sitzung(max_gesamt=2 * n + 1)
        self.assertEqual(s.annehmen(_jpeg(), s.marke).code, "ok")
        self.assertEqual(s.annehmen(_jpeg(), s.marke).code, "ok")
        self.assertEqual(s.annehmen(_jpeg(), s.marke).code, "gesamt_zu_gross")

    def test_pixelgrenze(self):
        s = self.sitzung(max_pixel=100)
        self.assertEqual(s.annehmen(_jpeg(20, 10), s.marke).code, "pixel")      # 200 Pixel
        self.assertEqual(s.annehmen(_png(10, 10), s.marke).code, "ok")          # genau 100 ist erlaubt
        self.assertEqual(s.annehmen(_png(11, 10), s.marke).code, "pixel")
        self.assertEqual(s.zaehler, 1)

    def test_standard_pixelgrenze_unter_dem_importlimit(self):
        self.assertLessEqual(HD.MAX_PIXEL, 50_000_000)
        self.assertLess(HD.MAX_PIXEL, 400_000_000)

    def test_nach_ablauf_und_ende_wird_nichts_angenommen(self):
        s = self.sitzung(dauer_s=10)
        self.uhr.t += 11
        self.assertEqual(s.annehmen(_jpeg(), s.marke).code, "abgelaufen")
        s2 = self.sitzung()
        s2.beenden()
        self.assertEqual(s2.annehmen(_jpeg(), s2.marke).code, "abgelaufen")

    def test_gesperrt_nimmt_nichts_an(self):
        s = self.sitzung(max_fehl=2)
        s.annehmen(_jpeg(), "x")
        s.annehmen(_jpeg(), "y")
        self.assertEqual(s.annehmen(_jpeg(), s.marke).code, "gesperrt")
        self.assertEqual(s.zaehler, 0)

    def test_heic_ohne_pi_heif_wird_abgelehnt(self):
        kopf = b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00heicmif1" + b"\x00" * 40
        alt = K._register_heif
        K._register_heif = lambda: False
        try:
            s = self.sitzung()
            self.assertEqual(s.annehmen(kopf, s.marke).code, "heic_fehlt")
        finally:
            K._register_heif = alt

    def test_gleichzeitige_uploads_halten_die_grenze(self):
        s = self.sitzung(max_dateien=5)
        daten = _jpeg()
        codes = []
        echt = HD._bildgroesse

        def langsam(d, typ):       # macht das Zeitfenster zwischen Pruefung und Eintragen gross, sonst faende ein Wettlauf nie statt
            time.sleep(0.01)
            return echt(d, typ)
        HD._bildgroesse = langsam
        self.addCleanup(setattr, HD, "_bildgroesse", echt)

        def los():
            codes.append(s.annehmen(daten, s.marke).code)
        t = [threading.Thread(target=los) for _ in range(20)]
        [x.start() for x in t]
        [x.join() for x in t]
        self.assertEqual(codes.count("ok"), 5)
        self.assertEqual(codes.count("zu_viele"), 15)
        self.assertEqual(s.zaehler, 5)

    def test_zwischenablage_liegt_ausserhalb_des_eingangsordners(self):
        s = self.sitzung()
        s.annehmen(_jpeg(), s.marke)
        self.assertFalse(self.basis.exists() and any(self.basis.iterdir()))
        self.assertNotIn(self.basis.resolve(), Path(s.zwischenordner).resolve().parents)


class TestFertig(Basis):
    def test_fotos_werden_eine_pdf(self):
        s = self.sitzung()
        for _ in range(3):
            self.assertEqual(s.annehmen(_jpeg(), s.marke).code, "ok")
        dateien = s.fertig()
        self.assertEqual(len(dateien), 1)
        self.assertTrue(dateien[0].parent == self.basis)
        self.assertRegex(dateien[0].name, r"^Handy_[a-f0-9]{16}\.pdf$")
        self.assertEqual(_seitenzahl(dateien[0]), 3)
        self.assertEqual(sorted(p.name for p in self.basis.iterdir()), [dateien[0].name])

    def test_reihenfolge_der_seiten(self):
        s = self.sitzung()
        s.annehmen(_jpeg(40, 10), s.marke)
        s.annehmen(_jpeg(10, 40), s.marke)
        from pypdf import PdfReader
        p = s.fertig()[0]
        seiten = PdfReader(str(p)).pages
        self.assertGreater(float(seiten[0].mediabox.width), float(seiten[0].mediabox.height))
        self.assertLess(float(seiten[1].mediabox.width), float(seiten[1].mediabox.height))

    def test_png_mit_transparenz_geht(self):
        s = self.sitzung()
        s.annehmen(_png(), s.marke)
        self.assertEqual(_seitenzahl(s.fertig()[0]), 1)

    def test_pdf_bleibt_eigenes_dokument_und_fotos_eine_pdf(self):
        s = self.sitzung()
        s.annehmen(_jpeg(), s.marke)
        s.annehmen(_pdf(2), s.marke)
        s.annehmen(_jpeg(), s.marke)
        dateien = s.fertig()
        self.assertEqual(len(dateien), 2)
        seiten = sorted(_seitenzahl(p) for p in dateien)
        self.assertEqual(seiten, [2, 2])
        for p in dateien:
            self.assertEqual(p.parent, self.basis)
            self.assertTrue(p.name.startswith("Handy_"))

    def test_nur_pdf(self):
        s = self.sitzung()
        s.annehmen(_pdf(1), s.marke)
        s.annehmen(_pdf(3), s.marke)
        dateien = s.fertig()
        self.assertEqual(sorted(_seitenzahl(p) for p in dateien), [1, 3])
        self.assertEqual(len({p.name for p in dateien}), 2)

    def test_leere_sitzung_und_zweites_fertig(self):
        s = self.sitzung()
        self.assertEqual(s.fertig(), [])
        s2 = self.sitzung()
        s2.annehmen(_jpeg(), s2.marke)
        self.assertEqual(len(s2.fertig()), 1)
        self.assertEqual(s2.fertig(), [])

    def test_zwischenablage_wird_geloescht(self):
        s = self.sitzung()
        s.annehmen(_jpeg(), s.marke)
        z = Path(s.zwischenordner)
        self.assertTrue(z.exists())
        s.fertig()
        self.assertFalse(z.exists())
        vorher = sorted(p.name for p in self.basis.iterdir())
        s2 = self.sitzung()
        s2.annehmen(_jpeg(), s2.marke)
        z2 = Path(s2.zwischenordner)
        s2.beenden()
        self.assertFalse(z2.exists())
        self.assertEqual(sorted(p.name for p in self.basis.iterdir()), vorher)   # ohne "fertig" kommt nichts in den Eingang

    def test_nach_fertig_nimmt_die_sitzung_nichts_mehr_an(self):
        s = self.sitzung()
        s.annehmen(_jpeg(), s.marke)
        s.fertig()
        self.assertEqual(s.annehmen(_jpeg(), s.marke).code, "abgelaufen")

    def test_zwei_sitzungen_kollidieren_nicht(self):
        a, b = self.sitzung(), self.sitzung()
        a.annehmen(_jpeg(), a.marke)
        b.annehmen(_jpeg(), b.marke)
        pa, pb = a.fertig()[0], b.fertig()[0]
        self.assertNotEqual(pa.name, pb.name)
        self.assertEqual(len(list(self.basis.iterdir())), 2)


def _eml(betreff="Rechnung", anhang=b""):
    return (b"Return-Path: <a@example.org>\r\nReceived: from mx.example.org\r\n\tby mail.example.org; Mon, 21 Dec 2026 10:00:00 +0100\r\n"
            b"From: Anna Muster <a@example.org>\r\nTo: b@example.org\r\nSubject: " + betreff.encode() + b"\r\n"
            b"Date: Mon, 21 Dec 2026 10:00:00 +0100\r\nMIME-Version: 1.0\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nHallo\r\n" + anhang)


class TestEml(Basis):
    """E-Mail-Dateien (.eml) vom Handy: Typ am Inhalt, eigene Datei je Mail (Wunsch des Nutzers, 21.12.2026)."""

    def test_erkennt_eml(self):
        self.assertEqual(HD.erkenne_typ(_eml()), "eml")
        self.assertEqual(HD.erkenne_typ(_eml().replace(b"\r\n", b"\n")), "eml")            # Unix-Zeilenenden
        self.assertEqual(HD.erkenne_typ(b"From: a@b.c\nSubject: x\n\nText"), "eml")

    def test_anderer_text_ist_keine_eml(self):
        for inhalt in (b"hallo welt\nzweite zeile", b"Subject: nur eine Kopfzeile\n\ntext", b"Name: Anna\nOrt: Berlin\n\nx",
                       b"<html><head></head></html>", b"{\"a\": 1}", b"From: a@b.c\nSubject: x\n\x00\x01binaer",
                       b"From: a@b.c\nkeine kopfzeile hier\n\nText", b" From: a@b.c\nSubject: x\n\nText", b"\n\nFrom: a\nTo: b\n"):
            self.assertIsNone(HD.erkenne_typ(inhalt), inhalt[:20])

    def test_annehmen_und_fertig(self):
        s = self.sitzung()
        e = s.annehmen(_eml("Eins"), s.marke)
        self.assertEqual(e.code, "ok")
        self.assertRegex(e.name, r"^[a-f0-9]{16}_001\.eml$")
        self.assertEqual(s.annehmen(_eml("Zwei"), s.marke).code, "ok")
        s.annehmen(_jpeg(), s.marke)
        s.annehmen(_pdf(), s.marke)
        dateien = s.fertig()
        namen = sorted(p.name for p in dateien)
        self.assertEqual(len(dateien), 4)
        self.assertEqual(len([n for n in namen if n.endswith(".eml")]), 2)
        self.assertEqual(sorted(n for n in namen if n.endswith(".eml")),
                         [f"Handy_{s.kennung}_eml1.eml", f"Handy_{s.kennung}_eml2.eml"])
        self.assertEqual(sorted(p.name for p in self.basis.iterdir()), namen)
        inhalt = {p.name: p.read_bytes() for p in dateien if p.suffix == ".eml"}
        self.assertEqual(inhalt[f"Handy_{s.kennung}_eml1.eml"], _eml("Eins"))
        self.assertEqual(_seitenzahl(next(p for p in dateien if p.name == f"Handy_{s.kennung}.pdf")), 1)   # nur das Foto, nicht die Mails

    def test_grenzen_gelten_auch_fuer_mails(self):
        s = self.sitzung(max_datei=len(_eml()) - 1)
        self.assertEqual(s.annehmen(_eml(), s.marke).code, "zu_gross")
        s = self.sitzung(max_dateien=1)
        self.assertEqual(s.annehmen(_eml(), s.marke).code, "ok")
        self.assertEqual(s.annehmen(_eml(), s.marke).code, "zu_viele")
        s = self.sitzung()
        self.assertEqual(s.annehmen(_eml(), "falsch").code, "marke")


class TestBeleben(Basis):
    """21.12.2026: Aktivität startet die Restzeit neu (Seite geöffnet, Datei angenommen)."""

    def test_datei_startet_zeit_neu(self):
        s = self.sitzung(dauer_s=100)
        self.uhr.t += 90
        self.assertEqual(s.verbleibend(), 10)
        self.assertEqual(s.annehmen(_jpeg(), s.marke).code, "ok")
        self.assertEqual(s.verbleibend(), 100)
        self.uhr.t += 99
        self.assertTrue(s.offen)
        self.uhr.t += 1
        self.assertFalse(s.offen)

    def test_belebe_holt_abgelaufene_sitzung_nicht_zurueck(self):
        s = self.sitzung(dauer_s=100)
        self.uhr.t += 100
        s.belebe()
        self.assertFalse(s.offen)
        self.assertEqual(s.verbleibend(), 0)

    def test_fehlversuch_belebt_nicht(self):
        s = self.sitzung(dauer_s=100)
        self.uhr.t += 90
        s.annehmen(_jpeg(), "falsch")
        s.annehmen(b"MZ" + b"\x00" * 50, s.marke)
        self.assertEqual(s.verbleibend(), 10)

    def test_standard_15_minuten(self):
        self.assertEqual(HD.DAUER_S, 900)


class TestFotosRetten(Basis):
    def test_fotos_werden_einzeln_abgelegt_wenn_pdf_scheitert(self):
        """21.12.2026: Scheitert das Zusammenfassen, gehen die Fotos nicht verloren."""
        s = self.sitzung()
        s.annehmen(_jpeg(), s.marke)
        s.annehmen(_jpeg(30, 20), s.marke)
        with mock.patch.object(s, "_fotos_zu_pdf", side_effect=RuntimeError("kaputt")):
            dateien = s.fertig()
        self.assertEqual(sorted(p.name for p in dateien), [f"Handy_{s.kennung}_foto1.jpg", f"Handy_{s.kennung}_foto2.jpg"])
        self.assertTrue(all(p.exists() for p in dateien))
        self.assertIn("RuntimeError: kaputt", s.fehler)


class TestAbschlussUndBeenden(Basis):
    """21.12.2026 (Protokoll des Nutzers, Windows): Nach „Fertig“ löschte das gleichzeitige Beenden den Zwischenordner,
    während die Fotos noch zur PDF wurden: 2 Dateien angenommen, 0 im Eingangsordner."""

    def test_beenden_wartet_auf_laufendes_fertig(self):
        s = self.sitzung()
        s.annehmen(_jpeg(), s.marke)
        s.annehmen(_pdf(), s.marke)
        original = s._fotos_zu_pdf
        im_zusammenfassen = threading.Event()

        def langsam(fotos):
            im_zusammenfassen.set()
            time.sleep(0.5)
            return original(fotos)

        ergebnis = []
        with mock.patch.object(s, "_fotos_zu_pdf", side_effect=langsam):
            t = threading.Thread(target=lambda: ergebnis.extend(s.fertig()))
            t.start()
            self.assertTrue(im_zusammenfassen.wait(5))
            s.beenden()                                  # wie die Wache des Dienstes, mitten im Zusammenfassen
            t.join(10)
        self.assertEqual(len(ergebnis), 2)
        self.assertTrue(all(p.exists() for p in ergebnis))
        self.assertFalse(s.zwischenordner.exists())


class TestModul(unittest.TestCase):
    def test_kein_netzwerk_im_kern(self):
        quelle = Path(HD.__file__).read_text(encoding="utf-8")
        for verboten in ("import socket", "import ssl", "http.server", "urllib", "subprocess"):
            self.assertNotIn(verboten, quelle, verboten)

    def test_namen_kommen_nie_vom_client(self):
        import inspect
        self.assertNotIn("name", inspect.signature(HD.Sitzung.annehmen).parameters)
        self.assertNotIn("dateiname", inspect.signature(HD.Sitzung.annehmen).parameters)


if __name__ == "__main__":
    unittest.main()
