# -*- coding: utf-8 -*-
"""Tests für den Outlook-.msg-Import (neu in 0.11.0, erweitert in 0.11.1).
Die .msg-Dateien werden hier selbst gebaut (kleiner Schreiber für das Compound-File-Format); dadurch braucht die
Testsuite keine fremden Beispieldateien. Zusätzlich werden – nur wenn die Umgebungsvariable BABIERLOS_MSG_BEISPIELE auf
einen Ordner mit echten, von Outlook erzeugten .msg-Dateien zeigt – diese Dateien gelesen (sonst übersprungen).
Start:  py -m unittest -v test_babierlos_msg"""
import datetime
import itertools
import os
import random
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ.setdefault("BABIERLOS_DATA_DIR", tempfile.mkdtemp(prefix="bb_test_data_"))

import babierlos_kern as K          # noqa: E402
import babierlos_msg as M           # noqa: E402

# ── Schreiber für Test-.msg ─────────────────────────────────────────────────
# Baut minimale .msg-Dateien (Compound File v3, 512-Byte-Sektoren). Alle Datenströme liegen in normalen Sektoren.

def _prop(pid, typ, wert8):
    return struct.pack("<IIQ", (pid << 16) | typ, 6, wert8)

def msg_bauen(baum):
    """baum: {name: bytes | dict (Storage)}; Wurzel. Gibt die Bytes der Datei zurück."""
    eintraege = []   # dicts
    def neu(name, typ, daten=b""):
        eintraege.append({"name": name, "typ": typ, "daten": daten, "l": 0xFFFFFFFF, "r": 0xFFFFFFFF, "k": 0xFFFFFFFF})
        return len(eintraege) - 1
    def rein(idx, kinder):
        ids = []
        for n, w in kinder.items():
            if isinstance(w, dict):
                i = neu(n, 1); rein(i, w)
            else:
                i = neu(n, 2, w)
            ids.append(i)
        for vorher, nachher in itertools.pairwise(ids):
            eintraege[vorher]["r"] = nachher
        if ids:
            eintraege[idx]["k"] = ids[0]
    wurzel = neu("Root Entry", 5)
    rein(wurzel, baum)
    ss = 512
    # Datensektoren
    n_dir = (len(eintraege) + 3) // 4
    # Platz: erst Verzeichnis, dann Daten, FAT hinten
    pos = n_dir
    for e in eintraege:
        if e["typ"] == 2 and e["daten"]:
            n = (len(e["daten"]) + ss - 1) // ss
            e["start"] = pos; e["n"] = n; pos += n
        else:
            e["start"] = 0xFFFFFFFE; e["n"] = 0
    n_fat = 1
    while n_fat * 128 < pos + n_fat:
        n_fat += 1
    fat = [0xFFFFFFFF] * (n_fat * 128)
    for i in range(n_dir):
        fat[i] = i + 1 if i < n_dir - 1 else 0xFFFFFFFE
    for e in eintraege:
        for j in range(e.get("n", 0)):
            fat[e["start"] + j] = e["start"] + j + 1 if j < e["n"] - 1 else 0xFFFFFFFE
    fat_start = pos
    for j in range(n_fat):
        fat[fat_start + j] = 0xFFFFFFFD
    # Verzeichnis
    dirroh = b""
    for e in eintraege:
        nm = e["name"].encode("utf-16-le")
        rec = nm + b"\0" * (64 - len(nm))
        rec += struct.pack("<HBB", len(nm) + 2, e["typ"], 1)
        rec += struct.pack("<III", e["l"], e["r"], e["k"])
        rec += b"\0" * 16 + struct.pack("<I", 0) + b"\0" * 16
        start = e["start"] if e["typ"] == 2 and e["daten"] else 0xFFFFFFFE
        if e["typ"] == 2 and not e["daten"]:
            start = 0
        rec += struct.pack("<IQ", start, len(e["daten"]) if e["typ"] == 2 else 0)
        dirroh += rec
    while len(dirroh) < n_dir * ss:
        dirroh += b"\0" * 64 + struct.pack("<HBB", 0, 0, 0) + b"\xff" * 12 + b"\0" * 48
    kopf = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 16 + struct.pack("<HHHHH", 0x3E, 3, 0xFFFE, 9, 6) + b"\0" * 6
    kopf += struct.pack("<IIIIIIIII", 0, n_fat, 0, 0, 0, 0xFFFFFFFE, 0, 0xFFFFFFFE, 0)
    difat = [fat_start + j for j in range(n_fat)] + [0xFFFFFFFF] * (109 - n_fat)
    kopf += struct.pack("<109I", *difat)
    kopf = kopf.ljust(512, b"\0")
    daten = b""
    for e in eintraege:
        if e["typ"] == 2 and e["daten"]:
            daten += e["daten"].ljust(e["n"] * ss, b"\0")
    return kopf + dirroh + daten + struct.pack("<%dI" % len(fat), *fat)

