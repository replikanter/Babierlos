# -*- coding: utf-8 -*-
# Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
# Copyright 2026 – Nutzung auf eigene Gefahr, keine Haftung
# SPDX-License-Identifier: GPL-3.0-or-later
"""Legt ein dunkles Band (Gurt) um den Dokumentenstapel: icon_basis.png -> icon_quelle.png.
Benoetigt Pillow, numpy und opencv-python (nur zum Neuerzeugen der Quelle; icon_erzeugen.py braucht nur Pillow)."""
import math
from pathlib import Path
import numpy as np
import cv2
from PIL import Image

HERE = Path(__file__).resolve().parent
SS = 3                                    # Ueberabtastung fuer glatte Kanten
V_POS = 0.80                              # Lage des Bandes entlang der vorderen Karte (0 = oben, 1 = unten)
BAND, OUT = 74, 11                        # Bandbreite, Konturstaerke (in 1024-px-Einheiten)
SL, SL_D, SL_L = (52, 72, 98), (20, 32, 50), (112, 136, 164)   # Band, Kontur, feine Linien

base = Image.open(HERE / "icon_basis.png").convert("RGBA")
W0 = base.width
rgba = np.array(base.resize((W0 * SS, W0 * SS), Image.Resampling.LANCZOS))
H, W = rgba.shape[:2]
alpha = rgba[:, :, 3]

# vordere Karte (hellblaue Flaeche) -> Mitte, Winkel, Groesse
rgb = rgba[:, :, :3].astype(int)
fill = (np.abs(rgb - np.array((189, 238, 255))).sum(axis=2) < 40) & (alpha > 200)
n, lab, stats, _ = cv2.connectedComponentsWithStats(fill.astype(np.uint8), connectivity=8)
k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
cnt = max(cv2.findContours((lab == k).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)
(cx, cy), (rw, rh), ang = cv2.minAreaRect(cnt)
if rw > rh:
    rw, rh = rh, rw
    ang += 90
th = math.radians(ang)
vx, vy = -math.sin(th), math.cos(th)
if vy < 0:
    vx, vy = -vx, -vy
bx, by = cx + vx * (V_POS - 0.5) * rh, cy + vy * (V_POS - 0.5) * rh

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
v = (xx - bx) * vx + (yy - by) * vy
ov = cv2.dilate((alpha > 8).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * 3 * SS + 1,) * 2)).astype(bool)
band = (np.abs(v) <= BAND * SS / 2) & ov
inner = cv2.erode(band.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * OUT * SS + 1,) * 2)).astype(bool)
out = rgba.copy()
out[band] = (*SL_D, 255)
out[inner] = (*SL, 255)
for off in (-0.26, 0.26):                 # feine helle Linien (Gurtband)
    out[(np.abs(v - off * BAND * SS) <= 1.6 * SS) & inner] = (*SL_L, 255)

Image.fromarray(out).resize((W0, W0), Image.Resampling.LANCZOS).save(HERE / "icon_quelle.png")
print("ok")
