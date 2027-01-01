"""Tests fuer babierlos_scan.py (Standardbibliothek + Pillow, kein echtes Geraet noetig).

Ein simulierter eSCL-Scanner laeuft in einem Hintergrund-Thread auf 127.0.0.1.
Die Test-Zertifikate sind nur fuer diese Tests erzeugt (Fantasiename, Dokumentations-IP).
"""
import io
import os
import re
import shutil
import ssl
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

import babierlos_scan as S


def grau_werte(jpeg: bytes) -> set:
    """Menge der im JPEG vorkommenden Grauwerte (0..255)."""
    with Image.open(io.BytesIO(jpeg)) as im:
        hist = im.convert("L").histogram()
    return {i for i, n in enumerate(hist) if n}


def grau_spanne(jpeg: bytes) -> tuple:
    """Kleinster und größter vorkommender Grauwert."""
    w = sorted(grau_werte(jpeg))
    return w[0], w[-1]


def dunkle_pixel(jpeg: bytes, grenze: int = 128) -> int:
    """Anzahl der Pixel mit Grauwert unter grenze."""
    with Image.open(io.BytesIO(jpeg)) as im:
        return sum(im.convert("L").histogram()[:grenze])


def grau_mittel(jpeg: bytes) -> float:
    """Mittlerer Grauwert."""
    with Image.open(io.BytesIO(jpeg)) as im:
        hist = im.convert("L").histogram()
    return sum(i * n for i, n in enumerate(hist)) / max(1, sum(hist))

# Nur fuer Tests erzeugt: Fantasiename, Dokumentations-IP, keine Bedeutung ausserhalb der Tests.
ZERT_A = """-----BEGIN CERTIFICATE-----
MIIBzTCCAXOgAwIBAgIUH+SD2tel4+S7pWZdG9JmPHprU6kwCgYIKoZIzj0EAwIw
MDEVMBMGA1UEAwwMVEVTVEdFUkFFVDAxMRcwFQYDVQQKDA5UZXN0aGVyc3RlbGxl
cjAeFw0yNjExMDQyMTU0MDRaFw00MDA3MTMyMTU0MDRaMDAxFTATBgNVBAMMDFRF
U1RHRVJBRVQwMTEXMBUGA1UECgwOVGVzdGhlcnN0ZWxsZXIwWTATBgcqhkjOPQIB
BggqhkjOPQMBBwNCAATav1ol7/Pww8nz6WLGzT/6WhpO4Z10kr86jAYwv4AcsLJL
XpGdbptFfPo/eiiLc86Du787s4ZCbbjHE+2SAVvOo2swaTAJBgNVHRMEAjAAMD0G
A1UdEQQ2MDSCDFRFU1RHRVJBRVQwMYISVEVTVEdFUkFFVDAxLmxvY2FshwTAAAIK
ggoxOTIuMC4yLjEwMB0GA1UdDgQWBBT97HZUSn6iUkqKduQUpEqLRJb9uDAKBggq
hkjOPQQDAgNIADBFAiEAx3Ngctan7doprK9ZAlU482+ZZnNwXVKROOasnoMDQQYC
IG2uK5Z9yWVKG7et5wHVTbClIYvnvTu/wpxt5jxwf9+k
-----END CERTIFICATE-----
"""
SCHLUESSEL_A = """-----BEGIN PRIVATE KEY-----
MIGHAgEAMBMGByqGSM49AgEGCCqGSM49AwEHBG0wawIBAQQg/gOiMJ+arJ5ZczRE
T8tyU02KJA1JmPYz3LjmUN+pI7ahRANCAATav1ol7/Pww8nz6WLGzT/6WhpO4Z10
kr86jAYwv4AcsLJLXpGdbptFfPo/eiiLc86Du787s4ZCbbjHE+2SAVvO
-----END PRIVATE KEY-----
"""
ZERT_B = """-----BEGIN CERTIFICATE-----
MIIBzzCCAXWgAwIBAgIURmrO/8Qi68Qj6RphM51lWggSSO8wCgYIKoZIzj0EAwIw
MDEVMBMGA1UEAwwMVEVTVEdFUkFFVDAxMRcwFQYDVQQKDA5UZXN0aGVyc3RlbGxl
cjAgFw0yNjExMDQyMTU0MDRaGA8yMTI1MDUyOTIxNTQwNFowMDEVMBMGA1UEAwwM
VEVTVEdFUkFFVDAxMRcwFQYDVQQKDA5UZXN0aGVyc3RlbGxlcjBZMBMGByqGSM49
AgEGCCqGSM49AwEHA0IABJLn/yNBQaGAzzGP2Pzv1onqtE4xdcyYVNiP6BstcRjZ
rmBbW96OM6m94oMcbldMjSHF4W9GYQfHFMaxhXk4cR+jazBpMAkGA1UdEwQCMAAw
PQYDVR0RBDYwNIIMVEVTVEdFUkFFVDAxghJURVNUR0VSQUVUMDEubG9jYWyHBMAA
AgqCCjE5Mi4wLjIuMTAwHQYDVR0OBBYEFBUSqCrt8SqRWrEV+4d+rUQnRf6hMAoG
CCqGSM49BAMCA0gAMEUCID1/5F/aUBcJ76FxVoPMWde5DGtKvDg/Wffwyoda7HYy
AiEAmvsjIUNfx0OqGFDDqyer7DEY32CmNGYnmWpiKbkhWXU=
-----END CERTIFICATE-----
"""
SCHLUESSEL_B = """-----BEGIN PRIVATE KEY-----
MIGHAgEAMBMGByqGSM49AgEGCCqGSM49AwEHBG0wawIBAQQgUBjd/cj3z+xLwOHZ
RWwmPUrpGycecj8vn6rvv+ZsQKWhRANCAASS5/8jQUGhgM8xj9j879aJ6rROMXXM
mFTYj+gbLXEY2a5gW1vejjOpveKDHG5XTI0hxeFvRmEHxxTGsYV5OHEf
-----END PRIVATE KEY-----
"""

