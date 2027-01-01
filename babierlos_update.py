# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""
Babierlos – Hinweis auf neue Versionen (ab 0.5.0)

Zwei Quellen, beide nur LESEN, nie selbst installieren:
1. Update-Ordner: dort abgelegte Programm-ZIPs  <Programm>_v<X.Y.Z>.zip  (z. B. Babierlos_v0.5.1.zip im
   synchronisierten Cloud-Ordner). Die Neuerungen kommen aus der README.md im ZIP (Abschnitte
   „## Neu in X.Y.Z …“, für Nutzer geschrieben), ersatzweise aus der CHANGELOG.md („## X.Y.Z …“).
2. Website: eine kleine Versionsdatei  <key>_version.json  (z. B. https://replikant.net/babierlos_bl_version.json),
   höchstens einmal täglich abgefragt. Es wird nur diese Datei geholt, keine Daten gesendet.

Format der Versionsdatei („replikant-version“, Version 1) – gleich für alle Programme des Autors:
  {"format": "replikant-version", "format_version": 1, "programm": "Babierlos", "key": "babierlos_bl",
   "version": "0.5.0", "datum": "2026-10-08", "neu": ["Punkt 1", "Punkt 2"], "seite": "https://replikant.net/…"}
Optional (ab 0.10.21): "dringend": true (Sicherheits- oder Pflichtupdate: auffälliger Hinweis, nicht dauerhaft wegklickbar),
"download_exe" / "download_zip" (Adresse der fertigen EXE – ab 0.10.30 auch eines ZIPs, das die EXE enthält – bzw. des ZIPs mit dem Quellcode,
nur auf demselben Server wie die Versionsdatei).
Das Programm lädt NIE selbst herunter oder installiert; es verweist nur auf den Download.
Pflicht: format, programm, version (2–4 Zahlenteile, z. B. „0.75“ oder „0.5.0“). Alles andere ist optional. Inhalte werden streng geprüft und nur als Text
angezeigt (die Datei kommt über das Netz – sie darf deshalb nie etwas ausführen oder auf fremde
Seiten verweisen).

Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
Copyright 2026 – Nutzung auf eigene Gefahr, keine Haftung
"""

import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import babierlos_kern as K
import babierlos_sprache as SP

FORMAT = "replikant-version"
FORMAT_VERSION = 1
PROGRAMM = K.APP_NAME                      # "Babierlos"
KEY = "babierlos_bl"                       # Schlüssel nach dem Namensschema der Website
ZIP_MUSTER = re.compile(r"^" + re.escape(PROGRAMM) + r"_v(\d+)\.(\d+)\.(\d+)\.zip$", re.I)
VERSION_MUSTER = re.compile(r"^\d{1,4}(\.\d{1,5}){1,3}$")   # gemeinsames Format: 0.75, 1.10.7, 0.5.0 (2–4 Teile)

START_VERZOEGERUNG_S = 20                  # nach dem Programmstart erst einmal Ruhe
PRUEF_ABSTAND_S = 6 * 3600                 # Dauerbetrieb (Infobereich): Ordner alle 6 Stunden ansehen
WEB_ABSTAND_S = 24 * 3600                  # Website höchstens einmal täglich
WEB_ZEITLIMIT_S = 8
MAX_WEB_BYTES = 64 * 1024
MAX_CHANGELOG_BYTES = 2 * 1024 * 1024
MAX_PUNKTE = 12                            # je Version
MAX_VERSIONEN = 5                          # so viele Versionen zurück werden Neuerungen gezeigt
MAX_PUNKT_ZEICHEN = 400


class UpdateFehler(Exception):
    pass


def vt(v):
    return K.version_tupel(v)


def neuer(v, als=None):
    """Ist Version v neuer als `als` (Vorgabe: dieses Programm)?"""
    a, b = vt(v), vt(als or K.VERSION)
    return bool(a) and bool(b) and a > b


def _punkt_bereinigen(t):
    """Markdown-Zeile → lesbarer Text (ohne **, `, Links); gekürzt."""
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", str(t))
    t = t.replace("**", "").replace("`", "")
    t = re.sub(r"(?<![\w*])\*(\S[^*]*?)\*(?![\w*])", r"\1", t)        # *kursiv*
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > MAX_PUNKT_ZEICHEN:
        t = t[:MAX_PUNKT_ZEICHEN - 1].rstrip() + "…"
    return t


def changelog_parsen(text, ab, bis=None):
    """Neuerungen aus README.md („## Neu in X.Y.Z …“) bzw. CHANGELOG.md („## X.Y.Z …“): alle Abschnitte mit
    ab < Version ≤ bis (neueste zuerst), je Abschnitt die Aufzählungspunkte der obersten Ebene.
    Rückgabe: [{"version", "datum", "punkte"}]."""
    erg, akt = [], None
    for zeile in str(text or "").splitlines():
        m = re.match(r"^##\s+(?:Neu in\s+)?(\d+\.\d+\.\d+)\b(.*)$", zeile)
        if m:
            v = m.group(1)
            akt = None
            if neuer(v, ab) and (bis is None or vt(v) <= vt(bis)) and len(erg) < MAX_VERSIONEN:
                d = re.search(r"(\d{2}\.\d{2}\.\d{4}|\d{4}-\d{2}-\d{2})", m.group(2))
                akt = {"version": v, "datum": d.group(1) if d else "", "punkte": []}
                erg.append(akt)
            continue
        if akt is not None and zeile.startswith("- ") and len(akt["punkte"]) < MAX_PUNKTE:
            p = _punkt_bereinigen(zeile[2:])
            if p:
                akt["punkte"].append(p)
    erg.sort(key=lambda x: vt(x["version"]), reverse=True)
    return erg


def _zip_text(z, name):
    """Oberste Datei `name` (ohne Groß/klein) aus dem ZIP als Text, mit Größengrenze; sonst None."""
    kand = [i for i in z.infolist() if not i.is_dir() and Path(i.filename.replace("\\", "/")).name.lower() == name]
    if not kand:
        return None
    info = min(kand, key=lambda i: i.filename.count("/"))
    if info.file_size > MAX_CHANGELOG_BYTES:
        return None
    with z.open(info) as f:
        return f.read(MAX_CHANGELOG_BYTES + 1)[:MAX_CHANGELOG_BYTES].decode("utf-8", "replace")


def neuerungen_text(text_readme, text_changelog, ab, bis=None):
    """README („Neu in …“, für Nutzer) hat Vorrang; nur wenn sie nichts liefert, die CHANGELOG."""
    erg = changelog_parsen(text_readme, ab, bis) if text_readme else []
    if not erg and text_changelog:
        erg = changelog_parsen(text_changelog, ab, bis)
    return erg


def changelog_aus_zip(zpfad, ab, bis=None):
    """Liest nur README.md und CHANGELOG.md aus dem ZIP (mit Größengrenze) und gibt die Neuerungen zurück."""
    try:
        with zipfile.ZipFile(zpfad) as z:
            readme, changelog = _zip_text(z, "readme.md"), _zip_text(z, "changelog.md")
    except (OSError, zipfile.BadZipFile, RuntimeError, ValueError) as e:
        K.log(f"Update: Neuerungen in {zpfad} nicht lesbar: {e}")
        return []
    return neuerungen_text(readme, changelog, ab, bis)


def ordner_pruefen(ordner):
    """Neueste Programmversion im Update-Ordner (nur die oberste Ebene).
    Rückgabe: {"status": "neu"|"aktuell"|"leer"|"fehlt"|"aus", "version", "datei", "aenderungen", "meldung"}."""
    ordner = str(ordner or "").strip()
    if not ordner:
        return {"status": "aus", "meldung": SP.t('up.kein_ordner')}
    p = Path(ordner)
    try:
        if not p.is_dir():
            return {"status": "fehlt", "meldung": SP.t('up.ordner_fehlt', o=ordner)}
        beste = None
        for e in p.iterdir():
            m = ZIP_MUSTER.match(e.name)
            if m and e.is_file():
                v = ".".join(m.groups())
                if beste is None or vt(v) > vt(beste[0]):
                    beste = (v, e)
    except OSError as e:
        return {"status": "fehlt", "meldung": SP.t('up.ordner_unlesbar', e=str(e))}
    if beste is None:
        return {"status": "leer", "meldung": SP.t('up.keine_datei', p=PROGRAMM)}
    v, datei = beste
    if not neuer(v):
        return {"status": "aktuell", "version": v, "datei": str(datei),
                "meldung": SP.t('up.neueste', v=v)}
    return {"status": "neu", "version": v, "datei": str(datei), "ordner": str(p),
            "aenderungen": changelog_aus_zip(datei, K.VERSION, v), "meldung": SP.t('up.liegt_im_ordner', v=v)}


def versionsdatei_pruefen(daten, url=""):
    """Versionsdatei streng prüfen (sie kommt ungeschützt über das Netz). Rückgabe: bereinigtes dict, sonst UpdateFehler."""
    if not isinstance(daten, dict) or daten.get("format") != FORMAT:
        raise UpdateFehler(SP.t('up.vd.format'))
    try:
        fv = int(daten.get("format_version", 1))
    except (TypeError, ValueError):
        raise UpdateFehler(SP.t('up.vd.formatversion'))
    if fv > FORMAT_VERSION:
        raise UpdateFehler(SP.t('up.vd.neuer', fv=fv))
    if str(daten.get("programm") or "").strip().lower() != PROGRAMM.lower():
        raise UpdateFehler(SP.t('up.vd.programm', a=str(daten.get('programm'))[:40], b=PROGRAMM))
    v = str(daten.get("version") or "").strip()
    if not VERSION_MUSTER.match(v):
        raise UpdateFehler(SP.t('up.vd.nummer'))
    datum = str(daten.get("datum") or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", datum):
        datum = ""
    neu = daten.get("neu") or []
    if isinstance(neu, str):
        neu = [neu]
    if not isinstance(neu, list):
        neu = []
    punkte = [p for p in (_punkt_bereinigen(x) for x in neu[:MAX_PUNKTE] if isinstance(x, str)) if p]
    seite = str(daten.get("seite") or "").strip()
    if seite and not _gleicher_server(seite, url):
        seite = ""                                   # nur Verweise auf denselben Server wie die Versionsdatei
    dl = {}
    for feld, endung in (("download_exe", (".exe", ".zip")), ("download_zip", (".zip",)),
                         ("download_deb", (".deb",))):
        a = str(daten.get(feld) or "").strip()
        ok = bool(a) and len(a) <= 500 and _gleicher_server(a, url) and urllib.parse.urlsplit(a).path.lower().endswith(endung)
        dl[feld] = a if ok else ""
    return {"version": v, "datum": datum, "seite": seite, "dringend": daten.get("dringend") is True, **dl,
            "aenderungen": [{"version": v, "datum": datum, "punkte": punkte}] if punkte else []}


def _gleicher_server(a, b):
    try:
        pa, pb = urllib.parse.urlsplit(a), urllib.parse.urlsplit(b)
    except ValueError:
        return False
    return pa.scheme in ("http", "https") and bool(pa.hostname) and pa.hostname == pb.hostname


def web_abfragen(url, zeitlimit=WEB_ZEITLIMIT_S, oeffnen=None):
    """Versionsdatei holen. Rückgabe: {"status": "neu"|"aktuell"|"keine"|"fehler", …}."""
    url = str(url or "").strip()
    if not url:
        return {"status": "aus", "meldung": SP.t('up.web.keine_adresse')}
    req = urllib.request.Request(url, headers={"User-Agent": f"{PROGRAMM}/{K.VERSION} (Versionspruefung)",
                                               "Accept": "application/json", "Cache-Control": "no-cache"})
    try:
        with (oeffnen or K.url_oeffnen)(req, timeout=zeitlimit) as r:
            roh = r.read(MAX_WEB_BYTES + 1)
        if len(roh) > MAX_WEB_BYTES:
            raise UpdateFehler(SP.t('up.web.zu_gross'))
        info = versionsdatei_pruefen(json.loads(roh.decode("utf-8")), url)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {"status": "keine", "meldung": SP.t('up.web.keine')}
        return {"status": "fehler", "meldung": SP.t('up.web.http', c=e.code)}
    except (urllib.error.URLError, OSError) as e:
        if K.ist_zertifikatsfehler(e):                      # 0.9.6: eigene Erklärung, Prüfung bleibt an
            K.log(f"Versionsprüfung: Zertifikatsfehler {e!r} (Zertifikate: {K.SSL_QUELLE})")
            return {"status": "fehler", "meldung": SP.t('up.web.zert', g=K.netzfehler_grund(e))}
        grund = getattr(e, "reason", e)
        return {"status": "fehler", "meldung": SP.t('up.web.nicht_erreichbar', g=str(grund))}
    except (UpdateFehler, ValueError) as e:
        return {"status": "fehler", "meldung": SP.t('up.web.unbrauchbar', e=str(e))}
    info["status"] = "neu" if neuer(info["version"]) else "aktuell"
    info["meldung"] = (SP.t('up.web.neu', v=info['version']) if info["status"] == "neu"
                       else SP.t('up.web.aktuell', v=info['version']))
    return info


def versionsdatei_erzeugen(changelog_text, version=None, datum=None, seite="", readme_text="",
                           dringend=False, download_exe="", download_zip="", download_deb=""):
    """Inhalt der Versionsdatei für die Website (für `--versionsdatei`): Neuerungen aus dem Abschnitt „Neu in
    <Version>“ der README (für Nutzer), sonst aus der CHANGELOG; Datum aus der CHANGELOG."""
    version = version or K.VERSION
    abschnitte = neuerungen_text(readme_text, changelog_text, "0.0.0", version)
    eigen = next((a for a in abschnitte if a["version"] == version), None)
    cl = next((a for a in changelog_parsen(changelog_text, "0.0.0", version) if a["version"] == version), None)
    d = datum or ""
    if not d and cl and cl["datum"]:
        m = re.fullmatch(r"(\d{2})\.(\d{2})\.(\d{4})", cl["datum"])
        d = f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else cl["datum"]
    daten = {"format": FORMAT, "format_version": FORMAT_VERSION, "programm": PROGRAMM, "key": KEY,
             "version": version, "datum": d or time.strftime("%Y-%m-%d"),
             "neu": (eigen or {}).get("punkte", [])[:MAX_PUNKTE]}
    if seite:
        daten["seite"] = seite
    if dringend:
        daten["dringend"] = True
    if download_exe:
        daten["download_exe"] = download_exe
    if download_zip:
        daten["download_zip"] = download_zip
    if download_deb:
        daten["download_deb"] = download_deb
    return daten


# ────────────────────────────────────────────────────────────────────────────
#  Dienst: prüft beim Start und im Dauerbetrieb, merkt sich das Ergebnis
# ────────────────────────────────────────────────────────────────────────────

class Dienst(threading.Thread):
    def __init__(self, app, status_datei=None, start_verzoegerung=START_VERZOEGERUNG_S, abstand=PRUEF_ABSTAND_S,
                 web_abstand=WEB_ABSTAND_S, web=None):
        super().__init__(daemon=True, name="update")
        self.app = app
        self.datei = Path(status_datei) if status_datei else K.data_dir() / "update_status.json"
        self.start_verzoegerung = start_verzoegerung
        self.abstand = abstand
        self.web_abstand = web_abstand
        self.web = web or web_abfragen               # austauschbar (Tests)
        self._halt = threading.Event()
        self._lock = threading.Lock()
        self.gemeldet = set()                        # in dieser Sitzung am Symbol gemeldete Versionen
        self.melden = None                           # Rückruf (Version, Text) für den Hinweis am Symbol
        self.st = {"geprueft": "", "ordner": {}, "web": {}, "web_zeit": 0.0, "ignoriert": ""}
        self._laden()

    def _laden(self):
        try:
            d = json.loads(self.datei.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                for k in self.st:
                    if k in d and isinstance(d[k], type(self.st[k])):
                        self.st[k] = d[k]
        except (OSError, ValueError):
            pass

    def _speichern(self):
        try:
            K.write_json_atomic(self.datei, self.st)
        except OSError:
            K.log("Update-Status nicht speicherbar", exc=True)

    def stop(self):
        self._halt.set()

    def run(self):
        if self._halt.wait(self.start_verzoegerung):
            return
        while True:
            try:
                self.pruefen()
            except Exception:
                K.log("Update-Prüfung fehlgeschlagen", exc=True)
            if self._halt.wait(self.abstand):
                return

    def pruefen(self, erzwingen=False):
        """Ordner immer, Website höchstens einmal täglich (erzwingen: sofort). Liefert info()."""
        s = self.app.settings
        if not s["update_pruefen"] and not erzwingen:
            return self.info()
        ordner = ordner_pruefen(s["update_ordner"])
        web = None
        if s["update_web"] and s["update_url"]:
            if erzwingen or time.time() - float(self.st.get("web_zeit") or 0) >= self.web_abstand:
                web = self.web(s["update_url"])
                web["url"] = s["update_url"]
        else:
            web = {"status": "aus", "meldung": SP.t('up.web.aus')}
        with self._lock:
            self.st["ordner"] = ordner
            if web is not None:
                self.st["web"] = web
                if web.get("status") != "aus":
                    self.st["web_zeit"] = time.time()
            self.st["geprueft"] = K.now_iso()
            self._speichern()
        i = self.info()
        n = i["neu"]
        if n:
            K.log(f"Neue Version {n['version']} gefunden ({', '.join(n['quellen'])})")
            if not n["ignoriert"] and n["version"] not in self.gemeldet and self.melden:
                self.gemeldet.add(n["version"])
                try:
                    self.melden(n["version"], self._kurztext(n))
                except Exception:
                    K.log("Update-Hinweis am Symbol fehlgeschlagen", exc=True)
        return i

    @staticmethod
    def _kurztext(n):
        wo = SP.t('up.wo.ordner') if "ordner" in n["quellen"] else SP.t('up.wo.web')
        if n.get("dringend"):
            return SP.t('up.kurz.dringend', v=n['version'], wo=wo)
        return SP.t('up.kurz.normal', v=n['version'], wo=wo)

    def ignorieren(self, version):
        v = str(version or "").strip()
        if v and not VERSION_MUSTER.match(v):
            raise K.ArchiveError(SP.t('up.nummer_unlesbar'))
        with self._lock:
            self.st["ignoriert"] = v
            self._speichern()
        return self.info()

    def info(self):
        """Zustand für die Oberfläche. „neu“ = höchste neuere Version aus Ordner/Website (sonst None)."""
        with self._lock:
            o = dict(self.st.get("ordner") or {})
            w = dict(self.st.get("web") or {})
            ign = self.st.get("ignoriert") or ""
            geprueft = self.st.get("geprueft") or ""
        # gespeicherte Ergebnisse gelten nur, wenn sie für DIESE Programmversion noch „neu“ sind (nach einem Update)
        kand = [(q, d) for q, d in (("ordner", o), ("web", w)) if d.get("version") and neuer(d["version"])]
        neu = None
        if kand:
            top = max(vt(d["version"]) for _, d in kand)
            gleich = [(q, d) for q, d in kand if vt(d["version"]) == top]
            haupt = gleich[0][1]                      # Ordner vor Website (Datei liegt bereit)
            aend = next((d.get("aenderungen") for _, d in gleich if d.get("aenderungen")), [])
            neu = {"version": haupt["version"], "quellen": [q for q, _ in gleich], "aenderungen": aend or [],
                   "datei": next((d.get("datei", "") for q, d in gleich if q == "ordner"), ""),
                   "seite": next((d.get("seite", "") for q, d in gleich if q == "web"), ""),
                   "download_exe": next((d.get("download_exe", "") for q, d in gleich if q == "web"), ""),
                   "download_zip": next((d.get("download_zip", "") for q, d in gleich if q == "web"), ""),
                   "download_deb": next((d.get("download_deb", "") for q, d in gleich if q == "web"), ""),
                   "dringend": any(d.get("dringend") is True for _, d in gleich),
                   "datum": next((d.get("datum", "") for _, d in gleich if d.get("datum")), ""),
                   "ignoriert": ign == haupt["version"] and not any(d.get("dringend") is True for _, d in gleich)}
        for d in (o, w):
            if d.get("status") == "neu" and not neuer(d.get("version")):
                d["status"] = "aktuell"
        return {"aktuell": K.VERSION, "neu": neu, "ordner": o, "web": w, "geprueft": geprueft, "ignoriert": ign}