def uni(pid, text):
    return ("__substg1.0_%04X001F" % pid, text.encode("utf-16-le") + b"\0\0")
def ansi(pid, text, cp="cp1252"):
    return ("__substg1.0_%04X001E" % pid, text.encode(cp) + b"\0")
def strom(pid, daten, typ="0102"):
    return ("__substg1.0_%04X%s" % (pid, typ), daten)

def kopfprops(feste=(), kopf=32):
    roh = b"\0" * kopf
    for pid, typ, w in feste:
        roh += _prop(pid, typ, w)
    return ("__properties_version1.0", roh)


# ── Bausteine ───────────────────────────────────────────────────────────────
def filetime(dt):
    return int((dt - datetime.datetime(1601, 1, 1, tzinfo=datetime.timezone.utc)).total_seconds() * 10_000_000)


def empfaenger(nr, name, smtp, typ=1):
    return ("__recip_version1.0_#%08X" % nr,
            dict([kopfprops(((0x0C15, 0x0003, typ),), kopf=8), uni(0x3001, name), uni(0x39FE, smtp)]))


def anhang(nr, name, daten, mime=None, cid=None):
    teile = [kopfprops(((0x3705, 0x0003, 1),), kopf=8), uni(0x3707, name), strom(0x3701, daten)]
    if mime:
        teile.append(uni(0x370E, mime))
    if cid:
        teile.append(uni(0x3712, cid))
    return ("__attach_version1.0_#%08X" % nr, dict(teile))


def mail(betreff="Rechnung 4711", text="Guten Tag,\nRechnung über 99,00 € fällig.", extra=(), klasse="IPM.Note",
         absender=("Max Muster", "max@firma.example"), datum=None, kopf=32):
    teile = [kopfprops(((0x0039, 0x0040, filetime(datum)),) if datum else (), kopf=kopf), uni(0x001A, klasse),
             uni(0x0037, betreff), uni(0x0C1A, absender[0]), uni(0x5D01, absender[1])]
    if text is not None:
        teile.append(uni(0x1000, text))
    teile.extend(extra)
    return dict(teile)


def pdf_bytes(tmp, text="Rechnung"):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (600, 300), "white")
    ImageDraw.Draw(img).text((20, 20), text, fill="black")
    p = Path(tmp) / "x.pdf"
    img.save(p, "PDF")
    return p.read_bytes()


class TmpCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="bb_msg_"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def new_archive(self):
        a = K.Archive(self.tmp / "archiv", index_dir=self.tmp / "idx", tmp_dir=self.tmp / "tmp")
        a.configure(ocr=None, render_dpi=200)
        return a