CAPS = """<?xml version="1.0" encoding="UTF-8"?>
<scan:ScannerCapabilities xmlns:scan="http://schemas.hp.com/imaging/escl/2011/05/03" xmlns:pwg="http://www.pwg.org/schemas/2010/12/sm">
<pwg:Version>2.9</pwg:Version>
<pwg:MakeAndModel>Testhersteller TG-1</pwg:MakeAndModel>
<pwg:SerialNumber>SERIENNUMMER-GEHEIM</pwg:SerialNumber>
<scan:UUID>00000000-0000-0000-0000-00000000dead</scan:UUID>
<scan:Platen><scan:PlatenInputCaps>
 <scan:MaxWidth>2550</scan:MaxWidth><scan:MaxHeight>3507</scan:MaxHeight>
 <scan:SupportedIntents><scan:Intent>Document</scan:Intent><scan:Intent>Photo</scan:Intent><scan:Intent>Preview</scan:Intent></scan:SupportedIntents>
 <scan:SettingProfiles><scan:SettingProfile>
  <scan:ColorModes><scan:ColorMode>BlackAndWhite1</scan:ColorMode><scan:ColorMode>Grayscale8</scan:ColorMode><scan:ColorMode>RGB24</scan:ColorMode></scan:ColorModes>
  <scan:DocumentFormats><pwg:DocumentFormat>image/jpeg</pwg:DocumentFormat><pwg:DocumentFormat>application/pdf</pwg:DocumentFormat></scan:DocumentFormats>
  <scan:SupportedResolutions><scan:DiscreteResolutions>
   <scan:DiscreteResolution><scan:XResolution>75</scan:XResolution><scan:YResolution>75</scan:YResolution></scan:DiscreteResolution>
   <scan:DiscreteResolution><scan:XResolution>300</scan:XResolution><scan:YResolution>300</scan:YResolution></scan:DiscreteResolution>
   <scan:DiscreteResolution><scan:XResolution>600</scan:XResolution><scan:YResolution>600</scan:YResolution></scan:DiscreteResolution>
  </scan:DiscreteResolutions></scan:SupportedResolutions>
 </scan:SettingProfile></scan:SettingProfiles>
</scan:PlatenInputCaps></scan:Platen>
<scan:Adf>
 <scan:AdfSimplexInputCaps>
  <scan:MaxWidth>2550</scan:MaxWidth><scan:MaxHeight>4200</scan:MaxHeight>
  <scan:SettingProfiles><scan:SettingProfile>
   <scan:ColorModes><scan:ColorMode>Grayscale8</scan:ColorMode><scan:ColorMode>RGB24</scan:ColorMode></scan:ColorModes>
   <scan:DocumentFormats><pwg:DocumentFormat>image/jpeg</pwg:DocumentFormat></scan:DocumentFormats>
   <scan:SupportedResolutions><scan:DiscreteResolutions>
    <scan:DiscreteResolution><scan:XResolution>200</scan:XResolution><scan:YResolution>200</scan:YResolution></scan:DiscreteResolution>
    <scan:DiscreteResolution><scan:XResolution>300</scan:XResolution><scan:YResolution>300</scan:YResolution></scan:DiscreteResolution>
   </scan:DiscreteResolutions></scan:SupportedResolutions>
  </scan:SettingProfile></scan:SettingProfiles>
 </scan:AdfSimplexInputCaps>
 <scan:AdfDuplexInputCaps>
  <scan:MaxWidth>2550</scan:MaxWidth><scan:MaxHeight>4200</scan:MaxHeight>
  <scan:SettingProfiles><scan:SettingProfile>
   <scan:ColorModes><scan:ColorMode>RGB24</scan:ColorMode></scan:ColorModes>
   <scan:DocumentFormats><pwg:DocumentFormat>image/jpeg</pwg:DocumentFormat></scan:DocumentFormats>
   <scan:SupportedResolutions><scan:DiscreteResolutions>
    <scan:DiscreteResolution><scan:XResolution>300</scan:XResolution><scan:YResolution>300</scan:YResolution></scan:DiscreteResolution>
   </scan:DiscreteResolutions></scan:SupportedResolutions>
  </scan:SettingProfile></scan:SettingProfiles>
 </scan:AdfDuplexInputCaps>
</scan:Adf>
<scan:BrightnessSupport><scan:Min>0</scan:Min><scan:Max>2000</scan:Max><scan:Normal>1000</scan:Normal><scan:Step>1</scan:Step></scan:BrightnessSupport>
<scan:ContrastSupport><scan:Min>200</scan:Min><scan:Max>1000</scan:Max><scan:Normal>600</scan:Normal></scan:ContrastSupport>
</scan:ScannerCapabilities>"""

JOB = "/eSCL/ScanJobs/testjob1"


def seite(art="text", b=1000, h=1400):
    """Erzeugt eine Test-Seite als JPEG."""
    im = Image.new("L", (b, h), 250)
    d = ImageDraw.Draw(im)
    if art == "leer":
        # leichtes Rauschen/Schatten, aber keine Tinte
        d.rectangle((0, 0, b, h), fill=248)
        d.rectangle((0, 0, 30, h), fill=240)
    elif art == "text":
        for y in range(120, 1200, 40):
            d.rectangle((100, y, 800, y + 14), fill=40)
    elif art == "linie":
        d.rectangle((150, 600, 850, 608), fill=120)
    elif art == "geist":
        d.rectangle((200, 300, 800, 900), fill=232)      # Durchscheinen, kaum dunkler
    elif art == "marke":
        d.rectangle((480, 600, 540, 660), fill=0)
    elif art == "rand":
        d.rectangle((0, 0, b, 20), fill=0)               # Schatten ganz am Rand
    elif art == "oben":
        d.rectangle((100, 100, 900, 220), fill=30)       # Kopf (laeuft quer) - zum Drehen erkennbar
    puffer = io.BytesIO()
    im.convert("RGB").save(puffer, "JPEG", quality=85, dpi=(300, 300))
    return puffer.getvalue()


class Mock:
    """Zustand und Verhalten des simulierten Scanners."""

    def __init__(self):
        self.caps = CAPS.encode()
        self.adf = ["ScannerAdfLoaded"]       # Folge der Antworten; letzter Wert bleibt
        self.zustand = "Idle"
        self.seiten = []
        self.post_status = 201
        self.location = "https://anderer-host.invalid:8443" + JOB
        self.busy_vor_seite = 0
        self.busy_post = 0
        self.job_state = "Completed"
        self.gesendet = []
        self.geloescht = False
        self.status_aufrufe = 0
        self.nextdoc = 0
        self.nicht_jpeg = False
        self.pause = 0.0                      # Sekunden Verzögerung je Seite

    def status_xml(self):
        self.status_aufrufe += 1
        a = self.adf[min(self.status_aufrufe - 1, len(self.adf) - 1)]
        return (f'<?xml version="1.0"?><scan:ScannerStatus xmlns:scan="http://schemas.hp.com/imaging/escl/2011/05/03" '
                f'xmlns:pwg="http://www.pwg.org/schemas/2010/12/sm"><pwg:Version>2.9</pwg:Version>'
                f'<pwg:State>{self.zustand}</pwg:State><scan:AdfState>{a}</scan:AdfState><scan:Jobs><scan:JobInfo>'
                f'<pwg:JobUri>{JOB}</pwg:JobUri><pwg:ImagesCompleted>{self.nextdoc}</pwg:ImagesCompleted>'
                f'<pwg:JobState>{self.job_state}</pwg:JobState></scan:JobInfo></scan:Jobs></scan:ScannerStatus>').encode()


def handler_fuer(m: Mock):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def _antwort(self, code, body=b"", typ="text/xml", kopf=None):
            self.send_response(code)
            self.send_header("Content-Type", typ)
            self.send_header("Content-Length", str(len(body)))
            for k, v in (kopf or {}).items():
                self.send_header(k, v)
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/eSCL/ScannerCapabilities":
                return self._antwort(200, m.caps)
            if self.path == "/eSCL/ScannerStatus":
                return self._antwort(200, m.status_xml())
            if self.path == JOB + "/NextDocument":
                if m.busy_vor_seite > 0:
                    m.busy_vor_seite -= 1
                    return self._antwort(503)
                if m.nextdoc < len(m.seiten):
                    if m.pause:
                        time.sleep(m.pause)
                    m.nextdoc += 1
                    daten = b"kein bild" if m.nicht_jpeg else m.seiten[m.nextdoc - 1]
                    return self._antwort(200, daten, "image/jpeg")
                return self._antwort(404)
            return self._antwort(404)

        def do_POST(self):
            n = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(n)
            if self.path == "/eSCL/ScanJobs":
                m.gesendet.append(body.decode())
                if m.busy_post > 0:
                    m.busy_post -= 1
                    return self._antwort(503)
                if m.post_status != 201:
                    return self._antwort(m.post_status)
                return self._antwort(201, kopf={"Location": m.location})
            return self._antwort(404)

        def do_DELETE(self):
            m.geloescht = True
            return self._antwort(200)
    return H


class _Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):      # Handshake-Abbrueche sind Teil mancher Tests
        pass


class Server:
    def __init__(self, m: Mock, zert=None, schluessel=None):
        self.m = m
        self.httpd = _Server(("127.0.0.1", 0), handler_fuer(m))
        self.tmp = None
        if zert:
            self.tmp = tempfile.mkdtemp(prefix="scantest_")
            cp = Path(self.tmp) / "z.pem"
            kp = Path(self.tmp) / "k.pem"
            cp.write_text(zert)
            kp.write_text(schluessel)
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(str(cp), str(kp))
            self.httpd.socket = ctx.wrap_socket(self.httpd.socket, server_side=True)
        self.port = self.httpd.server_address[1]
        self.t = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.t.start()

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        if self.tmp:
            shutil.rmtree(self.tmp, ignore_errors=True)


class Uhr:
    """Falsche Uhr: Schlafen verschiebt nur die Zeit, ohne zu warten."""

    def __init__(self):
        self.t = 0.0

    def jetzt(self):
        return self.t

    def schlafen(self, s):
        self.t += s


