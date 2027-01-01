# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""
babierlos_erechnung – liest elektronische Rechnungen (neu in Version 0.8.0)

Eine E-Rechnung im PDF-Format (ZUGFeRD, Factur-X, XRechnung als Hybrid) trägt die Rechnungsdaten als XML-Anhang in
der PDF-Datei. Daraus liest dieses Modul Betrag, Fälligkeit, Rechnungsnummer, Aussteller und Rechnungsdatum exakt aus, statt sie im
Text zu erraten (Aussteller, Nummer und Datum ab 0.9.10).

Unterstützt (an Anhängen mit der Endung .xml, unabhängig vom Dateinamen):
* UN/CEFACT Cross Industry Invoice (CII): ZUGFeRD 2.x, Factur-X, XRechnung im CII-Format
* ZUGFeRD 1.x (Cross Industry Document, 2014–2019; Dateiname im Anhang meist ZUGFeRD-invoice.xml)
* UBL-Rechnung (Invoice), z. B. XRechnung im UBL-Format

Ab 0.13.0 auch eigenständige XML-Dateien (reine XRechnung/E-Rechnung ohne PDF): details_lesen() liest zusätzlich
Positionen, Steuern, Zu-/Abschläge, Zahlungsangaben und Anschriften, darstellung() macht daraus die Zeilen der lesbaren PDF.
Die XML-Datei selbst bleibt als Original (Beleg) unverändert.

Nicht unterstützt: Gutschriften im UBL-Format (Wurzel „CreditNote“), Vorbelegung bei Gutschriften (Vorzeichen) und
anderen Währungen als EUR, eingebettete Anlagen (sie werden in der Darstellung nur genannt).

Sicherheit: Der Anhang stammt aus einer fremden Datei und wird als nicht vertrauenswürdig behandelt.
* Größenbegrenzung für den Anhang und für die Zahl der geprüften Anhänge.
* XML mit Dokumenttyp-Deklaration oder Entitäten (<!DOCTYPE, <!ENTITY) wird nie geparst (Schutz vor Entitätsbomben
  und externen Entitäten). Eine E-Rechnung braucht beides nicht.
