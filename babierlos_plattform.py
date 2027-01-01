# Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
# Copyright 2026 – Nutzung auf eigene Gefahr, keine Haftung
# SPDX-License-Identifier: GPL-3.0-or-later
"""Babierlos – Plattformschicht (ab 1.4.0): Datei, Ordner und Fundort im Standardprogramm bzw. Dateimanager öffnen.

Windows: `os.startfile`; ab 1.14.0 gibt das Programm vorher das Recht weiter, ein Fenster nach vorn zu holen (`vordergrund_erlauben`). Linux: `xdg-open`, ersatzweise `gio open`. Gibt es dort keins von beiden,
bleibt `oeffnen_moeglich()` falsch und das Programm zeigt die bisherige Meldung mit dem Pfad. macOS ist nicht vorgesehen.
Die Aufrufer prüfen Pfad und Dateityp selbst; hier wird nie ein Pfad aus einer Anfrage übernommen."""

import ctypes
import os
import subprocess
import sys

import babierlos_kern as K
import babierlos_sprache as SP


WARTE_S = 2.0       # so lange wartet `oeffnen` unter Linux auf einen sofortigen Fehler des Öffnungsprogramms


def _linux_opener():
    """Liste (Programm, Vorargumente) oder None. Nur Programme aus den absoluten PATH-Ordnern (nie der aktuelle Ordner)."""
    for name, vor in (("xdg-open", []), ("gio", ["open"])):
        p = K.programm_suchen(name)
        if p:
            return [p, *vor]
    return None


def oeffnen_moeglich():
    """Kann das Programm Dateien/Ordner im Standardprogramm öffnen?"""
    return hasattr(os, "startfile") or _linux_opener() is not None


def vordergrund_erlauben():
    """1.14.0 (Windows): Das gleich geöffnete Programm darf sein Fenster nach vorn holen. True, wenn Windows zustimmt.
    Babierlos läuft im Hintergrund (vorn liegt der Browser), deshalb verweigert Windows den Vordergrund auch dem Programm, das
    Babierlos öffnet: Läuft Edge schon, blinkte es nur in der Taskleiste. Windows lässt den zu, der die letzte Eingabe gesendet
    hat; dafür genügt ein leeres Mausereignis (keine Bewegung, keine Taste). Gemessen unter Windows 11 mit Edge am 31.12.2026:
    ohne 0 von 2, nur mit AllowSetForegroundWindow 0 von 2, mit leerer Eingabe davor 2 von 2."""
    if sys.platform != "win32":
        return False
    try:
        return _vordergrund_windows(ctypes.WinDLL("user32", use_last_error=True))
    except Exception:                               # noqa: BLE001 – die Datei öffnet sich auch ohne, nur vielleicht im Hintergrund
        K.log("Vordergrund weitergeben fehlgeschlagen", exc=True)
        return False


class _Maus(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("mouseData", ctypes.c_ulong), ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong), ("dwExtraInfo", ctypes.c_size_t)]


class _Eingabe(ctypes.Structure):                   # INPUT; das Mausereignis ist das größte Glied der Union, die Größe stimmt also
    _fields_ = [("type", ctypes.c_ulong), ("mi", _Maus)]


def _vordergrund_windows(u):
    u.SendInput.argtypes = [ctypes.c_uint, ctypes.POINTER(_Eingabe), ctypes.c_int]
    u.SendInput.restype = ctypes.c_uint
    u.AllowSetForegroundWindow.argtypes = [ctypes.c_ulong]
    u.AllowSetForegroundWindow.restype = ctypes.c_int
    leer = _Eingabe()                               # type 0 = Maus, alle Werte 0
    u.SendInput(1, ctypes.byref(leer), ctypes.sizeof(_Eingabe))
    return bool(u.AllowSetForegroundWindow(0xFFFFFFFF))       # ASFW_ANY


def oeffnen(pfad):
    """Öffnet Datei oder Ordner im Standardprogramm. OSError, wenn das nicht geht (Aufrufer übersetzt in eine Meldung)."""
    if hasattr(os, "startfile"):
        vordergrund_erlauben()
        os.startfile(str(pfad))             # noqa: S606 (Aufrufer prüft: nur eigene Dateien/feste Ordner)
        return
    cmd = _linux_opener()
    if not cmd:
        raise OSError(SP.t('pf.kein_programm'))
    proc = subprocess.Popen([*cmd, str(pfad)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,   # nosec B603
                            start_new_session=True)
    try:
        rc = proc.wait(timeout=WARTE_S)         # xdg-open meldet Fehler (kein Programm, keine Oberfläche) meist sofort
    except subprocess.TimeoutExpired:
        return                                  # läuft noch = das Programm hat sich geöffnet bzw. wird gerade gestartet
    if rc != 0:
        raise OSError(SP.t('pf.fehlercode', b=os.path.basename(cmd[0]), rc=rc))


def hinweis_ohne_oeffnen():
    """Beginn der Fehlermeldung, wenn nichts zum Öffnen da ist (je System)."""
    return SP.t('pf.hinweis_linux') if os.name != "nt" else SP.t('pf.nur_windows')