def http_geraet(srv, uhr=None):
    g = S.Geraet("127.0.0.1", srv.port, https=False)
    if uhr:
        g._zeit = uhr.jetzt
        g._schlafen = uhr.schlafen
    return g


class ZertTests(unittest.TestCase):
    def test_felder_utc_zeit(self):
        z = S.zertifikat_aus_pem(ZERT_A)
        self.assertEqual(z.cn, "TESTGERAET01")
        self.assertEqual(z.namen, ["TESTGERAET01", "TESTGERAET01.local", "192.0.2.10"])
        self.assertEqual(z.bis.year, 2040)           # UTCTime
        self.assertFalse(z.abgelaufen())

    def test_felder_generalized_zeit(self):
        z = S.zertifikat_aus_pem(ZERT_B)
        self.assertEqual(z.bis.year, 2125)           # GeneralizedTime
        self.assertNotEqual(z.fingerprint, S.zertifikat_aus_pem(ZERT_A).fingerprint)

    def test_fingerprint_lesbar(self):
        z = S.zertifikat_aus_pem(ZERT_A)
        self.assertEqual(len(z.fingerprint), 64)
        self.assertEqual(z.fingerprint_lesbar().count(":"), 31)

    def test_muell_wirft_nicht(self):
        f = S.zert_felder(b"\x30\x82\x01")
        self.assertEqual((f.cn, f.dns, f.ips), ("", [], []))
        f = S.zert_felder(b"")
        self.assertEqual(f.dns, [])

    def test_pem_unlesbar(self):
        with self.assertRaises(S.ScanFehler):
            S.zertifikat_aus_pem("kein zertifikat")


class XmlTests(unittest.TestCase):
    def test_faehigkeiten(self):
        f = S.faehigkeiten_lesen(CAPS.encode())
        self.assertEqual(f.modell, "Testhersteller TG-1")
        o = f.optionen()
        self.assertEqual(set(o), {"flachbett", "einzug", "einzug_duplex"})
        self.assertEqual(o["flachbett"]["dpi"], [75, 300, 600])
        self.assertEqual(o["einzug"]["farben"], ["grau", "sw", "farbe"])      # 1.5: Schwarzweiß aus Graustufen
        self.assertEqual(o["einzug_duplex"]["farben"], ["farbe"])

    def test_keine_seriennummer_im_ergebnis(self):
        f = S.faehigkeiten_lesen(CAPS.encode())
        text = repr(f)
        self.assertNotIn("SERIENNUMMER", text)
        self.assertNotIn("dead", text)

    def test_nur_was_jpeg_kann_wird_angeboten(self):
        xml = CAPS.replace("image/jpeg", "image/png").encode()
        self.assertEqual(S.faehigkeiten_lesen(xml).optionen(), {})

    def test_ohne_duplex(self):
        xml = re.sub(r"<scan:AdfDuplexInputCaps>.*?</scan:AdfDuplexInputCaps>", "", CAPS, flags=re.DOTALL).encode()
        self.assertNotIn("einzug_duplex", S.faehigkeiten_lesen(xml).optionen())

    def test_doctype_und_entity_abgelehnt(self):
        for boese in (b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>',
                      b'<?xml version="1.0"?><!ENTITY a "b"><x/>'):
            with self.assertRaises(S.ScanFehler):
                S.faehigkeiten_lesen(boese)

    def test_kaputtes_xml(self):
        with self.assertRaises(S.ScanFehler):
            S.faehigkeiten_lesen(b"<a><b></a>")

    def test_ohne_quelle(self):
        with self.assertRaises(S.ScanFehler):
            S.faehigkeiten_lesen(b"<x/>")

    def test_status(self):
        m = Mock()
        s = S.status_lesen(m.status_xml())
        self.assertEqual((s.zustand, s.einzug), ("Idle", "ScannerAdfLoaded"))
        self.assertEqual(s.jobs[0][0], JOB)


class AuftragTests(unittest.TestCase):
    def setUp(self):
        self.f = S.faehigkeiten_lesen(CAPS.encode())

    def test_xml_einzug_duplex(self):
        x = S.Auftrag("einzug", True, "farbe", 300).xml().decode()
        self.assertIn("<pwg:InputSource>Feeder</pwg:InputSource>", x)
        self.assertIn("<scan:Duplex>true</scan:Duplex>", x)
        self.assertIn("RGB24", x)
        self.assertIn("image/jpeg", x)

    def test_xml_flachbett_ohne_duplex(self):
        x = S.Auftrag("flachbett", False, "grau", 600).xml().decode()
        self.assertIn("Platen", x)
        self.assertNotIn("Duplex", x)
        self.assertIn("Grayscale8", x)
        self.assertIn("<scan:XResolution>600", x)

    def test_pruefen_ok(self):
        S.Auftrag("einzug", True, "farbe", 300).pruefen(self.f)

    def test_pruefen_fehler(self):
        for a in (S.Auftrag("flachbett", True), S.Auftrag("einzug", True, "sw"),
                  S.Auftrag("einzug", True, "grau"), S.Auftrag("einzug", False, "farbe", 600),
                  S.Auftrag("x"), S.Auftrag("einzug", False, "bunt"), S.Auftrag("einzug", False, "farbe", 5)):
            with self.assertRaises(S.ScanFehler, msg=a):
                a.pruefen(self.f)

    def test_zusatzoptionen_nur_wenn_gemeldet(self):
        o = self.f.optionen()
        self.assertEqual(o["flachbett"]["intents"], ["dokument", "foto"])     # Preview wird nicht angeboten
        self.assertEqual(o["einzug"]["intents"], [])
        self.assertEqual(self.f.zusatz(), {"bildwerte": ["helligkeit", "kontrast"]})   # Gamma meldet das Testgerät nicht
        self.assertEqual((o["flachbett"]["breite"], o["flachbett"]["hoehe"]), (2550, 3507))

    def test_prozent_in_geraetewert(self):
        u = self.f.umrechnen
        self.assertEqual(u("helligkeit", 0), None)                       # 0 = nicht senden
        self.assertEqual(u("helligkeit", 100), 2000)
        self.assertEqual(u("helligkeit", -100), 0)
        self.assertEqual(u("helligkeit", 50), 1500)
        self.assertEqual(u("kontrast", -50), 400)                        # 600 - 0,5*(600-200)
        self.assertEqual(u("kontrast", 500), 1000)                       # begrenzt
        self.assertIsNone(u("gamma", 30))                                # nicht gemeldet

    def test_xml_zusatzoptionen(self):
        x = S.Auftrag("flachbett", False, "farbe", 300, intent="foto", helligkeit=1500, kontrast=400,
                      breite=1748, hoehe=2480).xml().decode()
        self.assertIn("<scan:Intent>Photo</scan:Intent>", x)
        self.assertIn("<scan:Brightness>1500</scan:Brightness>", x)
        self.assertIn("<scan:Contrast>400</scan:Contrast>", x)
        self.assertIn("<pwg:Width>1748</pwg:Width><pwg:Height>2480</pwg:Height>", x)
        self.assertNotIn("Gamma", x)
        leer = S.Auftrag("flachbett").xml().decode()                     # Standard: nichts Zusätzliches senden
        for roh in ("Intent", "Brightness", "Contrast", "Gamma"):
            self.assertNotIn(roh, leer)

    def test_pruefen_zusatzoptionen(self):
        S.Auftrag("flachbett", False, "farbe", 300, intent="foto", helligkeit=1500, breite=1748, hoehe=2480).pruefen(self.f)
        for a in (S.Auftrag("einzug", False, "farbe", 300, intent="foto"),            # Einzug meldet keinen Zweck
                  S.Auftrag("flachbett", False, "farbe", 300, intent="bunt"),
                  S.Auftrag("flachbett", False, "farbe", 300, gamma=100),             # nicht gemeldet
                  S.Auftrag("flachbett", False, "farbe", 300, breite=2600),           # größer als die Fläche
                  S.Auftrag("flachbett", False, "farbe", 300, hoehe=0)):
            with self.assertRaises(S.ScanFehler, msg=a):
                a.pruefen(self.f)

    def test_pruefen_gerät_ohne_quelle(self):
        f = S.faehigkeiten_lesen(re.sub(r"<scan:Adf>.*?</scan:Adf>", "", CAPS, flags=re.DOTALL).encode())
        with self.assertRaises(S.ScanFehler):
            S.Auftrag("einzug").pruefen(f)


