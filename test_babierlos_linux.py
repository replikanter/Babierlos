"""Babierlos 1.4.0 (Entwurf) - Tests zum Linux-Teil: XDG-Autostart, Linux-Texte, Knopf „Scannen“ in der Kopfleiste, Installer.

Gelten unter Windows und Linux gleichermaßen (nichts hängt vom Betriebssystem ab, außer wo es ausdrücklich geprüft wird).
Der Installer (install.sh) wird nur unter Linux mit bash geprüft (Trockenlauf, ohne etwas zu verändern)."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
import unittest.mock
from pathlib import Path
from typing import Any

import babierlos as B
import babierlos_kern as K
import babierlos_tray as T
import test_babierlos as TB

HERE = Path(__file__).resolve().parent


def _roh(*teile):
    """Datei unverändert lesen. test_babierlos ersetzt Path.read_text so, dass tx('…') schon durch den deutschen Text ersetzt
    erscheint (für die älteren Quelltext-Tests); hier brauchen wir den echten Quelltext."""
    with open(HERE.joinpath(*teile), encoding="utf-8") as f:
        return f.read()

try:
    from playwright.sync_api import sync_playwright as _sync_playwright
except Exception:                                      # pragma: no cover
    _sync_playwright = None


class TestXdgAutostart(unittest.TestCase):
    """Der Eintrag unter ~/.config/autostart folgt der Schnittstelle der Windows-Registrierung."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="bb_xdg_"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.reg = T.XdgAutostart(self.tmp / "autostart")

    def test_schreiben_lesen_loeschen(self):
        befehl = '"/opt/Babierlos/start_babierlos.sh" --tray'
        self.assertIsNone(self.reg.lesen(T.RUN_KEY, T.AUTOSTART_NAME))
        self.reg.schreiben(T.RUN_KEY, T.AUTOSTART_NAME, befehl)
        self.assertEqual(self.reg.lesen(T.RUN_KEY, T.AUTOSTART_NAME), befehl)
        text = self.reg.pfad.read_text(encoding="utf-8")
        self.assertIn("[Desktop Entry]", text)
        self.assertIn('Exec="/opt/Babierlos/start_babierlos.sh" "--tray"', text)
        self.assertIn("Terminal=false", text)
        self.reg.loeschen(T.RUN_KEY, T.AUTOSTART_NAME)
        self.assertIsNone(self.reg.lesen(T.RUN_KEY, T.AUTOSTART_NAME))
        self.reg.loeschen(T.RUN_KEY, T.AUTOSTART_NAME)          # zweites Löschen ist kein Fehler

    def test_sonderzeichen_im_pfad_ueberleben_den_umlauf(self):
        for pfad in ('/home/a b/Büro $x/100%/start.sh', '/opt/mit`tick/start.sh', '/opt/mit"quote/start.sh'):
            args = T.XdgAutostart.exec_zerlegen(" ".join(T.XdgAutostart.exec_quote(a) for a in (pfad, "--tray")))
            self.assertEqual(args, [pfad, "--tray"], pfad)

    def test_ausgeschaltet_in_den_systemeinstellungen_zaehlt_als_aus(self):
        self.reg.schreiben(T.RUN_KEY, T.AUTOSTART_NAME, '"/opt/x/start_babierlos.sh" --tray')
        for zusatz in ("Hidden=true", "X-GNOME-Autostart-enabled=false"):
            text = self.reg.pfad.read_text(encoding="utf-8")
            text = re.sub(r"^X-GNOME-Autostart-enabled=.*\n", "", text, flags=re.M) + zusatz + "\n"
            self.reg.pfad.write_text(text, encoding="utf-8")
            self.assertIsNone(self.reg.lesen(T.RUN_KEY, T.AUTOSTART_NAME), zusatz)
        # Wieder einschalten (Haken im Programm) ersetzt die Datei vollständig
        self.reg.schreiben(T.RUN_KEY, T.AUTOSTART_NAME, '"/opt/x/start_babierlos.sh" --tray')
        self.assertIsNotNone(self.reg.lesen(T.RUN_KEY, T.AUTOSTART_NAME))
        self.assertNotIn("Hidden", self.reg.pfad.read_text(encoding="utf-8"))

    def test_info_und_setzen_ueber_die_gemeinsame_schnittstelle(self):
        dieser = '"/opt/babierlos/Babierlos_v1.4.0/start_babierlos.sh" --tray'
        info = T.autostart_info(self.reg, dieser)
        self.assertTrue(info["verfuegbar"])
        self.assertFalse(info["aktiv"])
        info = T.autostart_setzen(True, self.reg, dieser)
        self.assertTrue(info["aktiv"])
        self.assertTrue(info["passt"])
        self.assertEqual(info["eingetragen"]["art"], "Python-Version")
        self.assertEqual(info["version"], "1.4.0")
        info = T.autostart_setzen(False, self.reg, dieser)
        self.assertFalse(info["aktiv"])
        self.assertFalse(self.reg.pfad.exists())

    def test_nachziehen_stellt_fehlendes_ziel_um(self):
        neu = self.tmp / "neu" / "start_babierlos.sh"
        neu.parent.mkdir()
        neu.write_text("#!/bin/sh\n", encoding="utf-8")
        dieser = f'"{neu}" --tray'
        self.reg.schreiben(T.RUN_KEY, T.AUTOSTART_NAME, '"/gibt/es/nicht/Babierlos_v1.3.0/start_babierlos.sh" --tray')
        erg = T.autostart_nachziehen(self.reg, dieser, version=(1, 4, 0), temp=[])
        self.assertTrue(erg["umgestellt"], erg)
        self.assertEqual(self.reg.lesen(T.RUN_KEY, T.AUTOSTART_NAME), dieser)

    def test_programm_befehl_unter_linux_startet_das_skript(self):
        with unittest.mock.patch.object(T, "IST_WINDOWS", False):          # läuft so auch auf Windows
            befehl = T.programm_befehl(frozen=False, exe="/usr/bin/python3", ordner="/opt/babierlos")
        self.assertEqual(befehl, f'"{Path("/opt/babierlos") / "start_babierlos.sh"}" --tray')
        # Windows-Form bleibt unverändert (pythonw + .pyw)
        win = T.programm_befehl(frozen=False, exe=r"C:\Python\python.exe", ordner=r"C:\Prog")
        self.assertIn("start_babierlos.pyw", win)
        self.assertTrue(win.endswith("--tray"))

    def test_registrierung_ist_auf_linux_der_xdg_eintrag(self):
        T.registrierung_setzen(None)
        self.addCleanup(T.registrierung_setzen, None)
        reg = T.registrierung()
        self.assertIsInstance(reg, T.WinRegistrierung if os.name == "nt" else T.XdgAutostart)


