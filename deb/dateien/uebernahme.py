# SPDX-License-Identifier: GPL-3.0-or-later
"""Übernahme einer alten Installation durch install.sh beim Start der .deb-Fassung.

Die .deb selbst fasst keinen Benutzerordner an. Erst hier, als angemeldeter Benutzer und nach seinem Ja,
werden alter Programmordner, alte Python-Umgebung und alter Menüeintrag entfernt und der Autostart umgestellt.
Dokumente, Einstellungen, Index, Protokoll und Browser-Profil bleiben unberührt.
Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

NEU_START = "/usr/lib/babierlos/start_babierlos.sh"
MERKER = "alte_installation_behalten"
SCHALTER = "--alte-installation-entfernen"


class Alt:
    """Eine Altinstallation durch install.sh: „Babierlos“ oder, bis 1.8.1, „Babierlos-BL“."""
    def __init__(self, daten_basis, konfig, name, skript):
        datei = name.lower() + ".desktop"
        self.daten = daten_basis / name
        self.skript = skript
        self.programm = self.daten / "programm"
        self.venv = self.daten / "venv"
        self.menue = daten_basis / "applications" / datei
        self.autostart = konfig / "autostart" / datei
        self.instanz = self.daten / "instance.json"


class Orte(Alt):
    def __init__(self, env=None):
        env = os.environ if env is None else env
        heim = Path(env.get("HOME") or Path.home())
        daten_basis = Path(env.get("XDG_DATA_HOME") or heim / ".local" / "share")
        konfig = Path(env.get("XDG_CONFIG_HOME") or heim / ".config")
        super().__init__(daten_basis, konfig, "Babierlos", "babierlos.py")
        self.bl = Alt(daten_basis, konfig, "Babierlos-BL", "babierlos_bl.py")
        self.merker = self.daten / MERKER
        self.protokoll = self.daten / "installer.log"


def deutsch(env=None):
    env = os.environ if env is None else env
    for k in ("LC_ALL", "LC_MESSAGES", "LANG"):
        if env.get(k):
            return env[k].lower().startswith("de")
    return False


def text(de, en):
    return de if deutsch() else en


def installiert(alt):
    return (alt.programm / alt.skript).is_file() and not alt.programm.is_symlink()


def alle(o):
    return [a for a in (o, o.bl) if installiert(a)]


def alt_vorhanden(o):
    return bool(alle(o))


def zeigt_auf_alt(datei, o):
    """True nur, wenn eine Exec-Zeile der .desktop-Datei in den alten Programmordner führt."""
    try:
        zeilen = datei.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return False
    ziel = str(o.programm) + os.sep
    return any(z.startswith("Exec=") and ziel in z for z in zeilen)


def zu_entfernen(o):
    liste = []
    for alt in alle(o):
        liste.append(alt.programm)
        if (alt.venv / "pyvenv.cfg").is_file() and not alt.venv.is_symlink():
            liste.append(alt.venv)
        if zeigt_auf_alt(alt.menue, alt):
            liste.append(alt.menue)
    return liste


def alte_prozesse(alt, proc=Path("/proc")):
    """PIDs, deren Befehlszeile das Skript aus dem alten Programmordner ausführt."""
    skript = str(alt.programm / alt.skript)
    treffer = []
    for p in proc.iterdir():
        if not p.name.isdigit() or int(p.name) == os.getpid():
            continue
        try:
            args = (p / "cmdline").read_bytes().split(b"\0")
            ordner = os.readlink(p / "cwd")
        except OSError:
            continue
        for a in (x.decode("utf-8", "replace") for x in args[1:]):
            # das Startskript startet das Programm relativ, nach einem cd in den Programmordner
            if a == skript or (a == alt.skript and ordner == str(alt.programm)):
                treffer.append(int(p.name))
                break
    return treffer


def beende_alte(o, warten=8.0, proc=Path("/proc")):
    """Alle alten Fassungen beenden. True, wenn keine mehr läuft."""
    ergebnis = [beende_eine(a, warten, proc) for a in alle(o)]
    return all(ergebnis)


def beende_eine(o, warten, proc):
    """Alte Fassung beenden: erst höflich über /api/quit, dann SIGTERM. True, wenn keine mehr läuft."""
    pids = alte_prozesse(o, proc)
    if not pids:
        return True
    try:
        info = json.loads(o.instanz.read_text(encoding="utf-8"))
        if int(info["pid"]) in pids:
            req = urllib.request.Request(f"http://127.0.0.1:{int(info['port'])}/api/quit", data=b"{}", method="POST",
                                         headers={"X-BB-Token": info["token"], "Content-Type": "application/json"})
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(req, timeout=3):
                pass
    except (OSError, ValueError, KeyError, TypeError):
        pass
    ende = time.monotonic() + warten
    while time.monotonic() < ende and alte_prozesse(o, proc):
        time.sleep(0.25)
    for pid in alte_prozesse(o, proc):
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    ende = time.monotonic() + 3
    while time.monotonic() < ende and alte_prozesse(o, proc):
        time.sleep(0.25)
    return not alte_prozesse(o, proc)


def autostart_bl(o, neu=NEU_START):
    """Autostart von Babierlos-BL: zum neuen Namen umziehen; gibt es dort schon einen, nur den alten entfernen."""
    if not zeigt_auf_alt(o.bl.autostart, o.bl):
        return
    if not o.autostart.exists():
        ziel = str(o.bl.programm) + os.sep
        out = []
        for z in o.bl.autostart.read_text(encoding="utf-8", errors="replace").splitlines():
            if z.startswith("Exec=") and ziel in z:
                z = f'Exec="{neu}" --tray'
            elif z.startswith("Name="):
                z = "Name=Babierlos"
            elif z.startswith(("Path=", "Icon=")) and ziel in z + os.sep:
                continue
            out.append(z)
        o.autostart.parent.mkdir(parents=True, exist_ok=True)
        o.autostart.write_text("\n".join(out) + "\n", encoding="utf-8")
    o.bl.autostart.unlink()


def autostart_umstellen(o, neu=NEU_START):
    """Nur die Exec-Zeile ersetzen, die in den alten Ordner führt; alles andere (z. B. Hidden=true) bleibt."""
    if not zeigt_auf_alt(o.autostart, o):
        return False
    zeilen = o.autostart.read_text(encoding="utf-8", errors="replace").splitlines()
    ziel = str(o.programm) + os.sep
    out = []
    for z in zeilen:
        if z.startswith("Exec=") and ziel in z:
            z = f'Exec="{neu}" --tray'
        elif z.startswith(("Path=", "Icon=")) and ziel in z + os.sep:
            continue
        out.append(z)
    tmp = o.autostart.with_suffix(".neu")
    tmp.write_text("\n".join(out) + "\n", encoding="utf-8")
    os.replace(tmp, o.autostart)
    return True


def protokoll(o, zeile):
    try:
        o.daten.mkdir(parents=True, exist_ok=True)
        with o.protokoll.open("a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%F %T')} {zeile}\n")
    except OSError:
        pass


def uebernehmen(o, proc=Path("/proc")):
    """Führt die Übernahme aus. Rückgabe: (erfolg, meldung)."""
    if not beende_alte(o, proc=proc):
        return False, text("Die alte Fassung läuft noch und ließ sich nicht beenden. Es wurde nichts entfernt. "
                           "Bitte beenden Sie sie über das Symbol im Infobereich und starten Sie Babierlos erneut.",
                           "The old version is still running and could not be stopped. Nothing was removed. "
                           "Please quit it from the system tray and start Babierlos again.")
    liste = zu_entfernen(o)
    try:
        autostart_umstellen(o)
        autostart_bl(o)
        for p in liste:
            if p.is_dir() and not p.is_symlink():
                shutil.rmtree(p)
            else:
                p.unlink()
            protokoll(o, f"Übernahme durch das Systempaket: entfernt {p}")
    except OSError as e:
        protokoll(o, f"Übernahme abgebrochen: {e}")
        return False, text(f"Die alte Installation ließ sich nicht vollständig entfernen: {e}",
                           f"The old installation could not be removed completely: {e}")
    o.merker.unlink(missing_ok=True)
    for kb in ("kbuildsycoca6", "kbuildsycoca5"):
        if shutil.which(kb):
            subprocess.run([kb, "--noincremental"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            break
    return True, text("Fertig. Die alte Installation ist entfernt. Ihre Dokumente und Einstellungen sind unverändert.",
                      "Done. The old installation has been removed. Your documents and settings are unchanged.")


def dialogprogramm(env=None):
    env = os.environ if env is None else env
    if not (env.get("DISPLAY") or env.get("WAYLAND_DISPLAY")):
        return ""
    kde = "KDE" in env.get("XDG_CURRENT_DESKTOP", "").upper()
    for p in (("kdialog", "zenity") if kde else ("zenity", "kdialog")):
        if shutil.which(p, path=env.get("PATH")):
            return p
    return ""


def fragen(o, ausfuehren=subprocess.run):
    """Rückgabe: "ja", "nein" (merken) oder "spaeter"."""
    liste = "\n".join(f"• {p}" for p in zu_entfernen(o))
    frage = text(
        "Sie haben Babierlos früher mit install.sh eingerichtet. Soll diese Fassung die alte ablösen?\n\n"
        f"Entfernt wird nur das alte Programm:\n{liste}\n\n"
        "Ihre Dokumente und Einstellungen bleiben. „Beim Anmelden starten“ wird auf die neue Fassung umgestellt. "
        "Eine noch laufende alte Fassung wird beendet.",
        "You installed Babierlos earlier with install.sh. Should this version replace it?\n\n"
        f"Only the old program is removed:\n{liste}\n\n"
        "Your documents and settings stay. “Start at login” is switched to the new version. "
        "A running old version will be closed.")
    ja, nein, spaeter = text("Ablösen", "Replace"), text("Alte behalten", "Keep old one"), text("Später", "Later")
    if installiert(o.bl):
        frage += text("\n\n„Babierlos-BL“ ist der frühere Name des Programms. Zeigt die neue Fassung Ihre Dokumente nicht, "
                      "wählen Sie den bisherigen Ordner unter Einstellungen → Dokumentenordner.",
                      "\n\n“Babierlos-BL” is the former name of the program. If the new version does not show your "
                      "documents, choose your previous folder under Settings → Document folder.")
    art = dialogprogramm()
    if art == "kdialog":
        rc = ausfuehren(["kdialog", "--title", "Babierlos", "--yes-label", ja, "--no-label", nein,
                         "--cancel-label", spaeter, "--yesnocancel", frage], check=False).returncode
        return {0: "ja", 1: "nein"}.get(rc, "spaeter")
    if art == "zenity":
        r = ausfuehren(["zenity", "--question", "--no-markup", "--title", "Babierlos", "--width", "560", "--text", frage,
                        "--ok-label", ja, "--cancel-label", spaeter, "--extra-button", nein],
                       check=False, capture_output=True, text=True)
        if r.returncode == 0:
            return "ja"
        return "nein" if (r.stdout or "").strip() == nein else "spaeter"
    print(text("Babierlos: Eine ältere Installation (install.sh) ist noch vorhanden. Ablösen mit: babierlos " + SCHALTER,
               "Babierlos: an older installation (install.sh) is still present. Replace it with: babierlos " + SCHALTER),
          file=sys.stderr)
    return "spaeter"


def melden(meldung, fehler=False):
    art = dialogprogramm()
    if art == "kdialog":
        subprocess.run(["kdialog", "--title", "Babierlos", "--error" if fehler else "--msgbox", meldung], check=False)
    elif art == "zenity":
        subprocess.run(["zenity", "--error" if fehler else "--info", "--no-markup", "--title", "Babierlos",
                        "--width", "520", "--text", meldung], check=False)
    print(meldung, file=sys.stderr)


def main(argv=None, o=None):
    argv = sys.argv[1:] if argv is None else argv
    o = o or Orte()
    ausdruecklich = SCHALTER in argv
    if not alt_vorhanden(o):
        if ausdruecklich:
            print(text("Keine alte Installation gefunden.", "No old installation found."))
        return 0
    if not ausdruecklich:
        if o.merker.exists() or any(a in argv for a in ("--version", "--pakete", "--check", "--help", "-h")):
            return 0
        antwort = fragen(o)
        if antwort == "nein":
            o.daten.mkdir(parents=True, exist_ok=True)
            o.merker.write_text("Nicht mehr fragen. Ablösen: babierlos " + SCHALTER + "\n", encoding="utf-8")
            melden(text("Die alte Fassung bleibt. Sie können sie später ablösen mit: babierlos " + SCHALTER,
                        "The old version is kept. You can replace it later with: babierlos " + SCHALTER))
        if antwort != "ja":
            return 0
    erfolg, meldung = uebernehmen(o)
    melden(meldung, fehler=not erfolg)
    return 0 if erfolg else 1


if __name__ == "__main__":
    sys.exit(main())