class GeraetEingabeTests(unittest.TestCase):
    def test_adresse_ungueltig(self):
        for a in ("", " ", "a b", "http://x", "x/y", "x@y", "x?y"):
            with self.assertRaises(S.ScanFehler, msg=a):
                S.Geraet(a, 80, False)

    def test_port_ungueltig(self):
        for p in (0, 70000):
            with self.assertRaises(S.ScanFehler):
                S.Geraet("127.0.0.1", p, False)

    def test_https_ohne_zertifikat(self):
        with self.assertRaises(S.ScanFehler):
            S.Geraet("127.0.0.1", 443, True)


class ScanHttpTests(unittest.TestCase):
    def setUp(self):
        self.m = Mock()
        self.srv = Server(self.m)
        self.addCleanup(self.srv.stop)
        self.uhr = Uhr()
        self.g = http_geraet(self.srv, self.uhr)

    def test_einzug_drei_seiten(self):
        self.m.seiten = [seite(), seite("leer"), seite()]
        out = list(self.g.seiten_scannen(S.Auftrag("einzug", False, "farbe", 300)))
        self.assertEqual(len(out), 3)
        self.assertTrue(all(o[:2] == b"\xff\xd8" for o in out))
        self.assertTrue(self.m.geloescht)
        self.assertIn("Feeder", self.m.gesendet[0])

    def test_flachbett_eine_seite(self):
        self.m.seiten = [seite()]
        out = list(self.g.seiten_scannen(S.Auftrag("flachbett", False, "grau", 300)))
        self.assertEqual(len(out), 1)
        self.assertIn("Platen", self.m.gesendet[0])
        self.assertIn("Grayscale8", self.m.gesendet[0])

    def test_duplex_wird_gesendet(self):
        self.m.seiten = [seite(), seite()]
        list(self.g.seiten_scannen(S.Auftrag("einzug", True, "farbe", 300)))
        self.assertIn("<scan:Duplex>true</scan:Duplex>", self.m.gesendet[0])

    def test_adresse_aus_location_wird_nicht_verwendet(self):
        # Die Antwort nennt einen fremden Host; es darf nur der Pfad benutzt werden.
        self.m.seiten = [seite()]
        self.assertEqual(len(list(self.g.seiten_scannen(S.Auftrag("flachbett")))), 1)

    def test_location_mit_fremdem_pfad(self):
        for ort in ("/etc/passwd", "/eSCL/ScanJobs/", "/eSCL/ScanJobs/../x", ""):
            self.m.location = ort
            with self.assertRaises(S.ScanFehler, msg=ort):
                list(self.g.seiten_scannen(S.Auftrag("flachbett")))

    def test_einzug_leer_meldung_nach_wartezeit(self):
        self.m.adf = ["ScannerAdfEmpty"]
        with self.assertRaises(S.ScanFehler) as cm:
            list(self.g.seiten_scannen(S.Auftrag("einzug")))
        self.assertIn("kein Papier", str(cm.exception))
        self.assertGreater(self.m.status_aufrufe, 3)       # mehrfach abgefragt, nicht sofort aufgegeben
        self.assertEqual(self.m.gesendet, [])              # kein Auftrag gestartet

    def test_einzug_sensor_traege_dann_ok(self):
        self.m.adf = ["ScannerAdfEmpty", "ScannerAdfEmpty", "ScannerAdfLoaded"]
        self.m.seiten = [seite()]
        self.assertEqual(len(list(self.g.seiten_scannen(S.Auftrag("einzug")))), 1)

    def test_geraet_gestoppt(self):
        self.m.zustand = "Stopped"
        with self.assertRaises(S.ScanFehler) as cm:
            list(self.g.seiten_scannen(S.Auftrag("einzug")))
        self.assertIn("Stopped", str(cm.exception))

    def test_null_seiten_abgebrochener_auftrag(self):
        self.m.seiten = []
        self.m.job_state = "Aborted"
        with self.assertRaises(S.ScanFehler) as cm:
            list(self.g.seiten_scannen(S.Auftrag("einzug")))
        self.assertIn("Aborted", str(cm.exception))
        self.assertTrue(self.m.geloescht)

    def test_beschaeftigt_wird_wiederholt(self):
        self.m.busy_vor_seite = 3
        self.m.busy_post = 2
        self.m.seiten = [seite()]
        self.assertEqual(len(list(self.g.seiten_scannen(S.Auftrag("flachbett")))), 1)

    def test_dauerhaft_belegt(self):
        self.m.busy_post = 10 ** 6
        with self.assertRaises(S.ScanFehler) as cm:
            list(self.g.seiten_scannen(S.Auftrag("flachbett")))
        self.assertIn("belegt", str(cm.exception))

    def test_abbruch_nach_erster_seite(self):
        self.m.seiten = [seite(), seite(), seite()]
        gesehen: list = []
        with self.assertRaises(S.ScanAbbruch):
            for s in self.g.seiten_scannen(S.Auftrag("einzug"), abbruch=lambda: len(gesehen) >= 1):
                gesehen.append(s)
        self.assertEqual(len(gesehen), 1)
        self.assertTrue(self.m.geloescht)

    def test_kein_jpeg(self):
        self.m.seiten = [seite()]
        self.m.nicht_jpeg = True
        with self.assertRaises(S.ScanFehler):
            list(self.g.seiten_scannen(S.Auftrag("flachbett")))

    def test_einstellungen_abgelehnt(self):
        self.m.post_status = 409
        with self.assertRaises(S.ScanFehler) as cm:
            list(self.g.seiten_scannen(S.Auftrag("flachbett")))
        self.assertIn("409", str(cm.exception))

    def test_nicht_unterstuetzte_dpi_vor_dem_senden(self):
        with self.assertRaises(S.ScanFehler):
            list(self.g.seiten_scannen(S.Auftrag("einzug", False, "farbe", 600)))
        self.assertEqual(self.m.gesendet, [])

    def test_kein_escl_gert(self):
        g = S.Geraet("127.0.0.1", self.srv.port, False, pfad="/anderswo")
        with self.assertRaises(S.ScanFehler):
            g.faehigkeiten()

    def test_nicht_erreichbar(self):
        port = self.srv.port
        self.srv.stop()
        with self.assertRaises(S.ScanFehler):
            S.Geraet("127.0.0.1", port, False).faehigkeiten()
        self.srv = Server(Mock())            # damit addCleanup nicht doppelt scheitert
        self.addCleanup(self.srv.stop)


class ScanHttpsTests(unittest.TestCase):
    def test_gepruefte_verbindung_ueber_ip(self):
        m = Mock()
        m.seiten = [seite()]
        srv = Server(m, ZERT_A, SCHLUESSEL_A)
        self.addCleanup(srv.stop)
        g = S.Geraet("127.0.0.1", srv.port, True, ZERT_A)
        g.faehigkeiten()                                 # Name kommt aus dem Zertifikat
        self.assertEqual(g._name, "TESTGERAET01")
        self.assertEqual(len(list(g.seiten_scannen(S.Auftrag("flachbett", False, "farbe", 300)))), 1)

    def test_geaendertes_zertifikat(self):
        srv = Server(Mock(), ZERT_B, SCHLUESSEL_B)       # Server zeigt B, festgehalten ist A
        self.addCleanup(srv.stop)
        g = S.Geraet("127.0.0.1", srv.port, True, ZERT_A)
        with self.assertRaises(S.ZertifikatGeaendert):
            g.faehigkeiten()

    def test_suche_zugang_verlangt_bestaetigung(self):
        srv = Server(Mock(), ZERT_A, SCHLUESSEL_A)
        self.addCleanup(srv.stop)
        with self.assertRaises(S.ZertifikatNoetig) as cm:
            S.suche_zugang("127.0.0.1", "", srv.port)
        z = cm.exception.zertifikat
        self.assertEqual(z.fingerprint, S.zertifikat_aus_pem(ZERT_A).fingerprint)
        g = S.suche_zugang("127.0.0.1", z.pem, srv.port)         # nach Bestaetigung
        self.assertEqual(g.caps.modell, "Testhersteller TG-1")

    def test_suche_zugang_http(self):
        srv = Server(Mock())
        self.addCleanup(srv.stop)
        g = S.suche_zugang("127.0.0.1", "", srv.port, https=False)
        self.assertFalse(g.https)

    def test_suche_zugang_nichts_gefunden(self):
        srv = Server(Mock())
        port = srv.port
        srv.stop()
        with self.assertRaises(S.ScanFehler):
            S.suche_zugang("127.0.0.1", "", port, https=False)


