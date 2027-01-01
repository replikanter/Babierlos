# -*- coding: utf-8 -*-
"""Tests der Sprachdateien (Entwurf zu 1.4.0, Teil B). Nur Anzeige, nie gespeicherte Werte."""
import http.client
import json
import os
import re
import shutil
import tempfile
import threading
import unittest
from pathlib import Path

import babierlos as B
import babierlos_sprache as SP
import babierlos_kern as K
import babierlos_sprache as S

HERE = Path(__file__).resolve().parent


class TestSprachdateien(unittest.TestCase):
    def setUp(self):
        self._alt = S.aktive_sprache()
        S.setze_sprache("de")

    def tearDown(self):
        S.setze_sprache(self._alt)

    def test_schluessel_und_platzhalter_stimmen_ueberein(self):
        self.assertEqual(S.pruefe_alle(HERE / "sprachen"), [])

    def test_begriffe_der_tabelle_vorhanden(self):
        de = S.lade("de")
        for k in ("begriff.dokumentenordner", "begriff.sicherungskopie", "begriff.thema", "begriff.tag"):
            self.assertIn(k, de)

    def test_thema_und_tag_sind_auch_englisch_verschieden(self):
        en = S.lade("en")
        self.assertNotEqual(en["begriff.thema"], en["begriff.tag"])
        self.assertEqual((en["begriff.thema"], en["begriff.tag"]), ("topic", "tag"))

    def test_kein_begriff_doppelt_im_englischen(self):
        en = S.lade("en")
        werte = [v.lower() for k, v in en.items() if k.startswith("begriff.")]
        doppelt = {w for w in werte if werte.count(w) > 1}
        self.assertEqual(doppelt, set())

    def test_t_aktive_sprache_und_rueckfall(self):
        self.assertEqual(S.t("begriff.dokumentenordner"), "Dokumentenordner")
        S.setze_sprache("en")
        self.assertEqual(S.t("begriff.dokumentenordner"), "document folder")
        self.assertEqual(S.t("gibt.es.nicht"), "gibt.es.nicht")      # sichtbarer Fehler statt Absturz

    def test_rueckfall_auf_deutsch_wenn_englisch_fehlt(self):
        with tempfile.TemporaryDirectory() as d:
            ordner = Path(d)
            (ordner / "de.json").write_text(json.dumps({"a.b": "nur deutsch"}), encoding="utf-8")
            (ordner / "en.json").write_text("{}", encoding="utf-8")
            alt = dict(S._cache)
            try:
                S._cache["de"], S._cache["en"] = S.lade("de", ordner), S.lade("en", ordner)
                S.setze_sprache("en")
                self.assertEqual(S.t("a.b"), "nur deutsch")
            finally:
                S._cache.clear()
                S._cache.update(alt)

    def test_platzhalter_begriffsverweis_und_mehrzahl(self):
        self.assertEqual(S.t("liste.zaehler", n=12, gesamt=357), "12 von 357 Dokumenten")
        self.assertEqual(S.t("hinweis.dokumentenordner_fehlt", pfad="/x"), "Der Dokumentenordner wurde nicht gefunden: /x")
        S.setze_sprache("en")
        self.assertEqual(S.t("liste.zaehler", n=12, gesamt=357), "12 of 357 documents")
        self.assertEqual(S.t("hinweis.dokumentenordner_fehlt", pfad="/x"), "The document folder was not found: /x")
        self.assertEqual(S.t_n("liste.treffer", 1), "1 match")
        self.assertEqual(S.t_n("liste.treffer", 3), "3 matches")

    def test_fehlendes_argument_bleibt_sichtbar(self):
        self.assertEqual(S.t("liste.zaehler", n=1), "1 von {gesamt} Dokumenten")

    def test_pruefer_findet_fehlende_ueberzaehlige_und_platzhalterfehler(self):
        ref = {"a.eins": "x {n}", "a.zwei": "y", "a.drei": "{@a.zwei}"}
        andere = {"a.eins": "x", "a.zwei": "y", "a.vier": "z", "a.drei": "{@a.fehlt}"}
        p = "\n".join(S.pruefe_paar(ref, andere))
        self.assertIn("Platzhalter bei 'a.eins'", p)
        self.assertIn("überzählig 'a.vier'", p)
        self.assertIn("unbekannten Begriff 'a.fehlt'", p)
        self.assertIn("Platzhalter bei 'a.drei'", p)

    def test_pruefer_findet_fehlenden_schluessel(self):
        p = "\n".join(S.pruefe_paar({"a.eins": "x", "a.zwei": "y"}, {"a.eins": "x"}))
        self.assertIn("en: fehlt 'a.zwei'", p)

    def test_pruefer_findet_ungueltige_schluessel_und_leere_werte(self):
        p = "\n".join(S.pruefe_paar({"Falsch": "x", "a.b": ""}, {"Falsch": "x", "a.b": ""}))
        self.assertIn("ungültiger Schlüssel 'Falsch'", p)
        self.assertIn("leerer oder kein Text bei 'a.b'", p)

    def test_sprache_aufloesen(self):
        self.assertEqual(S.sprache_aufloesen("en"), "en")
        self.assertEqual(S.sprache_aufloesen("de"), "de")
        for e in ("system", "", None, "klingonisch"):
            self.assertIn(S.sprache_aufloesen(e), S.SPRACHEN)

    def test_system_sprache_aus_umgebung(self):
        alt = {k: os.environ.get(k) for k in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG")}
        try:
            for k in alt:
                os.environ.pop(k, None)
            if os.name == "nt":
                self.skipTest("Windows fragt die Benutzer-Sprache direkt ab")
            os.environ["LC_ALL"] = "en_GB.UTF-8"
            self.assertEqual(S.system_sprache(), "en")
            os.environ["LC_ALL"] = "de_AT.UTF-8"
            self.assertEqual(S.system_sprache(), "de")
            # 1.5.0: alles außer Deutsch fällt auf Englisch zurück (vorher auf Deutsch)
            for fremd in ("fr_FR.UTF-8", "es_ES.UTF-8", "ja_JP.UTF-8", "C", "pt_BR"):
                os.environ["LC_ALL"] = fremd
                self.assertEqual(S.system_sprache(), "en", fremd)
        finally:
            for k, v in alt.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_unbekannte_sprache_wird_abgewiesen(self):
        with self.assertRaises(ValueError):
            S.setze_sprache("xx")
        with self.assertRaises(ValueError):
            S.lade("xx")


class TestOrdnerwerteStimmenMitKern(unittest.TestCase):
    """Deutsche Ordnerwerte in der Sprachdatei müssen genau den heute gespeicherten Werten des Kerns entsprechen
    (sonst bekäme ein neuer deutscher Ordner andere Wörter als bisher)."""

    def test_standardtypen(self):
        de = S.lade("de")
        werte = [v for k, v in sorted(de.items()) if k.startswith("ordner.typ.")]
        self.assertEqual(sorted(werte), sorted(K.DEFAULT_TYPES))

    def test_standardfelder(self):
        de = S.lade("de")
        self.assertEqual(sorted(de[k] for k in de if k.startswith("ordner.feld.")),
                         sorted(f["name"] for f in K.STANDARD_FELDER))

    def test_herkunft(self):
        de = S.lade("de")
        self.assertEqual(sorted(de[k] for k in de if k.startswith("ordner.herkunft.")), sorted(K.QUELLEN))

    def test_reihenfolge_der_standardtypen_bleibt(self):
        # Die Reihenfolge der Sprachdatei folgt dem Kern; Änderung des Kerns muss hier auffallen.
        self.assertEqual(K.DEFAULT_TYPES[0], "Rechnung")
        self.assertEqual(len(K.DEFAULT_TYPES), 12)


    def test_deutsche_themen_und_regeln_wie_im_kern(self):
        de = S.lade("de")
        self.assertEqual([de[f"ordner.thema.{i:02d}"] for i in range(1, len(K.THEMEN_MUSTER) + 1)], K.THEMEN_MUSTER)
        self.assertEqual(K.ordner_vorgaben("de")["regeln"], K.DEFAULT_RULES)
        self.assertEqual(de["ordner.regel_hinweis"], K.DEFAULT_RULES["hinweis"])
        for key, r in zip(K._REGEL_SCHLUESSEL, K.DEFAULT_RULES["regeln"]):
            self.assertEqual(de[f"ordner.regel.{key}.name"], r["name"])
            self.assertEqual(de[f"ordner.regel.{key}.suchbegriffe"].split("|"), r["suchbegriffe"])


class TestOrdnersprache(unittest.TestCase):
    """Sprache des Dokumentenordners: beim Anlegen gewählt, danach unveränderlich (Entscheidung E2, 08.12.2026)."""

    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="bb_osp_"))
        self.n = 0

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def _arch(self, pfad, **kw):
        self.n += 1
        return K.Archive(pfad, index_dir=self.base / f"idx{self.n}", tmp_dir=self.base / f"tmp{self.n}", **kw)

    def _cfg(self, pfad):
        return json.loads((Path(pfad) / "konfig" / "einstellungen.json").read_text(encoding="utf-8"))

    def test_deutscher_ordner_bleibt_wie_bisher(self):
        a = self._arch(self.base / "de")
        self.assertEqual(a.ordnersprache, "de")
        cfg = self._cfg(a.root)
        self.assertNotIn("ordnersprache", cfg)                      # Format unverändert
        self.assertEqual(cfg["dokumenttypen"], K.DEFAULT_TYPES)
        self.assertEqual(json.loads((a.root / "konfig" / "regeln.json").read_text(encoding="utf-8")), K.DEFAULT_RULES)
        self.assertFalse((a.root / "konfig" / "felder.json").exists())
        self.assertEqual([f["name"] for f in a.load_felder()], ["Betrag", "Fälligkeit"])

    def test_englischer_ordner(self):
        a = self._arch(self.base / "en", ordnersprache="en")
        self.assertEqual(a.ordnersprache, "en")
        cfg = self._cfg(a.root)
        self.assertEqual(cfg["ordnersprache"], "en")
        self.assertEqual(cfg["dokumenttypen"][0], "Invoice")
        self.assertEqual(len(cfg["dokumenttypen"]), len(K.DEFAULT_TYPES))
        themen = json.loads((a.root / "konfig" / "themen.json").read_text(encoding="utf-8"))["themen"]
        self.assertEqual(len(themen), len(K.THEMEN_MUSTER))
        self.assertIn("Taxes", themen)
        self.assertEqual([f["name"] for f in a.load_felder()], ["Amount", "Due date"])
        self.assertIn("Invoice", a.known_types())

    def test_englische_regeln_sind_gueltig_und_verweisen_auf_englische_typen(self):
        v = K.ordner_vorgaben("en")
        K.validate_rules(v["regeln"])
        for r in v["regeln"]["regeln"]:
            self.assertIn(r["typ"], v["typen"])
            self.assertFalse(set(r["suchbegriffe"]) & {x for d in K.DEFAULT_RULES["regeln"] for x in d["suchbegriffe"]} - {"invoice"})

    def test_vorhandener_ordner_behaelt_seine_sprache(self):
        self._arch(self.base / "alt")                                # ohne Vermerk = Deutsch
        a = self._arch(self.base / "alt", ordnersprache="en")       # Wunsch wird ignoriert
        self.assertEqual(a.ordnersprache, "de")
        self.assertNotIn("ordnersprache", self._cfg(a.root))
        self._arch(self.base / "neu", ordnersprache="en")
        b = self._arch(self.base / "neu", ordnersprache="de")
        self.assertEqual(b.ordnersprache, "en")
        self.assertEqual(self._cfg(b.root)["ordnersprache"], "en")

    def test_vermerk_bleibt_nach_programmupdate_und_kopie(self):
        a = self._arch(self.base / "e1", ordnersprache="en")
        cfgp = a.root / "konfig" / "einstellungen.json"
        cfg = self._cfg(a.root)
        cfg["zuletzt_mit"] = "0.1"                                   # simuliert älteren Stand -> Vermerk wird erneuert
        cfgp.write_text(json.dumps(cfg), encoding="utf-8")
        self._arch(self.base / "e1")
        self.assertEqual(self._cfg(a.root)["ordnersprache"], "en")
        kopie = self.base / "e1_kopie"                               # Sicherungskopie/Zurückspielen = Ordnerkopie
        shutil.copytree(a.root, kopie)
        self.assertEqual(self._arch(kopie).ordnersprache, "en")

    def test_ungueltiger_code(self):
        with self.assertRaises(ValueError):
            K.ordnersprache_pruefen("fr")
        with self.assertRaises(ValueError):
            self._arch(self.base / "x", ordnersprache="fr")
        self.assertEqual(K.ordnersprache_pruefen(None), "de")
        self.assertEqual(K.ordnersprache_pruefen(""), "de")

    def test_unbekannter_vermerk_im_ordner_gilt_als_deutsch(self):
        a = self._arch(self.base / "u")
        cfg = self._cfg(a.root)
        cfg["ordnersprache"] = "xx"
        (a.root / "konfig" / "einstellungen.json").write_text(json.dumps(cfg), encoding="utf-8")
        self.assertEqual(self._arch(self.base / "u").ordnersprache, "de")

    def test_server_legt_englischen_ordner_an_und_meldet_sprache(self):
        st = K.Settings(self.base / "einst.json")
        app = B.App(st)
        app.ocr = None
        srv = B.make_server(app)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))

        def post(pfad, d):
            c = http.client.HTTPConnection("127.0.0.1", app.port, timeout=30)
            c.request("POST", pfad, body=json.dumps(d).encode("utf-8"),
                      headers={"Host": f"127.0.0.1:{app.port}", "X-BB-Token": app.token, "Content-Type": "application/json"})
            r = c.getresponse()
            r.read()
            c.close()
            return r.status

        self.assertEqual(post("/api/setup", {"archiv_pfad": str(self.base / "srv"), "ordnersprache": "fr"}), 400)
        self.assertFalse((self.base / "srv").exists())
        self.assertEqual(post("/api/setup", {"archiv_pfad": str(self.base / "srv"), "ordnersprache": "en", "neu_bestaetigt": True}), 200)
        self.assertEqual(app.state()["ordnersprache"], "en")


