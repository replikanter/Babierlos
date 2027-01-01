# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests der Handy-Uebergabe im Hauptprogramm (Stufe 5, 1.11.0): Einstellungen, Routen /api/handy/*, Eingangsordner mit Herkunft Foto.

Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
"""
import http.client
import io
import json
import shutil
import socket
import ssl
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import babierlos as B
import babierlos_handyserver as HS
import babierlos_kern as K
import babierlos_sprache as SP
import babierlos_zert as ZE

_SYSTEMSPRACHE_ORIGINAL = SP.system_sprache


def setUpModule():
    SP.system_sprache = lambda: "de"


def tearDownModule():
    SP.system_sprache = _SYSTEMSPRACHE_ORIGINAL


def _jpeg(w=40, h=60):
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (w, h), (200, 200, 200)).save(b, "JPEG")
    return b.getvalue()


class Fall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = Path(tempfile.mkdtemp(prefix="bb_handy_"))
        cls.app = B.App(K.Settings(cls.base / "einst.json"))
        cls.app.ocr = None
        cls.app.load_archive(str(cls.base / "archiv"))
        cls.srv = B.make_server(cls.app)
        cls.port = cls.app.port
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.app.handy_stop()
        cls.srv.shutdown()
        cls.srv.server_close()
        shutil.rmtree(cls.base, ignore_errors=True)

    def setUp(self):
        self.eingang = self.base / "eingang"
        shutil.rmtree(self.eingang, ignore_errors=True)
        self.eingang.mkdir()
        self.app.handy_stop()
        self.app.update_settings({"handy_aktiv": False, "handy_minuten": 10, "eingang_aktiv": False, "eingang_pfad": ""})
        p = mock.patch.object(HS, "lan_adressen", return_value=["127.0.0.1"])
        p.start()
        self.addCleanup(p.stop)
        HS._CACHE.update(zeit=None, adressen=[])                 # gemerkte Adressen eines anderen Tests nicht mitnehmen
        self.addCleanup(HS._CACHE.update, zeit=None, adressen=[])
        self.addCleanup(self.app.handy_stop)

    def req(self, method, path, body=None, token=True):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        h = {"Host": f"127.0.0.1:{self.port}"}
        if token:
            h["X-BB-Token"] = self.app.token
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            h["Content-Type"] = "application/json"
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        inhalt = r.read()
        c.close()
        try:
            return r.status, json.loads(inhalt.decode("utf-8"))
        except ValueError:
            return r.status, inhalt

    def einschalten(self, eingang=True, **mehr):
        w = {"handy_aktiv": True}
        if eingang:
            w.update({"eingang_aktiv": True, "eingang_pfad": str(self.eingang)})
        w.update(mehr)
        s, d = self.req("POST", "/api/settings", w)
        self.assertEqual(s, 200, d)

    def tls(self):
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE                   # nur im Test: das Zertifikat der Sitzung ist nicht abrufbar
        return ctx

    def handy_req(self, st, methode, pfad, body=None):
        c = http.client.HTTPSConnection("127.0.0.1", st["port"], context=self.tls(), timeout=10)
        c.request(methode, pfad, body=body)
        r = c.getresponse()
        daten = r.read()
        c.close()
        return r.status, daten


class TestEinstellungen(Fall):
    def test_standard_aus_und_fuenfzehn_minuten(self):
        """21.12.2026: Standard 15 statt 10 Minuten (beim ersten Versuch des Nutzers zu kurz)."""
        self.assertIs(K.DEFAULT_SETTINGS["handy_aktiv"], False)
        self.assertEqual(K.DEFAULT_SETTINGS["handy_minuten"], 15)

    def test_minuten_nur_5_10_15_30(self):
        for ok in (5, 10, 15, 30):
            self.assertEqual(self.req("POST", "/api/settings", {"handy_minuten": ok})[0], 200)
        for schlecht in (0, 7, 60, "10", True, None):
            s, d = self.req("POST", "/api/settings", {"handy_minuten": schlecht})
            self.assertEqual(s, 400, schlecht)

    def test_aktiv_nur_ja_nein(self):
        self.assertEqual(self.req("POST", "/api/settings", {"handy_aktiv": "ja"})[0], 400)

    def test_gehoert_zum_rechner_nicht_in_den_einstellungsaustausch(self):
        self.assertIn("handy_aktiv", K.EINST_GERAET)
        self.assertIn("handy_minuten", K.EINST_GERAET)
        self.assertIn("handy_aktiv", K.EINST_NAMEN)

    def test_ausschalten_stoppt_eine_laufende_uebergabe(self):
        self.einschalten()
        s, st = self.req("POST", "/api/handy/start", {})
        self.assertTrue(st["aktiv"])
        self.req("POST", "/api/settings", {"handy_aktiv": False})
        self.assertFalse(self.req("GET", "/api/handy/status")[1]["aktiv"])
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", st["port"]), timeout=2)


class TestVorab(Fall):
    def vorab(self):
        s, d = self.req("GET", "/api/handy/vorab")
        self.assertEqual(s, 200, d)
        return d

    def test_aus(self):
        d = self.vorab()
        self.assertFalse(d["bereit"])
        self.assertEqual(d["grund"], "off")

    def test_eingang_nicht_ueberwacht(self):
        self.einschalten(eingang=False)
        self.assertEqual(self.vorab()["grund"], "eingang")
        self.req("POST", "/api/settings", {"eingang_aktiv": True, "eingang_pfad": ""})
        self.assertEqual(self.vorab()["grund"], "eingang")

    def test_eingangsordner_fehlt(self):
        self.einschalten()
        shutil.rmtree(self.eingang)
        self.assertEqual(self.vorab()["grund"], "ordner")

    def test_kein_heimnetz(self):
        self.einschalten()
        HS._CACHE.update(zeit=None, adressen=[])
        with mock.patch.object(HS, "lan_adressen", return_value=[]):
            self.assertEqual(self.vorab()["grund"], "kein_netz")

    def test_cryptography_fehlt(self):
        self.einschalten()
        with mock.patch.object(ZE, "verfuegbar", return_value=False):
            self.assertEqual(self.vorab()["grund"], "cryptography")

    def test_bereit_mit_adressen_und_minuten(self):
        self.einschalten(handy_minuten=15)
        d = self.vorab()
        self.assertTrue(d["bereit"])
        self.assertIsNone(d["grund"])
        self.assertEqual(d["adressen"], ["127.0.0.1"])
        self.assertEqual(d["minuten"], 15)


class TestStart(Fall):
    def test_start_verweigert_wenn_nicht_bereit(self):
        s, d = self.req("POST", "/api/handy/start", {})
        self.assertEqual(s, 400)
        self.assertIn("Handy-Übergabe", d["error"] if "error" in d else json.dumps(d, ensure_ascii=False))
        self.einschalten(eingang=False)
        self.assertEqual(self.req("POST", "/api/handy/start", {})[0], 400)
        self.assertFalse(self.req("GET", "/api/handy/status")[1]["aktiv"])

    def test_start_liefert_url_qr_und_status(self):
        self.einschalten()
        s, st = self.req("POST", "/api/handy/start", {})
        self.assertEqual(s, 200, st)
        self.assertTrue(st["aktiv"])
        self.assertRegex(st["url"], r"^https://127\.0\.0\.1:\d+/\?m=[A-Za-z0-9_-]{32,}$")
        self.assertTrue(st["qr_svg"].startswith("<svg"))
        self.assertIn(st["verbleibend"], (599, 600))
        self.assertEqual(st["zaehler"], 0)
        self.assertEqual(st["adresse"], "127.0.0.1")
        s2, st2 = self.req("GET", "/api/handy/status")
        self.assertTrue(st2["aktiv"])
        self.assertNotIn("qr_svg", st2)                    # der QR-Code wird nur beim Start geliefert

    def test_zweiter_start_ergibt_dieselbe_sitzung(self):
        self.einschalten()
        a = self.req("POST", "/api/handy/start", {})[1]
        b = self.req("POST", "/api/handy/start", {})[1]
        self.assertEqual(a["url"], b["url"])
        self.assertEqual(a["port"], b["port"])

    def test_unbekannte_adresse_abgelehnt(self):
        self.einschalten()
        s, d = self.req("POST", "/api/handy/start", {"adresse": "10.9.9.9"})
        self.assertEqual(s, 400)
        s, d = self.req("POST", "/api/handy/start", {"adresse": 5})
        self.assertEqual(s, 400)

    def test_ohne_token_kein_zugriff(self):
        self.einschalten()
        for m, p in (("GET", "/api/handy/status"), ("GET", "/api/handy/vorab"), ("POST", "/api/handy/start"), ("POST", "/api/handy/stop")):
            s, _ = self.req(m, p, {} if m == "POST" else None, token=False)
            self.assertIn(s, (401, 403), p)
        self.assertFalse(self.req("GET", "/api/handy/status")[1]["aktiv"])

    def test_stop_schliesst_den_port(self):
        self.einschalten()
        st = self.req("POST", "/api/handy/start", {})[1]
        s, d = self.req("POST", "/api/handy/stop", {})
        self.assertEqual(s, 200)
        self.assertFalse(d["aktiv"])
        self.assertEqual(d["grund"], "beendet")
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", st["port"]), timeout=2)
        st2 = self.req("POST", "/api/handy/start", {})[1]            # danach geht ein neuer Start
        self.assertNotEqual(st["url"], st2["url"])

    def test_stop_ohne_start_ist_harmlos(self):
        s, d = self.req("POST", "/api/handy/stop", {})
        self.assertEqual(s, 200)
        self.assertFalse(d["aktiv"])

    def test_nach_ablauf_meldet_status_den_grund(self):
        self.einschalten()
        self.req("POST", "/api/handy/start", {})
        d = self.app._handy
        d.sitzung._start -= 700                           # Zeit vorspulen
        for _ in range(40):
            if not self.req("GET", "/api/handy/status")[1]["aktiv"]:
                break
            time.sleep(0.1)
        st = self.req("GET", "/api/handy/status")[1]
        self.assertFalse(st["aktiv"])
        self.assertEqual(st["grund"], "abgelaufen")


class TestUebergabe(Fall):
    def test_foto_vom_handy_landet_im_archiv_mit_herkunft_foto(self):
        self.einschalten()
        st = self.req("POST", "/api/handy/start", {})[1]
        m = st["url"].split("?m=")[1]
        s, _ = self.handy_req(st, "POST", f"/up?m={m}", _jpeg())
        self.assertEqual(s, 200)
        s, _ = self.handy_req(st, "POST", f"/fertig?m={m}", b"")
        self.assertEqual(s, 200)
        end = self.req("GET", "/api/handy/status")[1]
        self.assertEqual(end["dateien"], 1)
        pdfs = list((self.eingang / "handy").glob("Handy_*.pdf"))
        self.assertEqual(len(pdfs), 1)
        # Eingangsordner-Pruefung (Wächter) stoesst den Import an
        w = self.app.watcher
        w.min_age = 0
        w.state.clear()
        w.tick()
        w.tick()
        ende = time.time() + 60
        docs = []
        while time.time() < ende:
            jobs = self.req("GET", "/api/jobs")[1]["jobs"]
            if jobs and all(j["state"] in ("fertig", "fehler", "abgebrochen") for j in jobs):
                docs = self.req("GET", "/api/docs")[1]
                break
            time.sleep(0.2)
        text = json.dumps(docs, ensure_ascii=False)
        self.assertIn("Handy_", text)
        self.assertIn('"Foto"', text)
        self.assertNotIn('"Scanner"', text)

    def test_mail_vom_handy_wird_ein_mail_dokument_mit_herkunft_email(self):
        """21.12.2026: .eml ueber die Handy-Seite -> eigene Datei im Unterordner handy -> Import als Mail-Dokument, Herkunft E-Mail."""
        self.einschalten()
        st = self.req("POST", "/api/handy/start", {})[1]
        m = st["url"].split("?m=")[1]
        eml = (b"From: Anna Muster <anna@example.org>\r\nTo: b@example.org\r\nSubject: Testmail vom Handy\r\n"
               b"Date: Mon, 21 Dec 2026 10:00:00 +0100\r\nMIME-Version: 1.0\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n"
               b"Guten Tag, dies ist ein Test der Handy-Uebergabe.\r\n")
        self.assertEqual(self.handy_req(st, "POST", f"/up?m={m}", eml)[0], 200)
        self.assertEqual(self.handy_req(st, "POST", f"/fertig?m={m}", b"")[0], 200)
        emls = list((self.eingang / "handy").glob("Handy_*_eml1.eml"))
        self.assertEqual(len(emls), 1)
        w = self.app.watcher
        w.min_age = 0
        w.state.clear()
        w.tick()
        w.tick()
        ende = time.time() + 60
        docs = []
        while time.time() < ende:
            jobs = self.req("GET", "/api/jobs")[1]["jobs"]
            if jobs and all(j["state"] in ("fertig", "fehler", "abgebrochen") for j in jobs):
                docs = self.req("GET", "/api/docs")[1]
                break
            time.sleep(0.2)
        mails = [d for d in docs["items"] if d["titel"] == "Testmail vom Handy"]
        self.assertEqual(len(mails), 1)
        self.assertEqual(mails[0]["quelle"], "E-Mail")
        self.assertEqual(mails[0]["mail_rolle"], "mail")
        self.assertEqual(mails[0]["korrespondent"], "Anna Muster")

    def test_waechter_unterscheidet_handy_und_scanner(self):
        self.einschalten(eingang_verschieben=False)
        (self.eingang / "handy").mkdir()
        (self.eingang / "handy" / "a.pdf").write_bytes(b"%PDF-1.4 x")
        (self.eingang / "b.pdf").write_bytes(b"%PDF-1.4 y")
        eingereicht = []
        w = self.app.watcher
        w.min_age = 0
        w.state.clear()
        with mock.patch.object(self.app.jobs, "submit", side_effect=eingereicht.append):
            w.tick()
            w.tick()
        self.assertEqual(len(eingereicht), 1)
        quellen = {i["name"]: i["quelle"] for i in eingereicht[0].items}
        self.assertEqual(quellen, {"a.pdf": "Foto", "b.pdf": "Scanner"})


class TestQuelltext(unittest.TestCase):
    def test_module_nur_bei_bedarf_geladen(self):
        q = Path(B.__file__).read_text(encoding="utf-8")
        kopf = q.split("\nclass ", 1)[0]
        for m in ("babierlos_handy", "babierlos_handyserver", "babierlos_zert", "babierlos_qr"):
            self.assertNotRegex(kopf, rf"(?m)^(import|from) {m}\b", m)

    def test_beenden_haelt_die_uebergabe_an(self):
        q = Path(B.__file__).read_text(encoding="utf-8")
        self.assertIn("app.handy_stop()", q.split("def beenden(app, srv, cleanup):", 1)[1].split("\ndef ", 1)[0])


class TestHandyOberflaeche(unittest.TestCase):
    """1.11.0 Stufe 5: Oberfläche (web/handy.js, Knopf, Einstellungsabschnitt)."""

    @classmethod
    def setUpClass(cls):
        cls.web = Path(__file__).parent / "web"
        with open(cls.web / "app.js", encoding="utf-8") as f:
            cls.app = f.read()
        with open(cls.web / "handy.js", encoding="utf-8") as f:
            cls.handy = f.read()

    def test_fenster_erscheint_vor_der_vorpruefung(self):
        """21.12.2026: etwa 4 s bis zum QR-Fenster (Windows, VPN). Das Fenster öffnet sofort mit „wird vorbereitet …“;
        wird es währenddessen geschlossen, startet nichts (oder der Start wird gleich wieder beendet)."""
        i_dlg = self.handy.index("const dlg = openDialog(")
        i_vorab = self.handy.index("api('/api/handy/vorab')")
        self.assertLess(i_dlg, i_vorab)
        self.assertIn("tx('handy.vorbereiten')", self.handy)
        self.assertIn("icon('refresh', 'c-blue spin')", self.handy)
        self.assertIn("if (geschlossen) return;", self.handy)
        self.assertIn("if (geschlossen) { post('/api/handy/stop')", self.handy)

    def test_dateiarten_stehen_deutlich_im_fenster(self):
        """21.12.2026 (Nutzer): Im QR-Fenster muss deutlich stehen, welche Dateiarten angenommen werden."""
        i_wahl = self.handy.index("      wahl,\n")
        i_art = self.handy.index("handy-dateiarten")
        i_anl = self.handy.index("      anleitung(), hilfe(),")
        self.assertLess(i_wahl, i_art)
        self.assertLess(i_art, i_anl)
        self.assertIn("tx('handy.dateiarten')", self.handy)
        import json as _j
        for sp in ("de", "en"):
            d = _j.loads((Path(B.__file__).parent / "sprachen" / f"{sp}.json").read_text(encoding="utf-8"))
            for wort in ("JPEG", "PNG", "HEIC", "PDF", ".eml"):
                self.assertIn(wort, d["handy.dateiarten"], (sp, wort))

    def test_vorwarnung_steht_im_fenster_vor_der_anleitung(self):
        """21.12.2026 (Option 2): Der Hinweis auf die Warnseite des Handys steht direkt unter QR-Code und Adressauswahl."""
        i_wahl = self.handy.index("      wahl,\n")
        i_vor = self.handy.index("handy-vorwarnung")
        i_anl = self.handy.index("      anleitung(), hilfe(),")
        self.assertLess(i_wahl, i_vor)
        self.assertLess(i_vor, i_anl)
        self.assertIn("tx('handy.vorwarnung')", self.handy)

    def test_leere_stellen_werden_nicht_als_null_angezeigt(self):
        """Fund beim EXE-Test (21.12.2026): replaceChildren(null) zeigte das Wort „null“ neben „Schließen“ (und bei nur einer
        Netzadresse mitten im Fenster). Darum nur über die Hilfsfunktion `ersetze`, die leere Stellen aussortiert."""
        import re
        self.assertIn("const ersetze = (el, ...kinder) => el.replaceChildren(...kinder.filter(", self.handy)
        self.assertEqual(len(re.findall(r"\.replaceChildren\(", self.handy)), 1, "replaceChildren nur in der Hilfsfunktion")
        self.assertGreaterEqual(len(re.findall(r"\bersetze\(", self.handy)), 4)

    def test_node_syntax(self):
        import shutil
        import subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("node nicht vorhanden")
        for name in ("handy.js", "app.js"):
            r = subprocess.run([node, "--check", str(self.web / name)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_lader_knopf_und_abschnitt(self):
        self.assertIn("/static/handy.js", self.app)
        self.assertNotIn("handy.js", (self.web / "index.html").read_text(encoding="utf-8"))   # nur bei Bedarf geladen
        self.assertIn("handyOeffnen()", self.app)
        self.assertIn("id: 's-handy'", self.app)
        self.assertIn("handy_aktiv: cHandy.checked", self.app)
        self.assertIn("handy_minuten: Number(fHandyMin.value)", self.app)

    def test_jeder_vorab_code_hat_einen_text(self):
        import babierlos_sprache as SP
        for code in ("off", "archiv", "eingang", "ordner", "cryptography", "kein_netz"):
            self.assertIn("handy.fehler_" + code, SP.lade("de"), code)
            self.assertIn("handy.fehler_" + code, SP.lade("en"), code)

    def test_qr_nur_als_bildadresse(self):
        self.assertIn("encodeURIComponent(svg)", self.handy)
        self.assertNotIn("innerHTML", self.handy)
        self.assertNotIn("eval(", self.handy)

    def test_alle_enden_haben_texte(self):
        import re
        import babierlos_sprache as SP
        de, en = SP.lade("de"), SP.lade("en")
        for k in set(re.findall(r"\btxn?\('(handy\.[a-z0-9_]+)'", self.handy)):
            if k.startswith("handy.empfangen") or k.startswith("handy.ende_fertig") and k not in de:
                continue
            self.assertIn(k, de, k)
            self.assertIn(k, en, k)
        for k in ("handy.empfangen", "handy.ende_fertig"):
            for suf in (".eins", ".viele"):
                self.assertIn(k + suf, de)
                self.assertIn(k + suf, en)


class TestHandySeite(Fall):
    """1.11.0 Stufe 6: die Seite, die das Handy bekommt."""

    def seite(self):
        self.einschalten()
        s, st = self.req("POST", "/api/handy/start", {})
        status, daten = self.handy_req(st, "GET", "/?m=" + st["url"].split("?m=")[1])
        self.assertEqual(status, 200)
        return daten.decode("utf-8"), st

    def test_seite_hat_texte_beider_sprachen_und_keinen_platzhalter(self):
        html, st = self.seite()
        self.assertNotIn("__TEXTE__", html)
        for text in ("Foto aufnehmen", "Take photo", "Übergabe vom Handy"):
            self.assertIn(text, html)
        self.assertNotIn("</script><", html.split("<script>", 1)[1].split("</script>", 1)[0])

    def test_seite_ohne_marke_nicht(self):
        html, st = self.seite()
        self.assertEqual(self.handy_req(st, "GET", "/?m=falsch")[0], 403)
        self.assertEqual(self.handy_req(st, "GET", "/")[0], 403)

    def test_seite_spricht_nur_mit_dem_eigenen_server(self):
        html, st = self.seite()
        self.assertNotRegex(html, r"https?://")
        self.assertIn("'/up?m='", html)
        self.assertIn("'/fertig?m='", html)
        self.assertNotIn("innerHTML", html)

    def test_jeder_fehlercode_hat_in_beiden_sprachen_einen_text(self):
        codes = set(HS._STATUS) - {"abgelaufen", "gesperrt"} | {"beendet", "laenge", "zeit", "abgebrochen", "sonst", "netz"}
        for sprache in ("de", "en"):
            texte = SP.lade(sprache)
            for c in codes:
                self.assertIn("handyseite.f_" + c, texte, c)
            for k in ("titel", "lead", "foto", "datei", "fertig", "hinweis", "zaehler", "sende", "ok", "ende_ok", "ende_leer"):
                self.assertIn("handyseite." + k, texte, k)

    def test_skript_der_seite_ist_gueltig(self):
        import shutil as sh
        import subprocess
        node = sh.which("node")
        if not node:
            self.skipTest("node nicht vorhanden")
        html, st = self.seite()
        skript = html.split("<script>", 1)[1].split("</script>", 1)[0]
        datei = self.base / "seite_test.js"
        datei.write_text(skript, encoding="utf-8")
        r = subprocess.run([node, "--check", str(datei)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_hochladen_ueber_die_seite_wege(self):
        """Dieselben Wege wie das Skript der Seite: /up je Foto, /fertig am Ende (Ablage im Unterordner handy)."""
        html, st = self.seite()
        marke = st["url"].split("?m=")[1]
        for _ in range(2):
            s, d = self.handy_req(st, "POST", "/up?m=" + marke, _jpeg())
            self.assertEqual(s, 200, d)
        s, d = self.handy_req(st, "POST", "/fertig?m=" + marke)
        self.assertEqual((s, json.loads(d)["dateien"]), (200, 1))
        self.assertEqual(len(list((self.eingang / "handy").glob("Handy_*.pdf"))), 1)


if __name__ == "__main__":
    unittest.main()