class AufbereitenTests(unittest.TestCase):
    def test_leerseiten_erkennung(self):
        self.assertTrue(S.ist_leer(seite("leer")))
        self.assertTrue(S.ist_leer(seite("geist")))       # nur Durchscheinen
        self.assertTrue(S.ist_leer(seite("rand")))        # Schatten im ignorierten Rand
        self.assertFalse(S.ist_leer(seite("text")))
        self.assertFalse(S.ist_leer(seite("linie")))      # Bleistiftlinie
        self.assertFalse(S.ist_leer(seite("marke")))      # kleine dunkle Marke

    def test_nur_seitenzahl_gilt_als_leer(self):
        # Festlegung: Durchscheinen + eine handgeschriebene Seitenzahl = Leerseite
        # (am Epson gemessen: 0,019 bis 0,076 %; beschriebene Seiten ab 0,23 %).
        for lage in ((900, 1292, 930, 1322), (900, 1340, 930, 1380), (480, 600, 506, 630)):
            im = Image.new("L", (1000, 1400), 253)
            ImageDraw.Draw(im).rectangle(lage, fill=20)
            puffer = io.BytesIO()
            im.convert("RGB").save(puffer, "JPEG", quality=85)
            self.assertTrue(S.ist_leer(puffer.getvalue()), lage)

    def test_schwelle_liegt_zwischen_zahl_und_inhalt(self):
        self.assertGreater(S.LEER_ANTEIL * 100, 0.076)       # hoechster Wert einer Nur-Zahl-Seite
        self.assertLess(S.LEER_ANTEIL * 100, 0.23)           # niedrigster Wert einer beschriebenen Seite

    def test_kleines_bild_ist_nicht_leer(self):
        self.assertFalse(S.ist_leer(seite("leer", 40, 40)))

    def test_rueckseiten_drehen(self):
        j = [seite("oben", 1000, 1400)] * 4
        seiten, w = S.seiten_aufbereiten(j, duplex=True, rueckseiten_drehen=True, leerseiten="aus")
        self.assertEqual(w, [])
        self.assertEqual([s.rueckseite for s in seiten], [False, True, False, True])
        self.assertEqual([s.gedreht for s in seiten], [0, 180, 0, 180])
        # Kopfbalken: vorn oben, hinten nach Drehung unten
        def oben_dunkel(jp):
            with Image.open(io.BytesIO(jp)) as im:
                g = im.convert("L")
                return g.getpixel((500, 150)) < 100
        self.assertTrue(oben_dunkel(seiten[0].jpeg))
        self.assertFalse(oben_dunkel(seiten[1].jpeg))

    def test_ohne_drehung_einstellung(self):
        seiten, _ = S.seiten_aufbereiten([seite("oben")] * 2, duplex=True, rueckseiten_drehen=False, leerseiten="aus")
        self.assertEqual([s.gedreht for s in seiten], [0, 0])

    def test_einseitig_hat_keine_rueckseiten(self):
        seiten, _ = S.seiten_aufbereiten([seite("text")] * 3, duplex=False, rueckseiten_drehen=True)
        self.assertFalse(any(s.rueckseite for s in seiten))

    def test_ungerade_zahl_warnt(self):
        _, w = S.seiten_aufbereiten([seite("text")] * 3, duplex=True)
        self.assertEqual(len(w), 1)

    def test_leerseiten_modi(self):
        j = [seite("text"), seite("leer"), seite("text")]
        a, _ = S.seiten_aufbereiten(j, leerseiten="aus")
        self.assertEqual([s.leer for s in a], [False, False, False])
        m, _ = S.seiten_aufbereiten(j, leerseiten="markieren")
        self.assertEqual([s.leer for s in m], [False, True, False])
        self.assertEqual(len(m), 3)
        e, _ = S.seiten_aufbereiten(j, leerseiten="entfernen")
        self.assertEqual([s.nr for s in e], [1, 3])          # Nummer bleibt die Scanposition
        with self.assertRaises(S.ScanFehler):
            S.seiten_aufbereiten(j, leerseiten="x")

    def test_drehen_90(self):
        j = seite("text", 1000, 1400)
        r = S.seite_gedreht(j, 90)
        self.assertEqual(S.bild_groesse(r), (1400, 1000))
        self.assertEqual(S.bild_groesse(S.seite_gedreht(j, 180)), (1000, 1400))
        self.assertEqual(S.seite_gedreht(j, 360), j)
        with self.assertRaises(S.ScanFehler):
            S.seite_gedreht(j, 45)

    def test_drehen_erhaelt_dpi(self):
        r = S.seite_gedreht(seite("text"), 90)
        with Image.open(io.BytesIO(r)) as im:
            self.assertEqual(round(im.info["dpi"][0]), 300)

    def test_vorschau_klein(self):
        v = S.vorschau_jpeg(seite("text", 2000, 2800), 300)
        b, h = S.bild_groesse(v)
        self.assertLessEqual(max(b, h), 300)
        self.assertLess(len(v), 60000)

    def test_schreiben(self):
        tmp = tempfile.mkdtemp(prefix="scantest_")
        self.addCleanup(shutil.rmtree, tmp, True)
        seiten, _ = S.seiten_aufbereiten([seite("text"), seite("text")])
        pfade = S.seiten_schreiben(seiten, Path(tmp) / "unter", "scan")
        self.assertEqual([p.name for p in pfade], ["0001__scan.jpg", "0002__scan.jpg"])
        self.assertTrue(all(p.read_bytes()[:2] == b"\xff\xd8" for p in pfade))


class SicherheitsTests(unittest.TestCase):
    def test_keine_abschaltung_der_zertifikatpruefung(self):
        text = Path(S.__file__).read_text(encoding="utf-8")
        # Muster werden zusammengesetzt, damit dieser Test sich nicht selbst findet
        verboten = ["CERT" + "_NONE", "check_hostname" + " = False", "_create_unverified" + "_context",
                    "urlo" + "pen", "verify" + "=False", "_create_default_https" + "_context"]
        for v in verboten:
            self.assertNotIn(v, text, v)

    def test_keine_privaten_angaben_im_modul_und_test(self):
        eigene = [Path(S.__file__), Path(__file__)]
        muster = [re.compile(r"\b192\.168\.\d+\.\d+\b"), re.compile(r"[A-Za-z]:\\Users\\"),
                  re.compile(r"/home/[a-z]+"), re.compile("EPS" + "ON0", re.IGNORECASE)]
        for p in eigene:
            text = p.read_text(encoding="utf-8")
            for m in muster:
                self.assertIsNone(m.search(text), f"{p.name}: {m.pattern}")


if __name__ == "__main__":
    unittest.main()

# ------------------------------------------------------------------ Geraetesuche (mDNS, 1.4)
import socket
import struct


def _n(name):
    return b"".join(bytes([len(x)]) + x.encode() for x in name.strip(".").split(".")) + b"\x00"


def _rr(name, typ, rdata):
    return _n(name) + struct.pack("!HHIH", typ, 1, 120, len(rdata)) + rdata