* Es wird nichts ausgeführt, nichts nachgeladen und nichts ins Netz gesendet.

Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
Copyright 2026 – Nutzung auf eigene Gefahr, keine Haftung
"""

import datetime
import re
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation

import babierlos_sprache as SP

XML_MAX_BYTES = 5 * 1024 * 1024        # größere Anhänge werden nicht gelesen (echte Rechnungen: wenige KB bis ~1 MB)
AUSSTELLER_MAX = 80                    # längere Namen werden gekürzt (Grenze wie beim Korrespondenten)
NUMMER_MAX = 60                        # Rechnungsnummern sind kurz; längere Angaben werden gekürzt
ANHANG_MAX = 20                        # höchstens so viele Anhänge einer PDF werden angesehen
XML_DATEI_MAX_BYTES = 30 * 1024 * 1024  # 0.13.0: eigenständige XML-Datei (Anlagen stecken base64-kodiert darin)
POSITIONEN_MAX = 2000                  # 0.13.0: mehr Positionen erscheinen nicht in der lesbaren PDF (Hinweis statt Abbruch)
TEXT_MAX = 300                         # 0.13.0: Länge von Bezeichnungen und Kurzangaben in der Darstellung
HINWEIS_MAX = 2000                     # 0.13.0: Länge von Hinweisen und Zahlungsbedingungen (Freitext des Ausstellers)
KOPF_PRUEF_BYTES = 64 * 1024           # 0.13.0: so viel liest sieht_nach_erechnung_aus() vom Dateianfang
# Rechnungsarten, die eine Gutschrift/Gutschriftsanzeige o. Ä. bedeuten (UNTDID 1001): Betrag wird nicht vorbelegt
GUTSCHRIFT_CODES = {"81", "83", "261", "262", "296", "308", "381", "396", "420", "458", "532"}

_VERBOTEN = re.compile(r"<!\s*(DOCTYPE|ENTITY)", re.I)


def _lokal(tag):
    """Elementname ohne Namensraum: „{urn:…}Invoice“ → „Invoice“."""
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _kinder(el, name):
    return [c for c in el if _lokal(c.tag) == name]


def _pfad(el, *namen):
    """Alle Elemente, die man über die Kette von Namen (ohne Namensraum) unter el erreicht."""
    aktuell = [el]
    for n in namen:
        aktuell = [c for e in aktuell for c in _kinder(e, n)]
    return aktuell


def _text(el, *namen):
    """Erster nichtleerer Text am Ende der Namenskette, sonst ''."""
    for e in _pfad(el, *namen):
        t = (e.text or "").strip()
        if t:
            return t
    return ""


def _betrag(s):
    """„119.00“ (XML-Schreibweise mit Punkt) → 119.0; None bei Unlesbarem, Negativem oder Unendlichem."""
    try:
        d = Decimal(str(s).strip())
    except (InvalidOperation, ValueError):
        return None
    if not d.is_finite() or d < 0 or d >= Decimal("1e12"):
        return None
    return float(d.quantize(Decimal("0.01")))


def _datum(s, format_code=""):
    """CII-Datum (Format 102 = JJJJMMTT) oder ISO-Datum (UBL) → „JJJJ-MM-TT“; '' bei Unlesbarem."""
    s = (s or "").strip()
    try:
        if re.fullmatch(r"\d{8}", s) and format_code in ("", "102"):
            d = datetime.date(int(s[:4]), int(s[4:6]), int(s[6:]))
        elif re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:[+-]\d{2}:\d{2}|Z)?", s):
            d = datetime.date.fromisoformat(s[:10])
        else:
            return ""
    except ValueError:
        return ""
    return d.isoformat() if 1900 <= d.year <= 2200 else ""


def _sauber(s, maxlen):
    """Fremder Text aus der Rechnung: Steuerzeichen und Mehrfach-Leerraum weg, Länge begrenzt."""
    s = re.sub(r"[\x00-\x1f\x7f]", " ", str(s or ""))
    return re.sub(r"\s+", " ", s).strip()[:maxlen]


def _wurzel(daten, max_bytes):
    """Gemeinsame Sicherheitsprüfung und Parsen (0.13.0 aus xml_lesen herausgezogen). Rückgabe: Wurzelelement oder None."""
    if not isinstance(daten, (bytes, bytearray)) or not daten or len(daten) > max_bytes:
        return None
    daten = bytes(daten)
    if daten.startswith(b"\xef\xbb\xbf"):
        daten = daten[3:]
    try:
        text = daten.decode("utf-8")
    except UnicodeDecodeError:
        return None                       # E-Rechnungen sind UTF-8; andere Kodierungen könnten die Prüfung unten umgehen
    if "\x00" in text or _VERBOTEN.search(text):
        return None
    try:
        return ET.fromstring(daten)
    except ET.ParseError:
        return None


def xml_lesen(daten, max_bytes=XML_MAX_BYTES):
    """Liest Rechnungsdaten aus XML-Bytes. Rückgabe: Dict oder None, wenn es keine lesbare Rechnung ist.
    {"format": "cii"|"zugferd1"|"ubl", "nummer": str, "typ_code": str, "waehrung": str, "betrag": float|None,
     "betrag_art": "zahlbetrag"|"gesamtbetrag", "faellig": "JJJJ-MM-TT"|"",
     "aussteller": str (Verkäufer, '' wenn nicht angegeben), "datum": "JJJJ-MM-TT"|"" (Rechnungsdatum)}
    max_bytes (0.13.0): eigenständige XML-Dateien dürfen größer sein (XML_DATEI_MAX_BYTES), weil Anlagen eingebettet sind."""
    wurzel = _wurzel(daten, max_bytes)
    if wurzel is None:
        return None
    name = _lokal(wurzel.tag)
    try:
        if name == "CrossIndustryInvoice":
            return _cii(wurzel)
        if name == "CrossIndustryDocument":
            return _cii(wurzel, v1=True)
        if name == "Invoice":
            return _ubl(wurzel)
    except Exception:                      # unerwartete Struktur – dann keine Vorbelegung statt falscher Werte
        return None
    return None


def _cii(w, v1=False):
    """CII-Rechnung. v1=True: ZUGFeRD 1.x (andere Elementnamen, gleiche Bedeutung)."""
    kopf_name = "HeaderExchangedDocument" if v1 else "ExchangedDocument"
    ablauf = "SpecifiedSupplyChainTradeTransaction" if v1 else "SupplyChainTradeTransaction"
    abr_name = "ApplicableSupplyChainTradeSettlement" if v1 else "ApplicableHeaderTradeSettlement"
    summen_name = ("SpecifiedTradeSettlementMonetarySummation" if v1
                   else "SpecifiedTradeSettlementHeaderMonetarySummation")
    dok = _pfad(w, kopf_name)
    kopf = dok[0] if dok else w
    abr = _pfad(w, ablauf, abr_name)
    if not abr:
        return None
    a = abr[0]
    summen = _pfad(a, summen_name)
    zahl = gesamt = None
    if summen:
        zahl = _betrag(_text(summen[0], "DuePayableAmount")) if _text(summen[0], "DuePayableAmount") else None
        gesamt = _betrag(_text(summen[0], "GrandTotalAmount")) if _text(summen[0], "GrandTotalAmount") else None
    betrag, art = (zahl, "zahlbetrag") if zahl is not None else (gesamt, "gesamtbetrag")
    daten_faellig = set()
    for z in _pfad(a, "SpecifiedTradePaymentTerms", "DueDateDateTime", "DateTimeString"):
        d = _datum(z.text, z.get("format", ""))
        if d:
            daten_faellig.add(d)
    vertrag = "ApplicableSupplyChainTradeAgreement" if v1 else "ApplicableHeaderTradeAgreement"
    aussteller = _sauber(_text(w, ablauf, vertrag, "SellerTradeParty", "Name"), AUSSTELLER_MAX)
    datum = ""
    for z in _pfad(kopf, "IssueDateTime", "DateTimeString"):
        datum = _datum(z.text, z.get("format", ""))
        if datum:
            break
    return {"format": "zugferd1" if v1 else "cii", "nummer": _sauber(_text(kopf, "ID"), NUMMER_MAX),
            "aussteller": aussteller, "datum": datum, "typ_code": _text(kopf, "TypeCode"),
            "waehrung": _text(a, "InvoiceCurrencyCode").upper(), "betrag": betrag, "betrag_art": art,
            # mehrere verschiedene Termine (Raten): keiner ist „die“ Fälligkeit
            "faellig": next(iter(daten_faellig)) if len(daten_faellig) == 1 else ""}


def _ubl(w):
    summe = _pfad(w, "LegalMonetaryTotal")
    zahl = gesamt = None
    waehrung = _text(w, "DocumentCurrencyCode").upper()
    if summe:
        zahl = _betrag(_text(summe[0], "PayableAmount")) if _text(summe[0], "PayableAmount") else None
        gesamt = _betrag(_text(summe[0], "TaxInclusiveAmount")) if _text(summe[0], "TaxInclusiveAmount") else None
    betrag, art = (zahl, "zahlbetrag") if zahl is not None else (gesamt, "gesamtbetrag")
    daten_faellig = set()
    d = _datum(_text(w, "DueDate"))
    if d:
        daten_faellig.add(d)
    for pm in _pfad(w, "PaymentMeans", "PaymentDueDate"):
        d = _datum(pm.text)
        if d:
            daten_faellig.add(d)
    partei = ("AccountingSupplierParty", "Party")
    aussteller = _sauber(_text(w, *partei, "PartyLegalEntity", "RegistrationName")      # Rechtsname vor Handelsname
                         or _text(w, *partei, "PartyName", "Name"), AUSSTELLER_MAX)
    return {"format": "ubl", "nummer": _sauber(_text(w, "ID"), NUMMER_MAX), "aussteller": aussteller,
            "datum": _datum(_text(w, "IssueDate")), "typ_code": _text(w, "InvoiceTypeCode"),
            "waehrung": waehrung, "betrag": betrag, "betrag_art": art,
            "faellig": next(iter(daten_faellig)) if len(daten_faellig) == 1 else ""}


def lies_erechnung(pdf_pfad):
    """Sucht in den Anhängen einer PDF eine lesbare E-Rechnung. Rückgabe wie xml_lesen (plus "datei": Anhangsname)
    oder None (keine E-Rechnung, beschädigte/verschlüsselte PDF, pypdf fehlt, …). Wirft keine Ausnahme."""
    try:
        from pypdf import PdfReader
        leser = PdfReader(str(pdf_pfad))
        if leser.is_encrypted:
            return None
        geprueft = 0
        for anh in leser.attachment_list:
            name = str(getattr(anh, "name", "") or "")
            if not name.lower().endswith(".xml"):
                continue
            geprueft += 1
            if geprueft > ANHANG_MAX:
                break
            inhalt = anh.content
            r = xml_lesen(inhalt)
            if r:
                r["datei"] = name
                return r
    except Exception:
        return None
    return None


def vorbelegung(erechnung):
    """Aus dem Ergebnis von lies_erechnung/xml_lesen die Werte für die Felder Betrag und Fälligkeit:
    {"betrag": float, "faellig": "JJJJ-MM-TT"|""} oder None, wenn nichts eingetragen werden soll
    (keine E-Rechnung, Gutschrift, andere Währung als die Standardwährung, Betrag fehlt oder ist 0)."""
    if not erechnung:
        return None
    if erechnung.get("typ_code") in GUTSCHRIFT_CODES:
        return None
    if erechnung.get("waehrung") != SP.aktive_waehrung():       # 1.6.0: Standardwährung des Programms (Vorgabe EUR)
        return None
    b = erechnung.get("betrag")
    if b is None or b <= 0:
        return None
    return {"betrag": b, "faellig": erechnung.get("faellig") or ""}


# ────────────────────────────────────────────────────────────────────────────
#  0.13.0: eigenständige XML-Rechnung – Einzelheiten und lesbare Darstellung
# ────────────────────────────────────────────────────────────────────────────
# Anlass: Abnahmeliste 1.0, Punkt A3 (Entscheidung des Nutzers 13.11.2026: reine XRechnung annehmen, XML als Original
# behalten, lesbare PDF mit Positionen). Grundlage der Elementnamen: KoSIT-Testsuite (business-cases/standard) in UBL und CII.

WURZELN_RECHNUNG = {"CrossIndustryInvoice", "CrossIndustryDocument", "Invoice"}
WURZELN_ERKANNT = WURZELN_RECHNUNG | {"CreditNote"}      # CreditNote: erkannt, aber (noch) nicht gelesen → klare Meldung

RECHNUNGSARTEN = {"380": "Rechnung", "381": "Gutschrift", "383": "Belastungsanzeige", "384": "Rechnungskorrektur",
                  "386": "Vorauszahlungsrechnung", "389": "Rechnung im Gutschriftsverfahren", "326": "Teilrechnung",
                  "875": "Teilrechnung (Bau)", "876": "Teilschlussrechnung", "877": "Schlussrechnung",
                  "261": "Gutschrift (Selbstfakturierung)",
                  "262": "Gutschrift (Sammelrechnung)", "751": "Rechnungsinformation"}
ZAHLUNGSARTEN = {"10": "Barzahlung", "30": "Überweisung", "31": "Überweisung", "42": "Zahlung auf Bankkonto", "48": "Kartenzahlung",
                 "49": "Lastschrift", "54": "Kreditkarte", "55": "Debitkarte", "57": "Dauerauftrag", "58": "SEPA-Überweisung",
                 "59": "SEPA-Lastschrift", "97": "Verrechnung", "ZZZ": "vereinbarte Zahlungsart"}
STEUERARTEN = {"S": "", "Z": "Nullsatz", "E": "steuerfrei", "AE": "Steuerschuldnerschaft des Leistungsempfängers",
               "K": "innergemeinschaftliche Lieferung", "G": "Ausfuhr (steuerfrei)", "O": "nicht steuerbar",
               "L": "IGIC (Kanaren)", "M": "IPSI (Ceuta/Melilla)"}
EINHEITEN = {"C62": "Stk", "H87": "Stk", "XPP": "Stk", "EA": "Stk", "HUR": "Std", "MIN": "Min", "DAY": "Tag", "WEE": "Woche",
             "MON": "Monat", "ANN": "Jahr", "KGM": "kg", "GRM": "g", "TNE": "t", "MTR": "m", "KMT": "km", "MTK": "m²",
             "MTQ": "m³", "LTR": "l", "KWH": "kWh", "LS": "pauschal", "SET": "Satz", "XPK": "Paket", "P1": "%", "E48": "Leistung"}


NICHT_GELESEN_ZF1 = "ZUGFeRD 1.x: Positionen werden nicht ausgelesen"      # deutscher Bezugswert; die Darstellung übersetzt ihn (er.zf1)


def _tabelle(prefix, code, deutsch, sprache):
    """Text zu einem Code in der Ordnersprache; unbekannte Codes: None. Deutsch bleibt die Tabelle oben."""
    if code in deutsch and deutsch[code]:
        return SP.t_in(sprache, f"er.{prefix}.{code.lower()}")
    return None


def wurzelname_kopf(kopf):
    """Name des Wurzelelements aus den ersten Bytes einer Datei, ohne zu parsen (für die schnelle Vorprüfung beim
    Ordnerimport). Nur die Namen aus WURZELN_ERKANNT, sonst ''. Dokumenttyp-Deklarationen ergeben ''."""
    if not isinstance(kopf, (bytes, bytearray)) or not kopf:
        return ""
    t = bytes(kopf[:KOPF_PRUEF_BYTES])
    if t.startswith(b"\xef\xbb\xbf"):
        t = t[3:]
    s = t.decode("utf-8", "ignore")
    s = re.sub(r"<\?.*?\?>", "", s, flags=re.DOTALL)           # XML-Deklaration, Verarbeitungsanweisungen
    s = re.sub(r"<!--.*?-->", "", s, flags=re.DOTALL)          # Kommentare
    m = re.match(r"\s*<(?:[A-Za-z_][\w.-]*:)?([A-Za-z_][\w.-]*)[\s>/]", s)
    return m.group(1) if m and m.group(1) in WURZELN_ERKANNT else ""


def sieht_nach_erechnung_aus(pfad):
    """True, wenn die Datei am Anfang wie eine E-Rechnung (CII/UBL, auch UBL-Gutschrift) aussieht. Liest nur den
    Dateianfang; die eigentliche Prüfung macht xml_lesen beim Import. Wirft keine Ausnahme."""
    try:
        with open(pfad, "rb") as f:
            return bool(wurzelname_kopf(f.read(KOPF_PRUEF_BYTES)))
    except OSError:
        return False


def _dez(s):
    """Zahl aus dem XML als Decimal (auch negativ, z. B. Gutschriftspositionen); None bei Unlesbarem oder Absurdem."""
    s = (s or "").strip()
    if not s:
        return None
    try:
        d = Decimal(s)
    except (InvalidOperation, ValueError):
        return None
    if not d.is_finite() or abs(d) >= Decimal("1e12"):
        return None
    return d


def _erst(el, *namen):
    """Erstes Element am Ende der Namenskette oder None."""
    p = _pfad(el, *namen)
    return p[0] if p else None


def _attr(el, namen, attr):
    e = _erst(el, *namen)
    return _sauber(e.get(attr, ""), 20) if e is not None else ""


def _t(el, *namen, maxlen=TEXT_MAX):
    return _sauber(_text(el, *namen), maxlen)


def _texte(el, *namen, maxlen=TEXT_MAX):
    """Alle nichtleeren Texte am Ende der Namenskette (z. B. mehrere Notizen)."""
    return [_sauber(e.text, maxlen) for e in _pfad(el, *namen) if (e.text or "").strip()]


def _waehrungsbetrag(el, namen, waehrung):
    """Betrag mit passender Währungsangabe (TaxTotalAmount/TaxAmount kommen bei abweichender Steuerwährung doppelt)."""
    kandidaten = _pfad(el, *namen)
    for e in kandidaten:
        if (e.get("currencyID") or "").upper() == waehrung:
            return _dez(e.text)
    return _dez(kandidaten[0].text) if kandidaten else None


def _cii_partei(p):
    if p is None:
        return {}
    adr = _erst(p, "PostalTradeAddress")
    zeilen = []
    if adr is not None:
        zeilen = [_t(adr, n) for n in ("LineOne", "LineTwo", "LineThree") if _t(adr, n)]
        ort = " ".join(x for x in (_t(adr, "PostcodeCode"), _t(adr, "CityName")) if x)
        land = _t(adr, "CountryID", maxlen=3)
        if ort or land:
            zeilen.append(ort + (f" ({land})" if land and land != "DE" else ""))
    ustid = steuernr = ""
    for reg in _pfad(p, "SpecifiedTaxRegistration", "ID"):
        if reg.get("schemeID") == "VA" and not ustid:
            ustid = _sauber(reg.text, 40)
        elif reg.get("schemeID") == "FC" and not steuernr:
            steuernr = _sauber(reg.text, 40)
    kontakt = [x for x in (_t(p, "DefinedTradeContact", "PersonName", maxlen=80),
                           _t(p, "DefinedTradeContact", "TelephoneUniversalCommunication", "CompleteNumber", maxlen=40),
                           _t(p, "DefinedTradeContact", "EmailURIUniversalCommunication", "URIID", maxlen=80)) if x]
    name = _t(p, "Name", maxlen=AUSSTELLER_MAX) or _t(p, "SpecifiedLegalOrganization", "TradingBusinessName", maxlen=AUSSTELLER_MAX)
    return {"name": name,
            "anschrift": zeilen, "ustid": ustid, "steuernr": steuernr, "kontakt": kontakt}


def _ubl_partei(p):
    if p is None:
        return {}
    adr = _erst(p, "PostalAddress")
    zeilen = []
    if adr is not None:
        zeilen = [_t(adr, n) for n in ("StreetName", "AdditionalStreetName") if _t(adr, n)]
        zeilen += _texte(adr, "AddressLine", "Line")
        ort = " ".join(x for x in (_t(adr, "PostalZone"), _t(adr, "CityName")) if x)
        land = _t(adr, "Country", "IdentificationCode", maxlen=3)
        if ort or land:
            zeilen.append(ort + (f" ({land})" if land and land != "DE" else ""))
    ustid = steuernr = ""
    for pts in _kinder(p, "PartyTaxScheme"):
        art = _text(pts, "TaxScheme", "ID").upper()
        if art == "VAT" and not ustid:
            ustid = _t(pts, "CompanyID", maxlen=40)
        elif art != "VAT" and not steuernr:
            steuernr = _t(pts, "CompanyID", maxlen=40)
    kontakt = [x for x in (_t(p, "Contact", "Name", maxlen=80), _t(p, "Contact", "Telephone", maxlen=40),
                           _t(p, "Contact", "ElectronicMail", maxlen=80)) if x]
    name = _t(p, "PartyLegalEntity", "RegistrationName", maxlen=AUSSTELLER_MAX) or _t(p, "PartyName", "Name", maxlen=AUSSTELLER_MAX)
    return {"name": name,
            "anschrift": zeilen, "ustid": ustid, "steuernr": steuernr, "kontakt": kontakt}


def _cii_details(w, waehrung):
    t = _erst(w, "SupplyChainTradeTransaction")
    if t is None:
        return None
    agr = _erst(t, "ApplicableHeaderTradeAgreement")
    dlv = _erst(t, "ApplicableHeaderTradeDelivery")
    st = _erst(t, "ApplicableHeaderTradeSettlement")
    alle = _kinder(t, "IncludedSupplyChainTradeLineItem")
    pos = []
    for li in alle[:POSITIONEN_MAX]:
        pos.append({"nr": _t(li, "AssociatedDocumentLineDocument", "LineID", maxlen=20),
                    "bezeichnung": _t(li, "SpecifiedTradeProduct", "Name"),
                    "beschreibung": _t(li, "SpecifiedTradeProduct", "Description"),
                    "artikelnr": _t(li, "SpecifiedTradeProduct", "SellerAssignedID", maxlen=40),
                    "notiz": _t(li, "AssociatedDocumentLineDocument", "IncludedNote", "Content", maxlen=HINWEIS_MAX),
                    "menge": _dez(_text(li, "SpecifiedLineTradeDelivery", "BilledQuantity")),
                    "einheit": _attr(li, ("SpecifiedLineTradeDelivery", "BilledQuantity"), "unitCode"),
                    "einzelpreis": _dez(_text(li, "SpecifiedLineTradeAgreement", "NetPriceProductTradePrice", "ChargeAmount")),
                    "preis_je": _dez(_text(li, "SpecifiedLineTradeAgreement", "NetPriceProductTradePrice", "BasisQuantity")),
                    "netto": _dez(_text(li, "SpecifiedLineTradeSettlement", "SpecifiedTradeSettlementLineMonetarySummation",
                                        "LineTotalAmount")),
                    "steuerart": _t(li, "SpecifiedLineTradeSettlement", "ApplicableTradeTax", "CategoryCode", maxlen=3),
                    "steuersatz": _dez(_text(li, "SpecifiedLineTradeSettlement", "ApplicableTradeTax", "RateApplicablePercent"))})
    d = {"verkaeufer": _cii_partei(_erst(agr, "SellerTradeParty") if agr is not None else None),
         "kaeufer": _cii_partei(_erst(agr, "BuyerTradeParty") if agr is not None else None),
         "positionen": pos, "positionen_gesamt": len(alle),
         "notizen": _texte(w, "ExchangedDocument", "IncludedNote", "Content", maxlen=HINWEIS_MAX),
         "kaeuferreferenz": _t(agr, "BuyerReference", maxlen=80) if agr is not None else "",
         "bestellnummer": _t(agr, "BuyerOrderReferencedDocument", "IssuerAssignedID", maxlen=80) if agr is not None else "",
         "lieferdatum": _datum(_text(dlv, "ActualDeliverySupplyChainEvent", "OccurrenceDateTime", "DateTimeString"))
                        if dlv is not None else "",
         "anlagen": [], "steuern": [], "zu_abschlaege": [], "summen": {}, "zahlung": {}, "zeitraum": ("", "")}
    if agr is not None:
        for ref in _kinder(agr, "AdditionalReferencedDocument"):
            obj = _erst(ref, "AttachmentBinaryObject")
            if obj is not None:
                d["anlagen"].append(_sauber(obj.get("filename") or _text(ref, "IssuerAssignedID"), 120)
                                    + (f" – {_t(ref, 'Name', maxlen=120)}" if _t(ref, "Name") else ""))
    if st is None:
        return d
    d["zeitraum"] = (_datum(_text(st, "BillingSpecifiedPeriod", "StartDateTime", "DateTimeString")),
                     _datum(_text(st, "BillingSpecifiedPeriod", "EndDateTime", "DateTimeString")))
    for tx in _kinder(st, "ApplicableTradeTax"):
        d["steuern"].append({"art": _t(tx, "CategoryCode", maxlen=3), "satz": _dez(_text(tx, "RateApplicablePercent")),
                             "basis": _dez(_text(tx, "BasisAmount")), "betrag": _dez(_text(tx, "CalculatedAmount")),
                             "grund": _t(tx, "ExemptionReason") or _t(tx, "ExemptionReasonCode", maxlen=40)})
    for ac in _kinder(st, "SpecifiedTradeAllowanceCharge"):
        d["zu_abschlaege"].append({"zuschlag": _text(ac, "ChargeIndicator", "Indicator").lower() == "true",
                                   "betrag": _dez(_text(ac, "ActualAmount")),
                                   "grund": _t(ac, "Reason") or _t(ac, "ReasonCode", maxlen=20)})
    s = _erst(st, "SpecifiedTradeSettlementHeaderMonetarySummation")
    if s is not None:
        d["summen"] = {"positionen": _dez(_text(s, "LineTotalAmount")), "zuschlaege": _dez(_text(s, "ChargeTotalAmount")),
                       "abschlaege": _dez(_text(s, "AllowanceTotalAmount")), "netto": _dez(_text(s, "TaxBasisTotalAmount")),
                       "steuer": _waehrungsbetrag(s, ("TaxTotalAmount",), waehrung),
                       "brutto": _dez(_text(s, "GrandTotalAmount")), "gezahlt": _dez(_text(s, "TotalPrepaidAmount")),
                       "zahlbetrag": _dez(_text(s, "DuePayableAmount"))}
    pm = _erst(st, "SpecifiedTradeSettlementPaymentMeans")
    d["zahlung"] = {"art": _t(pm, "TypeCode", maxlen=5) if pm is not None else "",
                    "iban": _t(pm, "PayeePartyCreditorFinancialAccount", "IBANID", maxlen=40) if pm is not None else "",
                    "kontoinhaber": _t(pm, "PayeePartyCreditorFinancialAccount", "AccountName", maxlen=80) if pm is not None else "",
                    "bic": _t(pm, "PayeeSpecifiedCreditorFinancialInstitution", "BICID", maxlen=20) if pm is not None else "",
                    "lastschrift_iban": _t(pm, "PayerPartyDebtorFinancialAccount", "IBANID", maxlen=40) if pm is not None else "",
                    "verwendungszweck": _t(st, "PaymentReference", maxlen=140),
                    "bedingungen": _texte(st, "SpecifiedTradePaymentTerms", "Description", maxlen=HINWEIS_MAX)}
    return d


def _ubl_details(w, waehrung):
    alle = _kinder(w, "InvoiceLine")
    pos = []
    for li in alle[:POSITIONEN_MAX]:
        pos.append({"nr": _t(li, "ID", maxlen=20), "bezeichnung": _t(li, "Item", "Name"),
                    "beschreibung": _t(li, "Item", "Description"),
                    "artikelnr": _t(li, "Item", "SellersItemIdentification", "ID", maxlen=40),
                    "notiz": _t(li, "Note", maxlen=HINWEIS_MAX),
                    "menge": _dez(_text(li, "InvoicedQuantity")), "einheit": _attr(li, ("InvoicedQuantity",), "unitCode"),
                    "einzelpreis": _dez(_text(li, "Price", "PriceAmount")), "preis_je": _dez(_text(li, "Price", "BaseQuantity")),
                    "netto": _dez(_text(li, "LineExtensionAmount")),
                    "steuerart": _t(li, "Item", "ClassifiedTaxCategory", "ID", maxlen=3),
                    "steuersatz": _dez(_text(li, "Item", "ClassifiedTaxCategory", "Percent"))})
    d = {"verkaeufer": _ubl_partei(_erst(w, "AccountingSupplierParty", "Party")),
         "kaeufer": _ubl_partei(_erst(w, "AccountingCustomerParty", "Party")),
         "positionen": pos, "positionen_gesamt": len(alle), "notizen": _texte(w, "Note", maxlen=HINWEIS_MAX),
         "kaeuferreferenz": _t(w, "BuyerReference", maxlen=80), "bestellnummer": _t(w, "OrderReference", "ID", maxlen=80),
         "lieferdatum": _datum(_text(w, "Delivery", "ActualDeliveryDate")),
         "zeitraum": (_datum(_text(w, "InvoicePeriod", "StartDate")), _datum(_text(w, "InvoicePeriod", "EndDate"))),
         "anlagen": [], "steuern": [], "zu_abschlaege": [], "summen": {}, "zahlung": {}}
    for ref in _kinder(w, "AdditionalDocumentReference"):
        obj = _erst(ref, "Attachment", "EmbeddedDocumentBinaryObject")
        if obj is not None:
            d["anlagen"].append(_sauber(obj.get("filename") or _text(ref, "ID"), 120)
                                + (f" – {_t(ref, 'DocumentDescription', maxlen=120)}" if _t(ref, "DocumentDescription") else ""))
    for tt in _kinder(w, "TaxTotal"):
        betrag = _erst(tt, "TaxAmount")
        if betrag is not None and (betrag.get("currencyID") or "").upper() not in ("", waehrung):
            continue                                        # zweite TaxTotal in Steuerwährung (z. B. GBP)
        for sub in _kinder(tt, "TaxSubtotal"):
            d["steuern"].append({"art": _t(sub, "TaxCategory", "ID", maxlen=3), "satz": _dez(_text(sub, "TaxCategory", "Percent")),
                                 "basis": _dez(_text(sub, "TaxableAmount")), "betrag": _dez(_text(sub, "TaxAmount")),
                                 "grund": _t(sub, "TaxCategory", "TaxExemptionReason")
                                          or _t(sub, "TaxCategory", "TaxExemptionReasonCode", maxlen=40)})
        break
    for ac in _kinder(w, "AllowanceCharge"):
        d["zu_abschlaege"].append({"zuschlag": _text(ac, "ChargeIndicator").lower() == "true", "betrag": _dez(_text(ac, "Amount")),
                                   "grund": _t(ac, "AllowanceChargeReason") or _t(ac, "AllowanceChargeReasonCode", maxlen=20)})
    s = _erst(w, "LegalMonetaryTotal")
    if s is not None:
        d["summen"] = {"positionen": _dez(_text(s, "LineExtensionAmount")), "zuschlaege": _dez(_text(s, "ChargeTotalAmount")),
                       "abschlaege": _dez(_text(s, "AllowanceTotalAmount")), "netto": _dez(_text(s, "TaxExclusiveAmount")),
                       "steuer": _waehrungsbetrag(w, ("TaxTotal", "TaxAmount"), waehrung),
                       "brutto": _dez(_text(s, "TaxInclusiveAmount")), "gezahlt": _dez(_text(s, "PrepaidAmount")),
                       "zahlbetrag": _dez(_text(s, "PayableAmount"))}
    pm = _erst(w, "PaymentMeans")
    d["zahlung"] = {"art": _t(pm, "PaymentMeansCode", maxlen=5) if pm is not None else "",
                    "iban": _t(pm, "PayeeFinancialAccount", "ID", maxlen=40) if pm is not None else "",
                    "kontoinhaber": _t(pm, "PayeeFinancialAccount", "Name", maxlen=80) if pm is not None else "",
                    "bic": _t(pm, "PayeeFinancialAccount", "FinancialInstitutionBranch", "ID", maxlen=20) if pm is not None else "",
                    "lastschrift_iban": _t(pm, "PaymentMandate", "PayerFinancialAccount", "ID", maxlen=40) if pm is not None else "",
                    "verwendungszweck": _t(pm, "PaymentID", maxlen=140) if pm is not None else "",
                    "bedingungen": _texte(w, "PaymentTerms", "Note", maxlen=HINWEIS_MAX)}
    return d


def details_lesen(daten, max_bytes=XML_DATEI_MAX_BYTES):
    """Einzelheiten einer E-Rechnung für die lesbare Darstellung (0.13.0). Rückgabe: Dict oder None.
    Gleiche Sicherheitsprüfung wie xml_lesen. ZUGFeRD 1.x: nur ein leeres Gerüst (Positionen werden nicht gelesen)."""
    wurzel = _wurzel(daten, max_bytes)
    if wurzel is None:
        return None
    name = _lokal(wurzel.tag)
    try:
        if name == "CrossIndustryInvoice":
            waehrung = _text(wurzel, "SupplyChainTradeTransaction", "ApplicableHeaderTradeSettlement", "InvoiceCurrencyCode").upper()
            return _cii_details(wurzel, waehrung)
        if name == "Invoice":
            return _ubl_details(wurzel, _text(wurzel, "DocumentCurrencyCode").upper())
        if name == "CrossIndustryDocument":
            return {"positionen": [], "positionen_gesamt": 0, "nicht_gelesen": NICHT_GELESEN_ZF1}
    except Exception:                      # unerwartete Struktur: lieber keine Einzelheiten als falsche
        return None
    return None


# ── Darstellung ──

def _zahl_de(d, stellen=2, sprache="de"):
    """Decimal → Schreibweise des Ordners: deutsch mit Tausenderpunkt 1234.5 → „1.234,50“, englisch „1,234.50“ (1.6.0). Mehr
    Nachkommastellen nur, wenn vorhanden (Einzelpreise wie 0,1234), höchstens 4."""
    if d is None:
        return ""
    exp = -d.normalize().as_tuple().exponent if d.normalize().as_tuple().exponent < 0 else 0
    n = min(max(stellen, exp), 4)
    s = f"{d:,.{n}f}"
    if sprache != "de":
        return s
    return s.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def _menge_de(d, sprache="de"):
    if d is None:
        return ""
    d = d.normalize()
    s = f"{d:f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s if sprache != "de" else s.replace(".", ",")


_MONATE_KURZ_EN = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _datum_de(iso, sprache="de"):
    """JJJJ-MM-TT → deutsch 05.12.2026, englisch 05 Dec 2026 (nie 05/12/2026: eindeutig für Leser beider Schreibweisen)."""
    if not (iso and len(iso) == 10):
        return ""
    if sprache != "de":
        try:
            return f"{iso[8:10]} {_MONATE_KURZ_EN[int(iso[5:7]) - 1]} {iso[:4]}"
        except (ValueError, IndexError):
            return iso
    return f"{iso[8:10]}.{iso[5:7]}.{iso[:4]}"


def _iban_de(iban):
    i = re.sub(r"\s+", "", iban or "")
    return " ".join(i[k:k + 4] for k in range(0, len(i), 4))


def _steuer_text(art, satz, sprache="de"):
    if art in STEUERARTEN:
        name = _tabelle("steuer", art, STEUERARTEN, sprache) or ""
    else:
        name = SP.t_in(sprache, "er.steuerart_unbekannt", art=art) if art else ""
    if art in ("", "S") or (satz and satz != 0):
        s = SP.t_in(sprache, "er.ust_satz", satz=_menge_de(satz, sprache)) if satz is not None else SP.t_in(sprache, "er.ust")
        return s + (f" ({name})" if name else "")
    return name or SP.t_in(sprache, "er.ust_null")


def darstellung(er, d, sprache="de"):
    """Zeilen der lesbaren PDF zu einer XML-Rechnung. er: Ergebnis von xml_lesen (Pflicht), d: von details_lesen (darf None
    sein – dann nur die Kopfdaten). Reiner Text; Zeilen dürfen länger sein, text_zu_pdf bricht um.
    sprache: Sprache des Dokumentenordners (1.5.0) – das PDF liegt dauerhaft im Ordner. Zahlen und Datum folgen ihr (1.6.0): deutsch 1.234,50 / 05.12.2026, englisch 1,234.50 / 05 Dec 2026."""
    d = d or {}
    def T(k, **a):
        return SP.t_in(sprache, k, **a)
    w = er.get("waehrung") or ""
    def geld(x):
        return f"{_zahl_de(x, 2, sprache)} {w}".strip() if x is not None else ""
    typ = er.get("typ_code") or ""
    art = _tabelle("art", typ, RECHNUNGSARTEN, sprache) or (T("er.art_unbekannt", typ=typ) if typ else T("er.rechnung"))
    fmt = {"cii": "UN/CEFACT CII", "zugferd1": "ZUGFeRD 1", "ubl": "UBL"}.get(er.get("format") or "", "")
    z = [art.upper(), "",
         T("er.kopf1", fmt=T("er.kopf_fmt", fmt=fmt) if fmt else ""),
         T("er.kopf2"), T("er.kopf3"), "=" * 72, ""]

    def feld(name, wert):
        if wert:
            z.append(f"{name + ':':<20}{wert}")
    feld(T("er.nummer"), er.get("nummer"))
    feld(T("er.datum"), _datum_de(er.get("datum") or "", sprache))
    feld(T("er.faellig"), _datum_de(er.get("faellig") or "", sprache))
    feld(T("er.liefer"), _datum_de(d.get("lieferdatum") or "", sprache))
    von, bis = d.get("zeitraum") or ("", "")
    if von or bis:
        feld(T("er.zeitraum"), f"{_datum_de(von, sprache)} – {_datum_de(bis, sprache)}".strip(" –"))
    feld(T("er.bestell"), d.get("bestellnummer"))
    feld(T("er.kaeufer_ref"), d.get("kaeuferreferenz"))
    if w and w != "EUR":
        feld(T("er.waehrung"), w)

    def partei(titel, p, ersatz=""):
        p = p or {}
        name = p.get("name") or ersatz
        if not (name or p.get("anschrift")):
            return
        z.extend(["", titel])
        z.extend("  " + x for x in [name, *p.get("anschrift", [])] if x)
        steuer = "   ".join(x for x in (T("er.ustid", x=p["ustid"]) if p.get("ustid") else "",
                                        T("er.steuernr", x=p["steuernr"]) if p.get("steuernr") else "") if x)
        if steuer:
            z.append("  " + steuer)
        if p.get("kontakt"):
            z.append("  " + T("er.kontakt", x=", ".join(p["kontakt"])))
    partei(T("er.verkaeufer"), d.get("verkaeufer"), er.get("aussteller") or "")
    partei(T("er.kaeufer"), d.get("kaeufer"))

    pos = d.get("positionen") or []
    if pos:
        z.extend(["", T("er.positionen"), "-" * 72])
        for p in pos:
            z.append(f"{T('er.pos', nr=p.get('nr') or '?')}  {p.get('bezeichnung') or T('er.ohne_bez')}"
                     + (f"  {T('er.artnr', x=p['artikelnr'])}" if p.get("artikelnr") else ""))
            for extra in (p.get("beschreibung"), p.get("notiz")):
                if extra and extra != p.get("bezeichnung"):
                    z.append("      " + extra)
            einheit = _tabelle("einheit", p.get("einheit") or "", EINHEITEN, sprache) or p.get("einheit") or ""
            teile = []
            if p.get("menge") is not None:
                teile.append(f"{_menge_de(p['menge'], sprache)} {einheit}".strip())
            if p.get("einzelpreis") is not None:
                je = p.get("preis_je")
                teile.append(f"× {_zahl_de(p['einzelpreis'], 2, sprache)} {w}".rstrip()
                             + (" " + T("er.je", menge=_menge_de(je, sprache), einheit=einheit).rstrip() if je not in (None, Decimal(1)) else ""))
            zeile = " ".join(teile)
            if p.get("netto") is not None:
                zeile = (zeile + " = " if zeile else "") + geld(p["netto"]) + " " + T("er.netto_zeile")
            st = _steuer_text(p.get("steuerart") or "", p.get("steuersatz"), sprache)
            z.append("      " + "   ".join(x for x in (zeile, st) if x))
        rest = (d.get("positionen_gesamt") or 0) - len(pos)
        if rest > 0:
            z.append(T("er.weitere", n=rest))
    elif d.get("nicht_gelesen"):
        z.extend(["", T("er.siehe_xml", text=T("er.zf1") if d["nicht_gelesen"] == NICHT_GELESEN_ZF1 else d["nicht_gelesen"])])

    za = [x for x in d.get("zu_abschlaege") or [] if x.get("betrag")]
    if za:
        z.extend(["", T("er.zuabschlaege")])
        for x in za:
            z.append(f"  {T('er.zuschlag') if x['zuschlag'] else T('er.abschlag')}: {geld(x['betrag'])}"
                     + (f" – {x['grund']}" if x.get("grund") else ""))

    s = d.get("summen") or {}
    zeilen_summen = [("s_positionen", s.get("positionen")), ("s_zuschlaege", s.get("zuschlaege")),
                     ("s_abschlaege", s.get("abschlaege")), ("s_netto", s.get("netto")), ("s_steuer", s.get("steuer")),
                     ("s_brutto", s.get("brutto")), ("s_gezahlt", s.get("gezahlt")), ("s_zahlbetrag", s.get("zahlbetrag"))]
    zeilen_summen = [(n, v) for n, v in zeilen_summen
                     if v is not None and (v != 0 or n in ("s_netto", "s_brutto", "s_zahlbetrag", "s_steuer"))]
    if not zeilen_summen and er.get("betrag") is not None:
        zeilen_summen = [("s_zahlbetrag" if er.get("betrag_art") == "zahlbetrag" else "s_brutto", Decimal(str(er["betrag"])))]
    zeilen_summen = [(T("er." + n), v) for n, v in zeilen_summen]
    if zeilen_summen:
        z.extend(["", T("er.summen")])
        for n, v in zeilen_summen:
            z.append(f"  {n + ':':<24}{geld(v):>20}")

    steuern = d.get("steuern") or []
    if steuern:
        z.extend(["", T("er.s_steuer")])
        for x in steuern:
            t = f"  {_steuer_text(x.get('art') or '', x.get('satz'), sprache)}"
            if x.get("basis") is not None:
                t += " " + T("er.auf", x=geld(x["basis"]))
            if x.get("betrag") is not None:
                t += f" = {geld(x['betrag'])}"
            z.append(t)
            if x.get("grund"):
                z.append("    " + T("er.grund", x=x["grund"]))

    zh = d.get("zahlung") or {}
    if any(zh.get(k) for k in ("art", "iban", "verwendungszweck", "bedingungen", "lastschrift_iban")):
        z.extend(["", T("er.zahlung")])
        if zh.get("art"):
            z.append("  " + T("er.zahlungsart", x=_tabelle("zahl", zh["art"], ZAHLUNGSARTEN, sprache) or T("er.code", code=zh["art"])))
        if zh.get("iban"):
            z.append("  " + T("er.iban", x=_iban_de(zh["iban"])) + ("   " + T("er.bic", x=zh["bic"]) if zh.get("bic") else ""))
        if zh.get("kontoinhaber"):
            z.append("  " + T("er.kontoinhaber", x=zh["kontoinhaber"]))
        if zh.get("lastschrift_iban"):
            z.append("  " + T("er.lastschrift", x=_iban_de(zh["lastschrift_iban"])))
        if zh.get("verwendungszweck"):
            z.append("  " + T("er.verwendung", x=zh["verwendungszweck"]))
        for b in zh.get("bedingungen") or []:
            z.append("  " + T("er.bedingungen", x=b))

    if d.get("notizen"):
        z.extend(["", T("er.hinweise")])
        z.extend("  " + re.sub(r"^#\w+#", "", n) for n in d["notizen"])
    if d.get("anlagen"):
        z.extend(["", T("er.anlagen")])
        z.extend("  - " + a for a in d["anlagen"])
    return z