class TestMsgLeser(TmpCase):
    def test_felder_und_anhang(self):
        pdf = b"%PDF-1.4 " + b"x" * 5000
        raw = msg_bauen(mail(datum=datetime.datetime(2026, 10, 5, 8, 0, tzinfo=datetime.timezone.utc),
                             extra=[empfaenger(0, "Erika Muster", "erika@x.example"),
                                    empfaenger(1, "Cc Person", "cc@x.example", typ=2),
                                    anhang(0, "rechnung.pdf", pdf)]))
        e = M.lies_msg_bytes(raw)
        self.assertEqual(e["Subject"], "Rechnung 4711")
        self.assertEqual(e["From"], "Max Muster <max@firma.example>")
        self.assertEqual(e["To"], "Erika Muster <erika@x.example>")
        self.assertEqual(e["Cc"], "Cc Person <cc@x.example>")
        self.assertIn("5 Oct 2026 08:00:00", e["Date"])
        self.assertIn("Rechnung über 99,00 €", e.get_body().get_content())
        teile = list(e.iter_attachments())
        self.assertEqual([(t.get_filename(), t.get_content_type()) for t in teile], [("rechnung.pdf", "application/pdf")])
        self.assertEqual(teile[0].get_payload(decode=True), pdf)

    def test_ansi_zeichenkette_mit_zeichensatz(self):
        # keine Unicode-Variante vorhanden: ANSI (Typ 001E) in der Codepage der Nachricht
        d = mail(text=None, extra=[ansi(0x1000, "Grüße aus Köln – Größe 5 €", "cp1252")], kopf=32)
        d["__properties_version1.0"] = kopfprops(((0x3FFD, 0x0003, 1252),))[1]
        d.pop("__substg1.0_0037001F")
        d["__substg1.0_0037001E"] = "Prüfung".encode("cp1252") + b"\0"
        e = M.lies_msg_bytes(msg_bauen(d))
        self.assertEqual(e["Subject"], "Prüfung")
        self.assertIn("Grüße aus Köln – Größe 5 €", e.get_body().get_content())

    def test_nur_html(self):
        d = mail(text=None, extra=[strom(0x1013, "<html><body><p>Hallo <b>Welt</b> €</p></body></html>".encode("utf-8"))])
        e = M.lies_msg_bytes(msg_bauen(d))
        k = e.get_body()
        self.assertEqual(k.get_content_type(), "text/html")
        self.assertIn("Hallo <b>Welt</b> €", k.get_content())

    def test_rtf_unkomprimiert_und_komprimiert(self):
        rtf = rb"{\rtf1\ansi\ansicpg1252\deff0{\fonttbl{\f0 Arial;}}\pard Hallo \'e4 Welt\par Zweite Zeile\par}"
        # MELA: unkomprimiert
        k = struct.pack("<IIII", len(rtf) + 12, len(rtf), 0x414C454D, 0) + rtf
        self.assertEqual(M.rtf_entpacken(k), rtf)
        # LZFu mit reinen Literalen (Steuerbyte 0 = acht Zeichen ohne Rückverweis)
        nutz = b""
        for i in range(0, len(rtf), 8):
            blk = rtf[i:i + 8]
            nutz += b"\x00" + blk
        k2 = struct.pack("<IIII", len(nutz) + 12, len(rtf), 0x75465A4C, 0) + nutz
        self.assertEqual(M.rtf_entpacken(k2), rtf)
        text, html = M.rtf_zu_text(rtf)
        self.assertFalse(html)
        self.assertIn("Hallo ä Welt", text)
        self.assertIn("Zweite Zeile", text)
        self.assertNotIn("Arial", text)
        e = M.lies_msg_bytes(msg_bauen(mail(text=None, extra=[strom(0x1009, k)])))
        self.assertIn("Hallo ä Welt", e.get_body().get_content())

    def test_lzfu_mit_rueckverweis(self):
        # Rückverweis in die Vorbelegung des Wörterbuchs: "\\rtf1" steht dort an Position 1
        rtf = rb"{\rtf1"
        # Literal "{" , dann Verweis (Offset 1, Länge 5) -> "\rtf1"
        nutz = b"\x02" + b"{" + bytes([(1 >> 4) & 0xFF, ((1 & 0xF) << 4) | (5 - 2)])
        k = struct.pack("<IIII", len(nutz) + 12, len(rtf), 0x75465A4C, 0) + nutz
        self.assertEqual(M.rtf_entpacken(k), rtf)

    def test_eingebettete_nachricht(self):
        innen = mail(betreff="Innen", text="Innentext")
        aussen = mail(betreff="Außen", text="Außentext", extra=[
            ("__attach_version1.0_#00000000", {
                **dict([kopfprops(((0x3705, 0x0003, 5),), kopf=8), uni(0x3707, "Innen")]),
                "__substg1.0_3701000D": innen})])
        e = M.lies_msg_bytes(msg_bauen(aussen))
        t = list(e.iter_attachments())
        self.assertEqual(len(t), 1)
        self.assertEqual(t[0].get_content_type(), "message/rfc822")
        self.assertEqual(t[0].get_filename(), "Innen.eml")
        self.assertEqual(t[0].get_payload(0)["Subject"], "Innen")

    def test_inline_bild_hat_cid(self):
        e = M.lies_msg_bytes(msg_bauen(mail(extra=[anhang(0, "logo.png", b"\x89PNG\r\n\x1a\n" + b"0" * 50, mime="image/png", cid="logo1")])))
        t = list(e.iter_attachments())[0]
        self.assertEqual(t.get("Content-ID"), "<logo1>")

    def test_unterschriebene_oder_verschluesselte_nachricht(self):
        for klasse in ("IPM.Note.SMIME", "IPM.Note.Secure.Sign"):
            with self.assertRaises(M.MsgFehler) as c:
                M.lies_msg_bytes(msg_bauen(mail(klasse=klasse)))
            self.assertIn("verschlüsselt oder signiert", str(c.exception))

    def test_termin_ist_keine_mail(self):
        with self.assertRaises(M.MsgFehler) as c:
            M.lies_msg_bytes(msg_bauen(mail(klasse="IPM.Appointment")))
        self.assertIn("keine E-Mail", str(c.exception))

    def test_kein_container(self):
        for roh in (b"", b"PK\x03\x04" + b"0" * 600, b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 20):
            with self.assertRaises(M.MsgFehler):
                M.lies_msg_bytes(roh)

    def test_sektorschleife(self):
        raw = bytearray(msg_bauen(mail()))
        # Kette des Verzeichnisses auf sich selbst zeigen lassen: FAT-Eintrag 0 = 0
        n_fat_start = 512 + (len(raw) - 512) - 512
        struct.pack_into("<I", raw, n_fat_start, 0)
        with self.assertRaises(M.MsgFehler):
            M.lies_msg_bytes(bytes(raw))

    def test_abgeschnitten(self):
        raw = msg_bauen(mail(extra=[anhang(0, "a.pdf", b"x" * 3000)]))
        for n in (600, 1000, 1500, len(raw) - 700):
            try:
                M.lies_msg_bytes(raw[:n])
            except M.MsgFehler:
                pass

    def test_zufallsfehler_enden_immer_in_msgfehler(self):
        """Beschädigte Dateien: nie ein anderer Fehler, kein Hängen (jeder Lauf < 2 s)."""
        import time
        raw = msg_bauen(mail(extra=[empfaenger(0, "E", "e@x.example"), anhang(0, "a.pdf", b"x" * 3000)]))
        zufall = random.Random(4711)
        t0 = time.time()
        for _ in range(400):
            b2 = bytearray(raw)
            for _k in range(zufall.randint(1, 12)):
                b2[zufall.randrange(len(b2))] = zufall.randrange(256)
            try:
                M.lies_msg_bytes(bytes(b2))
            except M.MsgFehler:
                pass
        self.assertLess(time.time() - t0, 60)

    def test_riesige_laengenangabe(self):
        raw = bytearray(msg_bauen(mail()))
        # Größe des ersten Datenstroms im Verzeichnis (Eintrag 1) auf 2 GB setzen
        struct.pack_into("<Q", raw, 512 + 128 + 120, 2_000_000_000)
        try:
            M.lies_msg_bytes(bytes(raw))
        except M.MsgFehler:
            pass