class TestSpracheEinstellung(unittest.TestCase):
    """Einstellung „Sprache der Oberfläche“: Vorgabe, Prüfung, Übernahme zwischen Rechnern, Server."""

    def setUp(self):
        self._alt = S.aktive_sprache()
        self.base = Path(tempfile.mkdtemp(prefix="bb_spr_"))

    def tearDown(self):
        S.setze_sprache(self._alt)
        shutil.rmtree(self.base, ignore_errors=True)

    def _server(self, sprache):
        st = K.Settings(self.base / "einst.json")
        if sprache is not None:
            st.update({"sprache": sprache})
        app = B.App(st)
        app.ocr = None
        srv = B.make_server(app)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))
        return app

    def _get(self, app, pfad):
        c = http.client.HTTPConnection("127.0.0.1", app.port, timeout=20)
        c.request("GET", pfad, headers={"Host": f"127.0.0.1:{app.port}", "X-BB-Token": app.token})
        r = c.getresponse()
        body = r.read()
        c.close()
        return r.status, json.loads(body.decode("utf-8"))

    def test_vorgabe_system_und_pruefung(self):
        st = K.Settings(self.base / "einst.json")
        self.assertEqual(st["sprache"], "system")
        for gut in ("system", "de", "en"):
            st.update({"sprache": gut})
            self.assertEqual(st["sprache"], gut)
        with self.assertRaises(ValueError):
            st.update({"sprache": "klingonisch"})
        self.assertEqual(st["sprache"], "en")        # abgelehnter Wert ändert nichts

    def test_sprache_gehoert_zur_ansicht_nicht_zum_rechnerunabhaengigen_teil(self):
        self.assertIn("sprache", K.EINST_ANSICHT)

    def test_server_englisch(self):
        app = self._server("en")
        s, st = self._get(app, "/api/state")
        self.assertEqual((s, st["sprache"]), (200, "en"))
        s, d = self._get(app, "/api/sprache")
        self.assertEqual(d["code"], "en")
        self.assertEqual((d["texte"]["begriff.thema"], d["texte"]["begriff.tag"]), ("topic", "tag"))

    def test_speichern_wirkt_erst_nach_neustart(self):
        app = self._server("de")
        c = http.client.HTTPConnection("127.0.0.1", app.port, timeout=20)
        c.request("POST", "/api/settings", body=json.dumps({"sprache": "en"}).encode("utf-8"),
                  headers={"Host": f"127.0.0.1:{app.port}", "X-BB-Token": app.token, "Content-Type": "application/json"})
        r = c.getresponse()
        r.read()
        c.close()
        self.assertEqual(r.status, 200)
        _, st = self._get(app, "/api/state")
        self.assertEqual(st["einstellungen"]["sprache"], "en")      # gespeichert
        self.assertEqual(st["sprache"], "de")                       # laufendes Programm bleibt bis zum Neustart Deutsch
        neu = self._server(None)                                    # „Neustart“: gleiche Einstellungsdatei
        _, st2 = self._get(neu, "/api/state")
        self.assertEqual(st2["sprache"], "en")

    def test_hinweis_auf_neustart_nach_sprachwechsel_1_4_1(self):
        """1.4.1 (Wunsch des Autors): Nach einem Wechsel der Sprache erinnert eine Meldung daran, dass die Wahl erst nach dem Neustart
        gilt und dass das Programm dazu im Infobereich beendet werden muss (Fenster schließen genügt dann nicht)."""
        js = (HERE / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("const sprGeaendert = fSprache.value !== (e.sprache || 'system');", js)
        self.assertIn("if (sprGeaendert) toast(tx('einstellungen.sprache_neustart')", js)
        i = js.index("const sprGeaendert")
        self.assertIn("await post('/api/settings'", js[i:i + 400])                                  # vor dem Speichern gemessen
        for code in ("de", "en"):
            wort = S.lade(code)["rest.beenden_ok"]       # 1.5.0: der Hinweis nennt den Menüpunkt am Symbol so, wie er in der Sprache heißt
            for schluessel in ("einstellungen.sprache_neustart", "einstellungen.sprache_hinweis"):
                text = S.lade(code)[schluessel]
                self.assertIn("Infobereich" if code == "de" else "notification area", text, (code, schluessel))
                self.assertIn(wort, text, (code, schluessel))
        self.assertIn("Fenster", S.lade("de")["einstellungen.sprache_neustart"])
        self.assertIn("closing the window", S.lade("en")["einstellungen.sprache_neustart"])

    def test_ungueltige_sprache_wird_vom_server_abgewiesen(self):
        app = self._server("de")
        c = http.client.HTTPConnection("127.0.0.1", app.port, timeout=20)
        c.request("POST", "/api/settings", body=json.dumps({"sprache": "xx"}).encode("utf-8"),
                  headers={"Host": f"127.0.0.1:{app.port}", "X-BB-Token": app.token, "Content-Type": "application/json"})
        r = c.getresponse()
        r.read()
        c.close()
        self.assertEqual(r.status, 400)

    def test_server_deutsch_ist_wie_bisher(self):
        app = self._server("de")
        s, d = self._get(app, "/api/sprache")
        self.assertEqual((s, d["code"], d["texte"]["begriff.thema"]), (200, "de", "Thema"))

    def test_deutsche_texte_sind_rueckfall_bei_fehlendem_englisch(self):
        app = self._server("en")
        _, d = self._get(app, "/api/sprache")
        de = S.lade("de")
        self.assertEqual(set(d["texte"]), set(de))


class TestOberflaecheTexte(unittest.TestCase):
    """Oberfläche: t() ist da, die Texte werden geladen, und es kommen keine neuen deutschen Texte an der
    Sprachdatei vorbei dazu (Ratsche: BASIS sinkt mit jeder Umstellung, steigt nie)."""

    # Einfach gequotete Zeichenketten in web/app.js und scan.js mit deutschen Merkmalen (Umlaut oder häufiges Wort).
    # Stand 08.12.2026 nach Einbau von t(): 762. Beim Umstellen von Texten auf t() diese Zahl senken.
    BASIS = 4
    js: str               # in setUpClass gesetzt
    scan: str
    handy: str

    @classmethod
    def setUpClass(cls):
        with open(HERE / "web" / "app.js", encoding="utf-8") as f:       # roh lesen (test_babierlos ersetzt Path.read_text)
            cls.js = f.read()
        with open(HERE / "web" / "scan.js", encoding="utf-8") as f:
            cls.scan = f.read()
        with open(HERE / "web" / "handy.js", encoding="utf-8") as f:       # 1.11.0
            cls.handy = f.read()

    def test_hilfsfunktionen_und_laden(self):
        for needle in ("function tx(key, args)", "function txn(key, n, args)", "S.texte = sp.texte; S.sprache = sp.code"):
            self.assertIn(needle, self.js)

    def test_einstellung_ist_im_dialog_und_wird_gespeichert(self):
        for needle in ("sel('s-sprache'", "sprache: fSprache.value", "tx('einstellungen.sprache')"):
            self.assertIn(needle, self.js)

    def test_alle_t_schluessel_der_oberflaeche_sind_in_der_sprachdatei(self):
        genutzt = set(re.findall(r"\btx\('([a-z0-9_]+(?:\.[a-z0-9_]+)+)'", self.js + self.scan + self.handy))
        fehlend = sorted(genutzt - set(S.lade("de")))
        self.assertEqual(fehlend, [])

    def test_keine_neuen_deutschen_texte_an_der_sprachdatei_vorbei(self):
        n = 0
        for js in (self.js, self.scan, self.handy):
            for z in re.findall(r"'((?:[^'\\\n]|\\.){3,})'", js):
                if re.search(r"[äöüÄÖÜß]|\b(der|die|das|und|nicht|Sie|wird|Ordner|Datei|Dokument\w*)\b", z):
                    n += 1
        self.assertLessEqual(n, self.BASIS,
                             f"{n} deutsche Zeichenketten in app.js/scan.js, erlaubt {self.BASIS}: neue Texte über tx('schluessel') "
                             "und beide Sprachdateien ergänzen")

    def test_einzelwoerter_in_chips_sind_uebersetzbar_1_4_2(self):
        """1.4.2 (Befund 11.12.2026 am Bildschirm): „erledigt“ (Fälligkeit) und die Status-Chips der Systemprüfung
        („Vorhanden“, „Fehlt“, „Veraltet“, „Optional“) standen fest auf Deutsch in der englischen Oberfläche. Die Ratsche oben
        sieht solche Einzelwörter nicht, deshalb prüft dieser Test sie ausdrücklich."""
        i = self.js.index("function faellText(f)")
        rumpf = self.js[i:self.js.index("\n}\n", i)]
        self.assertNotIn("return 'erledigt'", rumpf)
        self.assertIn("tx('faell.erledigt')", rumpf)
        i = self.js.index("const KOMP_ST =")
        zeile = self.js[i:self.js.index("\n", i)]
        for wort in ("Vorhanden", "Fehlt", "Veraltet", "Optional"):
            self.assertNotIn(f"'{wort}'", zeile, wort)
        for k in ("ok", "fehlt", "veraltet", "optional"):
            self.assertIn(f"'komp.st_{k}'", zeile)                                 # Textschlüssel, tx erst bei der Anzeige
        self.assertIn("lbl = lblKey ? tx(lblKey) : k.status", self.js)
        de, en = S.lade("de"), S.lade("en")
        for schluessel, wort_de in (("faell.erledigt", "erledigt"), ("komp.st_ok", "Vorhanden"), ("komp.st_fehlt", "Fehlt"),
                                    ("komp.st_veraltet", "Veraltet"), ("komp.st_optional", "Optional")):
            self.assertEqual(de[schluessel], wort_de, schluessel)                 # Deutsch wortgleich wie bisher
            self.assertTrue(en[schluessel].strip(), schluessel)
        for schluessel in ("faell.erledigt", "komp.st_ok", "komp.st_fehlt", "komp.st_veraltet"):
            self.assertNotEqual(en[schluessel], de[schluessel], schluessel)


if __name__ == "__main__":
    unittest.main()


class TestFormate(unittest.TestCase):
    """Datums- und Zahlenformate (nur Anzeige, folgt der Oberflächensprache): Deutsch wortgleich wie bisher."""

    def test_datum_und_zeit(self):
        import datetime
        d = datetime.date(2026, 10, 5)
        self.assertEqual(S.datum_anzeige(d, "de"), "05.10.2026")
        self.assertEqual(S.datum_anzeige(d, "en"), "05 Oct 2026")
        self.assertEqual(S.datum_anzeige(None, "en"), "")
        dt = datetime.datetime(2026, 12, 9, 7, 5)
        self.assertEqual(S.datum_zeit_anzeige(dt, "de"), "09.12.2026 07:05")
        self.assertEqual(S.datum_zeit_anzeige(dt, "en"), "09 Dec 2026 07:05")
        self.assertEqual([S.datum_anzeige(datetime.date(2026, m, 1), "en")[3:6] for m in range(1, 13)], list(S.MONATE_EN))

    def test_betrag(self):
        self.assertEqual(S.betrag_anzeige(1234.5, "de"), "1.234,50 €")
        self.assertEqual(S.betrag_anzeige(-5, "de"), "-5,00 €")
        self.assertEqual(S.betrag_anzeige(1234567.891, "de"), "1.234.567,89 €")
        self.assertEqual(S.betrag_anzeige(1234.5, "en"), "€1,234.50")
        self.assertEqual(S.betrag_anzeige(-5, "en"), "-€5.00")

    def test_aktive_sprache_ist_vorgabe(self):
        alt = S.aktive_sprache()
        self.addCleanup(S.setze_sprache, alt)
        S.setze_sprache("en")
        self.assertEqual(S.betrag_anzeige(2), "€2.00")
        S.setze_sprache("de")
        self.assertEqual(S.betrag_anzeige(2), "2,00 €")

    def test_vorschlaege_folgen_der_oberflaechensprache(self):
        alt = S.aktive_sprache()
        self.addCleanup(S.setze_sprache, alt)
        text = "Rechnung Nr. 1\nGesamtbetrag 1.234,56 EUR\nZahlbar bis 15.10.2026"
        for code, erwartet in (("de", "1.234,56 €"), ("en", "€1,234.56")):
            S.setze_sprache(code)
            a = [x["anzeige"] for x in K.betrag_vorschlaege(text)]
            self.assertIn(erwartet, a)


class TestFormateOberflaeche(unittest.TestCase):
    """Die Formatfunktionen in app.js laufen in Node mit echter Sprachwahl (kleiner Ausschnitt, kein Browser)."""

    @staticmethod
    def _ausschnitt():
        s = (HERE / "web" / "app.js").read_text(encoding="utf-8")
        a = s.index("const enUI = ")
        b = s.index("const fmtBytes = ")
        c = s.index("const nfmt = ")
        d = s.index("const fmtBetrag = ")
        e = s.index("function zahlFuerServer")
        e = s.index("\n}\n", e) + 3
        return s[a:b] + s[c:s.index("\n", c) + 1] + s[d:e]

    def _lauf(self, sprache, ausdruecke, info=None):
        import subprocess
        if shutil.which("node") is None:
            self.skipTest("node fehlt")
        prog = ("const S = { sprache: %s%s };\n" % (json.dumps(sprache), "" if info is None else ", info: " + json.dumps(info))
                + self._ausschnitt()
                + "\nconsole.log(JSON.stringify([" + ",".join(ausdruecke) + "]));\n")
        tmp = Path(tempfile.mkdtemp(prefix="bb_fmt_"))
        self.addCleanup(shutil.rmtree, tmp, True)
        f = tmp / "t.js"
        f.write_text(prog, encoding="utf-8")
        r = subprocess.run([shutil.which("node"), str(f)], capture_output=True, text=True, timeout=60, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_deutsch_wie_bisher(self):
        r = self._lauf("de", ["fmtDate('2026-10-05')", "fmtDate('')", "fmtBetrag(1234.5)", "fmtBetrag(-5)", "nfmt(1234567)",
                              "zahlFuerServer('betrag', '1,234.56')", "zahlFuerServer('zahl', '12,5')"])
        self.assertEqual(r, ["05.10.2026", "–", "1.234,50 €", "-5,00 €", "1.234.567", "1,234.56", "12,5"])

    def test_englisch(self):
        r = self._lauf("en", ["fmtDate('2026-10-05')", "fmtDate('2026-13-05')", "fmtDate('')", "fmtBetrag(1234.5)", "fmtBetrag(-5)",
                              "nfmt(1234567)", "zahlFuerServer('betrag', '1,234.56')", "zahlFuerServer('zahl', '1.234')",
                              "zahlFuerServer('betrag', '€ 12')", "zahlFuerServer('betrag', '12,5')", "zahlFuerServer('betrag', 'abc')",
                              "zahlFuerServer('text', '1,234.5')", "zahlFuerServer('betrag', '-7.5')"])
        self.assertEqual(r, ["05 Oct 2026", "2026-13-05", "–", "€1,234.50", "-€5.00", "1,234,567", "1234,56", "1,234", "12",
                             "12,5", "abc", "1,234.5", "-7,5"])

    def test_format_und_waehrung_je_programm(self):
        """1.6.0: S.info.format/waehrung (Einstellungen) bestimmen Anzeige und Eingabe, unabhängig von der Oberflächensprache."""
        us = {"format": "en-US", "waehrung": "USD"}
        r = self._lauf("de", ["fmtDate('2026-12-05')", "fmtBetrag(1234.5)", "zahlFuerServer('betrag', '$1,234.56')",
                              "datumEingabeParse('03/04/2026')", "datumEingabeParse('13/04/2026')", "datumEingabeParse('04/13/2026')",
                              "datumEingabeAnzeige('2026-12-05')", "datumEingabeParse('02/30/2026')", "waehrSym()"], us)
        self.assertEqual(r, ["Dec 5, 2026", "$1,234.50", "1234,56", "2026-03-04", "2026-04-13", "2026-04-13", "12/05/2026", "", "$"])
        gb = {"format": "en-GB", "waehrung": "GBP"}
        r = self._lauf("de", ["fmtDate('2026-12-05')", "fmtBetrag(-5)", "datumEingabeParse('03/04/2026')", "datumEingabeAnzeige('2026-12-05')",
                              "datumEingabeParse('15.10.2026')", "datumEingabeParse('2026-10-15')"], gb)
        self.assertEqual(r, ["05 Dec 2026", "-£5.00", "2026-04-03", "05/12/2026", "2026-10-15", "2026-10-15"])
        de = {"format": "de", "waehrung": "CHF"}
        r = self._lauf("en", ["fmtDate('2026-12-05')", "fmtBetrag(1234.5)", "zahlFuerServer('betrag', '1,234.56')",
                              "datumEingabeAnzeige('2026-12-05')", "datumEingabeParse('5.12.2026')"], de)
        self.assertEqual(r, ["05.12.2026", "1.234,50 CHF", "1,234.56", "05.12.2026", "2026-12-05"])
        r = self._lauf("en", ["fmtBetrag(1234.5)", "zahlFuerServer('betrag', 'CHF 1\\'234.50')"], {"format": "en-GB", "waehrung": "CHF"})
        self.assertEqual(r, ["CHF 1,234.50", "1234,5"])

    def test_datumfeld_bleibt_beim_formatwechsel_richtig(self):
        """1.6.0 (Befund 13.12.2026, EXE): Ein offenes Datumsfeld mit „02/12/2026“ (UK) las nach dem Wechsel auf US als 12. Februar."""
        import subprocess
        if shutil.which("node") is None:
            self.skipTest("node fehlt")
        js = (HERE / "web" / "app.js").read_text(encoding="utf-8")
        a = js.index("function datumFeld(")
        b = js.index("function feldChips(")
        prog = """
const S = { sprache: 'de', info: { format: 'en-GB', waehrung: 'GBP' } };
const tx = k => k;
class HTMLInputElement { constructor() { this._v = ''; this.dataset = {}; this.ev = {}; }
  get value() { return this._v; } set value(v) { this._v = String(v); }
  addEventListener(n, f) { this.ev[n] = f; } }
const document = { querySelectorAll: () => [globalThis.feld] };
const h = (tag, attrs) => { const e = new HTMLInputElement(); Object.assign(e, { placeholder: attrs.placeholder }); return e; };
""" + js[js.index("const enUI = "):js.index("const fmtBytes = ")] + js[a:b] + """
const f = datumFeld({ value: '2026-12-02' }); globalThis.feld = f;
const r = [f._v, f.value];
S.info.format = 'en-US';
r.push(f.value);                   // Text unverändert: iso gilt weiter
datumFelderAktualisieren();
r.push(f._v, f.value);
f._v = '03/04/2026'; f.ev.input();
r.push(f.value);                   // getippt im US-Format: 4. März
S.info.format = 'de'; datumFelderAktualisieren();
r.push(f._v, f.value);
f._v = 'unsinn'; f.ev.input(); r.push(f.value);
console.log(JSON.stringify(r));
"""
        tmp = Path(tempfile.mkdtemp(prefix="bb_dat_"))
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "t.js").write_text(prog, encoding="utf-8")
        r = subprocess.run([shutil.which("node"), str(tmp / "t.js")], capture_output=True, text=True, timeout=60, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), ["02/12/2026", "2026-12-02", "2026-12-02", "12/02/2026", "2026-12-02",
                                                "2026-03-04", "04.03.2026", "2026-03-04", "unsinn"])


    def test_filterfenster_dokumentdatum_und_datumsfelder(self):
        """1.7.0: Das Filter-Fenster hat die Zeile „Dokumentdatum“ (Kennung _datum); von/bis sind Textfelder im Programmformat,
        ein einzelner Tag = von und bis gleich; Zeiträume und Rückweg (Chip, erneutes Öffnen) stimmen."""
        import subprocess
        if shutil.which("node") is None:
            self.skipTest("node fehlt")
        js = (HERE / "web" / "app.js").read_text(encoding="utf-8")
        a, b = js.index("function datumFeld("), js.index("function feldChips(")
        c, d = js.index("const DATUM_PRESETS = ["), js.index("function feldSetzenDialog(")
        prog = """
const S = { sprache: 'de', info: { format: 'de', waehrung: 'EUR' }, ff: [], f: {}, felderDef: [{ id: 'faelligkeit', name: 'Fälligkeit', art: 'datum' }, { id: 'betrag', name: 'Betrag', art: 'betrag' }] };
const tx = (k, p) => k + (p ? JSON.stringify(p) : '');
const flach = k => (Array.isArray(k) ? k.flatMap(flach) : k === null || k === undefined || k === false ? [] : [k]);
class HTMLInputElement { constructor(tag) { this.tag = tag; this._v = ''; this.dataset = {}; this.ev = {}; this.hidden = false; this.kids = []; }
  get value() { return this._v; } set value(v) { this._v = String(v); }
  addEventListener(n, f) { this.ev[n] = f; } }
const h = (tag, attrs, ...kids) => { const e = new HTMLInputElement(tag); Object.assign(e, attrs || {}); e.kids = flach(kids);
  if (tag === 'select') { const o = e.kids.find(x => x.selected) || e.kids[0]; e._v = o ? o._v : ''; } return e; };
const icon = () => 'ic';
const document = { querySelectorAll: () => [] };
let dlg = null, geschlossen = 0, geladen = 0;
const openDialog = o => { dlg = o; return { close() { geschlossen++; } }; };
const clearFilters = () => {}, renderDetail = () => {}, loadDocs = () => { geladen++; };
""" + js[js.index("const enUI = "):js.index("const fmtBytes = ")] + js[a:b] + js[js.index("function zahlFuerServer("):js.index("function fmtFeld(")] + "const FELD_UI = { datum: ['calendar', 'gold'], betrag: ['euro', 'green'], text: ['info', 'slate'] };\n" + js[c:d] + """
stammFilterZeilen = () => [];
const zeilen = () => { const r = []; (function lauf(k) { if (k.kids) { if ((k.class || '') === 'ffrow') r.push(k); else k.kids.forEach(lauf); } })(dlg.body); return r; };
const ein = z => { const box = z.kids[2]; return { sel: z.kids[1], von: box.kids[0].kids[1], bis: box.kids[1].kids[1], vonBox: box.kids[0], bisBox: box.kids[1], name: z.kids[0].kids[1] }; };
const anwenden = () => dlg.footer[2].onclick();
const tippe = (el, t) => { el._v = t; el.ev.input(); };
const r = [];
openFeldFilter();
let z = zeilen();
r.push(z.length, ein(z[0]).name, ein(z[1]).name);                       // Dokumentdatum zuerst, dann Fälligkeit, Betrag
let e = ein(z[0]);
r.push(e.von.tag, e.vonBox.hidden, e.bisBox.hidden);                     // Textfeld; ohne Auswahl versteckt
e.sel._v = 'bereich'; e.sel.ev.change();
r.push(e.vonBox.hidden, e.bisBox.hidden, e.vonBox.tag);
tippe(e.von, '02.10.2026'); tippe(e.bis, '02.10.2026');
anwenden(); r.push(JSON.stringify(S.ff), geschlossen, geladen);          // ein einzelner Tag
S.info.format = 'en-US';
openFeldFilter(); z = zeilen(); e = ein(z[0]);
r.push(e.sel.value, e.von.value, e.von._v);     // gespeicherte ISO-Werte werden im Programmformat gezeigt
tippe(e.von, '10/03/2026'); r.push(e.von.value);                          // US: 3. Oktober
anwenden(); r.push(JSON.stringify(S.ff));
S.info.format = 'de';
openFeldFilter(); e = ein(zeilen()[0]); e.sel._v = 'p:gestern'; anwenden(); r.push(JSON.stringify(S.ff));
r.push(ffText(S.ff[0]));
openFeldFilter(); r.push(ein(zeilen()[0]).sel.value);
S.ff = [{ feld: '_datum', modus: 'bereich', von: '2026-10-02', bis: '2026-10-02' }];
r.push(ffText(S.ff[0]));
openFeldFilter(); e = ein(zeilen()[0]); r.push(e.sel.value, e.von._v, e.bis._v);
e = ein(zeilen()[1]); e.sel._v = 'bereich'; e.sel.ev.change(); tippe(e.von, '31.12.2026');   // eigenes Datumsfeld: ebenfalls Textfeld
anwenden(); r.push(JSON.stringify(S.ff));
console.log(JSON.stringify(r));
"""
        tmp = Path(tempfile.mkdtemp(prefix="bb_ff_"))
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "t.js").write_text(prog, encoding="utf-8")
        r = subprocess.run([shutil.which("node"), str(tmp / "t.js")], capture_output=True, text=True, timeout=60, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        erg = json.loads(r.stdout)
        self.assertEqual(erg[:3], [3, "ff2.dokdatum", "Fälligkeit"])
        self.assertEqual(erg[3:6], ["input", True, True])
        self.assertEqual(erg[6:9], [False, False, "label"])
        self.assertEqual(json.loads(erg[9]), [{"feld": "_datum", "modus": "bereich", "von": "2026-10-02", "bis": "2026-10-02"}])
        self.assertEqual(erg[10:12], [1, 1])
        self.assertEqual(erg[12:15], ["bereich", "2026-10-02", "10/02/2026"])
        self.assertEqual(erg[15], "2026-10-03")
        self.assertEqual(json.loads(erg[16]), [{"feld": "_datum", "modus": "bereich", "von": "2026-10-03", "bis": "2026-10-02"}])
        self.assertEqual(json.loads(erg[17]), [{"feld": "_datum", "modus": "bereich", "von": "heute-1", "bis": "heute-1"}])
        self.assertIn("ff2.dokdatum", erg[18])
        self.assertIn("dp.gestern", erg[18])
        self.assertEqual(erg[19], "p:gestern")
        self.assertIn("02.10.2026", erg[20])
        self.assertEqual(erg[21:24], ["bereich", "02.10.2026", "02.10.2026"])
        self.assertEqual(json.loads(erg[24]), [{"feld": "_datum", "modus": "bereich", "von": "2026-10-02", "bis": "2026-10-02"},
                                               {"feld": "faelligkeit", "modus": "bereich", "von": "2026-12-31"}])   # bestehender Filter bleibt


class TestLibreOfficeMindest(unittest.TestCase):
    def test_mehrere_staende_mit_oder_je_sprache(self):
        self.assertEqual(S.lade("de")["lo.oder"], " oder ")
        self.assertEqual(K.lo_mindest_text("1.0"), "26.2.7 oder 26.8.3")        # Deutsch wie bisher
        alt = S.aktive_sprache()
        try:
            S.setze_sprache("en")
            self.assertEqual(K.lo_mindest_text("1.0"), "26.2.7 or 26.8.3")
        finally:
            S.setze_sprache(alt)


class TestRestlichesDeutschInOberflaeche(unittest.TestCase):
    def test_keine_festen_deutschen_woerter_mehr_an_diesen_stellen(self):
        js = (Path(__file__).parent / "web" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("{ value: '' }, 'alle')", js)
        self.assertNotIn("Bitte diese Dokumente kurz ansehen", js)
        self.assertEqual(S.lade("de")["herk.alle"], "alle")


class TestEnglischeKurzfassung(unittest.TestCase):
    HERE = Path(__file__).parent

    def test_dateien_da_und_als_entwurf_gekennzeichnet(self):
        hb = (self.HERE / "Handbuch.en.html").read_text(encoding="utf-8")
        rd_ = (self.HERE / "README.en.md").read_text(encoding="utf-8")
        self.assertIn('<html lang="en">', hb)
        self.assertIn(K.VERSION, hb)
        self.assertIn(K.VERSION, rd_)
        self.assertIn("draft", hb.lower())
        self.assertIn("draft", rd_.lower())
        for text in (hb, rd_):
            self.assertIn("developed with Claude (Anthropic)", text)
            self.assertIn("at your own risk", text)

    def test_handbuch_route_folgt_der_oberflaechensprache(self):
        tmp = Path(tempfile.mkdtemp(prefix="bb_hb_"))
        self.addCleanup(shutil.rmtree, tmp, True)
        alt = S.aktive_sprache()
        self.addCleanup(S.setze_sprache, alt)
        app = B.App(K.Settings(tmp / "einst.json"))
        srv = B.make_server(app)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))
        for sprache, erwartet in (("en", b"Manual (version"), ("de", b"Handbuch")):
            S.setze_sprache(sprache)
            c = http.client.HTTPConnection("127.0.0.1", app.port, timeout=10)
            c.request("GET", "/handbuch", headers={"Host": f"127.0.0.1:{app.port}", "X-BB-Token": app.token})
            r = c.getresponse()
            body = r.read()
            c.close()
            self.assertEqual(r.status, 200)
            self.assertIn(erwartet, body)
            self.assertEqual(sprache == "en", b"Manual (version" in body)


