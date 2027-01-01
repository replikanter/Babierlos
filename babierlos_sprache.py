# -*- coding: utf-8 -*-
# Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
# Copyright 2026 – Nutzung auf eigene Gefahr, keine Haftung
# SPDX-License-Identifier: GPL-3.0-or-later
"""Sprachdateien (Entwurf zu 1.4.0, Teil B) - nur Anzeigetexte, nie gespeicherte Werte.

Zwei getrennte Sprachen (Entscheidung des Nutzers, 08.12.2026):
- Sprache der OBERFLAECHE: frei waehlbar (Einstellung "system", "de", "en"), wirkt nach dem Neustart.
- Sprache des ORDNERS (Typen, Themen, Standardfelder, Herkunft ...): wird beim Anlegen des Dokumentenordners
  gewaehlt und danach nie geaendert; ohne Vermerk in konfig gilt "de". Die Werte dafuer stehen in dieser Datei unter
  "ordner.*" und werden nur beim Anlegen in den Ordner geschrieben, nie beim Anzeigen uebersetzt.

Sprachdatei = flaches JSON "schluessel": "text" unter sprachen/<code>.json. Deutsch ist die Referenz.
Platzhalter: {name} wird durch ein Argument ersetzt, {@begriff.xyz} durch den Begriff derselben Sprache (so steht
jeder Begriff nur einmal). Mehrzahl: Schluessel mit Endung .eins und .viele, Aufruf t_n(schluessel, n).
"""
from __future__ import annotations

import contextlib
import json
import locale
import os
import re
from pathlib import Path

REFERENZ = "de"
SPRACHEN = ("de", "en")
SCHLUESSEL_RE = re.compile(r"^[a-z0-9_]+(\.[a-z0-9_]+)+$")
_ARG_RE = re.compile(r"\{([a-z_][a-z0-9_]*)\}")
_REF_RE = re.compile(r"\{@([a-z0-9_]+(?:\.[a-z0-9_]+)+)\}")
_TIEFE_MAX = 5

_cache: dict[str, dict[str, str]] = {}
_aktiv = REFERENZ


def sprachordner() -> Path:
    try:
        import babierlos_kern as K
        return Path(K.resource_dir()) / "sprachen"
    except Exception:                                   # noqa: BLE001 - Rückfall: neben dieser Datei
        return Path(__file__).resolve().parent / "sprachen"


def lade(code: str, ordner: Path | None = None) -> dict[str, str]:
    """Liest sprachen/<code>.json. ValueError bei unbekanntem Code, Lesefehler oder falschem Aufbau."""
    if code not in SPRACHEN:
        raise ValueError(f"unbekannte Sprache: {code!r}")
    if ordner is None and code in _cache:
        return _cache[code]
    p = (ordner or sprachordner()) / f"{code}.json"
    try:
        daten = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ValueError(f"Sprachdatei {p.name} nicht lesbar: {e}") from e
    if not isinstance(daten, dict):
        raise ValueError(f"Sprachdatei {p.name}: kein Objekt")  # noqa: TRY004 - Aufrufer fangen ValueError
    if ordner is None:
        _cache[code] = daten
    return daten


