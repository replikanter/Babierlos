import os, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "dateien"))
import uebernahme as U


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        h = Path(self.tmp.name)
        self.env = {"HOME": str(h), "LANG": "de_DE.UTF-8", "PATH": "/nirgends"}
        self.o = U.Orte(self.env)
        o = self.o
        o.programm.mkdir(parents=True); (o.programm / "babierlos.py").write_text("import time; time.sleep(60)\n")
        o.venv.mkdir(); (o.venv / "pyvenv.cfg").write_text("x")
        o.menue.parent.mkdir(parents=True); o.autostart.parent.mkdir(parents=True)
        o.menue.write_text(f'[Desktop Entry]\nExec="{o.programm}/start_babierlos.sh"\n')
        o.autostart.write_text(f'[Desktop Entry]\nName=Babierlos\nExec="{o.programm}/start_babierlos.sh" --tray\nHidden=true\n')
        for n in ("einstellungen.json", "installer.log", "index.db"):
            (o.daten / n).write_text("bleibt")
        self.pe = mock.patch.dict(os.environ, self.env, clear=True); self.pe.start()

    def tearDown(self):
        self.pe.stop(); self.tmp.cleanup()

    def alles_da(self):
        return all(p.exists() for p in (self.o.programm, self.o.venv, self.o.menue))

    def test_ja_entfernt_nur_programm(self):
        with mock.patch.object(U, "fragen", return_value="ja"):
            self.assertEqual(U.main([], self.o), 0)
        self.assertFalse(any(p.exists() for p in (self.o.programm, self.o.venv, self.o.menue)))
        for n in ("einstellungen.json", "installer.log", "index.db"):
            self.assertEqual((self.o.daten / n).read_text()[:6], "bleibt")
        a = self.o.autostart.read_text()
        self.assertIn(f'Exec="{U.NEU_START}" --tray', a)
        self.assertIn("Hidden=true", a)

    def test_nein_wird_gemerkt(self):
        with mock.patch.object(U, "fragen", return_value="nein") as f:
            U.main([], self.o); U.main([], self.o)
        self.assertEqual(f.call_count, 1)
        self.assertTrue(self.alles_da())

    def test_spaeter_fragt_wieder(self):
        with mock.patch.object(U, "fragen", return_value="spaeter") as f:
            U.main([], self.o); U.main([], self.o)
        self.assertEqual(f.call_count, 2)
        self.assertTrue(self.alles_da())

    def test_schalter_uebergeht_merker(self):
        self.o.merker.write_text("x")
        self.assertEqual(U.main([U.SCHALTER], self.o), 0)
        self.assertFalse(self.o.programm.exists())
        self.assertFalse(self.o.merker.exists())

    def test_ohne_fenster_nichts(self):
        self.assertEqual(U.fragen(self.o), "spaeter")
        U.main([], self.o)
        self.assertTrue(self.alles_da())

    def test_version_fragt_nicht(self):
        with mock.patch.object(U, "fragen") as f:
            U.main(["--version"], self.o)
        f.assert_not_called()

    def test_fremde_eintraege_bleiben(self):
        self.o.menue.write_text('[Desktop Entry]\nExec="/anderswo/start_babierlos.sh"\n')
        self.o.autostart.write_text('[Desktop Entry]\nExec="/anderswo/start_babierlos.sh" --tray\n')
        U.uebernehmen(self.o)
        self.assertTrue(self.o.menue.exists())
        self.assertIn("/anderswo/", self.o.autostart.read_text())

    def test_verknuepfter_programmordner_bleibt(self):
        ziel = Path(self.tmp.name) / "quelle"
        self.o.programm.rename(ziel); self.o.programm.symlink_to(ziel)
        U.main([U.SCHALTER], self.o)
        self.assertTrue((ziel / "babierlos.py").exists())

    def test_laufende_alte_fassung_wird_beendet(self):
        # wie start_babierlos.sh: relativer Name im Programmordner
        p = subprocess.Popen([sys.executable, "babierlos.py"], cwd=self.o.programm)
        try:
            time.sleep(0.4)
            self.assertIn(p.pid, U.alte_prozesse(self.o))
            import threading
            threading.Thread(target=p.wait, daemon=True).start()
            self.assertTrue(U.beende_alte(self.o, warten=0.5))
            self.assertIsNotNone(p.wait(timeout=5))
        finally:
            p.kill()

    def test_nicht_beendbar_entfernt_nichts(self):
        with mock.patch.object(U, "beende_alte", return_value=False):
            self.assertFalse(U.uebernehmen(self.o)[0])
        self.assertTrue(self.alles_da())

    def test_dialog_antworten(self):
        class R:
            def __init__(self, rc, out=""): self.returncode, self.stdout = rc, out
        with mock.patch.object(U, "dialogprogramm", return_value="kdialog"):
            for rc, erg in ((0, "ja"), (1, "nein"), (2, "spaeter"), (254, "spaeter")):
                self.assertEqual(U.fragen(self.o, lambda *a, **k: R(rc)), erg)
        with mock.patch.object(U, "dialogprogramm", return_value="zenity"):
            for r, erg in ((R(0), "ja"), (R(1, "Alte behalten\n"), "nein"), (R(1), "spaeter")):
                self.assertEqual(U.fragen(self.o, lambda *a, **k: r), erg)