class TestAutorzeile(unittest.TestCase):
    def test_autorzeile_je_sprache_und_deutsch_wie_die_konstante(self):
        self.assertEqual(S.lade("de")["autor.text"], K.AUTHOR)
        self.assertEqual(S.lade("en")["autor.text"], "Bernhard Lickert, developed with Claude (Anthropic)")
        e = [{"id": "a", "datum": "2025-01-02", "titel": "A", "korrespondent": "", "typ": "", "tags": [], "original": "",
              "pdf": "dokumente/2025/a.pdf", "geloescht": False, "text": ""}]
        self.assertIn("entwickelt mit Claude", K.inhaltsverzeichnis_html(e))
        self.assertIn("developed with Claude", K.inhaltsverzeichnis_html(e, "en"))
        self.assertNotIn("entwickelt mit", K.inhaltsverzeichnis_html(e, "en"))


class TestSeitenAnzeige(unittest.TestCase):
    def test_seitenzahl_und_seitenleiste_folgen_der_sprache(self):
        js = (Path(__file__).parent / "web" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("it.seiten + ' S.'", js)
        self.assertIn("tx('imp.seiten', { n: it.seiten })", js)
        self.assertEqual(S.lade("de")["imp.seiten"], "{n} S.")          # Deutsch wie bisher
        self.assertEqual(S.lade("en")["imp.seiten"], "{n} p.")
        self.assertIn("k === 'layout_seite' && enUI()", js)


class TestHerkunftAnzeige(unittest.TestCase):
    def test_herkunft_im_detail_folgt_der_oberflaechensprache(self):
        js = (Path(__file__).parent / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("quelle: enUI() ? (HERKUNFT_NAME[m.quelle] || m.quelle) : m.quelle", js)   # Englisch übersetzt, Deutsch wie bisher
        en = S.lade("en")
        for k in ("scanner", "foto", "email", "datei", "ordner"):
            self.assertIn(f"herk.{k}", en)


class TestOrdnerTexteInOrdnersprache(unittest.TestCase):
    """Texte, die im Dokumentenordner stehen (LIES_MICH.txt, Starthilfe, Inhaltsverzeichnis.html, Hinweise in konfig\\),
    folgen der Sprache des Ordners. Deutsch bleibt wortgleich zu 1.3.0."""

    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="bb_otx_"))
        self.addCleanup(shutil.rmtree, self.base, True)
        self.n = 0

    def _arch(self, name, **kw):
        self.n += 1
        return K.Archive(self.base / name, index_dir=self.base / f"i{self.n}", tmp_dir=self.base / f"t{self.n}", **kw)

    def _lies(self, p):
        return Path(p).read_text(encoding="utf-8").replace("\r\n", "\n")

    def test_deutsche_texte_stehen_unveraendert_in_de_json(self):
        de = S.lade("de")
        self.assertEqual(de["ordner.liesmich"], K.README_TEXT)
        self.assertEqual(de["ordner.originale_hilfe"], K.ORIGINALE_HILFE_TEXT)
        self.assertEqual(de["ordner.hinweis.themen_neu"].replace("{@tool.verwalten}", "Verwalten").replace("{@stamm.thema_t}", "Themen"),
                         "Feste Themen-Tags (Vorschläge im Tag-Feld). Muster-Themen aus dem Programm; erweiterbar unter Verwalten → Themen.")

    def test_deutscher_ordner_wie_bisher(self):
        a = self._arch("de")
        self.assertEqual(self._lies(a.root / "LIES_MICH.txt"), K.README_TEXT)
        self.assertEqual(self._lies(a.root / "originale" / "LIES_MICH.txt"), K.ORIGINALE_HILFE_TEXT)
        themen = json.loads((a.root / "konfig" / "themen.json").read_text(encoding="utf-8"))
        self.assertEqual(themen["hinweis"], "Feste Themen-Tags (Vorschläge im Tag-Feld). Muster-Themen aus dem Programm; erweiterbar unter Verwalten → Themen.")
        a.save_themen(["A"])
        self.assertEqual(json.loads((a.root / "konfig" / "themen.json").read_text(encoding="utf-8"))["hinweis"],
                         "Feste Themen-Tags (Vorschläge im Tag-Feld). Erweiterbar unter Verwalten → Themen.")
        a.save_ansichten([])
        self.assertEqual(json.loads((a.root / "konfig" / "ansichten.json").read_text(encoding="utf-8"))["hinweis"],
                         "Gespeicherte Ansichten (Suche, Filter, Sortierung). Verwalten in der Seitenleiste unter „Ansichten“.")
        a.save_korr_konfig({"korrespondenten": []})
        self.assertEqual(json.loads((a.root / "konfig" / "korrespondenten.json").read_text(encoding="utf-8"))["hinweis"],
                         "Kennzeichen je Korrespondent (zusätzlich zum Namen) für die automatische Erkennung beim Import. "
                         "Bearbeiten unter Verwalten → Korrespondent-Erkennung.")

    def test_englischer_ordner_schreibt_englisch(self):
        a = self._arch("en", ordnersprache="en")
        self.assertEqual(self._lies(a.root / "LIES_MICH.txt"), S.lade("en")["ordner.liesmich"])
        self.assertTrue(self._lies(a.root / "LIES_MICH.txt").startswith("Babierlos – archive folder"))
        self.assertEqual(self._lies(a.root / "originale" / "LIES_MICH.txt"), S.lade("en")["ordner.originale_hilfe"])
        themen = json.loads((a.root / "konfig" / "themen.json").read_text(encoding="utf-8"))
        self.assertEqual(themen["hinweis"], "Fixed topic tags (suggestions in the tag field). Sample topics from the program; extendable under Manage → Topics.")
        a.save_ansichten([])
        self.assertIn("Saved views", json.loads((a.root / "konfig" / "ansichten.json").read_text(encoding="utf-8"))["hinweis"])
        a.save_korr_konfig({"korrespondenten": []})
        self.assertIn("Correspondent recognition", json.loads((a.root / "konfig" / "korrespondenten.json").read_text(encoding="utf-8"))["hinweis"])

    def test_lies_mich_wird_beim_oeffnen_in_ordnersprache_erneuert(self):
        a = self._arch("en2", ordnersprache="en")
        (a.root / "LIES_MICH.txt").write_text("alt", encoding="utf-8")
        b = self._arch("en2")                                   # vorhandener Ordner behält Englisch
        self.assertEqual(b.ordnersprache, "en")
        self.assertEqual(self._lies(b.root / "LIES_MICH.txt"), S.lade("en")["ordner.liesmich"])

    def test_inhaltsverzeichnis_deutsch_und_englisch(self):
        e = [{"id": "a", "datum": "2025-01-02", "titel": "Alt", "korrespondent": "X", "typ": "T", "tags": [], "original": "alt.pdf",
              "pdf": "dokumente/2025/a.pdf", "geloescht": False, "text": "hallo"},
             {"id": "c", "datum": "", "titel": "Ohne", "korrespondent": "", "typ": "", "tags": [], "original": "", "pdf": "",
              "geloescht": False, "text": ""},
             {"id": "b", "datum": "", "titel": "", "korrespondent": "", "typ": "", "tags": [], "original": "", "pdf": "",
              "geloescht": True, "text": ""}]
        de = K.inhaltsverzeichnis_html(e)
        self.assertIn('<html lang="de">', de)
        for s in ("Inhaltsverzeichnis Ihres Dokumentenordners", "02.01.2025", "Ursprünglicher Dateiname", "(ohne Titel)",
                  "Papierkorb", "Strg+F", "Ohne Datum", "Klicken: sortieren", "Nur Korrespondent: ", "Filter aufheben"):
            self.assertIn(s, de)
        en = K.inhaltsverzeichnis_html(e, "en")
        self.assertIn('<html lang="en">', en)
        for s in ("Table of contents of your document folder", "02 Jan 2025", "Original file name", "(untitled)", "Trash",
                  "Ctrl+F", "Undated", "Click to sort", "Only correspondent: ", "Clear filter", "2 documents"):
            self.assertIn(s, en)
        for s in ("Inhaltsverzeichnis Ihres", "Ursprünglicher", "Papierkorb", "Strg+F", "02.01.2025", "Klicken: sortieren"):
            self.assertNotIn(s, en)
        self.assertIn('data-v="2025-01-02"', en)              # Sortierwert bleibt ISO

    def test_mail_marke_mit_anhaengen(self):
        def mk(n):
            e = [{"id": "m", "datum": "2025-01-02", "titel": "Mail", "korrespondent": "", "typ": "", "tags": [], "original": "",
                  "pdf": "dokumente/2025/m.pdf", "geloescht": False, "text": "", "rolle": "mail", "gruppe": "g"}]
            for i in range(n):
                e.append({"id": f"a{i}", "datum": "2025-01-02", "titel": f"A{i}", "korrespondent": "", "typ": "", "tags": [],
                          "original": "", "pdf": f"dokumente/2025/a{i}.pdf", "geloescht": False, "text": "",
                          "rolle": "anhang", "gruppe": "g"})
            return e
        for n, de, en in ((1, "E-Mail mit 1 Anhang<", "Email with 1 attachment<"), (2, "E-Mail mit 2 Anhängen<", "Email with 2 attachments<")):
            self.assertIn(de, K.inhaltsverzeichnis_html(mk(n)))
            self.assertIn(en, K.inhaltsverzeichnis_html(mk(n), "en"))

    def test_inhaltsverzeichnis_datei_im_englischen_ordner(self):
        a = self._arch("en3", ordnersprache="en")
        self.assertEqual(a.inhaltsverzeichnis_schreiben(), "geschrieben")
        t = (a.root / K.INHALTSVERZEICHNIS).read_text(encoding="utf-8")
        self.assertIn("As of: ", t)
        self.assertNotIn("Uhr", t)
        self.assertEqual(a.inhaltsverzeichnis_schreiben(), "unveraendert")


