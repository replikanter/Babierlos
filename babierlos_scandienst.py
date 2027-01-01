# SPDX-License-Identifier: GPL-3.0-or-later
"""babierlos_scandienst.py - Scan-Dienst von Babierlos (0.10.0).

Verbindet die Oberfläche mit dem Scan-Modul (babierlos_scan.py):
  * Einrichten: Gerät prüfen, Zertifikat festhalten
  * Scan-Sitzungen: Scannen im Hintergrund, Vorschau der Seiten, Übernahme in den Import

Das Scan-Modul wird erst beim ersten Aufruf geladen. Bei ausgeschaltetem Scan-Modus
(Einstellung scan_aktiv) startet kein Scan und es entsteht kein Netzwerkverkehr.

Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
"""

from __future__ import annotations

import babierlos_sprache as SP
import datetime
import re
import secrets
import shutil
import threading
import time
from pathlib import Path

import babierlos_kern as K

SITZUNG_RE = re.compile(r"[a-f0-9]{16}")
MAX_SITZUNGEN = 3                  # gleichzeitig offene Scan-Sitzungen (Vorschau offen oder Scan läuft)
# 0.14.8: ALTE_ORDNER_TAGE entfällt. Bis 0.14.7 löschte der Dienst liegengebliebene Scan-Ordner nach einem Tag – das war die
# einzige Kopie der Seiten (Windows-Fund 17.11.2026: Scan-Fenster per Klick daneben geschlossen). Jetzt: reste_retten().
RESTE_RUHE_S = 120                 # 0.14.8: nur Scan-Ordner retten, in die so lange nichts mehr geschrieben wurde
SCAN_RESTE = "Scans-nicht-importiert"   # 0.14.8: wie babierlos.SCAN_RESTE (Unterordner des Datenordners)
OHNE_MODUL = "sd.ohne_modul"       # Textschlüssel (1.5.0), aufgelöst beim Auslösen des Fehlers


def modul():
    """Lädt das Scan-Modul erst bei Bedarf (aus = es wird nie geladen)."""
    import babierlos_scan as S
    return S


def _leer_anteil(st) -> float:
    """Schwelle der Leerseitenerkennung als Anteil (die Einstellung steht in Prozent)."""
    try:
        return float(st["scan_leer_schwelle"]) / 100.0
    except (KeyError, TypeError, ValueError):
        return modul().LEER_ANTEIL


def _seitenzahl(ordner):
    """Gescannte Seiten in einem Scan-Ordner: Rohseiten (vollständig, solange sie noch da sind), sonst aufbereitete Seiten."""
    roh = list(ordner.glob("roh_*.jpg"))
    return len(roh) if roh else len(list(ordner.glob("seite_*.jpg")))


def _freier_ordner(basis, name):
    ziel = basis / name
    k = 2
    while ziel.exists():
        ziel = basis / f"{name}_{k}"
        k += 1
    return ziel


def reste_retten(stage_dir, ziel_basis):
    """0.14.8 (Windows-Fund 17.11.2026): Scan-Ordner, die ein früherer Programmlauf liegen gelassen hat (Fenster geschlossen,
    Programm beendet, Absturz), werden beim Start nicht mehr gelöscht, sondern nach <ziel_basis> verschoben – wie gescannte
    Seiten nach einem gescheiterten Import (0.14.1, C1-F2). Nur Ordner ohne ein einziges Bild werden entfernt.
    Rückgabe: Liste {"pfad", "seiten"} der verschobenen Ordner (für die Meldung in der Oberfläche)."""
    gerettet: list[dict] = []
    try:
        kandidaten = sorted(p for p in Path(stage_dir).glob("scan_*") if p.is_dir())
    except OSError:
        return gerettet
    for p in kandidaten:
        try:
            juengste = max([p.stat().st_mtime] + [f.stat().st_mtime for f in p.iterdir()])
            if juengste > time.time() - RESTE_RUHE_S:      # Schutz: ein Scan, der gerade (in einem anderen Programmlauf) läuft
                continue
            n = _seitenzahl(p)
            if not n and not any(p.glob("*.jpg")):
                shutil.rmtree(p, ignore_errors=True)
                continue
            Path(ziel_basis).mkdir(parents=True, exist_ok=True)
            stempel = time.strftime("Scan %Y-%m-%d %H%M%S", time.localtime(p.stat().st_mtime))
            ziel = _freier_ordner(Path(ziel_basis), stempel)
            K._retry(lambda q=p, z=ziel: shutil.move(str(q), str(z)))
            gerettet.append({"pfad": str(ziel), "seiten": n})
            K.log(f"Liegengebliebener Scan ({n} Seite(n)) aufbewahrt in {ziel}")
        except OSError:
            K.log(f"Liegengebliebener Scan konnte nicht aufbewahrt werden – bleibt in {p}", exc=True)
    return gerettet


