# -*- coding: utf-8 -*-
"""Tests 1.6.0: Formatwahl (Datum, Zahl), Standardwährung und englische Erkennung im Dokumenttext.
Beispiele stammen zum Teil aus Werkzeuge/Testdokumente/Testdokumente_Import_EN_1.5.0.zip (Datei 6: 312.40 EUR, 15 January 2027;
Datei 7/8: 214.20 EUR, 29 Dec 2026)."""
import datetime
import shutil
import tempfile
import unittest
from pathlib import Path

import babierlos as B
import babierlos_erechnung as ER
import babierlos_kern as K
import babierlos_sprache as SP

D = datetime.date
SPAET = D(2030, 1, 1)           # „heute“ weit hinter den Testdaten


class _Basis(unittest.TestCase):
    def setUp(self):
        self._sprache = SP.aktive_sprache()
        SP.setze_sprache("de")
        SP.setze_format("")
        SP.setze_waehrung("EUR")

    def tearDown(self):
        SP.setze_sprache(self._sprache)
        SP.setze_format("")
        SP.setze_waehrung("EUR")


class TestFindDateEnglisch(_Basis):
    def fd(self, text, fmt=None):
        return K.find_date(text, today=SPAET, fmt=fmt)

    def test_tag_monat_jahr_ausgeschrieben(self):
        for t in ("Invoice date: 1 December 2026", "1st December 2026", "1 Dec 2026", "1 Dec. 2026", "1 December, 2026",
                  "the 1st of December 2026", "01 December 2026"):
            self.assertEqual(self.fd(t), "2026-12-01", t)

    def test_monat_tag_jahr_amerikanisch(self):
        for t in ("December 1, 2026", "Dec 1, 2026", "Dec. 1st, 2026", "Dec 1 2026", "DECEMBER 01, 2026"):
            self.assertEqual(self.fd(t), "2026-12-01", t)

    def test_monatsnamen_mit_deutscher_doppelbelegung(self):
        self.assertEqual(self.fd("Mar 3, 2026"), "2026-03-03")
        self.assertEqual(self.fd("3 Mär 2026"), "2026-03-03")
        self.assertEqual(self.fd("3 March 2026"), "2026-03-03")
        self.assertEqual(self.fd("May 5, 2026"), "2026-05-05")
        self.assertEqual(self.fd("5 Mai 2026"), "2026-05-05")
        self.assertEqual(self.fd("Sept 9, 2026"), "2026-09-09")
        self.assertEqual(self.fd("9 Sep 2026"), "2026-09-09")
        self.assertEqual(self.fd("Oct 10, 2026"), "2026-10-10")
        self.assertEqual(self.fd("10 Okt 2026"), "2026-10-10")

    def test_schraegstrich_nach_formatwahl(self):
        self.assertEqual(self.fd("03/04/2026", "en-US"), "2026-03-04")
        self.assertEqual(self.fd("03/04/2026", "en-GB"), "2026-04-03")
        self.assertEqual(self.fd("03/04/2026", "de"), "2026-04-03")
        self.assertEqual(self.fd("03/04/2026"), "2026-04-03")                  # ohne Wahl: Programmformat (de)

    def test_schraegstrich_folgt_dem_programmformat(self):
        SP.setze_format("en-US")
        self.assertEqual(K.find_date("03/04/2026", today=SPAET), "2026-03-04")

    def test_eindeutige_formen_gelten_immer(self):
        for fmt in ("de", "en-GB", "en-US"):
            self.assertEqual(self.fd("12/31/2026", fmt), "2026-12-31", fmt)
            self.assertEqual(self.fd("31/12/2026", fmt), "2026-12-31", fmt)
            self.assertEqual(self.fd("2026-12-31", fmt), "2026-12-31", fmt)
            self.assertEqual(self.fd("31.12.2026", fmt), "2026-12-31", fmt)

    def test_zweistelliges_jahr_mit_schraegstrich(self):
        self.assertEqual(self.fd("12/31/26", "en-US"), "2026-12-31")

    def test_gegenbeispiele(self):
        self.assertEqual(self.fd("March 2026"), "")
        self.assertEqual(self.fd("Version 1/2/3 of the plan"), "")
        self.assertEqual(self.fd("Order 13/13/2026"), "")                        # kein gültiges Datum
        self.assertEqual(self.fd("it may 5 times"), "")

    def test_deutsche_formen_unveraendert(self):
        self.assertEqual(self.fd("Rechnung vom 15. Oktober 2026"), "2026-10-15")
        self.assertEqual(self.fd("am 15.10.2026"), "2026-10-15")
        self.assertEqual(self.fd("3. März 2026"), "2026-03-03")

    def test_beispiele_der_testmenge(self):
        self.assertEqual(self.fd("Due date: 15 January 2027"), "2027-01-15")
        self.assertEqual(self.fd("Date 29 Dec 2026"), "2026-12-29")

    def test_zukunft_wird_weiter_verworfen(self):
        self.assertEqual(K.find_date("Due 15 January 2027", today=D(2026, 12, 12)), "")


