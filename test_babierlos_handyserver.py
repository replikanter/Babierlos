# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests des Handy-Zuhoerers (Stufe 4, 1.11.0): HTTPS nur waehrend einer Sitzung, nur POST /up, GET / und POST /fertig.

Alles laeuft ueber 127.0.0.1 mit echtem TLS (Zertifikat der Sitzung als Vertrauensanker).
Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
"""
import http.client
import io
import json
import socket
import ssl
import threading
import time
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

import babierlos_handy as HD
import babierlos_handyserver as HS
import babierlos_zert as ZE

try:
    import cryptography  # noqa: F401
except ImportError:      # pragma: no cover
    cryptography = None


def _jpeg(w=20, h=10):
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (w, h), (10, 120, 30)).save(b, "JPEG")
    return b.getvalue()


def _png():
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (8, 8), (0, 0, 255)).save(b, "PNG")
    return b.getvalue()


class Uhr:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


@unittest.skipIf(cryptography is None, "cryptography nicht installiert")
class Basis(unittest.TestCase):
    def starte(self, **kw):
        import tempfile
        self.tmp = Path(tempfile.mkdtemp(prefix="bl_hs_test_"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, True))
        self.uhr = Uhr()
        sk = {k: kw.pop(k) for k in list(kw) if k in ("dauer_s", "max_fehl", "max_datei", "max_dateien", "max_gesamt", "max_pixel")}
        self.sitzung = HD.Sitzung(self.tmp / "handy", uhr=self.uhr, **sk)
        self.zert = ZE.erzeuge(["127.0.0.1"])
        self.fertig_gemeldet = []
        self.dienst = HS.HandyDienst(self.sitzung, self.zert, adresse="127.0.0.1", bei_fertig=self.fertig_gemeldet.append,
                                     seite=lambda: "<html><body>Seite</body></html>", **kw)
        self.dienst.starten()
        self.addCleanup(self.dienst.beenden)
        self.port = self.dienst.port
        self.ctx = ssl.create_default_context(cafile=self.zert.zertifikat)
        return self.dienst

    def anfrage(self, methode, pfad, body=None, kopf=None, ctx=None):
        c = http.client.HTTPSConnection("127.0.0.1", self.port, context=ctx or self.ctx, timeout=10)
        try:
            c.request(methode, pfad, body=body, headers=kopf or {})
            r = c.getresponse()
            return r.status, dict(r.getheaders()), r.read()
        finally:
            c.close()

    def up(self, daten, marke=None, kopf=None):
        m = self.sitzung.marke if marke is None else marke
        return self.anfrage("POST", f"/up?m={m}", daten, kopf)


class TestSeiten(Basis):
    def test_startseite_mit_marke(self):
        self.starte()
        st, kopf, body = self.anfrage("GET", f"/?m={self.sitzung.marke}")
        self.assertEqual(st, 200)
        self.assertIn(b"Seite", body)
        self.assertTrue(kopf["Content-Type"].startswith("text/html"))

    def test_seite_oeffnen_startet_zeit_neu(self):
        """21.12.2026: Öffnen der Seite mit gültigem Code startet die Restzeit neu; ein falscher Code nicht."""
        self.starte(dauer_s=100)
        self.uhr.t += 90
        self.anfrage("GET", "/?m=falsch")
        self.assertEqual(self.sitzung.verbleibend(), 10)
        self.assertEqual(self.anfrage("GET", f"/?m={self.sitzung.marke}")[0], 200)
        self.assertEqual(self.sitzung.verbleibend(), 100)

    def test_ohne_oder_falsche_marke_403(self):
        self.starte()
        for pfad in ("/", "/?m=", "/?m=falsch", "/?x=" + self.sitzung.marke):
            st, _, body = self.anfrage("GET", pfad)
            self.assertEqual(st, 403, pfad)
            self.assertNotIn(b"Seite", body)

    def test_alles_andere_ist_404_auch_mit_marke(self):
        self.starte()
        m = self.sitzung.marke
        for methode, pfad in (("GET", f"/up?m={m}"), ("GET", f"/index.html?m={m}"), ("GET", f"/../etc/passwd?m={m}"),
                              ("GET", f"/api/dokumente?m={m}"), ("POST", f"/?m={m}"), ("DELETE", f"/up?m={m}"),
                              ("PUT", f"/up?m={m}"), ("GET", "/favicon.ico"), ("POST", f"/fertig/x?m={m}")):
            st, _, _ = self.anfrage(methode, pfad, b"x" if methode in ("POST", "PUT") else None)
            self.assertIn(st, (404, 501), (methode, pfad))
        self.assertEqual(self.sitzung.zaehler, 0)

    def test_antwortkopf(self):
        self.starte()
        st, kopf, _ = self.anfrage("GET", f"/?m={self.sitzung.marke}")
        self.assertEqual(kopf.get("Cache-Control"), "no-store")
        self.assertEqual(kopf.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(kopf.get("Referrer-Policy"), "no-referrer")
        self.assertIn("default-src 'none'", kopf.get("Content-Security-Policy", ""))
        for k in ("Server", "X-Powered-By"):
            self.assertNotIn("Python", kopf.get(k, ""))
            self.assertNotIn("BaseHTTP", kopf.get(k, ""))
        self.assertNotIn("Access-Control-Allow-Origin", kopf)


class TestUpload(Basis):
    def test_upload_ok(self):
        self.starte()
        st, _, body = self.up(_jpeg())
        self.assertEqual(st, 200)
        j = json.loads(body)
        self.assertTrue(j["ok"])
        self.assertEqual(j["n"], 1)
        self.assertEqual(self.sitzung.zaehler, 1)
        self.assertEqual(json.loads(self.up(_png())[2])["n"], 2)

    def test_falsche_marke_speichert_nichts(self):
        self.starte()
        st, _, body = self.up(_jpeg(), marke="falsch")
        self.assertEqual(st, 403)
        self.assertEqual(json.loads(body), {"ok": False, "code": "marke"})
        self.assertEqual(self.sitzung.zaehler, 0)

    def test_fehlercodes_und_status(self):
        self.starte(max_datei=len(_jpeg()) + 10)
        self.assertEqual(self.up(b"MZ" + b"\0" * 50)[0], 415)
        self.assertEqual(self.up(b"")[0], 400)
        gross = _jpeg(400, 400)
        self.assertGreater(len(gross), len(_jpeg()) + 10)
        self.assertEqual(self.up(gross)[0], 413)
        self.assertEqual(self.sitzung.zaehler, 0)

    def test_zu_grosse_laenge_wird_nicht_gelesen(self):
        self.starte(max_datei=1000)
        c = http.client.HTTPSConnection("127.0.0.1", self.port, context=self.ctx, timeout=10)
        c.putrequest("POST", f"/up?m={self.sitzung.marke}")
        c.putheader("Content-Length", str(10 ** 9))
        c.endheaders()                                    # kein Body gesendet; der Server muss trotzdem sofort antworten
        r = c.getresponse()
        self.assertEqual(r.status, 413)
        c.close()

    def test_ohne_laenge_und_chunked_abgelehnt(self):
        self.starte()
        c = http.client.HTTPSConnection("127.0.0.1", self.port, context=self.ctx, timeout=10)
        c.putrequest("POST", f"/up?m={self.sitzung.marke}")
        c.endheaders()
        self.assertEqual(c.getresponse().status, 411)
        c.close()
        c = http.client.HTTPSConnection("127.0.0.1", self.port, context=self.ctx, timeout=10)
        c.putrequest("POST", f"/up?m={self.sitzung.marke}")
        c.putheader("Transfer-Encoding", "chunked")
        c.endheaders()
        self.assertEqual(c.getresponse().status, 411)
        c.close()
        c = http.client.HTTPSConnection("127.0.0.1", self.port, context=self.ctx, timeout=10)
        c.putrequest("POST", f"/up?m={self.sitzung.marke}")
        c.putheader("Content-Length", "-5")
        c.endheaders()
        self.assertEqual(c.getresponse().status, 400)
        c.close()
        self.assertEqual(self.sitzung.zaehler, 0)

    def test_zu_wenig_body_wird_nach_der_lesezeit_abgebrochen(self):
        self.starte(lese_zeit=1.5)
        c = http.client.HTTPSConnection("127.0.0.1", self.port, context=self.ctx, timeout=10)
        c.putrequest("POST", f"/up?m={self.sitzung.marke}")
        c.putheader("Content-Length", "5000")
        c.endheaders()
        c.send(b"\xff\xd8\xff" + b"0" * 100)              # weniger als angekuendigt, dann Schweigen
        t0 = time.time()
        r = c.getresponse()
        self.assertEqual(r.status, 408)
        self.assertLess(time.time() - t0, 5)
        c.close()
        self.assertEqual(self.sitzung.zaehler, 0)

    def test_falsche_marke_liest_den_body_nicht(self):
        self.starte(lese_zeit=30)
        c = http.client.HTTPSConnection("127.0.0.1", self.port, context=self.ctx, timeout=10)
        c.putrequest("POST", "/up?m=falsch")
        c.putheader("Content-Length", "5000")
        c.endheaders()                                    # Body kommt nie; die Antwort muss trotzdem sofort da sein
        t0 = time.time()
        self.assertEqual(c.getresponse().status, 403)
        self.assertLess(time.time() - t0, 3)
        c.close()

    def test_laenge_und_chunked_zusammen_abgelehnt(self):
        self.starte()
        c = http.client.HTTPSConnection("127.0.0.1", self.port, context=self.ctx, timeout=10)
        c.putrequest("POST", f"/up?m={self.sitzung.marke}")
        c.putheader("Content-Length", "4")
        c.putheader("Transfer-Encoding", "chunked")
        c.endheaders()
        self.assertEqual(c.getresponse().status, 411)
        c.close()
        self.assertEqual(self.sitzung.zaehler, 0)

    def test_parallele_uploads(self):
        self.starte()
        codes = []

        def los():
            codes.append(self.up(_jpeg())[0])
        t = [threading.Thread(target=los) for _ in range(8)]
        [x.start() for x in t]
        [x.join() for x in t]
        self.assertEqual(codes, [200] * 8)
        self.assertEqual(self.sitzung.zaehler, 8)

    def test_sperre_nach_fehlversuchen_beendet_den_zuhoerer(self):
        d = self.starte(max_fehl=3)
        for _ in range(3):
            self.assertEqual(self.up(_jpeg(), marke="x")[0], 403)
        for _ in range(40):
            if not d.aktiv:
                break
            time.sleep(0.1)
        self.assertFalse(d.aktiv)
        self.assertEqual(d.grund, "gesperrt")
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", self.port), timeout=2)
        self.assertEqual(self.sitzung.zaehler, 0)


class TestFertig(Basis):
    def test_fertig_legt_ab_und_meldet(self):
        d = self.starte()
        self.up(_jpeg())
        self.up(_jpeg())
        st, _, body = self.anfrage("POST", f"/fertig?m={self.sitzung.marke}", b"")
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(body), {"ok": True, "dateien": 1})
        self.assertEqual(len(self.fertig_gemeldet), 1)
        liste = self.fertig_gemeldet[0]
        self.assertEqual(len(liste), 1)
        self.assertTrue(Path(liste[0]).is_file())
        self.assertEqual(Path(liste[0]).parent, self.tmp / "handy")

    def test_nach_fertig_geht_nichts_mehr_und_der_port_schliesst(self):
        d = self.starte()
        self.up(_jpeg())
        self.anfrage("POST", f"/fertig?m={self.sitzung.marke}", b"")
        for _ in range(40):
            if not d.aktiv:
                break
            time.sleep(0.1)
        self.assertFalse(d.aktiv)
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", self.port), timeout=2)

    def test_gleichzeitiges_fertig_meldet_nur_einmal(self):
        self.starte()
        self.up(_jpeg())
        echt = self.sitzung.fertig

        def langsam():
            time.sleep(0.4)
            return echt()
        self.sitzung.fertig = langsam
        ergebnisse = []

        def los():
            ergebnisse.append(self.anfrage("POST", f"/fertig?m={self.sitzung.marke}", b"")[0])
        t = [threading.Thread(target=los) for _ in range(3)]
        [x.start() for x in t]
        [x.join() for x in t]
        self.assertEqual(len(self.fertig_gemeldet), 1)
        self.assertEqual(sorted(ergebnisse).count(200), 1)

    def test_fertig_mit_falscher_marke(self):
        self.starte()
        self.up(_jpeg())
        st, _, _ = self.anfrage("POST", "/fertig?m=falsch", b"")
        self.assertEqual(st, 403)
        self.assertEqual(self.fertig_gemeldet, [])
        self.assertEqual(self.sitzung.zaehler, 1)

    def test_fertig_ohne_dateien(self):
        self.starte()
        st, _, body = self.anfrage("POST", f"/fertig?m={self.sitzung.marke}", b"")
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(body), {"ok": True, "dateien": 0})
        self.assertEqual(self.fertig_gemeldet, [[]])


class TestVerbindung(Basis):
    def test_unvertrauter_client_scheitert_ohne_traceback(self):
        d = self.starte()
        err = io.StringIO()
        with redirect_stderr(err):
            with self.assertRaises(ssl.SSLError):
                http.client.HTTPSConnection("127.0.0.1", self.port, context=ssl.create_default_context(), timeout=5).request("GET", "/")
            time.sleep(0.4)
        self.assertEqual(err.getvalue(), "")
        self.assertGreaterEqual(d.status()["tls_abbrueche"], 1)

    def test_klartext_auf_dem_tls_port_liefert_keine_seite(self):
        self.starte()
        s = socket.create_connection(("127.0.0.1", self.port), timeout=3)
        s.sendall(b"GET /?m=" + self.sitzung.marke.encode() + b" HTTP/1.1\r\nHost: x\r\n\r\n")
        try:
            daten = s.recv(2000)
        except OSError:
            daten = b""
        s.close()
        self.assertNotIn(b"Seite", daten)
        self.assertNotIn(b"200 OK", daten)

    def test_schweigender_client_blockiert_andere_nicht(self):
        d = self.starte(handshake_zeit=0.6)
        stumm = socket.create_connection(("127.0.0.1", self.port), timeout=5)
        t0 = time.time()
        st, _, _ = self.anfrage("GET", f"/?m={self.sitzung.marke}")
        self.assertEqual(st, 200)
        self.assertLess(time.time() - t0, 2)
        time.sleep(1.0)
        stumm.settimeout(2)
        try:
            self.assertEqual(stumm.recv(10), b"")           # Server hat aufgelegt
        except (ConnectionResetError, ssl.SSLError):
            pass
        stumm.close()

    def test_grenze_gleichzeitiger_verbindungen(self):
        self.starte(max_verbindungen=2, handshake_zeit=1.5)
        stumm = [socket.create_connection(("127.0.0.1", self.port), timeout=5) for _ in range(2)]
        time.sleep(0.3)
        with self.assertRaises((OSError, http.client.HTTPException)):
            self.anfrage("GET", f"/?m={self.sitzung.marke}")
        time.sleep(1.8)
        st, _, _ = self.anfrage("GET", f"/?m={self.sitzung.marke}")
        self.assertEqual(st, 200)
        for s in stumm:
            s.close()

    def test_fremde_adresse_wird_vor_dem_handshake_abgewiesen(self):
        self.starte()
        with mock.patch.object(HS.HD, "ist_privat", return_value=False):
            with self.assertRaises((OSError, http.client.HTTPException)):
                self.anfrage("GET", f"/?m={self.sitzung.marke}")
        self.assertEqual(self.dienst.status()["abgewiesen"], 1)
        st, _, _ = self.anfrage("GET", f"/?m={self.sitzung.marke}")
        self.assertEqual(st, 200)

    def test_nur_auf_der_angegebenen_adresse(self):
        self.starte()
        self.assertEqual(self.dienst.adresse, "127.0.0.1")
        self.assertGreater(self.port, 1024)


class TestLebenszyklus(Basis):
    def test_ablauf_stoppt_den_zuhoerer(self):
        d = self.starte(dauer_s=60)
        self.assertTrue(d.aktiv)
        self.uhr.t += 61
        for _ in range(40):
            if not d.aktiv:
                break
            time.sleep(0.1)
        self.assertFalse(d.aktiv)
        self.assertEqual(d.grund, "abgelaufen")
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", self.port), timeout=2)

    def test_beenden_wartet_auf_eine_laufende_abschaltung(self):
        """Stoppt gerade die Wache (Zeit um) und der Nutzer drückt gleichzeitig „Beenden“, darf danach nichts mehr „aktiv“ sein
        (sonst hielte ein sofortiger Neustart den sterbenden Dienst für laufend)."""
        original = HS._Server.server_close

        def langsam(srv):
            time.sleep(0.6)
            original(srv)
        d = self.starte(dauer_s=60)
        with mock.patch.object(HS._Server, "server_close", langsam):
            self.uhr.t += 61
            for _ in range(60):
                if d._stopp:
                    break
                time.sleep(0.05)
            self.assertTrue(d._stopp)
            self.assertTrue(d.aktiv)           # Port noch offen: die Wache steckt im langsamen Schließen
            d.beenden()
            self.assertFalse(d.aktiv)

    def test_beenden_raeumt_alles_auf(self):
        d = self.starte()
        self.up(_jpeg())
        z, zw = Path(self.zert.ordner), Path(self.sitzung.zwischenordner)
        d.beenden()
        self.assertFalse(d.aktiv)
        self.assertFalse(z.exists())
        self.assertFalse(zw.exists())
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", self.port), timeout=2)
        self.assertEqual(self.fertig_gemeldet, [])
        d.beenden()                                          # zweimal ist harmlos

    def test_status(self):
        d = self.starte(dauer_s=600)
        self.up(_jpeg())
        self.up(_jpeg(), marke="x")
        s = d.status()
        self.assertTrue(s["aktiv"])
        self.assertEqual(s["zaehler"], 1)
        self.assertEqual(s["fehlversuche"], 1)
        self.assertEqual(s["verbleibend"], 600)
        self.assertEqual(s["port"], self.port)
        self.assertEqual(s["fingerabdruck"], self.zert.fingerabdruck)

    def test_adresse_in_der_url(self):
        d = self.starte()
        self.assertEqual(d.url(), f"https://127.0.0.1:{self.port}/?m={self.sitzung.marke}")

    def test_kein_zweiter_start(self):
        d = self.starte()
        with self.assertRaises(RuntimeError):
            d.starten()


class TestProtokollUndStart(Basis):
    """21.12.2026: 5 s Startzeit (getfqdn) und ein ungeklärtes Ende ohne Protokolleintrag."""

    def test_start_fragt_keinen_netznamen_ab(self):
        with mock.patch.object(socket, "getfqdn", side_effect=AssertionError("getfqdn darf nicht laufen")):
            d = self.starte()
        self.assertTrue(d.aktiv)

    def test_protokoll_nennt_seite_dateien_fertig_und_ende(self):
        zeilen = []
        d = self.starte(protokoll=lambda text, exc=False: zeilen.append(text))
        self.anfrage("GET", f"/?m={self.sitzung.marke}")
        self.up(_jpeg())
        self.up(b"MZ" + b"\x00" * 40)
        self.anfrage("POST", f"/fertig?m={self.sitzung.marke}")
        ende = time.time() + 5
        while d.aktiv and time.time() < ende:
            time.sleep(0.05)
        text = "\n".join(zeilen)
        self.assertIn("Seite auf dem Handy geöffnet", text)
        self.assertIn("Datei 1 angenommen", text)
        self.assertIn("Datei abgelehnt (typ", text)
        self.assertIn("„Fertig“ vom Handy", text)
        self.assertIn("Handy-Übergabe beendet: Grund fertig, angenommen 1", text)


    def test_langsames_ablegen_verliert_keine_dateien(self):
        """21.12.2026: Wache und „Fertig“ dürfen sich nicht überholen (Windows, 3-MB-Foto)."""
        zeilen = []
        d = self.starte(protokoll=lambda text, exc=False: zeilen.append(text))
        self.up(_jpeg())
        self.up(_jpeg(30, 20))
        original = self.sitzung._fotos_zu_pdf

        def langsam(fotos):
            time.sleep(0.8)
            return original(fotos)

        with mock.patch.object(self.sitzung, "_fotos_zu_pdf", side_effect=langsam):
            st, _, body = self.anfrage("POST", f"/fertig?m={self.sitzung.marke}")
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(body)["dateien"], 1)
        self.assertEqual(len(self.fertig_gemeldet), 1)
        self.assertEqual(len(self.fertig_gemeldet[0]), 1)
        self.assertTrue(self.fertig_gemeldet[0][0].exists())
        ende = time.time() + 5
        while d.aktiv and time.time() < ende:
            time.sleep(0.05)
        self.assertEqual(d.status()["grund"], "fertig")
        self.assertNotIn("Fehler beim Abschließen", "\n".join(zeilen))

    def test_fehler_beim_abschliessen_wird_protokolliert(self):
        zeilen = []
        d = self.starte(protokoll=lambda text, exc=False: zeilen.append((text, exc)))
        self.up(_jpeg())
        with mock.patch.object(self.sitzung, "fertig", side_effect=OSError("Platte voll")):
            st, _, _ = self.anfrage("POST", f"/fertig?m={self.sitzung.marke}")
        self.assertEqual(st, 200)
        self.assertIn(("Handy-Übergabe: Fehler beim Abschließen", True), zeilen)
        self.assertEqual(d._interne_fehler, 1)


class TestAdressen(unittest.TestCase):
    def test_filter_und_reihenfolge(self):
        with mock.patch.object(HS, "_kandidaten", return_value=["127.0.0.1", "192.168.1.5", "8.8.8.8", "192.168.1.5",
                                                                   "10.0.0.2", "169.254.3.3", "fe80::1"]):
            self.assertEqual(HS.lan_adressen(), ["192.168.1.5", "10.0.0.2"])

    def test_heimnetz_vor_vpn_und_virtuellen_netzen(self):
        """21.12.2026: Der Nutzer sah bei VPN 10.2.0.2 (Standardroute = VPN-Tunnel) vorausgewählt; das Handy erreicht sie nicht."""
        kand = ["10.2.0.2", "172.22.0.1", "192.168.56.1", "192.168.178.20", "10.0.0.5", "192.168.1.7"]
        with mock.patch.object(HS, "_kandidaten", return_value=kand):
            self.assertEqual(HS.lan_adressen(), ["192.168.178.20", "192.168.1.7", "10.2.0.2", "10.0.0.5", "172.22.0.1", "192.168.56.1"])

    def test_nur_vpn_adresse_bleibt_angeboten(self):
        with mock.patch.object(HS, "_kandidaten", return_value=["10.2.0.2"]):
            self.assertEqual(HS.lan_adressen(), ["10.2.0.2"])

    def test_adressen_werden_kurz_gemerkt(self):
        """21.12.2026: Vorprüfung und Start suchen die Adressen nur einmal (unter Windows mit VPN langsam)."""
        uhr = [1000.0]
        HS._CACHE.update(zeit=None, adressen=[])
        self.addCleanup(HS._CACHE.update, zeit=None, adressen=[])
        with mock.patch.object(HS, "lan_adressen", side_effect=[["192.168.1.5"], ["192.168.1.6"]]) as m:
            self.assertEqual(HS.lan_adressen_gemerkt(lambda: uhr[0]), ["192.168.1.5"])
            uhr[0] += 10
            self.assertEqual(HS.lan_adressen_gemerkt(lambda: uhr[0]), ["192.168.1.5"])
            self.assertEqual(m.call_count, 1)
            uhr[0] += HS.CACHE_S
            self.assertEqual(HS.lan_adressen_gemerkt(lambda: uhr[0]), ["192.168.1.6"])
            self.assertEqual(m.call_count, 2)

    def test_keine_adresse(self):
        with mock.patch.object(HS, "_kandidaten", return_value=["127.0.0.1", "8.8.8.8"]):
            self.assertEqual(HS.lan_adressen(), [])

    def test_echte_abfrage_liefert_nur_private_ipv4(self):
        for a in HS.lan_adressen():
            self.assertTrue(HD.ist_privat(a))
            self.assertNotIn(":", a)
            self.assertFalse(a.startswith("127.") or a.startswith("169.254."))


class TestModul(unittest.TestCase):
    def test_bindet_nie_an_alle_adressen(self):
        q = Path(HS.__file__).read_text(encoding="utf-8")
        for v in ('"0.0.0.0"', "'0.0.0.0'", '""', "INADDR_ANY"):
            self.assertNotIn("(" + v, q)
        self.assertNotIn("0.0.0.0", q)

    def test_nur_diese_pfade(self):
        q = Path(HS.__file__).read_text(encoding="utf-8")
        self.assertEqual(sorted(set(__import__("re").findall(r'pfad (?:==|!=) "(/[a-z]*)"', q))), ["/", "/fertig", "/up"])


if __name__ == "__main__":
    unittest.main()