def _antwort(eintraege):
    return struct.pack("!HHHHHH", 0, 0x8400, 0, len(eintraege), 0, 0) + b"".join(eintraege)


INST = "Testgeraet 123._uscan._tcp.local"
INST_S = "Testgeraet 123._uscans._tcp.local"
HOST = "testgeraet123.local"


def _ptr(dienst, inst):
    return _rr(dienst, 12, _n(inst))


def _srv(inst, port):
    return _rr(inst, 33, struct.pack("!HHH", 0, 0, port) + _n(HOST))


def _txt(inst, **kv):
    daten = b"".join(bytes([len(f"{k}={v}")]) + f"{k}={v}".encode() for k, v in kv.items())
    return _rr(inst, 16, daten)


def _a(ip):
    return _rr(HOST, 1, socket.inet_aton(ip))


class _Responder:
    """Simulierter mDNS-Teilnehmer auf 127.0.0.1: antwortet unicast auf jede Anfrage."""
    def __init__(self, antwort_fuer):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.settimeout(0.2)
        self.port = self.sock.getsockname()[1]
        self.antwort_fuer = antwort_fuer
        self.anfragen = []
        self._stop = False
        self.th = threading.Thread(target=self._lauf, daemon=True)
        self.th.start()

    def _lauf(self):
        while not self._stop:
            try:
                daten, von = self.sock.recvfrom(2000)
            except OSError:
                continue
            fragen, pos = [], 12
            for _ in range(struct.unpack("!H", daten[4:6])[0]):
                teile = []
                while daten[pos]:
                    teile.append(daten[pos + 1:pos + 1 + daten[pos]].decode())
                    pos += 1 + daten[pos]
                typ = struct.unpack("!H", daten[pos + 1:pos + 3])[0]
                fragen.append((".".join(teile), typ))
                pos += 5
            self.anfragen.append(fragen)
            for paket in self.antwort_fuer(fragen):
                self.sock.sendto(paket, von)

    def close(self):
        self._stop = True
        self.th.join(2)
        self.sock.close()


class GeraeteSucheTests(unittest.TestCase):
    def suche(self, antwort_fuer, dauer=1.0):
        r = _Responder(antwort_fuer)
        try:
            return S.geraete_suchen(dauer, ("127.0.0.1", r.port), ["127.0.0.1"]), r
        finally:
            r.close()

    def test_vollstaendige_antwort(self):
        def ant(fragen):
            if ("_uscan._tcp.local", 12) in fragen:
                return [_antwort([_ptr("_uscan._tcp.local", INST), _srv(INST, 80), _txt(INST, ty="Testgeraet TX-1", rs="eSCL"), _a("192.0.2.77")]),
                        _antwort([_ptr("_uscans._tcp.local", INST_S), _srv(INST_S, 443), _txt(INST_S, ty="Testgeraet TX-1"), _a("192.0.2.77")])]
            return []
        g, _r = self.suche(ant)
        self.assertEqual(len(g), 1)
        self.assertEqual((g[0]["adresse"], g[0]["modell"], g[0]["name"]), ("192.0.2.77", "Testgeraet TX-1", "Testgeraet 123"))
        self.assertEqual((g[0]["port_http"], g[0]["port_https"]), (80, 443))
        self.assertEqual(g[0]["vorschlag"], {"port": 443, "https": True})

    def test_nur_zeiger_dann_wird_nachgefragt(self):
        def ant(fragen):
            if ("_uscan._tcp.local", 12) in fragen:
                return [_antwort([_ptr("_uscan._tcp.local", INST)])]
            if (INST, 33) in fragen:
                return [_antwort([_srv(INST, 8080), _txt(INST, ty="Nur Zeiger")])]
            if (HOST, 1) in fragen:
                return [_antwort([_a("192.0.2.88")])]
            return []
        g, r = self.suche(ant, dauer=2.0)
        self.assertEqual(len(g), 1, r.anfragen)
        self.assertEqual((g[0]["adresse"], g[0]["port_http"], g[0]["vorschlag"]), ("192.0.2.88", 8080, {"port": 8080, "https": False}))

    def test_ohne_adresseintrag_gilt_die_absenderadresse(self):
        def ant(fragen):
            if ("_uscan._tcp.local", 12) in fragen:
                return [_antwort([_ptr("_uscan._tcp.local", INST), _srv(INST, 80)])]
            return []
        g, _r = self.suche(ant)
        self.assertEqual([x["adresse"] for x in g], ["127.0.0.1"])

    def test_nichts_gefunden(self):
        g, _r = self.suche(lambda f: [], dauer=0.6)
        self.assertEqual(g, [])

    def test_muell_und_schleifen_werden_ignoriert(self):
        schleife = struct.pack("!HHHHHH", 0, 0x8400, 0, 1, 0, 0) + b"\xc0\x0c" + struct.pack("!HHIH", 12, 1, 1, 0)
        abgeschnitten = _antwort([_ptr("_uscan._tcp.local", INST)])[:-6]
        def ant(_fragen):
            return [b"\x00\x01", b"\xff" * 40, schleife, abgeschnitten,
                    _antwort([_ptr("_uscan._tcp.local", INST), _srv(INST, 80), _a("192.0.2.5")])]
        g, _r = self.suche(ant)
        self.assertEqual([x["adresse"] for x in g], ["192.0.2.5"])

    def test_dns_lesen_kompression_und_grenzen(self):
        self.assertEqual(S._dns_lesen(b""), [])
        self.assertEqual(S._dns_lesen(b"\x00" * 12), [])         # keine Antwort (Flag fehlt)
        with self.assertRaises(ValueError):
            S._dns_name_lesen(b"\x00" * 12 + b"\xc0\x0c", 12)    # zeigt auf sich selbst

    def test_keine_schnittstelle_meldet_fehler(self):
        with self.assertRaises(S.ScanFehler):
            S.geraete_suchen(0.5, ("127.0.0.1", 9), ["256.0.0.1"])

def _aaaa(ip):
    return _rr(HOST, 28, socket.inet_pton(socket.AF_INET6, ip))


def _v6_geht():
    try:
        with socket.socket(socket.AF_INET6, socket.SOCK_DGRAM) as x:
            x.bind(("::1", 0))
        return True
    except OSError:
        return False


class _ResponderV6(_Responder):
    """Wie _Responder, aber auf ::1 (IPv6)."""
    def __init__(self, antwort_fuer):
        self.sock = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM)
        self.sock.bind(("::1", 0))
        self.sock.settimeout(0.2)
        self.port = self.sock.getsockname()[1]
        self.antwort_fuer = antwort_fuer
        self.anfragen = []
        self._stop = False
        self.th = threading.Thread(target=self._lauf, daemon=True)
        self.th.start()