# ── 1.5.0: Wächtertest „deutsche Texte in Python“ (Ratsche) ──────────────────────────────────────────────────────────
# Zählt deutsche Zeichenketten in den babierlos_*.py, die vermutlich in die Oberfläche kommen (ohne Protokoll, Docstrings,
# Erkennungsmuster, Befehlszeilen-Hilfe). Die Zahl je Modul darf nie steigen; sinkt sie, wird BASIS gesenkt.
# Neue Oberflächentexte gehören in sprachen\de.json/en.json und werden mit SP.t(...) geholt.
import ast  # noqa: E402

_GERM = re.compile(r"[äöüÄÖÜß]|\b(und|nicht|oder|wird|ist|kein|keine|Datei|Ordner|Dokument\w*|bitte|Bitte|Seite|Fehler|fehlgeschlagen|gefunden|werden|wurde|konnte|nur|mit|ohne|für|aus|nach|von|beim|im|zum|zur|des|dem|den|ein|eine|einen|Prüf\w*|Hinweis)\b")
_SCHLUESSEL = re.compile(r"[a-z0-9_]+(\.[a-z0-9_]+)+")
_LOGF = re.compile(r"(^|\.)(log|_log|warn|warning|info|debug|error|print|_say|say|ausgabe|protokoll)$", re.I)


