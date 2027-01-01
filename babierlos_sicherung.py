# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""
babierlos_sicherung – Sicherung des Archivs (neu in Version 0.2.27, Ordnerauswahl und Meldungen 0.2.28)

Kopiert das Archiv (Dokumente, Originale, Konfiguration) in einen frei wählbaren Zielordner:
lokaler Ordner, Netzwerkordner (UNC-Pfad oder Netzlaufwerk) oder USB-Stick.

Aufbau im Ziel (der gewählte Ordner bekommt immer den Unterordner „Babierlos-Sicherung“):

    <Ziel>/Babierlos-Sicherung/
        sicherung.json      Verzeichnis: Archiv-Kennung, je Datei Größe, Zeitstempel und SHA-256
        dokumente/ …        Spiegel des Archivs (gleiche Ordnerstruktur, normale Dateien)
        originale/ …
        konfig/ …
        _alt/<Zeitstempel>/ Dateien, die im Archiv gelöscht oder geändert wurden (Aufbewahrung einstellbar)

Grundsätze:
* Das Archiv wird nur gelesen, nie verändert (einzige Ausnahme: die Kennung konfig/archiv_id.json).
* Nur neue oder geänderte Dateien werden kopiert (Vergleich mit dem Verzeichnis, nicht mit Zeitstempeln des Ziels –
  USB-Sticks mit FAT/exFAT speichern Zeiten ungenau).
* Jede Datei wird über eine temporäre Datei geschrieben, die Größe geprüft und die Prüfsumme gespeichert.
* Nichts wird im Ziel endgültig überschrieben oder gelöscht: Alte Versionen wandern nach _alt (danach nach
  Ablauf der Aufbewahrungszeit gelöscht).