class GeraeteSucheIPv6Tests(unittest.TestCase):
    """1.4.0: Geraete, die sich nur ueber IPv6 melden (HP OfficeJet Pro 8730: nur AAAA-Eintraege, kein A)."""

    def test_aaaa_wird_gelesen(self):
        e = S._dns_lesen(_antwort([_aaaa("fd28:f136:91ac:0:60e:3cff:fe77:3da8")]))
        self.assertEqual(e, [(HOST, 28, "fd28:f136:91ac:0:60e:3cff:fe77:3da8")])
        self.assertEqual(S._dns_lesen(_antwort([_rr(HOST, 28, b"\x01\x02")])), [])      # falsche Laenge: ignoriert

    def test_klassen(self):
        k = S._v6_klasse
        self.assertEqual((k("fd28:f136:91ac:0:60e::1"), k("fc00::1"), k("fe80::1%wlp3s0"), k("fe80::1")), (0, 0, 1, 1))
        self.assertEqual((k("2003:f6:5f2d:2100::1"), k("::1"), k("ff02::fb"), k("::"), k("kein"), k("192.0.2.1")), (2, 9, 9, 9, 9, 9))

    def test_zone_nur_fuer_link_lokal(self):
        self.assertEqual(S._mit_zone("fe80::1", "wlp3s0"), "fe80::1%wlp3s0")
        self.assertEqual(S._mit_zone("fe80::1%x", "wlp3s0"), "fe80::1%x")
        self.assertEqual(S._mit_zone("fd28::1", "wlp3s0"), "fd28::1")
        self.assertEqual(S._mit_zone("fe80::1", ""), "fe80::1")

    def test_reihenfolge_ipv4_privat_linklokal_oeffentlich(self):
        r = S._adressen_ordnen(["192.0.2.1"], ["2003:f6::1", "fe80::1%a", "fd28::1", "::1"])
        self.assertEqual(r, ["192.0.2.1", "fd28::1", "fe80::1%a", "2003:f6::1"])
        self.assertEqual(S._adressen_ordnen([], []), [])

    @unittest.skipUnless(_v6_geht(), "IPv6 nicht verfuegbar")
    def test_probe_waehlt_erste_erreichbare(self):
        srv = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
        srv.bind(("::1", 0))
        srv.listen(1)
        try:
            port = srv.getsockname()[1]
            tot = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
            tot.bind(("::1", 0))                       # gebunden, aber ohne listen: Verbindung wird abgelehnt
            totport = tot.getsockname()[1]
            self.assertEqual(S._erste_erreichbare(["::1", "fd00::dead"], port, 0.3), "::1")
            # erster Kandidat antwortet nicht auf diesem Port, zweiter schon: gleiche Adresse, anderer Port -> hier nur Reihenfolge pruefen
            self.assertEqual(S._erste_erreichbare(["::1"], totport, 0.3), "::1")                # eine Adresse: ohne Probe
            self.assertEqual(S._erste_erreichbare(["::1", "::1"], totport, 0.3), "::1")         # keine antwortet: die erste
            self.assertEqual(S._erste_erreichbare(["192.0.2.9", "::1"], port, 0.3), "192.0.2.9")  # IPv4 vorn: keine Probe
            tot.close()
        finally:
            srv.close()

    @unittest.skipIf(os.name == "nt", "Schnittstelle lo (Index 1) und Adressen wie fe80::…%lo gibt es nur unter Linux; unter Windows ungeprueft")
    @unittest.skipUnless(_v6_geht(), "IPv6 nicht verfuegbar")
    def test_nur_ipv6_geraet_wird_gefunden(self):
        def ant(fragen):
            if ("_uscan._tcp.local", 12) in fragen:
                return [_antwort([_ptr("_uscan._tcp.local", INST), _srv(INST, 8080), _txt(INST, ty="HP Testgeraet", rs="eSCL"),
                                  _aaaa("fe80::60e:3cff:fe77:3da8"), _aaaa("2003:f6:5f2d:2100:60e:3cff:fe77:3da8"),
                                  _aaaa("fd28:f136:91ac:0:60e:3cff:fe77:3da8")]),
                        _antwort([_ptr("_uscans._tcp.local", INST_S), _srv(INST_S, 443), _txt(INST_S, ty="HP Testgeraet")])]
            return []
        r = _ResponderV6(ant)
        real = S._erste_erreichbare
        S._erste_erreichbare = lambda k, p, *a: k[0]
        try:
            g = S.geraete_suchen(1.5, ("127.0.0.1", 9), [], ipv6=True, ziel_v6=("::1", r.port), schnittstellen_v6=[(1, "lo")])
        finally:
            S._erste_erreichbare = real
            r.close()
        self.assertEqual(len(g), 1, r.anfragen)
        self.assertEqual(g[0]["adresse"], "fd28:f136:91ac:0:60e:3cff:fe77:3da8")        # privat vor link-lokal vor oeffentlich
        self.assertEqual((g[0]["modell"], g[0]["port_http"], g[0]["port_https"]), ("HP Testgeraet", 8080, 443))

    @unittest.skipIf(os.name == "nt", "Schnittstelle lo (Index 1) und Adressen wie fe80::…%lo gibt es nur unter Linux; unter Windows ungeprueft")
    @unittest.skipUnless(_v6_geht(), "IPv6 nicht verfuegbar")
    def test_linklokale_adresse_bekommt_die_schnittstelle(self):
        def ant(fragen):
            if ("_uscan._tcp.local", 12) in fragen:
                return [_antwort([_ptr("_uscan._tcp.local", INST), _srv(INST, 8080), _aaaa("fe80::60e:3cff:fe77:3da8")])]
            return []
        r = _ResponderV6(ant)
        try:
            g = S.geraete_suchen(1.2, ("127.0.0.1", 9), [], ipv6=True, ziel_v6=("::1", r.port), schnittstellen_v6=[(1, "lo")])
        finally:
            r.close()
        self.assertEqual([x["adresse"] for x in g], ["fe80::60e:3cff:fe77:3da8%lo"])

    def test_ohne_adressen_und_ohne_v6_bleibt_ipv4_wie_bisher(self):
        """Tests und Aufrufer mit eigener Adressliste bekommen keine IPv6-Sockets (kein Netzverkehr ins echte Netz)."""
        with self.assertRaises(S.ScanFehler):
            S.geraete_suchen(0.5, ("127.0.0.1", 9), ["256.0.0.1"])
        with self.assertRaises(S.ScanFehler):
            S.geraete_suchen(0.5, ("127.0.0.1", 9), ["256.0.0.1"], ipv6=True, schnittstellen_v6=[])


class BildwerteNegativTests(unittest.TestCase):
    """0.10.10: Der Epson ET-4950 meldet Helligkeit/Kontrast als -100..100 (Normal 0); Gamma meldet er nicht."""

    def _caps(self, extra: str) -> bytes:
        i = CAPS.rindex("</scan:ScannerCapabilities>")
        k = CAPS.index("<scan:BrightnessSupport>")
        return (CAPS[:k] + extra + CAPS[i:]).encode()

    def test_bereich_minus100_bis_100(self):
        x = self._caps("<scan:BrightnessSupport><scan:Min>-100</scan:Min><scan:Max>100</scan:Max><scan:Normal>0</scan:Normal>"
                       "<scan:Step>1</scan:Step></scan:BrightnessSupport>"
                       "<scan:ContrastSupport><scan:Min>-100</scan:Min><scan:Max>100</scan:Max><scan:Normal>0</scan:Normal>"
                       "</scan:ContrastSupport>")
        f = S.faehigkeiten_lesen(x)
        self.assertEqual(f.zusatz(), {"bildwerte": ["helligkeit", "kontrast"]})
        self.assertEqual(f.bildwerte["helligkeit"], (-100, 0, 100))
        self.assertEqual(f.umrechnen("helligkeit", 50), 50)
        self.assertEqual(f.umrechnen("kontrast", -100), -100)
        self.assertIsNone(f.umrechnen("helligkeit", 0))

    def test_unsinnige_bereiche_bleiben_verworfen(self):
        for lo, hi, n in (("5", "5", "5"), ("10", "-10", "0"), ("-100", "100", "500"), ("-100", "100", "-200")):
            x = self._caps(f"<scan:BrightnessSupport><scan:Min>{lo}</scan:Min><scan:Max>{hi}</scan:Max>"
                           f"<scan:Normal>{n}</scan:Normal></scan:BrightnessSupport>")
            self.assertEqual(S.faehigkeiten_lesen(x).bildwerte, {}, (lo, hi, n))

    def test_normal_fehlt_dann_mitte(self):
        x = self._caps("<scan:BrightnessSupport><scan:Min>-100</scan:Min><scan:Max>100</scan:Max></scan:BrightnessSupport>")
        self.assertEqual(S.faehigkeiten_lesen(x).bildwerte["helligkeit"], (-100, 0, 100))


