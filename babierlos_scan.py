# SPDX-License-Identifier: GPL-3.0-or-later
"""babierlos_scan.py - Scan-Modul fuer Babierlos (eSCL / AirScan / Mopria).

Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)

Aufgaben:
  * Geraet ansprechen (eSCL ueber HTTPS oder HTTP), Faehigkeiten lesen
  * Seiten scannen (Glasplatte, Einzug, beidseitig)
  * Seiten aufbereiten: Rueckseiten drehen, Leerseiten erkennen, Vorschaubilder

Sicherheit:
  * HTTPS-Geraete haben meist ein selbst signiertes Zertifikat. Das Modul
    schaltet die Pruefung NIE ab. Stattdessen wird das Zertifikat des Geraets
    einmal angezeigt und vom Menschen bestaetigt ("festgehalten"); danach gilt
    genau dieses Zertifikat als einziger Vertrauensanker. Aendert es sich,
    bricht die Verbindung ab.
  * XML vom Geraet wird nur nach Ablehnung von DOCTYPE/ENTITY gelesen,
    Antworten sind in der Groesse begrenzt.

Das Modul ist abschaltbar: Babierlos importiert es erst, wenn der Scan-Modus
eingeschaltet ist. Ohne Aufruf entsteht kein Netzwerkverkehr.
"""

from __future__ import annotations

import babierlos_sprache as SP
import errno
import hashlib
import http.client
import io
import ipaddress
import select
import socket
import ssl
import struct
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterator, Optional
from urllib.parse import urlsplit

from PIL import Image

MODUL_VERSION = "1.9"

# ----------------------------------------------------------------- Grenzen
MAX_XML = 1_000_000          # Faehigkeiten/Status: 1 MB
MAX_BILD = 80_000_000        # eine gescannte Seite: 80 MB
VERBINDUNG_FRIST = 15        # Sekunden fuer Verbindungsaufbau/kleine Anfragen
SEITEN_FRIST = 180           # Sekunden, bis eine Seite fertig sein muss
BELEGT_FRIST = 120           # Sekunden Wiederholung bei "503 beschaeftigt"
EINZUG_WARTEZEIT = 8         # Sekunden, in denen der Einzug-Sensor abgefragt wird

A4_BREITE = 2480             # in 1/300 Zoll
A4_HOEHE = 3507

# Seitengroessen in 1/300 Zoll; "auto" = volle Flaeche der gewaehlten Quelle (laut Geraet)
FORMATE = {"a4": (2480, 3507), "a5": (1748, 2480), "a6": (1240, 1748)}
FORMAT_NAMEN = {"auto": "Automatisch (volle Fläche)", "a4": "A4", "a5": "A5", "a6": "A6"}
# Verwendungszweck (eSCL-Intent). Nur, was das Geraet meldet, wird angeboten.
INTENTS = {"dokument": "Document", "text_bild": "TextAndGraphic", "foto": "Photo"}
INTENT_NAMEN = {"dokument": "Dokument", "text_bild": "Text mit Bildern", "foto": "Foto"}
_INTENT_ROH = {v: k for k, v in INTENTS.items()}
# Bildeinstellungen: Prozent -100..+100 gegen den Normalwert des Geraets (0 = nicht senden)
BILDWERTE = {"helligkeit": "Brightness", "kontrast": "Contrast", "gamma": "Gamma"}
BILDWERT_NAMEN = {"helligkeit": "Helligkeit", "kontrast": "Kontrast", "gamma": "Gamma"}

FARBEN = {"farbe": "RGB24", "grau": "Grayscale8", "sw": "BlackAndWhite1"}
FARB_NAMEN = {"farbe": "Farbe", "grau": "Graustufen", "sw": "Schwarzweiß"}

# Leerseitenerkennung (an 22 echten Seiten eingemessen, siehe PROJEKTSTAND).
# Festlegung des Besitzers: Eine Seite mit nur Durchscheinen und einer Seitenzahl gilt als leer.
# Messwerte (Tinten-Anteil): wirklich leer 0,000 %; nur Durchscheinen/Seitenzahl 0,019-0,076 %;
# kleinste beschriebene Seite (Bleistiftlinien) 0,23 %. Sehr blasse Bleistiftseiten (0.10.14): Vorderseiten
# 0,14 %, Rückseiten 0,09-0,11 %. Standard ab 0.10.15: 0,085 %; einstellbar (Einstellung scan_leer_schwelle).
LEER_RAND_SEITE = 0.04       # Anteil links/rechts/oben, der ignoriert wird
LEER_RAND_UNTEN = 0.08
LEER_TINTE_ABSTAND = 45      # Grauwerte dunkler als Hintergrund
LEER_ANTEIL = 0.00085        # unter 0,085 % "Tinte" = leer (Standard; seit 0.10.15 einstellbar)


# ----------------------------------------------------------------- Fehler
def name_text(art, schluessel):
    """1.5.0: Anzeigename (Farbe, Verwendungszweck, Bildwert) in der aktiven Sprache; die *_NAMEN-Tabellen bleiben für die Schlüsselprüfung."""
    return SP.t(f"sn.{art}.{schluessel}")


class ScanFehler(Exception):
    """Fehler mit lesbarer Meldung fuer die Oberflaeche."""


class ScanAbbruch(ScanFehler):
    """Der Mensch hat den Scan abgebrochen."""


class ZertifikatGeaendert(ScanFehler):
    """Das Zertifikat des Geraets weicht vom festgehaltenen ab."""


class ZertifikatNoetig(ScanFehler):
    """Gerät spricht HTTPS, aber es ist noch kein Zertifikat festgehalten."""

    def __init__(self, text: str, zertifikat: Zertifikat):
        super().__init__(text)
        self.zertifikat = zertifikat


# ------------------------------------------------------------- DER-Leser
def _tlv(daten: bytes, pos: int) -> tuple[int, int, int, int]:
    """Liest Tag, Laenge. Rueckgabe: (tag, inhalt_start, inhalt_ende, ende)."""
    if pos + 2 > len(daten):
        raise ValueError("DER abgeschnitten")
    tag = daten[pos]
    laenge = daten[pos + 1]
    pos += 2
    if laenge & 0x80:
        n = laenge & 0x7F
        if n == 0 or n > 4 or pos + n > len(daten):
            raise ValueError("DER-Länge ungültig")
        laenge = int.from_bytes(daten[pos:pos + n], "big")
        pos += n
    ende = pos + laenge
    if ende > len(daten):
        raise ValueError("DER-Inhalt zu lang")
    return tag, pos, ende, ende


def _kinder(daten: bytes, start: int, ende: int) -> list[tuple[int, int, int]]:
    """Liste (tag, von, bis) der direkten Kinder eines Containers."""
    out = []
    pos = start
    while pos < ende:
        tag, a, b, pos = _tlv(daten, pos)
        out.append((tag, a, b))
    return out


def _zeit(tag: int, roh: bytes) -> Optional[datetime]:
    try:
        s = roh.decode("ascii")
        if tag == 0x17:                       # UTCTime YYMMDDHHMMSSZ
            jj = int(s[0:2])
            jahr = 2000 + jj if jj < 50 else 1900 + jj
            rest = s[2:]
        elif tag == 0x18:                     # GeneralizedTime YYYYMMDDHHMMSSZ
            jahr = int(s[0:4])
            rest = s[4:]
        else:
            return None
        return datetime(jahr, int(rest[0:2]), int(rest[2:4]), int(rest[4:6]),
                        int(rest[6:8]), int(rest[8:10]), tzinfo=timezone.utc)
    except (ValueError, IndexError):
        return None


@dataclass
class ZertFelder:
    cn: str = ""
    dns: list = field(default_factory=list)
    ips: list = field(default_factory=list)
    von: Optional[datetime] = None
    bis: Optional[datetime] = None