def system_sprache() -> str:
    """„de“, wenn das System Deutsch eingestellt hat, sonst „en“ (seit 1.5.0 fällt alles andere auf Englisch zurück;
    „de“ nur, wenn gar nichts zu erkennen ist)."""
    kandidaten = [os.environ.get(k, "") for k in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG")]
    with contextlib.suppress(ValueError, TypeError):
        kandidaten.append(locale.getlocale()[0] or "")
    if os.name == "nt":
        try:
            import ctypes
            puffer = ctypes.create_unicode_buffer(85)
            if ctypes.windll.kernel32.GetUserDefaultLocaleName(puffer, 85):    # type: ignore[attr-defined]
                kandidaten.insert(0, puffer.value)
        except Exception:                                                       # noqa: BLE001
            pass
    for k in kandidaten:
        k = (k or "").strip().lower()
        if k:
            return "de" if k.startswith("de") else "en"
    return REFERENZ


def sprache_aufloesen(einstellung: str | None) -> str:
    """Einstellung „system“/„de“/„en“ (leer = system) -> Sprachcode."""
    e = (einstellung or "system").strip().lower()
    if e in SPRACHEN:
        return e
    return system_sprache()


def setze_sprache(code: str) -> None:
    global _aktiv
    if code not in SPRACHEN:
        raise ValueError(f"unbekannte Sprache: {code!r}")
    _aktiv = code


def aktive_sprache() -> str:
    return _aktiv


def _roh(schluessel: str, code: str) -> str | None:
    try:
        v = lade(code).get(schluessel)
    except ValueError:
        return None
    return v if isinstance(v, str) else None


def _einsetzen(text: str, code: str, args: dict, tiefe: int = 0) -> str:
    if tiefe > _TIEFE_MAX:
        return text

    def ref(m):
        r = _roh(m.group(1), code)
        if r is None and code != REFERENZ:
            r = _roh(m.group(1), REFERENZ)
        return _einsetzen(r, code, args, tiefe + 1) if r is not None else m.group(0)

    text = _REF_RE.sub(ref, text)
    return _ARG_RE.sub(lambda m: str(args[m.group(1)]) if m.group(1) in args else m.group(0), text)


def t_in(code: str, schluessel: str, /, **args) -> str:
    """Text in einer bestimmten Sprache (z. B. der Ordnersprache für Werte, die im Ordner gespeichert werden).
    Unbekannter Code oder fehlender Text: Deutsch; fehlt auch das, der Schlüssel selbst."""
    if code not in SPRACHEN:
        code = REFERENZ
    roh = _roh(schluessel, code)
    if roh is None and code != REFERENZ:
        code, roh = REFERENZ, _roh(schluessel, REFERENZ)
    if roh is None:
        return schluessel
    return _einsetzen(roh, code, args)


def t(schluessel: str, /, **args) -> str:
    """Text in der aktiven Sprache; fehlt er, in Deutsch; fehlt auch das, der Schlüssel selbst (sichtbarer Fehler)."""
    return t_in(_aktiv, schluessel, **args)


def t_n(schluessel: str, n: int, /, **args) -> str:
    """Mehrzahl: Schlüssel.eins bei n == 1, sonst Schlüssel.viele; {n} steht immer zur Verfügung."""
    return t(f"{schluessel}.{'eins' if n == 1 else 'viele'}", n=n, **args)


def t_n_in(code: str, schluessel: str, n: int, /, **args) -> str:
    """Wie t_n, aber in einer bestimmten Sprache (siehe t_in)."""
    return t_in(code, f"{schluessel}.{'eins' if n == 1 else 'viele'}", n=n, **args)


# ── Datums- und Zahlenformate (nur Anzeige, folgt der Oberflächensprache) ─────────────────────────────────────
# Deutsch: 15.10.2026, 15.10.2026 07:50, 1.234,56 €. Englisch: 15 Oct 2026 (bewusst nie 03/04/2026 – Briten und Amerikaner
# lesen das verschieden), 15 Oct 2026 07:50, €1,234.56. Gespeichert wird nie in diesen Formen (Datum ISO, Beträge als Zahl).
MONATE_EN = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


# 1.6.0: Formatwahl und Standardwährung gelten je PROGRAMM (Einstellungen → Darstellung), nicht je Ordner. Ohne Wahl folgt das
# Format der Oberfläche (de → de, sonst en-GB; en-US nur auf Wahl). Ein ausdrücklich übergebener Sprachcode (code="en", so
# schreibt der Ordner seine Dateien) bleibt, wie er war: Ordnerdateien hängen nicht vom Programmformat ab.
FORMATE = ("de", "en-GB", "en-US")
MONATE_EN_LANG = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                  "November", "December")
# code: (Anzeige-Symbol, Erkennungsmuster im Text, regulärer Ausdruck ohne Gruppen). Unbekanntes wird nie vorgeschlagen.
WAEHRUNGEN = {
    "EUR": ("€", r"€|eur(?:o)?\b"),
    "USD": ("$", r"us\s?\$|\$|usd\b|us[- ]dollars?\b|dollars?\b"),
    "GBP": ("£", r"£|gbp\b|pounds?\b"),
    "CHF": ("CHF", r"chf\b|sfr?\b"),
    "CAD": ("C$", r"c\s?\$|cad\b|can\.?\s?dollars?\b"),
    "AUD": ("A$", r"a\s?\$|aud\b|aus\.?\s?dollars?\b"),
    "SEK": ("kr", r"sek\b|kr\b"),
    "NOK": ("kr", r"nok\b|kr\b"),
    "DKK": ("kr", r"dkk\b|kr\b"),
    "PLN": ("zł", r"zł|zl\b|pln\b"),
    "CZK": ("Kč", r"kč|czk\b"),
}
_format_wahl = ""            # "" = folgt der Oberfläche
_waehrung = "EUR"


def setze_format(einstellung: str | None) -> None:
    """"" (folgt der Oberfläche) oder eines von FORMATE; ungültig → ValueError."""
    global _format_wahl
    if einstellung in (None, ""):
        _format_wahl = ""
    elif einstellung in FORMATE:
        _format_wahl = einstellung
    else:
        raise ValueError(f"unknown format: {einstellung!r}")


def format_aufloesen(einstellung: str | None, oberflaeche: str) -> str:
    """Wirksames Format: die Wahl, sonst de bei deutscher, sonst en-GB bei jeder anderen Oberfläche."""
    return einstellung if einstellung in FORMATE else ("de" if oberflaeche == "de" else "en-GB")


def aktives_format() -> str:
    return format_aufloesen(_format_wahl, _aktiv)


def setze_waehrung(code: str | None) -> None:
    """Standardwährung des Programms (ISO-Code aus WAEHRUNGEN); leer = EUR; ungültig → ValueError."""
    global _waehrung
    if code in (None, ""):
        _waehrung = "EUR"
    elif code in WAEHRUNGEN:
        _waehrung = code
    else:
        raise ValueError(f"unknown currency: {code!r}")