def _zaehle_python_texte(root):
    erg = {}
    for f in sorted(os.listdir(root)):
        if not ((f.startswith("babierlos_") or f == "babierlos.py") and f.endswith(".py")): continue   # 1.9.0: Hauptmodul heißt babierlos.py (vorher babierlos_bl.py)
        tree = ast.parse(open(os.path.join(root, f), encoding="utf-8").read())
        par = {c: n for n in ast.walk(tree) for c in ast.iter_child_nodes(n)}
        docs = set()
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)) and n.body and isinstance(n.body[0], ast.Expr) and isinstance(getattr(n.body[0], "value", None), ast.Constant):
                docs.add(id(n.body[0].value))
        seen = set(); c = 0
        for n in ast.walk(tree):
            if not (isinstance(n, ast.Constant) and isinstance(n.value, str)): continue
            v = n.value
            if len(v.strip()) < 3 or not _GERM.search(v) or id(n) in docs or _SCHLUESSEL.fullmatch(v): continue   # Sprachschlüssel wie „iv.keine“ sind keine Texte
            kind = "UI"; p = n
            while p in par:
                p = par[p]
                if isinstance(p, ast.Call):
                    fn = ast.unparse(p.func)
                    if _LOGF.search(fn): kind = "LOG"; break
                    if fn.endswith("add_argument"): kind = "CLI"; break
                    if re.search(r"(re\.(compile|search|match|sub|findall|fullmatch|finditer|split)|Muster|_RE\b)", fn): kind = "MUSTER"; break
                if isinstance(p, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)): break
            if kind == "UI":
                if re.search(r"[\\\[\]\(\)\|\?\*\+\{\}\^\$]{2,}|\(\?[:<!=]", v): kind = "MUSTER"
                elif len(v) > 200 and v.count("\n") > 3 and "====" in v: kind = "DATEI"
            if kind != "UI": continue
            key = (n.lineno, v)
            if key in seen: continue
            seen.add(key); c += 1
        erg["bl" if f == "babierlos.py" else f[len("babierlos_"):-3]] = c   # Schlüssel „bl“ = Hauptmodul, Basiszahl unverändert
    return erg