_OID_CN = bytes([0x55, 0x04, 0x03])
_OID_SAN = bytes([0x55, 0x1D, 0x11])


def zert_felder(der: bytes) -> ZertFelder:
    """Liest Name, alternative Namen und Gueltigkeit aus einem X.509-Zertifikat.

    Eigener Minimalleser, weil die Standardbibliothek diese Felder nur ueber
    nicht oeffentliche Funktionen liefert. Unbekanntes wird uebersprungen.
    """
    f = ZertFelder()
    try:
        _, a, b, _ = _tlv(der, 0)                       # Certificate
        wurzel = _kinder(der, a, b)
        _, ta, tb = wurzel[0]                           # TBSCertificate
        tbs = _kinder(der, ta, tb)
        i = 0
        if tbs[0][0] == 0xA0:                           # [0] Version
            i = 1
        # serial, sigalg, issuer, validity, subject, spki
        validity = tbs[i + 3]
        subject = tbs[i + 4]
        v = _kinder(der, validity[1], validity[2])
        f.von = _zeit(v[0][0], der[v[0][1]:v[0][2]])
        f.bis = _zeit(v[1][0], der[v[1][1]:v[1][2]])
        for _, ra, rb in _kinder(der, subject[1], subject[2]):       # RDN (SET)
            for _, aa, ab in _kinder(der, ra, rb):                  # AttributeTypeAndValue
                teile = _kinder(der, aa, ab)
                if len(teile) == 2 and der[teile[0][1]:teile[0][2]] == _OID_CN:
                    f.cn = der[teile[1][1]:teile[1][2]].decode("utf-8", "replace")
        for tag, ea, _ in tbs[i + 6:]:
            if tag != 0xA3:                             # [3] Erweiterungen
                continue
            _, xa, xb, _ = _tlv(der, ea)                # SEQUENCE OF Extension
            for _, ba, bb in _kinder(der, xa, xb):
                teile = _kinder(der, ba, bb)
                if not teile or der[teile[0][1]:teile[0][2]] != _OID_SAN:
                    continue
                _, oa, _ = teile[-1]             # OCTET STRING
                _, sa, sb, _ = _tlv(der, oa)            # GeneralNames
                for gtag, ga, gb in _kinder(der, sa, sb):
                    roh = der[ga:gb]
                    if gtag == 0x82:
                        f.dns.append(roh.decode("ascii", "replace"))
                    elif gtag == 0x87 and len(roh) == 4:
                        f.ips.append(".".join(str(x) for x in roh))
                    elif gtag == 0x87 and len(roh) == 16:
                        f.ips.append(socket.inet_ntop(socket.AF_INET6, roh))
    except (ValueError, IndexError):
        pass
    return f


@dataclass
class Zertifikat:
    pem: str
    fingerprint: str                 # SHA-256, Hexziffern, Kleinbuchstaben
    cn: str = ""
    namen: list = field(default_factory=list)
    von: Optional[datetime] = None
    bis: Optional[datetime] = None

    def fingerprint_lesbar(self) -> str:
        fp = self.fingerprint.upper()
        return ":".join(fp[i:i + 2] for i in range(0, len(fp), 2))

    def abgelaufen(self, jetzt: Optional[datetime] = None) -> bool:
        jetzt = jetzt or datetime.now(timezone.utc)
        return bool(self.bis and jetzt > self.bis) or bool(self.von and jetzt < self.von)


def zertifikat_aus_pem(pem: str) -> Zertifikat:
    try:
        der = ssl.PEM_cert_to_DER_cert(pem)
    except ValueError as e:
        raise ScanFehler(SP.t('pn.001')) from e
    fe = zert_felder(der)
    namen: list = []
    for n in fe.dns + fe.ips + ([fe.cn] if fe.cn else []):
        if n and n not in namen:
            namen.append(n)
    return Zertifikat(pem=pem, fingerprint=hashlib.sha256(der).hexdigest(),
                      cn=fe.cn, namen=namen, von=fe.von, bis=fe.bis)


def zertifikat_holen(adresse: str, port: int = 443, timeout: float = VERBINDUNG_FRIST) -> Zertifikat:
    """Holt das Zertifikat des Geraets OHNE ihm zu vertrauen (nur zum Anzeigen).

    Die Verbindung wird danach sofort geschlossen; es werden keine Daten
    ausgetauscht. Vertraut wird erst, wenn der Mensch den Fingerabdruck bestaetigt.
    """
    try:
        pem = ssl.get_server_certificate((adresse, port), timeout=timeout)
    except (OSError, ValueError) as e:
        raise ScanFehler(SP.t('pn.002', e=e)) from e
    return zertifikat_aus_pem(pem)


# ------------------------------------------------------------ Verbindung
class _FesteVerbindung(http.client.HTTPSConnection):
    """HTTPS-Verbindung, die gegen genau ein festgehaltenes Zertifikat prueft.

    Verbunden wird mit der Adresse; fuer die Namenspruefung dient ein Name aus
    dem Zertifikat (viele Geraete haben dort nur ihren Geraetenamen).
    """

    def __init__(self, adresse: str, port: int, kontext: ssl.SSLContext,
                 servername: str, timeout: float):
        super().__init__(adresse, port, timeout=timeout, context=kontext)
        self._fest_kontext = kontext
        self._servername = servername

    def connect(self) -> None:
        sock = socket.create_connection((self.host, self.port), self.timeout)
        try:
            self.sock = self._fest_kontext.wrap_socket(sock, server_hostname=self._servername)
        except BaseException:
            sock.close()
            raise


def _kontext_fuer(pem: str) -> ssl.SSLContext:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)     # Pruefung bleibt EIN
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_verify_locations(cadata=pem)
    # Das festgehaltene Geraete-Zertifikat ist selbst signiert und kein CA-Zertifikat;
    # die strenge Zusatzpruefung neuerer Python-Versionen verlangt Felder, die
    # solche Zertifikate nicht haben. Vertrauensanker und Namenspruefung bleiben aktiv.
    ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
    return ctx


# ------------------------------------------------------------ XML sicher
def _xml(daten: bytes) -> ET.Element:
    kopf = daten[:4096].lower()
    if b"<!doctype" in kopf or b"<!entity" in daten.lower():
        raise ScanFehler(SP.t('sn.doctype'))
    try:
        return ET.fromstring(daten)  # nosec B314 - DOCTYPE/ENTITY oben abgelehnt, Groesse begrenzt
    except ET.ParseError as e:
        raise ScanFehler(SP.t('pn.004', e=e)) from e