class TestFaelligkeitEnglisch(_Basis):
    BASIS = "2026-12-01"

    def f(self, text, basis=BASIS):
        return K.faelligkeit_vorschlaege(text, basis, D(2026, 12, 12))

    def test_due_date(self):
        r = self.f("Invoice date: 1 December 2026\nDue date: 15 January 2027")
        self.assertEqual(r[0]["wert"], "2027-01-15")
        self.assertIn("due date", r[0]["grund"].lower())

    def test_weitere_stichwoerter(self):
        for t, soll in (("Payment due by December 29, 2026", "2026-12-29"),
                        ("Payable by 29 Dec 2026", "2026-12-29"),
                        ("Please pay by 29 December 2026.", "2026-12-29"),
                        ("Payment due: 29/12/2026", "2026-12-29"),
                        ("Balance due on 29 Dec 2026", "2026-12-29"),
                        ("Pay no later than 29 Dec 2026", "2026-12-29")):
            r = self.f(t)
            self.assertTrue(r and r[0]["wert"] == soll, (t, r))

    def test_rechnungsdatum_ist_keine_faelligkeit(self):
        for t in ("Invoice date: 1 December 2026", "Date of issue: 1 Dec 2026", "Order date: Dec 1, 2026",
                  "Delivery date: 5 December 2026", "Billing period: 1 Nov 2026 - 30 Nov 2026",
                  "Date of birth: 1 Dec 2000", "Statement date 1 Dec 2026"):
            self.assertEqual(self.f(t), [], t)

    def test_war_faellig_wird_verworfen(self):
        self.assertEqual(self.f("The invoice was due on 29 Dec 2026."), [])

    def test_relative_tage(self):
        for t, tage in (("Payable within 14 days", 14), ("Payment due within 30 days of invoice date", 30),
                        ("Payment terms: net 30", 30), ("Terms: Net 30 days", 30), ("30 days net", 30),
                        ("Payment due in 10 days", 10)):
            r = self.f(t)
            soll = (D(2026, 12, 1) + datetime.timedelta(days=tage)).isoformat()
            self.assertTrue(r and r[0]["wert"] == soll and r[0]["hergeleitet"], (t, r))

    def test_relative_tage_gegenbeispiele(self):
        for t in ("Net 142.80 EUR", "Net 19% VAT", "Net 100 EUR", "within 14 business days", "within 10 working days"):
            self.assertEqual(self.f(t), [], t)

    def test_skontofrist_englisch(self):
        r = self.f("2% early payment discount if paid by 8 December 2026\nPayment due by 29 December 2026")
        self.assertEqual(r[0]["wert"], "2026-12-29")
        self.assertTrue(any(x["grund"] == "Skontofrist" for x in r))

    def test_datei_6_der_testmenge(self):
        r = self.f("Invoice date: 15 December 2026\nDue date: 15 January 2027", basis="2026-12-15")
        self.assertEqual(r[0]["wert"], "2027-01-15")

    def test_deutsche_beispiele_unveraendert(self):
        r = self.f("zahlbar bis 15.01.2027")
        self.assertEqual(r[0]["wert"], "2027-01-15")
        r = self.f("Zahlbar innerhalb von 14 Tagen")
        self.assertEqual(r[0]["wert"], "2026-12-15")

    def test_us_format_im_text(self):
        SP.setze_format("en-US")
        r = self.f("Due date: 01/15/2027")
        self.assertEqual(r[0]["wert"], "2027-01-15")
        r = K.faelligkeit_vorschlaege("Due date: 03/04/2027", "2027-02-01", D(2027, 2, 2), fmt="en-US")
        self.assertEqual(r[0]["wert"], "2027-03-04")
        r = K.faelligkeit_vorschlaege("Due date: 03/04/2027", "2027-02-01", D(2027, 2, 2), fmt="en-GB")
        self.assertEqual(r[0]["wert"], "2027-04-03")


