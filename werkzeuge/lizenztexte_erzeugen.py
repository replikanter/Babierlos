# -*- coding: utf-8 -*-
# Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
# Copyright 2027 – Nutzung auf eigene Gefahr, keine Haftung
# SPDX-License-Identifier: GPL-3.0-or-later
"""Stellt die vollständigen Lizenztexte der eingebauten Fremdbestandteile zusammen (THIRD-PARTY-LICENSES.txt).

Zwei Wege:
- Beim Bau der EXE ruft die .spec-Datei `schreiben` mit den wirklich eingebauten Modulen auf. Die EXE bekommt so die Texte
  genau der Pakete und Fassungen, die in ihr stecken.
- Von Hand (Debian) entsteht die Datei für Quelltext und .deb:  python3 werkzeuge/lizenztexte_erzeugen.py
  Neu erzeugen, wenn ein Paket dazukommt oder seine Lizenz ändert.
"""
import re
import sys
from collections.abc import Iterable
from importlib import metadata
from pathlib import Path

HIER = Path(__file__).resolve().parent
PAKETE = ("certifi", "cffi", "cryptography", "jeepney", "pi-heif", "pillow", "pycparser", "pypdf", "pypdfium2")
NICHT = ("/android/", "/pbin_musl/", "/cibw_musl/", "/v8_xfa/")      # betrifft andere Bauarten von pypdfium2
ZUSATZ = (("libheif, libde265 (in pi-heif): GNU Lesser General Public License 3.0 (ergänzt die GPL-3.0, Datei LICENSE)", "LGPL-3.0.txt"),
          ("libgcc, libstdc++ (in pi-heif): GPL-3.0 mit GCC Runtime Library Exception", "GCC-Laufzeit.txt"),
          ("libwinpthread (in pi-heif unter Windows)", "winpthreads.txt"))


def teil(titel: str, text: str) -> str:
    return f"{'=' * 78}\n{titel}\n{'=' * 78}\n\n" + "\n".join(z.rstrip() for z in text.strip().splitlines()) + "\n\n"


def pakete_aus(module: Iterable[str]) -> list[str]:
    """Namen der Pakete, zu denen die eingebauten Module und Dateien gehören (PyInstaller-Namen: a.b.c, a/b, a\\b)."""
    zuordnung = metadata.packages_distributions()
    oberste = {re.split(r"[./\\]", m, maxsplit=1)[0] for m in module}
    return sorted({d for o in oberste for d in zuordnung.get(o, [])}, key=str.lower)


def python_lizenz() -> Path:
    """Lizenzdatei des laufenden Python; unter Windows nennt sie auch libffi, OpenSSL und die Microsoft-Laufzeit."""
    fassung = f"python{sys.version_info[0]}.{sys.version_info[1]}"
    for p in (Path(sys.base_prefix) / "LICENSE.txt", Path(sys.base_prefix) / "lib" / fassung / "LICENSE.txt"):
        if p.is_file():
            return p
    raise SystemExit("Lizenzdatei von Python nicht gefunden (LICENSE.txt im Python-Ordner).")


def schreiben(ziel: Path, pakete: Iterable[str]) -> None:
    aus = ["Babierlos – vollständige Lizenztexte der eingebauten Fremdbestandteile\n"
           "Full license texts of the bundled third-party components\n\n"
           "Übersicht und Herkunft: THIRD-PARTY-NOTICES.txt\n\n"]
    for name in pakete:
        d = metadata.distribution(name)
        dateien = sorted(f.as_posix() for f in d.files or []
                         if ".dist-info/" in f.as_posix() and not any(x in f.as_posix() for x in NICHT)
                         and ("/licenses/" in f.as_posix() or re.match(r"(?i)(licen[cs]e|copying|notice)", f.name)))
        if not dateien:
            laut = d.metadata.get("License-Expression") or d.metadata.get("License") or "unbekannt"
            print(f"ACHTUNG: {name} bringt keine Lizenzdatei mit (laut Metadaten: {laut}).")
            aus.append(teil(f"{name} {d.version}", f"Das Paket bringt keine Lizenzdatei mit. Lizenz laut Metadaten: {laut}"))
        for f in dateien:
            text = Path(str(d.locate_file(f))).read_text(encoding="utf-8", errors="replace")
            aus.append(teil(f"{name} {d.version}: {f.split('.dist-info/', 1)[1].removeprefix('licenses/')}", text))
    aus += [teil(titel, (HIER / "lizenztexte" / datei).read_text(encoding="utf-8")) for titel, datei in ZUSATZ]
    aus.append(teil(f"Python {sys.version.split()[0]}", python_lizenz().read_text(encoding="utf-8", errors="replace")))
    ziel.write_text("".join(aus), encoding="utf-8", newline="\n")
    print(f"{ziel.name}: {ziel.stat().st_size} Byte, Pakete: {', '.join(pakete)}")


if __name__ == "__main__":
    schreiben(HIER.parent / "THIRD-PARTY-LICENSES.txt", PAKETE)
