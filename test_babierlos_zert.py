# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests des Sitzungszertifikats (Stufe 3, 1.11.0): selbstsigniert, EC P-256, IP im Zertifikat, Schluessel nur im Temp-Ordner.

Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
"""
import datetime
import hashlib
import os
import socket
import ssl
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

import babierlos_zert as ZE

try:
    import cryptography
    from cryptography import x509
    from cryptography.hazmat.primitives.asymmetric import ec
except ImportError:      # pragma: no cover
    cryptography = None

POSIX = os.name == "posix"


@unittest.skipIf(cryptography is None, "cryptography nicht installiert")
class TestZertifikat(unittest.TestCase):
    def setUp(self):
        self.z = ZE.erzeuge(["127.0.0.1", "192.168.178.23"])
        self.addCleanup(self.z.loeschen)
        self.cert = x509.load_pem_x509_certificate(Path(self.z.zertifikat).read_bytes())

    def test_inhalt(self):
        san = self.cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        self.assertEqual(sorted(str(i) for i in san.get_values_for_type(x509.IPAddress)), ["127.0.0.1", "192.168.178.23"])
        self.assertEqual(len(list(san)), 2)                      # keine weiteren Namen
        self.assertFalse(self.cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca)
        self.assertIsInstance(self.cert.public_key().curve, ec.SECP256R1)
        self.assertEqual(self.cert.signature_hash_algorithm.name, "sha256")

    def test_gueltigkeit_kurz_und_ohne_zukunftsbeginn(self):
        jetzt = datetime.datetime.now(datetime.timezone.utc)
        self.assertLessEqual(self.cert.not_valid_before_utc, jetzt)
        self.assertGreater(self.cert.not_valid_after_utc, jetzt)
        self.assertLessEqual(self.cert.not_valid_after_utc - jetzt, datetime.timedelta(days=3))

    def test_jedes_zertifikat_ist_neu(self):
        z2 = ZE.erzeuge(["127.0.0.1"])
        self.addCleanup(z2.loeschen)
        self.assertNotEqual(self.z.fingerabdruck, z2.fingerabdruck)
        self.assertNotEqual(Path(self.z.schluessel).read_bytes(), Path(z2.schluessel).read_bytes())
        self.assertNotEqual(Path(self.z.ordner), Path(z2.ordner))

    def test_fingerabdruck(self):
        der = self.cert.public_bytes(__import__("cryptography.hazmat.primitives.serialization", fromlist=["x"]).Encoding.DER)
        self.assertEqual(self.z.fingerabdruck, hashlib.sha256(der).hexdigest())
        self.assertRegex(self.z.fingerabdruck, r"^[a-f0-9]{64}$")

    @unittest.skipUnless(POSIX, "Dateirechte nur unter Linux/macOS")
    def test_schluessel_nur_fuer_den_besitzer(self):
        self.assertEqual(os.stat(self.z.schluessel).st_mode & 0o777, 0o600)
        self.assertEqual(os.stat(self.z.ordner).st_mode & 0o777, 0o700)

    def test_schluessel_liegt_ausserhalb_des_programmordners(self):
        prog = Path(ZE.__file__).resolve().parent
        self.assertNotIn(prog, Path(self.z.schluessel).resolve().parents)
        self.assertTrue(Path(self.z.schluessel).is_file())

    def test_loeschen(self):
        ordner = Path(self.z.ordner)
        self.assertTrue(ordner.exists())
        self.z.loeschen()
        self.assertFalse(ordner.exists())
        self.z.loeschen()                                          # zweimal ist harmlos

    def test_private_schluessel_ist_nicht_im_zertifikat(self):
        self.assertNotIn(b"PRIVATE KEY", Path(self.z.zertifikat).read_bytes())
        self.assertIn(b"PRIVATE KEY", Path(self.z.schluessel).read_bytes())

    def test_tls_verbindung_mit_vertrautem_zertifikat(self):
        server = self.z.server_kontext()
        self.assertGreaterEqual(server.minimum_version, ssl.TLSVersion.TLSv1_2)
        lsock = socket.socket()
        lsock.bind(("127.0.0.1", 0))
        lsock.listen(1)
        port = lsock.getsockname()[1]
        gelesen = []

        def bedienen():
            c, _ = lsock.accept()
            with server.wrap_socket(c, server_side=True) as s:
                gelesen.append(s.recv(5))
                s.sendall(b"pong")
        t = threading.Thread(target=bedienen, daemon=True)
        t.start()
        ctx = ssl.create_default_context(cafile=self.z.zertifikat)
        with socket.create_connection(("127.0.0.1", port), timeout=5) as raw:
            with ctx.wrap_socket(raw, server_hostname="127.0.0.1") as s:          # prueft auch die IP im Zertifikat
                s.sendall(b"ping!")
                self.assertEqual(s.recv(4), b"pong")
                self.assertIn(s.version(), ("TLSv1.2", "TLSv1.3"))
        t.join(5)
        lsock.close()
        self.assertEqual(gelesen, [b"ping!"])

    def test_tls_ohne_vertrauen_scheitert(self):
        server = self.z.server_kontext()
        lsock = socket.socket()
        lsock.bind(("127.0.0.1", 0))
        lsock.listen(1)
        port = lsock.getsockname()[1]

        def bedienen():
            c, _ = lsock.accept()
            try:
                server.wrap_socket(c, server_side=True)
            except (ssl.SSLError, OSError):
                pass
            finally:
                c.close()
        t = threading.Thread(target=bedienen, daemon=True)
        t.start()
        with socket.create_connection(("127.0.0.1", port), timeout=5) as raw:
            with self.assertRaises(ssl.SSLCertVerificationError):
                ssl.create_default_context().wrap_socket(raw, server_hostname="127.0.0.1")
        t.join(5)
        lsock.close()

    def test_falsche_ip_wird_nicht_akzeptiert(self):
        server = self.z.server_kontext()
        lsock = socket.socket()
        lsock.bind(("127.0.0.1", 0))
        lsock.listen(1)
        port = lsock.getsockname()[1]

        def bedienen():
            c, _ = lsock.accept()
            try:
                server.wrap_socket(c, server_side=True)
            except (ssl.SSLError, OSError):
                pass
            finally:
                c.close()
        t = threading.Thread(target=bedienen, daemon=True)
        t.start()
        ctx = ssl.create_default_context(cafile=self.z.zertifikat)
        with socket.create_connection(("127.0.0.1", port), timeout=5) as raw:
            with self.assertRaises(ssl.SSLCertVerificationError):
                ctx.wrap_socket(raw, server_hostname="10.9.9.9")
        t.join(5)
        lsock.close()


@unittest.skipIf(cryptography is None, "cryptography nicht installiert")
class TestEingaben(unittest.TestCase):
    def test_nur_private_adressen(self):
        for ips in (["8.8.8.8"], ["192.168.1.2", "1.1.1.1"], [], ["router.local"], ["192.168.1.2/24"], [None], ["999.1.1.1"]):
            with self.assertRaises(ValueError, msg=str(ips)):
                ZE.erzeuge(ips)

    def test_kein_ordner_bleibt_nach_fehler_zurueck(self):
        vorher = set(Path(__import__("tempfile").gettempdir()).glob("babierlos_zert_*"))
        with self.assertRaises(ValueError):
            ZE.erzeuge(["8.8.8.8"])
        self.assertEqual(set(Path(__import__("tempfile").gettempdir()).glob("babierlos_zert_*")), vorher)

    def test_fehler_beim_schreiben_hinterlaesst_keinen_ordner(self):
        tmp = Path(__import__("tempfile").gettempdir())
        vorher = set(tmp.glob("babierlos_zert_*"))
        with mock.patch.object(Path, "write_bytes", side_effect=OSError("Platte voll")):
            with self.assertRaises(OSError):
                ZE.erzeuge(["192.168.1.2"])
        self.assertEqual(set(tmp.glob("babierlos_zert_*")), vorher)

    def test_ipv6_geht(self):
        z = ZE.erzeuge(["fe80::1", "192.168.0.5"])
        self.addCleanup(z.loeschen)
        self.assertTrue(Path(z.zertifikat).is_file())


class TestOhneCryptography(unittest.TestCase):
    def test_fehlendes_paket_gibt_klaren_fehler(self):
        with mock.patch.dict(sys.modules, {"cryptography": None, "cryptography.x509": None, "cryptography.hazmat": None,
                                           "cryptography.hazmat.primitives": None}):
            with self.assertRaises(ZE.ZertifikatFehler) as ctx:
                ZE.erzeuge(["192.168.1.2"])
        self.assertEqual(ctx.exception.code, "cryptography_fehlt")

    def test_verfuegbarkeit(self):
        self.assertEqual(ZE.verfuegbar(), cryptography is not None)


class TestModul(unittest.TestCase):
    def test_kein_server_im_modul(self):
        q = Path(ZE.__file__).read_text(encoding="utf-8")
        for v in ("http.server", "urllib", "subprocess", "bind(", "listen("):
            self.assertNotIn(v, q)


if __name__ == "__main__":
    unittest.main()