class TestBetragEnglisch(_Basis):
    def b(self, text):
        return K.betrag_vorschlaege(text)

    def beste(self, text):
        r = self.b(text)
        return (r[0]["wert"], r[0]["grund"]) if r else (None, "")

    def test_amount_due_der_testmenge(self):
        w, g = self.beste("Invoice INV-2026-0042\nAmount due: 312.40 EUR")
        self.assertEqual(w, 312.40)
        self.assertIn("amount due", g.lower())

    def test_stichwoerter(self):
        for t, soll in (("Balance due: €1,234.56", 1234.56), ("Grand total 99.00 EUR", 99.0), ("Total due 1,500.00 EUR", 1500.0),
                        ("Invoice total: EUR 2,000.10", 2000.10), ("Amount payable 45.50 EUR", 45.5),
                        ("Total amount due: 1,234,567.89 EUR", 1234567.89), ("Please pay 214.20 EUR by 29 Dec", 214.20)):
            r = self.b(t)
            self.assertTrue(r and r[0]["wert"] == soll, (t, r))

    def test_summe_aus_positionen_und_steuer(self):
        t = ("Item A 10.00 EUR\nItem B 20.00 EUR\nSubtotal 1,037.45 EUR\nVAT 19% 197.11 EUR\nTotal (incl. VAT) 1,234.56 EUR")
        self.assertEqual(self.b(t)[0]["wert"], 1234.56)

    def test_einzelpreis_und_rabatt_gewinnen_nicht(self):
        t = "Unit price 5.00 EUR\nDiscount 2.00 EUR\nTotal 20.00 EUR"
        self.assertEqual(self.b(t)[0]["wert"], 20.0)

    def test_netto_brutto_hinweise_englisch(self):
        t = "Total excluding VAT 100.00 EUR\nTotal including VAT 119.00 EUR"
        self.assertEqual(self.b(t)[0]["wert"], 119.0)

    def test_fremde_waehrung_wird_nicht_vorgeschlagen(self):
        self.assertEqual(self.b("Total: $312.40"), [])
        self.assertEqual(self.b("Total due: 1,234.56 USD"), [])
        self.assertEqual(self.b("Total due: £99.00"), [])

    def test_standardwaehrung_usd(self):
        SP.setze_waehrung("USD")
        self.assertEqual(self.beste("Total: $312.40")[0], 312.40)
        self.assertEqual(self.beste("Total due: 1,234.56 USD")[0], 1234.56)
        self.assertEqual(self.b("Total due: 312.40 EUR"), [])
        self.assertEqual(self.b("Gesamtbetrag 312,40 €"), [])
        self.assertEqual(self.b("Total due: £99.00"), [])

    def test_standardwaehrung_gbp_und_chf(self):
        SP.setze_waehrung("GBP")
        self.assertEqual(self.beste("Total due: £1,234.56")[0], 1234.56)
        SP.setze_waehrung("CHF")
        self.assertEqual(self.beste("Total due: CHF 1,234.56")[0], 1234.56)
        self.assertEqual(self.beste("Gesamtbetrag 1'234.56 CHF")[0], 1234.56)

    def test_ohne_waehrungszeichen_mit_starkem_stichwort(self):
        self.assertEqual(self.beste("Amount due: 312.40")[0], 312.40)

    def test_deutsche_beispiele_unveraendert(self):
        self.assertEqual(self.beste("Gesamtbetrag 1.234,56 €")[0], 1234.56)
        self.assertEqual(self.beste("Rechnungsbetrag: 99,00 EUR")[0], 99.0)
        self.assertEqual(self.beste("Netto 100,00 €\nMwSt 19% 19,00 €\nGesamtbetrag 119,00 €")[0], 119.0)

    def test_anzeige_folgt_standardwaehrung(self):
        SP.setze_waehrung("USD")
        r = self.b("Total: $1,234.56")
        self.assertEqual(r[0]["anzeige"], "1.234,56 $")                         # Oberfläche de, Währung USD
        SP.setze_sprache("en")
        self.assertEqual(self.b("Total: $1,234.56")[0]["anzeige"], "$1,234.56")