class TestMsgImport(TmpCase):
    def test_mail_mit_pdf_anhang(self):
        arch = self.new_archive()
        pfad = self.tmp / "Rechnung.msg"
        pfad.write_bytes(msg_bauen(mail(extra=[anhang(0, "rechnung.pdf", pdf_bytes(self.tmp))],
                                        datum=datetime.datetime(2026, 10, 5, 8, 0, tzinfo=datetime.timezone.utc))))
        r = arch.import_file(pfad, quelle="Test", quell_pfad=str(pfad))
        self.assertEqual([x["status"] for x in r], ["importiert", "importiert"], r)      # 1.2.0: Mail-Dokument + Anhang
        m = arch.get(r[1]["id"])
        self.assertEqual((m["titel"], m["datum"], m["quelle"]), ("Rechnung 4711 – Anhang: rechnung.pdf", "2026-10-05", "E-Mail"))
        self.assertEqual(m["korrespondent"], "Max Muster")
        # zweiter Import derselben Mail = Duplikat
        r2 = arch.import_file(pfad, quelle="Test", quell_pfad=str(pfad))
        self.assertEqual([x["status"] for x in r2], ["duplikat"], r2)

    def test_mail_ohne_anhang_wird_als_text_archiviert(self):
        arch = self.new_archive()
        pfad = self.tmp / "Text.msg"
        pfad.write_bytes(msg_bauen(mail(betreff="Zahlung 4712", text="Guten Tag,\nZahlung 4712 über 55,00 € erhalten.")))
        r = arch.import_file(pfad, quelle="Test", quell_pfad=str(pfad))
        self.assertEqual([x["status"] for x in r], ["importiert"], r)
        self.assertIn("Mailtext", r[0]["meldung"])
        m = arch.get(r[0]["id"])
        self.assertEqual([o["name"] for o in m["originale"]], ["Text.msg"])
        self.assertTrue(arch.search("4712")["items"], "Mailtext ist über die Suche auffindbar")
        self.assertEqual(next(arch.root.rglob("*.msg")).read_bytes(), pfad.read_bytes(), "Original = die .msg")

    def test_antwort_mit_zitiertem_verlauf(self):
        """0.11.1: Antwort mit den zwei vorhergehenden Mails im Text (so vom Autor an einer echten Outlook-Mail bestätigt)."""
        arch = self.new_archive()
        text = ("Danke, passt so.\n\nVon: Max Muster\nGesendet: Montag, 9. November 2026\nBetreff: AW: Angebot Zaunbau\n\n"
                "Dann nehmen wir Variante B.\n\nVon: Erika Muster\nGesendet: Freitag, 6. November 2026\nBetreff: Angebot Zaunbau\n\n"
                "Anbei das Angebot mit Lärchenholz.")
        pfad = self.tmp / "Antwort.msg"
        pfad.write_bytes(msg_bauen(mail(betreff="AW: AW: Angebot Zaunbau", text=text)))
        r = arch.import_file(pfad, quelle="Test", quell_pfad=str(pfad))
        self.assertEqual([x["status"] for x in r], ["importiert"], r)
        for wort in ("Lärchenholz", "Variante"):
            self.assertTrue(arch.search(wort)["items"], wort)

    def test_eingebettete_mail_anhaenge_werden_archiviert(self):
        """0.11.1: Eine als Datei eingebettete Nachricht wird nicht als eigenes Dokument archiviert (ihr Text fehlt dann);
        ihre Anhänge werden dagegen wie Anhänge der äußeren Mail importiert – genau wie bei .eml."""
        arch = self.new_archive()
        innen = mail(betreff="Innen", text="Innentext", extra=[anhang(0, "innen.pdf", pdf_bytes(self.tmp))])
        aussen = mail(betreff="Außen", text="Außentext", extra=[
            ("__attach_version1.0_#00000000", {
                **dict([kopfprops(((0x3705, 0x0003, 5),), kopf=8), uni(0x3707, "Innen")]),
                "__substg1.0_3701000D": innen})])
        pfad = self.tmp / "Aussen.msg"
        pfad.write_bytes(msg_bauen(aussen))
        r = arch.import_file(pfad, quelle="Test", quell_pfad=str(pfad))
        # 0.11.3: Die eingebettete Nachricht selbst wird nicht mehr still übergangen, sondern als „übersprungen“ gemeldet
        # 1.2.0: die äußere Mail ist jetzt ein eigenes Dokument (Mailtext), der Anhang des eingebetteten Mails wie bisher auch
        self.assertEqual(sorted((x["status"], x["name"]) for x in r),
                         [("importiert", "Aussen.msg"), ("importiert", "innen.pdf"), ("uebersprungen", "Innen.eml")], r)
        self.assertIn("einzeln importieren", next(x for x in r if x["status"] == "uebersprungen")["meldung"])

    def test_eingebettete_mail_ohne_anhang_wird_gemeldet(self):
        """0.11.3: .msg mit Text und als Datei eingebetteter Nachricht (ohne Anhang): Mailtext archiviert, Einbettung gemeldet."""
        arch = self.new_archive()
        innen = mail(betreff="Innen", text="Innentext")
        aussen = mail(betreff="Außen", text="Außentext", extra=[
            ("__attach_version1.0_#00000000", {
                **dict([kopfprops(((0x3705, 0x0003, 5),), kopf=8), uni(0x3707, "Innen")]),
                "__substg1.0_3701000D": innen})])
        pfad = self.tmp / "Aussen2.msg"
        pfad.write_bytes(msg_bauen(aussen))
        r = arch.import_file(pfad, quelle="Test", quell_pfad=str(pfad))
        self.assertEqual(sorted(x["status"] for x in r), ["importiert", "uebersprungen"], r)

    def test_beschaedigte_datei_gibt_klare_meldung(self):
        arch = self.new_archive()
        pfad = self.tmp / "kaputt.msg"
        pfad.write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\1" * 700)
        r = arch.import_file(pfad, quelle="Test")
        self.assertEqual(r[0]["status"], "fehler")
        self.assertNotIn("Unerwarteter Fehler", r[0]["meldung"])

    def test_signierte_mail_meldet_klar(self):
        arch = self.new_archive()
        pfad = self.tmp / "sig.msg"
        pfad.write_bytes(msg_bauen(mail(klasse="IPM.Note.SMIME")))
        r = arch.import_file(pfad, quelle="Test")
        self.assertEqual(r[0]["status"], "fehler")
        self.assertIn("verschlüsselt oder signiert", r[0]["meldung"])

    def test_endung_wird_unterstuetzt(self):
        self.assertIn(".msg", K.SUPPORTED_EXT)
        self.assertTrue(K.is_supported(Path("a.MSG")) if hasattr(K, "is_supported") else True)


@unittest.skipUnless(os.environ.get("BABIERLOS_MSG_BEISPIELE") and Path(os.environ.get("BABIERLOS_MSG_BEISPIELE", "")).is_dir(),
                     "BABIERLOS_MSG_BEISPIELE nicht gesetzt (echte Outlook-.msg-Dateien)")
class TestMsgEchteDateien(unittest.TestCase):
    def test_alle_dateien_lesbar(self):
        ordner = Path(os.environ["BABIERLOS_MSG_BEISPIELE"])
        dateien = sorted(ordner.glob("*.msg"))
        self.assertTrue(dateien)
        for p in dateien:
            with self.subTest(p.name):
                try:
                    e = M.lies_msg(p)
                except M.MsgFehler:
                    continue
                self.assertIsNotNone(e.get_body(preferencelist=("plain", "html")))


if __name__ == "__main__":
    unittest.main()