class BildAnpassenTests(unittest.TestCase):
    """0.10.11: Helligkeit/Kontrast/Gamma nach dem Scan (Scan-Modul 1.7)."""

    @staticmethod
    def grau(wert=128, b=200, h=120):
        puffer = io.BytesIO()
        Image.new("L", (b, h), wert).save(puffer, "JPEG", quality=95, dpi=(300, 300))
        return puffer.getvalue()

    mittel = staticmethod(grau_mittel)

    def test_ohne_aenderung_kommt_das_original_zurueck(self):
        j = self.grau()
        self.assertIs(S.bild_anpassen(j), j)
        self.assertIs(S.bild_anpassen(j, 0, 0, 0), j)

    def test_helligkeit_und_gamma_richtung(self):
        j = self.grau(100)
        m0 = self.mittel(j)
        self.assertGreater(self.mittel(S.bild_anpassen(j, 50)), m0 + 10)
        self.assertLess(self.mittel(S.bild_anpassen(j, -50)), m0 - 10)
        self.assertGreater(self.mittel(S.bild_anpassen(j, 0, 0, 50)), m0 + 10)
        self.assertLess(self.mittel(S.bild_anpassen(j, 0, 0, -50)), m0 - 10)

    def test_kontrast_spreizt_um_den_mittelwert(self):
        im = Image.new("L", (100, 40), 100)
        im.paste(160, (50, 0, 100, 40))
        puffer = io.BytesIO()
        im.save(puffer, "JPEG", quality=95)
        j = puffer.getvalue()

        def spanne(x: bytes) -> int:
            lo, hi = grau_spanne(x)
            return hi - lo
        self.assertGreater(spanne(S.bild_anpassen(j, 0, 60)), spanne(j) + 15)
        self.assertLess(spanne(S.bild_anpassen(j, 0, -60)), spanne(j) - 15)

    def test_farbbild_bleibt_farbig_und_dpi_bleibt(self):
        puffer = io.BytesIO()
        Image.new("RGB", (60, 40), (200, 50, 50)).save(puffer, "JPEG", dpi=(300, 300))
        neu = S.bild_anpassen(puffer.getvalue(), 30, 20, 10)
        with Image.open(io.BytesIO(neu)) as im:
            self.assertEqual(im.mode, "RGB")
            self.assertEqual(round(im.info["dpi"][0]), 300)
            punkt: Any = im.getpixel((5, 5))
        self.assertGreater(punkt[0], punkt[1] + 60)           # rot bleibt deutlich vor grün

    def test_werte_werden_geprueft(self):
        j = self.grau()
        schlechte: list[Any] = [101, -101, "x", 5.5e9]
        for schlecht in schlechte:
            with self.assertRaises(S.ScanFehler, msg=str(schlecht)):
                S.bild_anpassen(j, schlecht)

    def test_schwarzweiss_helligkeit_verschiebt_den_schwellwert(self):
        im = Image.new("L", (200, 200), 235)
        d = ImageDraw.Draw(im)
        for i in range(0, 200, 20):
            d.rectangle((i, 0, i + 9, 199), fill=40 + int(i * 0.9))      # Streifen von dunkel bis hellgrau
        puffer = io.BytesIO()
        im.save(puffer, "JPEG", quality=95)
        j = puffer.getvalue()

        def schwarz(h: int) -> int:
            return dunkle_pixel(S.bild_anpassen(j, h, 0, 0, True))
        self.assertGreater(schwarz(-80), schwarz(0))
        self.assertGreater(schwarz(0), schwarz(80))
        self.assertEqual(dunkle_pixel(S.bild_anpassen(j, 0, 50, 50, True)), schwarz(0))      # Kontrast/Gamma entfallen

    def test_vorschau_mit_anpassung(self):
        j = self.grau(100, 400, 300)
        hell = S.vorschau_jpeg(j, 100, 60)
        normal = S.vorschau_jpeg(j, 100)
        self.assertGreater(self.mittel(hell), self.mittel(normal) + 10)
        sw = S.vorschau_jpeg(self.grau(100, 400, 300), 100, 0, 0, 0, True)
        self.assertTrue(sw)


# ------------------------------------------------------------------ Schwarzweiss (1.5)
class SchwarzweissTests(unittest.TestCase):
    """Der Epson lehnt BlackAndWhite1 mit JPEG ab (HTTP 409): gesendet wird Graustufen, Schwarzweiss macht das Programm."""

    def test_auftrag_sendet_graustufen_statt_blackandwhite1(self):
        xml = S.Auftrag("einzug", False, "sw", 300).xml().decode()
        self.assertIn("<scan:ColorMode>Grayscale8</scan:ColorMode>", xml)
        self.assertNotIn("BlackAndWhite1", xml)
        self.assertIn("<scan:ColorMode>RGB24</scan:ColorMode>", S.Auftrag("einzug", False, "farbe", 300).xml().decode())

    def test_schwarzweiss_wird_auch_ohne_blackandwhite1_angeboten(self):
        f = S.faehigkeiten_lesen(CAPS.encode())
        self.assertIn("sw", f.optionen()["einzug"]["farben"])

    def test_seite_wird_rein_schwarzweiss(self):
        werte = grau_werte(S.seite_schwarzweiss(seite("text")))
        self.assertTrue(werte <= set(range(12)) | set(range(244, 256)), sorted(werte)[:10])
        self.assertTrue(any(v < 12 for v in werte) and any(v > 244 for v in werte))      # Text bleibt schwarz, Papier weiss

    def test_flache_seite_wird_ganz_weiss(self):
        for art in ("leer", "geist"):
            self.assertGreater(grau_spanne(S.seite_schwarzweiss(seite(art)))[0], 244, art)

    def test_leerseite_wird_vor_der_umwandlung_erkannt(self):
        seiten, _ = S.seiten_aufbereiten([seite("text"), seite("leer")], schwarzweiss=True)
        self.assertEqual([s.leer for s in seiten], [False, True])
        self.assertLess(grau_spanne(seiten[0].jpeg)[0], 12)

    def test_schwelle_ist_parameter(self):
        """0.10.15: Standard 0,085 %; eine andere Schwelle ändert die Markierung."""
        self.assertAlmostEqual(S.LEER_ANTEIL, 0.00085)
        j = [seite("text"), seite("leer")]
        tinte = [q.tinte for q in S.seiten_aufbereiten(j, leerseiten="markieren")[0]]
        hoch, _ = S.seiten_aufbereiten(j, leerseiten="markieren", leer_anteil=1.0)
        self.assertTrue(all(q.leer for q in hoch))
        null, _ = S.seiten_aufbereiten(j, leerseiten="markieren", leer_anteil=0.0)
        self.assertFalse(any(q.leer for q in null))
        zw, _ = S.seiten_aufbereiten(j, leerseiten="markieren", leer_anteil=(tinte[0] + tinte[1]) / 2)
        self.assertEqual([q.leer for q in zw], [False, True])

    def test_tinten_anteil_wird_je_seite_mitgegeben(self):
        """0.10.14: Jede Seite trägt den gemessenen Tinten-Anteil (auch bei „aus“); leer folgt der Schwelle."""
        j = [seite("text"), seite("leer"), seite("text")]
        for modus in ("markieren", "aus", "entfernen"):
            seiten, _ = S.seiten_aufbereiten(j, duplex=True, leerseiten=modus)
            for q in seiten:
                self.assertAlmostEqual(q.tinte, S.tinten_anteil(j[q.nr - 1]) if not q.gedreht else q.tinte, places=6)
                self.assertGreaterEqual(q.tinte, 0.0, modus)
            if modus == "markieren":
                self.assertEqual([q.leer for q in seiten], [q.tinte < S.LEER_ANTEIL for q in seiten])
            if modus == "aus":
                self.assertFalse(any(q.leer for q in seiten))
            if modus == "entfernen":
                self.assertEqual([q.nr for q in seiten], [1, 3])

    def test_rueckseite_wird_nach_dem_drehen_gemessen(self):
        j = [seite("text"), seite("text")]
        seiten, _ = S.seiten_aufbereiten(j, duplex=True, rueckseiten_drehen=True)
        gedreht = S.seite_gedreht(j[1], 180)
        self.assertAlmostEqual(seiten[1].tinte, S.tinten_anteil(gedreht), places=6)
        self.assertEqual(seiten[1].gedreht, 180)

    def test_ohne_schwarzweiss_bleibt_alles_wie_es_war(self):
        j = seite("text")
        seiten, _ = S.seiten_aufbereiten([j])
        self.assertEqual(seiten[0].jpeg, j)
