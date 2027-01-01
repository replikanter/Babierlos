"""Tests fuer den Scan-Dienst von Babierlos (ab 0.10.0): Einstellungen, Routen, Ablauf mit simuliertem Scanner.

Der simulierte Scanner (HTTP/HTTPS auf 127.0.0.1) und die Test-Zertifikate stammen aus test_babierlos_scan.py.
"""
import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from typing import Any

import babierlos as B
import babierlos_kern as K
import babierlos_scandienst as SD
import test_babierlos_scan as T
import babierlos_sprache as SP

_SYSTEMSPRACHE_ORIGINAL = SP.system_sprache


def setUpModule():
    # 1.5.0: Rückfallsprache ist Englisch; diese Tests prüfen deutsche Wortlaute und dürfen nicht von der Rechnersprache abhängen
    SP.system_sprache = lambda: "de"


def tearDownModule():
    SP.system_sprache = _SYSTEMSPRACHE_ORIGINAL


def _mit_texten(pfad):
    """web/*.js lesen; tx('schluessel') durch den deutschen Wortlaut ersetzen (Entwurf 1.4.0), txn() bleibt stehen."""
    import re
    text = Path(pfad).read_text(encoding="utf-8")
    de = json.loads((Path(__file__).parent / "sprachen" / "de.json").read_text(encoding="utf-8"))
    return re.sub(r"\btx\('([a-z0-9_.]+)'(?:\s*,\s*(\{(?:[^{}]|\{[^{}]*\})*\}))?\)", lambda m: "'" + de[m.group(1)].replace("\\", "\\\\").replace("'", "\\'") + "'", text)