class TestParseZahlFormat(_Basis):
    def test_deutsch(self):
        for t, w in (("1.234,56", 1234.56), ("1.234", 1234.0), ("12,5", 12.5), ("1,234.56", 1234.56), ("-7,00", -7.0),
                     ("EUR 3,20", 3.2), ("1234.56", 1234.56), ("5 €", 5.0)):
            self.assertEqual(K.parse_zahl(t, "de"), w, t)

    def test_englisch(self):
        for fmt in ("en-GB", "en-US"):
            for t, w in (("1,234.56", 1234.56), ("1,234", 1234.0), ("1.234", 1.234), ("12.5", 12.5), ("12,5", 12.5),
                         ("1,234,567", 1234567.0), ("-7.00", -7.0), ("$5.00", 5.0), ("£1,000.50", 1000.5), ("EUR 3.20", 3.2),
                         ("CHF 1'234.50", 1234.5), ("1.234,56", 1234.56)):
                self.assertEqual(K.parse_zahl(t, fmt), w, (fmt, t))

    def test_unlesbares(self):
        for t in ("abc", "1.2.3", "", "1,2,3"):
            with self.assertRaises(ValueError):
                K.parse_zahl(t, "en-GB")

    def test_ohne_angabe_gilt_das_programmformat(self):
        self.assertEqual(K.parse_zahl("1.234"), 1234.0)
        SP.setze_format("en-US")
        self.assertEqual(K.parse_zahl("1.234"), 1.234)
        SP.setze_format("")
        SP.setze_sprache("en")                                   # folgt der Oberfläche: en-GB
        self.assertEqual(K.parse_zahl("1.234"), 1.234)


class TestParseDatumFormat(_Basis):
    def test_immer_lesbar(self):
        for fmt in ("de", "en-GB", "en-US"):
            self.assertEqual(K.parse_datum("2026-10-15", fmt), "2026-10-15")
            self.assertEqual(K.parse_datum("15.10.2026", fmt), "2026-10-15")
            self.assertEqual(K.parse_datum("15/10/2026", fmt), "2026-10-15")
            self.assertEqual(K.parse_datum("10/15/2026", fmt), "2026-10-15")

    def test_mehrdeutig_nach_formatwahl(self):
        self.assertEqual(K.parse_datum("03/04/2026", "de"), "2026-04-03")
        self.assertEqual(K.parse_datum("03/04/2026", "en-GB"), "2026-04-03")
        self.assertEqual(K.parse_datum("03/04/2026", "en-US"), "2026-03-04")
        self.assertEqual(K.parse_datum("3/4/2026", "en-US"), "2026-03-04")

    def test_punkt_ist_immer_tag_monat(self):
        self.assertEqual(K.parse_datum("03.04.2026", "en-US"), "2026-04-03")

    def test_ungueltig(self):
        for t in ("31/31/2026", "2026/10/15", "32.01.2026", "abc", "1/2/26x"):
            with self.assertRaises(ValueError):
                K.parse_datum(t, "en-US")

    def test_ohne_angabe_gilt_das_programmformat(self):
        self.assertEqual(K.parse_datum("03/04/2026"), "2026-04-03")
        SP.setze_format("en-US")
        self.assertEqual(K.parse_datum("03/04/2026"), "2026-03-04")


