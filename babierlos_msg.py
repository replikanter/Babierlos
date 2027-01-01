# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""
babierlos_msg – liest Outlook-Nachrichten (.msg) und macht daraus eine E-Mail im Standardformat (neu in Version 0.11.0)

Eine .msg-Datei ist ein „Compound File“ (MS-CFB, wie ältere Word-Dateien): ein kleines Dateisystem in einer Datei mit
Ordnern („Storages“) und Datenströmen. Outlook legt darin die Eigenschaften der Mail ab (MS-OXMSG, MAPI):
Betreff, Absender, Empfänger, Datum, Text und die Anhänge. Dieses Modul liest nur das, was der Import braucht, und gibt
eine email.message.EmailMessage zurück. Der bestehende E-Mail-Import (.eml) arbeitet damit unverändert weiter.

Eigener Leser, nur Standardbibliothek: Das verbreitete Paket extract-msg steht unter der GPL und passt nicht zur
Weitergabe dieses Programms; olefile wäre eine zusätzliche Abhängigkeit.

Unterstützt: Text (einfach, HTML, Outlook-RTF), Absender, Empfänger (An, Cc), Datum, Anhänge (auch Bilder im Text),
Unicode- und ANSI-Zeichenketten mit Zeichensatz der Nachricht, eingebettete Nachrichten (als E-Mail-Anhang gemeldet,
wie bei .eml).
Nicht unterstützt: verschlüsselte oder signierte Nachrichten (der Inhalt liegt in einem Signaturcontainer; es gibt eine
klare Meldung), Besprechungsserien, Kategorien/Schlagwörter, Anhänge, die nur als OLE-Objekt vorliegen.