class TestLinuxTexte(unittest.TestCase):
    def test_ghostscript_text_nennt_den_weg_der_plattform(self):
        text = K.gs_zu_alt_text("10.05.1")
        self.assertIn("10.05.1", text)
        if os.name == "nt":
            self.assertIn("Herunterladen und installieren", text)
            self.assertNotIn("apt", text)
        else:
            self.assertIn("apt update && sudo apt upgrade", text)
            self.assertNotIn("Herunterladen und installieren", text)
            self.assertIn("sudo apt update", text)               # Weg: Paketliste und Paket aktualisieren; danach prüft das Programm erneut
            self.assertIn("ohne die Versionsnummer zu ändern", text)

    def test_linux_schluessel_der_oberflaeche_gibt_es_in_beiden_sprachen(self):
        import json
        js = _roh("web", "app.js")
        schluessel = set(re.findall(r"tx\('([a-z0-9_.]+_lin)'\)", js))
        self.assertGreaterEqual(len(schluessel), 10)
        for sp in ("de", "en"):
            texte = json.loads(_roh("sprachen", f"{sp}.json"))
            for k in sorted(schluessel):
                self.assertIn(k, texte, f"{sp}: {k}")
            for k in ("tool.scannen_einrichten_titel", "pd.heif_py_lin", "tray.xdg_kommentar"):
                self.assertIn(k, texte, f"{sp}: {k}")

    def test_pi_heif_hinweis_ohne_py_launcher_unter_linux(self):
        import json
        de = json.loads(_roh("sprachen", "de.json"))
        self.assertNotIn("py -m pip", de["pd.heif_py_lin"])
        self.assertIn("py -m pip", de["pd.heif_py"])                # Windows unverändert
        quelle = _roh("babierlos.py")
        self.assertIn("pip_aufruf", quelle)
        self.assertNotIn('f"py -m pip install {mod}"', quelle)

    def test_importfenster_nennt_unter_linux_den_dateimanager(self):
        import json
        de = json.loads(_roh("sprachen", "de.json"))
        self.assertNotIn("Explorer", de["imp.37_lin"])
        self.assertIn("Dolphin", de["imp.37_lin"])
        self.assertIn("Explorer", de["imp.37"])


class TestScanKnopfImmerSichtbar(unittest.TestCase):
    def test_quelltext_haengt_den_knopf_nicht_mehr_an_den_schalter(self):
        js = _roh("web", "app.js")
        self.assertNotIn("scanAn ? tbtn('pages', 'blue', tx('tool.scannen'), () => scanOeffnen('openScan'), { title: tx('tool.scannen_titel') }) : null", js)
        self.assertIn("scanOeffnen('openScanSetup'), { title: tx('tool.scannen_einrichten_titel'), cls: 'einrichten' }", js)
        css = _roh("web", "app.css")
        self.assertIn(".aktgruppe .tbtn.einrichten", css)


@unittest.skipUnless(_sync_playwright, "Playwright/Chromium nicht installiert")
class TestBelegeDialogChromium180(TB.TmpCase):
    """1.8.0: Im Dialog „Dokumentenordner prüfen und reparieren“ prüft „Belege prüfen“ (Abweichung, ohne Prüfsumme) und
    „Fehlende Prüfsummen nachtragen“ schreibt nur diese."""

    def test_pruefen_und_nachtragen(self):
        import json
        L = " - genug Text auf der Seite fuer die Textebene"
        st = K.Settings(self.tmp / "einst.json")
        app = B.App(st)
        app.ocr = None
        app.load_archive(str(self.tmp / "archiv"))
        a = app.archive
        ids = [a.import_file(TB.text_pdf(self.tmp / f"{n}.pdf", [[n + L]]), quelle="Datei")[0]["id"] for n in ("Eins", "Zwei", "Drei")]
        with open(a.pdf_path(ids[0]), "ab") as f:
            f.write(b"\n%x\n")
        jr = a._row(ids[1])["json_rel"]
        m = json.loads(a.path(jr).read_text(encoding="utf-8"))
        m.pop("pdf_sha256")
        m.pop("pdf_sha256_stand")
        K.write_json_atomic(a.path(jr), m)
        a.sync_index()
        srv = B.make_server(app)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))
        with _sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": 1300, "height": 1000})
                fehler = []
                page.on("pageerror", lambda e: fehler.append(str(e)))
                page.goto(f"http://127.0.0.1:{app.port}/?t={app.startcode()}")
                page.wait_for_selector("#aktionen .tbtn", timeout=15000)
                page.locator(".menuwrap > button.tbtn").first.click()
                page.evaluate("[...document.querySelectorAll('.menu button')].find(b => b.querySelector('svg') && /ordner|folder/i.test(b.textContent) && /pr(ü|ue)f|check/i.test(b.textContent) && /repar|repair/i.test(b.textContent)).click()")
                page.wait_for_selector("#bel-start", timeout=8000)
                page.click("#bel-start")
                page.wait_for_selector("#bel-tab-abweichend", timeout=8000)
                self.assertEqual(page.locator("#bel-tab-ohne_summe").count(), 1)
                self.assertTrue(page.locator("#bel-nachtrag").is_visible())
                page.click("#bel-nachtrag")
                page.wait_for_selector("#bel-nachgetragen", timeout=8000)
                self.assertFalse(page.locator("#bel-nachtrag").is_visible())
                self.assertEqual(fehler, [])
            finally:
                browser.close()
        self.assertEqual(a.get(ids[1])["pdf_sha256_stand"], "nachtrag")
        self.assertNotEqual(a.get(ids[0])["pdf_sha256"], K.sha256_file(a.pdf_path(ids[0])), "Abweichung bleibt unberührt")


@unittest.skipUnless(_sync_playwright, "Playwright/Chromium nicht installiert")
class TestScanKnopfChromium(TB.TmpCase):
    """Echter Chromium: Ohne eingerichteten Scanner steht „Scannen“ hervorgehoben da und öffnet „Scanner einrichten“;
    mit eingerichtetem Scanner ist der Knopf normal (ohne Hervorhebung)."""

    def _start(self, scan_aktiv):
        st = K.Settings(self.tmp / "einst.json")
        if scan_aktiv:
            st.update({"scan_aktiv": True, "scan_adresse": "192.0.2.10"})
        app = B.App(st)
        app.ocr = None
        app.load_archive(str(self.tmp / "archiv"))
        srv = B.make_server(app)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))
        return f"http://127.0.0.1:{app.port}/?t={app.startcode()}"

    def test_ohne_scanner_hervorgehoben_und_oeffnet_einrichten(self):
        url = self._start(False)
        with _sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": 1400, "height": 900})
                page.goto(url)
                page.wait_for_selector("#aktionen .tbtn", timeout=15000)
                knopf = page.locator("#aktionen .tbtn.einrichten")
                self.assertEqual(knopf.count(), 1)
                self.assertEqual(knopf.inner_text().strip(), "Scannen")
                self.assertIn("einrichten", knopf.get_attribute("title"))
                kontur = page.evaluate("getComputedStyle(document.querySelector('#aktionen .tbtn.einrichten')).boxShadow")
                self.assertNotEqual(kontur, "none", "hervorgehoben")
                knopf.click()
                page.wait_for_selector(".overlay", timeout=5000)
                self.assertIn("Scanner einrichten", page.inner_text(".overlay"))
            finally:
                browser.close()

    def test_mit_scanner_normal_ohne_hervorhebung(self):
        url = self._start(True)
        with _sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": 1400, "height": 900})
                page.goto(url)
                page.wait_for_selector("#aktionen .tbtn", timeout=15000)
                self.assertEqual(page.locator("#aktionen .tbtn.einrichten").count(), 0)
                self.assertEqual(page.locator("#aktionen .tbtn:has-text('Scannen')").count(), 1)
            finally:
                browser.close()