class TestAnzeigeFormat(_Basis):
    D1 = datetime.date(2026, 12, 5)

    def test_datum(self):
        self.assertEqual(SP.datum_anzeige(self.D1), "05.12.2026")
        SP.setze_format("en-GB")
        self.assertEqual(SP.datum_anzeige(self.D1), "05 Dec 2026")
        SP.setze_format("en-US")
        self.assertEqual(SP.datum_anzeige(self.D1), "Dec 5, 2026")
        self.assertEqual(SP.datum_anzeige(self.D1, "de"), "05.12.2026")          # Ordnerdateien: ausdrücklicher Code gilt weiter
        self.assertEqual(SP.datum_anzeige(self.D1, "en"), "05 Dec 2026")

    def test_datum_eingabe(self):
        self.assertEqual(SP.datum_eingabe_anzeige(self.D1, "de"), "05.12.2026")
        self.assertEqual(SP.datum_eingabe_anzeige(self.D1, "en-GB"), "05/12/2026")
        self.assertEqual(SP.datum_eingabe_anzeige(self.D1, "en-US"), "12/05/2026")

    def test_betrag(self):
        self.assertEqual(SP.betrag_anzeige(1234.5), "1.234,50 €")
        SP.setze_format("en-US")
        self.assertEqual(SP.betrag_anzeige(1234.5), "€1,234.50")
        SP.setze_waehrung("USD")
        self.assertEqual(SP.betrag_anzeige(-5), "-$5.00")
        SP.setze_format("de")
        self.assertEqual(SP.betrag_anzeige(1234.5), "1.234,50 $")
        SP.setze_waehrung("CHF")
        self.assertEqual(SP.betrag_anzeige(1234.5), "1.234,50 CHF")
        SP.setze_format("en-GB")
        self.assertEqual(SP.betrag_anzeige(1234.5), "CHF 1,234.50")
        self.assertEqual(SP.betrag_anzeige(7, "de"), "7,00 €")                    # ausdrücklicher Code: wie bisher Euro

    def test_format_folgt_oberflaeche_ohne_wahl(self):
        self.assertEqual(SP.aktives_format(), "de")
        SP.setze_sprache("en")
        self.assertEqual(SP.aktives_format(), "en-GB")
        SP.setze_format("en-US")
        self.assertEqual(SP.aktives_format(), "en-US")
        SP.setze_sprache("de")
        self.assertEqual(SP.aktives_format(), "en-US")                            # die Wahl gilt unabhängig von der Oberfläche

    def test_ungueltige_werte(self):
        with self.assertRaises(ValueError):
            SP.setze_format("fr")
        with self.assertRaises(ValueError):
            SP.setze_waehrung("XXX")


class TestEinstellungenFormat(_Basis):
    def setUp(self):
        super().setUp()
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_vorgaben_und_pruefung(self):
        st = K.Settings(self.tmp / "e.json")
        self.assertEqual((st["zahlformat"], st["waehrung"]), ("system", "EUR"))
        st.update({"zahlformat": "en-US", "waehrung": "USD"})
        self.assertEqual((st["zahlformat"], st["waehrung"]), ("en-US", "USD"))
        for k, v in (("zahlformat", "fr"), ("waehrung", "XXX"), ("waehrung", "")):
            with self.assertRaises(ValueError):
                st.update({k: v})
        self.assertEqual((st["zahlformat"], st["waehrung"]), ("en-US", "USD"))

    def test_programm_uebernimmt_beim_start_und_nach_aenderung(self):
        st = K.Settings(self.tmp / "e.json")
        st.update({"zahlformat": "en-US", "waehrung": "GBP", "sprache": "de"})
        a = B.App(st)
        self.assertEqual((SP.aktives_format(), SP.aktive_waehrung()), ("en-US", "GBP"))
        a.update_settings({"zahlformat": "de", "waehrung": "CHF"})
        self.assertEqual((SP.aktives_format(), SP.aktive_waehrung()), ("de", "CHF"))
        a.update_settings({"zahlformat": "system"})
        self.assertEqual(SP.aktives_format(), "de")                               # Oberfläche de
        z = a.state()
        self.assertEqual((z["format"], z["waehrung"]), ("de", "CHF"))

    def test_einstellungen_export_kennt_die_neuen_schluessel(self):
        for k in ("zahlformat", "waehrung"):
            self.assertIn(k, K.EINST_NAMEN)
        self.assertIn("zahlformat", K.EINST_ANSICHT)
        self.assertNotIn("waehrung", K.EINST_ANSICHT)

    def test_klartextnamen_in_beiden_sprachen(self):
        for code in ("de", "en"):
            for k in ("zahlformat", "waehrung"):
                self.assertTrue(SP.t_in(code, "kn.einst." + k))


if __name__ == "__main__":
    unittest.main()
