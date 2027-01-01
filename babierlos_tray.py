# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""
Babierlos – Symbol im Infobereich (Systray) und „Mit Windows starten“ (ab 0.4.0)

Ohne Zusatzpaket: direkt über die Windows-Schnittstelle (ctypes, user32/shell32) und die
Registrierung (winreg). Außerhalb von Windows haben die Funktionen keine Wirkung; die reine Logik
(Befehlszeile, Versionsvergleich, Registrierungsinhalt) ist mit einer austauschbaren Registrierung
auch dort prüfbar.

Autostart: Wert „Babierlos“ unter HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run
(nur für den angemeldeten Benutzer, keine Administratorrechte). Windows kann Einträge im
Task-Manager (Reiter „Autostart“) abschalten; das steht unter …\\Explorer\\StartupApproved\\Run.

Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
Copyright 2026 – Nutzung auf eigene Gefahr, keine Haftung
"""

import ctypes
import json
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

import babierlos_kern as K
import babierlos_sprache as SP

IST_WINDOWS = os.name == "nt"
HERE = Path(__file__).resolve().parent

AUTOSTART_NAME = "Babierlos"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APPROVED_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
TRAY_ARG = "--tray"
NOTIFY_KEY = r"Control Panel\NotifyIconSettings"      # Windows 11: je Symbol ein Unterschlüssel (ExecutablePath, IsPromoted …)


# ────────────────────────────────────────────────────────────────────────────
#  Registrierung (austauschbar für Tests)
# ────────────────────────────────────────────────────────────────────────────

class WinRegistrierung:
    """Lesen/Schreiben unter HKEY_CURRENT_USER (nur Windows)."""

    def lesen(self, key, name):
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
                return winreg.QueryValueEx(k, name)[0]
        except FileNotFoundError:
            return None

    def schreiben(self, key, name, wert):
        import winreg
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, str(wert))

    def loeschen(self, key, name):
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, name)
        except FileNotFoundError:
            pass

    def unterschluessel(self, key):
        """0.10.7: Namen der Unterschlüssel (leer, wenn es den Schlüssel nicht gibt)."""
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
                return [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
        except FileNotFoundError:
            return []

    def schreiben_dword(self, key, name, wert):
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, int(wert))


class XdgAutostart:
    """1.4.0 (Linux/KDE): „Beim Anmelden starten“ als Eintrag `~/.config/autostart/babierlos.desktop` (freedesktop-Standard,
    KDE Plasma und GNOME lesen ihn). Gleiche Schnittstelle wie WinRegistrierung, damit autostart_info/-setzen/-nachziehen
    unverändert gelten: `lesen(RUN_KEY, …)` liefert die Befehlszeile (`"<Pfad>" --tray`), `schreiben` legt die Datei an,
    `loeschen` entfernt sie. Ein Eintrag mit `Hidden=true` oder `X-GNOME-Autostart-enabled=false` (so schaltet ihn die
    Systemeinstellung aus) zählt als „aus“ und wird beim Einschalten ersetzt. Der Haken im Programm ist die ausdrückliche Entscheidung."""

    DATEI = "babierlos.desktop"

    def __init__(self, ordner=None):
        if ordner is None:
            basis = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
            ordner = os.path.join(basis, "autostart")
        self.ordner = Path(ordner)

    @property
    def pfad(self):
        return self.ordner / self.DATEI

    @staticmethod
    def exec_quote(arg):
        """Ein Argument für die Exec-Zeile (Desktop-Entry-Spezifikation): in Anführungszeichen, `"` `` ` `` `$` `\\` mit
        Rückwärtsstrich, `%` verdoppelt."""
        arg = str(arg).replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$").replace("%", "%%")
        return f'"{arg}"'

    @staticmethod
    def exec_zerlegen(zeile):
        """Umkehrung: Exec-Zeile → Liste der Argumente (nur die Formen, die exec_quote schreibt, plus nackte Wörter)."""
        args, akt, i, in_q, hat = [], [], 0, False, False
        zeile = str(zeile or "")
        while i < len(zeile):
            c = zeile[i]
            if in_q:
                if c == "\\" and i + 1 < len(zeile):
                    akt.append(zeile[i + 1]); i += 2; continue
                if c == '"':
                    in_q = False
                else:
                    akt.append(c)
            elif c == '"':
                in_q, hat = True, True
            elif c.isspace():
                if akt or hat:
                    args.append("".join(akt)); akt, hat = [], False
            else:
                akt.append(c)
            i += 1
        if akt or hat:
            args.append("".join(akt))
        return [a.replace("%%", "%") for a in args]

    def _felder(self):
        try:
            text = self.pfad.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None
        felder: dict = {}
        im_eintrag = False
        for zeile in text.splitlines():
            z = zeile.strip()
            if z.startswith("["):
                im_eintrag = z == "[Desktop Entry]"
            elif im_eintrag and "=" in z and not z.startswith("#"):
                k, _, v = z.partition("=")
                felder.setdefault(k.strip(), v.strip())
        return felder

    def lesen(self, key, name):
        if key != RUN_KEY:
            return None
        felder = self._felder()
        if not felder or not felder.get("Exec"):
            return None
        if felder.get("Hidden", "").lower() == "true" or felder.get("X-GNOME-Autostart-enabled", "").lower() == "false":
            return None
        args = self.exec_zerlegen(felder["Exec"])
        if not args:
            return None
        return " ".join(f'"{a}"' if (i == 0 or " " in a) else a for i, a in enumerate(args))

    def schreiben(self, key, name, wert):
        if key != RUN_KEY:
            return
        args = [a for a in re.findall(r'"([^"]*)"|(\S+)', str(wert)) for a in [a[0] or a[1]]]
        exec_zeile = " ".join(self.exec_quote(a) for a in args)
        icon = Path(args[0]).with_name("babierlos.png") if args else None
        zeilen = ["[Desktop Entry]", "Type=Application", f"Name={AUTOSTART_NAME}",
                  "Comment=" + SP.t('tray.xdg_kommentar'), f"Exec={exec_zeile}"]
        if args:
            zeilen.append(f"Path={Path(args[0]).parent}")
        if icon and icon.is_file():
            zeilen.append(f"Icon={icon}")
        zeilen += ["Terminal=false", "Categories=Office;", "X-GNOME-Autostart-enabled=true"]
        self.ordner.mkdir(parents=True, exist_ok=True)
        tmp = self.pfad.with_name(self.DATEI + ".tmp")
        tmp.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
        os.replace(tmp, self.pfad)

    def loeschen(self, key, name):
        if key == RUN_KEY:
            try:
                self.pfad.unlink()
            except FileNotFoundError:
                pass

    def unterschluessel(self, key):
        return []

    def schreiben_dword(self, key, name, wert):
        pass


class SpeicherRegistrierung:
    """Registrierung im Speicher (Tests, andere Betriebssysteme)."""

    def __init__(self):
        self.werte = {}

    def lesen(self, key, name):
        return self.werte.get((key, name))

    def schreiben(self, key, name, wert):
        self.werte[(key, name)] = wert

    def loeschen(self, key, name):
        self.werte.pop((key, name), None)

    def unterschluessel(self, key):
        pre = key.rstrip("\\") + "\\"
        return sorted({k.split("\\")[len(pre.split("\\")) - 1] for k, _n in self.werte if k.startswith(pre)})

    def schreiben_dword(self, key, name, wert):
        self.werte[(key, name)] = int(wert)


_REG = None


def registrierung():
    global _REG
    if _REG is None:
        _REG = WinRegistrierung() if IST_WINDOWS else XdgAutostart()      # 1.4.0: Linux = XDG-Autostart
    return _REG


def registrierung_setzen(reg):
    """Für Tests: andere Registrierung verwenden (None = wieder die echte)."""
    global _REG
    _REG = reg


# ────────────────────────────────────────────────────────────────────────────
#  Mit Windows starten
# ────────────────────────────────────────────────────────────────────────────

def programm_befehl(frozen=None, exe=None, ordner=None):
    """Befehlszeile, mit der Windows DIESES Programm beim Anmelden startet (ohne Fenster, im Infobereich).
    EXE: "<…\\babierlos_vX_Y_Z.exe>" --tray
    Python: "<…\\pythonw.exe>" "<Programmordner>\\start_babierlos.pyw" --tray (pythonw = ohne Konsolenfenster)"""
    frozen = bool(getattr(sys, "frozen", False)) if frozen is None else frozen
    exe = str(exe or sys.executable)
    if frozen:
        return f'"{exe}" {TRAY_ARG}'
    if not (IST_WINDOWS or "\\" in exe or exe.lower().endswith(".exe")):
        # 1.4.0 (Linux): das Startskript sucht Python und die eigene Umgebung selbst (start_babierlos.sh)
        return f'"{Path(ordner or HERE) / "start_babierlos.sh"}" {TRAY_ARG}'
    p = Path(exe)
    if p.name.lower() in ("python.exe", "py.exe"):
        pw = p.with_name("pythonw.exe")
        if pw.is_file():
            p = pw
    skript = Path(ordner or HERE) / "start_babierlos.pyw"
    return f'"{p}" "{skript}" {TRAY_ARG}'


def befehl_pfade(befehl):
    """Alle Pfade in Anführungszeichen (Programm, ggf. Skript)."""
    return re.findall(r'"([^"]+)"', str(befehl or ""))


def version_aus_befehl(befehl):
    """Programmversion aus dem Pfad (…_v0_4_0.exe bzw. …Babierlos_v0.4.0\\…) als Zahlen-Tupel, sonst None."""
    treffer = re.findall(r"v(\d+)[._](\d+)[._](\d+)", str(befehl or ""), re.I)
    return tuple(int(x) for x in treffer[-1]) if treffer else None


def befehl_beschreiben(befehl):
    """0.5.3: Autostart-Befehl in Klartext für die Oberfläche: {"art": "EXE"|"Python-Version"|"Paket"|"unbekannt",
    "datei": Programmdatei bzw. Startskript, "ordner", "version", "bauordner": liegt im Ausgabeordner von
    build_babierlos.bat}. Anlass: Rückmeldung, „Windows startet ein anderes Programm: "…pythonw.exe" "…pyw" --tray“
    unklar (09.10.2026)."""
    pfade = befehl_pfade(befehl)
    v = version_aus_befehl(befehl)
    if not pfade:
        return {"art": "unbekannt", "datei": str(befehl or ""), "ordner": "", "version": None, "bauordner": False,
                "vorlaeufig": False}
    if len(pfade) >= 2 and pfade[1].lower().endswith((".pyw", ".py")):
        art, datei = "Python-Version", pfade[1]
    elif pfade[0].startswith(K.SYSTEMPAKET_ORDNER + "/"):     # 1.12.0: Autostart der .deb-Fassung
        art, datei = "Paket", pfade[0]
    elif pfade[0].lower().endswith(".sh"):                  # 1.4.0 (Linux): Startskript = Python-Version
        art, datei = "Python-Version", pfade[0]
    elif pfade[0].lower().endswith(".exe") and re.split(r"[\\/]", pfade[0])[-1].lower().startswith("babierlos"):
        art, datei = "EXE", pfade[0]
    else:
        art, datei = "unbekannt", pfade[0]
    name = re.split(r"[\\/]", datei)[-1]                    # Windows-Pfade auch unter Linux (Tests) richtig zerlegen
    ordner = datei[:len(datei) - len(name)].rstrip("\\/")
    norm = datei.replace("/", "\\").lower()
    return {"art": art, "datei": datei, "ordner": ordner, "version": ".".join(map(str, v)) if v else None,
            "bauordner": "\\babierlos-build\\dist\\" in norm,
            "vorlaeufig": vorlaeufiger_ordner(datei)}            # 0.14.5 (Review C3, F4): %TEMP% oder Bauordner


def _norm(befehl):
    return re.sub(r"\s+", " ", str(befehl or "").strip()).lower()


def autostart_info(reg=None, dieser=None):
    """Zustand von „Mit Windows starten“ für die Oberfläche."""
    reg = reg or registrierung()
    dieser = dieser or programm_befehl()
    info = {"verfuegbar": reg is not None, "aktiv": False, "befehl": "", "dieser": dieser, "passt": False,
            "laeuft": befehl_beschreiben(dieser), "eingetragen": None,
            "ziel_fehlt": False, "in_windows_aus": False, "version": None,
            "grund": ""}           # Hinweistext „Nur unter Windows verfügbar.“ kommt aus der Sprachdatei (autostart.03)
    if reg is None:
        return info
    try:
        befehl = reg.lesen(RUN_KEY, AUTOSTART_NAME)
    except OSError as e:
        info["grund"] = SP.t('tray.reg_lesen', e=e)
        return info
    if not befehl:
        return info
    info.update(aktiv=True, befehl=str(befehl), passt=_norm(befehl) == _norm(dieser))
    info["eingetragen"] = befehl_beschreiben(befehl)
    v = version_aus_befehl(befehl)
    info["version"] = ".".join(map(str, v)) if v else None
    pfade = befehl_pfade(befehl)
    info["ziel_fehlt"] = bool(pfade) and not all(Path(p).exists() for p in pfade)
    try:
        frei = reg.lesen(APPROVED_KEY, AUTOSTART_NAME)
        # Windows: erstes Byte gerade = eingeschaltet (02/06), ungerade = im Task-Manager ausgeschaltet (03/07)
        if isinstance(frei, (bytes, bytearray)) and frei:
            info["in_windows_aus"] = bool(frei[0] & 1)
    except OSError:
        pass
    return info


def autostart_setzen(an, reg=None, dieser=None):
    """Schaltet „Mit Windows starten“ für den angemeldeten Benutzer ein (auf DIESES Programm) oder aus.
    Beim Einschalten wird auch eine Abschaltung im Task-Manager aufgehoben – der Haken im Programm ist
    die ausdrückliche Entscheidung des Benutzers."""
    reg = reg or registrierung()
    if reg is None:
        raise K.ArchiveError(SP.t('tray.nur_windows'))
    dieser = dieser or programm_befehl()
    if an and any(vorlaeufiger_ordner(p) for p in befehl_pfade(dieser)[-1:] or [dieser]):
        # 0.14.7 (Poka-Yoke, Windows-Test 16.11.2026): auch von Hand nicht auf einen Ordner eintragen, den Windows wegräumt
        raise K.ArchiveError(SP.t('tray.temp_ordner'))
    try:
        if an:
            reg.schreiben(RUN_KEY, AUTOSTART_NAME, dieser)
        else:
            reg.loeschen(RUN_KEY, AUTOSTART_NAME)
        reg.loeschen(APPROVED_KEY, AUTOSTART_NAME)
    except OSError as e:
        raise K.ArchiveError(SP.t('tray.reg_schreiben', e=e))
    K.log(f"Mit Windows starten: {'ein – ' + dieser if an else 'aus'}")
    return autostart_info(reg, dieser)


BAUORDNER_TEIL = "\\babierlos-build\\"


def temp_ordner():
    """Vorübergehende Ordner dieses Benutzers (%TEMP%, %TMP%, tempfile)."""
    out = []
    for p in (os.environ.get("TEMP"), os.environ.get("TMP"), tempfile.gettempdir()):
        if not p:
            continue
        for q in (p, os.path.realpath(p)):             # Windows: realpath liefert die lange Schreibweise statt BERNHA~1
            if q not in out:
                out.append(q)
    return out


def vorlaeufiger_ordner(pfad, temp=None):
    """0.14.5 (Review C3, F4): Liegt das Programm in einem vorübergehenden Ordner? – unter %TEMP% (der Explorer entpackt dorthin,
    wenn man die EXE direkt im ZIP doppelklickt) oder im Bauordner von build_babierlos.bat."""
    p = _pfad_norm(pfad)
    if not p:
        return False
    if BAUORDNER_TEIL in p or re.search(r"\\temp\d+_[^\\]+\.zip\\", p):   # Explorer: …\Temp1_<Name>.zip\…
        return True
    for t in (temp if temp is not None else temp_ordner()):
        t = _pfad_norm(t).rstrip("\\")
        if t and p.startswith(t + "\\"):
            return True
    return False


def autostart_nachziehen(reg=None, dieser=None, version=None, temp=None):
    """Beim Programmstart: Zeigt ein vorhandener Autostart-Eintrag auf eine ÄLTERE Version oder auf ein
    Programm, das es nicht mehr gibt (typisch nach einem Update: neue EXE heißt …_v0_4_1.exe), wird er auf
    dieses Programm umgestellt. Einen Eintrag auf eine neuere Version oder eine andere, noch vorhandene
    Kopie ohne erkennbare Version lässt er stehen (die Oberfläche zeigt das an).
    Rückgabe: {"umgestellt": bool, "alt": str, "grund": str}"""
    erg = {"umgestellt": False, "alt": "", "grund": ""}
    reg = reg or registrierung()
    if reg is None:
        return erg
    dieser = dieser or programm_befehl()
    info = autostart_info(reg, dieser)
    if not info["aktiv"] or info["passt"]:
        return erg
    eigene = version or tuple(int(x) for x in K.VERSION.split(".")[:3])
    alt_v = version_aus_befehl(info["befehl"])
    if info["ziel_fehlt"]:
        grund = SP.t('tray.grund_ziel_fehlt')
    elif alt_v is not None and alt_v < tuple(eigene):
        grund = SP.t('tray.grund_aelter', v='.'.join(map(str, alt_v)))
    else:
        return erg
    pfade = befehl_pfade(dieser)
    if any(vorlaeufiger_ordner(p, temp) for p in pfade[-1:] or [dieser]):
        # 0.14.5 (Review C3, F4): nicht auf einen Ordner umstellen, den Windows oder der Bau wieder wegräumt
        erg.update(vorlaeufig=True, grund=SP.t('tray.vorlaeufig'))
        K.log(f"Mit Windows starten NICHT umgestellt (vorübergehender Ordner): {dieser}")
        return erg
    try:
        reg.schreiben(RUN_KEY, AUTOSTART_NAME, dieser)
    except OSError as e:
        K.log(f"Autostart ließ sich nicht umstellen: {e}")
        return erg
    K.log(f"Mit Windows starten umgestellt ({grund}): {info['befehl']} → {dieser}")
    erg.update(umgestellt=True, alt=info["befehl"], grund=grund)
    return erg


def _pfad_norm(p):
    return str(p or "").strip().strip('"').replace("/", "\\").lower()


def _pfad_passt(eintrag, exe):
    """Passt der Pfad aus Windows (ExecutablePath) zu unserer Programmdatei? Windows schreibt Ordner in
    Programme usw. teils als {KnownFolder-GUID}\\Rest; dann zählt der Rest."""
    e, x = _pfad_norm(eintrag), _pfad_norm(exe)
    if not e or not x:
        return False
    if e == x:
        return True
    if e.startswith("{") and "}\\" in e:
        rest = e.split("}\\", 1)[1]
        return bool(rest) and x.endswith("\\" + rest)
    return False


def symbol_hervorheben(reg=None, exe=None, versuche=10, pause=2.0, schlafen=time.sleep):
    """0.10.7: Windows 11 zeigt neue Infobereich-Symbole zunächst im zugeklappten Bereich. Jedes Symbol hat unter
    HKCU\\Control Panel\\NotifyIconSettings einen Eintrag mit ExecutablePath; IsPromoted=1 heißt „sichtbar“.
    Windows legt den Eintrag erst an, wenn das Symbol erscheint – darum wird mehrmals nachgesehen.
    Nicht von Microsoft dokumentiert. Fehler sind nie schlimm: das Symbol bleibt dann eben im Überlauf.
    Rückgabe: {"gefunden": bool, "geaendert": bool, "schluessel": str, "grund": str}"""
    erg = {"gefunden": False, "geaendert": False, "schluessel": "", "grund": ""}
    reg = reg or registrierung()
    if reg is None or isinstance(reg, XdgAutostart) or not hasattr(reg, "unterschluessel"):    # 1.4.0: der XDG-Eintrag ist keine Registrierung
        erg["grund"] = "nur unter Windows"
        return erg
    exe = exe or (befehl_pfade(programm_befehl()) or [""])[0]
    for versuch in range(max(1, int(versuche))):
        try:
            for name in reg.unterschluessel(NOTIFY_KEY):
                key = NOTIFY_KEY + "\\" + name
                if not _pfad_passt(reg.lesen(key, "ExecutablePath"), exe):
                    continue
                erg.update(gefunden=True, schluessel=name)
                if reg.lesen(key, "IsPromoted") == 1:
                    erg["grund"] = "war schon sichtbar"
                    return erg
                reg.schreiben_dword(key, "IsPromoted", 1)
                erg.update(geaendert=True, grund="auf sichtbar gesetzt")
                return erg
        except OSError as e:
            erg["grund"] = f"Registrierung nicht lesbar/schreibbar: {e}"
            return erg
        if versuch + 1 < versuche:
            schlafen(pause)
    erg["grund"] = "Eintrag des Symbols nicht gefunden (nur Windows 11 ab 22H2)"
    return erg


def sicherung_hinweis_dauerbetrieb(settings):
    """Bei „Mit Windows starten“ läuft das Programm meist bis zum Herunterfahren – dort wird es von Windows
    beendet, eine Sicherung „beim Beenden“ findet dann nicht statt. Rückgabe: Hinweistext oder ""."""
    ordner = str(settings["sicherung_ordner"] or "").strip()
    if not ordner:
        return SP.t('tray.hinweis_keine')
    wann = set(K.sicherung_wann_liste(settings["sicherung_wann"]))
    if not wann & {"immer", "stuendlich"}:
        return SP.t('tray.hinweis_nur_start')
    return ""


# ────────────────────────────────────────────────────────────────────────────
#  Windows-Schnittstelle (Strukturen und Funktionen)
# ────────────────────────────────────────────────────────────────────────────

WM_NULL, WM_DESTROY, WM_CLOSE = 0x0000, 0x0002, 0x0010
WM_QUERYENDSESSION, WM_ENDSESSION = 0x0011, 0x0016
WM_TIMER = 0x0113
WM_LBUTTONUP, WM_LBUTTONDBLCLK, WM_RBUTTONUP, WM_CONTEXTMENU = 0x0202, 0x0203, 0x0205, 0x007B
WM_APP = 0x8000
NIN_BALLOONHIDE = 0x0403          # Benachrichtigung verschwunden (WM_USER + 3)
NIN_BALLOONTIMEOUT = 0x0404       # Benachrichtigung abgelaufen bzw. vom Nutzer geschlossen (WM_USER + 4)
NIN_BALLOONUSERCLICK = 0x0405     # Klick auf die Benachrichtigung (WM_USER + 5)
WM_TRAY = WM_APP + 1             # Mausereignisse am Symbol
WM_AUFTRAG = WM_APP + 2          # Aufträge aus anderen Threads (Hinweis, Tooltip)
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO = 0x01, 0x02, 0x04, 0x10
NIIF_INFO, NIIF_WARNING = 0x01, 0x02
MF_STRING, MF_SEPARATOR = 0x0000, 0x0800
TPM_RIGHTBUTTON, TPM_BOTTOMALIGN, TPM_NONOTIFY, TPM_RETURNCMD = 0x0002, 0x0020, 0x0080, 0x0100
IMAGE_ICON, LR_LOADFROMFILE, LR_DEFAULTSIZE = 1, 0x0010, 0x0040
SM_CXSMICON, SM_CYSMICON = 49, 50
IDI_APPLICATION = 32512
MB_YESNO, MB_ICONQUESTION, MB_ICONWARNING, MB_SETFOREGROUND, MB_TOPMOST, IDYES = \
    0x04, 0x20, 0x30, 0x00010000, 0x00040000, 6
MB_ICONINFORMATION = 0x40
TIMER_ERNEUT = 1                 # Symbol erneut anlegen (Infobereich beim Anmelden noch nicht bereit)
ERNEUT_MS = 2000
ERNEUT_MAX = 90                  # höchstens 3 Minuten lang versuchen

CMD_OEFFNEN, CMD_HANDBUCH, CMD_BEENDEN = 1, 2, 3
OEFFNEN_SPERRE_S = 1.5           # Doppelklick öffnet nicht zwei Fenster


def strukturen(wchar=None):
    """Strukturen der Windows-Schnittstelle. `wchar` nur für Tests unter Linux (dort ist c_wchar 4 Byte groß,
    unter Windows 2 Byte); die Größen werden gegen die bekannten Windows-Werte geprüft."""
    from ctypes import wintypes as W
    wc = wchar or ctypes.c_wchar
    ptr = ctypes.c_void_p

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", ctypes.c_uint32), ("Data2", ctypes.c_uint16), ("Data3", ctypes.c_uint16),
                    ("Data4", ctypes.c_uint8 * 8)]

    class NOTIFYICONDATAW(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint32), ("hWnd", ptr), ("uID", ctypes.c_uint32),
                    ("uFlags", ctypes.c_uint32), ("uCallbackMessage", ctypes.c_uint32), ("hIcon", ptr),
                    ("szTip", wc * 128), ("dwState", ctypes.c_uint32), ("dwStateMask", ctypes.c_uint32),
                    ("szInfo", wc * 256), ("uTimeoutOrVersion", ctypes.c_uint32), ("szInfoTitle", wc * 64),
                    ("dwInfoFlags", ctypes.c_uint32), ("guidItem", GUID), ("hBalloonIcon", ptr)]

    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_int32), ("y", ctypes.c_int32)]          # LONG = immer 32 Bit

    class MSG(ctypes.Structure):
        _fields_ = [("hwnd", ptr), ("message", ctypes.c_uint32), ("wParam", W.WPARAM), ("lParam", W.LPARAM),
                    ("time", ctypes.c_uint32), ("pt", POINT), ("lPrivate", ctypes.c_uint32)]

    proto = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)
    WNDPROC = proto(W.LPARAM, ptr, ctypes.c_uint32, W.WPARAM, W.LPARAM)

    class WNDCLASSEXW(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint32), ("style", ctypes.c_uint32), ("lpfnWndProc", WNDPROC),
                    ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int), ("hInstance", ptr),
                    ("hIcon", ptr), ("hCursor", ptr), ("hbrBackground", ptr), ("lpszMenuName", ctypes.c_wchar_p),
                    ("lpszClassName", ctypes.c_wchar_p), ("hIconSm", ptr)]

    return {"NOTIFYICONDATAW": NOTIFYICONDATAW, "POINT": POINT, "MSG": MSG, "WNDCLASSEXW": WNDCLASSEXW,
            "WNDPROC": WNDPROC, "GUID": GUID}


_API = None


def _api():
    """Lädt user32/shell32/kernel32 einmal und legt für jede Funktion die Typen fest (sonst schneidet ctypes
    unter 64 Bit Zeiger und LPARAM ab – häufigste Absturzursache bei Systray-Code)."""
    global _API
    if _API is not None:
        return _API
    from ctypes import wintypes as W
    S = strukturen()
    u = ctypes.WinDLL("user32", use_last_error=True)
    s = ctypes.WinDLL("shell32", use_last_error=True)
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    vp, ui, i, wstr = ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_wchar_p

    def sig(f, res, *args):
        f.restype = res
        f.argtypes = list(args)
        return f

    a = dict(S)
    a["RegisterClassExW"] = sig(u.RegisterClassExW, ctypes.c_uint16, ctypes.POINTER(S["WNDCLASSEXW"]))
    a["UnregisterClassW"] = sig(u.UnregisterClassW, W.BOOL, wstr, vp)
    a["CreateWindowExW"] = sig(u.CreateWindowExW, vp, ui, wstr, wstr, ui, i, i, i, i, vp, vp, vp, vp)
    a["DestroyWindow"] = sig(u.DestroyWindow, W.BOOL, vp)
    a["DefWindowProcW"] = sig(u.DefWindowProcW, W.LPARAM, vp, ui, W.WPARAM, W.LPARAM)
    a["GetMessageW"] = sig(u.GetMessageW, W.BOOL, ctypes.POINTER(S["MSG"]), vp, ui, ui)
    a["TranslateMessage"] = sig(u.TranslateMessage, W.BOOL, ctypes.POINTER(S["MSG"]))
    a["DispatchMessageW"] = sig(u.DispatchMessageW, W.LPARAM, ctypes.POINTER(S["MSG"]))
    a["PostMessageW"] = sig(u.PostMessageW, W.BOOL, vp, ui, W.WPARAM, W.LPARAM)
    a["PostQuitMessage"] = sig(u.PostQuitMessage, None, i)
    a["RegisterWindowMessageW"] = sig(u.RegisterWindowMessageW, ui, wstr)
    a["SetTimer"] = sig(u.SetTimer, ctypes.c_size_t, vp, ctypes.c_size_t, ui, vp)
    a["KillTimer"] = sig(u.KillTimer, W.BOOL, vp, ctypes.c_size_t)
    a["CreatePopupMenu"] = sig(u.CreatePopupMenu, vp)
    a["AppendMenuW"] = sig(u.AppendMenuW, W.BOOL, vp, ui, ctypes.c_size_t, wstr)
    a["SetMenuDefaultItem"] = sig(u.SetMenuDefaultItem, W.BOOL, vp, ui, ui)
    a["TrackPopupMenu"] = sig(u.TrackPopupMenu, W.BOOL, vp, ui, i, i, i, vp, vp)
    a["DestroyMenu"] = sig(u.DestroyMenu, W.BOOL, vp)
    a["GetCursorPos"] = sig(u.GetCursorPos, W.BOOL, ctypes.POINTER(S["POINT"]))
    a["SetForegroundWindow"] = sig(u.SetForegroundWindow, W.BOOL, vp)
    a["LoadImageW"] = sig(u.LoadImageW, vp, vp, wstr, ui, i, i, ui)
    a["LoadIconW"] = sig(u.LoadIconW, vp, vp, vp)
    a["DestroyIcon"] = sig(u.DestroyIcon, W.BOOL, vp)
    a["GetSystemMetrics"] = sig(u.GetSystemMetrics, i, i)
    a["MessageBoxW"] = sig(u.MessageBoxW, i, vp, wstr, wstr, ui)
    a["Shell_NotifyIconW"] = sig(s.Shell_NotifyIconW, W.BOOL, ui, ctypes.POINTER(S["NOTIFYICONDATAW"]))
    a["GetModuleHandleW"] = sig(k.GetModuleHandleW, vp, wstr)
    _API = a
    return a


def frage(titel, text):
    """Ja/Nein-Rückfrage als Windows-Meldungsfenster (ohne Windows: immer Ja)."""
    if not IST_WINDOWS:
        return True
    try:
        a = _api()
        return a["MessageBoxW"](None, text, titel, MB_YESNO | MB_ICONQUESTION | MB_SETFOREGROUND | MB_TOPMOST) == IDYES
    except Exception:
        K.log("Rückfrage ließ sich nicht anzeigen", exc=True)
        return True


def meldung(titel, text):
    """0.14.5: Hinweis als Windows-Meldungsfenster, ohne das Programm aufzuhalten (eigener Faden; ohne Windows: nur Protokoll).
    Für Momente ohne Fenster und Symbol, z. B. wenn der Start auf das Ende der alten Instanz wartet."""
    K.log(f"Meldung: {titel} – {text}")
    if not IST_WINDOWS:
        return

    def zeigen():
        try:
            a = _api()
            a["MessageBoxW"](None, text, titel, MB_ICONINFORMATION | MB_SETFOREGROUND | MB_TOPMOST)
        except Exception:
            K.log("Meldung ließ sich nicht anzeigen", exc=True)
    threading.Thread(target=zeigen, daemon=True, name="meldung").start()


FENSTER_TITEL = "Babierlos"                                  # Titel des Programmfensters (Seite <title>)
# 1.11.2: Nur der genaue Titel oder der genaue Titel plus Browsername zählt. Der bloße Titelanfang traf auch fremde Fenster
# (Claude-App „Babierlos … — Claude“, Handbuch, Browser-Tabs); „Öffnen“ holte dann diese nach vorn und tat sonst nichts.
# Dieses Muster gilt unverändert auch im KWin-Skript (JavaScript): nur Schreibweisen verwenden, die beide verstehen.
FENSTER_KLASSEN = ("Chrome_WidgetWin_1", "MozillaWindowClass")   # Chromium/Edge/Chrome bzw. Firefox
_BROWSER_ENDUNG = (r"(?: - (?:Google Chrome|Chromium|Brave|Vivaldi|Opera)"
                   r"| [-\u2014] Mozilla Firefox.{0,40}"
                   r"|(?: (?:und|and) \d+ [^-]{1,30}?)?(?: - (?:Pers\u00f6nlich|Personal|Profile? \d+))? [-\u2013] Microsoft\u200b? Edge)")


KWIN_NAME = "babierlos-fenster-nach-vorn"
_KWIN_SPERRE = threading.Lock()                 # 1.7.2: das Skript trägt immer denselben Namen in KWin; zwei Läufe zugleich stören sich
BROWSER_KLASSEN_LINUX = ("chrom", "firefox", "brave", "vivaldi", "opera", "librewolf", "zen", "falkon", "epiphany", "edge")


def fenster_titel_muster(titel=FENSTER_TITEL):
    """Regulärer Ausdruck für den Titel des Programmfensters (Python und JavaScript)."""
    return "^" + re.escape(titel) + "(?:" + _BROWSER_ENDUNG + ")?$"


def kwin_skript(titel, marke, nur_titel=False):
    """JavaScript für KWin 6 (windowList/activeWindow) und KWin 5 (clientList/activeClient): stellt Browserfenster mit dem
    Titel `titel` (siehe fenster_titel_muster) wieder her und aktiviert sie. Die Marke steht in der Ausgabe, damit der Aufrufer sie im Protokoll findet.
    nur_titel (1.13.0): eine andere Seite im selben Browser (Inhaltsverzeichnis) – das Programmfenster zählt dann nicht als Treffer."""
    muster = json.dumps(fenster_titel_muster(titel))
    klassen = ", ".join(f'"{k}"' for k in BROWSER_KLASSEN_LINUX)
    return f'''
var titelMuster = new RegExp({muster}, "i");
var klassen = [{klassen}];
function istBrowser(k) {{ k = k.toLowerCase(); for (var b = 0; b < klassen.length; b++) {{ if (k.indexOf(klassen[b]) >= 0) return true; }} return false; }}
var liste = (typeof workspace.windowList === "function") ? workspace.windowList() : workspace.clientList();
var treffer = 0;
var handbuch = /(handbuch|manual) \\(/i;
for (var i = 0; i < liste.length; i++) {{
    var w = liste[i];
    var kl = String(w.resourceClass || "");
    // 1.7.1: Chromium bietet bei einer anderen Seitensprache eine Übersetzung an und ändert dabei den Fenstertitel („Babyless BL“);
    // das Programmfenster (--app=http://127.0.0.1:Port/) trägt außerdem die Klasse chrome-127.0.0.1__… bzw. chromium-127.0.0.1__…
    var lokal = {"false && " if nur_titel else ""}kl.toLowerCase().indexOf("127.0.0.1") >= 0 || kl.toLowerCase().indexOf("localhost") >= 0;
    // das Handbuch läuft auch unter 127.0.0.1, ist aber nicht das Programmfenster
    if (istBrowser(kl) && (titelMuster.test(String(w.caption || "")) || (lokal && !handbuch.test(String(w.caption || ""))))) {{
        treffer++;
        w.minimized = false;
        if ("activeWindow" in workspace) {{ workspace.activeWindow = w; }} else {{ workspace.activeClient = w; }}
    }}
}}
print("{marke}: Treffer=" + treffer);
'''


def _kwin_aufruf(werkzeug, pfad, methode, *args):
    """Ein D-Bus-Aufruf an KWin; (Rückgabecode, Ausgabe). gdbus oder qdbus."""
    if os.path.basename(werkzeug) == "gdbus":
        befehl = [werkzeug, "call", "--session", "--dest", "org.kde.KWin", "--object-path", pfad, "--method", methode, *args]
    else:
        befehl = [werkzeug, "org.kde.KWin", pfad, methode, *args]
    r = subprocess.run(befehl, capture_output=True, text=True, timeout=8)
    return r.returncode, (r.stdout + r.stderr).strip()


def _fenster_nach_vorn_kwin(titel=FENSTER_TITEL, nur_titel=False):
    """1.4.0 (Linux, KDE Plasma): Holt das Browserfenster über ein KWin-Skript nach vorn, auch minimiert und unter Wayland
    (Spike auf Debian 13, KWin 6.3.6, 10.12.2026). True nur, wenn KWin ein Fenster gefunden hat. Das Ergebnis liest die Funktion
    aus dem Benutzerprotokoll (journalctl); ist es nicht lesbar, gilt es als nicht gefunden, der Aufrufer meldet dann am Symbol.
    Andere Desktops: False."""
    if "kde" not in os.environ.get("XDG_CURRENT_DESKTOP", "").lower():
        return False
    with _KWIN_SPERRE:                           # 1.7.2: Doppelklick = zwei Rückrufe gleichzeitig; ein Skript nach dem anderen
        return _kwin_lauf(titel, nur_titel)


def _kwin_lauf(titel, nur_titel=False):
    """Der eigentliche KWin-Ablauf (Skript laden, ausführen, Ergebnis im Benutzerprotokoll lesen, entladen); nur über
    `_fenster_nach_vorn_kwin` aufrufen, das gleichzeitige Läufe hintereinander schaltet."""
    werkzeug = next((p for p in (K.programm_suchen(n) for n in ("gdbus", "qdbus6", "qdbus-qt6", "qdbus")) if p), None)
    journal = K.programm_suchen("journalctl")
    if not werkzeug or not journal:
        return False
    marke = f"babierlos-{uuid.uuid4().hex[:10]}"
    with tempfile.TemporaryDirectory(prefix="babierlos-kwin-") as d:
        datei = Path(d) / "vorn.js"
        datei.write_text(kwin_skript(titel, marke, nur_titel), encoding="utf-8")
        try:
            _kwin_aufruf(werkzeug, "/Scripting", "org.kde.kwin.Scripting.unloadScript", KWIN_NAME)
            rc, aus = _kwin_aufruf(werkzeug, "/Scripting", "org.kde.kwin.Scripting.loadScript", str(datei), KWIN_NAME)
            m = re.search(r"(-?\d+)", aus or "")
            if rc != 0 or not m or int(m.group(1)) < 0:
                K.log(f"KWin nahm das Skript nicht an: {aus[:120]}")
                return False
            sid = m.group(1)
            gestartet = False
            for pfad in (f"/Scripting/Script{sid}", f"/{sid}"):
                rc, aus = _kwin_aufruf(werkzeug, pfad, "org.kde.kwin.Script.run")
                if rc == 0:
                    gestartet = True
                    break
            if not gestartet:
                K.log(f"KWin-Skript ließ sich nicht starten: {aus[:120]}")
                return False
            ende = time.monotonic() + 2.5
            treffer = None
            while time.monotonic() < ende and treffer is None:
                time.sleep(0.15)
                r = subprocess.run([journal, "--user", "-b", "--since", "-30s", "--no-pager", "-o", "cat"],
                                   capture_output=True, text=True, timeout=8)
                m = re.search(re.escape(marke) + r": Treffer=(\d+)", r.stdout or "")
                if m:
                    treffer = int(m.group(1))
            return bool(treffer)
        except Exception:
            K.log("Fenster nach vorn holen über KWin fehlgeschlagen", exc=True)
            return False
        finally:
            try:
                _kwin_aufruf(werkzeug, "/Scripting", "org.kde.kwin.Scripting.unloadScript", KWIN_NAME)
            except Exception:
                pass


def seite_nach_vorn(titel, versuche=5, pause_s=0.6):
    """1.13.0: Holt unter KDE Plasma das Browserfenster mit einer eben geöffneten Seite nach vorn. Das Fenster erscheint erst nach
    einem Moment, deshalb mehrere Versuche. Andere Desktops: False (dort entscheidet die Fensterverwaltung).
    1.13.1: auch unter Windows; verweigert Windows den Vordergrund, blinkt die Taskleiste."""
    if not IST_WINDOWS and "kde" not in os.environ.get("XDG_CURRENT_DESKTOP", "").lower():
        return False
    for _ in range(versuche):
        time.sleep(pause_s)
        if fenster_nach_vorn(titel) if IST_WINDOWS else _fenster_nach_vorn_kwin(titel, nur_titel=True):
            return True
    return False


def fenster_nach_vorn(titel=FENSTER_TITEL):
    """0.9.18: Holt das offene Programmfenster nach vorn (minimiert → wiederherstellen). True = ein Fenster
    gefunden und der Wechsel angefordert. Windows darf den Vordergrund verweigern (dann blinkt nur die
    Taskleiste) – deshalb meldet der Aufrufer bei False zusätzlich am Symbol. Unter Linux (KDE Plasma) über KWin
    (_fenster_nach_vorn_kwin), sonst False."""
    if not IST_WINDOWS:
        return _fenster_nach_vorn_kwin(titel)
    try:
        from ctypes import wintypes as W
        u = ctypes.WinDLL("user32", use_last_error=True)
        vp, i = ctypes.c_void_p, ctypes.c_int
        proto = ctypes.WINFUNCTYPE(W.BOOL, vp, W.LPARAM)
        u.EnumWindows.argtypes = [proto, W.LPARAM]
        u.EnumWindows.restype = W.BOOL
        u.IsWindowVisible.argtypes = [vp]
        u.IsWindowVisible.restype = W.BOOL
        u.IsIconic.argtypes = [vp]
        u.IsIconic.restype = W.BOOL
        u.GetWindowTextW.argtypes = [vp, ctypes.c_wchar_p, i]
        u.GetWindowTextW.restype = i
        u.GetClassNameW.argtypes = [vp, ctypes.c_wchar_p, i]
        u.GetClassNameW.restype = i
        u.ShowWindow.argtypes = [vp, i]
        u.ShowWindow.restype = W.BOOL
        u.SetForegroundWindow.argtypes = [vp]
        u.SetForegroundWindow.restype = W.BOOL
        gefunden = []
        muster = re.compile(fenster_titel_muster(titel))

        def pruefen(hwnd, _lparam):
            try:
                if not u.IsWindowVisible(hwnd):
                    return True
                t = ctypes.create_unicode_buffer(256)
                u.GetWindowTextW(hwnd, t, 256)
                if not muster.match(t.value):
                    return True
                k = ctypes.create_unicode_buffer(128)
                u.GetClassNameW(hwnd, k, 128)
                if k.value in FENSTER_KLASSEN:
                    gefunden.append(hwnd)
                    return False
            except Exception:
                pass
            return True

        u.EnumWindows(proto(pruefen), 0)
        if not gefunden:
            return False
        hwnd = gefunden[0]
        if u.IsIconic(hwnd):
            u.ShowWindow(hwnd, 9)                                    # SW_RESTORE
        return bool(u.SetForegroundWindow(hwnd))
    except Exception:
        K.log("Fenster nach vorn holen: Windows-Aufruf fehlgeschlagen", exc=True)
        return False


def icon_pfad():
    """babierlos.ico: in der EXE im entpackten Ordner (_MEIPASS), sonst neben dem Programm."""
    kand = []
    if getattr(sys, "_MEIPASS", None):
        kand.append(Path(sys._MEIPASS) / "babierlos.ico")
    kand.append(HERE / "babierlos.ico")
    for p in kand:
        if p.is_file():
            return p
    return None


def _kuerzen(text, n):
    text = str(text or "")
    return text if len(text) < n else text[:n - 2] + "…"


# ────────────────────────────────────────────────────────────────────────────
#  Symbol im Infobereich
# ────────────────────────────────────────────────────────────────────────────

class Tray:
    """Symbol im Infobereich mit eigenem Thread und eigener Nachrichtenschleife.
    Linksklick: oeffnen(); Rechtsklick: Menü (Öffnen, Handbuch, Beenden).
    0.7.0: Eine Benachrichtigung kann ein Ziel tragen (z. B. „posteingang“, „sicherung“); ein Klick auf genau diese
    Benachrichtigung ruft dann oeffnen_ziel(ziel) auf. Klick auf das Symbol selbst öffnet weiter normal.
    Windows meldet das Herunterfahren/Abmelden über ein verstecktes Fenster (WM_ENDSESSION) → sitzungsende().
    Alle Rückrufe laufen in eigenen Threads (außer sitzungsende, das Windows synchron erwartet)."""

    def __init__(self, titel, oeffnen, beenden, handbuch=None, sitzungsende=None, oeffnen_ziel=None):
        self.titel = titel
        self.cb_oeffnen = oeffnen
        self.cb_oeffnen_ziel = oeffnen_ziel     # 0.7.0: Klick auf eine Benachrichtigung mit Ziel
        self._klick_ziel = None                 # Ziel der zuletzt gezeigten Benachrichtigung (nur im Tray-Thread)
        self.cb_beenden = beenden
        self.cb_handbuch = handbuch
        self.cb_sitzungsende = sitzungsende
        self.fehler = ""
        self.hwnd = None
        self.angezeigt = False           # Symbol tatsächlich im Infobereich
        self._bereit = threading.Event()
        self._thread = None
        self._auftraege = queue.Queue()
        self._tip = titel
        self._icon = None
        self._icon_eigen = False
        self._klasse = f"BabierlosTray{os.getpid()}"
        self._hinst = None
        self._wndproc = None             # Verweis halten, sonst räumt Python den Rückruf weg → Absturz
        self._wm_taskbar = 0
        self._versuche = 0
        self._zuletzt_geoeffnet = 0.0

    # öffentliche Schnittstelle --------------------------------------------------------------
    def start(self, warte_s=5.0):
        """Startet den Thread. True = Fenster angelegt (das Symbol selbst kann noch auf den Infobereich
        warten, z. B. direkt nach dem Anmelden)."""
        if not IST_WINDOWS:
            self.fehler = "nur unter Windows"
            return False
        self._thread = threading.Thread(target=self._lauf, daemon=True, name="tray")
        self._thread.start()
        self._bereit.wait(warte_s)
        return self.hwnd is not None and not self.fehler

    def hinweis(self, titel, text, warnung=False, ziel=None):
        """Sprechblase bzw. Windows-Benachrichtigung am Symbol. `ziel` (0.7.0): wohin ein Klick auf diese
        Benachrichtigung führt (siehe oeffnen_ziel). Rückgabe: True, wenn das Symbol angezeigt wird und die
        Benachrichtigung damit erscheinen kann."""
        if not (self.hwnd and self.angezeigt):
            return False
        self._auftrag(("hinweis", titel, text, warnung, ziel))
        return True

    def tooltip(self, text):
        if text != self._tip:
            self._auftrag(("tip", text))

    def stop(self, warte_s=3.0):
        if self.hwnd and IST_WINDOWS:
            try:
                _api()["PostMessageW"](self.hwnd, WM_CLOSE, 0, 0)
            except Exception:
                pass
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(warte_s)

    # intern ----------------------------------------------------------------------------------
    def _auftrag(self, a):
        if not self.hwnd:
            return
        self._auftraege.put(a)
        try:
            _api()["PostMessageW"](self.hwnd, WM_AUFTRAG, 0, 0)
        except Exception:
            K.log("Infobereich: Auftrag nicht zustellbar", exc=True)

    def _nid(self, flags):
        a = _api()
        n = a["NOTIFYICONDATAW"]()
        n.cbSize = ctypes.sizeof(n)
        n.hWnd = self.hwnd
        n.uID = 1
        n.uFlags = flags
        n.uCallbackMessage = WM_TRAY
        n.hIcon = self._icon
        n.szTip = _kuerzen(self._tip, 128)
        return n

    def _symbol_anlegen(self):
        a = _api()
        ok = bool(a["Shell_NotifyIconW"](NIM_ADD, ctypes.byref(self._nid(NIF_MESSAGE | NIF_ICON | NIF_TIP))))
        if not ok:          # vielleicht noch vorhanden (Explorer-Neustart ohne Meldung) → ändern genügt
            ok = bool(a["Shell_NotifyIconW"](NIM_MODIFY, ctypes.byref(self._nid(NIF_MESSAGE | NIF_ICON | NIF_TIP))))
        self.angezeigt = ok
        return ok

    def _symbol_entfernen(self):
        if self.angezeigt:
            try:
                _api()["Shell_NotifyIconW"](NIM_DELETE, ctypes.byref(self._nid(0)))
            except Exception:
                pass
            self.angezeigt = False

    def _icon_laden(self):
        a = _api()
        p = icon_pfad()
        if p:
            cx, cy = a["GetSystemMetrics"](SM_CXSMICON) or 16, a["GetSystemMetrics"](SM_CYSMICON) or 16
            h = a["LoadImageW"](None, str(p), IMAGE_ICON, cx, cy, LR_LOADFROMFILE)
            if h:
                self._icon, self._icon_eigen = h, True
                return
            K.log(f"Infobereich: Symbol {p} nicht ladbar (Fehler {ctypes.get_last_error()}) – Standardsymbol")
        self._icon, self._icon_eigen = a["LoadIconW"](None, ctypes.c_void_p(IDI_APPLICATION)), False

    def _lauf(self):
        a = None
        try:
            a = _api()
            self._hinst = a["GetModuleHandleW"](None)
            self._wndproc = a["WNDPROC"](self._wndproc_sicher)
            wc = a["WNDCLASSEXW"]()
            wc.cbSize = ctypes.sizeof(wc)
            wc.lpfnWndProc = self._wndproc
            wc.hInstance = self._hinst
            wc.lpszClassName = self._klasse
            if not a["RegisterClassExW"](ctypes.byref(wc)):
                raise OSError(f"RegisterClassExW: Fehler {ctypes.get_last_error()}")
            self._wm_taskbar = a["RegisterWindowMessageW"]("TaskbarCreated")
            # verstecktes Fenster der obersten Ebene (KEIN reines Nachrichtenfenster – nur so kommen
            # WM_ENDSESSION und „TaskbarCreated“ an); es wird nie angezeigt
            self.hwnd = a["CreateWindowExW"](0, self._klasse, self.titel, 0, 0, 0, 0, 0, None, None, self._hinst, None)
            if not self.hwnd:
                raise OSError(f"CreateWindowExW: Fehler {ctypes.get_last_error()}")
            self._icon_laden()
            if not self._symbol_anlegen():
                K.log("Infobereich noch nicht bereit – Symbol wird erneut versucht")
                a["SetTimer"](self.hwnd, TIMER_ERNEUT, ERNEUT_MS, None)
            else:
                K.log("Symbol im Infobereich angelegt")
        except Exception as e:
            self.fehler = str(e) or e.__class__.__name__
            K.log(f"Infobereich nicht verfügbar: {self.fehler}", exc=True)
            self.hwnd = None
            self._bereit.set()
            return
        self._bereit.set()
        msg = a["MSG"]()
        try:
            while True:
                r = a["GetMessageW"](ctypes.byref(msg), None, 0, 0)
                if r == 0 or r == -1:
                    break
                a["TranslateMessage"](ctypes.byref(msg))
                a["DispatchMessageW"](ctypes.byref(msg))
        finally:
            self._symbol_entfernen()
            if self._icon and self._icon_eigen:
                a["DestroyIcon"](self._icon)
            a["UnregisterClassW"](self._klasse, self._hinst)
            self.hwnd = None

    def _wndproc_sicher(self, hwnd, msg, wparam, lparam):
        try:
            r = self._wndproc_inhalt(hwnd, msg, wparam, lparam)
            if r is not None:
                return r
        except Exception:
            K.log("Infobereich: Fehler bei der Verarbeitung einer Nachricht", exc=True)
        return _api()["DefWindowProcW"](hwnd, msg, wparam, lparam)

    def _wndproc_inhalt(self, hwnd, msg, wparam, lparam):
        a = _api()
        if msg == WM_TRAY:
            ereignis = lparam & 0xFFFF
            if ereignis == NIN_BALLOONUSERCLICK:
                ziel, self._klick_ziel = self._klick_ziel, None
                if ziel and self.cb_oeffnen_ziel:
                    self._oeffnen(lambda: self.cb_oeffnen_ziel(ziel))
                else:
                    self._oeffnen()
            elif ereignis == WM_LBUTTONUP:
                self._oeffnen()
            elif ereignis in (NIN_BALLOONTIMEOUT, NIN_BALLOONHIDE):
                self._klick_ziel = None
            elif ereignis in (WM_RBUTTONUP, WM_CONTEXTMENU):
                self._menue(hwnd)
            return 0
        if msg == WM_AUFTRAG:
            self._auftraege_abarbeiten()
            return 0
        if self._wm_taskbar and msg == self._wm_taskbar:      # Explorer neu gestartet → Symbol neu anlegen
            self.angezeigt = False
            if not self._symbol_anlegen():
                a["SetTimer"](hwnd, TIMER_ERNEUT, ERNEUT_MS, None)
            return 0
        if msg == WM_TIMER and wparam == TIMER_ERNEUT:
            self._versuche += 1
            if self._symbol_anlegen():
                a["KillTimer"](hwnd, TIMER_ERNEUT)
                K.log(f"Symbol im Infobereich angelegt (Versuch {self._versuche + 1})")
            elif self._versuche >= ERNEUT_MAX:
                a["KillTimer"](hwnd, TIMER_ERNEUT)
                K.log("Infobereich: Symbol ließ sich nicht anlegen – weiter über erneuten Programmstart erreichbar")
            return 0
        if msg == WM_QUERYENDSESSION:
            return 1
        if msg == WM_ENDSESSION:
            if wparam and self.cb_sitzungsende:
                self.cb_sitzungsende()        # synchron: danach beendet Windows den Prozess
            return 0
        if msg == WM_CLOSE:
            a["DestroyWindow"](hwnd)
            return 0
        if msg == WM_DESTROY:
            self._symbol_entfernen()
            a["PostQuitMessage"](0)
            return 0
        return None

    def _auftraege_abarbeiten(self):
        a = _api()
        while True:
            try:
                auf = self._auftraege.get_nowait()
            except queue.Empty:
                return
            if auf[0] == "tip":
                self._tip = auf[1]
                if self.angezeigt:
                    a["Shell_NotifyIconW"](NIM_MODIFY, ctypes.byref(self._nid(NIF_TIP)))
            elif auf[0] == "hinweis" and self.angezeigt:
                n = self._nid(NIF_INFO)
                n.szInfoTitle = _kuerzen(auf[1], 64)
                n.szInfo = _kuerzen(auf[2], 256)
                n.dwInfoFlags = NIIF_WARNING if auf[3] else NIIF_INFO
                n.uTimeoutOrVersion = 10000
                self._klick_ziel = auf[4] if len(auf) > 4 else None
                a["Shell_NotifyIconW"](NIM_MODIFY, ctypes.byref(n))

    def _im_thread(self, fn):
        if fn:
            threading.Thread(target=self._sicher, args=(fn,), daemon=True, name="tray-aktion").start()

    @staticmethod
    def _sicher(fn):
        try:
            fn()
        except Exception:
            K.log("Infobereich: Aktion fehlgeschlagen", exc=True)

    def _oeffnen(self, fn=None):
        jetzt = time.monotonic()
        if jetzt - self._zuletzt_geoeffnet < OEFFNEN_SPERRE_S:
            return
        self._zuletzt_geoeffnet = jetzt
        self._im_thread(fn or self.cb_oeffnen)

    def _menue(self, hwnd):
        a = _api()
        m = a["CreatePopupMenu"]()
        if not m:
            return
        try:
            a["AppendMenuW"](m, MF_STRING, CMD_OEFFNEN, SP.t('tray.menu_oeffnen'))
            if self.cb_handbuch:
                a["AppendMenuW"](m, MF_STRING, CMD_HANDBUCH, SP.t('in.07'))
            a["AppendMenuW"](m, MF_SEPARATOR, 0, None)
            a["AppendMenuW"](m, MF_STRING, CMD_BEENDEN, SP.t('rest.beenden_ok'))
            a["SetMenuDefaultItem"](m, CMD_OEFFNEN, 0)
            pt = a["POINT"]()
            a["GetCursorPos"](ctypes.byref(pt))
            a["SetForegroundWindow"](hwnd)          # sonst schließt sich das Menü beim Klick daneben nicht
            cmd = a["TrackPopupMenu"](m, TPM_RETURNCMD | TPM_NONOTIFY | TPM_RIGHTBUTTON | TPM_BOTTOMALIGN,
                                      pt.x, pt.y, 0, hwnd, None)
            a["PostMessageW"](hwnd, WM_NULL, 0, 0)
        finally:
            a["DestroyMenu"](m)
        if cmd == CMD_OEFFNEN:
            self._zuletzt_geoeffnet = 0.0
            self._oeffnen()
        elif cmd == CMD_HANDBUCH:
            self._im_thread(self.cb_handbuch)
        elif cmd == CMD_BEENDEN:
            self._im_thread(self.cb_beenden)
