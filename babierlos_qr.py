# SPDX-License-Identifier: GPL-3.0-or-later
"""babierlos_qr.py - kleiner QR-Code-Erzeuger für die Handy-Übergabe (1.11.0, Stufe 2).

Nur Byte-Modus, Fehlerkorrektur M, Versionen 1 bis 10 (bis 213 Byte) - genug für eine Adresse mit Marke.
Ausgabe als Modulmatrix oder als SVG. Kein Netzwerk, keine Fremdbibliothek.
Aufbau nach ISO/IEC 18004; die Rechenwege für Format- und Versionsbits und Reed-Solomon gleichen dem "QR Code generator
library" von Project Nayuki (MIT, siehe THIRD-PARTY-NOTICES.txt, Abschnitt H). Prüfung gegen Tabellen der Norm und einen unabhängigen Erzeuger (test_babierlos_qr.py).

Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
"""

from __future__ import annotations

# Fehlerkorrektur M je Version: (Korrekturbytes je Block, Blöcke Gruppe 1, Datenbytes Gruppe 1, Blöcke Gruppe 2, Datenbytes Gruppe 2)
_M = {
    1: (10, 1, 16, 0, 0), 2: (16, 1, 28, 0, 0), 3: (26, 1, 44, 0, 0), 4: (18, 2, 32, 0, 0), 5: (24, 2, 43, 0, 0),
    6: (16, 4, 27, 0, 0), 7: (18, 4, 31, 0, 0), 8: (22, 2, 38, 2, 39), 9: (22, 3, 36, 2, 37), 10: (26, 4, 43, 1, 44),
}
_AUSRICHTUNG = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42],
                9: [6, 26, 46], 10: [6, 28, 50]}
MAX_BYTES = 213