PYTHON_TEXTE_BASIS = {'bl': 4, 'erechnung': 6, 'gsinstall': 5, 'kern': 91, 'msg': 0, 'plattform': 0, 'scan': 7, 'scandienst': 3, 'sicherung': 1, 'sprache': 6, 'tray': 8, 'tray_linux': 2, 'update': 5}


class TestPythonTexteRatsche(unittest.TestCase):
    def test_deutsche_konstanten_wie_sprachdatei(self):
        """DISCLAIMER und SELBSTBESCHREIBUNG bleiben als deutsche Konstanten (Tests, Werkzeuge); die Oberfläche holt sie aus den Sprachdateien."""
        de = S.lade("de")
        self.assertEqual(K.DISCLAIMER, de["kn.haftung"])
        self.assertEqual(K.SELBSTBESCHREIBUNG, de["kn.selbstbeschreibung"])

    def test_deutsche_python_texte_steigen_nicht(self):
        ist = _zaehle_python_texte(str(Path(__file__).resolve().parent))
        zu_viel = {m: (n, PYTHON_TEXTE_BASIS.get(m, 0)) for m, n in ist.items() if n > PYTHON_TEXTE_BASIS.get(m, 0)}
        self.assertEqual(zu_viel, {}, "Neue deutsche Oberflächentexte im Python-Code: in sprachen\\de.json/en.json eintragen und mit SP.t holen")

    def test_basis_nicht_zu_hoch(self):
        ist = _zaehle_python_texte(str(Path(__file__).resolve().parent))
        zu_hoch = {m: (n, ist.get(m, 0)) for m, n in PYTHON_TEXTE_BASIS.items() if ist.get(m, 0) < n}
        self.assertEqual(zu_hoch, {}, "Zahl gesunken: PYTHON_TEXTE_BASIS in test_babierlos_sprache.py auf den neuen Wert senken")