def _ln(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _kind(el: Optional[ET.Element], name: str) -> Optional[ET.Element]:
    if el is None:
        return None
    for k in el:
        if _ln(k.tag) == name:
            return k
    return None


def _alle(el: Optional[ET.Element], name: str) -> list:
    if el is None:
        return []
    return [k for k in el.iter() if _ln(k.tag) == name]


def _text(el: Optional[ET.Element], name: str) -> str:
    k = _kind(el, name)
    return (k.text or "").strip() if k is not None else ""


def _ganzzahl(text: str | None) -> int | None:
    """Ganzzahl (auch negativ) oder None, wenn der Text keine ist."""
    try:
        return int((text or "").strip())
    except ValueError:
        return None


def _zahl(text: Optional[str], vorgabe: int = 0) -> int:
    try:
        return int((text or "").strip())
    except ValueError:
        return vorgabe


# ------------------------------------------------------- Faehigkeiten
@dataclass
class QuellenFaehigkeit:
    breite: int = A4_BREITE
    hoehe: int = A4_HOEHE
    farben: list = field(default_factory=list)       # Schluessel aus FARBEN
    dpi: list = field(default_factory=list)
    jpeg: bool = False
    intents: list = field(default_factory=list)      # Schluessel aus INTENTS


@dataclass
class Faehigkeiten:
    modell: str = ""
    flachbett: Optional[QuellenFaehigkeit] = None
    einzug: Optional[QuellenFaehigkeit] = None
    einzug_duplex: Optional[QuellenFaehigkeit] = None
    bildwerte: dict = field(default_factory=dict)    # Name -> (min, normal, max)

    def umrechnen(self, name: str, prozent: int) -> Optional[int]:
        """Prozent (-100..+100) in den Wert des Geraets. 0 oder unbekannt -> None (nicht senden)."""
        bereich = self.bildwerte.get(name)
        if not bereich or not prozent:
            return None
        lo, normal, hi = bereich
        prozent = max(-100, min(100, int(prozent)))
        wert = normal + (hi - normal) * prozent / 100 if prozent > 0 else normal + (normal - lo) * prozent / 100
        return round(wert)

    def optionen(self) -> dict:
        """Was das Geraet kann, fuer die Oberflaeche: Schluessel -> Daten.

        Es erscheint nur, was das Geraet meldet und als JPEG liefern kann.
        """
        out = {}
        for schluessel, q in (("flachbett", self.flachbett), ("einzug", self.einzug),
                              ("einzug_duplex", self.einzug_duplex)):
            if q and q.jpeg and q.farben and q.dpi:
                out[schluessel] = {"farben": list(q.farben), "dpi": sorted(set(q.dpi)),
                                   "intents": list(q.intents), "breite": q.breite, "hoehe": q.hoehe}
        return out

    def zusatz(self) -> dict:
        """Bildeinstellungen, die das Geraet meldet: Namen als Liste."""
        return {"bildwerte": [n for n in BILDWERTE if n in self.bildwerte]}


_FARB_ROH = {v: k for k, v in FARBEN.items()}
_STANDARD_DPI = (75, 100, 150, 200, 300, 400, 600, 1200)


def _quelle_lesen(el: Optional[ET.Element]) -> Optional[QuellenFaehigkeit]:
    if el is None:
        return None
    q = QuellenFaehigkeit()
    q.breite = _zahl(_text(el, "MaxWidth"), A4_BREITE)
    q.hoehe = _zahl(_text(el, "MaxHeight"), A4_HOEHE)
    for cm in _alle(el, "ColorMode"):
        k = _FARB_ROH.get((cm.text or "").strip())
        if k and k not in q.farben:
            q.farben.append(k)
    if "grau" in q.farben and "sw" not in q.farben:      # 1.5: Schwarzweiss macht das Programm selbst aus Graustufen
        q.farben.insert(q.farben.index("grau") + 1, "sw")
    for df in _alle(el, "DocumentFormat") + _alle(el, "DocumentFormatExt"):
        if (df.text or "").strip().lower() == "image/jpeg":
            q.jpeg = True
    dpi = set()
    for dr in _alle(el, "DiscreteResolution"):
        x = _kind(dr, "XResolution")
        y = _kind(dr, "YResolution")
        if x is not None and y is not None and _zahl(x.text) == _zahl(y.text) and _zahl(x.text) > 0:
            dpi.add(_zahl(x.text))
    for rng in _alle(el, "ResolutionRange"):
        xr = _kind(rng, "XResolutionRange")
        if xr is not None:
            lo = _zahl(_text(xr, "Min"))
            hi = _zahl(_text(xr, "Max"))
            dpi.update(d for d in _STANDARD_DPI if lo <= d <= hi)
    q.dpi = sorted(dpi)
    for it in _alle(el, "Intent"):
        k = _INTENT_ROH.get((it.text or "").strip())
        if k and k not in q.intents:
            q.intents.append(k)
    return q


def _bildwerte_lesen(wurzel: ET.Element) -> dict:
    """BrightnessSupport/ContrastSupport/GammaSupport: (min, normal, max), nur wenn schluessig.

    Der Bereich darf negativ sein (Epson: -100..100, Normal 0); fehlt Normal, gilt die Mitte.
    """
    out = {}
    for name, roh in BILDWERTE.items():
        for el in _alle(wurzel, roh + "Support"):
            lo, hi = _ganzzahl(_text(el, "Min")), _ganzzahl(_text(el, "Max"))
            if lo is None or hi is None or lo >= hi:
                continue
            normal = _ganzzahl(_text(el, "Normal"))
            if normal is None:
                normal = (lo + hi) // 2
            if lo <= normal <= hi:
                out[name] = (lo, normal, hi)
                break
    return out


def faehigkeiten_lesen(daten: bytes) -> Faehigkeiten:
    """Liest ScannerCapabilities. Seriennummer/UUID werden nicht uebernommen."""
    wurzel = _xml(daten)
    f = Faehigkeiten()
    for el in wurzel.iter():
        if _ln(el.tag) == "MakeAndModel" and (el.text or "").strip():
            f.modell = (el.text or "").strip()[:80]
            break
    f.flachbett = _quelle_lesen(_kind(_kind(wurzel, "Platen"), "PlatenInputCaps"))
    adf = _kind(wurzel, "Adf")
    f.einzug = _quelle_lesen(_kind(adf, "AdfSimplexInputCaps"))
    f.einzug_duplex = _quelle_lesen(_kind(adf, "AdfDuplexInputCaps"))
    f.bildwerte = _bildwerte_lesen(wurzel)
    if not (f.flachbett or f.einzug or f.einzug_duplex):
        raise ScanFehler(SP.t('pn.005'))
    return f


@dataclass
class StatusInfo:
    zustand: str = ""                # Idle, Processing, Stopped, ...
    einzug: str = ""                 # ScannerAdfLoaded, ScannerAdfEmpty, ...
    jobs: list = field(default_factory=list)    # (uri, jobstate, bilder)


def status_lesen(daten: bytes) -> StatusInfo:
    wurzel = _xml(daten)
    s = StatusInfo()
    z = _alle(wurzel, "State")
    s.zustand = (z[0].text or "").strip() if z else ""
    a = _alle(wurzel, "AdfState")
    s.einzug = (a[0].text or "").strip() if a else ""
    for ji in _alle(wurzel, "JobInfo"):
        uri = _kind(ji, "JobUri")
        st = _kind(ji, "JobState")
        bi = _kind(ji, "ImagesCompleted")
        s.jobs.append(((uri.text or "").strip() if uri is not None else "",
                       (st.text or "").strip() if st is not None else "",
                       _zahl(bi.text if bi is not None else "")))
    return s


# -------------------------------------------------------------- Auftrag
@dataclass
class Auftrag:
    quelle: str = "flachbett"        # flachbett | einzug
    duplex: bool = False             # nur mit Einzug
    farbe: str = "farbe"             # farbe | grau | sw
    dpi: int = 300
    breite: int = A4_BREITE          # in 1/300 Zoll
    hoehe: int = A4_HOEHE
    intent: str = ""                 # "" = nicht senden | dokument | text_bild | foto
    helligkeit: Optional[int] = None  # Werte des Geraets (siehe Faehigkeiten.umrechnen)
    kontrast: Optional[int] = None
    gamma: Optional[int] = None

    def schluessel(self) -> str:
        if self.quelle == "einzug":
            return "einzug_duplex" if self.duplex else "einzug"
        return "flachbett"

    def pruefen(self, f: Optional[Faehigkeiten]) -> None:
        if self.quelle not in ("flachbett", "einzug"):
            raise ScanFehler("Unbekannte Quelle.")
        if self.farbe not in FARBEN:
            raise ScanFehler("Unbekannte Farbart.")
        if self.quelle == "flachbett" and self.duplex:
            raise ScanFehler(SP.t('pn.006'))
        if not (50 <= self.dpi <= 1200):
            raise ScanFehler(SP.t('pn.007'))
        if self.intent and self.intent not in INTENTS:
            raise ScanFehler("Unbekannter Verwendungszweck.")
        if not (1 <= self.breite <= 5000 and 1 <= self.hoehe <= 8000):
            raise ScanFehler(SP.t('pn.008'))
        if f is None:
            return
        opt = f.optionen().get(self.schluessel())
        namen = {"flachbett": "Glasplatte", "einzug": "Einzug", "einzug_duplex": "Einzug beidseitig"}
        if opt is None:
            raise ScanFehler(SP.t('pn.009', w=namen[self.schluessel()]))
        if self.farbe not in opt["farben"]:
            raise ScanFehler(SP.t('pn.010', w=name_text('farbe', self.farbe)))
        if self.intent and self.intent not in opt["intents"]:
            raise ScanFehler(SP.t('pn.011', w=name_text('intent', self.intent)))
        if self.breite > opt["breite"] or self.hoehe > opt["hoehe"]:
            raise ScanFehler(SP.t('pn.012'))
        for n in BILDWERTE:
            if getattr(self, n) is not None and n not in f.bildwerte:
                raise ScanFehler(SP.t('pn.013', w=name_text('bildwert', n)))
        if self.dpi not in opt["dpi"]:
            raise ScanFehler(SP.t('pn.014', dpi=self.dpi, w=', '.join(str(d) for d in opt['dpi'])))

    def xml(self) -> bytes:
        quelle = "Feeder" if self.quelle == "einzug" else "Platen"
        duplex = "<scan:Duplex>true</scan:Duplex>" if (self.quelle == "einzug" and self.duplex) else ""
        intent = f"<scan:Intent>{INTENTS[self.intent]}</scan:Intent>" if self.intent else ""
        bild = "".join(f"<scan:{roh}>{int(getattr(self, n))}</scan:{roh}>"
                       for n, roh in BILDWERTE.items() if getattr(self, n) is not None)
        return (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<scan:ScanSettings xmlns:pwg="http://www.pwg.org/schemas/2010/12/sm" '
            'xmlns:scan="http://schemas.hp.com/imaging/escl/2011/05/03">'
            f"<pwg:Version>2.0</pwg:Version>{intent}"
            "<pwg:ScanRegions><pwg:ScanRegion>"
            "<pwg:ContentRegionUnits>escl:ThreeHundredthsOfInches</pwg:ContentRegionUnits>"
            f"<pwg:Width>{int(self.breite)}</pwg:Width><pwg:Height>{int(self.hoehe)}</pwg:Height>"
            "<pwg:XOffset>0</pwg:XOffset><pwg:YOffset>0</pwg:YOffset>"
            "</pwg:ScanRegion></pwg:ScanRegions>"
            f"<pwg:InputSource>{quelle}</pwg:InputSource>"
            f"<scan:ColorMode>{FARBEN['grau' if self.farbe == 'sw' else self.farbe]}</scan:ColorMode>"
            f"<scan:XResolution>{int(self.dpi)}</scan:XResolution>"
            f"<scan:YResolution>{int(self.dpi)}</scan:YResolution>"
            "<pwg:DocumentFormat>image/jpeg</pwg:DocumentFormat>"
            f"{duplex}{bild}</scan:ScanSettings>"
        ).encode()


# --------------------------------------------------------------- Geraet
class Geraet:
    """Ein eSCL-Scanner. Jede Anfrage nutzt eine eigene, kurze Verbindung."""

    def __init__(self, adresse: str, port: int = 443, https: bool = True,
                 pem: str = "", pfad: str = "/eSCL", timeout: float = VERBINDUNG_FRIST):
        adresse = (adresse or "").strip()
        if not adresse or any(c in adresse for c in " /\\?#@\r\n\t"):
            raise ScanFehler(SP.t('pn.015'))
        if not (1 <= int(port) <= 65535):
            raise ScanFehler(SP.t('pn.016'))
        self.adresse = adresse
        self.port = int(port)
        self.https = bool(https)
        self.pfad = "/" + pfad.strip("/")
        self.timeout = timeout
        self.pem = pem or ""
        self._kontext: Optional[ssl.SSLContext] = None
        self._namen: list = []
        self._name = ""
        self.fingerprint = ""
        if self.https:
            if not self.pem:
                raise ScanFehler(SP.t('pn.017'))
            z = zertifikat_aus_pem(self.pem)
            self.fingerprint = z.fingerprint
            self._kontext = _kontext_fuer(self.pem)
            # Namen zum Pruefen: zuerst die Adresse selbst, falls im Zertifikat
            self._namen = ([adresse] if adresse in z.namen else []) + [n for n in z.namen if n != adresse]
        self._schlafen: Callable[[float], None] = time.sleep
        self._zeit: Callable[[], float] = time.monotonic
        self.caps: Optional[Faehigkeiten] = None

    # -- Verbindung ------------------------------------------------------
    def _verbindung(self, timeout: float) -> http.client.HTTPConnection:
        if not self.https:
            return http.client.HTTPConnection(self.adresse, self.port, timeout=timeout)
        if self._kontext is None:
            raise ScanFehler("Kein Zertifikat festgehalten.")
        letzter: Optional[Exception] = None
        for name in ([self._name] if self._name else self._namen):
            c = _FesteVerbindung(self.adresse, self.port, self._kontext, name, timeout)
            try:
                c.connect()
            except ssl.SSLCertVerificationError as e:
                c.close()
                letzter = e
                continue
            except OSError as e:
                c.close()
                raise ScanFehler(SP.t('pn.018', e=e)) from e
            self._name = name
            return c
        self._pin_pruefen(letzter)
        raise ScanFehler(SP.t('pn.019'))   # nicht erreichbar

    def _pin_pruefen(self, ursache: Optional[Exception]) -> None:
        try:
            z = zertifikat_holen(self.adresse, self.port, self.timeout)
        except ScanFehler:
            z = None
        if z is not None and z.fingerprint != self.fingerprint:
            raise ZertifikatGeaendert(
                SP.t('pn.020')) from ursache
        raise ScanFehler(SP.t('pn.021', w=f': {ursache}' if ursache else '.')) from ursache

    def _anfrage(self, methode: str, ziel: str, body: Optional[bytes] = None,
                 timeout: Optional[float] = None, limit: int = MAX_XML) -> tuple[int, dict, bytes]:
        t = timeout or self.timeout
        c = self._verbindung(t)
        try:
            kopf = {"Connection": "close"}
            if body is not None:
                kopf["Content-Type"] = "text/xml"
            c.request(methode, ziel, body=body, headers=kopf)
            r = c.getresponse()
            daten = r.read(limit + 1)
            if len(daten) > limit:
                raise ScanFehler(SP.t('pn.022'))
            return r.status, {k.lower(): v for k, v in r.getheaders()}, daten
        except (OSError, http.client.HTTPException) as e:
            raise ScanFehler(verbindungsfehler_text(e)) from e
        finally:
            c.close()

    # -- Abfragen --------------------------------------------------------
    def faehigkeiten(self) -> Faehigkeiten:
        st, _, daten = self._anfrage("GET", self.pfad + "/ScannerCapabilities")
        if st != 200:
            raise ScanFehler(SP.t('pn.024', st=st))
        self.caps = faehigkeiten_lesen(daten)
        return self.caps

    def status(self) -> StatusInfo:
        st, _, daten = self._anfrage("GET", self.pfad + "/ScannerStatus")
        if st != 200:
            raise ScanFehler(SP.t('pn.025', st=st))
        return status_lesen(daten)

    def einzug_pruefen(self, wartezeit: float = EINZUG_WARTEZEIT,
                       abbruch: Optional[Callable[[], bool]] = None) -> None:
        """Wartet, bis der Einzug-Sensor Papier meldet.

        Der Sensor ist bei manchen Geraeten traege; deshalb wird mehrfach
        abgefragt, bevor eine Fehlermeldung kommt.
        """
        ende = self._zeit() + wartezeit
        letzter = None
        while True:
            s = self.status()
            letzter = s
            if s.zustand in ("Stopped", "Down"):
                raise ScanFehler(SP.t('pn.026', zustand=s.zustand))
            if s.einzug == "ScannerAdfLoaded":
                return
            if abbruch and abbruch():
                raise ScanAbbruch("Abgebrochen.")
            if self._zeit() >= ende:
                break
            self._schlafen(1.0)
        raise ScanFehler(SP.t('pn.027', w=SP.t('sn.zustand', z=letzter.zustand) if letzter and letzter.zustand else ''))

    # -- Scannen ---------------------------------------------------------
    def _auftrag_starten(self, a: Auftrag) -> str:
        ende = self._zeit() + 30
        while True:
            st, kopf, _ = self._anfrage("POST", self.pfad + "/ScanJobs", body=a.xml())
            if st == 201:
                break
            if st == 503 and self._zeit() < ende:
                self._schlafen(2.0)
                continue
            if st == 503:
                raise ScanFehler(SP.t('pn.028'))
            if st in (400, 409, 415):
                raise ScanFehler(SP.t('pn.029', st=st))
            raise ScanFehler(SP.t('pn.030', st=st))
        ort = kopf.get("location", "")
        pfad = urlsplit(ort).path          # nur der Pfad; Host/Port der Antwort werden NICHT verwendet
        erwartet = self.pfad + "/ScanJobs/"
        if not pfad.startswith(erwartet) or len(pfad) <= len(erwartet) or ".." in pfad:
            raise ScanFehler(SP.t('pn.031'))
        return pfad.rstrip("/")

    def _naechste_seite(self, job: str) -> Optional[bytes]:
        frist = self._zeit() + BELEGT_FRIST
        while True:
            st, _, daten = self._anfrage("GET", job + "/NextDocument", timeout=SEITEN_FRIST, limit=MAX_BILD)
            if st == 200:
                if daten[:2] != b"\xff\xd8":
                    raise ScanFehler(SP.t('pn.032'))
                return daten
            if st in (404, 410):
                return None
            if st == 503 and self._zeit() < frist:
                self._schlafen(1.0)
                continue
            raise ScanFehler(SP.t('pn.033', st=st))

    def _auftrag_loeschen(self, job: str) -> None:
        try:
            self._anfrage("DELETE", job)
        except ScanFehler:
            pass

    def _leer_fehler(self, job: str, a: Auftrag) -> ScanFehler:
        try:
            s = self.status()
        except ScanFehler:
            s = StatusInfo()
        zustand = next((j[1] for j in s.jobs if j[0].rstrip("/") == job), "")
        if a.quelle == "einzug":
            return ScanFehler(SP.t('sn.keine_seite_einzug', z=zustand or SP.t('sn.unbekannt')))
        return ScanFehler(SP.t('sn.keine_seite', z=zustand or SP.t('sn.unbekannt')))

    def seiten_scannen(self, a: Auftrag, abbruch: Optional[Callable[[], bool]] = None) -> Iterator[bytes]:
        """Liefert die Seiten als JPEG, sobald sie fertig sind.

        Abbruch wirkt zwischen den Seiten (eine laufende Seite wird fertig gescannt).
        """
        a.pruefen(self.caps or self.faehigkeiten())
        if a.quelle == "einzug":
            self.einzug_pruefen(abbruch=abbruch)
        job = self._auftrag_starten(a)
        n = 0
        try:
            while True:
                if abbruch and abbruch():
                    raise ScanAbbruch("Abgebrochen.")
                jpeg = self._naechste_seite(job)
                if jpeg is None:
                    break
                n += 1
                yield jpeg
            if n == 0:
                raise self._leer_fehler(job, a)
        finally:
            self._auftrag_loeschen(job)


# Fehlercodes: Linux (errno) und Windows (WinSock) für „Gerät antwortet nicht“ und „Gerät lehnt ab“
_NICHT_ERREICHBAR = {errno.EHOSTUNREACH, errno.ENETUNREACH, errno.ETIMEDOUT, errno.EHOSTDOWN, 10051, 10060, 10064, 10065}
_ABGELEHNT = {errno.ECONNREFUSED, 10061}


def verbindungsfehler_text(e: Exception) -> str:
    """1.4.0: Verständlicher Text für Verbindungsfehler zum Gerät, mit der technischen Meldung dahinter."""
    codes = {getattr(e, "errno", None), getattr(e, "winerror", None)}
    if isinstance(e, TimeoutError) or codes & _NICHT_ERREICHBAR:
        return SP.t('pn.023a', e=e)
    if codes & _ABGELEHNT:
        return SP.t('pn.023b', e=e)
    return SP.t('pn.023', e=e)


def suche_zugang(adresse: str, pem: str = "", port: Optional[int] = None,
                 https: Optional[bool] = None) -> Geraet:
    """Findet den funktionierenden Zugang (HTTPS 443 oder HTTP 80, Pfad /eSCL).

    Ist HTTPS noetig, aber kein Zertifikat festgehalten, wird ZertifikatNoetig
    ausgeloest; der Mensch bestaetigt den Fingerabdruck, danach erneut aufrufen.
    """
    fehler: list = []
    versuche = []
    if port:
        versuche.append((port, (port != 80) if https is None else https))
    else:
        versuche = [(443, True), (80, False)]
    for p, mit_tls in versuche:
        if mit_tls and not pem:
            continue
        for pfad in ("/eSCL", "/escl"):
            try:
                g = Geraet(adresse, p, mit_tls, pem, pfad)
                g.faehigkeiten()
                return g
            except ZertifikatGeaendert:
                raise
            except ScanFehler as e:
                fehler.append(str(e))
    if not pem and any(h for _, h in versuche):
        z = zertifikat_holen(adresse, port or 443)
        raise ZertifikatNoetig(SP.t('pn.034'), z)
    raise ScanFehler(SP.t('sn.kein_escl', w=(fehler[-1] if fehler else "")))


# ------------------------------------------------------- Aufbereitung
@dataclass
class Seite:
    nr: int                          # 1-basiert, in Scanreihenfolge
    jpeg: bytes
    breite: int
    hoehe: int
    rueckseite: bool = False
    leer: bool = False
    gedreht: int = 0                 # automatisch angewendete Drehung in Grad
    tinte: float = -1.0              # gemessener Tinten-Anteil 0..1 (ab 1.8; -1 = nicht gemessen)


def bild_groesse(jpeg: bytes) -> tuple[int, int]:
    with Image.open(io.BytesIO(jpeg)) as im:
        return im.size


def tinten_anteil(jpeg: bytes) -> float:
    """Anteil 'dunkler' Pixel (Tinte) in der Seitenmitte, 0..1."""
    with Image.open(io.BytesIO(jpeg)) as im:
        if im.width < 200 or im.height < 200:
            return 1.0                      # zu klein, um sicher "leer" zu sagen
        im.draft("L", (max(1, im.width // 4), max(1, im.height // 4)))
        g = im.convert("L")
    w, h = g.size
    rs = int(w * LEER_RAND_SEITE)
    ro = int(h * LEER_RAND_SEITE)
    ru = int(h * LEER_RAND_UNTEN)
    if w - 2 * rs < 8 or h - ro - ru < 8:
        return 1.0
    g = g.crop((rs, ro, w - rs, h - ru))
    hist = g.histogram()
    gesamt = sum(hist)
    summe = 0
    hintergrund = 255
    for i, n in enumerate(hist):
        summe += n
        if summe * 2 >= gesamt:
            hintergrund = i
            break
    grenze = hintergrund - LEER_TINTE_ABSTAND
    tinte = sum(hist[:grenze]) if grenze > 0 else 0
    return tinte / gesamt if gesamt else 1.0


def ist_leer(jpeg: bytes, anteil: float = LEER_ANTEIL) -> bool:
    return tinten_anteil(jpeg) < anteil


def _otsu_schwelle(hist: list) -> int:
    """Schwellwert nach Otsu aus einem 256-Werte-Histogramm."""
    gesamt = sum(hist)
    summe = sum(i * h for i, h in enumerate(hist))
    sb = wb = 0
    maxv, schwelle = -1.0, 128
    for t in range(256):
        wb += hist[t]
        if wb == 0:
            continue
        wf = gesamt - wb
        if wf == 0:
            break
        sb += t * hist[t]
        mb, mf = sb / wb, (summe - sb) / wf
        v = wb * wf * (mb - mf) ** 2
        if v > maxv:
            maxv, schwelle = v, t
    return schwelle


def _sw_bild(grau: Image.Image, versatz: int = 0) -> Image.Image:
    """Reines Schwarzweiss aus einem Graustufenbild (Schwellwert nach Otsu plus Versatz).

    versatz > 0 verschiebt den Schwellwert nach oben (mehr Schwarz), < 0 nach unten (mehr Weiss).
    Sehr flache Seiten (kaum Kontrast, z. B. leer) werden ganz weiss.
    """
    hist = grau.histogram()
    gesamt = sum(hist)
    unten = oben = 0
    kum = 0
    for i, h in enumerate(hist):                     # 1. und 99. Perzentil: Kontrastspanne
        kum += h
        if not unten and kum >= gesamt * 0.01:
            unten = i
        if kum >= gesamt * 0.99:
            oben = i
            break
    if oben - unten < 40:
        return Image.new("L", grau.size, 255)
    t = max(0, min(254, _otsu_schwelle(hist) + int(versatz)))
    return grau.point([0 if v <= t else 255 for v in range(256)])


def _jpeg(bild: Image.Image, dpi, qualitaet: int, **extra) -> bytes:
    puffer = io.BytesIO()
    kw: dict = {"quality": qualitaet, **extra}
    if dpi:
        kw["dpi"] = dpi
    bild.save(puffer, "JPEG", **kw)
    return puffer.getvalue()


def seite_schwarzweiss(jpeg: bytes, qualitaet: int = 90, versatz: int = 0) -> bytes:
    """1.5: Macht aus einer Graustufenseite eine reine Schwarzweissseite. Ergebnis ist wieder ein JPEG."""
    with Image.open(io.BytesIO(jpeg)) as im:
        dpi = im.info.get("dpi")
        grau = im.convert("L")
    return _jpeg(_sw_bild(grau, versatz), dpi, qualitaet, subsampling=0)


def bildprozent(wert) -> int:
    try:
        w = int(wert or 0)
    except (TypeError, ValueError):
        raise ScanFehler(SP.t('pn.035')) from None
    if not -100 <= w <= 100:
        raise ScanFehler(SP.t('pn.036'))
    return w


def bild_anpassen_pil(im: Image.Image, helligkeit: int = 0, kontrast: int = 0, gamma: int = 0,
                      schwarzweiss: bool = False) -> Image.Image:
    """1.7: Helligkeit/Kontrast/Gamma (je -100..100 Prozent, 0 = unveraendert) nach dem Scan im Programm.

    Schwarzweiss: Das Bild wird in Graustufen umgewandelt und mit Schwellwert (Otsu) auf Schwarz/Weiss gebracht;
    Helligkeit verschiebt dort den Schwellwert (+ = heller, also weniger Schwarz). Kontrast und Gamma entfallen.
    """
    helligkeit, kontrast, gamma = bildprozent(helligkeit), bildprozent(kontrast), bildprozent(gamma)
    if schwarzweiss:
        return _sw_bild(im.convert("L"), -round(helligkeit * 0.6))
    if not (helligkeit or kontrast or gamma):
        return im
    from PIL import ImageEnhance
    neu = im if im.mode in ("L", "RGB") else im.convert("RGB")
    if gamma:
        g = 2 ** (gamma / 100)                       # -100 -> 0,5 (dunkler), +100 -> 2 (heller)
        tabelle = [round(255 * (v / 255) ** (1 / g)) for v in range(256)]
        neu = neu.point(tabelle * len(neu.getbands()))
    if kontrast:
        neu = ImageEnhance.Contrast(neu).enhance(1 + kontrast / 100 * 0.8)
    if helligkeit:
        neu = ImageEnhance.Brightness(neu).enhance(1 + helligkeit / 100 * 0.5)
    return neu


def bild_anpassen(jpeg: bytes, helligkeit: int = 0, kontrast: int = 0, gamma: int = 0,
                  schwarzweiss: bool = False, qualitaet: int = 90) -> bytes:
    """Wie bild_anpassen_pil, aber JPEG -> JPEG. Ohne Aenderung kommt das Original unveraendert zurueck."""
    if not schwarzweiss and not (bildprozent(helligkeit) or bildprozent(kontrast) or bildprozent(gamma)):
        return jpeg
    with Image.open(io.BytesIO(jpeg)) as im:
        dpi = im.info.get("dpi")
        neu = bild_anpassen_pil(im, helligkeit, kontrast, gamma, schwarzweiss)
        return _jpeg(neu, dpi, qualitaet, subsampling=0)


def seite_gedreht(jpeg: bytes, grad: int, qualitaet: int = 92) -> bytes:
    """Dreht ein JPEG im Uhrzeigersinn um 0/90/180/270 Grad (neu kodiert)."""
    grad %= 360
    if grad == 0:
        return jpeg
    if grad not in (90, 180, 270):
        raise ScanFehler(SP.t('sn.drehung'))
    with Image.open(io.BytesIO(jpeg)) as im:
        dpi = im.info.get("dpi")
        op = {90: Image.Transpose.ROTATE_270, 180: Image.Transpose.ROTATE_180,
              270: Image.Transpose.ROTATE_90}[grad]
        neu = im.convert("RGB" if im.mode not in ("L", "RGB") else im.mode).transpose(op)
        puffer = io.BytesIO()
        kw = {"quality": qualitaet}
        if dpi:
            kw["dpi"] = dpi
        neu.save(puffer, "JPEG", **kw)
        return puffer.getvalue()


def vorschau_jpeg(jpeg: bytes, kante: int = 420, helligkeit: int = 0, kontrast: int = 0, gamma: int = 0,
                  schwarzweiss: bool = False) -> bytes:
    with Image.open(io.BytesIO(jpeg)) as im:
        im.draft("RGB", (kante * 2, kante * 2))
        k = im.convert("RGB")
        k.thumbnail((kante, kante))
        k = bild_anpassen_pil(k, helligkeit, kontrast, gamma, schwarzweiss)
        puffer = io.BytesIO()
        k.convert("RGB").save(puffer, "JPEG", quality=80)
        return puffer.getvalue()


def seiten_aufbereiten(jpegs: list, duplex: bool = False, rueckseiten_drehen: bool = False,
                       leerseiten: str = "markieren", schwarzweiss: bool = False,
                       leer_anteil: float = LEER_ANTEIL) -> tuple[list, list]:
    """Macht aus rohen Scans Seiten. Rueckgabe: (seiten, warnungen).

    leerseiten: "aus" (nicht pruefen), "markieren" (Seite.leer setzen),
                "entfernen" (Leerseiten weglassen).
    Rueckseiten sind beim beidseitigen Einzug die geraden Positionen (2, 4, ...).
    """
    if leerseiten not in ("aus", "markieren", "entfernen"):
        raise ScanFehler(SP.t('sn.leerseiten_einst'))
    warnungen: list = []
    seiten: list = []
    if duplex and len(jpegs) % 2:
        warnungen.append(SP.t('sn.ungerade'))
    for i, roh in enumerate(jpegs, 1):
        rueck = duplex and i % 2 == 0
        daten = roh
        gedreht = 0
        if rueck and rueckseiten_drehen:
            daten = seite_gedreht(roh, 180)
            gedreht = 180
        tinte = tinten_anteil(daten)                                  # auf den Graustufen, vor der Umwandlung
        leer = False if leerseiten == "aus" else tinte < leer_anteil
        if leer and leerseiten == "entfernen":
            continue
        if schwarzweiss:
            daten = seite_schwarzweiss(daten)
        b, h = bild_groesse(daten)
        seiten.append(Seite(nr=i, jpeg=daten, breite=b, hoehe=h, rueckseite=rueck, leer=leer, gedreht=gedreht,
                            tinte=tinte))
    return seiten, warnungen


def seiten_schreiben(seiten: list, ordner: Path, name: str = "scan") -> list:
    """Schreibt die Seiten als 0001__<name>.jpg ... in den Ordner (Zwischenablage fuer den Import)."""
    ordner = Path(ordner)
    ordner.mkdir(parents=True, exist_ok=True)
    pfade = []
    for k, s in enumerate(seiten, 1):
        p = ordner / f"{k:04d}__{name}.jpg"
        p.write_bytes(s.jpeg)
        pfade.append(p)
    return pfade


# ------------------------------------------------------------ Geraetesuche (mDNS)
# 1.4: Scanner mit AirScan/eSCL melden sich im lokalen Netz als _uscan._tcp (unverschluesselt) bzw.
# _uscans._tcp (verschluesselt). Die Suche sendet eine "klassische" Unicast-Anfrage (Quellanschluss nicht 5353,
# RFC 6762 Abschnitt 6.7): die Geraete antworten direkt an uns, wir muessen weder 5353 belegen noch einer
# Multicast-Gruppe beitreten. Nur Standardbibliothek. Gesendet wird nur auf ausdruecklichen Wunsch.
MDNS_ZIEL = ("224.0.0.251", 5353)
MDNS_ZIEL_V6 = ("ff02::fb", 5353)      # 1.4.0: mDNS-Gruppe für IPv6 (nur das eigene Netzsegment)
SONDE_FRIST = 1.5                      # Sekunden je Adresse bei der Erreichbarkeitsprobe (nur bei mehreren Adressen)
MDNS_DIENSTE = (("_uscans._tcp.local", True), ("_uscan._tcp.local", False))
MDNS_MAX_PAKET = 9000
MDNS_MAX_TREFFER = 50
_ANY = "0.0.0.0"  # nosec B104 - nur Quelladresse der Such-Anfrage, wenn keine Schnittstelle erkannt wird; kein Dienst, nur kurzer Empfang


def _dns_name(name: str) -> bytes:
    teile = [t for t in name.strip(".").split(".") if t]
    return b"".join(bytes([len(t)]) + t.encode("utf-8") for t in teile) + b"\x00"


def _dns_frage(fragen: list) -> bytes:
    """fragen: Liste (name, typ). Klasse IN, ohne Unicast-Antwort-Bit."""
    kopf = struct.pack("!HHHHHH", 0, 0, len(fragen), 0, 0, 0)
    return kopf + b"".join(_dns_name(n) + struct.pack("!HH", typ, 1) for n, typ in fragen)


def _dns_name_lesen(daten: bytes, pos: int) -> tuple[str, int]:
    """Liest einen Namen samt Kompression; gibt (Name, Position nach dem Namen im Datenstrom) zurueck."""
    teile: list = []
    ende = -1
    spruenge = 0
    while True:
        laenge = daten[pos]
        if laenge == 0:
            pos += 1
            break
        if laenge & 0xC0 == 0xC0:
            ziel = ((laenge & 0x3F) << 8) | daten[pos + 1]
            if ende < 0:
                ende = pos + 2
            spruenge += 1
            if spruenge > 20 or ziel >= len(daten):
                raise ValueError("Namenskompression ungueltig")
            pos = ziel
            continue
        if laenge & 0xC0:
            raise ValueError("Namensbaustein ungueltig")
        teile.append(daten[pos + 1:pos + 1 + laenge].decode("utf-8", "replace"))
        pos += 1 + laenge
        if len(teile) > 40:
            raise ValueError("Name zu lang")
    return ".".join(teile), (ende if ende >= 0 else pos)


def _dns_lesen(daten: bytes) -> list:
    """Zerlegt eine DNS-Antwort in Eintraege (name, typ, wert). Fehlerhafte Pakete -> leere Liste."""
    try:
        _id, flags, qd, an, ns, ar = struct.unpack("!HHHHHH", daten[:12])
        if not flags & 0x8000:
            return []
        pos = 12
        for _ in range(qd):
            _n, pos = _dns_name_lesen(daten, pos)
            pos += 4
        eintraege: list = []
        for _ in range(min(an + ns + ar, 200)):
            name, pos = _dns_name_lesen(daten, pos)
            typ, _kl, _ttl, rl = struct.unpack("!HHIH", daten[pos:pos + 10])
            pos += 10
            rd = daten[pos:pos + rl]
            if len(rd) != rl:
                raise ValueError("Eintrag abgeschnitten")
            if typ == 12:
                eintraege.append((name, 12, _dns_name_lesen(daten, pos)[0]))
            elif typ == 33 and rl >= 7:
                port = struct.unpack("!H", rd[4:6])[0]
                eintraege.append((name, 33, (_dns_name_lesen(daten, pos + 6)[0], port)))
            elif typ == 16:
                txt, i = {}, 0
                while i < rl:
                    n = rd[i]
                    teil = rd[i + 1:i + 1 + n].decode("utf-8", "replace")
                    k, _s, v = teil.partition("=")
                    if k:
                        txt[k.lower()] = v
                    i += 1 + n
                eintraege.append((name, 16, txt))
            elif typ == 1 and rl == 4:
                eintraege.append((name, 1, socket.inet_ntoa(rd)))
            elif typ == 28 and rl == 16:                   # 1.4.0: IPv6-Adresse (manche Geräte melden nur diese)
                eintraege.append((name, 28, socket.inet_ntop(socket.AF_INET6, rd)))
            pos += rl
        return eintraege
    except (struct.error, ValueError, IndexError):
        return []


def _lokale_adressen() -> list:
    """IPv4-Adressen der eigenen Schnittstellen (ohne Loopback); mehrere, damit auch bei VPN/WLAN+LAN gesucht wird."""
    adressen: list = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            adressen.append(info[4][0])
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("224.0.0.251", 5353))           # sendet nichts, ermittelt nur die Standardroute
            adressen.append(s.getsockname()[0])
    except OSError:
        pass
    ergebnis: list = []
    for a in adressen:
        if a and not a.startswith("127.") and a != _ANY and a not in ergebnis:
            ergebnis.append(a)
    return ergebnis


def _schnittstellen_v6() -> list:
    """(Nummer, Name) der Netzwerk-Schnittstellen ohne Loopback, für die IPv6-Suche. Leer, wenn IPv6 fehlt."""
    try:
        if not socket.has_ipv6:
            return []
        return [(i, n) for i, n in socket.if_nameindex() if n != "lo" and not n.lower().startswith("loopback")]
    except (OSError, AttributeError):
        return []


def _v6_klasse(adresse: str) -> int:
    """Reihenfolge für IPv6-Adressen eines Geräts: 0 = privat (fc00::/7, bleibt im Heimnetz und braucht keine Schnittstellenangabe),
    1 = link-lokal (fe80::/10, nur im eigenen Segment, mit %Schnittstelle), 2 = öffentlich (oft von Router/Firewall nicht zugelassen),
    9 = unbrauchbar (Loopback, Gruppe, unspezifiziert, keine Adresse)."""
    try:
        ip = ipaddress.IPv6Address(adresse.split("%", 1)[0])
    except ValueError:
        return 9
    if ip.is_loopback or ip.is_multicast or ip.is_unspecified:
        return 9
    if (int(ip) >> 121) == 0x7E:
        return 0
    if ip.is_link_local:
        return 1
    return 2


def _mit_zone(adresse: str, schnittstelle: str) -> str:
    """Link-lokale Adressen sind nur mit Schnittstelle (fe80::1%wlan0) benutzbar; alle anderen bleiben unverändert."""
    if "%" in adresse or not schnittstelle or _v6_klasse(adresse) != 1:
        return adresse
    return f"{adresse}%{schnittstelle}"


def _adressen_ordnen(v4: list, v6: list) -> list:
    """Alle Kandidaten eines Geräts in der Reihenfolge, in der sie versucht werden: IPv4, dann IPv6 privat, link-lokal, öffentlich."""
    ergebnis: list = []
    for a in list(v4) + sorted((x for x in v6 if _v6_klasse(x) != 9), key=lambda x: (_v6_klasse(x), x)):
        if a and a not in ergebnis:
            ergebnis.append(a)
    return ergebnis


def _erste_erreichbare(kandidaten: list, port: int, frist: float = SONDE_FRIST) -> str:
    """Probiert die Kandidaten der Reihe nach per TCP-Verbindung und liefert die erste, die antwortet (sonst die erste).
    Es werden keine Daten gesendet. Bei einer einzigen Adresse oder IPv4 an erster Stelle wird nicht gesondert geprüft."""
    if len(kandidaten) < 2 or ":" not in kandidaten[0]:
        return kandidaten[0]
    for a in kandidaten:
        try:
            with socket.create_connection((a, int(port)), timeout=frist):
                return a
        except (OSError, ValueError):
            continue
    return kandidaten[0]


def geraete_suchen(dauer: float = 3.0, ziel: tuple = MDNS_ZIEL, adressen: Optional[list] = None,
                  ipv6: Optional[bool] = None, ziel_v6: tuple = MDNS_ZIEL_V6, schnittstellen_v6: Optional[list] = None) -> list:
    """Sucht eSCL-Scanner im lokalen Netz (mDNS). Gibt je Geraet ein Woerterbuch zurueck:
    name, modell, adresse (IP), port_https, port_http, vorschlag {port, https}. Blockiert hoechstens `dauer` Sekunden.
    `ziel`, `adressen`, `ziel_v6` und `schnittstellen_v6` sind fuer Tests austauschbar. 1.4.0: Geraete, die sich nur ueber IPv6
    melden (z. B. HP OfficeJet Pro 8730), werden ebenfalls gefunden; `ipv6=None` heisst: nur bei der echten Suche (ohne `adressen`).
    Bei mehreren Adressen eines Geraets gewinnt die erste erreichbare (IPv4, privat, link-lokal, oeffentlich)."""
    if ipv6 is None:
        ipv6 = adressen is None
    if adressen is None:
        adressen = _lokale_adressen() or [_ANY]
    socks: list = []
    for a in adressen:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
            s.bind((a, 0))
            if a != _ANY:
                s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(a))
            s.setblocking(False)
            socks.append(s)
        except OSError:
            s.close()                                  # 1.5: Schnittstelle unbrauchbar -> Socket nicht offen lassen
    zonen: dict = {}      # Socket -> Name der Schnittstelle (nur IPv6)
    if ipv6:
        for idx, name in (schnittstellen_v6 if schnittstellen_v6 is not None else _schnittstellen_v6()):
            s6 = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM)
            try:
                s6.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_IF, idx)
                s6.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_HOPS, 255)
                s6.bind(("::", 0))
                s6.setblocking(False)
                socks.append(s6)
                zonen[s6] = (idx, name)
            except OSError:
                s6.close()                             # Schnittstelle ohne IPv6: einfach auslassen
    if not socks:
        raise ScanFehler(SP.t('pn.037'))
    ptr: dict = {}      # Instanzname -> verschluesselt?
    srv: dict = {}      # Instanzname -> (Zielname, Port)
    txt: dict = {}      # Instanzname -> Woerterbuch
    a_rec: dict = {}    # Zielname -> IP
    aaaa_rec: dict = {}  # 1.4.0: Zielname -> Liste von IPv6-Adressen (link-lokale mit Schnittstelle)
    absender: dict = {}  # Instanzname -> IP des Antwortenden
    ende = time.monotonic() + max(0.5, float(dauer))

    def senden(fragen: list) -> None:
        paket = _dns_frage(fragen)
        for s in socks:
            try:
                if s in zonen:
                    s.sendto(paket, (ziel_v6[0], ziel_v6[1], 0, zonen[s][0]))
                else:
                    s.sendto(paket, ziel)
            except OSError:
                pass

    def sammeln(bis: float) -> None:
        while time.monotonic() < bis:
            bereit, _w, _x = select.select(socks, [], [], max(0.0, min(0.2, bis - time.monotonic())))
            for s in bereit:
                try:
                    daten, von = s.recvfrom(MDNS_MAX_PAKET)
                except OSError:
                    continue
                zone = zonen[s][1] if s in zonen else ""
                von = (_mit_zone(von[0], zone),) + tuple(von[1:])
                for name, typ, wert in _dns_lesen(daten):
                    n = name.lower()
                    if typ == 12 and len(ptr) < MDNS_MAX_TREFFER:
                        for dienst, verschl in MDNS_DIENSTE:
                            if n == dienst:
                                ptr[wert] = verschl
                                absender.setdefault(wert.lower(), von[0])
                    elif typ == 33:
                        srv[n] = wert
                        absender.setdefault(n, von[0])
                    elif typ == 16:
                        txt[n] = wert
                    elif typ == 1:
                        a_rec[n] = wert
                    elif typ == 28 and _v6_klasse(wert) != 9:
                        lst = aaaa_rec.setdefault(n, [])
                        wert = _mit_zone(wert, zone)
                        if wert not in lst and len(lst) < 8:
                            lst.append(wert)

    try:
        scheibe = (ende - time.monotonic()) / 3
        senden([(d, 12) for d, _v in MDNS_DIENSTE])
        sammeln(time.monotonic() + scheibe)
        fehlend = [i for i in ptr if i.lower() not in srv]
        if fehlend:                                    # Geraet hat nur den Zeiger geschickt: Dienst und Texte erfragen
            senden([(i, 33) for i in fehlend] + [(i, 16) for i in fehlend])
        sammeln(time.monotonic() + scheibe)
        fehlend_a = sorted({z for z, _p in srv.values() if z.lower() not in a_rec and z.lower() not in aaaa_rec})
        if fehlend_a:                                  # Adresse des Geraets erfragen
            senden([(z, 1) for z in fehlend_a] + ([(z, 28) for z in fehlend_a] if zonen else []))
        sammeln(ende)
    finally:
        for s in socks:
            s.close()
    treffer: dict = {}
    gewaehlt: dict = {}   # Zielname -> gewaehlte Adresse (je Geraet einmal, damit https- und http-Eintrag zusammenfinden)
    for instanz, verschl in ptr.items():
        n = instanz.lower()
        if n not in srv:
            continue
        host, port = srv[n]
        ip = gewaehlt.get(host.lower())
        if ip is None:
            sender = absender.get(n, "")
            v4 = [a_rec[host.lower()]] if a_rec.get(host.lower()) else ([sender] if sender and ":" not in sender else [])
            v6 = list(aaaa_rec.get(host.lower(), []))
            if sender and ":" in sender and sender not in v6 and not v4:
                v6.append(sender)
            kand = _adressen_ordnen(v4, v6)
            ip = _erste_erreichbare(kand, int(port)) if kand else ""
            gewaehlt[host.lower()] = ip
        if not ip:
            continue
        name = instanz.split("._", 1)[0]
        t = treffer.setdefault(ip, {"name": name, "modell": "", "adresse": ip, "port_https": 0, "port_http": 0})
        modell = (txt.get(n) or {}).get("ty", "")
        if modell and not t["modell"]:
            t["modell"] = modell
        t["port_https" if verschl else "port_http"] = int(port)
    ergebnis = []
    for t in treffer.values():
        t["vorschlag"] = ({"port": t["port_https"], "https": True} if t["port_https"]
                          else {"port": t["port_http"], "https": False})
        ergebnis.append(t)
    return sorted(ergebnis, key=lambda x: (x["name"].lower(), x["adresse"]))