# Galois-Körper GF(256), Polynom 0x11D
_EXP = [0] * 512
_LOG = [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _mul(a: int, b: int) -> int:
    return 0 if a == 0 or b == 0 else _EXP[_LOG[a] + _LOG[b]]


def _rs_teiler(grad: int) -> list[int]:
    p = [1]
    for i in range(grad):
        neu = [0] * (len(p) + 1)
        for j, c in enumerate(p):
            neu[j] ^= c
            neu[j + 1] ^= _mul(c, _EXP[i])
        p = neu
    return p[1:]


def _rs_rest(daten: list[int], grad: int) -> list[int]:
    teiler = _rs_teiler(grad)
    rest = [0] * grad
    for b in daten:
        faktor = b ^ rest[0]
        rest = rest[1:] + [0]
        for i, c in enumerate(teiler):
            rest[i] ^= _mul(c, faktor)
    return rest


def _formatbits(maske: int) -> int:
    """15 Bit Formatinformation für Fehlerkorrektur M (Bits 00) und die Maske 0-7."""
    daten = maske            # (00 << 3) | maske
    rest = daten
    for _ in range(10):
        rest = (rest << 1) ^ ((rest >> 9) * 0x537)
    return ((daten << 10) | rest) ^ 0x5412


def _versionsbits(version: int) -> int:
    """18 Bit Versionsinformation (ab Version 7)."""
    rest = version
    for _ in range(12):
        rest = (rest << 1) ^ ((rest >> 11) * 0x1F25)
    return (version << 12) | rest


def _version_waehlen(n: int) -> int:
    for v in range(1, 11):
        _, g1, d1, g2, d2 = _M[v]
        kapazitaet = g1 * d1 + g2 * d2
        kopf = 12 if v < 10 else 20          # 4 Bit Modus + 8/16 Bit Länge
        if (n * 8 + kopf + 7) // 8 <= kapazitaet:
            return v
    raise ValueError("text too long for a QR code (at most 213 bytes)")


def _datenwoerter(daten: bytes, version: int) -> list[int]:
    _, g1, d1, g2, d2 = _M[version]
    gesamt = (g1 * d1 + g2 * d2) * 8
    bits = "0100" + format(len(daten), "08b" if version < 10 else "016b") + "".join(format(b, "08b") for b in daten)
    bits += "0" * min(4, gesamt - len(bits))
    bits += "0" * (-len(bits) % 8)
    worte = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    fuell = (0xEC, 0x11)
    i = 0
    while len(worte) < gesamt // 8:
        worte.append(fuell[i % 2])
        i += 1
    return worte


def _verschachteln(worte: list[int], version: int) -> list[int]:
    ec, g1, d1, g2, d2 = _M[version]
    bloecke, pos = [], 0
    for anzahl, laenge in ((g1, d1), (g2, d2)):
        for _ in range(anzahl):
            bloecke.append(worte[pos:pos + laenge])
            pos += laenge
    korrektur = [_rs_rest(b, ec) for b in bloecke]
    aus = []
    for i in range(max(len(b) for b in bloecke)):
        for b in bloecke:
            if i < len(b):
                aus.append(b[i])
    for i in range(ec):
        for k in korrektur:
            aus.append(k[i])
    return aus


def _gitter(version: int):
    """Leeres Gitter mit Funktionsmustern. Rückgabe: (Module, Funktionsmaske)."""
    n = 17 + 4 * version
    mod = [[False] * n for _ in range(n)]
    fkt = [[False] * n for _ in range(n)]

    def setze(x, y, dunkel):
        mod[y][x] = dunkel
        fkt[y][x] = True

    for i in range(n):                                   # Zeitmuster
        setze(6, i, i % 2 == 0)
        setze(i, 6, i % 2 == 0)
    for (cx, cy) in ((3, 3), (n - 4, 3), (3, n - 4)):    # Suchmuster mit Trennstreifen
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < n and 0 <= y < n:
                    setze(x, y, max(abs(dx), abs(dy)) not in (2, 4))
    pos = _AUSRICHTUNG[version]
    for i, cy in enumerate(pos):                         # Ausrichtungsmuster
        for j, cx in enumerate(pos):
            if (i == 0 and j == 0) or (i == 0 and j == len(pos) - 1) or (i == len(pos) - 1 and j == 0):
                continue
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    setze(cx + dx, cy + dy, max(abs(dx), abs(dy)) != 1)
    _format_setzen(mod, fkt, n, 0)                       # Platz reservieren
    if version >= 7:
        bits = _versionsbits(version)
        for i in range(18):
            b = (bits >> i) & 1 == 1
            a, c = n - 11 + i % 3, i // 3
            setze(a, c, b)
            setze(c, a, b)
    return mod, fkt


def _format_setzen(mod, fkt, n, maske):
    bits = _formatbits(maske)

    def setze(x, y, dunkel):
        mod[y][x] = dunkel
        fkt[y][x] = True

    bit = lambda i: (bits >> i) & 1 == 1
    for i in range(6):
        setze(8, i, bit(i))
    setze(8, 7, bit(6))
    setze(8, 8, bit(7))
    setze(7, 8, bit(8))
    for i in range(9, 15):
        setze(14 - i, 8, bit(i))
    for i in range(8):
        setze(n - 1 - i, 8, bit(i))
    for i in range(8, 15):
        setze(8, n - 15 + i, bit(i))
    setze(8, n - 8, True)                                # dunkles Einzelmodul


def _maske(nr: int, x: int, y: int) -> bool:
    return (
        (x + y) % 2 == 0, y % 2 == 0, x % 3 == 0, (x + y) % 3 == 0, (x // 3 + y // 2) % 2 == 0,
        x * y % 2 + x * y % 3 == 0, (x * y % 2 + x * y % 3) % 2 == 0, ((x + y) % 2 + x * y % 3) % 2 == 0,
    )[nr]


def _strafe(mod) -> int:
    n = len(mod)
    s = 0
    spalten = [[mod[y][x] for y in range(n)] for x in range(n)]
    for reihen in (mod, spalten):                         # Regel 1 (Reihen) und Regel 3 (Suchmuster-Folgen)
        for z in reihen:
            lauf = 1
            for i in range(1, n):
                if z[i] == z[i - 1]:
                    lauf += 1
                else:
                    if lauf >= 5:
                        s += lauf - 2
                    lauf = 1
            if lauf >= 5:
                s += lauf - 2
            text = "".join("1" if c else "0" for c in z)
            for muster in ("10111010000", "00001011101"):
                i = text.find(muster)
                while i != -1:
                    s += 40
                    i = text.find(muster, i + 1)
    for y in range(n - 1):                                # Regel 2: Blöcke 2x2
        for x in range(n - 1):
            if mod[y][x] == mod[y][x + 1] == mod[y + 1][x] == mod[y + 1][x + 1]:
                s += 3
    dunkel = sum(sum(1 for c in z if c) for z in mod)     # Regel 4: Verhältnis dunkel
    gesamt = n * n
    s += ((abs(dunkel * 20 - gesamt * 10) + gesamt - 1) // gesamt - 1) * 10
    return s


def matrix(text, maske: int | None = None) -> list[list[bool]]:
    """QR-Code (Byte-Modus, Fehlerkorrektur M) als Liste von Zeilen mit True = dunkel. Text als str (UTF-8) oder bytes.
    maske=None wählt die Maske mit der geringsten Strafe (Norm); 0-7 erzwingt eine (nur für Prüfungen)."""
    daten = text.encode("utf-8") if isinstance(text, str) else bytes(text)
    if not daten:
        raise ValueError("empty text")
    version = _version_waehlen(len(daten))
    n = 17 + 4 * version
    mod, fkt = _gitter(version)
    bits = [(w >> (7 - i)) & 1 for w in _verschachteln(_datenwoerter(daten, version), version) for i in range(8)]
    k = 0
    for rechts in range(n - 1, 0, -2):                    # Zickzack von rechts unten, Spalte 6 überspringen
        if rechts <= 6:                                   # ab der Zeitspalte alles um eins nach links
            rechts -= 1
        for senkr in range(n):
            for j in range(2):
                x = rechts - j
                y = n - 1 - senkr if ((rechts + 1) & 2) == 0 else senkr
                if not fkt[y][x] and k < len(bits):
                    mod[y][x] = bits[k] == 1
                    k += 1
    beste, beste_strafe = None, None
    for nr in ([maske] if maske is not None else range(8)):
        kand = [z[:] for z in mod]
        kf = [z[:] for z in fkt]
        for y in range(n):
            for x in range(n):
                if not fkt[y][x] and _maske(nr, x, y):
                    kand[y][x] = not kand[y][x]
        _format_setzen(kand, kf, n, nr)
        s = _strafe(kand)
        if beste_strafe is None or s < beste_strafe:
            beste, beste_strafe = kand, s
    return beste


def svg(text, modul: int = 8) -> str:
    """QR-Code als eigenständiges SVG (schwarz auf weiß, 4 Module Ruhezone)."""
    m = matrix(text)
    n = len(m)
    d = []
    for y, z in enumerate(m):
        x = 0
        while x < n:
            if z[x]:
                start = x
                while x < n and z[x]:
                    x += 1
                d.append(f"M{start + 4} {y + 4}h{x - start}v1h-{x - start}z")
            else:
                x += 1
    g = n + 8
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {g} {g}" width="{g * modul}" height="{g * modul}" '
            f'shape-rendering="crispEdges" role="img"><rect width="{g}" height="{g}" fill="#fff"/>'
            f'<path d="{"".join(d)}" fill="#000"/></svg>')