class TestAnsichtTextNeu150(unittest.TestCase):
    def test_filter_neu_hat_einen_text(self):
        """1.5.0 (Befund 12.12.2026, EXE: Tooltip „Search “Haus” · undefined“): Eine gespeicherte Ansicht mit dem Filter „neu“ (zuletzt importiert)
        lief in ansichtText in `${fl[k]}` und zeigte „undefined“. Jeder Filterschlüssel, den aktuelleAnsicht schreibt, braucht einen Zweig."""
        js = (HERE / "web" / "app.js").read_text(encoding="utf-8")
        kopf = js.split("function ansichtText(a) {", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("k === 'neu' ? tx('stat.53')", kopf)
        for k in ("'ocr'", "'pruefen'", "'faellig'"):
            self.assertIn("k === " + k, kopf)
        schreibt = js.split("function aktuelleAnsicht() {", 1)[1].split("\n}\n", 1)[0]
        for k in re.findall(r"f\.(\w+) = '1'", schreibt):
            self.assertIn("k === '" + k + "'", kopf, k)


class TestAuftragstitelOcr150(unittest.TestCase):
    """1.5.0: Der Titel des Auftrags „Texterkennung“ kam fest auf Deutsch (Jobs-Dialog der englischen Oberfläche)."""

    def test_titel_kommen_aus_der_sprachdatei(self):
        quelle = Path(B.__file__).read_text(encoding="utf-8")
        self.assertNotIn('Job("ocr", "Texterkennung"', quelle)
        self.assertNotIn('Job("ocr", f"Texterkennung', quelle)
        self.assertIn("SP.t('bl.job.ocr')", quelle)
        self.assertIn("SP.t('bl.job.ocr_n', n=len(ids))", quelle)

    def test_schluessel_in_beiden_sprachen(self):
        import babierlos_sprache as SP
        self.assertEqual(SP.t_in("de", "bl.job.ocr_n", n=3), "Texterkennung (3)")
        self.assertEqual(SP.t_in("en", "bl.job.ocr_n", n=3), "Text recognition (3)")
        self.assertEqual(SP.t_in("en", "bl.job.ocr"), "Text recognition")


class TestNeuerOrdnerAusEinstellungen150(unittest.TestCase):
    """1.5.0 (Befund 12.12.2026): Ein Ordnerwechsel in den Einstellungen legte den neuen Ordner immer deutsch an, auch bei
    englischer Oberfläche (nur das Willkommensfenster fragte nach der Sprache)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self._alt = SP.aktive_sprache()
        self.addCleanup(SP.setze_sprache, self._alt)

    def app(self):
        a = B.App(B.K.Settings(self.tmp / "e.json"))
        a.ocr = None
        a.load_archive(str(self.tmp / "alt_de"))                    # bei „de“ angelegt
        return a

    def test_neuer_ordner_folgt_der_oberflaeche(self):
        SP.setze_sprache("de")
        a = self.app()
        SP.setze_sprache("en")
        try:
            a.update_settings({"archiv_pfad": str(self.tmp / "neu_en"), "archiv_neu_ok": True})
            self.assertEqual(a.archive.ordnersprache, "en")
        finally:
            a.archive = None

    def test_vorhandener_ordner_behaelt_seine_sprache(self):
        SP.setze_sprache("de")
        a = self.app()
        SP.setze_sprache("en")
        try:
            a.update_settings({"archiv_pfad": str(self.tmp / "alt_de")})   # unverändert gleicher Pfad
            self.assertEqual(a.archive.ordnersprache, "de")
        finally:
            a.archive = None


class TestTitelXmlRechnung150(unittest.TestCase):
    """1.5.0 (Befund 12.12.2026): Der Titel einer reinen XML-Rechnung begann im englischen Ordner mit „Rechnung“."""

    def titel(self, sprache):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        a = B.K.Archive(tmp / "a", index_dir=tmp / "i", tmp_dir=tmp / "t", ordnersprache=sprache)
        a.configure(ocr=None, render_dpi=200)
        xml = sorted((Path(__file__).parent / "testdaten" / "erechnung").glob("*.xml"))[0]
        r = a.import_file(xml, quelle="Datei")[0]
        self.assertEqual(r["status"], "importiert", r)
        return a.get(r["id"])["titel"]

    def test_deutscher_ordner_bleibt_rechnung(self):
        self.assertTrue(self.titel("de").startswith("Rechnung "))

    def test_englischer_ordner_beginnt_mit_invoice(self):
        self.assertTrue(self.titel("en").startswith("Invoice "), self.titel("en"))


class TestAblagenamenOrdnersprache160(unittest.TestCase):
    """1.6.0 (Befund 12.12.2026): Die festen Ersatzwörter im Dateinamen („ohne-Datum“, „Unbekannt“, „Dokument“) erschienen
    im englischen Ordner deutsch. Neu angelegte Dateien folgen der Ordnersprache; vorhandene Namen bleiben (Chesterton's Fence)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def arch(self, name, sprache):
        return K.Archive(self.tmp / name, index_dir=self.tmp / (name + "_i"), tmp_dir=self.tmp / (name + "_t"), ordnersprache=sprache)

    def test_deutscher_ordner_unveraendert(self):
        a = self.arch("de", "de")
        self.assertEqual(a._year_dir(""), "ohne-Datum")
        self.assertEqual(a._basename("", "", "", "abc123", "ohne-Datum"), "ohne-Datum_Unbekannt_Dokument_abc123")

    def test_englischer_ordner_englische_ersatzwoerter(self):
        a = self.arch("en", "en")
        self.assertEqual(a._year_dir(""), "no-date")
        self.assertEqual(a._year_dir("2026-12-12"), "2026")
        self.assertEqual(a._basename("", "", "", "abc123", "no-date"), "no-date_Unknown_Document_abc123")
        self.assertEqual(a._basename("2026-12-12", "", "", "abc123", "2026"), "2026-12-12_Unknown_Document_abc123")
        self.assertEqual(a._basename("2026-12-12", "Example Supplies", "Invoice", "abc123", "2026"),
                         "2026-12-12_Example-Supplies_Invoice_abc123")

    def test_vorhandener_jahresordner_ohne_datum_wird_weiterverwendet(self):
        a = self.arch("en2", "en")
        (a.root / "dokumente" / "ohne-Datum").mkdir(parents=True)
        self.assertEqual(a._year_dir(""), "ohne-Datum")

    def test_alter_name_im_englischen_ordner_behaelt_seine_ersatzwoerter(self):
        a = self.arch("en3", "en")
        alt = "dokumente/ohne-Datum/ohne-Datum_Unbekannt_Dokument_abc123.pdf"
        self.assertEqual(a._year_dir("", alt), "ohne-Datum")
        self.assertEqual(a._basename("", "", "", "abc123", "ohne-Datum", alt), "ohne-Datum_Unbekannt_Dokument_abc123")
        self.assertEqual(a._basename("", "Müller", "", "abc123", "ohne-Datum", alt), "ohne-Datum_Müller_Dokument_abc123")
        self.assertEqual(a._year_dir("2026-12-12", alt), "2026")
        self.assertEqual(a._basename("2026-12-12", "", "", "abc123", "2026", alt), "2026-12-12_Unbekannt_Dokument_abc123")
        neu = "dokumente/no-date/no-date_Unknown_Document_abc123.pdf"
        self.assertEqual(a._basename("", "", "", "abc123", "no-date", neu), "no-date_Unknown_Document_abc123")

    def test_dateiname_erkennung_kennt_beide_sprachen(self):
        for n in ("ohne-Datum_Unbekannt_Dokument_abc123.pdf", "no-date_Unknown_Document_abc123.pdf",
                  "2026-12-12_X_Y_abc123.pdf"):
            self.assertTrue(K.Archive._PDF_NAME_RE.match(n), n)

    def _pdf(self, a, jahr, name):
        from pypdf import PdfWriter
        ziel = a.root / "dokumente" / jahr
        ziel.mkdir(parents=True, exist_ok=True)
        w = PdfWriter()
        w.add_blank_page(width=200, height=200)
        with open(ziel / name, "wb") as f:
            w.write(f)
        return ziel / name

    def test_ruecklesen_englischer_ordner(self):
        a = self.arch("en4", "en")
        for jahr, name in (("no-date", "no-date_Unknown_Document_abc123.pdf"),
                           ("ohne-Datum", "ohne-Datum_Unbekannt_Dokument_abd123.pdf")):
            m = a._meta_wiederherstellen_aus_pdf(self._pdf(a, jahr, name))
            self.assertEqual((m["datum"], m["korrespondent"], m["typ"]), ("", "", ""), name)

    def test_ruecklesen_deutscher_ordner_laesst_englisches_wort_stehen(self):
        a = self.arch("de2", "de")
        m = a._meta_wiederherstellen_aus_pdf(self._pdf(a, "ohne-Datum", "ohne-Datum_Unbekannt_Dokument_abc123.pdf"))
        self.assertEqual((m["datum"], m["korrespondent"], m["typ"]), ("", "", ""))
        m = a._meta_wiederherstellen_aus_pdf(self._pdf(a, "2026", "2026-01-02_Unknown_Document_abd123.pdf"))
        self.assertEqual((m["korrespondent"], m["typ"]), ("Unknown", "Document"))

    def test_import_im_englischen_ordner_ohne_angaben(self):
        a = self.arch("en5", "en")
        a.configure(ocr=None, render_dpi=200)
        pdf = self._pdf(a, "x", "scan.pdf")
        r = a.import_file(pdf, quelle="Datei")[0]
        self.assertEqual(r["status"], "importiert", r)
        rel = a.get(r["id"])["pdf"]
        self.assertIn("_Unknown_Document_", rel)               # das Datum kommt hier aus dem Dateidatum, daher nicht „no-date“
        self.assertNotIn("Unbekannt", rel)
        self.assertNotIn("Dokument", rel)
        self.assertTrue(a.path(rel).is_file())
