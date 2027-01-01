# SPDX-License-Identifier: GPL-3.0-or-later
"""Prüft die Paketvorlagen der .deb (ohne zu bauen)."""
import configparser
import unittest
from pathlib import Path

DEB = Path(__file__).resolve().parent.parent
FENSTER = "chrome-127.0.0.1__-Default.desktop"


class TestVorlagen(unittest.TestCase):
    def test_fensterkennung_hat_eigenen_eintrag(self):
        """1.12.0: Chromium meldet das Programmfenster als chrome-127.0.0.1__-Default; ohne passende Datei zeigt KDE „W“."""
        cp = configparser.ConfigParser(interpolation=None)
        cp.optionxform = str
        cp.read_string((DEB / "vorlagen" / FENSTER).read_text(encoding="utf-8"))
        e = cp["Desktop Entry"]
        self.assertEqual((e["Type"], e["Name"], e["Exec"], e["Icon"], e["NoDisplay"]),
                         ("Application", "Babierlos", "babierlos", "babierlos", "true"))
        self.assertIn(FENSTER, (DEB / "build_deb.sh").read_text(encoding="utf-8"))

    def test_keine_probe_reste(self):
        for p in DEB.rglob("*"):
            if p.is_file() and p.suffix != ".pyc" and p.name != "test_paket.py":
                s = p.read_text(encoding="utf-8").lower()
                for wort in ("probe", "system package)", "(systempaket)", "1.11.3"):
                    self.assertNotIn(wort, s, f"{p.name}: {wort}")

    def test_lizenzhinweise_nennen_jedes_beigelegte_paket(self):
        """1.12.0: Alles, was requirements-deb.txt ins Paket holt, steht in THIRD-PARTY-NOTICES.txt."""
        hinweise = (DEB.parent / "THIRD-PARTY-NOTICES.txt").read_text(encoding="utf-8").lower().replace("-", "_")
        for z in (DEB / "requirements-deb.txt").read_text(encoding="utf-8").splitlines():
            if "==" in z:
                name = z.split("==")[0].lower().replace("-", "_")
                self.assertRegex(hinweise, rf"(?m)^{name}\s", name)


if __name__ == "__main__":
    unittest.main()