class DienstFall(unittest.TestCase):
    base: Path          # Klassenattribute, in setUpClass gesetzt
    app: B.App
    srv: Any
    port: int

    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp(prefix="bb_scan_"))
        cls.app = B.App(K.Settings(cls.base / "einst.json"))
        cls.app.ocr = None
        cls.app.load_archive(str(cls.base / "archiv"))
        cls.srv = B.make_server(cls.app)
        cls.port = cls.app.port
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        shutil.rmtree(cls.base, ignore_errors=True)

    def setUp(self):
        self.app.update_settings({"scan_aktiv": False, "scan_adresse": "", "scan_zertifikat": "", "scan_zertifikat_fp": "",
                                  "scan_https": True, "scan_port": 443})
        self.m = T.Mock()
        self.srv_scan = None

    def tearDown(self):
        if self.srv_scan:
            self.srv_scan.stop()
        if self.app._scan:
            for sid in list(self.app._scan.sitzungen):
                self.app._scan.verwerfen(sid)

    def scanner(self, zert=None, schluessel=None):
        self.srv_scan = T.Server(self.m, zert, schluessel)
        return self.srv_scan.port

    def req(self, method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        h = {"Host": f"127.0.0.1:{self.port}", "X-BB-Token": self.app.token}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            h["Content-Type"] = "application/json"
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        inhalt = r.read()
        c.close()
        return r.status, inhalt

    def jget(self, path):
        s, b = self.req("GET", path)
        return s, json.loads(b.decode("utf-8"))

    def jpost(self, path, body=None):
        s, b = self.req("POST", path, body if body is not None else {})
        return s, json.loads(b.decode("utf-8"))

    def einschalten(self, port, https=False, **mehr):
        w = {"scan_aktiv": True, "scan_adresse": "127.0.0.1", "scan_port": port, "scan_https": https,
             "scan_quelle": "einzug", "scan_duplex": True, "scan_dpi": 300, "scan_farbe": "farbe"}
        w.update(mehr)
        self.jpost("/api/settings", w)

    def warte_scan(self, sid, ziel=("fertig", "fehler", "leer"), frist=30):
        ende = time.time() + frist
        while time.time() < ende:
            s, d = self.jget(f"/api/scan/status?id={sid}")
            self.assertEqual(s, 200, d)
            if d["status"] in ziel:
                return d
            time.sleep(0.1)
        self.fail("Scan nicht fertig")

    def warte_jobs(self, frist=60):
        ende = time.time() + frist
        while time.time() < ende:
            jobs = self.jget("/api/jobs")[1]["jobs"]
            if jobs and all(j["state"] in ("fertig", "fehler", "abgebrochen") for j in jobs):
                return jobs
            time.sleep(0.2)
        self.fail("Jobs nicht fertig")


class TestAusgeschaltet(DienstFall):
    def test_standard_ist_aus(self):
        self.assertFalse(K.DEFAULT_SETTINGS["scan_aktiv"])
        self.assertFalse(self.app.settings["scan_aktiv"])

    def test_aktionen_gesperrt(self):
        s, d = self.jpost("/api/scan/start", {})
        self.assertEqual(s, 400)
        self.assertIn("ausgeschaltet", d["fehler"])
        self.assertEqual(self.jget("/api/scan/optionen")[0], 400)
        self.assertEqual(self.jpost("/api/scan/uebernehmen", {"id": "0" * 16, "auswahl": [{"nr": 1}]})[0], 400)

    def test_suchen_geht_auch_bei_ausgeschaltetem_modul_und_nur_auf_anfrage(self):
        import babierlos_scan as S
        aufrufe: list = []
        original = S.geraete_suchen
        def falsch_gefunden(*_a, **_k):
            aufrufe.append(1)
            return [{"name": "Testgeraet", "adresse": "192.0.2.7", "vorschlag": {"port": 443, "https": True}}]
        S.geraete_suchen = falsch_gefunden
        try:
            self.assertEqual(aufrufe, [])
            s, d = self.jpost("/api/scan/suchen", {})
        finally:
            S.geraete_suchen = original
        self.assertEqual(s, 200)
        self.assertEqual(d["geraete"][0]["adresse"], "192.0.2.7")
        self.assertEqual(len(aufrufe), 1)
        self.assertFalse(self.app.settings["scan_aktiv"])

    def test_suchen_ohne_netz_gibt_meldung(self):
        import babierlos_scan as S
        original = S.geraete_suchen
        def kaputt(*a, **k):
            raise S.ScanFehler("Im Netzwerk kann nicht gesucht werden (keine Netzwerkverbindung?).")
        S.geraete_suchen = kaputt
        try:
            s, d = self.jpost("/api/scan/suchen", {})
        finally:
            S.geraete_suchen = original
        self.assertEqual(s, 400)
        self.assertIn("nicht gesucht", d["fehler"])

    def test_nichts_wird_geladen(self):
        """Ohne Einschalten wird das Scan-Modul nie geladen und nichts im Netz angesprochen."""
        code = ("import sys, tempfile, pathlib; sys.path.insert(0, '.')\n"
                "import babierlos_kern as K, babierlos as B\n"
                "d = pathlib.Path(tempfile.mkdtemp())\n"
                "app = B.App(K.Settings(d / 'e.json'))\n"
                "dienst = app.scan_dienst(); assert not dienst.aktiv()\n"
                "assert 'babierlos_scan' not in sys.modules, 'Scan-Modul wurde geladen'\n"
                "print('ok')")
        r = subprocess.run([sys.executable, "-c", code], cwd=str(Path(__file__).parent), check=False,   # eigener Interpreter, feste Zeichenkette
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.strip().splitlines()[-1:], ["ok"], r.stdout + r.stderr)


class TestEinrichten(DienstFall):
    def test_pruefen_http(self):
        port = self.scanner()
        s, d = self.jpost("/api/scan/pruefen", {"adresse": "127.0.0.1", "port": port, "https": False})
        self.assertEqual(s, 200, d)
        self.assertTrue(d["ok"])
        self.assertEqual(d["modell"], "Testhersteller TG-1")
        self.assertIn("einzug_duplex", d["optionen"])
        self.assertFalse(self.app.settings["scan_aktiv"])             # prüfen ändert nichts
        self.assertEqual(self.app.settings["scan_adresse"], "")

    def test_pruefen_ungueltige_adresse(self):
        for a in ("", "http://x", "a b", "x/y"):
            self.assertEqual(self.jpost("/api/scan/pruefen", {"adresse": a})[0], 400, a)

    def test_pruefen_nicht_erreichbar(self):
        port = self.scanner()
        self.srv_scan.stop()
        self.srv_scan = None
        s, _ = self.jpost("/api/scan/pruefen", {"adresse": "127.0.0.1", "port": port, "https": False})
        self.assertEqual(s, 400)

    def test_zertifikat_bestaetigen_dann_pruefen(self):
        port = self.scanner(T.ZERT_A, T.SCHLUESSEL_A)
        s, d = self.jpost("/api/scan/pruefen", {"adresse": "127.0.0.1", "port": port, "https": True})
        self.assertEqual(s, 200, d)
        self.assertFalse(d["ok"])
        fp = d["zertifikat"]["fingerprint"]
        self.assertEqual(len(fp), 64)
        self.assertIn("TESTGERAET01", d["zertifikat"]["name"])
        self.assertEqual(self.app.settings["scan_zertifikat"], "")     # noch nichts festgehalten
        # falscher Fingerabdruck wird abgelehnt
        self.assertEqual(self.jpost("/api/scan/vertrauen", {"adresse": "127.0.0.1", "port": port,
                                                            "fingerprint": "0" * 64})[0], 400)
        self.assertEqual(self.app.settings["scan_zertifikat"], "")
        # bestätigter Fingerabdruck wird festgehalten
        s, d2 = self.jpost("/api/scan/vertrauen", {"adresse": "127.0.0.1", "port": port, "fingerprint": fp.upper()})
        self.assertEqual(s, 200, d2)
        self.assertEqual(self.app.settings["scan_zertifikat_fp"], fp)
        s, d3 = self.jpost("/api/scan/pruefen", {"adresse": "127.0.0.1", "port": port, "https": True})
        self.assertTrue(d3["ok"], d3)
        self.assertTrue(d3["https"])
        # Zertifikat wechselt (anderes Gerät/Fremdeingriff): Fehler, kein stilles Vertrauen
        self.srv_scan.stop()
        self.m = T.Mock()
        self.srv_scan = T.Server(self.m, T.ZERT_B, T.SCHLUESSEL_B)
        # gleicher Port ist nicht garantiert -> neuen Port einsetzen
        s, d4 = self.jpost("/api/scan/pruefen", {"adresse": "127.0.0.1", "port": self.srv_scan.port, "https": True})
        self.assertEqual(s, 400)
        self.assertIn("geändert", d4["fehler"])
        self.assertEqual(self.app.settings["scan_zertifikat_fp"], fp)

    def test_zertifikat_vergessen(self):
        port = self.scanner(T.ZERT_A, T.SCHLUESSEL_A)
        fp = self.jpost("/api/scan/pruefen", {"adresse": "127.0.0.1", "port": port, "https": True})[1]["zertifikat"]["fingerprint"]
        self.jpost("/api/scan/vertrauen", {"adresse": "127.0.0.1", "port": port, "fingerprint": fp})
        self.assertEqual(self.jpost("/api/scan/zertifikat-vergessen")[0], 200)
        self.assertEqual(self.app.settings["scan_zertifikat"], "")

    def test_einstellungen_export_ohne_geraetedaten(self):
        self.app.update_settings({"scan_adresse": "geraet.example", "scan_aktiv": True, "scan_dpi": 200})
        exp = K.einstellungen_export(self.app.settings.data)["einstellungen"]
        self.assertIn("scan_dpi", exp)
        plan = K.einstellungen_import_plan({"format": K.EINST_FORMAT, "format_version": 1, "einstellungen": exp},
                                           dict(K.DEFAULT_SETTINGS))
        schluessel = {a["schluessel"] for a in plan["aenderungen"]}
        self.assertIn("scan_dpi", schluessel)                          # Vorlieben werden übertragen
        for k in ("scan_adresse", "scan_aktiv", "scan_zertifikat", "scan_port", "scan_https", "scan_zertifikat_fp"):
            self.assertNotIn(k, schluessel, k)                         # Gerätebezug bleibt auf diesem Rechner
        self.app.update_settings({"scan_dpi": 300, "scan_adresse": "", "scan_aktiv": False})


class TestScanAblauf(DienstFall):
    def test_duplex_vorschau_und_uebernahme(self):
        port = self.scanner()
        self.einschalten(port)
        self.m.seiten = [T.seite("text"), T.seite("oben"), T.seite("text"), T.seite("leer")]
        s, d = self.jpost("/api/scan/start", {})
        self.assertEqual(s, 200, d)
        st = self.warte_scan(d["id"])
        self.assertEqual(st["status"], "fertig", st)
        self.assertEqual([q["nr"] for q in st["seiten"]], [1, 2, 3, 4])
        self.assertEqual([q["leer"] for q in st["seiten"]], [False, False, False, True])
        self.assertEqual([q["rueckseite"] for q in st["seiten"]], [False, True, False, True])
        self.assertTrue(st["vorschau"])
        self.assertTrue(st["leer_entfernen"])
        # Vorschaubild und Volldatei
        s, klein = self.req("GET", f"/api/scan/seite?id={d['id']}&nr=1&w=200")
        self.assertEqual((s, klein[:2]), (200, b"\xff\xd8"))
        s, gross = self.req("GET", f"/api/scan/seite?id={d['id']}&nr=1")
        self.assertGreater(len(gross), len(klein))
        self.assertEqual(self.req("GET", f"/api/scan/seite?id={d['id']}&nr=99")[0], 404)
        # Übernehmen: Leerseite weglassen, Seite 2 drehen
        s, r = self.jpost("/api/scan/uebernehmen", {"id": d["id"], "auswahl": [
            {"nr": 1, "drehung": 0}, {"nr": 2, "drehung": 90}, {"nr": 3, "drehung": 0}]})
        self.assertEqual(s, 200, r)
        self.assertEqual(r["anzahl"], 3)
        jobs = self.warte_jobs()
        self.assertEqual(jobs[-1]["state"], "fertig", jobs[-1])
        docs = self.jget("/api/docs")[1]
        self.assertEqual(docs["total"], 1)
        doc = docs["docs"][0] if "docs" in docs else docs["items"][0]
        self.assertEqual(doc.get("seiten"), 3)
        self.assertEqual(doc.get("quelle"), "Scanner")
        # Sitzung ist verbraucht, Ordner weg
        self.assertEqual(self.jget(f"/api/scan/status?id={d['id']}")[0], 404)
        self.assertEqual(list(Path(self.app.stage_dir).glob("scan_*")), [])
        self.jpost("/api/jobs/clear")

    def test_schwarzweiss_sendet_graustufen_und_liefert_reines_schwarzweiss(self):
        port = self.scanner()
        self.einschalten(port, scan_farbe="sw", scan_duplex=False, scan_leerseiten=True, scan_vorschau=True)
        self.m.seiten = [T.seite("text"), T.seite("leer")]
        s, d = self.jpost("/api/scan/start", {})
        self.assertEqual(s, 200, d)
        st = self.warte_scan(d["id"])
        self.assertEqual(st["status"], "fertig", st)
        self.assertIn("Grayscale8", self.m.gesendet[-1])
        self.assertNotIn("BlackAndWhite1", self.m.gesendet[-1])
        self.assertEqual([q["leer"] for q in st["seiten"]], [False, True])
        s, gross = self.req("GET", f"/api/scan/seite?id={d['id']}&nr=1")
        lo, hi = T.grau_spanne(gross)
        self.assertLess(lo, 12)
        self.assertGreater(hi, 244)
        self.jpost("/api/scan/verwerfen", {"id": d["id"]})

    # ---- 0.10.11: Bildanpassung in der Vorschau (nach dem Scan)
    _mittel = staticmethod(T.grau_mittel)

    def _fertig(self, **einst):
        port = self.scanner()
        self.einschalten(port, scan_vorschau=True, **einst)
        self.m.seiten = [T.seite("text")]
        sid = self.jpost("/api/scan/start", {})[1]["id"]
        st = self.warte_scan(sid)
        self.assertEqual(st["status"], "fertig", st)
        return sid, st

    def test_vorschau_und_import_wenden_die_anpassung_an(self):
        sid, st = self._fertig(scan_farbe="grau", scan_duplex=False)
        self.assertFalse(st["schwarzweiss"])
        _, normal = self.req("GET", f"/api/scan/seite?id={sid}&nr=1&w=300")
        _, hell = self.req("GET", f"/api/scan/seite?id={sid}&nr=1&w=300&h=60&k=0&g=0")
        _, gross = self.req("GET", f"/api/scan/seite?id={sid}&nr=1&h=60")
        _, gross0 = self.req("GET", f"/api/scan/seite?id={sid}&nr=1")
        self.assertGreater(self._mittel(hell), self._mittel(normal) + 5)
        self.assertGreater(self._mittel(gross), self._mittel(gross0) + 5)
        session = self.app.scan_dienst().uebernehmen(sid, [{"nr": 1}], {"helligkeit": 60})
        datei = next((Path(self.app.stage_dir) / session).glob("0001__*.jpg"))
        self.assertAlmostEqual(self._mittel(datei.read_bytes()), self._mittel(gross), delta=2)

    def test_anpassung_je_seite_schlaegt_gesamtwert(self):
        port = self.scanner()
        self.einschalten(port, scan_vorschau=True, scan_farbe="grau", scan_duplex=False)
        self.m.seiten = [T.seite("text"), T.seite("text"), T.seite("text")]
        sid = self.jpost("/api/scan/start", {})[1]["id"]
        self.warte_scan(sid)
        d = self.app.scan_dienst()
        session = d.uebernehmen(sid, [{"nr": 1}, {"nr": 2, "anpassung": {"helligkeit": 60}},
                                      {"nr": 3, "anpassung": {"helligkeit": 0}}], {"helligkeit": -40})
        ordner = Path(self.app.stage_dir) / session
        m = {i: self._mittel(next(ordner.glob(f"{i:04d}__*.jpg")).read_bytes()) for i in (1, 2, 3)}
        self.assertLess(m[1], m[3] - 5)          # Gesamtwert -40 dunkelt Seite 1 ab, Seite 3 hat eigenen Wert 0
        self.assertGreater(m[2], m[3] + 5)       # Seite 2 eigener Wert +60

    def test_status_nennt_tinten_anteil_und_schwelle(self):
        sid, st = self._fertig(scan_farbe="grau", scan_duplex=False, scan_leerseiten=True)
        self.assertEqual(st["leer_schwelle"], 0.085)
        self.assertTrue(all(isinstance(q["tinte"], float) and q["tinte"] >= 0 for q in st["seiten"]), st["seiten"])
        self.assertGreater(st["seiten"][0]["tinte"], 1.0)       # Textseite: deutlich über der Schwelle
        self.jpost("/api/scan/verwerfen", {"id": sid})

    def test_ungueltige_einzelanpassung_wird_abgelehnt(self):
        sid, _ = self._fertig(scan_farbe="grau", scan_duplex=False)
        for schlecht in ("x", {"helligkeit": 500}, {"kontrast": "oben"}):
            self.assertEqual(self.jpost("/api/scan/uebernehmen", {"id": sid, "auswahl": [{"nr": 1, "anpassung": schlecht}]})[0],
                             400, schlecht)
        self.jpost("/api/scan/verwerfen", {"id": sid})

    def test_ungueltige_anpassung_wird_abgelehnt(self):
        sid, _ = self._fertig(scan_farbe="grau", scan_duplex=False)
        for q in ("h=101", "k=-101", "g=abc"):
            self.assertEqual(self.req("GET", f"/api/scan/seite?id={sid}&nr=1&{q}")[0], 400, q)
        for schlecht in ("x", {"helligkeit": 500}, {"gamma": "oben"}, [1]):
            self.assertEqual(self.jpost("/api/scan/uebernehmen", {"id": sid, "auswahl": [{"nr": 1}], "anpassung": schlecht})[0],
                             400, schlecht)
        self.assertEqual(self.jget(f"/api/scan/status?id={sid}")[1]["status"], "fertig")      # Sitzung bleibt erhalten
        self.jpost("/api/scan/verwerfen", {"id": sid})

    def test_schwarzweiss_wird_erst_beim_import_umgewandelt(self):
        sid, st = self._fertig(scan_farbe="sw", scan_duplex=False)
        self.assertTrue(st["schwarzweiss"])
        roh = (Path(self.app.stage_dir) / f"scan_{sid}" / "seite_0001.jpg").read_bytes()
        self.assertGreater(len(T.grau_werte(roh)), 20)      # Graustufen als Grundlage
        session = self.app.scan_dienst().uebernehmen(sid, [{"nr": 1}])               # ohne Anpassung: trotzdem Schwarzweiß
        datei = next((Path(self.app.stage_dir) / session).glob("0001__*.jpg"))
        lo, hi = T.grau_spanne(datei.read_bytes())
        self.assertLess(lo, 12)
        self.assertGreater(hi, 244)

    def test_start_sendet_keine_gespeicherten_bildwerte_mehr(self):
        port = self.scanner()
        self.einschalten(port, scan_helligkeit=40, scan_kontrast=-30, scan_duplex=False, scan_vorschau=True)
        self.m.seiten = [T.seite("text")]
        sid = self.jpost("/api/scan/start", {})[1]["id"]
        self.warte_scan(sid)
        self.assertNotIn("Brightness", self.m.gesendet[-1])
        self.assertNotIn("Contrast", self.m.gesendet[-1])
        self.jpost("/api/scan/verwerfen", {"id": sid})

    def test_auswahl_wird_geprueft(self):
        port = self.scanner()
        self.einschalten(port)
        self.m.seiten = [T.seite("text"), T.seite("text")]
        sid = self.jpost("/api/scan/start", {})[1]["id"]
        self.warte_scan(sid)
        for schlecht in ([], "x", [{"nr": 1}, {"nr": 1}], [{"nr": 7}], [{"nr": 1, "drehung": 45}],
                         [{"nr": "a"}], ["x"], [{"nr": 1, "drehung": "oben"}]):
            self.assertEqual(self.jpost("/api/scan/uebernehmen", {"id": sid, "auswahl": schlecht})[0], 400, schlecht)
        self.assertEqual(self.jpost("/api/scan/verwerfen", {"id": sid})[0], 200)
        self.assertEqual(self.jget(f"/api/scan/status?id={sid}")[0], 404)

    def test_verwerfen_loescht_ordner(self):
        port = self.scanner()
        self.einschalten(port)
        self.m.seiten = [T.seite("text")]
        sid = self.jpost("/api/scan/start", {"quelle": "flachbett"})[1]["id"]
        self.warte_scan(sid)
        self.assertTrue((Path(self.app.stage_dir) / f"scan_{sid}").is_dir())
        self.jpost("/api/scan/verwerfen", {"id": sid})
        self.assertFalse((Path(self.app.stage_dir) / f"scan_{sid}").exists())

    def test_ungueltige_sitzung(self):
        port = self.scanner()
        self.einschalten(port)
        for sid in ("../x", "zzzz", "0" * 16):
            self.assertEqual(self.jget(f"/api/scan/status?id={sid}")[0], 404, sid)
            self.assertEqual(self.req("GET", f"/api/scan/seite?id={sid}&nr=1")[0], 404, sid)

    def test_einzug_leer_gibt_meldung(self):
        port = self.scanner()
        self.einschalten(port)
        self.m.adf = ["ScannerAdfEmpty"]
        sid = self.jpost("/api/scan/start", {})[1]["id"]
        # Wartezeit des Moduls (8 s) abwarten
        st = self.warte_scan(sid, frist=40)
        self.assertEqual(st["status"], "fehler")
        self.assertIn("kein Papier", st["meldung"])

    def test_nichts_gescannt(self):
        port = self.scanner()
        self.einschalten(port)
        self.m.seiten = []
        self.m.job_state = "Aborted"
        sid = self.jpost("/api/scan/start", {"quelle": "flachbett"})[1]["id"]
        st = self.warte_scan(sid)
        self.assertEqual(st["status"], "fehler")
        self.assertIn("keine Seite", st["meldung"])

    def test_zweiter_scan_waehrend_laufend(self):
        port = self.scanner()
        self.einschalten(port)
        self.m.seiten = [T.seite("text"), T.seite("text")]
        self.m.pause = 0.6
        sid = self.jpost("/api/scan/start", {})[1]["id"]
        s, d = self.jpost("/api/scan/start", {})
        self.assertEqual(s, 400)
        self.assertIn("läuft schon", d["fehler"])
        self.warte_scan(sid)

    def test_abbrechen_behaelt_gescannte_seiten(self):
        port = self.scanner()
        self.einschalten(port, scan_duplex=False)
        self.m.seiten = [T.seite("text")] * 6
        self.m.pause = 0.5
        sid = self.jpost("/api/scan/start", {})[1]["id"]
        ende = time.time() + 20
        while time.time() < ende and self.jget(f"/api/scan/status?id={sid}")[1]["anzahl"] < 1:
            time.sleep(0.05)
        self.assertEqual(self.jpost("/api/scan/abbrechen", {"id": sid})[0], 200)
        st = self.warte_scan(sid)
        self.assertEqual(st["status"], "fertig", st)
        self.assertTrue(st["abgebrochen"])
        self.assertTrue(1 <= len(st["seiten"]) < 6, st["seiten"])
        self.assertTrue(any("abgebrochen" in w for w in st["warnungen"]))

    def test_einstellungen_werden_beachtet(self):
        port = self.scanner()
        self.einschalten(port, scan_duplex=True, scan_rueckseiten_drehen=False, scan_leerseiten=False, scan_vorschau=False)
        self.m.seiten = [T.seite("text"), T.seite("leer")]
        sid = self.jpost("/api/scan/start", {})[1]["id"]
        st = self.warte_scan(sid)
        self.assertEqual([q["gedreht"] for q in st["seiten"]], [0, 0])
        self.assertEqual([q["leer"] for q in st["seiten"]], [False, False])      # Erkennung aus
        self.assertFalse(st["vorschau"])
        self.assertIn("<scan:Duplex>true</scan:Duplex>", self.m.gesendet[0])

    def test_format_zweck_und_bildwerte_gehen_ans_geraet(self):
        port = self.scanner()
        self.einschalten(port, scan_duplex=False, scan_quelle="flachbett")
        self.m.seiten = [T.seite("text")]
        sid = self.jpost("/api/scan/start", {"format": "a5", "zweck": "foto", "helligkeit": 50, "kontrast": -50,
                                             "gamma": 40})[1]["id"]
        self.assertEqual(self.warte_scan(sid)["status"], "fertig")
        x = self.m.gesendet[-1]
        self.assertIn("<pwg:Width>1748</pwg:Width><pwg:Height>2480</pwg:Height>", x)
        self.assertIn("<scan:Intent>Photo</scan:Intent>", x)
        self.assertIn("<scan:Brightness>1500</scan:Brightness>", x)
        self.assertIn("<scan:Contrast>400</scan:Contrast>", x)
        self.assertNotIn("Gamma", x)                                  # das Gerät meldet kein Gamma -> nicht gesendet
        self.jpost("/api/scan/verwerfen", {"id": sid})

    def test_standard_sendet_nichts_zusaetzliches(self):
        port = self.scanner()
        self.einschalten(port, scan_duplex=False, scan_quelle="flachbett")
        self.m.seiten = [T.seite("text")]
        sid = self.jpost("/api/scan/start", {})[1]["id"]
        self.warte_scan(sid)
        x = self.m.gesendet[-1]
        self.assertIn("<pwg:Width>2480</pwg:Width><pwg:Height>3507</pwg:Height>", x)
        for roh in ("Intent", "Brightness", "Contrast", "Gamma"):
            self.assertNotIn(roh, x)
        self.jpost("/api/scan/verwerfen", {"id": sid})

    def test_auto_nimmt_volle_flaeche(self):
        port = self.scanner()
        self.einschalten(port, scan_duplex=False, scan_quelle="flachbett", scan_format="auto")
        self.m.seiten = [T.seite("text")]
        sid = self.jpost("/api/scan/start", {})[1]["id"]
        self.warte_scan(sid)
        self.assertIn("<pwg:Width>2550</pwg:Width><pwg:Height>3507</pwg:Height>", self.m.gesendet[-1])
        self.jpost("/api/scan/verwerfen", {"id": sid})

    def test_zweck_nicht_unterstuetzt_gibt_meldung(self):
        port = self.scanner()
        self.einschalten(port, scan_duplex=False)                       # Einzug meldet keinen Zweck
        sid = self.jpost("/api/scan/start", {"zweck": "foto"})[1]["id"]
        st = self.warte_scan(sid)
        self.assertEqual(st["status"], "fehler")
        self.assertIn("Foto", st["meldung"])

    def test_ungueltige_zusatzwerte(self):
        port = self.scanner()
        self.einschalten(port)
        for schlecht in ({"format": "a3"}, {"zweck": "bunt"}, {"helligkeit": 101}, {"gamma": "x"}, {"kontrast": -101}):
            self.assertEqual(self.jpost("/api/scan/start", schlecht)[0], 400, schlecht)

    def test_einstellungen_zusatz_werden_geprueft(self):
        for k, v in (("scan_format", "a3"), ("scan_zweck", "x"), ("scan_helligkeit", 101), ("scan_gamma", True)):
            self.assertEqual(self.jpost("/api/settings", {k: v})[0], 400, k)
        self.assertEqual(self.jpost("/api/settings", {"scan_format": "a5", "scan_zweck": "foto", "scan_gamma": -20})[0], 200)
        self.jpost("/api/settings", {"scan_format": "a4", "scan_zweck": "", "scan_gamma": 0})

    def test_leer_schwelle_ist_einstellbar_und_wirkt(self):
        """0.10.15: Die Schwelle kommt aus der Einstellung (Prozent) und bestimmt die Markierung."""
        sid, st = self._fertig(scan_farbe="grau", scan_duplex=False, scan_leerseiten=True, scan_leer_schwelle=0.0)
        self.assertEqual(st["leer_schwelle"], 0.0)
        self.assertFalse(any(q["leer"] for q in st["seiten"]), st["seiten"])
        self.jpost("/api/scan/verwerfen", {"id": sid})
        self.jpost("/api/settings", {"scan_leer_schwelle": 0.085})

    def test_hohe_leer_schwelle_markiert_nach_messwert(self):
        sid, st = self._fertig(scan_farbe="grau", scan_duplex=False, scan_leerseiten=True, scan_leer_schwelle=5.0)
        self.assertEqual(st["leer_schwelle"], 5.0)
        self.assertEqual([q["leer"] for q in st["seiten"]], [q["tinte"] < 5.0 for q in st["seiten"]])
        self.jpost("/api/scan/verwerfen", {"id": sid})
        self.jpost("/api/settings", {"scan_leer_schwelle": 0.085})

    def test_leer_schwelle_wird_geprueft(self):
        for v in (-0.1, 5.1, True, "abc", float("nan")):
            self.assertEqual(self.jpost("/api/settings", {"scan_leer_schwelle": v})[0], 400, v)
        self.assertEqual(self.jpost("/api/settings", {"scan_leer_schwelle": "0,1"})[0], 200)
        self.assertEqual(self.app.settings["scan_leer_schwelle"], 0.1)
        self.jpost("/api/settings", {"scan_leer_schwelle": 0.085})

    def test_optionen_nennt_bildwerte(self):
        port = self.scanner()
        self.einschalten(port)
        s, d = self.jget("/api/scan/optionen")
        self.assertEqual(s, 200, d)
        self.assertEqual(d["bildwerte"], ["helligkeit", "kontrast"])
        self.assertEqual(d["optionen"]["flachbett"]["intents"], ["dokument", "foto"])

    def test_dienst_loescht_keine_alten_scan_ordner(self):
        """0.14.8: Bis 0.14.7 löschte der Dienst Scan-Ordner, die älter als ein Tag waren (einzige Kopie der Seiten)."""
        alt = Path(self.app.stage_dir) / "scan_deadbeefdeadbeef"
        alt.mkdir(parents=True, exist_ok=True)
        (alt / "seite_0001.jpg").write_bytes(b"\xff\xd8x")
        zwei_tage = time.time() - 2 * 86400
        os.utime(alt / "seite_0001.jpg", (zwei_tage, zwei_tage))
        os.utime(alt, (zwei_tage, zwei_tage))
        SD.Dienst(self.app)
        self.assertTrue((alt / "seite_0001.jpg").exists())
        shutil.rmtree(alt, ignore_errors=True)


PEM_A = "-----BEGIN CERTIFICATE-----\nQUJD\n-----END CERTIFICATE-----"
PEM_B = "-----BEGIN CERTIFICATE-----\nREVG\n-----END CERTIFICATE-----"
FP_A = "a" * 64
FP_B = "b" * 64


class TestScannerWechsel0149(DienstFall):
    """Red/Green (Debian, 10.12.2026): Wechsel von Epson (https, Zertifikat) auf HP löste „Zertifikat des Geräts hat sich geändert“ aus."""

    def _setze(self, adresse="192.168.1.3"):
        self.app.update_settings({"scan_adresse": adresse, "scan_zertifikat": PEM_A, "scan_zertifikat_fp": FP_A})
        self.assertEqual(self.app.settings["scan_zertifikat"], PEM_A)

    def test_andere_adresse_verwirft_das_festgehaltene_zertifikat(self):
        self._setze()
        self.app.update_settings({"scan_adresse": "192.168.1.208"})
        self.assertEqual(self.app.settings["scan_zertifikat"], "")
        self.assertEqual(self.app.settings["scan_zertifikat_fp"], "")

    def test_andere_adresse_mit_unveraendert_mitgeschicktem_zertifikat_verwirft_es_auch(self):
        self._setze()
        self.app.update_settings({"scan_adresse": "fd28::1", "scan_zertifikat": PEM_A, "scan_zertifikat_fp": FP_A})
        self.assertEqual(self.app.settings["scan_zertifikat"], "")

    def test_gleiche_adresse_in_anderer_schreibweise_behaelt_es(self):
        self._setze("Drucker.local")
        self.app.update_settings({"scan_adresse": "drucker.LOCAL "})
        self.assertEqual(self.app.settings["scan_zertifikat"], PEM_A)

    def test_neues_zertifikat_zusammen_mit_neuer_adresse_bleibt(self):
        self._setze()
        self.app.update_settings({"scan_adresse": "192.168.1.208", "scan_zertifikat": PEM_B, "scan_zertifikat_fp": FP_B})
        self.assertEqual(self.app.settings["scan_zertifikat"], PEM_B)

    def test_pruefen_nutzt_das_zertifikat_nur_fuer_die_gespeicherte_adresse(self):
        import babierlos_scan as S
        self._setze("192.168.1.3")
        gesehen = []

        def fake_zugang(adresse, pem="", *_rest):
            gesehen.append((adresse, pem))
            raise S.ScanFehler("egal")
        orig = S.suche_zugang
        S.suche_zugang = fake_zugang
        try:
            for adresse in ("192.168.1.3", "192.168.1.208"):
                try:
                    self.app.scan_dienst().pruefen(adresse)
                except K.ArchiveError:
                    pass
        finally:
            S.suche_zugang = orig
        self.assertEqual(gesehen, [("192.168.1.3", PEM_A), ("192.168.1.208", "")])


class TestVerbindungsfehlerText0149(unittest.TestCase):
    """Verständliche Meldung statt „[Errno 113] No route to host“."""

    def test_nicht_erreichbar_und_zeitueberschreitung(self):
        import babierlos_scan as S
        import errno
        for e in (OSError(errno.EHOSTUNREACH, "No route to host"), OSError(errno.ENETUNREACH, "Network is unreachable"),
                  TimeoutError("timed out"), OSError(errno.ETIMEDOUT, "Connection timed out")):
            text = S.verbindungsfehler_text(e)
            self.assertIn("antwortet nicht", text, repr(e))
            self.assertIn("eingeschaltet", text)
            self.assertIn(str(e), text)                   # technische Meldung bleibt dahinter lesbar

    def test_abgelehnt(self):
        import errno
        import babierlos_scan as S
        self.assertIn("keine Verbindung an", S.verbindungsfehler_text(ConnectionRefusedError(errno.ECONNREFUSED, "Connection refused")))

    def test_windows_codes(self):
        import babierlos_scan as S
        e = OSError()
        e.winerror = 10060
        self.assertIn("antwortet nicht", S.verbindungsfehler_text(e))
        e2 = OSError()
        e2.winerror = 10061
        self.assertIn("keine Verbindung an", S.verbindungsfehler_text(e2))

    def test_anderer_fehler_bleibt_beim_bisherigen_text(self):
        import babierlos_scan as S
        self.assertIn("Verbindung zum Gerät gestört", S.verbindungsfehler_text(OSError(104, "Connection reset by peer")))


class TestScanFensterHintergrund0148(DienstFall):
    """Windows-Fund 17.11.2026 12:30: Klick neben das Scan-Fenster schloss es; der Scan lief durch, kam aber nie an. Die Seiten
    lagen unsichtbar im Zwischenordner und wurden nach einem Tag beim Start gelöscht; die Sitzung belegte einen von 3 Plätzen."""

    def _alter_ordner(self, name, dateien, alter=2 * 86400):
        d = Path(self.app.stage_dir) / name
        d.mkdir(parents=True, exist_ok=True)
        zeit = time.time() - alter
        for f in dateien:
            (d / f).write_bytes(b"\xff\xd8" + f.encode())
            os.utime(d / f, (zeit, zeit))
        os.utime(d, (zeit, zeit))
        return d

    def test_reste_werden_verschoben_nicht_geloescht(self):
        ziel = self.base / "reste"
        voll = self._alter_ordner("scan_0123456789abcdef", ["seite_0001.jpg", "seite_0002.jpg"])
        roh = self._alter_ordner("scan_1111222233334444", ["roh_0001.jpg", "roh_0002.jpg", "roh_0003.jpg", "seite_0001.jpg"])
        leer = self._alter_ordner("scan_aaaabbbbccccdddd", [])
        r = SD.reste_retten(self.app.stage_dir, ziel)
        self.assertEqual(sorted(x["seiten"] for x in r), [2, 3])
        self.assertFalse(voll.exists())
        self.assertFalse(roh.exists())
        self.assertFalse(leer.exists(), "Ordner ohne Bild darf weg")
        for x in r:
            p = Path(x["pfad"])
            self.assertEqual(p.parent, ziel)
            self.assertTrue(p.name.startswith("Scan "), p.name)
            self.assertTrue(any(p.glob("*.jpg")))
        self.assertEqual(sum(1 for _ in ziel.rglob("*.jpg")), 6, "alle Bilder erhalten")
        shutil.rmtree(ziel, ignore_errors=True)

    def test_frischer_ordner_bleibt_liegen(self):
        ziel = self.base / "reste2"
        frisch = self._alter_ordner("scan_5555666677778888", ["roh_0001.jpg"], alter=0)
        self.assertEqual(SD.reste_retten(self.app.stage_dir, ziel), [])
        self.assertTrue(frisch.exists(), "ein womöglich laufender Scan wird nicht angefasst")
        shutil.rmtree(frisch, ignore_errors=True)

    def test_programmstart_rettet_und_meldet(self):
        d = self._alter_ordner("scan_9999888877776666", ["seite_0001.jpg"])
        app = B.App(K.Settings(self.base / "einst2.json"))
        try:
            self.assertFalse(d.exists())
            self.assertEqual(len(app.scan_reste), 1)
            self.assertEqual(app.scan_reste[0]["seiten"], 1)
            self.assertEqual(Path(app.scan_reste[0]["pfad"]).parent, K.data_dir() / B.SCAN_RESTE)
            self.assertEqual(app.state()["scan_reste"], app.scan_reste)
        finally:
            shutil.rmtree(app.scan_reste[0]["pfad"], ignore_errors=True)

    def test_fenster_zu_scan_laeuft_weiter_und_wird_gemeldet(self):
        port = self.scanner()
        self.einschalten(port, scan_duplex=False)
        self.m.seiten = [T.seite("text"), T.seite("text")]
        self.m.pause = 0.4
        sid = self.jpost("/api/scan/start", {})[1]["id"]
        s, d = self.jpost("/api/scan/hintergrund", {"id": sid})
        self.assertEqual(s, 200, d)
        liste = self.jget("/api/state")[1]["scans"]
        self.assertEqual([x["id"] for x in liste], [sid])
        st = self.warte_scan(sid)
        self.assertEqual(st["status"], "fertig", st)
        liste = self.jget("/api/state")[1]["scans"]
        self.assertEqual([(x["id"], x["status"]) for x in liste], [(sid, "fertig")])
        s, r = self.jpost("/api/scan/uebernehmen", {"id": sid, "auswahl": [{"nr": 1}, {"nr": 2}]})
        self.assertEqual(s, 200, r)
        self.warte_jobs()
        self.assertEqual(self.jget("/api/state")[1]["scans"], [], "übernommen – nichts mehr offen")
        self.jpost("/api/jobs/clear")

    def test_fertige_sitzung_ohne_fenster_erscheint_auch_ohne_hintergrund(self):
        port = self.scanner()
        self.einschalten(port, scan_duplex=False)
        self.m.seiten = [T.seite("text")]
        sid = self.jpost("/api/scan/start", {})[1]["id"]
        self.warte_scan(sid)
        self.assertIn(sid, [x["id"] for x in self.jget("/api/state")[1]["scans"]], "Vorschau nach Neuladen wiederfinden")

    def test_gescheiterte_sitzungen_belegen_keinen_platz(self):
        port = self.scanner()
        self.einschalten(port)
        self.m.seiten = []
        self.m.job_state = "Aborted"
        for _ in range(SD.MAX_SITZUNGEN + 1):
            s, d = self.jpost("/api/scan/start", {"quelle": "flachbett"})
            self.assertEqual(s, 200, d)
            self.assertEqual(self.warte_scan(d["id"])["status"], "fehler")
        self.assertLessEqual(len(self.app.scan_dienst().sitzungen), 1)

    def test_gescheiterte_sitzung_mit_seiten_wird_aufbewahrt(self):
        port = self.scanner()
        self.einschalten(port)
        self.m.seiten = []
        self.m.job_state = "Aborted"
        sid = self.jpost("/api/scan/start", {"quelle": "flachbett"})[1]["id"]
        self.warte_scan(sid)
        s = self.app.scan_dienst().sitzungen[sid]
        (s.ordner / "roh_0001.jpg").write_bytes(b"\xff\xd8x")       # Seite vor dem Fehler
        self.jpost("/api/scan/hintergrund", {"id": sid})
        s2, r = self.jpost("/api/scan/erledigt", {"id": sid})
        self.assertEqual(s2, 200, r)
        self.assertEqual(r["seiten"], 1)
        self.assertTrue(Path(r["aufbewahrt"]).is_dir())
        self.assertNotIn(sid, self.app.scan_dienst().sitzungen)
        shutil.rmtree(r["aufbewahrt"], ignore_errors=True)

    def test_erledigt_nur_fuer_gescheiterte(self):
        port = self.scanner()
        self.einschalten(port, scan_duplex=False)
        self.m.seiten = [T.seite("text")]
        sid = self.jpost("/api/scan/start", {})[1]["id"]
        self.warte_scan(sid)
        s, d = self.jpost("/api/scan/erledigt", {"id": sid})
        self.assertEqual(s, 400, d)
        self.assertIn(sid, self.app.scan_dienst().sitzungen, "fertiger Scan bleibt erhalten")


class TestOberflaeche(unittest.TestCase):
    """Dateien der Oberfläche: lazy geladen, kein innerHTML, nichts Privates."""
    HERE = Path(__file__).parent

    def lesen(self, name):
        text = (self.HERE / "web" / name).read_text(encoding="utf-8")
        if name in ("app.js", "scan.js"):        # Entwurf 1.4.0: Texte stehen als tx('schluessel') im Quelltext -> deutschen Wortlaut einsetzen
            import re
            de = json.loads((self.HERE / "sprachen" / "de.json").read_text(encoding="utf-8"))
            text = re.sub(r"tx\('([a-z0-9_.]+)'(?:\s*,\s*\{[^}]*\})?\)", lambda m: "'" + de[m.group(1)] + "'", text)
        return text

    def test_scan_js_wird_nur_bei_bedarf_geladen(self):
        self.assertNotIn("scan.js", self.lesen("index.html"))
        app = self.lesen("app.js")
        self.assertIn("/static/scan.js", app)
        self.assertIn("scan_aktiv", app)

    def test_kein_innerhtml_und_kein_eval(self):
        for name in ("scan.js", "app.js"):
            js = self.lesen(name)
            self.assertNotRegex(js, r"\.innerHTML\s*=", name)
            self.assertNotIn("eval(", js, name)
            self.assertNotIn("insertAdjacentHTML", js, name)

    def test_scan_js_nutzt_nur_die_bausteine_aus_app_js(self):
        js = self.lesen("scan.js")
        self.assertIn("window.BB", js)
        self.assertIn("window.BBScan", js)
        self.assertNotIn("fetch(", js)                       # alle Aufrufe laufen über api/post

    def test_keine_privaten_angaben(self):
        js = self.lesen("scan.js")
        for muster in (r"[A-Za-z]:\\Users", r"/home/", r"\b192\.168\.\d+\.\d+", r"\b10\.\d+\.\d+\.\d+"):
            self.assertNotRegex(js, muster)

    def test_scanner_suchen_ist_verdrahtet(self):
        js = _mit_texten(Path(__file__).parent / "web" / "scan.js")
        for needle in ("Scanner suchen", "/api/scan/suchen", "trefferBox", "Gerätesuche folgt"):
            if needle == "Gerätesuche folgt":
                self.assertNotIn(needle, js)
            else:
                self.assertIn(needle, js, needle)

    def test_eingangsordner_ist_nicht_auf_scanner_beschraenkt(self):
        """0.10.1: Dort landen auch E-Mails und Anhänge - die Beschriftung darf das nicht ausschließen."""
        app = self.lesen("app.js")
        self.assertNotIn("Eingangsordner (Scanner)", app)
        self.assertNotIn("Ordner, in den der Scanner speichert", app)
        self.assertIn("E-Mails", app[app.index("'Eingangsordner'"):app.index("'Eingangsordner'") + 600])
        self.assertNotIn("Eingangsordner (Scanner)", (self.HERE / "Handbuch.html").read_text(encoding="utf-8"))

    def test_start_ruft_auch_ohne_scan_js_nichts_auf(self):
        """Ohne eingeschalteten Scanner gibt es keinen Knopf in der Kopfleiste."""
        app = self.lesen("app.js")
        self.assertIn("scanAn ? tbtn('pages'", app)
        self.assertIn("scanAn = ((S.info && S.info.einstellungen) || {}).scan_aktiv", app)


class TestScanFensterOberflaeche0148(unittest.TestCase):
    """Windows-Fund 17.11.2026 12:30 (Oberfläche): (a) kein Schließen per Klick daneben während des Scans,
    (b) ausdrückliches Schließen meldet „im Hintergrund weiter“, danach übernimmt die Oberfläche selbst,
    (c) aufbewahrte Reste werden beim Start gemeldet."""
    HERE = Path(__file__).parent

    def lesen(self, name):
        return _mit_texten(self.HERE / "web" / name)

    @staticmethod
    def block(js, anfang, ende):
        i = js.index(anfang)
        return js[i:js.index(ende, i + len(anfang))]

    def test_klick_daneben_ist_abschaltbar(self):
        dlg = self.block(self.lesen("app.js"), "function openDialog(o) {", "handle.close = ")
        self.assertIn("klickDaneben: o.klickDaneben !== false", dlg)
        self.assertRegex(dlg, r"onmousedown: e => \{ if \(e\.target === ov && handle\.closable && handle\.klickDaneben\)")

    def test_waehrend_des_scans_kein_klick_daneben(self):
        js = self.lesen("scan.js")
        laeuft = self.block(js, "const laeuft = () => {", "const abfragen")
        self.assertIn("dlg.klickDaneben = false", laeuft)
        self.assertIn("Im Hintergrund weiter", laeuft)
        self.assertIn("dlg.klickDaneben = true", self.block(js, "const zeigeFormular = (fehler) => {", "};"))

    def test_schliessen_waehrend_des_scans_meldet_hintergrund(self):
        js = self.lesen("scan.js")
        zu = self.block(js, "const dlg = openDialog({ title: 'Scannen'", "let caps;")
        self.assertIn("if (sid && !erledigt)", zu)
        self.assertIn("post('/api/scan/hintergrund', { id: sid })", zu)
        fertig = self.block(js, "const abfragen = async () => {", "stopTimer(); timer = setInterval")
        self.assertLess(fertig.index("erledigt = true"), fertig.index("dlg.close()"), "Ende des Scans ist kein Hintergrund")

    def test_oberflaeche_uebernimmt_hintergrund_scans(self):
        app = self.lesen("app.js")
        poll = self.block(app, "async function pollState() {", "setTimeout(pollState")
        self.assertIn("scanOeffnen('hintergrundPruefen', S.info.scans)", poll)
        js = self.lesen("scan.js")
        self.assertIn("hintergrundPruefen }", js)
        hp = self.block(js, "async function hintergrundPruefen(liste) {", "/* Nach dem Scan")
        self.assertIn("scanFertig(s.id, st)", hp)
        self.assertIn("/api/scan/erledigt", hp)
        self.assertIn("inArbeit.has(s.id)", hp)
        self.assertIn("s.id === fensterSid", hp)

    def test_reste_werden_beim_start_gemeldet(self):
        # 0.15.0 (Windows-Fund 17.11.2026 14:29, Entscheidung Nutzer): statt eines Hinweises, der nach 34 s verschwand, ein
        # dauerhafter Balken (scanResteBanner), solange in „Scans-nicht-importiert“ etwas liegt – auch die beim Start geretteten.
        js = self.lesen("app.js")
        balken = self.block(js, "function scanResteBanner() {", "\n}\n")
        self.assertIn("S.info.scan_reste_ordner", balken)
        self.assertIn("was: 'scans'", balken)
        self.assertIn("scanResteBanner();", self.block(js, "async function refreshState() {", "\n}\n"))


try:
    from playwright.sync_api import sync_playwright as _sync_playwright
except ImportError:                                  # Chromium-Tests nur, wo Playwright installiert ist
    _sync_playwright = None


@unittest.skipIf(_sync_playwright is None, "Playwright/Chromium nicht installiert")
class TestScanFensterChromium0148(DienstFall):
    """Windows-Fund 17.11.2026 12:30 im echten Browser: Klick neben das Scan-Fenster schließt es während des Scans nicht;
    „Im Hintergrund weiter“ schließt es, der Scan läuft weiter, und danach öffnet sich die Vorschau von selbst."""

    def test_klick_daneben_und_hintergrund(self):
        port = self.scanner()
        self.einschalten(port, scan_duplex=False)
        self.m.seiten = [T.seite("text"), T.seite("text"), T.seite("text")]
        self.m.pause = 0.7
        self.app.scan_reste = []                                         # Meldung früherer Testläufe stört die Klicks
        fehler = []
        if _sync_playwright is None:                                     # Typeingrenzung (skipIf oben greift schon)
            self.skipTest("Playwright fehlt")
        with _sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": 1400, "height": 900})
                page.on("pageerror", lambda e: fehler.append(str(e)))
                page.goto(self.app.start_url())
                page.click("button.tbtn:has-text('Scannen')", timeout=15000)
                page.click(".dialog .btn.primary:has-text('Scannen')", timeout=15000)
                page.wait_for_selector(".scan-fortschritt", timeout=15000)
                page.mouse.click(5, 5)                                   # Klick neben das Fenster (abgedunkelter Hintergrund)
                page.wait_for_timeout(300)
                self.assertTrue(page.is_visible(".scan-fortschritt"), "Fenster muss offen bleiben")
                page.click(".dialog .btn:has-text('Im Hintergrund weiter')")
                page.wait_for_selector(".toast:has-text('im Hintergrund weiter')", timeout=10000)
                self.assertFalse(page.is_visible(".scan-fortschritt"))
                page.wait_for_selector(".dialog:has-text('Scan prüfen')", timeout=40000)
                page.wait_for_selector(".dialog .pcard", timeout=10000)
                self.assertEqual(page.locator(".dialog .pcard").count(), 3)
                page.click(".dialog .btn.primary:has-text('importieren')")
                self.warte_jobs()
            finally:
                browser.close()
        self.assertEqual(fehler, [])
        self.assertEqual(self.app.scan_dienst().hintergrund_liste(), [])
        self.jpost("/api/jobs/clear")


class TestEingangHerkunft(unittest.TestCase):
    """0.10.2: Dateien aus dem Eingangsordner: .eml = Herkunft "E-Mail", sonst "Scanner"."""

    def test_herkunft_nach_dateityp(self):
        from email.message import EmailMessage
        base = Path(tempfile.mkdtemp(prefix="bb_eingang_"))
        try:
            ein = base / "eingang"
            ein.mkdir()
            m = EmailMessage()
            m["Subject"] = "Testmail Herkunft"
            m["From"] = "a@example.org"
            m["To"] = "b@example.org"
            m.set_content("Text der Testmail")
            (ein / "post.eml").write_bytes(bytes(m))
            T.Image.new("RGB", (800, 1100), "white").save(ein / "scan.jpg", "JPEG")
            app = B.App(K.Settings(base / "einst.json"))
            app.ocr = None
            app.load_archive(str(base / "archiv"))
            app.settings.update({"eingang_pfad": str(ein), "eingang_aktiv": True, "eingang_verschieben": True})
            app.watcher.min_age = 0
            try:
                app.watcher.tick()
                app.watcher.tick()
                ende = time.time() + 60
                while time.time() < ende and not (app.jobs.list() and all(j["state"] in ("fertig", "fehler", "abgebrochen") for j in app.jobs.list())):
                    time.sleep(0.2)
                herkunft = {i["titel"]: i["quelle"] for i in app.archive.search("", limit=10)["items"]}
                self.assertEqual(herkunft.get("Testmail Herkunft"), "E-Mail", herkunft)
                self.assertEqual([q for t, q in herkunft.items() if t != "Testmail Herkunft"], ["Scanner"], herkunft)
            finally:
                app.watcher.stop()
                app.quit_flag.set()
        finally:
            shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