@unittest.skipIf(os.name == "nt" or not shutil.which("bash"), "Installer nur unter Linux mit bash")
class TestGhostscriptDebian(unittest.TestCase):
    """1.4.0: Debian behebt Lücken ohne Versionssprung. Die Sperre „zu alt“ entfällt nur, wenn alles zusammentrifft: Debian ab 13,
    gs unter /usr/bin, Paketstand gehört zur gemeldeten Fassung, mindestens die Untergrenze, installiert == Kandidat, Liste frisch.
    Keine Liste von Hand: gibt Debian später einen neueren Stand heraus, ist installiert != Kandidat und die Sperre greift wieder."""

    GUT = "10.05.1~dfsg-1+deb13u3"

    def _mit(self, ausgabe=13, stand=(GUT, GUT), frisch=True, ok=True):
        for name, wert in (("_debian_ausgabe", lambda: ausgabe), ("_apt_ghostscript_stand", lambda: stand),
                           ("_apt_liste_frisch", lambda: frisch), ("_dpkg_mindestens", lambda a, b: ok)):
            p = unittest.mock.patch.object(K, name, wert)
            p.start()
            self.addCleanup(p.stop)

    def setUp(self):
        if os.name == "nt":
            self.skipTest("nur Linux")
        p = unittest.mock.patch.object(os.path, "realpath", lambda x: str(x))
        p.start()
        self.addCleanup(p.stop)

    def test_gepatchtes_debian_ist_nicht_zu_alt(self):
        self._mit()
        self.assertTrue(K.gs_debian_gepatcht("10.05.1", "/usr/bin/gs"))
        self.assertFalse(K.gs_zu_alt("10.05.1", "/usr/bin/gs"))
        self.assertIsNone(K.gs_sperre_grund("/usr/bin/gs", "10.05.1"))

    def test_ohne_pfad_bleibt_die_alte_regel(self):
        self._mit()
        self.assertTrue(K.gs_zu_alt("10.05.1"))
        self.assertTrue(K.gs_zu_alt("10.05.1", None))

    def test_neuerer_stand_in_den_paketquellen_sperrt_wieder(self):
        """Der Kern der Sache: kein Handpflegen. Kommt ein weiteres Sicherheitsupdate, ist installiert != Kandidat."""
        self._mit(stand=(self.GUT, "10.05.1~dfsg-1+deb13u4"))
        self.assertTrue(K.gs_zu_alt("10.05.1", "/usr/bin/gs"))
        self._mit(stand=("10.05.1~dfsg-1+deb13u4", "10.05.1~dfsg-1+deb13u4"))
        self.assertFalse(K.gs_zu_alt("10.05.1", "/usr/bin/gs"))

    def test_alte_paketliste_oder_unbekannter_stand_sperrt(self):
        self._mit(frisch=False)
        self.assertTrue(K.gs_zu_alt("10.05.1", "/usr/bin/gs"))
        self._mit(stand=None)
        self.assertTrue(K.gs_zu_alt("10.05.1", "/usr/bin/gs"))
        self.assertIsNotNone(K.gs_sperre_grund("/usr/bin/gs", "10.05.1"))

    def test_unter_der_untergrenze_sperrt(self):
        self._mit(stand=("10.05.1~dfsg-1+deb13u1",) * 2, ok=False)
        self.assertTrue(K.gs_zu_alt("10.05.1", "/usr/bin/gs"))

    def test_andere_ausgabe_oder_fremdes_gs_sperrt(self):
        self._mit(ausgabe=None)                       # kein Debian (Ubuntu, Mint, Fedora …) oder keine Nummer
        self.assertTrue(K.gs_zu_alt("10.05.1", "/usr/bin/gs"))
        self._mit(ausgabe=12)
        self.assertTrue(K.gs_zu_alt("10.05.1", "/usr/bin/gs"))
        self._mit()
        self.assertTrue(K.gs_zu_alt("10.05.0", "/usr/bin/gs"))         # gs meldet etwas anderes als das Paket
        self.assertTrue(K.gs_zu_alt("10.05", "/usr/bin/gs"))
        self.assertTrue(K.gs_zu_alt("10.05.1", "/home/x/gs/bin/gs"))   # selbst gebaut oder entpackt, nicht das Systempaket
        self.assertTrue(K.gs_zu_alt("10.05.1", "/opt/gs/bin/gs"))

    def test_spaetere_debian_ausgabe_zaehlt(self):
        self._mit(ausgabe=14, stand=("10.05.1~dfsg-2", "10.05.1~dfsg-2"))
        self.assertFalse(K.gs_zu_alt("10.05.1", "/usr/bin/gs"))

    def test_neue_fassung_bleibt_unberuehrt(self):
        self._mit(ok=False)
        self.assertFalse(K.gs_zu_alt("10.08.0", "/usr/bin/gs"))
        self.assertFalse(K.gs_zu_alt("10.09.1"))

    def test_debian_ausgabe_liest_os_release(self):
        for inhalt, soll in (('ID=debian\nVERSION_ID="13"\n', 13), ("ID=ubuntu\nVERSION_ID=\"24.04\"\n", None),
                             ('ID=debian\n', None)):
            with unittest.mock.patch("builtins.open", unittest.mock.mock_open(read_data=inhalt)):
                self.assertEqual(K._debian_ausgabe(), soll)
        with unittest.mock.patch("builtins.open", side_effect=OSError):
            self.assertIsNone(K._debian_ausgabe())

    def test_apt_abfrage_liest_installiert_und_kandidat(self):
        def lauf(antwort, rc=0):
            K._GS_APT_CACHE.update(zeit=0.0, wert=None)
            r = unittest.mock.Mock(stdout=antwort, returncode=rc)
            with unittest.mock.patch.object(K.subprocess, "run", return_value=r):
                return K._apt_ghostscript_stand()
        self.addCleanup(K._GS_APT_CACHE.update, zeit=0.0, wert=None)
        ok = b"ghostscript:\n  Installed: 10.05.1~dfsg-1+deb13u3\n  Candidate: 10.05.1~dfsg-1+deb13u4\n  Version table:\n"
        self.assertEqual(lauf(ok), ("10.05.1~dfsg-1+deb13u3", "10.05.1~dfsg-1+deb13u4"))
        self.assertIsNone(lauf(b"ghostscript:\n  Installed: (none)\n  Candidate: 10.05.1\n"))
        self.assertIsNone(lauf(b"", rc=100))
        K._GS_APT_CACHE.update(zeit=0.0, wert=None)
        with unittest.mock.patch.object(K.subprocess, "run", side_effect=FileNotFoundError):
            self.assertIsNone(K._apt_ghostscript_stand())

    def test_paketliste_frisch(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "stempel"
            f.write_text("x")
            with unittest.mock.patch.object(K, "_APT_STEMPEL", (str(f),)):
                self.assertTrue(K._apt_liste_frisch())
                alt = __import__("time").time() - 9 * 86400
                os.utime(f, (alt, alt))
                self.assertFalse(K._apt_liste_frisch())
            with unittest.mock.patch.object(K, "_APT_STEMPEL", (str(Path(d) / "fehlt"),)):
                self.assertFalse(K._apt_liste_frisch())

    @unittest.skipUnless(shutil.which("dpkg"), "dpkg nicht vorhanden")
    def test_echter_dpkg_vergleich(self):
        self.assertTrue(K._dpkg_mindestens("10.05.1~dfsg-1+deb13u4", K.GS_DEBIAN_UNTERGRENZE))
        self.assertTrue(K._dpkg_mindestens(K.GS_DEBIAN_UNTERGRENZE, K.GS_DEBIAN_UNTERGRENZE))
        self.assertFalse(K._dpkg_mindestens("10.05.1~dfsg-1+deb13u2", K.GS_DEBIAN_UNTERGRENZE))
        self.assertFalse(K._dpkg_mindestens("10.05.1~dfsg-1", K.GS_DEBIAN_UNTERGRENZE))

    def test_text_nennt_debian_pruefung(self):
        self.assertIn("Debian 13 oder neuer", K.gs_zu_alt_text("10.05.1"))


HARNISCH = r'''
import json, os, sys, threading, time
sys.path.insert(0, sys.argv[1])
import babierlos_tray_linux as L
from jeepney import DBusAddress, HeaderFields, MessageType, message_bus, new_method_call, new_method_return, new_signal
from jeepney.io.blocking import open_dbus_connection

stop = threading.Event()
bereit = threading.Event()
registriert, notify_empfangen = [], []
NOTIFY = "org.freedesktop.Notifications"


def verbinden(name):
    c = open_dbus_connection(bus="SESSION")
    c.send_and_get_reply(new_method_call(message_bus, "RequestName", "su", (name, 0)), timeout=5)
    return c


def watcher():
    c = verbinden("org.kde.StatusNotifierWatcher")
    bereit.set()
    while not stop.is_set():
        try:
            m = c.receive(timeout=0.3)
        except TimeoutError:
            continue
        if m.header.message_type == MessageType.method_call and m.header.fields[HeaderFields.member] == "RegisterStatusNotifierItem":
            registriert.append(m.body[0])
            c.send(new_method_return(m))


def benachrichtigung():
    c = verbinden(NOTIFY)
    while not stop.is_set():
        try:
            m = c.receive(timeout=0.3)
        except TimeoutError:
            continue
        if m.header.message_type == MessageType.method_call and m.header.fields[HeaderFields.member] == "Notify":
            notify_empfangen.append([m.body[3], m.body[4], list(m.body[5])])
            c.send(new_method_return(m, "u", (7,)))
            time.sleep(0.2)
            c.send(new_signal(DBusAddress("/org/freedesktop/Notifications", interface=NOTIFY), "ActionInvoked", "us", (7, "default")))


threading.Thread(target=watcher, daemon=True).start()
threading.Thread(target=benachrichtigung, daemon=True).start()
bereit.wait(5)
time.sleep(0.3)

log = {"oeffnen": [], "handbuch": 0, "beenden": 0, "ziel": []}
tray = L.LinuxTray("Testtray", lambda: log["oeffnen"].append(os.environ.get("XDG_ACTIVATION_TOKEN", "")),
                   lambda: log.__setitem__("beenden", log["beenden"] + 1),
                   lambda: log.__setitem__("handbuch", log["handbuch"] + 1),
                   oeffnen_ziel=lambda z: log["ziel"].append(z))
erg = {"start": tray.start(), "fehler": tray.fehler, "angezeigt": tray.angezeigt}
name = registriert[0] if registriert else ""
erg["name_ok"] = name.startswith("org.kde.StatusNotifierItem-")
cl = open_dbus_connection(bus="SESSION")
PROPS = "org.freedesktop.DBus.Properties"
sni = DBusAddress("/StatusNotifierItem", bus_name=name, interface=PROPS)
alle = cl.send_and_get_reply(new_method_call(sni, "GetAll", "s", ("org.kde.StatusNotifierItem",)), timeout=5).body[0]
erg["eigenschaften"] = sorted(alle)
erg["menu_pfad"] = alle["Menu"][1]
erg["tooltip"] = alle["ToolTip"][1][2:]
menue = DBusAddress("/MenuBar", bus_name=name, interface="com.canonical.dbusmenu")
r = cl.send_and_get_reply(new_method_call(menue, "GetLayout", "iias", (0, -1, [])), timeout=5)
kinder = r.body[1][2]
erg["menue"] = [[k[1][0], sorted(k[1][1])] for k in kinder]
for nummer in (1, 2, 4):
    cl.send_and_get_reply(new_method_call(menue, "Event", "isvu", (nummer, "clicked", ("s", ""), 0)), timeout=5)
item = DBusAddress("/StatusNotifierItem", bus_name=name, interface="org.kde.StatusNotifierItem")
cl.send_and_get_reply(new_method_call(item, "ProvideXdgActivationToken", "s", ("tok123",)), timeout=5)
cl.send_and_get_reply(new_method_call(item, "Activate", "ii", (1, 2)), timeout=5)
tray.tooltip("Neuer Text")
erg["hinweis"] = tray.hinweis("Titel", "Text", False, "posteingang")
for _ in range(40):
    if log["ziel"]:
        break
    time.sleep(0.1)
time.sleep(0.3)
alle2 = cl.send_and_get_reply(new_method_call(sni, "Get", "ss", ("org.kde.StatusNotifierItem", "ToolTip")), timeout=5).body[0]
erg["tooltip_neu"] = alle2[1][3]
erg["log"] = log
erg["notify"] = notify_empfangen
tray.stop()
stop.set()
print("ERGEBNIS " + json.dumps(erg))
'''


def _jeepney_da():
    try:
        import jeepney  # noqa: F401
        return True
    except ImportError:
        return False


@unittest.skipUnless(os.name == "posix" and _jeepney_da() and shutil.which("dbus-run-session"),
                     "braucht Linux, das Paket jeepney und dbus-run-session")
class TestLinuxTrayEchterDBus(unittest.TestCase):
    """Das Symbol im Infobereich gegen einen echten D-Bus (dbus-run-session) mit nachgebautem Infobereich und Benachrichtigungsdienst."""
    ausgabe: str          # in setUpClass gesetzt
    erg: Any

    @classmethod
    def setUpClass(cls):
        import json
        import sys
        with tempfile.TemporaryDirectory() as d:
            datei = Path(d) / "harnisch.py"
            datei.write_text(HARNISCH, encoding="utf-8")
            r = subprocess.run(["dbus-run-session", "--", sys.executable, "-W", "ignore", str(datei), str(HERE)],
                               capture_output=True, text=True, timeout=90)
        zeilen = [z for z in r.stdout.splitlines() if z.startswith("ERGEBNIS ")]
        cls.ausgabe = (r.stdout + r.stderr)[-1500:]
        cls.erg = json.loads(zeilen[-1][9:]) if zeilen else None

    def setUp(self):
        self.assertIsNotNone(self.erg, self.ausgabe)

    def test_anmeldung_und_eigenschaften(self):
        e = self.erg
        self.assertTrue(e["start"] and e["angezeigt"] and e["name_ok"], e)
        self.assertEqual(e["fehler"], "")
        for k in ("Category", "Id", "IconName", "IconPixmap", "ToolTip", "Menu", "Status", "ItemIsMenu"):
            self.assertIn(k, e["eigenschaften"])
        self.assertEqual(e["menu_pfad"], "/MenuBar")
        self.assertEqual(e["tooltip"][0], "Testtray")

    def test_menue_hat_oeffnen_handbuch_trenner_beenden(self):
        m = self.erg["menue"]
        self.assertEqual([x[0] for x in m], [1, 2, 3, 4])
        self.assertIn("label", m[0][1])
        self.assertIn("type", m[2][1])                 # Trennlinie
        self.assertIn("label", m[3][1])

    def test_menueklicks_und_aktivieren_rufen_die_rueckrufe(self):
        log = self.erg["log"]
        self.assertEqual((log["handbuch"], log["beenden"]), (1, 1))
        self.assertEqual(len(log["oeffnen"]), 2)        # Menü „Öffnen“ und Linksklick
        self.assertEqual(log["oeffnen"][0], "")         # ohne Token
        self.assertEqual(log["oeffnen"][1], "tok123")   # KDE-Aktivierungstoken wird dem Aufruf mitgegeben

    def test_hinweis_und_klick_darauf(self):
        e = self.erg
        self.assertTrue(e["hinweis"])
        self.assertEqual(e["notify"][0][:2], ["Titel", "Text"])
        self.assertEqual(e["notify"][0][2][0], "default")
        self.assertEqual(e["log"]["ziel"], ["posteingang"])      # Klick auf die Benachrichtigung führt zum Ziel

    def test_tooltip_wird_aktualisiert(self):
        self.assertEqual(self.erg["tooltip_neu"], "Neuer Text")


class TestLinuxTrayOhneInfobereich(unittest.TestCase):
    def test_ohne_jeepney_oder_ohne_dbus_wird_false_gemeldet(self):
        import babierlos_tray_linux as L
        with unittest.mock.patch.object(L, "JEEPNEY_DA", False):
            t = L.LinuxTray("x", lambda: None, lambda: None)
            self.assertFalse(t.start(0.1))
            self.assertIn("jeepney", t.fehler)
            self.assertFalse(t.hinweis("a", "b"))
        if L.JEEPNEY_DA:
            with unittest.mock.patch.dict(os.environ, {"DBUS_SESSION_BUS_ADDRESS": "unix:path=/nichtda/bus"}):
                t = L.LinuxTray("x", lambda: None, lambda: None)
                self.assertFalse(t.start(3.0))
                self.assertTrue(t.fehler)
                self.assertFalse(t.angezeigt)

    def test_symbolbild_wird_als_argb_geliefert(self):
        import babierlos_tray_linux as L
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "i.png"
            Image.new("RGBA", (8, 8), (10, 20, 30, 200)).save(p)
            px = L.icon_pixmaps(p, (4,))
            self.assertEqual(len(px), 1)
            self.assertEqual(px[0][:2], (4, 4))
            self.assertEqual(px[0][2][:4], bytes([200, 10, 20, 30]))        # A, R, G, B
            self.assertEqual(L.icon_pixmaps(Path(d) / "fehlt.png"), [])


class TestFensterNachVornKwin(unittest.TestCase):
    """Unter KDE Plasma holt ein KWin-Skript das (auch minimierte) Browserfenster nach vorn (Spike 10.12.2026, KWin 6.3.6, Wayland)."""

    def _lauf(self, desktop="KDE", treffer=1, werkzeuge=True, lade_antwort="(1,)", lade_rc=0):
        aufrufe, skripte = [], []

        def fake_run(befehl, **_kw):
            aufrufe.append(list(befehl))
            teile = " ".join(befehl)
            if "loadScript" in teile and "unload" not in teile:
                skripte.append(Path(befehl[-2]).read_text(encoding="utf-8"))
                return subprocess.CompletedProcess(befehl, lade_rc, lade_antwort, "")
            if befehl[0].endswith("journalctl"):
                m = re.search(r'print\("(babierlos-[0-9a-f]+): Treffer', skripte[-1]) if skripte else None
                return subprocess.CompletedProcess(befehl, 0, f"js: {m.group(1)}: Treffer={treffer}\n" if m else "", "")
            return subprocess.CompletedProcess(befehl, 0, "()", "")

        def fake_which(n):
            return f"/usr/bin/{n}" if werkzeuge and n in ("gdbus", "journalctl") else None

        with unittest.mock.patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": desktop}), \
                unittest.mock.patch.object(K, "programm_suchen", fake_which), \
                unittest.mock.patch.object(T.subprocess, "run", fake_run), \
                unittest.mock.patch.object(T.time, "sleep", lambda *_a: None):
            erg = T._fenster_nach_vorn_kwin()
        return erg, aufrufe, skripte

    def test_treffer_gibt_true_und_laedt_ein_skript_mit_marke(self):
        erg, aufrufe, skripte = self._lauf()
        self.assertTrue(erg)
        self.assertEqual(len(skripte), 1)
        self.assertIn('new RegExp("^Babierlos', skripte[0])          # 1.11.2: genauer Titel statt Titelanfang
        self.assertRegex(skripte[0], r'print\("babierlos-[0-9a-f]{10}: Treffer="')
        self.assertTrue(any("Script.run" in " ".join(a) for a in aufrufe))
        self.assertIn("unloadScript", " ".join(aufrufe[-1]))           # am Ende wird das Skript wieder entladen

    def test_kein_fenster_gibt_false(self):
        self.assertFalse(self._lauf(treffer=0)[0])

    def test_nicht_kde_oder_ohne_werkzeug_oder_skript_abgelehnt(self):
        self.assertFalse(self._lauf(desktop="GNOME")[0])
        self.assertFalse(self._lauf(werkzeuge=False)[0])
        self.assertFalse(self._lauf(lade_antwort="(-1,)")[0])
        self.assertFalse(self._lauf(lade_rc=1)[0])

    def test_skript_ist_gueltiges_javascript(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("kein node")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.js"
            p.write_text(T.kwin_skript('Titel "mit" \\ Zeichen', "babierlos-abc"), encoding="utf-8")
            r = subprocess.run([node, "--check", str(p)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[:300])


class TestInstallerMenueZwischenspeicher(unittest.TestCase):
    """Red/Green: Der KDE-Menüeintrag erschien auf Debian 13 erst nach `kbuildsycoca6 --noincremental` (10.12.2026)."""

    def test_installer_baut_den_kde_menuezwischenspeicher_neu(self):
        text = (HERE / "install.sh").read_bytes().decode("utf-8")
        self.assertIn("kbuildsycoca6", text)
        self.assertIn("kbuildsycoca5", text)
        self.assertIn("--noincremental", text)
        self.assertLess(text.index("update-desktop-database"), text.index("kbuildsycoca6"))


class TestChromiumEigenesProfil(unittest.TestCase):
    """Das App-Fenster nutzt ein eigenes Profil im Datenordner (Alltagsprofil lieferte Werbemeldungen und Erweiterungen)."""

    def test_profil_liegt_im_datenordner_und_wird_angelegt(self):
        with tempfile.TemporaryDirectory() as d, unittest.mock.patch.dict(os.environ, {"BABIERLOS_DATA_DIR": d}):
            args = B.chromium_profil_args()
            self.assertEqual(args[0], f"--user-data-dir={Path(d) / 'browser-profil'}")
            self.assertTrue((Path(d) / "browser-profil").is_dir())
            self.assertIn("--no-first-run", args)
            self.assertIn("--no-default-browser-check", args)
            self.assertIn("--disable-features=Translate,TranslateUI", args)       # 1.7.1: beide Namen in einem Schalter

    def test_ohne_schreibrecht_faellt_es_auf_das_alltagsprofil_zurueck(self):
        with unittest.mock.patch.object(K, "data_dir", side_effect=OSError("nur lesbar")):
            self.assertEqual(B.chromium_profil_args(), [])

    def test_firefox_bekommt_kein_chromium_profil(self):
        calls = []
        with tempfile.TemporaryDirectory() as d, unittest.mock.patch.dict(os.environ, {"BABIERLOS_DATA_DIR": d}), \
                unittest.mock.patch.object(B, "browser_plan", lambda *a, **k: [("firefox", "/usr/bin/firefox")]), \
                unittest.mock.patch.object(B.subprocess, "Popen", lambda cmd, **kw: calls.append(cmd)):
            B.open_ui("http://127.0.0.1:1/", "firefox")
        self.assertEqual(calls[0], ["/usr/bin/firefox", "-new-window", "http://127.0.0.1:1/"])


class TestHinweisOhneAppModus(unittest.TestCase):
    """Firefox oder Standardbrowser ergeben ein Fenster mit Tabs; das Programm sagt, wie man ohne Tabs arbeitet (installiert aber nichts)."""

    def _hinweis(self, setting, kind, plan, nt=False):
        info = {"kind": kind, "exe": "", "gewaehlt": setting, "modus": "fenster", "hinweis": ""}
        with unittest.mock.patch.object(B, "_ist_windows", lambda: nt):          # nicht os.name patchen: Pfade würden brechen
            return B.hinweis_ohne_app_modus(setting, info, plan)

    def test_firefox_ohne_chromium_unter_linux_nennt_apt(self):
        h = self._hinweis("auto", "firefox", [("firefox", "/usr/bin/firefox")])
        self.assertIn("sudo apt install chromium", h)

    def test_firefox_ohne_chromium_unter_windows_nennt_chromium_chrome_edge(self):
        h = self._hinweis("auto", "firefox", [("firefox", "C:/f.exe")], nt=True)
        self.assertIn("Microsoft Edge", h)
        self.assertNotIn("apt", h)

    def test_firefox_obwohl_edge_da_ist_nennt_die_einstellung(self):
        h = self._hinweis("auto", "firefox", [("firefox", "f"), ("edge", "e")], nt=True)
        self.assertIn("Einstellungen → Browser", h)
        self.assertIn("Microsoft Edge", h)

    def test_kein_hinweis_bei_chromium_oder_bei_ausdruecklicher_wahl(self):
        self.assertEqual(self._hinweis("auto", "chromium", [("chromium", "c")]), "")
        self.assertEqual(self._hinweis("auto", "edge", [("edge", "e")]), "")
        self.assertEqual(self._hinweis("firefox", "firefox", [("firefox", "f")]), "")
        self.assertEqual(self._hinweis("standard", "standard", []), "")

    def test_open_ui_traegt_den_hinweis_in_den_letzten_start_ein(self):
        with unittest.mock.patch.object(B, "browser_plan", lambda *a, **k: [("firefox", "/usr/bin/firefox")]), \
                unittest.mock.patch.object(B, "_ist_windows", lambda: False), \
                unittest.mock.patch.object(B.subprocess, "Popen", lambda cmd, **kw: None):
            info = B.open_ui("http://127.0.0.1:1/", "auto")
        self.assertIn("apt install chromium", info["hinweis"])

    def test_installer_bietet_chromium_an(self):
        text = (HERE / "install.sh").read_bytes().decode("utf-8")
        self.assertIn("OPT_PAKETE=(chromium libreoffice ghostscript)", text)
        self.assertRegex(text, r'OPT_TEXTE=\("Chromium - ')
        self.assertIn("paket_da chromium", text)


@unittest.skipIf(os.name == "nt", "install.sh läuft nur unter Linux (bash); unter Windows gibt es kein echtes bash")
class TestInstallerTrockenlauf(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="bb_inst_"))
        self.addCleanup(shutil.rmtree, self.home, True)

    def _lauf(self, *args, eingabe=""):
        env = {k: v for k, v in os.environ.items() if not k.startswith("XDG_")}
        env.update(HOME=str(self.home), DISPLAY="", WAYLAND_DISPLAY="")
        return subprocess.run(["bash", str(HERE / "install.sh"), *args], input=eingabe, capture_output=True, text=True,
                              env=env, timeout=60, check=False)

    @unittest.skipIf(getattr(os, "geteuid", lambda: 1)() == 0, "Der Installer verweigert root absichtlich")
    def test_trockenlauf_aendert_nichts_und_zeigt_alle_schritte(self):
        r = self._lauf("--text", "--trocken", eingabe="\nj\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        for teil in ("[trocken] Programm kopieren", "[trocken] Umgebung", "[trocken] Menüeintrag", "Nichts wurde verändert"):
            self.assertIn(teil, r.stdout)
        self.assertEqual(list(self.home.rglob("*")), [], "der Trockenlauf darf nichts anlegen")

    def test_unbekannter_schalter_und_hilfe(self):
        self.assertEqual(self._lauf("--gibtsnicht").returncode, 2)
        r = self._lauf("--hilfe")
        self.assertEqual(r.returncode, 0)
        self.assertIn("--deinstallieren", r.stdout)

    def test_skript_hat_gueltige_syntax(self):
        r = subprocess.run(["bash", "-n", str(HERE / "install.sh")], capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_installer_nimmt_nur_noetige_pakete_und_kein_root(self):
        text = _roh("install.sh")
        for p in ("python3-venv", "tesseract-ocr-deu", "xdg-utils"):
            self.assertIn(p, text)
        self.assertNotIn("python3-tk", text)                      # der Code nutzt tkinter nirgends
        self.assertNotIn("sane-utils", text)                      # Scan-Modul spricht eSCL direkt
        self.assertIn('[ "$(id -u)" -eq 0 ]', text)


@unittest.skipIf(os.name == "nt", "install.sh läuft nur unter Linux (bash); unter Windows gibt es kein echtes bash")
@unittest.skipUnless(shutil.which("apt-get"), "Die Auswahl der Zusatzprogramme erscheint nur auf Systemen mit apt")
@unittest.skipIf(getattr(os, "geteuid", lambda: 1)() == 0, "Der Installer verweigert root absichtlich")
class TestInstallerAbbruch191(unittest.TestCase):
    """1.9.1 (Nutzer, Debian 13/KDE, 20.12.2026): Der erste Lauf brach an der Auswahl der Zusatzprogramme ab (Strg+C oder Fenster
    geschlossen) und hinterliess kein Protokoll, das den Abbruch benannte. Jetzt schreibt der Installer einen Protokolleintrag und sagt,
    dass nichts installiert wurde. Red/Green: scheiterte gegen 1.9.0."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="bb_abbr_"))
        self.addCleanup(shutil.rmtree, self.home, True)

    def _abbrechen(self, sig):
        import select
        import signal
        env = {k: v for k, v in os.environ.items() if not k.startswith("XDG_")}
        env.update(HOME=str(self.home), DISPLAY="", WAYLAND_DISPLAY="")
        p = subprocess.Popen(["bash", str(HERE / "install.sh"), "--text"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, env=env, start_new_session=True)       # eigene Prozessgruppe wie ein Terminal
        self.addCleanup(lambda: p.poll() is None and os.killpg(p.pid, signal.SIGKILL))
        ausgabe, ende = b"", time.time() + 30
        while b"Enter = keine" not in ausgabe and time.time() < ende:
            if select.select([p.stdout], [], [], 0.5)[0]:
                teil = os.read(p.stdout.fileno(), 4096)
                if not teil:
                    break
                ausgabe += teil
        self.assertIn(b"Enter = keine", ausgabe, ausgabe.decode("utf-8", "replace"))        # der Installer wartet an der Auswahl
        os.killpg(p.pid, {"INT": signal.SIGINT, "HUP": signal.SIGHUP}[sig])
        try:
            rest, _ = p.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            self.fail("Der Installer beendet sich nach dem Signal nicht")
        return p.returncode, (ausgabe + (rest or b"")).decode("utf-8", "replace")

    def _protokoll(self):
        return (self.home / ".local" / "share" / "Babierlos" / "installer.log").read_text(encoding="utf-8")

    def test_strg_c_an_der_auswahl_wird_protokolliert_und_erklaert(self):
        code, aus = self._abbrechen("INT")
        self.assertEqual(code, 130, aus)
        self.assertIn("Abbruch durch den Nutzer", self._protokoll())
        self.assertIn("vor der Zustimmung", self._protokoll())
        self.assertIn("Es wurde nichts installiert", aus)

    def test_fenster_schliessen_wird_protokolliert(self):
        code, _ = self._abbrechen("HUP")
        self.assertEqual(code, 130)
        self.assertIn("Abbruch durch den Nutzer", self._protokoll())

    def test_nach_dem_abbruch_ist_nichts_installiert(self):
        self._abbrechen("INT")
        share = self.home / ".local" / "share"
        self.assertFalse((share / "Babierlos" / "programm").exists())
        self.assertFalse((share / "Babierlos" / "venv").exists())
        self.assertFalse((share / "applications" / "babierlos.desktop").exists())

    def test_text_nennt_den_stand_nach_der_zustimmung(self):
        text = _roh("install.sh")
        for schritt in ("Systempakete", "Programm kopieren", "Python-Umgebung", "Menüeintrag"):
            self.assertRegex(text, rf'STAND="{schritt}"')
        self.assertIn("Schon Erledigtes bleibt bestehen", text)


class TestUebersetzungsschutz171(unittest.TestCase):
    """1.7.1 (15.12.2026, Debian 13/KDE): Chromium bot die Übersetzung an und übersetzte Seitentitel und Oberfläche („Babyless BL“).
    Damit passte der Fenstertitel nicht mehr zur KWin-Suche, und das Programm meldete „läuft bereits – in der Taskleiste anklicken“,
    obwohl es das Fenster nicht fand. Red/Green: alle Tests dieser Klasse scheiterten gegen 1.7.0."""

    def test_seite_verbietet_die_uebersetzung(self):
        html = _roh("web", "index.html")
        self.assertRegex(html, r'<html[^>]*\btranslate="no"')
        self.assertRegex(html, r'<meta\s+name="google"\s+content="notranslate"')

    def test_seitensprache_folgt_der_oberflaechensprache(self):
        js = _roh("web", "app.js")
        self.assertIn("document.documentElement.lang", js)
        self.assertRegex(js, r"documentElement\.lang\s*=\s*S\.sprache\s*===\s*'en'\s*\?\s*'en'\s*:\s*'de'")

    def test_chromium_bekommt_beide_uebersetzungs_schalter(self):
        with tempfile.TemporaryDirectory() as d, unittest.mock.patch.dict(os.environ, {"BABIERLOS_DATA_DIR": d}):
            args = B.chromium_profil_args()
        schalter = [a for a in args if a.startswith("--disable-features=")]
        self.assertEqual(len(schalter), 1)                       # mehrere --disable-features-Angaben: nur die letzte gilt
        self.assertIn("Translate", schalter[0].split("=", 1)[1].split(","))
        self.assertIn("TranslateUI", schalter[0].split("=", 1)[1].split(","))

    def _kwin(self, fenster):
        """Führt das KWin-Skript in node gegen ein Fensterlisten-Mock aus; liefert (Treffer, Liste der aktivierten Titel)."""
        node = shutil.which("node")
        if not node:
            self.skipTest("kein node")
        skript = T.kwin_skript(T.FENSTER_TITEL, "marke-test")
        pruef = ("var aktiv = []; var W = " + __import__("json").dumps(fenster) + ";\n"
                 "var workspace = { windowList: function () { return W; } };\n"
                 "Object.defineProperty(workspace, 'activeWindow', { set: function (w) { aktiv.push(w.caption); }, get: function () { return null; } });\n"
                 "var print = function (s) { console.log(s); };\n" + skript + "\nconsole.log('AKTIV=' + JSON.stringify(aktiv));\n")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t.js"
            p.write_text(pruef, encoding="utf-8")
            r = subprocess.run([node, str(p)], capture_output=True, text=True, timeout=20)
        self.assertEqual(r.returncode, 0, r.stderr[:300])
        m = re.search(r"Treffer=(\d+)", r.stdout)
        a = re.search(r"AKTIV=(.*)", r.stdout)
        return int(m.group(1)), __import__("json").loads(a.group(1))

    def test_titel_passt_wie_bisher(self):
        n, aktiv = self._kwin([{"caption": "Babierlos", "resourceClass": "chromium"},
                               {"caption": "Anderes – Chromium", "resourceClass": "chromium"}])
        self.assertEqual((n, aktiv), (1, ["Babierlos"]))

    def test_uebersetzter_titel_wird_ueber_die_fensterklasse_gefunden(self):
        n, aktiv = self._kwin([{"caption": "Babyless BL", "resourceClass": "chrome-127.0.0.1__-Default"},
                               {"caption": "Claude – Chromium", "resourceClass": "chromium"}])
        self.assertEqual((n, aktiv), (1, ["Babyless BL"]))

    def test_handbuch_und_fremde_tabs_zaehlen_nicht(self):
        """22.12.2026: nur das Programmfenster, nicht Handbuch oder ein Tab, der mit „Babierlos“ beginnt."""
        for caption, klasse in (("Babierlos – Handbuch (Version 1.11.2)", "chrome-127.0.0.1__handbuch-Default"),
                                ("Babierlos – Handbuch (Version 1.11.2) - Chromium", "chromium"),
                                ("Babierlos — Claude", "chromium"),
                                ("Babierlos - Claude - Google Chrome", "google-chrome")):
            with self.subTest(caption=caption):
                n, _aktiv = self._kwin([{"caption": caption, "resourceClass": klasse}])
                self.assertEqual(n, 0)

    def test_fremde_fenster_und_nicht_browser_bleiben_unberuehrt(self):
        n, aktiv = self._kwin([{"caption": "Babyless BL", "resourceClass": "konsole"},
                               {"caption": "Claude – Chromium", "resourceClass": "chromium"},
                               {"caption": "Seite", "resourceClass": "firefox"}])
        self.assertEqual((n, aktiv), (0, []))


class TestKwinGleichzeitig172(unittest.TestCase):
    """1.7.2 (15.12.2026, Debian 13/KDE): Ein Doppelklick auf das Symbol im Infobereich löst zwei Rückrufe in zwei Threads aus. Beide luden
    das KWin-Skript unter demselben Namen (Laden und Entladen überschnitten sich); eines schlug fehl, und das Programm meldete
    „läuft bereits – in der Taskleiste anklicken“, obwohl das Fenster nach vorn kam. Ein Einzelklick ging. Red/Green."""

    def test_gleichzeitige_aufrufe_laufen_nacheinander(self):
        import threading as th
        z = {"aktiv": 0, "max": 0, "aufrufe": 0}
        m = th.Lock()

        def fake_lauf(titel, _nur_titel=False):
            with m:
                z["aktiv"] += 1
                z["aufrufe"] += 1
                z["max"] = max(z["max"], z["aktiv"])
            time.sleep(0.05)                                      # Überschneidung ermöglichen
            with m:
                z["aktiv"] -= 1
            return True

        erg = []
        with unittest.mock.patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "KDE"}), unittest.mock.patch.object(T, "_kwin_lauf", fake_lauf):
            ts = [th.Thread(target=lambda: erg.append(T._fenster_nach_vorn_kwin())) for _ in range(3)]
            for x in ts:
                x.start()
            for x in ts:
                x.join(20)
        self.assertEqual(erg, [True, True, True])              # jeder Aufruf bekommt sein eigenes, richtiges Ergebnis
        self.assertEqual(z["aufrufe"], 3)
        self.assertEqual(z["max"], 1)                          # nie zwei KWin-Skripte gleichzeitig

    def test_nicht_kde_bleibt_false_ohne_sperre(self):
        with unittest.mock.patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "GNOME"}):
            self.assertFalse(T._fenster_nach_vorn_kwin())


if __name__ == "__main__":
    unittest.main()


class TestInstallerLaedtNeuePakete1110(unittest.TestCase):
    def test_update_laedt_fehlende_pakete_nach(self):
        """21.12.2026 (Debian, Update von 1.9.x): Die vorhandene Umgebung erfüllte die Mindestpakete, darum lud der
        Installer nichts; cryptography (nur für die Handy-Übergabe, nicht in PAKET_MINDEST) fehlte. Jetzt lädt er bei
        vorhandener Umgebung fehlende Pakete aus requirements.txt nach, ohne abzubrechen."""
        text = _roh("install.sh")
        teil = text.split("# ---------------------------------------------------------------- 3. Python-Umgebung", 1)[1].split("# ----", 1)[0]
        self.assertIn("else", teil)
        self.assertIn('lauf "fehlende Pakete nachladen" "$VENV/bin/python" -m pip install -r "$ZIEL/requirements.txt"', teil)
        nach = teil.split('lauf "fehlende Pakete nachladen"', 1)[1]
        self.assertNotIn("abbruch", nach.split("fi", 1)[0])
        self.assertIn("cryptography", (HERE / "requirements.txt").read_text(encoding="utf-8"))


class TestSystempaket1120(TB.TmpCase):
    """1.12.0 (Debian-Test 23.12.2026): Die .deb-Fassung zeigte Windows-Installer, „soffice.exe“, „./install.sh“ und „Explorer“."""

    def _komp(self, linux, deb):
        app = B.App(K.Settings(self.tmp / "einst.json"))
        mods = {"Pillow": "13.0.0", "pypdfium2": "5", "pypdf": "7.4.2", "pi-heif": "1.4.0"}
        with unittest.mock.patch.object(K, "ist_linux", lambda: linux), \
                unittest.mock.patch.object(K, "ist_systempaket", lambda ordner=None: deb), \
                unittest.mock.patch.object(app, "office_info", lambda: {"verfuegbar": False}), \
                unittest.mock.patch.object(app, "ghostscript_info",
                                           lambda: {"verfuegbar": False, "zu_alt": False, "installierbar": False}):
            return {k["id"]: k for k in app.komponenten(mods, {"version": "tesseract 5.5.0", "sprachen": ["deu"]})}

    def test_systempaket_wird_am_ordner_erkannt(self):
        with unittest.mock.patch.object(K, "ist_linux", lambda: True):
            self.assertTrue(K.ist_systempaket("/usr/lib/babierlos"))
            self.assertFalse(K.ist_systempaket(self.tmp))
        with unittest.mock.patch.object(K, "ist_linux", lambda: False):
            self.assertFalse(K.ist_systempaket("/usr/lib/babierlos"))

    def test_linux_systempruefung_ohne_windows_wege(self):
        for deb in (False, True):
            k = self._komp(True, deb)
            for kid in ("python", "tesseract", "deu", "libreoffice", "ghostscript"):
                with self.subTest(deb=deb, kid=kid):
                    self.assertEqual([], k[kid]["links"])
                    text = k[kid].get("anleitung", "") + k[kid]["zweck"]
                    self.assertNotRegex(text, r"Installer \(Windows|soffice\.exe|EXE|UB Mannheim|Administratorrechte")
            self.assertIn("sudo apt install libreoffice", k["libreoffice"]["anleitung"])
            self.assertIn("sudo apt install ghostscript", k["ghostscript"]["anleitung"])

    def test_windows_systempruefung_unveraendert(self):
        k = self._komp(False, False)
        for kid in ("python", "tesseract", "deu", "libreoffice", "ghostscript"):
            self.assertTrue(k[kid]["links"], kid)
        self.assertIn("Windows 64-bit", k["libreoffice"]["anleitung"])

    def test_systempaket_installiert_nie_mit_pip(self):
        k = self._komp(True, True)
        for kid in ("pillow", "pypdfium2", "pypdf", "pi-heif"):
            self.assertEqual("", k[kid]["befehl"], kid)
            self.assertFalse(k[kid]["installierbar"], kid)
        app = B.App(K.Settings(self.tmp / "einst2.json"))
        with unittest.mock.patch.object(K, "ist_systempaket", lambda ordner=None: True), \
                unittest.mock.patch.object(B.subprocess, "run") as lauf:
            with self.assertRaises(K.ArchiveError):
                app.install_package("pypdf")
        lauf.assert_not_called()

    def test_handy_meldung_nennt_im_systempaket_nicht_install_sh(self):
        app = B.App(K.Settings(self.tmp / "einst.json"))
        with unittest.mock.patch.object(B.sys, "platform", "linux"), \
                unittest.mock.patch.object(K, "ist_systempaket", lambda ordner=None: True):
            text = app._handy_fehlertext("cryptography")
        self.assertNotIn("install.sh", text)
        self.assertIn(".deb", text)

    def test_versionsdatei_kennt_download_deb(self):
        url = "https://replikant.net/babierlos_version.json"
        d = {"format": "replikant-version", "format_version": 1, "programm": "Babierlos", "version": "99.0",
             "download_deb": "https://replikant.net/get/babierlos_99.0_amd64.deb"}
        self.assertEqual(d["download_deb"], B.U.versionsdatei_pruefen(d, url)["download_deb"])
        for falsch in ("https://boese.example/x.deb", "https://replikant.net/get/x.zip"):
            self.assertEqual("", B.U.versionsdatei_pruefen(dict(d, download_deb=falsch), url)["download_deb"])
        erzeugt = B.U.versionsdatei_erzeugen("", download_deb=d["download_deb"])
        self.assertEqual(d["download_deb"], erzeugt["download_deb"])

    def test_linux_texte(self):
        for code in ("de", "en"):
            s = B.SP.lade(code)
            for k in ("einst.umzug_text", "det.90", "bp.83", "si.110", "einst.39", "einst.41", "einst.pfad_tesseract",
                      "bn.24", "bn.26"):
                with self.subTest(code=code, k=k):
                    self.assertNotRegex(s[k + "_lin"], r"Windows|Explorer|\.exe|\bEXE\b|BitLocker")
                    self.assertIn(f"tx('{k}_lin')", _roh("web", "app.js"))
        de = B.SP.lade("de")["autostart.14_lin"]
        self.assertIn("ohne Fenster", de)
        self.assertNotIn("öffnet sein Fenster;", de)

    def test_weitere_linux_texte(self):
        js = Path(__file__).with_name("web").joinpath("app.js").read_bytes().decode("utf-8")   # roh, ohne Texteinsetzung der Tests
        for code in ("de", "en"):
            d = json.loads(Path(__file__).with_name("sprachen").joinpath(code + ".json").read_text(encoding="utf-8"))
            for k in ("si.112", "upd2.62", "kn.einst.tesseract_pfad", "kn.einst.libreoffice_pfad", "kn.einst.gs_pfad"):
                self.assertNotRegex(d.get(k + "_lin", "Windows"), r"Windows|\.exe|\.bat", f"{code} {k}")
        for k in ("si.112", "upd2.62"):
            self.assertIn(f"tx('{k}_lin')", js)
        with unittest.mock.patch.object(K, "ist_linux", lambda: True):
            self.assertNotIn(".exe", K.EINST_NAMEN["libreoffice_pfad"])

    def test_handbuch_nennt_paket_installation(self):
        for datei, code in (("Handbuch.html", "de"), ("Handbuch.en.html", "en")):
            sp = B.SP.lade(code)
            hb = Path(__file__).with_name(datei).read_text(encoding="utf-8")
            with self.subTest(datei=datei):
                self.assertIn(sp["upd.21_deb"], hb)
                self.assertIn("/usr/lib/babierlos/start_babierlos.sh", hb)

    def test_faellig_kasten_bricht_um(self):
        web = Path(__file__).with_name("web")
        self.assertIn("banner faellb ", web.joinpath("app.js").read_text(encoding="utf-8"))
        css = web.joinpath("app.css").read_text(encoding="utf-8")
        self.assertIn(".banner.faellb { flex-wrap: wrap; }", css)
        self.assertIn(".banner.faellb span { flex: 1 1 220px; }", css)