def aktive_waehrung() -> str:
    return _waehrung


def datum_anzeige(d, code: str | None = None) -> str:
    """date/datetime -> Anzeigeform (leer bei None). Ohne code: Programmformat (de 15.10.2026, en-GB 15 Oct 2026,
    en-US Oct 15, 2026 – nie 03/04/2026, das lesen Briten und Amerikaner verschieden). Mit code ("de"/"en"): wie bisher."""
    if d is None:
        return ""
    if code is None:
        fmt = aktives_format()
        if fmt == "en-US":
            return f"{MONATE_EN[d.month - 1]} {d.day}, {d.year:04d}"
        code = "en" if fmt == "en-GB" else "de"
    if code == "en":
        return f"{d.day:02d} {MONATE_EN[d.month - 1]} {d.year:04d}"
    return f"{d.day:02d}.{d.month:02d}.{d.year:04d}"


def datum_zeit_anzeige(dt, code: str | None = None) -> str:
    """datetime -> Datum und Uhrzeit (24 Stunden, ohne Sekunden)."""
    if dt is None:
        return ""
    return f"{datum_anzeige(dt, code)} {dt.hour:02d}:{dt.minute:02d}"


def datum_eingabe_anzeige(d, fmt: str | None = None) -> str:
    """Datum für ein Eingabefeld, rein numerisch: de 15.10.2026, en-GB 15/10/2026, en-US 10/15/2026."""
    if d is None:
        return ""
    fmt = fmt or aktives_format()
    if fmt == "en-US":
        return f"{d.month:02d}/{d.day:02d}/{d.year:04d}"
    if fmt == "en-GB":
        return f"{d.day:02d}/{d.month:02d}/{d.year:04d}"
    return f"{d.day:02d}.{d.month:02d}.{d.year:04d}"


def betrag_anzeige(x: float, code: str | None = None, waehrung: str | None = None) -> str:
    """Betrag mit zwei Nachkommastellen. Ohne code: Programmformat und Standardwährung (de „1.234,56 €“, en „€1,234.56“,
    bei Buchstaben-Symbol „CHF 1,234.56“ bzw. „1.234,56 CHF“). Mit code ("de"/"en"): wie bisher, Euro."""
    if code is None:
        englisch = aktives_format() != "de"
        waehrung = waehrung or _waehrung
    else:
        englisch = code == "en"
        waehrung = waehrung or "EUR"
    sym = WAEHRUNGEN[waehrung][0]
    neg = "-" if x < 0 else ""
    roh = f"{abs(x):,.2f}"
    if englisch:
        return f"{neg}{sym}{roh}" if sym in ("€", "$", "£") else f"{neg}{sym} {roh}"
    return neg + roh.replace(",", "X").replace(".", ",").replace("X", ".") + " " + sym


# ── Prüfung (für Tests und für ein Werkzeug vor der Auslieferung) ─────────────────────────────────────────────

def _platzhalter(text: str) -> set[str]:
    return set(_ARG_RE.findall(text)) | {"@" + r for r in _REF_RE.findall(text)}


def pruefe_paar(referenz: dict, andere: dict, name: str = "en") -> list[str]:
    """Meldungen (leer = in Ordnung): fehlende und überzählige Schlüssel, ungültige Schlüssel oder Werte,
    abweichende Platzhalter, unbekannte Begriffsverweise."""
    probleme: list[str] = []
    for label, d in (("de", referenz), (name, andere)):
        for k, v in d.items():
            if not SCHLUESSEL_RE.match(k):
                probleme.append(f"{label}: ungültiger Schlüssel {k!r}")
            if not isinstance(v, str) or not v.strip():
                probleme.append(f"{label}: leerer oder kein Text bei {k!r}")
    for k in sorted(set(referenz) - set(andere)):
        probleme.append(f"{name}: fehlt {k!r}")
    for k in sorted(set(andere) - set(referenz)):
        probleme.append(f"{name}: überzählig {k!r} (nicht in de)")
    for k in sorted(set(referenz) & set(andere)):
        a, b = referenz[k], andere[k]
        if isinstance(a, str) and isinstance(b, str) and _platzhalter(a) != _platzhalter(b):
            probleme.append(f"{name}: Platzhalter bei {k!r} weichen ab: {sorted(_platzhalter(a))} gegen {sorted(_platzhalter(b))}")
    for label, d in (("de", referenz), (name, andere)):
        for k, v in d.items():
            if isinstance(v, str):
                for r in _REF_RE.findall(v):
                    if r not in d:
                        probleme.append(f"{label}: {k!r} verweist auf unbekannten Begriff {r!r}")
    return probleme


def pruefe_alle(ordner: Path | None = None) -> list[str]:
    ref = lade(REFERENZ, ordner)
    probleme: list[str] = []
    for code in SPRACHEN:
        if code != REFERENZ:
            probleme += pruefe_paar(ref, lade(code, ordner), code)
    return probleme
