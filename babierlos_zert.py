# SPDX-License-Identifier: GPL-3.0-or-later
"""babierlos_zert.py - Zertifikat je Sitzung für die Handy-Übergabe (1.11.0, Stufe 3).

Für jede Übergabe-Sitzung entsteht ein neues selbstsigniertes Zertifikat (EC P-256, SHA-256) mit der Adresse des PCs im
Heimnetz. Der Schlüssel liegt nur in einem eigenen Temp-Ordner (Rechte nur für den Besitzer) und wird am Ende der Sitzung
gelöscht. Es gibt keinen dauerhaften Schlüssel, der gestohlen werden könnte. Das Paket `cryptography` wird erst beim
Erzeugen geladen; fehlt es, meldet `ZertifikatFehler` mit dem Code `cryptography_fehlt`.

Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
"""

from __future__ import annotations

import datetime
import hashlib
import ipaddress
import os
import shutil
import ssl
import tempfile
from collections import namedtuple
from pathlib import Path

import babierlos_handy as HD

GUELTIG_TAGE = 2          # reicht für jede Sitzung (höchstens 30 Minuten, durch Aktivität verlängert); kurz, falls das Zertifikat doch irgendwo liegen bleibt


class ZertifikatFehler(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def verfuegbar() -> bool:
    """True, wenn das Paket `cryptography` importiert werden kann."""
    try:
        import cryptography  # noqa: F401
        from cryptography import x509  # noqa: F401
        return True
    except Exception:
        return False


class Zertifikat(namedtuple("Zertifikat", "ordner schluessel zertifikat fingerabdruck")):
    __slots__ = ()

    def server_kontext(self) -> ssl.SSLContext:
        """SSL-Kontext für den Zuhörer: nur TLS 1.2 oder neuer."""
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(self.zertifikat, self.schluessel)
        return ctx

    def loeschen(self) -> None:
        """Löscht Schlüssel und Zertifikat samt Ordner. Mehrfacher Aufruf ist harmlos."""
        shutil.rmtree(self.ordner, ignore_errors=True)


def erzeuge(ips) -> Zertifikat:
    """Erzeugt ein Zertifikat für die angegebenen privaten IP-Adressen (Liste von Texten).
    ValueError bei leerer Liste, Namen statt Adressen oder nicht privaten Adressen."""
    if not isinstance(ips, (list, tuple)) or not ips or not all(HD.ist_privat(i) for i in ips):
        raise ValueError("Nur private IP-Adressen sind erlaubt")
    adressen = [ipaddress.ip_address(i.split("%", 1)[0]) for i in ips]
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
    except Exception as e:
        raise ZertifikatFehler("cryptography_fehlt") from e
    ordner = Path(tempfile.mkdtemp(prefix="babierlos_zert_"))           # unter Linux/macOS mit Rechten 0700
    try:
        if os.name == "posix":
            os.chmod(ordner, 0o700)
        schluessel = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Babierlos Handy-Uebergabe")])
        jetzt = datetime.datetime.now(datetime.timezone.utc)
        zert = (x509.CertificateBuilder()
                .subject_name(name).issuer_name(name).public_key(schluessel.public_key())
                .serial_number(x509.random_serial_number())
                .not_valid_before(jetzt - datetime.timedelta(minutes=5))          # Uhrabweichung des Handys auffangen
                .not_valid_after(jetzt + datetime.timedelta(days=GUELTIG_TAGE))
                .add_extension(x509.SubjectAlternativeName([x509.IPAddress(a) for a in adressen]), critical=False)
                .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
                .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
                .sign(schluessel, hashes.SHA256()))
        kp, zp = ordner / "schluessel.pem", ordner / "zertifikat.pem"
        fd = os.open(kp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(schluessel.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                             serialization.NoEncryption()))
        zp.write_bytes(zert.public_bytes(serialization.Encoding.PEM))
        fp = hashlib.sha256(zert.public_bytes(serialization.Encoding.DER)).hexdigest()
        return Zertifikat(str(ordner), str(kp), str(zp), fp)
    except BaseException:
        shutil.rmtree(ordner, ignore_errors=True)
        raise