class Sitzung:
    def __init__(self, sid, ordner, params):
        self.id = sid
        self.ordner = ordner
        self.params = params
        self.status = "laeuft"          # laeuft | fertig | fehler | leer
        self.meldung = ""
        self.warnungen = []
        self.anzahl = 0                 # Seiten, die das Gerät bisher geliefert hat
        self.seiten = []                # Seite-Daten (ohne Bilddaten) nach der Aufbereitung
        self.abbruch = False
        self.abgebrochen = False
        self.gestartet = time.time()
        self.thread = None
        self.hintergrund = False        # 0.14.8: Fenster ausdrücklich geschlossen – Oberfläche übernimmt nach dem Ende selbst


class Dienst:
    def __init__(self, app):
        self.app = app
        self._lock = threading.Lock()
        self.sitzungen: dict[str, Sitzung] = {}

    # -- Hilfen ----------------------------------------------------------
    @property
    def _st(self):
        return self.app.settings

    def aktiv(self):
        return bool(self._st["scan_aktiv"])

    def _pruefe_aktiv(self):
        if not self.aktiv():
            raise K.ArchiveError(SP.t(OHNE_MODUL))

    # -- Einrichten --------------------------------------------------------
    def _geraet(self, adresse=None, port=None, https=None, pem=None):
        S = modul()
        st = self._st
        adresse = st["scan_adresse"] if adresse is None else adresse
        if not adresse:
            raise K.ArchiveError(SP.t('ps.000'))
        port = int(st["scan_port"] if port is None else port)
        https = bool(st["scan_https"] if https is None else https)
        pem = st["scan_zertifikat"] if pem is None else pem
        try:
            return S.Geraet(adresse, port, https, pem if https else "")
        except S.ScanFehler as e:
            raise K.ArchiveError(str(e)) from e

    @staticmethod
    def _zert_dict(z):
        def tag(d):
            return SP.datum_anzeige(d) if d else ""
        return {"fingerprint": z.fingerprint, "fingerprint_lesbar": z.fingerprint_lesbar(),
                "von": tag(z.von), "bis": tag(z.bis), "abgelaufen": z.abgelaufen(),
                "name": z.cn, "namen": list(z.namen)}

    def suchen(self):
        """Sucht Scanner im lokalen Netz (mDNS). Wirkt auch bei ausgeschaltetem Modul, aber nur auf ausdrücklichen Klick."""
        S = modul()
        try:
            return {"geraete": S.geraete_suchen()}
        except S.ScanFehler as e:
            raise K.ArchiveError(str(e)) from e

    def pruefen(self, adresse, port=None, https=None):
        """Prüft, ob unter der Adresse ein eSCL-Scanner antwortet.

        Rückgabe: {"ok": True, "modell", "optionen", "port", "https"} oder
                  {"ok": False, "zertifikat": {...}} (Fingerabdruck muss bestätigt werden) oder Fehler (ArchiveError).
        Ändert keine Einstellungen.
        """
        S = modul()
        adresse = str(adresse or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9._:\-\[\]]{1,253}", adresse):
            raise K.ArchiveError(SP.t('ps.001'))
        # 1.4.0: Das festgehaltene Zertifikat gehört zur gespeicherten Adresse; bei einer anderen Adresse (Scannerwechsel) gilt es nicht
        pem = self._st["scan_zertifikat"] if adresse.lower() == str(self._st["scan_adresse"] or "").strip().lower() else ""
        pn = int(port) if port not in (None, "") else None
        try:
            g = S.suche_zugang(adresse, pem, pn, None if https is None else bool(https))
        except S.ZertifikatNoetig as e:
            return {"ok": False, "zertifikat": self._zert_dict(e.zertifikat)}
        except S.ZertifikatGeaendert as e:
            raise K.ArchiveError(str(e)) from e
        except S.ScanFehler as e:
            raise K.ArchiveError(str(e)) from e
        return {"ok": True, "modell": g.caps.modell if g.caps else "", "optionen": g.caps.optionen() if g.caps else {},
                "port": g.port, "https": g.https, "pfad": g.pfad}

    def vertrauen(self, adresse, port, fingerprint):
        """Hält das Zertifikat fest, das der Mensch bestätigt hat. Es wird erneut geholt und muss genau den
        angezeigten Fingerabdruck haben (sonst hat es sich zwischenzeitlich geändert)."""
        S = modul()
        adresse = str(adresse or "").strip()
        fingerprint = str(fingerprint or "").strip().lower().replace(":", "")
        if not adresse or not re.fullmatch(r"[0-9a-f]{64}", fingerprint):
            raise K.ArchiveError(SP.t('ps.002'))
        try:
            z = S.zertifikat_holen(adresse, int(port or 443))
        except (S.ScanFehler, ValueError) as e:
            raise K.ArchiveError(str(e)) from e
        if z.fingerprint != fingerprint:
            raise K.ArchiveError(SP.t('ps.003'))
        # 1.4.0: Zertifikat und Adresse gehören zusammen und werden gemeinsam festgehalten
        self.app.update_settings({"scan_adresse": adresse, "scan_zertifikat": z.pem, "scan_zertifikat_fp": z.fingerprint})
        return {"ok": True, "fingerprint": z.fingerprint}

    def zertifikat_vergessen(self):
        self.app.update_settings({"scan_zertifikat": "", "scan_zertifikat_fp": ""})
        return {"ok": True}

    def optionen(self):
        """Fähigkeiten des eingerichteten Scanners (für das Scan-Fenster)."""
        self._pruefe_aktiv()
        g = self._geraet()
        S = modul()
        try:
            f = g.faehigkeiten()
        except S.ScanFehler as e:
            raise K.ArchiveError(str(e)) from e
        return {"modell": f.modell, "optionen": f.optionen(), "bildwerte": f.zusatz()["bildwerte"]}

    # -- Scannen -----------------------------------------------------------
    def start(self, params):
        self._pruefe_aktiv()
        S = modul()
        st = self._st
        quelle = params.get("quelle", st["scan_quelle"])
        try:
            wahl = {
                "quelle": quelle,
                "duplex": bool(params.get("duplex", st["scan_duplex"])) and quelle == "einzug",
                "farbe": params.get("farbe", st["scan_farbe"]),
                "dpi": int(params.get("dpi", st["scan_dpi"])),
                "format": params.get("format", st["scan_format"]),
                "zweck": params.get("zweck", st["scan_zweck"]),
            }
            for n in S.BILDWERTE:      # ab 0.10.11 stellt die Oberfläche das nicht mehr vor dem Scan ein (siehe Vorschau);
                wahl[n] = int(params.get(n, 0))        # nur ein ausdrücklich gesendeter Wert geht noch ans Gerät
                if not -100 <= wahl[n] <= 100:
                    raise K.ArchiveError(SP.t('ps.004', w=S.name_text('bildwert', n)))
            if wahl["format"] not in S.FORMAT_NAMEN:
                raise K.ArchiveError(SP.t('ps.005'))
            S.Auftrag(quelle=wahl["quelle"], duplex=wahl["duplex"], farbe=wahl["farbe"], dpi=wahl["dpi"],
                      intent=wahl["zweck"]).pruefen(None)
        except (S.ScanFehler, ValueError, TypeError) as e:
            raise K.ArchiveError(str(e)) from e
        g = self._geraet()
        with self._lock:
            offen = [s for s in self.sitzungen.values() if s.status == "laeuft"]
            if offen:
                raise K.ArchiveError(SP.t('ps.006'))
            # 0.14.8: gescheiterte oder leere Sitzungen belegen keinen Platz mehr (bis 0.14.7 bis zum Neustart);
            # Seiten darin werden aufbewahrt, nie gelöscht
            aufbewahrt = []
            for alt in [s for s in self.sitzungen.values() if s.status in ("fehler", "leer")]:
                self.sitzungen.pop(alt.id, None)
                if alt.ordner.is_dir():
                    n = _seitenzahl(alt.ordner)
                    pfad = self._aufbewahren(alt) if n else None
                    if pfad:
                        aufbewahrt.append({"pfad": pfad, "seiten": n})
                    elif not n:
                        shutil.rmtree(alt.ordner, ignore_errors=True)
            if len(self.sitzungen) >= MAX_SITZUNGEN:
                raise K.ArchiveError(SP.t('ps.007'))
            sid = secrets.token_hex(8)
            ordner = Path(self.app.stage_dir) / f"scan_{sid}"
            ordner.mkdir(parents=True, exist_ok=True)
            s = Sitzung(sid, ordner, {"duplex": wahl["duplex"], "quelle": quelle, "sw": wahl["farbe"] == "sw"})
            self.sitzungen[sid] = s
        s.thread = threading.Thread(target=self._lauf, args=(s, g, wahl), daemon=True, name="scan")
        s.thread.start()
        return {"ok": True, "id": sid, "aufbewahrt": aufbewahrt}

    @staticmethod
    def _auftrag(S, g, wahl):
        """Baut den Auftrag aus der Wahl des Menschen und den Fähigkeiten des Geräts."""
        f = g.caps or g.faehigkeiten()
        a = S.Auftrag(quelle=wahl["quelle"], duplex=wahl["duplex"], farbe=wahl["farbe"], dpi=wahl["dpi"],
                      intent=wahl["zweck"])
        opt = f.optionen().get(a.schluessel())
        if opt is None:
            raise S.ScanFehler(SP.t('ps.008'))
        if wahl["format"] == "auto":
            a.breite, a.hoehe = opt["breite"], opt["hoehe"]
        else:
            b, h = S.FORMATE[wahl["format"]]
            a.breite, a.hoehe = min(b, opt["breite"]), min(h, opt["hoehe"])      # nie größer als die Scanfläche
        for n in S.BILDWERTE:
            setattr(a, n, f.umrechnen(n, wahl[n]))           # nur, wenn das Gerät den Wert meldet
        return a

    def _lauf(self, s, g, wahl):
        S = modul()
        st = self._st
        roh: list[int] = []
        try:
            try:
                auftrag = self._auftrag(S, g, wahl)
                for jpeg in g.seiten_scannen(auftrag, abbruch=lambda: s.abbruch):
                    (s.ordner / f"roh_{len(roh) + 1:04d}.jpg").write_bytes(jpeg)
                    roh.append(len(jpeg))
                    s.anzahl = len(roh)
            except S.ScanAbbruch:
                s.abgebrochen = True
            if not roh:
                s.status = "leer"
                s.meldung = SP.t('sd.nichts_gescannt')
                return
            jpegs = [(s.ordner / f"roh_{i:04d}.jpg").read_bytes() for i in range(1, len(roh) + 1)]
            seiten, warn = S.seiten_aufbereiten(jpegs, auftrag.duplex, bool(st["scan_rueckseiten_drehen"]),
                                                "markieren" if st["scan_leerseiten"] else "aus", False,
                                                _leer_anteil(st))
            del jpegs
            for q in seiten:
                (s.ordner / f"seite_{q.nr:04d}.jpg").write_bytes(q.jpeg)
            s.seiten = [{"nr": q.nr, "leer": q.leer, "rueckseite": q.rueckseite, "gedreht": q.gedreht,
                         "breite": q.breite, "hoehe": q.hoehe,
                         "tinte": round(q.tinte * 100, 4)} for q in seiten]      # Prozent (ab 0.10.14)
            for q in seiten:       # Messwerte ins Protokoll: damit lässt sich die Schwelle an echten Seiten prüfen
                K.log(f"Scan Seite {q.nr}: Tinte {q.tinte * 100:.3f} %{', Rückseite' if q.rueckseite else ''}"
                      f"{', als leer erkannt' if q.leer else ''}")
            s.warnungen = list(warn)
            if s.abgebrochen:
                s.warnungen.append(SP.t('sd.abgebrochen', n=len(roh)))
            for f in s.ordner.glob("roh_*.jpg"):
                f.unlink(missing_ok=True)
            s.status = "fertig"
        except S.ScanFehler as e:
            s.status = "fehler"
            s.meldung = str(e)
        except Exception as e:                      # noqa: BLE001 - Hintergrundfaden: nie ohne Meldung enden
            K.log("Scan fehlgeschlagen", exc=True)
            s.status = "fehler"
            s.meldung = SP.t('sd.unerwartet', k=e.__class__.__name__)

    def _sitzung(self, sid):
        if not SITZUNG_RE.fullmatch(str(sid or "")):
            raise K.NotFound("Unbekannte Scan-Sitzung.")
        with self._lock:
            s = self.sitzungen.get(sid)
        if s is None:
            raise K.NotFound(SP.t('ps.009'))
        return s

    def fortschritt(self, sid):
        self._pruefe_aktiv()
        s = self._sitzung(sid)
        return {"id": s.id, "status": s.status, "anzahl": s.anzahl, "meldung": s.meldung,
                "warnungen": list(s.warnungen), "seiten": list(s.seiten), "abgebrochen": s.abgebrochen,
                "duplex": bool(s.params.get("duplex")), "schwarzweiss": bool(s.params.get("sw")),
                "vorschau": bool(self._st["scan_vorschau"]), "leer_entfernen": bool(self._st["scan_leerseiten"]),
                "leer_schwelle": round(_leer_anteil(self._st) * 100, 4)}

    def _aufbewahren(self, s):
        """Seiten einer gescheiterten Sitzung nach Scans-nicht-importiert verschieben (wie reste_retten)."""
        basis = Path(self.app.stage_dir).parent / SCAN_RESTE
        try:
            basis.mkdir(parents=True, exist_ok=True)
            ziel = _freier_ordner(basis, time.strftime("Scan %Y-%m-%d %H%M%S"))
            K._retry(lambda: shutil.move(str(s.ordner), str(ziel)))
            K.log(f"Seiten eines gescheiterten Scans aufbewahrt in {ziel}")
            return str(ziel)
        except OSError:
            K.log(f"Seiten eines gescheiterten Scans bleiben in {s.ordner}", exc=True)
            return None

    def hintergrund(self, sid):
        """0.14.8 (Windows-Fund 17.11.2026): Das Scan-Fenster wurde während des Scans geschlossen. Der Scan läuft weiter;
        die Sitzung erscheint in /api/state („scans“), damit die Oberfläche danach Vorschau bzw. Übernahme selbst startet."""
        s = self._sitzung(sid)
        s.hintergrund = True
        return {"ok": True}

    def erledigt(self, sid):
        """0.14.8: Ein im Hintergrund gescheiterter oder leerer Scan wurde gemeldet. Die Sitzung gibt ihren Platz frei;
        gescannte Seiten werden nach Scans-nicht-importiert verschoben (nie gelöscht)."""
        s = self._sitzung(sid)
        if s.status not in ("fehler", "leer"):
            raise K.ArchiveError(SP.t('ps.010'))
        with self._lock:
            self.sitzungen.pop(s.id, None)
        n = _seitenzahl(s.ordner) if s.ordner.is_dir() else 0
        pfad = self._aufbewahren(s) if n else None
        if not n:
            shutil.rmtree(s.ordner, ignore_errors=True)
        return {"ok": True, "aufbewahrt": pfad, "seiten": n}

    def hintergrund_liste(self):
        """Für /api/state: Sitzungen, deren Fenster geschlossen wurde, und alle fertigen Sitzungen (deren Vorschau kann mit dem
        Neuladen der Seite verloren gegangen sein). Status und Seitenzahl, keine Bilddaten."""
        with self._lock:
            return [{"id": s.id, "status": s.status, "anzahl": s.anzahl} for s in self.sitzungen.values()
                    if s.hintergrund or s.status == "fertig"]

    def abbrechen(self, sid):
        s = self._sitzung(sid)
        s.abbruch = True
        return {"ok": True}

    def seite(self, sid, nr, breite=0, anpassung=None):
        """JPEG einer Seite (breite > 0: Vorschaubild)."""
        self._pruefe_aktiv()
        s = self._sitzung(sid)
        if s.status != "fertig":
            raise K.NotFound(SP.t('ps.011'))
        try:
            nr = int(nr)
        except (TypeError, ValueError):
            raise K.NotFound(SP.t('ps.012')) from None
        if nr not in {q["nr"] for q in s.seiten}:
            raise K.NotFound(SP.t('ps.013'))
        daten = (s.ordner / f"seite_{nr:04d}.jpg").read_bytes()
        h, k, g = self._anpassung(anpassung)
        sw = bool(s.params.get("sw"))
        breite = int(breite or 0)
        if breite > 0:
            return modul().vorschau_jpeg(daten, max(80, min(breite, 1600)), h, k, g, sw)
        return modul().bild_anpassen(daten, h, k, g, sw)

    @staticmethod
    def _anpassung(a):
        """Prüft {helligkeit, kontrast, gamma} (je -100..100, fehlend = 0) und gibt (h, k, g) zurück."""
        if a is None:
            return 0, 0, 0
        if not isinstance(a, dict):
            raise K.ArchiveError(SP.t('ps.014'))
        try:
            return tuple(modul().bildprozent(a.get(n)) for n in ("helligkeit", "kontrast", "gamma"))
        except modul().ScanFehler as e:
            raise K.ArchiveError(str(e)) from e

    def verwerfen(self, sid):
        with self._lock:
            s = self.sitzungen.pop(sid, None) if SITZUNG_RE.fullmatch(str(sid or "")) else None
        if s is not None:
            s.abbruch = True
            shutil.rmtree(s.ordner, ignore_errors=True)
        return {"ok": True}

    def uebernehmen(self, sid, auswahl, anpassung=None):
        """Schreibt die gewählten Seiten (mit Drehung) in einen Import-Zwischenordner und gibt dessen Sitzungsnamen
        zurück. Der eigentliche Import läuft über denselben Weg wie hochgeladene Dateien.
        auswahl: Liste {"nr": Seitennummer, "drehung": 0/90/180/270} in der gewünschten Reihenfolge.
        Jeder Eintrag kann eine eigene "anpassung" {helligkeit, kontrast, gamma} (Prozent) tragen (ab 0.10.12).
        anpassung (Parameter): Wert für alle Seiten ohne eigene Anpassung (ab 0.10.11); bei Schwarzweiß-Scans
        wird hier immer in reines Schwarzweiß umgewandelt."""
        self._pruefe_aktiv()
        S = modul()
        s = self._sitzung(sid)
        if s.status != "fertig":
            raise K.ArchiveError(SP.t('ps.015'))
        if not isinstance(auswahl, list) or not auswahl:
            raise K.ArchiveError(SP.t('ps.016'))
        h, k, g = self._anpassung(anpassung)
        sw = bool(s.params.get("sw"))
        vorhanden = {q["nr"] for q in s.seiten}
        gesehen = set()
        plan = []
        for a in auswahl:
            if not isinstance(a, dict):
                raise K.ArchiveError(SP.t('ps.017'))
            try:
                nr = int(a.get("nr"))  # type: ignore[arg-type]   # None -> TypeError -> "Ungültige Auswahl" (unten abgefangen)
                dr = int(a.get("drehung", 0) or 0) % 360
            except (TypeError, ValueError):
                raise K.ArchiveError(SP.t('ps.018')) from None
            if nr not in vorhanden or nr in gesehen or dr not in (0, 90, 180, 270):
                raise K.ArchiveError(SP.t('ps.019'))
            gesehen.add(nr)
            eigene = self._anpassung(a["anpassung"]) if a.get("anpassung") is not None else (h, k, g)    # je Seite vor Gesamtwert
            plan.append((nr, dr, eigene))
        session = secrets.token_hex(8)
        ziel = Path(self.app.stage_dir) / session
        ziel.mkdir(parents=True, exist_ok=True)
        name = datetime.datetime.now().strftime("Scan %Y-%m-%d %H%M.jpg")
        try:
            for i, (nr, dr, (ah, ak, ag)) in enumerate(plan, 1):
                daten = S.bild_anpassen((s.ordner / f"seite_{nr:04d}.jpg").read_bytes(), ah, ak, ag, sw)
                if dr:
                    daten = S.seite_gedreht(daten, dr)
                (ziel / f"{i:04d}__{name}").write_bytes(daten)
        except (OSError, S.ScanFehler) as e:
            shutil.rmtree(ziel, ignore_errors=True)
            raise K.ArchiveError(SP.t('ps.020', e=e)) from e
        self.verwerfen(sid)
        return session