class BL(unittest.TestCase):
    """Altinstallation unter dem früheren Namen Babierlos-BL (bis 1.8.1)."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        h = Path(self.tmp.name)
        self.env = {"HOME": str(h), "LANG": "de_DE.UTF-8", "PATH": "/nirgends"}
        self.o = U.Orte(self.env); self.b = self.o.bl
        b = self.b
        b.programm.mkdir(parents=True); (b.programm / "babierlos_bl.py").write_text("import time; time.sleep(60)\n")
        b.venv.mkdir(); (b.venv / "pyvenv.cfg").write_text("x")
        b.menue.parent.mkdir(parents=True); b.autostart.parent.mkdir(parents=True)
        b.menue.write_text(f'[Desktop Entry]\nExec="{b.programm}/start_babierlos_bl.sh"\n')
        b.autostart.write_text(f'[Desktop Entry]\nName=Babierlos-BL\nExec="{b.programm}/start_babierlos_bl.sh" --tray\nHidden=true\n')
        (b.daten / "einstellungen.json").write_text("bleibt")
        self.pe = mock.patch.dict(os.environ, self.env, clear=True); self.pe.start()

    def tearDown(self):
        self.pe.stop(); self.tmp.cleanup()

    def weg(self):
        b = self.b
        self.assertFalse(any(p.exists() for p in (b.programm, b.venv, b.menue, b.autostart)))
        self.assertEqual((b.daten / "einstellungen.json").read_text(), "bleibt")

    def test_pfade(self):
        h = Path(self.tmp.name)
        self.assertEqual(self.b.programm, h / ".local/share/Babierlos-BL/programm")
        self.assertEqual(self.b.menue, h / ".local/share/applications/babierlos-bl.desktop")
        self.assertEqual(self.b.autostart, h / ".config/autostart/babierlos-bl.desktop")

    def test_nur_bl_wird_abgeloest_autostart_umbenannt(self):
        with mock.patch.object(U, "fragen", return_value="ja") as f:
            self.assertEqual(U.main([], self.o), 0)
        f.assert_called_once()
        self.weg()
        a = self.o.autostart.read_text()
        self.assertIn(f'Exec="{U.NEU_START}" --tray', a)
        self.assertIn("Name=Babierlos\n", a)
        self.assertIn("Hidden=true", a)

    def test_vorhandener_neuer_autostart_bleibt(self):
        self.o.autostart.write_text("neu")
        U.uebernehmen(self.o)
        self.assertEqual(self.o.autostart.read_text(), "neu")
        self.weg()

    def test_beide_zugleich(self):
        o = self.o
        o.programm.mkdir(parents=True); (o.programm / "babierlos.py").write_text("x")
        self.assertEqual(U.main([U.SCHALTER], o), 0)
        self.weg(); self.assertFalse(o.programm.exists())

    def test_fremder_bl_eintrag_bleibt(self):
        self.b.autostart.write_text('[Desktop Entry]\nExec="/anderswo/x.sh"\n')
        U.uebernehmen(self.o)
        self.assertTrue(self.b.autostart.exists()); self.assertFalse(self.o.autostart.exists())

    def test_laufende_bl_wird_beendet(self):
        p = subprocess.Popen([sys.executable, "babierlos_bl.py"], cwd=self.b.programm)
        try:
            time.sleep(0.4)
            import threading
            threading.Thread(target=p.wait, daemon=True).start()
            self.assertTrue(U.beende_alte(self.o, warten=0.5))
            self.assertIsNotNone(p.wait(timeout=5))
        finally:
            p.kill()

    def test_frage_nennt_bl(self):
        gesehen = []
        class R: returncode = 2
        with mock.patch.object(U, "dialogprogramm", return_value="kdialog"):
            U.fragen(self.o, lambda a, **k: gesehen.append(a[-1]) or R())
        self.assertIn("Babierlos-BL/programm", gesehen[0])
        self.assertIn("Dokumentenordner", gesehen[0])


unittest.main()