* Sicherheitsbremse: Hat das Archiv plötzlich weniger als die Hälfte der gesicherten Dateien, wird nichts getan.
* Wiederherstellung schreibt immer in einen NEUEN, leeren Ordner – nie über das laufende Archiv.

Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
Copyright 2026 – Nutzung auf eigene Gefahr, keine Haftung
"""

import babierlos_sprache as SP
import datetime
import errno
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import sys
import threading
import time
from pathlib import Path

import babierlos_kern as K

ORDNER_NAME = "Babierlos-Sicherung"
MANIFEST = "sicherung.json"
SPERRE = "sicherung.lock"
ALT = "_alt"
MANIFEST_FORMAT = 1
BLOCK = 1024 * 1024
PROBE_S = 12.0                  # so lange wartet das Programm auf ein (Netzwerk-)Ziel, bevor es als nicht erreichbar gilt
SPERRE_ALTER_S = 1800           # eine Sperrdatei ohne Lebenszeichen gilt danach als verwaist
BREMSE_MIN_DATEIEN = 20         # Sicherheitsbremse erst ab so vielen gesicherten Dateien
BREMSE_ANTEIL = 0.5             # Archiv hat weniger als dieser Anteil der gesicherten Dateien -> angehalten
SERIE_ABBRUCH = 5               # so viele Fehler in Folge (und Ziel nicht mehr erreichbar) -> abbrechen
SICHERUNG_ENDE_MAX_S = 900      # Sicherung beim Beenden: höchstens so lange warten
RUHE_S = 15                     # „bei jeder Änderung“: erst sichern, wenn so lange nichts mehr geändert wurde
IMMER_PRUEFUNG_S = 60           # „bei jeder Änderung“: so oft nach Änderungen schauen
NACH_FEHLER_S = 900             # nach einer fehlgeschlagenen automatischen Sicherung frühestens so spät erneut
STUENDLICH_S = 3600
FEHLER_MELDEN_ERNEUT_S = 24 * 3600   # 0.7.0: Meldung am Symbol erneut erst nach so langer Zeit (oder nach einem Erfolg)
AUTO_GRUENDE = ("start", "stuendlich", "immer")   # automatische Sicherungen während des Betriebs
START_VERZOEGERUNG_S = 20       # Sicherung „beim Start“ erst, wenn das Archiv offen ist und Ruhe herrscht
MAX_FEHLERLISTE = 25

pid_laeuft = None               # wird von babierlos gesetzt: Funktion(pid) -> bool (Prozess läuft noch?)


class SicherungsFehler(Exception):
    """art: ziel | archiv | bremse | platz | fremd | sperre | abbruch | sicherung | format (0.14.5: neueres Verzeichnisformat)"""

    def __init__(self, text, art="sicherung"):
        super().__init__(text)
        self.art = art


# ────────────────────────────────────────────────────────────────────────────
#  Hilfsfunktionen
# ────────────────────────────────────────────────────────────────────────────

def quelle_pruefen(root):
    """0.14.9: Gibt es den Dokumentenordner (mit konfig/einstellungen.json)? Sonst SicherungsFehler Art „archiv“.
    Legt nie etwas an."""
    if not (Path(root) / "konfig" / "einstellungen.json").is_file():
        raise SicherungsFehler(SP.t('pi.000'),
                               "archiv")


def archiv_id(root):
    """Kennung dieses Archivs (konfig/archiv_id.json, wird beim ersten Mal angelegt). Sie ordnet eine
    Sicherung dem Archiv zu – auch nach Neuinstallation oder Laufwerksbuchstaben-Wechsel.
    0.14.9: Fehlt der Dokumentenordner (keine konfig/einstellungen.json), wird nichts angelegt, auch keine Kennung
    (bis 0.14.8 entstand so am alten Pfad ein neuer Ordner mit neuer Kennung)."""
    quelle_pruefen(root)
    p = Path(root) / "konfig" / "archiv_id.json"
    try:
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict) and re.fullmatch(r"[0-9a-f]{32}", str(d.get("id", ""))):
            return d["id"]
    except (OSError, ValueError):
        pass
    neu = secrets.token_hex(16)
    K.write_json_atomic(p, {"format": 1, "id": neu,
                            "hinweis": "Kennung dieses Archivs. Bitte nicht ändern – die Sicherung ordnet sich damit zu."})
    return neu


def effektiver_ordner(ordner):
    """Der Ordner, in den wirklich gesichert wird: <gewählter Ordner>/Babierlos-Sicherung."""
    p = Path(str(ordner).strip().strip('"'))
    return p if p.name.casefold() == ORDNER_NAME.casefold() else p / ORDNER_NAME


def ineinander(a, b):
    """True, wenn a == b oder einer im anderen liegt."""
    try:
        ra, rb = Path(a).resolve(), Path(b).resolve()
    except OSError:
        ra, rb = Path(os.path.abspath(a)), Path(os.path.abspath(b))
    return ra == rb or ra in rb.parents or rb in ra.parents


def _ausgeschlossen(name):
    return bool(re.search(r"\.(tmp|part)[0-9a-f]*$", name.lower()))


def _jetzt_iso():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def _stempel(t=None):
    return datetime.datetime.fromtimestamp(t if t is not None else time.time()).strftime("%Y-%m-%d_%H%M%S")


def _mit_limit(fn, sekunden=PROBE_S, was=None):
    """Führt fn in einem Hilfs-Thread aus. Ein nicht erreichbarer Netzwerkpfad kann unter Windows sehr lange
    hängen – hier wird nach `sekunden` aufgegeben (der Hilfs-Thread läuft dann einfach im Hintergrund aus)."""
    was = was or SP.t('sk.was.ziel')
    res = {}

    def arbeit():
        try:
            res["wert"] = fn()
        except BaseException as e:           # noqa: BLE001
            res["fehler"] = e
    t = threading.Thread(target=arbeit, daemon=True, name="sicherung-probe")
    t.start()
    t.join(sekunden)
    if t.is_alive():
        raise SicherungsFehler(SP.t('sk.limit', was=was, s=f"{sekunden:.0f}"), "ziel")
    if "fehler" in res:
        raise res["fehler"]
    return res.get("wert")


def scan_quelle(root):
    """{relativer Pfad mit /: (Größe, mtime_ns)} aller zu sichernden Dateien des Archivs."""
    out = {}
    stack = [(Path(root), "")]
    while stack:
        d, pre = stack.pop()
        with os.scandir(d) as it:
            for e in it:
                try:
                    if e.is_symlink():
                        continue
                    if e.is_dir(follow_symlinks=False):
                        stack.append((Path(e.path), pre + e.name + "/"))
                    elif e.is_file(follow_symlinks=False) and not _ausgeschlossen(e.name):
                        st = e.stat()
                        out[pre + e.name] = (st.st_size, st.st_mtime_ns)
                except FileNotFoundError:
                    continue
    return out


def signatur(daten):
    """Kurzer Fingerabdruck der Archivdateien (Anzahl, Gesamtgröße, jüngste Änderung) für „bei jeder Änderung“."""
    n = len(daten)
    gross = sum(v[0] for v in daten.values())
    neu = max((v[1] for v in daten.values()), default=0)
    return [n, gross, neu]


def scan_ziel(eff, reste=None):
    """{relativer Pfad: Größe} der gesicherten Dateien im Ziel (ohne _alt, Verzeichnis, Sperre, Temporäres).
    Temporäre Reste abgebrochener Läufe (.part…) werden in `reste` (Liste von Pfaden) gesammelt."""
    out = {}
    eff = Path(eff)
    if not eff.is_dir():
        return out
    stack = [(eff, "")]
    while stack:
        d, pre = stack.pop()
        with os.scandir(d) as it:
            for e in it:
                try:
                    if e.is_dir(follow_symlinks=False):
                        if pre == "" and e.name == ALT:
                            continue
                        stack.append((Path(e.path), pre + e.name + "/"))
                    elif e.is_file(follow_symlinks=False):
                        if pre == "" and e.name in (MANIFEST, SPERRE):
                            continue
                        if _ausgeschlossen(e.name):
                            if reste is not None and re.search(r"\.part[0-9a-f]*$", e.name.lower()):
                                reste.append(Path(e.path))
                            continue
                        if e.name.startswith(MANIFEST + "."):
                            continue
                        out[pre + e.name] = e.stat().st_size
                except FileNotFoundError:
                    continue
    return out


def _reihenfolge(rel):
    """Erst Originale und PDFs, zuletzt die JSON-Dateien (die „Wahrheit“): Wird die Sicherung mitten in einem
    Import unterbrochen, verweist keine JSON-Datei auf eine fehlende PDF."""
    if rel.startswith("originale/"):
        g = 0
    elif rel.startswith("dokumente/"):
        g = 2 if rel.endswith(".json") else 1
    else:
        g = 3
    return (g, rel)


def rel_zulaessig(rel):
    """0.9.16: Ist `rel` ein harmloser relativer Name mit „/“ als Trenner? Abgelehnt werden leere Teile („//“, leerer Name),
    „.“ und „..“, Laufwerksangaben („C:“), absolute Pfade, Rückwärtsschrägstrich und Steuerzeichen. Die Namen kommen
    aus sicherung.json und damit von einem Datenträger, dem nicht blind zu trauen ist."""
    if not isinstance(rel, str) or not rel:
        return False
    if any(ord(c) < 32 for c in rel) or "\\" in rel or ":" in rel:
        return False
    return all(t not in ("", ".", "..") for t in rel.split("/"))


def _pfad(eff, rel):
    if not rel_zulaessig(rel):
        raise SicherungsFehler(SP.t('pi.002'), "fremd")
    return Path(eff).joinpath(*rel.split("/"))


def formatiere_groesse(n):
    n = float(n)
    for einheit in ("Bytes", "KB", "MB", "GB", "TB"):
        if n < 1024 or einheit == "TB":
            return (f"{int(n)} {einheit}" if einheit == "Bytes" else f"{n:.1f} {einheit}".replace(".", ","))
        n /= 1024


# ────────────────────────────────────────────────────────────────────────────
#  Laufwerke (Windows)
# ────────────────────────────────────────────────────────────────────────────

LAUFWERK_TYPEN = {2: ("usb", "sk.lw.usb"), 3: ("fest", "sk.lw.fest"),      # Textschlüssel, erst beim Anzeigen aufgelöst (1.5.0)
                  4: ("netz", "sk.lw.netz"), 5: ("optisch", "sk.lw.optisch"), 6: ("ram", "sk.lw.ram")}


def laufwerke_liste():
    """Vorhandene Laufwerke (nur Windows), um USB-Sticks und Netzlaufwerke auszuwählen.
    Netzlaufwerke werden nicht abgefragt (ein getrenntes könnte lange hängen).
    1.4.0: unter Linux Persönlicher Ordner, „/“ und eingehängte Datenträger (siehe `laufwerke_linux`)."""
    if os.name != "nt":
        return laufwerke_linux() if sys.platform.startswith("linux") else []
    out = []
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        alt = k32.SetErrorMode(1)                           # keine „Laufwerk nicht bereit“-Fenster
        try:
            maske = k32.GetLogicalDrives()
            for i in range(26):
                if not maske & (1 << i):
                    continue
                wurzel = f"{chr(65 + i)}:\\"
                typ = int(k32.GetDriveTypeW(wurzel))
                art, text = LAUFWERK_TYPEN.get(typ, ("sonst", "sk.lw.sonst"))
                text = SP.t(text)
                if art in ("optisch",):
                    continue
                d = {"pfad": wurzel, "art": art, "typ": text, "name": "", "frei": None, "gesamt": None}
                if art in ("usb", "fest"):
                    try:
                        puffer = ctypes.create_unicode_buffer(261)
                        if k32.GetVolumeInformationW(wurzel, puffer, 261, None, None, None, None, 0):
                            d["name"] = puffer.value
                        u = shutil.disk_usage(wurzel)
                        d["frei"], d["gesamt"] = u.free, u.total
                    except OSError:
                        d["name"] = d["name"] or ""
                out.append(d)
        finally:
            k32.SetErrorMode(alt)
    except Exception:                                       # noqa: BLE001
        K.log("Laufwerksliste nicht lesbar", exc=True)
    return out


# ────────────────────────────────────────────────────────────────────────────
#  Ordner auswählen und anlegen (0.2.28) – für das Fenster „Sicherung → Ordner wählen …“
# ────────────────────────────────────────────────────────────────────────────

LINUX_NETZ_DATEISYSTEME = {"cifs", "smb3", "smbfs", "nfs", "nfs4", "fuse.sshfs", "davfs", "fuse.davfs", "9p"}
LINUX_MOUNT_WURZELN = ("/media/", "/run/media/", "/mnt/")


def _mounts_lesen():
    """Text von /proc/self/mounts ('' wenn nicht lesbar)."""
    try:
        with open("/proc/self/mounts", encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def laufwerke_linux(mounts=None, home=None):
    """1.4.0: Auswahl für die Ordnerwahl unter Linux – Persönlicher Ordner, „/“ und Datenträger unter /media, /run/media und /mnt.
    USB-Sticks (unter /media bzw. /run/media) heißen „usb“, Netzdateisysteme (cifs, nfs, sshfs …) „netz“, Rest „fest“. Netzlaufwerke
    werden nicht nach freiem Platz gefragt (wie unter Windows: ein getrenntes könnte lange hängen)."""
    text = _mounts_lesen() if mounts is None else mounts
    home = str(home if home is not None else Path.home())

    def eintrag(pfad, art, typ, name):
        d = {"pfad": pfad, "art": art, "typ": typ, "name": name, "frei": None, "gesamt": None}
        if art != "netz":
            try:
                u = shutil.disk_usage(pfad)
                d["frei"], d["gesamt"] = u.free, u.total
            except OSError:
                pass
        return d
    out = [eintrag(home, "fest", SP.t('sk.lw.persoenlich'), SP.t('sk.lw.persoenlich')), eintrag("/", "fest", SP.t('sk.lw.haupt'), SP.t('sk.lw.haupt'))]
    gesehen = {home, "/"}
    for zeile in text.splitlines():
        teile = zeile.split()
        if len(teile) < 3:
            continue
        ziel = teile[1].replace("\\040", " ")              # Leerzeichen steht in /proc/mounts als \040
        if ziel in gesehen or not ziel.startswith(LINUX_MOUNT_WURZELN):
            continue
        if len(teile) > 3 and "ro" in teile[3].split(","):      # schreibgeschützt (Systemeinhängungen, Images): taugt nicht als Sicherungsziel
            continue
        gesehen.add(ziel)
        netz = teile[2] in LINUX_NETZ_DATEISYSTEME
        usb = ziel.startswith(("/media/", "/run/media/"))
        art = "netz" if netz else "usb" if usb else "fest"
        out.append(eintrag(ziel, art, SP.t(LAUFWERK_TYPEN[4][1] if netz else LAUFWERK_TYPEN[2 if usb else 3][1]), os.path.basename(ziel)))
    return out


def laufwerksliste_vorhanden():
    """1.4.0: Gibt es eine Laufwerks-/Datenträgerliste (Windows, Linux)? Steuert den Knopf „Laufwerke“ (Schlüssel „windows“ der API, aus 0.2.28)."""
    return os.name == "nt" or sys.platform.startswith("linux")


MAX_ORDNER_LISTE = 2000
_VERBOTEN_ZEICHEN = set('<>:"/\\|?*')
_RESERVIERT = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def _versteckt(e):
    """Systemordner wie „$RECYCLE.BIN“ oder „System Volume Information“ nicht anbieten."""
    if e.name.startswith(("$", ".")) or e.name.casefold() == "system volume information":
        return True
    attr = getattr(e.stat(follow_symlinks=False), "st_file_attributes", 0)
    return bool(attr & 0x6)                                  # FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM


def _ist_wurzel(p):
    """Laufwerkswurzel (E:\\), Freigabe-Wurzel (\\\\NAS\\Backup) oder „/“: darüber gibt es nur die Laufwerksliste."""
    return p == p.parent


def ordner_liste(pfad="", zeitlimit=PROBE_S):
    """Unterordner von `pfad` für die Ordnerauswahl. Leerer Pfad = Laufwerksliste (Windows) bzw. „/“.
    Existiert der Pfad nicht (mehr), wird der nächste vorhandene übergeordnete Ordner gezeigt.
    Rückgabe: pfad, eltern ("" = Laufwerksliste, None = nichts darüber), ordner [Namen], laufwerke, frei, hinweis."""
    pfad = str(pfad or "").strip().strip('"')
    if not pfad:
        liste = laufwerke_liste()
        if liste:                                            # Windows: Laufwerke; Linux (1.4.0): Persönlicher Ordner, „/“, Datenträger
            return {"pfad": "", "eltern": None, "ordner": [], "laufwerke": liste, "frei": None,
                    "hinweis": "", "gekuerzt": False}
        pfad = "/"
    if os.name == "nt" and re.fullmatch(r"[A-Za-z]:", pfad):
        pfad += "\\"                                         # „E:“ wäre das aktuelle Verzeichnis auf E:
    p = Path(pfad)
    if not p.is_absolute():
        raise SicherungsFehler(SP.t('pi.003'), "ziel")

    def arbeit():
        q, hinweis = p, ""
        while not q.is_dir():
            if _ist_wurzel(q):
                raise SicherungsFehler(SP.t('sk.nicht_erreichbar', pfad=pfad), "ziel")
            q = q.parent
            hinweis = SP.t('sk.pfad_fehlt', pfad=pfad)
        namen, gekuerzt = [], False
        with os.scandir(q) as it:
            for e in it:
                try:
                    if e.is_dir(follow_symlinks=False) and not _versteckt(e):
                        namen.append(e.name)
                except OSError:
                    continue
                if len(namen) >= MAX_ORDNER_LISTE:
                    gekuerzt = True
                    break
        namen.sort(key=str.casefold)
        try:
            frei = shutil.disk_usage(q).free
        except OSError:
            frei = None
        return {"pfad": str(q), "eltern": ("" if os.name == "nt" else None) if _ist_wurzel(q) else str(q.parent),
                "ordner": namen, "laufwerke": [], "frei": frei, "hinweis": hinweis, "gekuerzt": gekuerzt}
    try:
        return _mit_limit(arbeit, zeitlimit, SP.t('sk.was.ordner'))
    except PermissionError:
        raise SicherungsFehler(SP.t('sk.kein_zugriff', pfad=pfad), "ziel")


def ordnername_pruefen(name):
    """Gibt den bereinigten Namen zurück oder löst SicherungsFehler aus (Windows-Regeln für Dateinamen)."""
    n = str(name or "").strip()
    if not n:
        raise SicherungsFehler(SP.t('pi.004'), "ziel")
    if len(n) > 120:
        raise SicherungsFehler(SP.t('pi.005'), "ziel")
    if n in (".", "..") or n.endswith("."):
        raise SicherungsFehler(SP.t('pi.006'), "ziel")
    schlecht = sorted({c for c in n if c in _VERBOTEN_ZEICHEN or ord(c) < 32})
    if schlecht:
        raise SicherungsFehler(SP.t('pi.007', w=' '.join(schlecht)), "ziel")
    if n.split(".")[0].strip().upper() in _RESERVIERT:
        raise SicherungsFehler(SP.t('pi.008', n=n), "ziel")
    return n


def ordner_anlegen(pfad, name, zeitlimit=PROBE_S):
    """Legt in `pfad` (muss vorhanden sein) den Unterordner `name` an. Gibt {"pfad", "neu"} zurück.
    Ein schon vorhandener Ordner gleichen Namens wird einfach übernommen (neu=False), nie überschrieben."""
    n = ordnername_pruefen(name)
    basis = Path(str(pfad or "").strip().strip('"'))
    if not str(pfad or "").strip() or not basis.is_absolute():
        raise SicherungsFehler(SP.t('pi.009'), "ziel")

    def arbeit():
        if not basis.is_dir():
            raise SicherungsFehler(SP.t('pi.010', basis=str(basis)), "ziel")
        ziel = basis / n
        if ziel.is_dir():
            return {"pfad": str(ziel), "neu": False}
        if ziel.exists():
            raise SicherungsFehler(SP.t('pi.011', n=n), "ziel")
        os.mkdir(ziel)
        return {"pfad": str(ziel), "neu": True}
    try:
        return _mit_limit(arbeit, zeitlimit, SP.t('sk.was.ordner'))
    except PermissionError:
        raise SicherungsFehler(SP.t('pi.012', basis=str(basis)), "ziel")
    except OSError as e:
        raise SicherungsFehler(SP.t('pi.013', w=e.strerror or e), "ziel")


def _kandidaten_laufwerke(ordner, laufwerke=None):
    """Derselbe Pfad auf anderen Laufwerksbuchstaben (ein USB-Stick bekommt nicht immer denselben Buchstaben)."""
    m = re.match(r"^([A-Za-z]):[\\/](.*)$", str(ordner).strip())
    if not m:
        return []
    eigener, rest = m.group(1).upper(), m.group(2)
    if laufwerke is None:
        laufwerke = [d for d in laufwerke_liste() if d["art"] in ("usb", "fest")]
    out = []
    for d in laufwerke:
        buchstabe = str(d["pfad"])[:1].upper()
        if buchstabe and buchstabe != eigener:
            out.append(f"{buchstabe}:\\{rest}")
    return out


# ────────────────────────────────────────────────────────────────────────────
#  Ziel auflösen und prüfen
# ────────────────────────────────────────────────────────────────────────────

def _manifest_id(eff):
    """Archiv-Kennung aus sicherung.json des Ziels, '' = keine Sicherung vorhanden, None = nicht lesbar."""
    p = Path(eff) / MANIFEST
    if not p.is_file():
        return ""
    try:
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
        return str(d.get("archiv_id") or "") if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def _ziel_zustand(ordner, eff):
    """'vorhanden' (Sicherung gefunden) | 'neu' (Ziel erreichbar, noch keine Sicherung) | 'weg' (nicht erreichbar)."""
    if (eff / MANIFEST).is_file():
        return "vorhanden"
    if eff.is_dir() or Path(ordner).is_dir():
        return "neu"
    for vor in Path(ordner).parents:                        # Ordner fehlt: anlegbar, wenn ein Vorfahre (z. B. E:\ ) existiert
        if vor.exists():
            return "neu"
    return "weg"


def _vorfahr(p):
    p = Path(p)
    while not p.exists() and p != p.parent:
        p = p.parent
    return p


def ziel_aufloesen(ordner, aid, bekannt=False, neu_anlegen=False, kandidaten=None, zeitlimit=PROBE_S,
                   fremd_erlaubt=False):
    """Bestimmt den Sicherungsordner. Rückgabe: dict(eff=Path, gewechselt=bool, neu=bool[, fremd=True]).

    bekannt     – früher wurde an dieses Ziel bereits gesichert (verhindert, dass bei einem falschen Laufwerk
                  stillschweigend eine zweite Vollsicherung angelegt wird)
    neu_anlegen – Anlegen erzwingen
    kandidaten  – (Tests) andere Pfade statt anderer Laufwerksbuchstaben
    fremd_erlaubt – 0.14.8: nur zum Zurückspielen. Die Sicherungskopie darf zu einem anderen Dokumentenordner gehören
                  (neuer PC, Dokumentenordner verloren und neu angelegt). Zurückgespielt wird immer in einen neuen,
                  leeren Ordner – nichts wird überschrieben. Bis 0.14.7 lehnte das Programm genau den Notfall ab.
    """
    ordner = str(ordner or "").strip().strip('"')
    if not ordner:
        raise SicherungsFehler(SP.t('pi.014'), "ziel")
    eff = effektiver_ordner(ordner)

    def _probe(e, o):
        zust = _ziel_zustand(o, e)
        kenn = _manifest_id(e) if zust == "vorhanden" else ""
        return zust, kenn
    zust, kenn = _mit_limit(lambda: _probe(eff, ordner), zeitlimit)

    if zust == "vorhanden":
        if kenn is None:
            raise SicherungsFehler(SP.t('pi.015', eff=str(eff)), "fremd")
        if kenn and kenn != aid and fremd_erlaubt:
            return {"eff": eff, "gewechselt": False, "neu": False, "fremd": True}
        if kenn and kenn != aid:
            raise SicherungsFehler(SP.t('pi.016', eff=str(eff)), "fremd")
        return {"eff": eff, "gewechselt": False, "neu": False}
    if zust == "neu" and (not bekannt or neu_anlegen):
        return {"eff": eff, "gewechselt": False, "neu": True}

    # Ziel nicht erreichbar – oder erreichbar, aber ohne die bekannte Sicherung (anderer Datenträger?):
    # dasselbe Archiv auf anderen Laufwerksbuchstaben suchen (USB-Stick mit neuem Buchstaben)
    try:
        andere = list(kandidaten) if kandidaten is not None else _kandidaten_laufwerke(ordner)
    except Exception:                                       # noqa: BLE001
        andere = []
    for c in andere:
        e2 = effektiver_ordner(c)
        try:
            z2, k2 = _mit_limit(lambda e2=e2, c=c: _probe(e2, c), zeitlimit)
        except SicherungsFehler:
            continue
        if z2 == "vorhanden" and k2 == aid:
            K.log(f"Sicherung: Ziel gefunden unter {e2} statt {eff}")
            return {"eff": e2, "gewechselt": True, "neu": False}
    if zust == "neu":
        raise SicherungsFehler(
            SP.t('pi.017', eff=str(eff)), "ziel")
    raise SicherungsFehler(SP.t('pi.018', ordner=ordner), "ziel")


def pfad_vollstaendig(p):
    """0.5.2: Vollständiger Pfad (Laufwerk, Netzwerkfreigabe bzw. unter Linux „/…“) – dieselbe Regel wie beim Speichern
    der Einstellung „Sicherungsziel“."""
    p = str(p or "")
    return bool(p) and (Path(p).is_absolute() or p.startswith("\\\\") or bool(re.match(r"^[A-Za-z]:[\\/]", p)))


def _kurz(text, n=300):
    """Meldungen mit sehr langen Pfaden kürzen (0.5.2)."""
    text = str(text)
    return text if len(text) <= n else text[:n // 2] + " … " + text[-n // 4:]


def ziel_testen(ordner, aid, root=None):
    """Prüft das Ziel für die Oberfläche: erreichbar, beschreibbar, freier Platz, vorhandene Sicherung."""
    ordner = str(ordner or "").strip().strip('"')
    if not ordner:
        return {"ok": False, "meldung": SP.t('sk.kein_ordner')}
    if not pfad_vollstaendig(ordner):
        # 0.5.2: wie beim Speichern der Einstellung – ein relativer Pfad hätte den Schreibtest im aktuellen Ordner des
        # Programms angelegt (bei „Mit Windows starten“ evtl. ein Systemordner)
        return {"ok": False, "meldung": SP.t('sk.pfad_voll')}
    eff = effektiver_ordner(ordner)
    if root is not None and ineinander(eff, root):
        return {"ok": False, "meldung": SP.t('sk.ziel_im_archiv')}
    try:
        info = ziel_aufloesen(ordner, aid, bekannt=False, neu_anlegen=True)
    except SicherungsFehler as e:
        return {"ok": False, "meldung": str(e)}
    eff = info["eff"]
    res = {"ok": True, "ziel": str(eff), "gewechselt": info["gewechselt"], "vorhanden": not info["neu"]}
    angelegt = []

    def schreibtest():
        if not eff.exists():
            v = _vorfahr(eff)
            eff.mkdir(parents=True, exist_ok=True)
            angelegt.append(v)
        t = eff / (".test" + secrets.token_hex(4) + ".part")
        with open(t, "wb") as f:
            f.write(b"test")
        t.unlink()
        try:
            u = shutil.disk_usage(eff)
            return u.free, u.total
        except OSError:
            return None, None
    try:
        frei, gesamt = _mit_limit(schreibtest, PROBE_S)
    except SicherungsFehler as e:
        return {"ok": False, "meldung": str(e)}
    except OSError as e:
        return {"ok": False, "meldung": _kurz(SP.t('sk.schreiben', e=str(e)))}
    res["frei"], res["gesamt"] = frei, gesamt
    if angelegt:                                           # der Test legt nichts Dauerhaftes an
        p = eff
        while p != angelegt[0] and p != p.parent:
            try:
                p.rmdir()
            except OSError:
                break
            p = p.parent
    if not info["neu"]:
        try:
            man = manifest_laden(eff, still=True)
        except SicherungsFehler as e:                      # 0.14.5: neueres Verzeichnisformat – hier nur Hinweis
            man = None
            res["warnung"] = str(e)
        if man:
            res["dateien"] = len(man.get("dateien", {}))
            res["zuletzt"] = man.get("zuletzt", "")
    res["meldung"] = (SP.t('sk.ziel_ok') +
                      (SP.t('sk.frei', x=formatiere_groesse(frei)) if frei is not None else "") +
                      (SP.t('sk.schon_kopie') if res["vorhanden"] else SP.t('sk.punkt')))
    if info["gewechselt"]:
        res["meldung"] += SP.t('sk.lw_gewechselt', eff=str(eff))
    if root is not None:
        try:
            if Path(root).anchor.casefold() == Path(ordner).anchor.casefold():
                res["warnung"] = ((res["warnung"] + " ") if res.get("warnung") else "") + (
                    SP.t('sk.gleiches_laufwerk'))
        except OSError:
            pass
    return res


# ────────────────────────────────────────────────────────────────────────────
#  Verzeichnis (Manifest) und Sperre
# ────────────────────────────────────────────────────────────────────────────

def manifest_laden(eff, still=False):
    p = Path(eff) / MANIFEST
    if not p.is_file():
        return None
    try:
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict) or not isinstance(d.get("dateien"), dict):
            raise ValueError(SP.t('sk.man.aufbau'))
        if not all(rel_zulaessig(r) for r in d["dateien"]):          # 0.9.16: nichts außerhalb von Sicherung und Zielordner
            raise ValueError(SP.t('sk.man.name'))
        fmt = d.get("format", 1)
        if isinstance(fmt, bool) or not isinstance(fmt, int) or fmt < 1:
            raise ValueError(SP.t('sk.man.format'))
    except (OSError, ValueError) as e:
        if still:
            return None
        raise SicherungsFehler(SP.t('pi.022', e=str(e)), "fremd")
    # 0.14.5 (Review C2, F5): Bis 0.14.4 wurde „format“ nie gelesen; eine ältere Version hätte das Verzeichnis einer neueren
    # mit eigener Bedeutung fortgeschrieben. Auch im stillen Modus melden – „keine Sicherung“ wäre hier falsch.
    if fmt > MANIFEST_FORMAT:
        raise SicherungsFehler(SP.t('pi.023', fmt=fmt),
                               "format")
    return d


def manifest_speichern(eff, man):
    man["zuletzt"] = _jetzt_iso()
    K.write_json_atomic(Path(eff) / MANIFEST, man)


class _Sperre:
    """Sperrdatei im Ziel: verhindert, dass zwei Programme (z. B. zwei Rechner) gleichzeitig dorthin sichern."""

    def __init__(self, eff):
        self.pfad = Path(eff) / SPERRE
        self.meine = False

    def _veraltet(self):
        try:
            alter = time.time() - self.pfad.stat().st_mtime
        except FileNotFoundError:
            return True
        except OSError:
            return False
        try:
            with open(self.pfad, "r", encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            return alter > 60                               # halb geschriebene Sperre: kurz warten, dann verwaist
        if alter > SPERRE_ALTER_S:
            return True
        if d.get("host") == socket.gethostname() and callable(pid_laeuft):
            try:
                return not pid_laeuft(d.get("pid"))
            except Exception:                               # noqa: BLE001
                return False
        return False

    def holen(self):
        self.pfad.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(3):
            try:
                fd = os.open(str(self.pfad), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                if self._veraltet():
                    try:
                        self.pfad.unlink()
                    except OSError:
                        pass
                    continue
                raise SicherungsFehler(SP.t('pi.024'), "sperre")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"pid": os.getpid(), "host": socket.gethostname(), "zeit": _jetzt_iso()}, f)
            self.meine = True
            return
        raise SicherungsFehler(SP.t('pi.025', pfad=str(self.pfad)), "sperre")

    def lebenszeichen(self):
        try:
            os.utime(self.pfad, None)
        except OSError:
            pass

    def freigeben(self):
        if self.meine:
            try:
                self.pfad.unlink()
            except OSError:
                pass
            self.meine = False


# ────────────────────────────────────────────────────────────────────────────
#  Kopieren
# ────────────────────────────────────────────────────────────────────────────

def _hash_datei(p, abbruch=None):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(BLOCK)
            if not b:
                break
            h.update(b)
            if abbruch is not None and abbruch.is_set():
                raise SicherungsFehler("Abgebrochen.", "abbruch")
    return h.hexdigest()


def _kopiere(src, dst, abbruch=None):
    """Kopiert src nach dst über eine temporäre Datei; liefert (sha256, Bytes). Ein vorhandenes dst wird NICHT
    angefasst – das Ersetzen übernimmt der Aufrufer (_ersetzen), damit die alte Version nach _alt wandern kann."""
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".part" + secrets.token_hex(3))
    h = hashlib.sha256()
    n = 0
    try:
        f_in = K._retry(lambda: open(src, "rb"))
        with f_in, open(tmp, "wb") as f_out:
            while True:
                b = f_in.read(BLOCK)
                if not b:
                    break
                h.update(b)
                f_out.write(b)
                n += len(b)
                if abbruch is not None and abbruch.is_set():
                    raise SicherungsFehler("Abgebrochen.", "abbruch")
            f_out.flush()
            try:
                os.fsync(f_out.fileno())
            except OSError:
                pass
        if tmp.stat().st_size != n:
            raise OSError(SP.t('pi.026', st_size=str(tmp.stat().st_size), n=str(n)))
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise
    return tmp, h.hexdigest(), n


def _schreibweise_angleichen(dst):
    """Liegt die Datei im Ziel unter anderer Groß-/Kleinschreibung (Windows: dieselbe Datei), den Namen angleichen."""
    dst = Path(dst)
    try:
        for n in os.listdir(dst.parent):
            if n != dst.name and n.casefold() == dst.name.casefold():
                vorhanden = dst.parent / n
                if K.dieselbe_datei(vorhanden, dst):
                    K.umbenennen_sicher(vorhanden, dst)
                return
    except OSError:
        pass


def _ersetzen(tmp, dst, alt_wurzel, rel, quelle_mtime_ns):
    """Alte Version (falls vorhanden) nach _alt verschieben, neue an ihren Platz."""
    dst = Path(dst)
    if dst.exists():
        altpfad = _pfad(alt_wurzel, rel)
        altpfad.parent.mkdir(parents=True, exist_ok=True)
        K._retry(lambda: os.replace(dst, altpfad))
    K._retry(lambda: os.replace(tmp, dst))
    try:
        os.utime(dst, ns=(quelle_mtime_ns, quelle_mtime_ns))
    except OSError:
        pass


def alt_aufraeumen(eff, tage, jetzt=None):
    """Löscht Aufbewahrungsordner in _alt, die älter als `tage` Tage sind (0 = nie). Gibt die Anzahl zurück."""
    if not tage:
        return 0
    jetzt = jetzt if jetzt is not None else time.time()
    basis = Path(eff) / ALT
    if not basis.is_dir():
        return 0
    n = 0
    for d in basis.iterdir():
        try:
            t = datetime.datetime.strptime(d.name, "%Y-%m-%d_%H%M%S").timestamp()
        except ValueError:
            continue
        if jetzt - t > tage * 86400 and d.is_dir():
            shutil.rmtree(d, ignore_errors=True)
            n += 1
    return n


# ────────────────────────────────────────────────────────────────────────────
#  Sichern
# ────────────────────────────────────────────────────────────────────────────

def sichern(archiv_root, ziel_ordner, alt_tage=30, progress=None, abbruch=None, erzwingen=False,
            bekannt=False, neu_anlegen=False, kandidaten=None):
    """Sichert das Archiv. Gibt ein Ergebnis-Wörterbuch zurück; wirft SicherungsFehler.
    progress(done, total, text) wird laufend aufgerufen."""
    t0 = time.time()
    root = Path(archiv_root)
    prog = progress or (lambda *a: None)
    abbruch = abbruch or threading.Event()
    quelle_pruefen(root)
    if ziel_ordner and ineinander(effektiver_ordner(ziel_ordner), root):
        raise SicherungsFehler(SP.t('pi.027'), "ziel")
    aid = archiv_id(root)
    prog(0, 0, SP.t('sk.prog.ziel'))
    info = ziel_aufloesen(ziel_ordner, aid, bekannt=bekannt, neu_anlegen=neu_anlegen, kandidaten=kandidaten)
    eff = info["eff"]
    sperre = _Sperre(eff)
    sperre.holen()
    try:
        return _sichern_intern(root, eff, aid, info, alt_tage, prog, abbruch, erzwingen, sperre, t0)
    finally:
        sperre.freigeben()


def _sichern_intern(root, eff, aid, info, alt_tage, prog, abbruch, erzwingen, sperre, t0):
    prog(0, 0, SP.t('sk.prog.lesen'))
    quelle = scan_quelle(root)
    sig = signatur(quelle)
    man = manifest_laden(eff)
    erstellt = False
    if man is None:
        man = {"format": MANIFEST_FORMAT, "programm": K.APP_NAME, "version": K.VERSION, "archiv_id": aid,
               "erstellt": _jetzt_iso(), "zuletzt": "", "dateien": {}}
        erstellt = True
    dat = man["dateien"]
    man["version"] = K.VERSION

    if not erzwingen and len(dat) >= BREMSE_MIN_DATEIEN and len(quelle) < len(dat) * BREMSE_ANTEIL:
        raise SicherungsFehler(
            SP.t('pi.028', w=len(quelle), w2=len(dat)), "bremse")

    prog(0, 0, "Mit der Sicherung vergleichen …")
    reste = []
    ziel_dateien = scan_ziel(eff, reste)
    for p in reste:                                    # Reste abgebrochener Läufe
        try:
            p.unlink()
        except OSError:
            pass
    neu, geaendert, gleich, zeit_nur = [], [], 0, []
    for rel, (gr, mt) in quelle.items():
        e = dat.get(rel)
        if e is None:
            neu.append(rel)
        elif e.get("g") == gr and ziel_dateien.get(rel) == gr and e.get("m") != mt:
            zeit_nur.append(rel)                        # gleiche Größe, nur anderer Zeitstempel -> Inhalt vergleichen
        elif e.get("g") != gr or e.get("m") != mt or ziel_dateien.get(rel) != e.get("g"):
            geaendert.append(rel)                       # geändert ODER im Ziel fehlend/abweichend
        else:
            gleich += 1
    for i, rel in enumerate(zeit_nur):                  # Sync-Programme, Wiederherstellung u. Ä. ändern oft nur die Zeit
        if abbruch.is_set():
            break
        prog(i, len(zeit_nur), "Inhalt vergleichen: " + rel)
        gr, mt = quelle[rel]
        try:
            if _hash_datei(_pfad(root, rel), abbruch) == dat[rel].get("h"):
                dat[rel]["m"] = mt
                gleich += 1
                continue
        except SicherungsFehler:
            break
        except OSError:
            pass
        geaendert.append(rel)
    entfernt = [rel for rel in dat if rel not in quelle]
    # Verwaiste Zieldateien (nach hartem Abbruch kopiert, aber nie verzeichnet; im Archiv inzwischen gelöscht):
    # ebenfalls nach _alt – so bleibt der Spiegel exakt, und nichts geht verloren
    entfernt += [rel for rel in ziel_dateien if rel not in quelle and rel not in dat]
    todo = sorted(neu + geaendert, key=_reihenfolge)
    bytes_todo = sum(quelle[r][0] for r in todo)

    if todo:                                           # Platz im Ziel
        try:
            frei = _mit_limit(lambda: shutil.disk_usage(_vorfahr(eff)).free, PROBE_S)
        except (OSError, SicherungsFehler):
            frei = None
        if frei is not None and bytes_todo * 1.02 + 5 * BLOCK > frei:
            raise SicherungsFehler(SP.t('pi.029', w=formatiere_groesse(bytes_todo), w2=formatiere_groesse(frei)), "platz")

    eff.mkdir(parents=True, exist_ok=True)
    alt_wurzel = eff / ALT / _stempel(t0)
    fehler, serie, kopiert, kopiert_bytes, waehrend, uebersprungen = [], 0, 0, 0, 0, 0
    abgebrochen = False
    letzter_save = time.time()
    gesamt = len(todo)
    neu_set = set(neu)
    try:
        for i, rel in enumerate(todo):
            if abbruch.is_set():
                abgebrochen = True
                break
            if i and (time.time() - letzter_save > 30 or i % 200 == 0):
                manifest_speichern(eff, man)
                sperre.lebenszeichen()
                letzter_save = time.time()
            prog(i, gesamt, rel)
            src = _pfad(root, rel)
            dst = _pfad(eff, rel)
            try:
                try:
                    st0 = src.stat()
                except FileNotFoundError:
                    uebersprungen += 1                 # zwischenzeitlich gelöscht
                    continue
                # Unbekannte Datei liegt schon im Ziel (z. B. Verzeichnis war verloren): gleiche Datei nicht neu kopieren
                if rel in neu_set and dst.exists() and dst.stat().st_size == st0.st_size:
                    try:
                        hs = _hash_datei(src, abbruch)
                        if hs == _hash_datei(dst, abbruch):
                            _schreibweise_angleichen(dst)      # 0.2.42: z. B. „Amazon“ → „AMAZON“ auch im Ziel
                            dat[rel] = {"g": st0.st_size, "m": st0.st_mtime_ns, "h": hs}
                            uebersprungen += 1
                            continue
                    except OSError:
                        pass
                tmp, h, n = _kopiere(src, dst, abbruch)
                try:
                    st1 = src.stat()
                except FileNotFoundError:
                    tmp.unlink()
                    uebersprungen += 1
                    continue
                _ersetzen(tmp, dst, alt_wurzel, rel, st0.st_mtime_ns)
                if (st1.st_size, st1.st_mtime_ns) != (st0.st_size, st0.st_mtime_ns):
                    waehrend += 1                      # beim Kopieren verändert: im Verzeichnis alter Stand -> nächster Lauf kopiert erneut
                dat[rel] = {"g": st0.st_size, "m": st0.st_mtime_ns, "h": h}
                kopiert += 1
                kopiert_bytes += n
                serie = 0
            except SicherungsFehler as e:
                if e.art == "abbruch":
                    abgebrochen = True
                    break
                raise
            except OSError as e:
                if e.errno == errno.ENOSPC:
                    raise SicherungsFehler(SP.t('pi.030'), "platz") from e
                serie += 1
                if len(fehler) < MAX_FEHLERLISTE:
                    fehler.append({"datei": rel, "fehler": f"{e.__class__.__name__}: {e}"})
                else:
                    fehler.append(None)
                K.log(f"Sicherung: {rel}: {e}")
                if serie >= SERIE_ABBRUCH:
                    try:
                        _mit_limit(lambda: eff.is_dir(), 5)
                        erreichbar = eff.is_dir()
                    except SicherungsFehler:
                        erreichbar = False
                    if not erreichbar:
                        raise SicherungsFehler(SP.t('pi.031'), "ziel") from e
                    serie = 0

        if not abgebrochen:
            gleich_ohne_gross = {}                     # 0.2.42: nur die Schreibweise geändert (Windows: dieselbe Datei)
            for q in quelle:
                gleich_ohne_gross.setdefault(q.casefold(), q)
            for rel in entfernt:                       # im Archiv nicht mehr vorhanden: Kopie nach _alt
                p = _pfad(eff, rel)
                try:
                    neu_rel = gleich_ohne_gross.get(rel.casefold())
                    if neu_rel and p.exists() and K.dieselbe_datei(p, _pfad(eff, neu_rel)):
                        dat.pop(rel, None)             # die gerade kopierte neue Fassung NICHT nach _alt schieben
                        continue
                    if p.exists():
                        ap = _pfad(alt_wurzel, rel)
                        ap.parent.mkdir(parents=True, exist_ok=True)
                        K._retry(lambda: os.replace(p, ap))
                    dat.pop(rel, None)
                except OSError as e:
                    if len(fehler) < MAX_FEHLERLISTE:
                        fehler.append({"datei": rel, "fehler": f"{e.__class__.__name__}: {e}"})
    finally:
        manifest_speichern(eff, man)                   # auch bei Abbruch/Fehler: was kopiert ist, ist verzeichnet

    geloescht_alt = 0
    if not abgebrochen:
        prog(gesamt, gesamt, SP.t('sk.prog.aufraeumen'))
        try:
            geloescht_alt = alt_aufraeumen(eff, alt_tage)
        except OSError:
            K.log("Sicherung: _alt nicht aufgeräumt", exc=True)

    echte_fehler = [f for f in fehler if f]
    res = {"ziel": str(eff), "gewechselt": info["gewechselt"], "erste": erstellt, "abgebrochen": abgebrochen,
           "archiv_dateien": len(quelle), "neu": len([r for r in neu if r in dat]), "geaendert": len(geaendert),
           "gleich": gleich, "entfernt": 0 if abgebrochen else len(entfernt), "kopiert": kopiert,
           "kopiert_bytes": kopiert_bytes, "uebersprungen": uebersprungen, "waehrend_aenderung": waehrend,
           "fehler_anzahl": len(fehler), "fehler": echte_fehler, "alt_geloescht": geloescht_alt,
           "signatur": sig, "dauer": round(time.time() - t0, 1)}
    return res


# ────────────────────────────────────────────────────────────────────────────
#  Prüfen und Wiederherstellen
# ────────────────────────────────────────────────────────────────────────────

def pruefen(eff, archiv_root=None, progress=None, abbruch=None):
    """Liest alle gesicherten Dateien erneut und vergleicht Größe und SHA-256 mit dem Verzeichnis."""
    eff = Path(eff)
    prog = progress or (lambda *a: None)
    abbruch = abbruch or threading.Event()
    man = manifest_laden(eff)
    if man is None:
        raise SicherungsFehler(SP.t('pi.032', eff=str(eff)), "ziel")
    dat = man["dateien"]
    gesamt = len(dat)
    ok, fehlend, defekt, n_bytes = 0, [], [], 0
    for i, rel in enumerate(sorted(dat, key=_reihenfolge)):
        if abbruch.is_set():
            raise SicherungsFehler("Abgebrochen.", "abbruch")
        prog(i, gesamt, rel)
        p = _pfad(eff, rel)
        e = dat[rel]
        try:
            if not p.is_file():
                fehlend.append(rel)
            elif p.stat().st_size != e.get("g"):
                defekt.append({"datei": rel, "grund": SP.t('sk.pr.groesse')})
            elif _hash_datei(p, abbruch) != e.get("h"):
                defekt.append({"datei": rel, "grund": SP.t('sk.pr.hash')})
            else:
                ok += 1
                n_bytes += e.get("g", 0)
        except OSError as ex:
            defekt.append({"datei": rel, "grund": SP.t('sk.pr.nicht_lesbar', e=str(ex))})
    nicht_gesichert = None
    if archiv_root is not None and Path(archiv_root).is_dir():
        q = scan_quelle(archiv_root)
        nicht_gesichert = sum(1 for r, (gr, mt) in q.items()
                              if r not in dat or dat[r].get("g") != gr or dat[r].get("m") != mt)
    return {"ziel": str(eff), "geprueft": gesamt, "ok": ok, "fehlend": fehlend[:MAX_FEHLERLISTE],
            "fehlend_anzahl": len(fehlend), "defekt": defekt[:MAX_FEHLERLISTE], "defekt_anzahl": len(defekt),
            "bytes": n_bytes, "nicht_gesichert": nicht_gesichert, "zuletzt": man.get("zuletzt", ""),
            "gut": not fehlend and not defekt}


def wiederherstellung_testen(neuer_ordner, eff, archiv_root=None):
    """0.9.18: Prüft den gewählten Zielordner der Wiederherstellung für die Oberfläche (verändert nichts).
    Dieselben Regeln wie wiederherstellen() – nur vorher und in Klartext. `art`: leer_eingabe, relativ, keine_sicherung,
    in_sicherung, laufendes_archiv, im_archiv, datei, belegt, platz, neu, leer."""
    roh = str(neuer_ordner or "").strip().strip('"')
    if not roh:
        return {"ok": False, "art": "leer_eingabe", "meldung": SP.t('sk.wh.leer')}
    if not pfad_vollstaendig(roh):
        return {"ok": False, "art": "relativ", "meldung": SP.t('sk.wh.relativ')}
    try:
        man = manifest_laden(eff, still=True)
    except SicherungsFehler as e:                          # 0.14.5: neueres Verzeichnisformat
        return {"ok": False, "art": e.art, "meldung": str(e)}
    if man is None:
        return {"ok": False, "art": "keine_sicherung", "meldung": SP.t('sk.wh.keine', eff=str(eff))}
    neu = Path(roh)
    dat = man["dateien"]
    erg = {"dateien": len(dat), "bytes": sum(e.get("g", 0) for e in dat.values() if isinstance(e, dict)),
           "quelle": str(eff), "ziel": str(neu)}
    if ineinander(neu, eff):
        return dict(erg, ok=False, art="in_sicherung",
                    meldung=SP.t('sk.wh.in_sicherung'))
    if archiv_root is not None and ineinander(neu, archiv_root):
        try:
            gleich = Path(neu).resolve() == Path(archiv_root).resolve()
        except OSError:
            gleich = False
        return dict(erg, ok=False, art="laufendes_archiv" if gleich else "im_archiv",
                    meldung=(SP.t('sk.wh.laufend') if gleich else SP.t('sk.wh.im_archiv')))
    try:
        if neu.exists():
            if not neu.is_dir():
                return dict(erg, ok=False, art="datei", meldung=SP.t('sk.wh.datei'))
            if any(neu.iterdir()):
                return dict(erg, ok=False, art="belegt",
                            meldung=SP.t('sk.wh.belegt'))
        basis = neu
        while not basis.exists() and basis != basis.parent:
            basis = basis.parent
        frei = shutil.disk_usage(basis).free
    except OSError as e:
        return dict(erg, ok=False, art="fehler", meldung=SP.t('sk.wh.fehler', e=str(e)))
    erg["frei"] = frei
    if erg["bytes"] * 1.02 + 5 * BLOCK > frei:
        return dict(erg, ok=False, art="platz",
                    meldung=SP.t('sk.wh.platz', a=formatiere_groesse(erg['bytes']), b=formatiere_groesse(frei)))
    if neu.exists():
        return dict(erg, ok=True, art="leer", meldung=SP.t('sk.wh.ok_leer'))
    return dict(erg, ok=True, art="neu", meldung=SP.t('sk.wh.ok_neu'))


def wiederherstellen(eff, neuer_ordner, progress=None, abbruch=None):
    """Stellt die Sicherung in einem NEUEN (nicht vorhandenen oder leeren) Ordner wieder her und prüft dabei
    jede Datei gegen die gespeicherte Prüfsumme."""
    eff = Path(eff)
    neu = Path(str(neuer_ordner).strip().strip('"'))
    prog = progress or (lambda *a: None)
    abbruch = abbruch or threading.Event()
    man = manifest_laden(eff)
    if man is None:
        raise SicherungsFehler(SP.t('pi.033', eff=str(eff)), "ziel")
    if ineinander(neu, eff):
        raise SicherungsFehler(SP.t('pi.034'), "ziel")
    if neu.exists():
        if not neu.is_dir() or any(neu.iterdir()):
            raise SicherungsFehler(SP.t('pi.035', neu=str(neu)), "ziel")
    dat = man["dateien"]
    gesamt = len(dat)
    bytes_gesamt = sum(e.get("g", 0) for e in dat.values())
    try:
        basis = neu if neu.exists() else neu.parent
        while not basis.exists() and basis != basis.parent:
            basis = basis.parent
        frei = shutil.disk_usage(basis).free
        if bytes_gesamt * 1.02 + 5 * BLOCK > frei:
            raise SicherungsFehler(SP.t('pi.036', w=formatiere_groesse(bytes_gesamt), w2=formatiere_groesse(frei)), "platz")
    except OSError:
        pass
    neu.mkdir(parents=True, exist_ok=True)
    ok, fehlend, defekt = 0, [], []
    for i, rel in enumerate(sorted(dat, key=_reihenfolge)):
        if abbruch.is_set():
            raise SicherungsFehler(SP.t('pi.037', neu=str(neu)), "abbruch")
        prog(i, gesamt, rel)
        e = dat[rel]
        src, dst = _pfad(eff, rel), _pfad(neu, rel)
        if not src.is_file():
            fehlend.append(rel)
            continue
        try:
            tmp, h, n = _kopiere(src, dst, abbruch)
            if h != e.get("h") or n != e.get("g"):
                tmp.unlink()
                defekt.append({"datei": rel, "grund": SP.t('sk.rp.beschaedigt')})
                continue
            K._retry(lambda: os.replace(tmp, dst))
            if isinstance(e.get("m"), int):            # ursprünglicher Zeitstempel: sonst hielte die nächste Sicherung alles für geändert
                try:
                    os.utime(dst, ns=(e["m"], e["m"]))
                except OSError:
                    pass
            ok += 1
        except SicherungsFehler:
            raise
        except OSError as ex:
            defekt.append({"datei": rel, "grund": f"{ex.__class__.__name__}: {ex}"})
    vollstaendig = (neu / "konfig" / "einstellungen.json").is_file()
    return {"ordner": str(neu), "dateien": gesamt, "ok": ok, "fehlend": fehlend[:MAX_FEHLERLISTE],
            "fehlend_anzahl": len(fehlend), "defekt": defekt[:MAX_FEHLERLISTE], "defekt_anzahl": len(defekt),
            "gut": not fehlend and not defekt and vollstaendig, "archiv_erkannt": vollstaendig}


# ────────────────────────────────────────────────────────────────────────────
#  Dienst: Zeitplan, Zustand für die Oberfläche
# ────────────────────────────────────────────────────────────────────────────

# 1.5.0: Werte sind Textschlüssel (erst beim Anzeigen in die Sprache aufgelöst)
ART_TEXT = {"sichern": "sk.art.sichern", "pruefen": "sk.art.pruefen", "wiederherstellen": "sk.art.wiederherstellen"}
GRUND_TEXT = {"manuell": "sk.grund.manuell", "start": "sk.grund.start", "stuendlich": "sk.grund.stuendlich",
              "immer": "sk.grund.immer", "ende": "sk.grund.ende"}


def _grund_text(grund, code=None):
    """Anzeigetext zum Grund einer Sicherung (code=None: aktive Sprache; fürs Protokoll code="de")."""
    k = GRUND_TEXT.get(grund)
    if not k:
        return grund
    return SP.t_in(code, k) if code else SP.t(k)


def windows_meldung(titel, text, warte_s=600):
    """Zeigt ein Windows-Meldungsfenster (immer im Vordergrund). Wartet höchstens `warte_s` Sekunden auf „OK“,
    damit ein unbeachtetes Fenster das Beenden nicht ewig aufhält. Außerhalb von Windows: nur Protokoll."""
    if os.name != "nt":
        return False

    def zeigen():
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, text, titel, 0x30 | 0x40000 | 0x10000)   # Warnung, TOPMOST, FOREGROUND
        except Exception:                                   # noqa: BLE001
            K.log("MessageBoxW fehlgeschlagen", exc=True)
    t = threading.Thread(target=zeigen, daemon=True, name="sicherung-meldung")
    t.start()
    t.join(warte_s)
    return True


def _leer_status():
    return {"state": "leer", "art": "", "grund": "", "done": 0, "total": 0, "aktuell": "", "meldung": "",
            "ergebnis": None, "fehler_art": "", "gestartet": None, "beendet": None}


class Dienst(threading.Thread):
    """Führt Sicherungen im Hintergrund aus und löst die automatischen Zeitpunkte aus.

    `app` braucht: settings (Zugriff per ["sicherung_ordner"] usw.), archive (oder None), jobs.active(),
    indexing, quit_flag (threading.Event)."""

    def __init__(self, app, status_datei=None, tick=5.0, start_verzoegerung=START_VERZOEGERUNG_S,
                 immer_pruefung=IMMER_PRUEFUNG_S, ruhe=RUHE_S, nach_fehler=NACH_FEHLER_S, stuendlich=STUENDLICH_S):
        super().__init__(daemon=True, name="sicherung")
        self.app = app
        self.datei = Path(status_datei) if status_datei else K.data_dir() / "sicherung_status.json"
        self.tick_s = tick
        self.start_verzoegerung = start_verzoegerung
        self.immer_pruefung = immer_pruefung
        self.ruhe = ruhe
        self.nach_fehler = nach_fehler
        self.stuendlich_s = stuendlich
        self.lock = threading.Lock()
        self.status = _leer_status()
        self.abbruch = threading.Event()
        self.stop_flag = threading.Event()
        self._arbeiter = None
        self.uhr = time.monotonic                   # austauschbar (Tests); alle Zeitplan-Zeiten kommen von hier
        self._t_start = self.uhr()
        self._start_erledigt = False
        self._naechster_stuendlich = None
        self._naechster_immer = 0.0
        self._sperre_bis = 0.0                      # nach einem Fehler nicht sofort wieder automatisch versuchen
        self.letzte = self._laden()
        self.melden = windows_meldung             # austauschbar (Tests): Meldung nach Sicherung beim Beenden
        # 0.7.0: Rückruf (titel, text) -> bool für die Meldung am Symbol, wenn eine AUTOMATISCHE Sicherung scheitert
        # (True = Meldung kann erscheinen). Ohne Rückruf (kein Symbol) bleibt es bei Statusleiste und Protokoll.
        self.fehler_melden = None

    # Persistenz ----------------------------------------------------------
    def _laden(self):
        try:
            with open(self.datei, "r", encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _speichern(self):
        try:
            K.write_json_atomic(self.datei, self.letzte)
        except OSError:
            K.log("Sicherungsstatus nicht gespeichert", exc=True)

    # Einstellungen ----------------------------------------------------------
    def einst(self):
        s = self.app.settings
        return (s["sicherung_ordner"], K.sicherung_wann_liste(s["sicherung_wann"]), int(s["sicherung_alt_tage"]))

    def _archiv(self):
        a = self.app.archive
        return a

    def aktiv(self):
        a = self._arbeiter
        return a is not None and a.is_alive()

    def bekannt(self, ordner, aid):
        l = self.letzte
        return bool(l.get("erfolg_zeit")) and l.get("ordner") == ordner and l.get("archiv_id") == aid

    # Starten ----------------------------------------------------------------
    def starten(self, art="sichern", grund="manuell", erzwingen=False, neu_anlegen=False, neuer_ordner="",
                kandidaten=None, ziel_vorgabe=""):
        """Startet eine Aktion im Hintergrund. Gibt False zurück, wenn schon eine läuft.

        0.10.32: `ziel_vorgabe` gilt nur für „pruefen“ und „wiederherstellen“: Diese beiden lesen aus dem Ziel, das im
        Fenster steht, ohne es zu speichern. „sichern“ verwendet immer das gespeicherte Ziel."""
        arch = self._archiv()
        if arch is None:
            raise SicherungsFehler(SP.t('pi.038'), "archiv")
        ordner, _w, alt_tage = self.einst()
        if art in ("pruefen", "wiederherstellen") and str(ziel_vorgabe or "").strip():
            ordner = str(ziel_vorgabe).strip().strip('"')
        if not ordner:
            raise SicherungsFehler(SP.t('pi.039'), "ziel")
        with self.lock:
            if self.aktiv():
                return False
            self.abbruch.clear()
            self.status = {**_leer_status(), "state": "laeuft", "art": art, "grund": grund,
                           "aktuell": "Starte …", "gestartet": time.time()}
        root = arch.root
        t = threading.Thread(target=self._lauf, daemon=True, name="sicherung-" + art,
                             args=(art, grund, str(root), ordner, alt_tage, erzwingen, neu_anlegen, neuer_ordner,
                                   kandidaten))
        self._arbeiter = t
        t.start()
        return True

    def abbrechen(self):
        self.abbruch.set()

    def _prog(self, done, total, text):
        with self.lock:
            self.status.update(done=done, total=total, aktuell=text)

    def _lauf(self, art, grund, root, ordner, alt_tage, erzwingen, neu_anlegen, neuer_ordner, kandidaten):
        ergebnis, fehler, f_art = None, "", ""
        try:
            quelle_pruefen(root)                            # 0.14.9: vor archiv_id – fehlt die Quelle, wird nichts angelegt
            aid = archiv_id(root)
            if art == "sichern":
                ergebnis = sichern(root, ordner, alt_tage, progress=self._prog, abbruch=self.abbruch,
                                   erzwingen=erzwingen, bekannt=self.bekannt(ordner, aid), neu_anlegen=neu_anlegen,
                                   kandidaten=kandidaten)
            else:
                info = ziel_aufloesen(ordner, aid, bekannt=False, neu_anlegen=False, kandidaten=kandidaten,
                                      fremd_erlaubt=art == "wiederherstellen")      # 0.14.8: Notfall neuer PC
                if info["neu"]:
                    raise SicherungsFehler(SP.t('pi.040'), "ziel")
                if art == "pruefen":
                    ergebnis = pruefen(info["eff"], root, progress=self._prog, abbruch=self.abbruch)
                elif art == "wiederherstellen":
                    ergebnis = wiederherstellen(info["eff"], neuer_ordner, progress=self._prog, abbruch=self.abbruch)
                else:
                    raise SicherungsFehler("Unbekannte Aktion: " + art)
        except SicherungsFehler as e:
            fehler, f_art = str(e), e.art
            if f_art == "abbruch":
                fehler = "Abgebrochen."
        except OSError as e:
            fehler, f_art = f"{e.__class__.__name__}: {e}", "ziel"
            K.log("Sicherung fehlgeschlagen", exc=True)
        except Exception as e:                              # noqa: BLE001
            fehler, f_art = f"{e.__class__.__name__}: {e}", "sicherung"
            K.log("Sicherung fehlgeschlagen", exc=True)
        self._fertig(art, grund, ordner, root, ergebnis, fehler, f_art)

    def _fertig(self, art, grund, ordner, root, ergebnis, fehler, f_art):
        jetzt = time.time()
        if art == "sichern":
            ok = not fehler and ergebnis is not None and not ergebnis.get("abgebrochen")
            teil = bool(ergebnis) and ergebnis.get("fehler_anzahl", 0) > 0
            text = self._text_sichern(ergebnis, fehler, teil)
            try:
                aid = archiv_id(root)
            except (OSError, SicherungsFehler):
                aid = ""
            l = {**self.letzte, "zeit": _jetzt_iso(), "zeit_ts": jetzt, "ok": bool(ok and not teil), "text": text,
                 "grund": grund, "ordner": ordner, "archiv_id": aid,
                 "fehler_art": f_art if fehler else ("teilweise" if teil else "")}
            if ergebnis is not None:
                l["neu"] = ergebnis["neu"]
                l["geaendert"] = ergebnis["geaendert"]
                l["entfernt"] = ergebnis["entfernt"]
                l["gleich"] = ergebnis["gleich"]
                l["fehler_anzahl"] = ergebnis["fehler_anzahl"]
                l["dauer"] = ergebnis["dauer"]
                l["ziel"] = ergebnis["ziel"]
            if ok and not teil:
                l["erfolg_zeit"] = _jetzt_iso()
                l["erfolg_ts"] = jetzt
                l["signatur"] = ergebnis["signatur"]
                l.pop("fehler_gemeldet_ts", None)          # 0.7.0: nach einem Erfolg wird ein neuer Fehlschlag wieder gemeldet
                self._sperre_bis = 0.0
                self._naechster_stuendlich = self.uhr() + self.stuendlich_s
            else:
                if grund != "manuell" and f_art != "abbruch":
                    self._sperre_bis = self.uhr() + self.nach_fehler
                if grund in AUTO_GRUENDE and f_art != "abbruch":
                    self._fehlschlag_melden(l, grund, ordner, fehler, f_art, teil, ergebnis, jetzt)
            self.letzte = l
            self._speichern()
            K.log(f"Sicherung ({_grund_text(grund, 'de')}): {text}")
        with self.lock:
            if fehler:
                st = "abgebrochen" if f_art == "abbruch" else ("angehalten" if f_art == "bremse" else "fehler")
            else:
                st = "fertig"
            self.status.update(state=st, meldung=fehler, ergebnis=ergebnis, fehler_art=f_art, aktuell="",
                               beendet=time.time())

    @staticmethod
    def fehler_meldung_text(grund, ordner, fehler, f_art, teil, ergebnis):
        """0.7.0: Titel und Text der Meldung am Symbol, wenn eine automatische Sicherung scheitert. Das Wichtigste
        steht vorn (Windows zeigt höchstens 255 Zeichen)."""
        wann = _grund_text(grund)

        def satz(t):
            t = str(t or "").strip()
            return t if t.endswith((".", "!", "?", "…")) else t + "."
        schluss = SP.t('sk.my.schluss')
        if fehler and f_art == "bremse":
            titel = SP.t('sk.my.titel.angehalten', app=K.APP_NAME)
            vorn = SP.t('sk.my.vorn.angehalten', wann=wann)
        elif fehler:
            titel = SP.t('sk.my.titel.fehler', app=K.APP_NAME)
            vorn = SP.t('sk.my.vorn.fehler', wann=wann)
        else:
            n = (ergebnis or {}).get("fehler_anzahl", 0)
            titel = SP.t('sk.my.titel.unvollstaendig', app=K.APP_NAME)
            return titel, SP.t('sk.my.unvollstaendig', wann=wann, n=n) + schluss
        # Windows zeigt höchstens 255 Zeichen: den Grund vorn behalten (enthält Ziel und Hinweis wie „USB-Stick
        # eingesteckt?“), notfalls hinten kürzen – der vollständige Text steht im Sicherungsfenster
        platz = max(40, 250 - len(vorn) - len(schluss))
        grund_text = " ".join(str(fehler).split())
        if len(grund_text) > platz:
            grund_text = grund_text[:platz - 1].rstrip() + "…"
        text = vorn + satz(grund_text) + schluss
        return titel, text

    def _fehlschlag_melden(self, l, grund, ordner, fehler, f_art, teil, ergebnis, jetzt):
        """0.7.0: Meldung am Symbol beim ersten Fehlschlag einer automatischen Sicherung; erneut erst nach einer
        erfolgreichen Sicherung oder nach FEHLER_MELDEN_ERNEUT_S. Der Zeitpunkt steht in `l` (wird gespeichert,
        gilt also auch über einen Neustart hinweg). Nur vermerkt, wenn die Meldung erscheinen konnte."""
        if not self.fehler_melden:
            return
        zuletzt = l.get("fehler_gemeldet_ts")
        if isinstance(zuletzt, (int, float)) and 0 <= jetzt - zuletzt < FEHLER_MELDEN_ERNEUT_S:
            return
        try:
            titel, text = self.fehler_meldung_text(grund, ordner, fehler, f_art, teil, ergebnis)
            if self.fehler_melden(titel, text):
                l["fehler_gemeldet_ts"] = jetzt
                K.log("Meldung am Symbol: " + text)
        except Exception:                                  # noqa: BLE001
            K.log("Meldung über fehlgeschlagene Sicherung nicht angezeigt", exc=True)

    @staticmethod
    def _text_sichern(res, fehler, teil):
        if fehler:
            return fehler
        if res is None:
            return ""
        if res.get("abgebrochen"):
            return SP.t('sk.ts.abgebrochen')
        t = SP.t('sk.ts.kopiert', n=res['kopiert'], b=formatiere_groesse(res['kopiert_bytes']), g=res['gleich'])
        if res["entfernt"]:
            t += SP.t('sk.ts.entfernt', n=res['entfernt'])
        if res["gewechselt"]:
            t += SP.t('sk.ts.gewechselt')
        if res["waehrend_aenderung"]:
            t += SP.t('sk.ts.waehrend', n=res['waehrend_aenderung'])
        if teil:
            t += SP.t('sk.ts.fehler', n=res['fehler_anzahl'])
        return t

    # Zeitplan --------------------------------------------------------------------
    def stop(self):
        self.stop_flag.set()

    def run(self):
        while not self.stop_flag.wait(self.tick_s):
            try:
                self.tick()
            except Exception:                               # noqa: BLE001
                K.log("Sicherungs-Zeitplan fehlgeschlagen", exc=True)

    def _ruhig(self):
        a = self._archiv()
        if a is None or getattr(self.app, "archive_error", ""):
            return False
        if self.app.jobs.active() or getattr(self.app, "indexing", False):
            return False
        return True

    def tick(self):
        """Prüft die automatischen Zeitpunkte. Gibt den Grund zurück, wenn eine Sicherung gestartet wurde."""
        mono = self.uhr()
        try:
            ordner, wann, _alt = self.einst()
        except (KeyError, ValueError):
            return None
        if not ordner or not wann or self.aktiv() or not self._ruhig():
            return None
        if mono < self._sperre_bis:
            return None
        grund = None
        if "start" in wann and not self._start_erledigt and mono - self._t_start >= self.start_verzoegerung:
            grund = "start"
        if grund is None and "stuendlich" in wann and mono - self._t_start >= self.start_verzoegerung:
            if self._naechster_stuendlich is None:
                ts = self.letzte.get("erfolg_ts") if self.letzte.get("ordner") == ordner else None
                rest = max(0.0, ts + self.stuendlich_s - time.time()) if ts else 0.0
                self._naechster_stuendlich = mono + rest
            if mono >= self._naechster_stuendlich:
                grund = "stuendlich"
        if grund is None and "immer" in wann and mono >= self._naechster_immer:
            self._naechster_immer = mono + self.immer_pruefung
            if mono - self._t_start >= self.start_verzoegerung and self._geaendert():
                grund = "immer"
        # „Beim Start“ ist erledigt, sobald der Zeitpunkt erreicht war (auch wenn ein anderer Grund zuerst griff)
        if "start" in wann and mono - self._t_start >= self.start_verzoegerung:
            self._start_erledigt = True
        if grund:
            try:
                self.starten("sichern", grund)
            except SicherungsFehler:
                return None
            return grund
        return None

    def _geaendert(self):
        """Hat sich das Archiv seit der letzten erfolgreichen Sicherung geändert (und ist es gerade ruhig)?"""
        a = self._archiv()
        if a is None:
            return False
        try:
            daten = scan_quelle(a.root)
        except OSError:
            return False
        sig = signatur(daten)
        if (time.time_ns() - sig[2]) / 1e9 < self.ruhe:
            return False                                   # es wird noch geschrieben
        if self.letzte.get("ordner") != self.einst()[0]:
            return bool(daten)
        return self.letzte.get("signatur") != sig

    # Beenden -------------------------------------------------------------------------
    def beim_beenden(self, max_s=SICHERUNG_ENDE_MAX_S):
        """Wird vom Hauptprogramm nach dem Schließen des Fensters aufgerufen. Wartet auf eine laufende Sicherung
        und führt – falls eingestellt – die Sicherung „beim Beenden“ aus. Gibt True zurück, wenn gesichert wurde.
        Ab 0.2.28: Scheitert diese Sicherung (z. B. USB-Stick nicht eingesteckt, Netzwerk getrennt), erscheint
        ein Windows-Meldungsfenster – das Programmfenster ist zu diesem Zeitpunkt schon geschlossen."""
        self.stop()
        t0 = time.monotonic()                       # echte Zeit: Wartegrenze beim Beenden
        try:
            ordner, wann, _alt = self.einst()
        except (KeyError, ValueError):
            return False
        if not ordner or self._archiv() is None:
            return False
        if self.aktiv():
            K.log("Beenden: warte auf laufende Sicherung")
            self._arbeiter.join(max(0.0, max_s))
            zeitlimit = self.aktiv()
            if zeitlimit:
                self.abbruch.set()
                self._arbeiter.join(5)
            self._ende_melden(zeitlimit, max_s)
            return True
        if "ende" not in wann:
            return False
        try:
            if not self.starten("sichern", "ende"):
                return False
        except SicherungsFehler as e:
            K.log("Sicherung beim Beenden nicht gestartet: " + str(e))
            self._melden_sicher(SP.t('sk.en.start', e=str(e)))
            return False
        self._arbeiter.join(max(1.0, max_s - (time.monotonic() - t0)))
        zeitlimit = self.aktiv()
        if zeitlimit:
            K.log("Sicherung beim Beenden: Zeitlimit erreicht, Programm beendet sich trotzdem")
            self.abbruch.set()
            self._arbeiter.join(5)
        self._ende_melden(zeitlimit, max_s)
        return True

    def ende_meldung(self, zeitlimit=False, max_s=SICHERUNG_ENDE_MAX_S):
        """Text für das Meldungsfenster nach der Sicherung beim Beenden – oder "" wenn alles gut ging."""
        with self.lock:
            st = dict(self.status)
        r = st.get("ergebnis") or {}
        ziel = self.einst()[0]
        if zeitlimit:
            dauer = SP.t('sk.en.dauer.min', n=f"{max_s / 60:.0f}") if max_s >= 60 else SP.t('sk.en.dauer.sek', n=f"{max_s:.0f}")
            return SP.t('sk.en.zeitlimit', dauer=dauer)
        if st.get("state") == "fehler" and st.get("fehler_art") == "archiv":
            return SP.t('sk.en.archiv')
        if st.get("state") == "fehler":
            return SP.t('sk.en.fehler', grund=(st.get("meldung") or SP.t('sk.en.unbekannt')), ziel=ziel)
        if st.get("state") == "angehalten":
            return SP.t('sk.en.angehalten', grund=(st.get("meldung") or ""))
        if st.get("state") == "abgebrochen":
            return SP.t('sk.en.abgebrochen')
        if r.get("fehler_anzahl"):
            return SP.t('sk.en.unvollstaendig', n=r['fehler_anzahl'])
        return ""

    def _ende_melden(self, zeitlimit, max_s):
        try:
            text = self.ende_meldung(zeitlimit, max_s)
        except Exception:                                  # noqa: BLE001
            K.log("Meldung nach Sicherung beim Beenden nicht ermittelt", exc=True)
            return
        if text:
            self._melden_sicher(text)

    def _melden_sicher(self, text):
        K.log("Meldung an den Nutzer: " + text.replace("\n", " "))
        try:
            self.melden(K.APP_NAME + " – Sicherung", text)
        except Exception:                                  # noqa: BLE001
            K.log("Meldungsfenster nicht angezeigt", exc=True)

    # Zustand für die Oberfläche ------------------------------------------------------
    def info(self):
        with self.lock:
            st = dict(self.status)
        try:
            ordner, wann, alt_tage = self.einst()
        except (KeyError, ValueError):
            ordner, wann, alt_tage = "", [], 30
        l = self.letzte if self.letzte.get("ordner") == ordner else {}
        return {"ordner": ordner, "wann": wann, "alt_tage": alt_tage, "eingerichtet": bool(ordner),
                "ziel_effektiv": str(effektiver_ordner(ordner)) if ordner else "", "laeuft": st["state"] == "laeuft",
                "status": st, "letzte": {k: l.get(k) for k in ("zeit", "zeit_ts", "ok", "text", "grund", "neu",
                                                                  "geaendert", "entfernt", "gleich", "fehler_anzahl",
                                                                  "dauer", "ziel", "fehler_art", "erfolg_zeit",
                                                                  "erfolg_ts")},
                "erfolg_alter_s": (time.time() - l["erfolg_ts"]) if l.get("erfolg_ts") else None,
                # 0.10.32: Es gibt nur einen Datensatz „letzte Sicherung“. Gehört er zu einem anderen Ziel als dem
                # eingestellten, sagt das die Oberfläche in Klartext, statt „noch keine“ zu zeigen.
                "frueheres_ziel": ({"ordner": self.letzte.get("ordner"), "erfolg_zeit": self.letzte.get("erfolg_zeit")}
                                   if (not l and self.letzte.get("ordner") and self.letzte.get("erfolg_zeit")) else None),
                "wann_text": {w: SP.t(k) for w, k in WANN_TEXT.items()}}


WANN_TEXT = {"immer": "sk.wann.immer", "stuendlich": "sk.wann.stuendlich", "start": "sk.wann.start", "ende": "sk.wann.ende"}   # Textschlüssel
