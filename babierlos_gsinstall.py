# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""
babierlos_gsinstall – Ghostscript herunterladen und installieren, nur nach Zustimmung (neu in Version 0.9.0)

Ghostscript (AGPL) wird nicht mitgeliefert. Findet das Programm es nicht, kann der Nutzer hier den offiziellen Windows-
Installer laden lassen. Ablauf, jeder Schritt einzeln und mit Abbruch bei Fehlern:

1. Neueste Fassung erfragen: die Release-Liste des offiziellen Download-Projekts bei GitHub (ArtifexSoftware/ghostpdl-
   downloads), Datei „gs<Version>w64.exe“. Die Adresse der Datei muss https sein und auf GitHub zeigen.
2. Herunterladen in den Datenordner des Programms (Größenbegrenzung, Größe mit der Angabe des Release verglichen).
3. Digitale Signatur durch Windows prüfen lassen: gültig UND Herausgeber Artifex. Sonst wird NICHT installiert.
4. Den Installer starten (normales Installationsfenster; Windows fragt wegen der Administratorrechte nach).
Danach sucht das Programm Ghostscript bei jedem Aufruf neu – ein Neustart ist nicht nötig.

Das ist die zweite Netzverbindung des Programms neben der Versionsabfrage; sie entsteht nur, wenn der Nutzer sie ausdrücklich
auslöst. Eine feste Prüfsumme gibt es nicht (die Fassung ist die jeweils neueste), die Echtheit beruht auf der Signatur.

Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
Copyright 2026 – Nutzung auf eigene Gefahr, keine Haftung
"""

import babierlos_sprache as SP
import hashlib
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import babierlos_kern as K

RELEASE_API = "https://api.github.com/repos/ArtifexSoftware/ghostpdl-downloads/releases/latest"
HOST_ENDUNGEN = ("github.com", "githubusercontent.com")
MAX_API_BYTES = 2 * 1024 * 1024
MAX_INSTALLER_BYTES = 250 * 1024 * 1024
MIN_INSTALLER_BYTES = 5 * 1024 * 1024
ZEITLIMIT_S = 30
HERAUSGEBER = "artifex"                 # muss im Namen des Signaturgebers vorkommen (Groß-/Kleinschreibung egal)
_ASSET = re.compile(r"^gs(\d{3,6})w64\.exe$")
PROJEKT_PFAD = "/ArtifexSoftware/ghostpdl-downloads/releases/download/"     # 0.14.3: nur Dateien aus dem offiziellen Projekt


class GsInstallFehler(Exception):
    pass


def adresse_erlaubt(url):
    """True nur für https-Adressen bei GitHub (github.com, *.github.com, *.githubusercontent.com)."""
    try:
        t = urllib.parse.urlsplit(str(url))
    except ValueError:
        return False
    h = (t.hostname or "").lower()
    return t.scheme == "https" and any(h == e or h.endswith("." + e) for e in HOST_ENDUNGEN)


def aus_artifex_projekt(url):
    """0.14.3 (Review C4, F5): Die Datei aus der Release-Liste muss im offiziellen Projekt liegen
    (github.com/ArtifexSoftware/ghostpdl-downloads/releases/download/…). Die spätere Weiterleitung des Downloads zu
    *.githubusercontent.com prüft weiterhin adresse_erlaubt."""
    try:
        t = urllib.parse.urlsplit(str(url))
    except ValueError:
        return False
    return ((t.hostname or "").lower() == "github.com" and t.path.startswith(PROJEKT_PFAD) and ".." not in t.path
            and "%" not in t.path)


def organisation(subject):
    """Wert des Felds O= aus dem Zertifikatsnamen (Anführungszeichen berücksichtigt), sonst ""."""
    for m in re.finditer(r'(?:^|,)\s*O=("(?:[^"]|"")*"|[^,]*)', str(subject or "")):
        wert = m.group(1).strip()
        if wert.startswith('"') and wert.endswith('"'):
            wert = wert[1:-1].replace('""', '"')
        return wert.strip()
    return ""


def herausgeber_ok(subject):
    """0.14.3 (Review C4, F5): Bisher genügte „artifex“ irgendwo im Namen (auch im CN). Jetzt muss die Organisation (O=)
    mit „Artifex“ beginnen – nur Buchstaben verglichen, damit „Artifex Software, Inc.“ und „Artifex Software Inc“ passen."""
    return re.sub(r"[^a-z]", "", organisation(subject).lower()).startswith(HERAUSGEBER)


def version_aus_dateiname(name):
    """„gs10060w64.exe“ → „10.06.0“ (Hauptversion, zwei Stellen Unterversion, eine Stelle Patch); sonst None."""
    m = _ASSET.match(str(name))
    if not m:
        return None
    d = m.group(1)
    return f"{int(d[:-3])}.{d[-3:-1]}.{d[-1]}"


def release_pruefen(daten):
    """Aus der JSON-Antwort der GitHub-API die Windows-64-Bit-Datei des Releases lesen.
    Rückgabe {"version", "datei", "url", "groesse"}; sonst GsInstallFehler."""
    if not isinstance(daten, dict):
        raise GsInstallFehler(SP.t('pg.000'))
    kandidaten = []
    for a in daten.get("assets") or []:
        if not isinstance(a, dict):
            continue
        v = version_aus_dateiname(a.get("name"))
        url, groesse = a.get("browser_download_url"), a.get("size")
        if v and isinstance(url, str) and adresse_erlaubt(url) and aus_artifex_projekt(url) and isinstance(groesse, int) \
                and MIN_INSTALLER_BYTES <= groesse <= MAX_INSTALLER_BYTES:
            kandidaten.append({"version": v, "datei": a["name"], "url": url, "groesse": groesse})
    if not kandidaten:
        raise GsInstallFehler(SP.t('pg.001'))
    return max(kandidaten, key=lambda k: K.version_tupel(k["version"]))


def release_abfragen(oeffnen=None):
    req = urllib.request.Request(RELEASE_API, headers={
        "User-Agent": f"Babierlos/{K.VERSION} (Ghostscript-Installation)", "Accept": "application/vnd.github+json"})
    try:
        with (oeffnen or K.url_oeffnen)(req, timeout=ZEITLIMIT_S) as r:
            roh = r.read(MAX_API_BYTES + 1)
        if len(roh) > MAX_API_BYTES:
            raise GsInstallFehler(SP.t('pg.002'))
        return release_pruefen(json.loads(roh.decode("utf-8")))
    except urllib.error.HTTPError as e:
        raise GsInstallFehler(SP.t('gs.release_http', c=e.code))
    except (urllib.error.URLError, OSError) as e:
        if K.ist_zertifikatsfehler(e):                      # 0.9.6: eigene Erklärung, Prüfung bleibt an
            K.log(f"Ghostscript-Release-Liste: Zertifikatsfehler {e!r} (Zertifikate: {K.SSL_QUELLE})")
            raise GsInstallFehler(SP.t('pg.003', w=K.netzfehler_grund(e)))
        raise GsInstallFehler(SP.t('pg.004', w=getattr(e, 'reason', e)))
    except ValueError:
        raise GsInstallFehler(SP.t('pg.005'))


WARTEN_S = 1.0                  # 0.9.8: Pause zwischen Umbenennversuchen
UMBENENNEN_VERSUCHE = 10        # Virenscanner/Dienste halten frisch geschriebene Dateien oft kurz fest


def _fehlertext(e):
    """Kurze Ursache ohne Pfad: „Zugriff verweigert, Windows-Fehler 5“."""
    grund = getattr(e, "strerror", None) or e.__class__.__name__
    w = getattr(e, "winerror", None)
    return SP.t('gs.win_fehler', g=grund, w=w) if w else str(grund)


_SCHRITT_KEYS = {"Ordner anlegen": "gs.s.ordner", "Verbindung": "gs.s.verbindung", "Datei anlegen": "gs.s.datei",
                 "Laden": "gs.s.laden", "Umbenennen": "gs.s.umbenennen"}


def _schritt_text(schritt):
    """Anzeigetext eines Schritts (die deutschen Namen bleiben im Protokoll und als interne Marke)."""
    k = _SCHRITT_KEYS.get(schritt)
    return SP.t(k) if k else schritt


def _umbenennen(teil, ziel):
    """teil -> ziel. Bei PermissionError (Scanner/Dienst hält die Datei, oder die Zieldatei ist gesperrt, z. B. weil ein
    früher geladener Installer noch läuft) mehrfach wiederholen; bleibt das Ziel gesperrt, unter Ersatznamen speichern."""
    letzter: OSError = PermissionError("Umbenennen nicht möglich")
    for versuch in range(UMBENENNEN_VERSUCHE):
        try:
            os.replace(teil, ziel)
            return ziel
        except PermissionError as e:
            letzter = e
            if versuch < UMBENENNEN_VERSUCHE - 1:
                time.sleep(WARTEN_S)
    if ziel.exists():
        alt = ziel.with_name(f"{ziel.stem}_{time.strftime('%H%M%S')}{ziel.suffix}")
        try:
            os.replace(teil, alt)
            K.log(f"Ghostscript-Download: {ziel.name} ist gesperrt, gespeichert als {alt.name}")
            return alt
        except PermissionError as e:
            letzter = e
    raise letzter


def herunterladen(info, ziel_ordner, progress=None, cancel=None, oeffnen=None):
    """Lädt die Datei aus info (von release_pruefen) in ziel_ordner. Rückgabe (Pfad, SHA-256-Hex)."""
    if not adresse_erlaubt(info["url"]):
        raise GsInstallFehler(SP.t('pg.006'))
    ziel_ordner = Path(ziel_ordner)
    name = re.sub(r"[^A-Za-z0-9._-]", "_", info["datei"])
    teil, ziel = ziel_ordner / (name + ".teil"), ziel_ordner / name
    req = urllib.request.Request(info["url"], headers={"User-Agent": f"Babierlos/{K.VERSION} (Ghostscript-Installation)"})
    sha, n, t0 = hashlib.sha256(), 0, time.monotonic()
    schritt = "Ordner anlegen"
    try:
        ziel_ordner.mkdir(parents=True, exist_ok=True)
        schritt = "Verbindung"
        with (oeffnen or K.url_oeffnen)(req, timeout=ZEITLIMIT_S) as r:
            if hasattr(r, "geturl") and not adresse_erlaubt(r.geturl()):
                raise GsInstallFehler(SP.t('pg.007'))
            schritt = "Datei anlegen"
            with open(teil, "wb") as f:
                schritt = "Laden"
                while True:
                    if cancel and cancel():
                        raise K.Cancelled()
                    block = r.read(256 * 1024)
                    if not block:
                        break
                    n += len(block)
                    if n > MAX_INSTALLER_BYTES or n > info["groesse"]:
                        raise GsInstallFehler(SP.t('pg.008'))
                    sha.update(block)
                    f.write(block)
                    if progress and time.monotonic() - t0 > 0.5:
                        progress(SP.t('gs.laden', a=f"{n / 1e6:.0f}", b=f"{info['groesse'] / 1e6:.0f}"))
                        t0 = time.monotonic()
        if n != info["groesse"]:
            raise GsInstallFehler(SP.t('pg.009', n=n, w=info['groesse']))
        schritt = "Umbenennen"
        ziel = _umbenennen(teil, ziel)
    except urllib.error.URLError as e:
        if K.ist_zertifikatsfehler(e):                      # 0.9.6: eigene Erklärung, Prüfung bleibt an
            K.log(f"Ghostscript-Download: Zertifikatsfehler {e!r} (Zertifikate: {K.SSL_QUELLE})")
            raise GsInstallFehler(SP.t('pg.010', w=K.netzfehler_grund(e))) from e
        raise GsInstallFehler(SP.t('pg.011', w=getattr(e, 'reason', e))) from e
    except OSError as e:
        K.log(f"Ghostscript-Download: Schritt „{schritt}“ fehlgeschlagen: {e!r} (Ordner: {ziel_ordner})")
        hinweis = (SP.t('gs.virenscanner') if isinstance(e, PermissionError) else "")
        raise GsInstallFehler(SP.t('pg.012', schritt=_schritt_text(schritt), w=_fehlertext(e), hinweis=hinweis)) from e
    finally:
        try:
            if teil.exists():
                teil.unlink()
        except OSError:
            pass
    return ziel, sha.hexdigest()


_PS_SIGNATUR = ("$s = Get-AuthenticodeSignature -LiteralPath $env:BB_DATEI; "
                "$o = @{ Status = [string]$s.Status; Subject = ''; }; "
                "if ($s.SignerCertificate) { $o.Subject = [string]$s.SignerCertificate.Subject }; "
                "$o | ConvertTo-Json -Compress")


def signatur_pruefen(datei, ausfuehren=None):
    """Lässt Windows die Authenticode-Signatur prüfen. Rückgabe (ok, Herausgeber-Text, Status).
    ok nur bei Status „Valid“ und Herausgeber mit „Artifex“. Außerhalb von Windows: nie ok."""
    if os.name != "nt" and ausfuehren is None:
        return False, "", SP.t('gs.nur_windows')
    try:
        if ausfuehren:
            roh = ausfuehren(str(datei))
        else:
            env = dict(os.environ, BB_DATEI=str(datei))
            r = subprocess.run([K.systembefehl(r"WindowsPowerShell\v1.0\powershell.exe"), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                                "-Command", _PS_SIGNATUR], capture_output=True, timeout=120, env=env,
                               stdin=subprocess.DEVNULL, check=False, **K._subprocess_kwargs())
            roh = (r.stdout or b"").decode("utf-8", "replace")
        d = json.loads(roh)
        status, subj = str(d.get("Status") or ""), str(d.get("Subject") or "")
    except (OSError, subprocess.SubprocessError, ValueError):
        return False, "", SP.t('gs.pruefung_nicht_moeglich')
    return (status == "Valid" and herausgeber_ok(subj)), subj, status


def installer_starten(datei):
    """Öffnet den Installer wie ein Doppelklick (Windows fragt bei Bedarf nach Administratorrechten)."""
    if os.name != "nt":
        raise GsInstallFehler(SP.t('pg.013'))
    try:
        os.startfile(str(datei))                      # noqa: S606 – ShellExecute „open“, zeigt die Rechtefrage
    except OSError as e:
        raise GsInstallFehler(SP.t('pg.014', name=e.__class__.__name__))


def _tasklist(name):
    return subprocess.run([K.systembefehl("tasklist.exe"), "/FI", f"IMAGENAME eq {name}", "/NH", "/FO", "CSV"], capture_output=True, text=True,
                          timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=False).stdout


def installer_laeuft(name, ausfuehren=None):
    """Läuft ein Prozess mit diesem Dateinamen (der zuvor gestartete Installer)? Im Zweifel False (nie unnötig blockieren)."""
    name = str(name or "")
    if not re.fullmatch(r"[A-Za-z0-9._-]+\.exe", name) or (ausfuehren is None and os.name != "nt"):
        return False
    try:
        ausgabe = (ausfuehren or _tasklist)(name)
    except (OSError, subprocess.SubprocessError):
        return False
    return name.lower() in str(ausgabe).lower()


def ablauf(ordner, progress=None, cancel=None, oeffnen=None, signatur=None, starten=None):
    """Der ganze Weg (nach Zustimmung). Rückgabe {"version","datei","sha256","herausgeber"}; Fehler als GsInstallFehler.
    oeffnen/signatur/starten: nur für Tests ersetzbar."""
    if progress:
        progress(SP.t('gs.p.erfragt'))
    info = release_abfragen(oeffnen)
    pfad, sha = herunterladen(info, ordner, progress, cancel, oeffnen)
    if progress:
        progress(SP.t('gs.p.signatur'))
    ok, herausgeber, status = (signatur or signatur_pruefen)(pfad)
    if not ok:
        try:
            Path(pfad).unlink()
        except OSError:
            pass
        raise GsInstallFehler(SP.t('pg.015', w=status or 'unbekannt'))
    if progress:
        progress(SP.t('gs.p.start'))
    (starten or installer_starten)(pfad)
    return {"version": info["version"], "datei": Path(pfad).name, "sha256": sha, "herausgeber": herausgeber}
