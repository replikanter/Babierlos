# -*- coding: utf-8 -*-
# Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
# Copyright 2026 – Nutzung auf eigene Gefahr, keine Haftung
# SPDX-License-Identifier: GPL-3.0-or-later
"""Erzeugt babierlos.ico, babierlos.png, web/logo.png und web/favicon.png (Babierlos).

Quelle: werkzeuge/icon_quelle.png (1024x1024, transparent, Motiv fuellt die Flaeche fast ganz aus).
Diese Quelle entsteht aus icon_basis.png (drei Dokumentkarten, freigestellt) durch werkzeuge/icon_band.py
(dunkles Band um den Stapel). icon_original.png ist die unbearbeitete Vorlage (weisser Hintergrund).
Benoetigt nur Pillow.
"""
from PIL import Image
from pathlib import Path

root = Path(__file__).resolve().parent.parent
quelle = Image.open(Path(__file__).resolve().parent / "icon_quelle.png").convert("RGBA")
assert quelle.size[0] == quelle.size[1] >= 256, "Quelle muss quadratisch und mindestens 256 px gross sein"

sizes = [16, 24, 32, 48, 64, 128, 256]
quelle.save(root / "babierlos.ico", format="ICO", sizes=[(s, s) for s in sizes])
(root / "web").mkdir(exist_ok=True)
quelle.resize((256, 256), Image.Resampling.LANCZOS).save(root / "web" / "logo.png")
quelle.resize((64, 64), Image.Resampling.LANCZOS).save(root / "web" / "favicon.png")
quelle.save(root / "babierlos.png")
print("ok")