Sicherheit: Die Datei stammt von Fremden und wird als nicht vertrauenswürdig behandelt.
* Größenbegrenzung für die Datei, die Zahl der Verzeichniseinträge, der Anhänge und die Schachtelungstiefe.
* Jede Sektorkette wird auf Schleifen und Überlänge geprüft; Längenangaben werden gegen die Dateigröße begrenzt.
* Es wird nichts ausgeführt, nichts nachgeladen und nichts ins Netz gesendet. OLE-Objekte werden nicht geöffnet.

Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
Copyright 2026 – Nutzung auf eigene Gefahr, keine Haftung
"""

import babierlos_sprache as SP
import codecs
import datetime
import email.utils
import mimetypes
import re
import struct
from email.message import EmailMessage

MSG_MAX_BYTES = 100 * 1024 * 1024      # größere Dateien werden nicht gelesen
EINTRAEGE_MAX = 20000                  # Verzeichniseinträge im Container
ANHAENGE_MAX = 200                     # Anhänge je Nachricht
EMPFAENGER_MAX = 2000                  # Empfänger je Nachricht
TIEFE_MAX = 3                          # eingebettete Nachrichten in Nachrichten
HEADER_ANZEIGE_MAX = 4000              # Länge von Empfängerlisten in den Kopfzeilen

_SIGNATUR = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_ENDE = 0xFFFFFFFE
_FREI = 0xFFFFFFFF
_MAX_SEKTOR = 0xFFFFFFFA               # ab hier sind es FAT-Sondermarken, keine Sektoren

# Eigenschafts-Kennungen (MAPI)
P_KLASSE = 0x001A
P_BETREFF = 0x0037
P_BETREFF_NORM = 0x0E1D
P_GESENDET_UM = 0x0039
P_ZUGESTELLT_UM = 0x0E06
P_KOPFZEILEN = 0x007D
P_TEXT = 0x1000
P_RTF = 0x1009
P_HTML = 0x1013
P_ABSENDER_NAME = 0x0C1A
P_ABSENDER_ART = 0x0C1E
P_ABSENDER_ADRESSE = 0x0C1F
P_ABSENDER_SMTP = 0x5D01
P_VERTRETEN_NAME = 0x0042
P_VERTRETEN_ART = 0x0064
P_VERTRETEN_ADRESSE = 0x0065
P_VERTRETEN_SMTP = 0x5D02
P_ANZEIGE_AN = 0x0E04
P_ANZEIGE_CC = 0x0E03
P_CODEPAGE = 0x3FFD
P_INTERNET_CODEPAGE = 0x3FDE
P_EMPF_TYP = 0x0C15
P_EMPF_NAME = 0x3001
P_EMPF_ART = 0x3002
P_EMPF_ADRESSE = 0x3003
P_EMPF_SMTP = 0x39FE
P_ANH_DATEN = 0x3701
P_ANH_KURZNAME = 0x3704
P_ANH_ART = 0x3705
P_ANH_LANGNAME = 0x3707
P_ANH_MIME = 0x370E
P_ANH_CID = 0x3712
P_ANH_NAME = 0x3001


class MsgFehler(Exception):
    """Die .msg-Datei ist nicht lesbar oder nicht unterstützt. Der Text ist für Anwender gedacht."""


# ── Compound File ───────────────────────────────────────────────────────────

class _Cfb:
    def __init__(self, daten):
        if len(daten) > MSG_MAX_BYTES:
            raise MsgFehler(SP.t('pm.000'))
        if len(daten) < 512 or daten[:8] != _SIGNATUR:
            raise MsgFehler(SP.t('pm.001'))
        self.d = daten
        major, = struct.unpack_from("<H", daten, 26)
        bom, sektor_shift, mini_shift = struct.unpack_from("<HHH", daten, 28)
        if bom != 0xFFFE or major not in (3, 4) or sektor_shift not in (9, 12) or mini_shift != 6:
            raise MsgFehler(SP.t('pm.002'))
        self.major = major
        self.ss = 1 << sektor_shift
        self.mss = 1 << mini_shift
        (_n_dir, n_fat, erster_dir, _ts, self.mini_grenze, erster_minifat, n_minifat,
         erster_difat, n_difat) = struct.unpack_from("<IIIIIIIII", daten, 40)
        self.n_sektoren = max(0, (len(daten) - 512) // self.ss)
        difat = list(struct.unpack_from("<109I", daten, 76))
        sek = erster_difat
        n = 0
        while n_difat and sek < _MAX_SEKTOR and n < n_difat and n < 100000:
            roh = self._sektor(sek)
            werte = struct.unpack("<%dI" % (self.ss // 4), roh)
            difat.extend(werte[:-1])
            sek = werte[-1]
            n += 1
        fat_sektoren = [s for s in difat if s < _MAX_SEKTOR][:max(n_fat, 0) or None]
        fat: list[int] = []
        for s in fat_sektoren:
            fat.extend(struct.unpack("<%dI" % (self.ss // 4), self._sektor(s)))
            if len(fat) > self.n_sektoren + self.ss:
                break
        self.fat = fat
        # Verzeichnis
        dir_ketten = self._kette(erster_dir)
        roh = b"".join(self._sektor(s) for s in dir_ketten)
        anzahl = len(roh) // 128
        if anzahl > EINTRAEGE_MAX:
            raise MsgFehler(SP.t('pm.003'))
        self.eintraege = []
        for i in range(anzahl):
            e = roh[i * 128:(i + 1) * 128]
            namelen, typ = struct.unpack_from("<HB", e, 64)
            name = ""
            if 2 <= namelen <= 64 and typ in (1, 2, 5):
                name = e[:namelen - 2].decode("utf-16-le", "replace")
            links, rechts, kind = struct.unpack_from("<III", e, 68)
            start, groesse = struct.unpack_from("<IQ", e, 116)
            if major == 3:
                groesse &= 0xFFFFFFFF
            self.eintraege.append({"name": name, "typ": typ, "l": links, "r": rechts, "k": kind,
                                   "start": start, "groesse": groesse})
        if not self.eintraege or self.eintraege[0]["typ"] != 5:
            raise MsgFehler(SP.t('pm.004'))
        # Mini-FAT und Mini-Stream
        self.minifat: list[int] = []
        if n_minifat and erster_minifat < _MAX_SEKTOR:
            for s in self._kette(erster_minifat):
                self.minifat.extend(struct.unpack("<%dI" % (self.ss // 4), self._sektor(s)))
        wurzel = self.eintraege[0]
        self.ministream = b""
        if wurzel["start"] < _MAX_SEKTOR and wurzel["groesse"]:
            self.ministream = self._lies_kette(wurzel["start"], wurzel["groesse"])

    def _sektor(self, n):
        if n >= self.n_sektoren:
            raise MsgFehler(SP.t('pm.005'))
        a = 512 + n * self.ss
        return self.d[a:a + self.ss]

    def _kette(self, start):
        """Liste der Sektoren einer Kette in der FAT; erkennt Schleifen."""
        out: list = []
        gesehen: set = set()
        s = start
        while s < _MAX_SEKTOR:
            if s in gesehen or s >= len(self.fat) or len(out) > self.n_sektoren:
                raise MsgFehler(SP.t('pm.006'))
            gesehen.add(s)
            out.append(s)
            s = self.fat[s]
        return out

    def _lies_kette(self, start, groesse):
        if groesse > MSG_MAX_BYTES:
            raise MsgFehler(SP.t('pm.007'))
        teile = [self._sektor(s) for s in self._kette(start)]
        return b"".join(teile)[:groesse]

    def _lies_mini(self, start, groesse):
        out: list = []
        gesehen: set = set()
        s = start
        while s < _MAX_SEKTOR:
            if s in gesehen or s >= len(self.minifat) or len(out) > len(self.ministream) // self.mss + 1:
                raise MsgFehler(SP.t('pm.008'))
            gesehen.add(s)
            a = s * self.mss
            out.append(self.ministream[a:a + self.mss])
            s = self.minifat[s]
        return b"".join(out)[:groesse]

    def lies(self, idx):
        e = self.eintraege[idx]
        if e["typ"] != 2:
            return b""
        if e["groesse"] == 0:
            return b""
        if e["groesse"] < self.mini_grenze:
            return self._lies_mini(e["start"], e["groesse"])
        return self._lies_kette(e["start"], e["groesse"])

    def kinder(self, idx):
        """{Name: Index} der direkten Einträge eines Storage (Baumdurchlauf mit Schleifenschutz)."""
        out, gesehen = {}, set()
        stapel = [self.eintraege[idx]["k"]]
        while stapel:
            i = stapel.pop()
            if i >= len(self.eintraege) or i in gesehen:
                continue
            gesehen.add(i)
            e = self.eintraege[i]
            if e["name"]:
                out[e["name"]] = i
            stapel.append(e["l"])
            stapel.append(e["r"])
        return out


# ── Zeichensätze ────────────────────────────────────────────────────────────

_CODEPAGE_ALIAS = {65001: "utf-8", 20127: "ascii", 28591: "iso-8859-1", 28592: "iso-8859-2", 28605: "iso-8859-15",
                   1200: "utf-16-le", 1201: "utf-16-be", 50220: "iso-2022-jp", 51932: "euc-jp", 936: "gbk",
                   54936: "gb18030", 949: "cp949", 950: "cp950", 932: "cp932", 10000: "mac-roman", 20866: "koi8-r"}


def _codec(codepage):
    if codepage:
        name = _CODEPAGE_ALIAS.get(codepage, "cp%d" % codepage)
        try:
            codecs.lookup(name)
            return name
        except LookupError:
            pass
    return "cp1252"


def _sauber(s, maxlen=None):
    """Steuerzeichen (auch Zeilenumbrüche) für Kopfzeilen ersetzen."""
    s = re.sub(r"[\x00-\x1f\x7f]+", " ", str(s or "")).strip()
    return s[:maxlen] if maxlen else s


def _filetime(roh8):
    """FILETIME (100-ns-Schritte seit 1601) → datetime in UTC oder None."""
    try:
        wert, = struct.unpack("<Q", roh8)
        if wert <= 0:
            return None
        d = datetime.datetime(1601, 1, 1, tzinfo=datetime.timezone.utc) + datetime.timedelta(microseconds=wert // 10)
        if d.year < 1980 or d.year > 2200:
            return None
        return d
    except (struct.error, OverflowError, ValueError):
        return None


# ── Nachricht ───────────────────────────────────────────────────────────────

class _Knoten:
    """Ein Storage der .msg-Datei (Nachricht, Anhang oder Empfänger) mit seinen Eigenschaften."""

    def __init__(self, cfb, idx, kopf):
        self.cfb = cfb
        self.idx = idx
        self.namen = cfb.kinder(idx)
        self.feste = {}
        roh = b""
        if "__properties_version1.0" in self.namen:
            roh = cfb.lies(self.namen["__properties_version1.0"])
        for a in range(kopf, len(roh) - 15, 16):
            tag, _flags, _wert = struct.unpack_from("<IIQ", roh, a)
            self.feste[tag >> 16, tag & 0xFFFF] = roh[a + 8:a + 16]
        self.codepage = 0

    def zahl(self, pid):
        for typ in (0x0003, 0x0002, 0x000B):
            v = self.feste.get((pid, typ))
            if v is not None:
                return struct.unpack_from("<i", v, 0)[0]
        return None

    def zeit(self, pid):
        v = self.feste.get((pid, 0x0040))
        return _filetime(v) if v else None

    def _strom(self, pid, typ):
        n = "__substg1.0_%04X%04X" % (pid, typ)
        i = self.namen.get(n)
        return self.cfb.lies(i) if i is not None else None

    def text(self, pid):
        """Zeichenkette (Unicode oder ANSI) oder None."""
        roh = self._strom(pid, 0x001F)
        if roh is not None:
            return roh.decode("utf-16-le", "replace").rstrip("\x00")
        roh = self._strom(pid, 0x001E)
        if roh is not None:
            return roh.decode(_codec(self.codepage), "replace").rstrip("\x00")
        return None

    def binaer(self, pid):
        roh = self._strom(pid, 0x0102)
        if roh is None:
            for typ in (0x001F, 0x001E):
                roh = self._strom(pid, typ)
                if roh is not None:
                    return roh
        return roh

    def unterknoten(self, praefix):
        return [self.namen[n] for n in sorted(self.namen) if n.startswith(praefix)]


# ── Outlook-RTF (komprimiert, LZFu) ─────────────────────────────────────────

_RTF_VORLAGE = (b"{\\rtf1\\ansi\\mac\\deff0\\deftab720{\\fonttbl;}{\\f0\\fnil \\froman \\fswiss \\fmodern \\fscript "
                b"\\fdecor MS Sans SerifSymbolArialTimes New RomanCourier{\\colortbl\\red0\\green0\\blue0\r\n\\par "
                b"\\pard\\plain\\f0\\fs20\\b\\i\\u\\tx")


def rtf_entpacken(roh, grenze=20 * 1024 * 1024):
    """Entpackt das komprimierte Outlook-RTF (Eigenschaft 0x1009). Gibt Bytes oder None zurück."""
    if len(roh) < 16:
        return None
    _gross, rohlaenge, typ, _crc = struct.unpack_from("<IIII", roh, 0)
    daten = roh[16:]
    if typ == 0x414C454D:                         # „MELA“: unkomprimiert
        return daten[:rohlaenge]
    if typ != 0x75465A4C or rohlaenge > grenze:   # „LZFu“
        return None
    wb = bytearray(_RTF_VORLAGE) + bytearray(4096 - len(_RTF_VORLAGE))
    schreib = len(_RTF_VORLAGE)
    out = bytearray()
    i = 0
    try:
        while i < len(daten) and len(out) < rohlaenge:
            ctrl = daten[i]
            i += 1
            for bit in range(8):
                if ctrl & (1 << bit):
                    b0, b1 = daten[i], daten[i + 1]
                    i += 2
                    off = (b0 << 4) | (b1 >> 4)
                    ln = (b1 & 0x0F) + 2
                    if off == schreib % 4096:
                        return bytes(out[:rohlaenge])
                    for k in range(ln):
                        b = wb[(off + k) % 4096]
                        out.append(b)
                        wb[schreib % 4096] = b
                        schreib += 1
                else:
                    if i >= len(daten):
                        break
                    b = daten[i]
                    i += 1
                    out.append(b)
                    wb[schreib % 4096] = b
                    schreib += 1
                if len(out) >= rohlaenge:
                    break
    except IndexError:
        pass
    return bytes(out[:rohlaenge]) if out else None


def rtf_zu_text(rtf, codepage=1252):
    """Sehr einfache Umwandlung von RTF in Text. Eingekapseltes HTML (\\fromhtml) wird als HTML-Text geliefert:
    Rückgabe (text, ist_html)."""
    if isinstance(rtf, bytes):
        rtf = rtf.decode("latin-1")
    html = "\\fromhtml" in rtf[:2000]
    codec = _codec(codepage)
    m = re.search(r"\\ansicpg(\d+)", rtf[:2000])
    if m:
        codec = _codec(int(m.group(1)))
    uebergehen = {"fonttbl", "colortbl", "stylesheet", "info", "pict", "header", "footer", "generator",
                  "listtable", "listoverridetable", "revtbl", "rsidtbl", "themedata", "colorschememapping",
                  "datastore", "latentstyles", "xmlnstbl", "mmathPr", "object", "fldinst", "bkmkstart", "bkmkend"}
    out = []
    stapel = []                       # je Gruppe: (überspringen, htmlrtf, uc)
    skip, htmlrtf, uc = False, False, 1
    i, n = 0, len(rtf)
    pending_skip_zeichen = 0
    while i < n:
        c = rtf[i]
        if c == "{":
            stapel.append((skip, htmlrtf, uc))
            i += 1
            if rtf.startswith("\\*", i):
                m = re.match(r"\\\*\\([a-zA-Z]+)", rtf[i:i + 40])
                if m and not (html and m.group(1) == "htmltag"):
                    skip = True
                elif not m:
                    skip = True
            continue
        if c == "}":
            if stapel:
                skip, htmlrtf, uc = stapel.pop()
            i += 1
            continue
        if c == "\\":
            i += 1
            if i >= n:
                break
            d = rtf[i]
            if d in "\\{}":
                if not skip and not (html and htmlrtf):
                    out.append(d)
                i += 1
            elif d == "'":
                h = rtf[i + 1:i + 3]
                i += 3
                if pending_skip_zeichen:
                    pending_skip_zeichen -= 1
                    continue
                try:
                    z = bytes([int(h, 16)]).decode(codec, "replace")
                except ValueError:
                    z = ""
                if not skip and not (html and htmlrtf):
                    out.append(z)
            elif d == "~":
                if not skip:
                    out.append("\u00a0")
                i += 1
            elif d in "-_":
                i += 1
            elif d in "\r\n":
                i += 1
            elif d == "*":
                i += 1
            elif d.isalpha():
                m = re.match(r"([a-zA-Z]+)(-?\d+)? ?", rtf[i:i + 40])
                if m is None:            # kann nicht vorkommen (d ist ein Buchstabe); nur zur Absicherung
                    i += 1
                    continue
                wort, zahl = m.group(1), m.group(2)
                i += m.end()
                if wort in uebergehen and not html or wort in ("fonttbl", "colortbl", "stylesheet", "pict"):
                    skip = True
                elif wort == "htmlrtf":
                    htmlrtf = zahl != "0"
                elif wort == "uc" and zahl is not None:
                    uc = max(0, int(zahl))
                elif wort == "u" and zahl is not None:
                    v = int(zahl)
                    if v < 0:
                        v += 65536
                    if not skip and not (html and htmlrtf):
                        out.append(chr(v))
                    pending_skip_zeichen = uc
                elif wort in ("par", "line", "sect", "page") and not html:
                    out.append("\n")
                elif wort == "tab" and not html:
                    out.append("\t")
                elif wort in ("par", "line") and html and not htmlrtf:
                    out.append("\n")
            else:
                i += 1
            continue
        i += 1
        if c in "\r\n":
            continue
        if pending_skip_zeichen:
            pending_skip_zeichen -= 1
            continue
        if not skip and not (html and htmlrtf):
            out.append(c)
    text = "".join(out)
    if html:
        return text, True
    return re.sub(r"\n{3,}", "\n\n", text).strip(), False


# ── Auswertung ──────────────────────────────────────────────────────────────

def _smtp_oder_leer(*kandidaten):
    for k in kandidaten:
        k = _sauber(k)
        if "@" in k and " " not in k:
            return k
    return ""


def _adresse(name, adresse):
    """Eine Adresse für eine Kopfzeile: 'Name <a@b.de>' oder nur der Name/die Adresse."""
    name, adresse = _sauber(name), _sauber(adresse)
    if adresse and name and name.lower() != adresse.lower():
        return email.utils.formataddr((name, adresse))
    return adresse or name


def _mime_aus(name, mime):
    mime = _sauber(mime).lower()
    if re.fullmatch(r"[a-z0-9.+-]+/[a-z0-9.+-]+", mime or "") and not mime.startswith(("multipart/", "message/")):
        return tuple(mime.split("/", 1))
    t, _ = mimetypes.guess_type(name or "")
    if t and "/" in t:
        return tuple(t.split("/", 1))
    return ("application", "octet-stream")


def _kopf_aus_header(kopfzeilen, feld):
    """Wert einer Zeile aus den Internet-Kopfzeilen (Eigenschaft 0x007D) oder ''."""
    if not kopfzeilen:
        return ""
    m = re.search(r"(?im)^%s:[ \t]*(.*(?:\r?\n[ \t].*)*)" % re.escape(feld), kopfzeilen)
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""


def _nachricht(cfb, idx, tiefe, ebene_kopf):
    msg_k = _Knoten(cfb, idx, ebene_kopf)
    cp = msg_k.zahl(P_INTERNET_CODEPAGE) or msg_k.zahl(P_CODEPAGE) or 0
    msg_k.codepage = cp
    klasse = _sauber(msg_k.text(P_KLASSE) or "")
    if re.match(r"IPM\.Note\.(SMIME|Secure)", klasse, re.I) and not re.search(r"MultipartSigned", klasse, re.I):
        raise MsgFehler(SP.t('msg.verschluesselt', k=klasse[:60]))
    if klasse and (not re.match(r"IPM(\.|$)", klasse, re.I)
                   or re.match(r"IPM\.(Appointment|Task|Contact|StickyNote|Activity|DistList|Journal)", klasse, re.I)):
        raise MsgFehler(SP.t('msg.keine_mail', k=klasse[:60]))

    betreff = _sauber(msg_k.text(P_BETREFF) or msg_k.text(P_BETREFF_NORM) or "", 300)
    kopfzeilen = msg_k.text(P_KOPFZEILEN) or ""

    # Absender
    a_name = msg_k.text(P_VERTRETEN_NAME) or msg_k.text(P_ABSENDER_NAME) or ""
    a_art = (msg_k.text(P_VERTRETEN_ART) or msg_k.text(P_ABSENDER_ART) or "").upper()
    a_adr = _smtp_oder_leer(msg_k.text(P_VERTRETEN_SMTP), msg_k.text(P_ABSENDER_SMTP),
                            msg_k.text(P_ABSENDER_ADRESSE) if a_art in ("", "SMTP") else "",
                            msg_k.text(P_VERTRETEN_ADRESSE) if a_art in ("", "SMTP") else "")
    if not a_adr:
        a_adr = _smtp_oder_leer(_kopf_aus_header(kopfzeilen, "From").split("<")[-1].rstrip("> "))
    von = _adresse(a_name, a_adr)

    # Empfänger
    an: list[str] = []
    cc: list[str] = []
    for ridx in msg_k.unterknoten("__recip_version1.0_#")[:EMPFAENGER_MAX]:
        r = _Knoten(cfb, ridx, 8)
        r.codepage = cp
        adr = _smtp_oder_leer(r.text(P_EMPF_SMTP), r.text(P_EMPF_ADRESSE) if (r.text(P_EMPF_ART) or "").upper() in ("", "SMTP") else "")
        eintrag = _adresse(r.text(P_EMPF_NAME), adr)
        if not eintrag:
            continue
        (cc if r.zahl(P_EMPF_TYP) == 2 else an if r.zahl(P_EMPF_TYP) in (1, None) else []).append(eintrag)
    if not an and not cc:
        for pid, liste in ((P_ANZEIGE_AN, an), (P_ANZEIGE_CC, cc)):
            t = _sauber(msg_k.text(pid) or "")
            if t:
                liste.append(t)

    # Datum
    datum = None
    d = _kopf_aus_header(kopfzeilen, "Date")
    if d:
        try:
            datum = email.utils.parsedate_to_datetime(d)
        except (TypeError, ValueError, IndexError):
            datum = None
    if datum is None:
        datum = msg_k.zeit(P_GESENDET_UM) or msg_k.zeit(P_ZUGESTELLT_UM)

    # Text
    text = msg_k.text(P_TEXT)
    html_roh = msg_k.binaer(P_HTML)
    html = None
    if html_roh:
        if isinstance(html_roh, bytes):
            for cod in ("utf-8", _codec(cp)):
                try:
                    html = html_roh.decode(cod)
                    break
                except (UnicodeDecodeError, LookupError):
                    continue
            if html is None:
                html = html_roh.decode("cp1252", "replace")
        html = html.replace("\x00", "")
    if not (text or "").strip() and not (html or "").strip():
        roh = msg_k.binaer(P_RTF)
        rtf = rtf_entpacken(roh) if roh else None
        if rtf:
            t, ist_html = rtf_zu_text(rtf, cp or 1252)
            if ist_html:
                html = t
            else:
                text = t

    msg = EmailMessage()
    if von:
        msg["From"] = von[:HEADER_ANZEIGE_MAX]
    if an:
        msg["To"] = ", ".join(an)[:HEADER_ANZEIGE_MAX]
    if cc:
        msg["Cc"] = ", ".join(cc)[:HEADER_ANZEIGE_MAX]
    if betreff:
        msg["Subject"] = betreff
    if datum is not None:
        try:
            msg["Date"] = email.utils.format_datetime(datum if datum.tzinfo else datum.replace(tzinfo=datetime.timezone.utc))
        except (ValueError, OverflowError):
            pass
    if (text or "").strip():
        msg.set_content((text or "").replace("\r\n", "\n").replace("\r", "\n"))
        if (html or "").strip():
            msg.add_alternative(html, subtype="html")
    elif (html or "").strip():
        msg.set_content(html, subtype="html")
    else:
        msg.set_content("")

    # Anhänge
    for k, aidx in enumerate(msg_k.unterknoten("__attach_version1.0_#")):
        if k >= ANHAENGE_MAX:
            break
        a = _Knoten(cfb, aidx, 8)
        a.codepage = cp
        art = a.zahl(P_ANH_ART)
        name = _sauber(a.text(P_ANH_LANGNAME) or a.text(P_ANH_KURZNAME) or a.text(P_ANH_NAME) or "", 200)
        if art == 5:                                      # eingebettete Nachricht
            sub = a.namen.get("__substg1.0_3701000D")
            if sub is None or tiefe >= TIEFE_MAX:
                continue
            try:
                inner = _nachricht(cfb, sub, tiefe + 1, 24)
            except MsgFehler:
                continue
            msg.add_attachment(inner, filename=(name or "Nachricht") if (name or "").lower().endswith(".eml") else (name or "Nachricht") + ".eml")
            continue
        if art not in (1, None):
            continue                                      # OLE-Objekt, Verweis usw.
        daten = a.binaer(P_ANH_DATEN)
        if not daten:
            continue
        haupt, unter = _mime_aus(name, a.text(P_ANH_MIME))
        cid = _sauber(a.text(P_ANH_CID) or "", 200)
        if cid:
            msg.add_attachment(bytes(daten), maintype=haupt, subtype=unter, filename=name or None,
                               cid="<%s>" % cid.strip("<>"), disposition="inline")
        else:
            msg.add_attachment(bytes(daten), maintype=haupt, subtype=unter, filename=name or None)
    return msg


def lies_msg_bytes(daten):
    """Liest eine .msg-Datei aus dem Speicher und gibt eine EmailMessage zurück. Wirft MsgFehler (deutscher Text)."""
    try:
        cfb = _Cfb(bytes(daten))
        return _nachricht(cfb, 0, 0, 32)
    except (struct.error, IndexError, KeyError, ValueError, OverflowError, MemoryError, RecursionError, UnicodeError) as exc:
        raise MsgFehler(SP.t('pm.011')) from exc


def lies_msg(pfad):
    """Liest eine .msg-Datei und gibt eine EmailMessage zurück. Wirft MsgFehler (deutscher Text)."""
    try:
        with open(pfad, "rb") as f:
            daten = f.read(MSG_MAX_BYTES + 1)
    except OSError as exc:
        raise MsgFehler(SP.t('pm.012')) from exc
    return lies_msg_bytes(daten)
