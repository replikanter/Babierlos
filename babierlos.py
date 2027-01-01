# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""
Babierlos – Dokumentenarchiv / papierloses Büro für Windows

Programmstart, lokaler Webserver (nur 127.0.0.1) und Browser-Oberfläche.
Die eigentliche Arbeit (Archiv, Import, Texterkennung, Suche) steckt in
babierlos_kern.py.

Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
Copyright 2026 – Nutzung auf eigene Gefahr, keine Haftung
"""

import argparse
import base64
import binascii
import datetime
import hashlib
import html
import atexit
import json
import mimetypes
import os
import queue
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, cast

import babierlos_kern as K
import babierlos_plattform as PL
import babierlos_sprache as SP
import babierlos_gsinstall as GI
import babierlos_sicherung as SI
import babierlos_tray as T
import babierlos_update as U
import babierlos_scandienst as SD           # 0.10.0: Scan-Dienst (das eigentliche Scan-Modul wird erst bei Bedarf geladen)

VERSION = K.VERSION
def gs_fehlt_text():      # 0.9.9; Funktion, damit die Sprache der Oberfläche gilt (beim Import ist sie noch nicht gesetzt)
    return SP.t('pc.000')

MAX_UPLOAD = 2 * 1024 ** 3          # 2 GiB je Datei
MAX_JSON = 5 * 1024 ** 2
COOKIE = "bbt"
STARTCODE_S = 120                   # 0.14.3: so lange gilt ein Einmal-Code der Startadresse (Sekunden)


# ────────────────────────────────────────────────────────────────────────────
#  Aufträge (Import läuft im Hintergrund, nacheinander)
# ────────────────────────────────────────────────────────────────────────────

def _natural_key(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def _jt(a, schluessel, *, dok=None, begriff=None, liste=None, **args):
    """Journaltext (Text für „Rückgängig“ und Versionsliste, Entwurf 1.4.0): Oberflächensprache für die Anzeige, Sprache des
    Dokumentenordners (`.anlass`) für das, was im Ordner gespeichert wird. dok = Anzahl Dokumente (Platzhalter {n_txt}),
    begriff = Schlüssel des Begriffs für {art}, liste = Namen für {liste} (höchstens drei, dann „ …“)."""
    ordner = getattr(a, "ordnersprache", "de")

    def bau(code):
        kw = dict(args)
        if dok is not None:
            kw["n_txt"] = SP.t_n_in(code, "pj.n_dok", dok)
        if begriff:
            kw["art"] = SP.t_in(code, begriff)
        if liste is not None:
            kw["liste"] = ", ".join(SP.t_in(code, "pj.zitat", x=x) for x in liste[:3]) + (" …" if len(liste) > 3 else "")
        return SP.t_in(code, schluessel, **kw)
    r = K.Journaltext(bau(SP.aktive_sprache()))
    r.anlass = bau(ordner)
    return r


class Job:
    def __init__(self, art, titel, items=None, opts=None, cleanup=None, ids=None):
        self.id = uuid.uuid4().hex[:8]
        self.art = art                  # upload | ordner | eingang | ocr
        self.titel = titel
        self.items = items or []
        self.ids = ids or []
        self.opts = opts or {}
        self.cleanup = cleanup
        self.state = "wartet"           # wartet | laeuft | fertig | abgebrochen | fehler
        self.total = 0
        self.done = 0
        self.aktuell = ""
        self.results = []
        self.zaehler = {"importiert": 0, "duplikat": 0, "fehler": 0, "uebersprungen": 0,
                        "abgebrochen": 0, "ocr": 0}
        self.duplikate = []             # 0.12.2: bis zu DUPLIKATE_MAX Dateien, die schon im Archiv waren (Name + Meldung)
        self.cancel = False
        self.created = time.time()
        self.finished = None

    DUPLIKATE_MAX = 5

    def add(self, res_list):
        for r in res_list:
            st = r.get("status", "fehler")
            self.zaehler[st] = self.zaehler.get(st, 0) + 1
            if st == "duplikat" and len(self.duplikate) < self.DUPLIKATE_MAX:
                self.duplikate.append({"name": str(r.get("name") or ""), "meldung": str(r.get("meldung") or "")})
            self.results.append(r)
        if len(self.results) > 300:
            self.results = self.results[-300:]

    def to_dict(self):
        return {"id": self.id, "art": self.art, "titel": self.titel, "state": self.state,
                "total": self.total, "done": self.done, "aktuell": self.aktuell,
                "zaehler": self.zaehler, "duplikate": list(self.duplikate), "ergebnisse": self.results[-60:],
                "erstellt": self.created, "beendet": self.finished}


GEOEFFNET = "Geoeffnet"                     # 0.14.3: markierte Kopien für „Im Standardprogramm öffnen“
GEOEFFNET_TAGE = 2                         # ältere Kopien werden beim nächsten Öffnen weggeräumt
SCAN_RESTE = SD.SCAN_RESTE                   # 0.14.1: Unterordner des Datenordners für gescannte Seiten nach Fehlschlag (0.14.8: Name in SD)
SCAN_RESTE_BILDER = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".pdf")   # 0.15.0: zählen als Seiten im Hinweis


def scan_reste_satz(anzahl, seiten):
    """0.15.1 (Windows-Fund E0-W (3), 17.11.2026: „Ein Scan mit 1 Seite liegen … Sie wurden nicht gelöscht.“): die Satzteile für den
    Hinweis auf nicht übernommene Scans, einmal richtig gebeugt. Balken, Systemprüfung und Hinweisliste benutzen dieselben Teile.
    `anzahl` = Scan-Ordner, `seiten` = Bilder; anzahl 0 heißt: nur lose Seiten direkt im Ordner.
    Rückgabe: kurz („Ein Scan mit einer Seite“), verb („liegt“/„liegen“), nicht_geloescht („Er wurde nicht gelöscht.“)."""
    if anzahl <= 0:
        if seiten == 1:
            return {"kurz": SP.t('bl.sr.lose1'), "verb": SP.t('bl.sr.verb1'), "nicht_geloescht": SP.t('pc.001')}
        return {"kurz": SP.t('bl.sr.lose_n', n=seiten), "verb": SP.t('bl.sr.verb_n'), "nicht_geloescht": SP.t('pc.002')}
    mit = SP.t('bl.sr.mit1') if seiten == 1 else SP.t('bl.sr.mit_n', n=seiten)
    if anzahl == 1:
        return {"kurz": SP.t('bl.sr.scan1', mit=mit), "verb": SP.t('bl.sr.verb1'), "nicht_geloescht": SP.t('pc.003')}
    return {"kurz": SP.t('bl.sr.scan_n', n=anzahl, mit=mit), "verb": SP.t('bl.sr.verb_n'), "nicht_geloescht": SP.t('pc.004')}


def archiv_fehlt_meldung(p):
    """0.14.8: Meldung, wenn der eingestellte Dokumentenordner fehlt."""
    return (SP.t('pc.005', p=p))


INHALT_VERZOEGERUNG_S = 5.0      # 0.15.0: Inhaltsverzeichnis.html so lange nach der letzten Änderung neu schreiben (gesammelt)
INHALT_START_S = 3.0             # … beim Öffnen des Dokumentenordners
INHALT_ABSTAND = 20              # 1.14.0: dauert das Schreiben lange, frühestens nach dem 20-Fachen seiner Dauer erneut …
INHALT_ABSTAND_MAX_S = 600.0     # … aber nach höchstens so vielen Sekunden (beim Öffnen der Seite und beim Beenden immer sofort)
INHALT_SPAETESTENS_S = 60.0      # … bei Änderungen ohne Pause (großer Import) spätestens nach dieser Zeit
UMBENANNT_MAX = 400              # 0.15.0: so viele Einträge im Elternordner werden höchstens angesehen


class InhaltDienst:
    """0.15.0 (Entscheidung Nutzer 17.11.2026): hält Inhaltsverzeichnis.html im Dokumentenordner aktuell – gesammelt einige
    Sekunden nach der letzten Änderung (Import, Bearbeiten, Papierkorb, Wiederherstellen, endgültig Löschen), außerdem beim
    Öffnen und beim Beenden. Das Archiv meldet Änderungen über `Archive.bei_aenderung`; geschrieben wird in einem eigenen Faden."""

    def __init__(self, app):
        self.app = app
        self.verzoegerung = INHALT_VERZOEGERUNG_S
        self.start_s = INHALT_START_S
        self.spaetestens = INHALT_SPAETESTENS_S
        self._cv = threading.Condition()
        self._faellig = None
        self._erste = None
        self._thread = None
        self._schreib_lk = threading.Lock()
        self._pause_bis = 0.0                       # 1.14.0: vorher nicht erneut von selbst schreiben (großer Bestand)
        self.geschrieben = 0
        self.letzte = {"zeit": None, "ergebnis": "", "fehler": ""}

    def anstossen(self, sofort=False):
        jetzt = time.monotonic()
        with self._cv:
            if self._erste is None:
                self._erste = jetzt
            ziel = jetzt + (self.start_s if sofort else self.verzoegerung)
            ziel = min(ziel, self._erste + self.spaetestens)
            if sofort and self._faellig is not None:
                ziel = min(ziel, self._faellig)
            self._faellig = max(ziel, self._pause_bis)
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._lauf, daemon=True, name="inhaltsverzeichnis")
                self._thread.start()
            self._cv.notify_all()

    def ausstehend(self):
        with self._cv:
            return self._faellig is not None

    def _lauf(self):
        while not self.app.beendet.is_set():
            with self._cv:
                if self._faellig is None:
                    self._cv.wait(30)
                    if self._faellig is None:               # nichts zu tun: Faden endet, anstossen() startet ihn neu
                        self._thread = None
                        return
                    continue
                rest = self._faellig - time.monotonic()
                if rest > 0:
                    self._cv.wait(rest)
                    continue
                self._faellig = self._erste = None
            self.jetzt("aenderung")

    def jetzt(self, grund="", sperre_s=30.0):
        """Schreibt sofort (wenn sich etwas geändert hat). Rückgabe wie Archive.inhaltsverzeichnis_schreiben, "" ohne Archiv."""
        a = self.app.archive
        if a is None:
            return ""
        with self._schreib_lk:
            t0 = time.monotonic()
            try:
                r = a.inhaltsverzeichnis_schreiben(sperre_s=sperre_s)
                self.letzte = {"zeit": K.now_iso(), "ergebnis": r, "fehler": ""}
                if r != "belegt":
                    jetzt = time.monotonic()
                    self._pause_bis = jetzt + min(INHALT_ABSTAND * (jetzt - t0), INHALT_ABSTAND_MAX_S)
            except OSError as e:
                r = "fehler"
                self.letzte = {"zeit": K.now_iso(), "ergebnis": r, "fehler": str(e)}
                K.log(f"Inhaltsverzeichnis.html nicht geschrieben ({grund}): {e}")
                return r
            except Exception as e:                  # noqa: BLE001 – die Seite ist ein Zusatz, das Programm läuft weiter
                r = "fehler"
                self.letzte = {"zeit": K.now_iso(), "ergebnis": r, "fehler": f"{e.__class__.__name__}: {e}"}
                K.log(f"Inhaltsverzeichnis.html nicht geschrieben ({grund})", exc=True)
                return r
        if r == "geschrieben":
            self.geschrieben += 1
            K.log(f"Inhaltsverzeichnis.html geschrieben ({grund})")
        elif r == "belegt" and grund != "ende":
            self.anstossen()                            # Dokumentenordner gerade belegt (großer Index-Abgleich) – später erneut
        return r


def job_erfolgreich(job):
    """True, wenn ein Importauftrag vollständig und ohne Fehler durchgelaufen ist (Duplikate zählen als gelungen)."""
    return (job.state == "fertig" and not job.cancel and job.done >= job.total
            and not job.zaehler.get("fehler") and not job.zaehler.get("abgebrochen"))


class JobManager:
    def __init__(self, app):
        self.app = app
        self.q = queue.Queue()
        self.jobs = []
        self.lock = threading.Lock()
        self.t = threading.Thread(target=self._loop, daemon=True, name="jobs")
        self.t.start()

    def submit(self, job):
        with self.lock:
            self.jobs.append(job)
            self.jobs = self.jobs[-40:]
        self.q.put(job)
        return job

    def list(self):
        with self.lock:
            return [j.to_dict() for j in reversed(self.jobs)]

    def active(self):
        with self.lock:
            return any(j.state in ("wartet", "laeuft") for j in self.jobs)

    def pending_art(self, art):
        with self.lock:
            return any(j.art == art and j.state in ("wartet", "laeuft") for j in self.jobs)

    def cancel(self, job_id):
        with self.lock:
            for j in self.jobs:
                if j.id == job_id and j.state in ("wartet", "laeuft"):
                    j.cancel = True
                    return True
        return False

    def clear_finished(self):
        with self.lock:
            self.jobs = [j for j in self.jobs if j.state in ("wartet", "laeuft")]

    def _loop(self):
        while True:
            job = self.q.get()
            try:
                self._run(job)
            except Exception as e:  # pragma: no cover - Absicherung
                K.log("Auftrag abgestürzt", exc=True)
                job.state = "fehler"
                job.add([{"status": "fehler", "name": job.titel, "meldung": SP.t('bl.err.intern', e=str(e))}])
            finally:
                if job.cleanup:
                    if job.opts.get("scan") and not job_erfolgreich(job):
                        self.scan_aufbewahren(job)          # 0.14.1 (F2): einzige Kopie der gescannten Seiten
                    else:
                        shutil.rmtree(job.cleanup, ignore_errors=True)
                job.finished = time.time()
                if job.art == "eingang":
                    try:
                        self.app.eingang_auftrag_fertig(job)
                    except Exception:
                        K.log("Eingangsmeldung: Auftrag nicht erfasst", exc=True)

    def scan_aufbewahren(self, job):
        """0.14.1 (Review C1, F2): Gescannte Seiten liegen nur im Zwischenordner. Ist der Import nicht vollständig gelungen
        (Fehler, Abbruch), wird der Ordner nicht gelöscht, sondern nach <Datenordner>/Scans-nicht-importiert verschoben;
        der Auftrag nennt den Ordner (Knopf „Ordner öffnen“). Von dort lassen sich die Seiten erneut importieren."""
        try:
            basis = K.data_dir() / SCAN_RESTE
            basis.mkdir(parents=True, exist_ok=True)
            ziel = basis / time.strftime("Scan %Y-%m-%d %H%M%S")
            k = 2
            while ziel.exists():
                ziel = basis / (time.strftime("Scan %Y-%m-%d %H%M%S") + f"_{k}")
                k += 1
            K._retry(lambda: shutil.move(str(job.cleanup), str(ziel)))
            n = sum(1 for f in ziel.iterdir() if f.is_file())
            job.add([{"status": "hinweis", "name": "Gescannte Seiten", "ordner": "scans", "pfad": str(ziel),
                      "meldung": SP.t('pc.006', n=n, ziel=ziel)}])
            K.log(f"Scan-Import unvollständig – Seiten aufbewahrt in {ziel}")
        except Exception as e:                  # noqa: BLE001 – lieber liegen lassen als löschen
            K.log("Gescannte Seiten konnten nicht aufbewahrt werden – Zwischenordner bleibt liegen", exc=True)
            job.add([{"status": "hinweis", "name": "Gescannte Seiten", "pfad": str(job.cleanup),
                      "meldung": SP.t('pc.007', cleanup=job.cleanup, e=e)}])

    def _run(self, job):
        arch = self.app.archive
        if arch is None:
            job.state = "fehler"
            job.add([{"status": "fehler", "name": job.titel, "meldung": SP.t('pc.008')}])
            return
        if job.cancel:
            job.state = "abgebrochen"
            return
        job.state = "laeuft"
        prog = lambda msg: setattr(job, "aktuell", msg)          # noqa: E731
        canc = lambda: job.cancel                                # noqa: E731
        if job.art == "ocr":
            job.total = len(job.ids)
            for i in job.ids:
                if job.cancel:
                    break
                job.aktuell = f"Texterkennung {i}"
                try:
                    hinweise = []
                    meta = arch.reocr(i, progress=prog, cancel=canc, hinweise=hinweise)
                    r = {"status": "importiert", "name": meta["titel"] or i, "id": i,
                         "ocr": meta["ocr"], "seiten": meta["seiten"]}
                    if hinweise:
                        r["meldung"] = " ".join(hinweise)
                    job.add([r])
                    job.zaehler["ocr"] += 1
                except K.Cancelled:
                    break
                except (K.ArchiveError, K.ImportProblem) as e:
                    job.add([{"status": "fehler", "name": i, "meldung": str(e)}])
                except Exception as e:
                    K.log("reocr fehlgeschlagen", exc=True)
                    job.add([{"status": "fehler", "name": i, "meldung": SP.t('bl.err.unerwartet', e=str(e))}])
                job.done += 1
        elif job.art == "pdfa":
            job.total = len(job.ids)
            for i in job.ids:
                if job.cancel:
                    break
                job.aktuell = f"PDF/A {i}"
                try:
                    r = arch.pdfa_dokument(i, progress=prog, cancel=canc)
                    meta = r["meta"]
                    if r.get("schon"):
                        job.add([{"status": "uebersprungen", "name": meta.get("titel") or i, "id": i,
                                  "meldung": SP.t('bl.pdfa.schon')}])
                    elif r.get("uebersprungen"):
                        job.add([{"status": "uebersprungen", "name": meta.get("titel") or i, "id": i,
                                  "meldung": r["uebersprungen"]}])
                    else:
                        job.add([{"status": "importiert", "name": meta.get("titel") or i, "id": i,
                                  "meldung": f"PDF/A-{K.PDFA_STUFE} ({r['vorher'] // 1024} → {r['nachher'] // 1024} KB)"}])
                except K.Cancelled:
                    break
                except (K.ArchiveError, K.ImportProblem) as e:
                    job.add([{"status": "fehler", "name": i, "meldung": str(e)}])
                except Exception as e:
                    K.log("PDF/A fehlgeschlagen", exc=True)
                    job.add([{"status": "fehler", "name": i, "meldung": SP.t('bl.err.unerwartet', e=str(e))}])
                job.done += 1
        else:
            items = list(job.items)
            skipped = []
            bo = self.app.bild_opts()
            nimg = sum(1 for it in items if Path(it["name"]).suffix.lower() in K.SUPPORTED_IMAGE_EXT)
            filtern = (job.art in ("ordner", "eingang") or (job.art == "upload" and nimg >= 4)) \
                and not job.opts.get("zusammenfassen")
            if filtern and nimg and (bo["varianten"] or bo["min_px"]):
                job.aktuell = SP.t('pc.009')
                try:
                    items, skipped = arch.filter_bilder(items, varianten=bo["varianten"], min_px=bo["min_px"],
                                                        progress=prog, cancel=canc)
                except K.Cancelled:
                    job.state = "abgebrochen"
                    return
            vorab = list(job.opts.get("vorab") or []) + [
                {"status": "uebersprungen", "name": it["name"], "meldung": msg} for it, msg in skipped]
            if vorab:
                job.add(vorab)
            if job.art == "eingang" and job.opts.get("verschieben"):
                for it, _msg in skipped:
                    try:
                        K.move_processed(job.opts["basis"], it["path"], "_uebersprungen")
                    except Exception:
                        K.log("Verschieben aus dem Eingang fehlgeschlagen", exc=True)
            units = []
            if job.opts.get("zusammenfassen"):
                imgs = [it for it in items if Path(it["name"]).suffix.lower() in (K.SUPPORTED_IMAGE_EXT | {".pdf"})]
                if len(imgs) >= 2:
                    imgs.sort(key=lambda it: _natural_key(it["name"]))
                    units.append(("merge", imgs))
                    units += [("one", it) for it in items if it not in imgs]
            if not units:
                units = [("one", it) for it in items]
            job.total = len(units)
            for kind, u in units:
                if job.cancel:
                    break
                if kind == "merge":
                    gtags = []
                    for x in u:
                        gtags += x.get("tags") or []
                    res = arch.import_images_merged([x["path"] for x in u], [x["name"] for x in u],
                                                    quelle=job.opts.get("quelle", "Foto"),
                                                    progress=prog, cancel=canc, tags=gtags,
                                                    quell_pfade=[x.get("quell_pfad") or "" for x in u])
                    group = u
                else:
                    job.aktuell = u["name"]
                    res = arch.import_file(u["path"], quelle=u["quelle"], name=u["name"],
                                           progress=prog, cancel=canc, tags=u.get("tags"),
                                           quell_pfad=u.get("quell_pfad") or None)
                    group = [u]
                job.add(res)
                self._after_unit(job, group, res)
                job.done += 1
        job.aktuell = ""
        job.state = "abgebrochen" if job.cancel else "fertig"

    def _after_unit(self, job, group, res):
        """Eingangsordner: Verarbeitetes wegräumen, damit nichts doppelt läuft."""
        if job.art != "eingang" or not job.opts.get("verschieben"):
            return
        stati = {r.get("status") for r in res}
        if "abgebrochen" in stati:
            return
        sub = "_verarbeitet"
        if "fehler" in stati:
            sub = "_fehler"
        elif stati <= {"duplikat"}:
            sub = "_duplikate"
        for it in group:
            try:
                K.move_processed(job.opts["basis"], it["path"], sub)
            except Exception:
                K.log("Verschieben aus dem Eingang fehlgeschlagen", exc=True)


class InboxWatcher(threading.Thread):
    """Prüft den Eingangsordner (Scanner) und startet Importaufträge."""

    def __init__(self, app, interval=5.0, min_age=5.0):
        super().__init__(daemon=True, name="eingang")
        self.app, self.interval, self.min_age = app, interval, min_age
        self.state = {}
        self.erledigt = {}      # 1.12.0: eingereichte Dateien, die liegen bleiben (Pfad → Größe und Änderungszeit)
        self.fehler = ""
        self.letzte = 0.0
        self.stop_flag = threading.Event()

    def stop(self):
        self.stop_flag.set()

    def zuruecksetzen(self):
        """Beim nächsten Mal alle Dateien neu prüfen (Einstellungen gespeichert, Überwachung aus, Ordnerkonflikt)."""
        self.state.clear()
        self.erledigt.clear()

    def run(self):
        while not self.stop_flag.wait(self.interval):
            try:
                self.tick()
            except Exception:
                K.log("Eingangsprüfung fehlgeschlagen", exc=True)

    def tick(self):
        s = self.app.settings
        if not s["eingang_aktiv"] or not s["eingang_pfad"] or self.app.archive is None:
            self.fehler = ""
            self.zuruecksetzen()
            return
        folder = Path(s["eingang_pfad"])
        self.letzte = time.time()
        konflikt = self.app.ordner_konflikt()          # 0.14.1 (F1): nie Dateien des Dokumentenordners/der Sicherung einlesen
        if konflikt:
            self.fehler = SP.t('pc.010', konflikt=konflikt)
            self.zuruecksetzen()
            return
        if not folder.is_dir():
            self.fehler = SP.t('pc.011', folder=str(folder))
            return
        self.fehler = ""
        if self.app.jobs.pending_art("eingang"):
            return
        ready = K.stable_files(folder, self.state, self.min_age,
                               skip_seitenordner=bool(s["bilder_seitenordner_ueberspringen"]))
        if not s["eingang_verschieben"]:           # 1.12.0: liegen gebliebene Dateien nur einmal einreichen, geänderte erneut
            self.erledigt = {k: sig for k, sig in list(self.erledigt.items()) if k in self.state}
            ready = [p for p in ready if self.erledigt.get(str(p)) != self.state.get(str(p))]
        if not ready:
            return
        ft = bool(s["tags_aus_ordnern"])
        bleibt = not s["eingang_verschieben"]       # wird sie nach dem Import verschoben, ist der Pfad nur vorübergehend
        handy = folder / "handy"                  # 1.11.0: Dateien der Handy-Übergabe haben die Herkunft „Foto“
        items = [{"path": p, "name": p.name, "quelle": "Foto" if handy in p.parents else "Scanner",   # .eml/.msg bekommt die Herkunft „E-Mail“ im Import selbst (_import_eml)
                  "quell_pfad": str(p) if bleibt else "",
                  "tags": K.folder_tags(folder, p) if ft else []} for p in ready]
        job = Job("eingang", SP.t('bl.job.eingang', n=len(items)), items=items,
                  opts={"verschieben": bool(s["eingang_verschieben"]), "basis": str(folder)})
        self.app.jobs.submit(job)
        if not s["eingang_verschieben"]:
            for p in ready:       # nicht in jeder Runde erneut anfassen
                self.erledigt[str(p)] = self.state.get(str(p))


# ────────────────────────────────────────────────────────────────────────────
#  Anwendungszustand
# ────────────────────────────────────────────────────────────────────────────


# 0.6.1: Die EXE bringt ihre Python-Pakete fest eingebaut mit; „pip install“ ändert nur die Python-Installation.
def heif_exe_hinweis():
    return SP.t('pc.013')


class App:
    def __init__(self, settings=None):
        self.settings = settings or K.Settings()
        SP.setze_sprache(SP.sprache_aufloesen(self.settings["sprache"]))   # Entwurf 1.4.0: gilt bis zum Neustart
        self._format_anwenden()
        self.token = secrets.token_urlsafe(24)
        self._startcodes = {}                   # 0.14.3 (Review C4, F3): Einmal-Codes der Startadresse → Ablaufzeit
        self._startcode_lk = threading.Lock()
        self.archive = None
        self.archive_error = ""
        self.archive_aelter = ""                # 0.14.5 (Review C2, F3): Ordner zuletzt mit dieser neueren Version geöffnet
        self.archiv_fehlt = ""                  # 0.14.8: eingestellter Dokumentenordner beim Start nicht gefunden (Pfad)
        self.archiv_kandidaten: list[dict] = []   # 0.15.0: Ordner mit derselben Kennung neben dem nicht gefundenen (umbenannt?)
        self.inhalt = InhaltDienst(self)        # 0.15.0: Inhaltsverzeichnis.html
        self._index_n = 0                       # laufende Index-Aufträge (Abgleich / Neuanlage)
        self._index_fertig = 0                  # 0.14.9: Zähler beendeter Index-Läufe (die Oberfläche lädt die Liste danach neu)
        self._zusatz_cache = None               # 0.14.3: (Zeit, Liste) für zusatz_veraltet
        self._index_lk = threading.Lock()
        self._index_thread = None
        self.index_fehler = ""
        self.ocr = None
        self.port = 0
        self.stage_dir = K.data_dir() / "staging"
        self.stage_dir.mkdir(parents=True, exist_ok=True)
        self.jobs = JobManager(self)
        self.watcher = InboxWatcher(self)
        self.sicherung = SI.Dienst(self)
        self._scan = None                       # 0.10.0: Scan-Dienst, wird beim ersten Gebrauch angelegt
        self._handy = None                      # 1.11.0: Handy-Übergabe (Zuhörer), nur während einer Sitzung
        self._handy_info = {}                   # 1.11.0: Adresse, URL und QR-Code der laufenden Sitzung
        self._handy_dateien = 0                 # 1.11.0: Zahl der abgelegten Dateien nach „Fertig“
        self._handy_messung: dict = {}          # 1.11.0: Dauer der Adresssuche (Protokoll beim Start)
        # 0.14.8 (Windows-Fund 17.11.2026): liegengebliebene Scans früherer Läufe aufbewahren statt löschen, einmal melden
        self.scan_reste = SD.reste_retten(self.stage_dir, K.data_dir() / SCAN_RESTE)
        self.sicherung.fehler_melden = lambda titel, text: self.tray_melden(titel, text, warnung=True, ziel="sicherung")
        self.update = U.Dienst(self)            # 0.5.0: Hinweis auf neue Versionen
        self.last_ping = time.monotonic()
        self.bye_at = None
        self.seen_ping = False
        self.open_angefordert = None        # 0.9.18: Zeitpunkt, zu dem ein Fenster geöffnet werden sollte (noch kein Ping)
        self.handbuch_angefordert = None    # 1.11.3: Zeitpunkt, zu dem das Handbuch geöffnet werden sollte
        self.ziel_wunsch = None             # 0.9.18: {"nr", "ziel"} – ein offenes Fenster soll dorthin wechseln
        self._ziel_nr = 0
        self.quit_flag = threading.Event()
        self.tray = None                        # 0.4.0: Symbol im Infobereich (nur Windows)
        self.tray_hinweis_gezeigt = False       # Hinweis „läuft im Infobereich weiter“ einmal je Sitzung
        self._em_lock = threading.Lock()        # 0.7.0: Meldung nach dem Import aus dem Eingangsordner
        self._em_summe = None                   # gesammelte Zähler seit der letzten Meldung (None = nichts offen)
        self._em_zuletzt = 0.0                  # monotonic: Ende des letzten Eingangsauftrags
        self.sitzungsende = False               # Windows wird heruntergefahren/abgemeldet
        self.beendet = threading.Event()        # main() ist mit dem Aufräumen fertig
        # 0.14.5 (Review C3, F1): Beenden hat begonnen – Überwachung und Update-Dienst stehen, die Schnittstelle nimmt nichts
        # Schreibendes mehr an; danach läuft höchstens noch die Sicherung beim Beenden.
        self.beendet_sich = threading.Event()
        self.aelter_gestartet = None            # 0.14.5 (Review C3, F2): {"version", "zeit"} – ältere Fassung wurde gestartet
        self.autostart_umgestellt = None        # Ergebnis von T.autostart_nachziehen beim Start
        self._pip_lock = threading.Lock()
        self._gs_lock = threading.Lock()
        self.gsinst: dict[str, Any] = {"state": "leer", "aktuell": "", "meldung": "", "ergebnis": None}   # 0.9.0: Ghostscript laden/installieren
        self._cl_lock = threading.Lock()
        self.cleanup = {"state": "leer", "done": 0, "total": 0, "aktuell": "", "meldung": "",
                        "ergebnis": None, "gestartet": None}
        self.quell = {"state": "leer", "done": 0, "total": 0, "aktuell": "", "meldung": "",
                      "ergebnis": None, "gestartet": None}
        self._q_lock = threading.Lock()
        # 1.8.0: „Belege prüfen“ (Prüfsummen der PDF und der Originale) als Hintergrundauftrag
        self.belege = {"state": "leer", "done": 0, "total": 0, "meldung": "", "ergebnis": None, "gestartet": None,
                       "nachtragen": False}
        self._b_lock = threading.Lock()
        self._b_abbruch = threading.Event()
        self.refresh_ocr()
        self.eingang_als_quelle()

    def scan_dienst(self):
        if self._scan is None:
            self._scan = SD.Dienst(self)
        return self._scan

    # Handy-Übergabe (1.11.0) --------------------------------------------
    def handy_voraussetzung(self):
        """Code, warum die Handy-Übergabe jetzt nicht starten kann (None = bereit), und die Heimnetz-Adressen.
        Die Handy-Module werden erst hier geladen, nie bei ausgeschalteter Funktion."""
        st = self.settings
        if not st["handy_aktiv"]:
            return "off", []
        if self.archive is None:
            return "archiv", []
        if not (st["eingang_aktiv"] and str(st["eingang_pfad"] or "").strip()):
            return "eingang", []
        if self.ordner_konflikt():
            return "konflikt", []
        if not Path(st["eingang_pfad"]).is_dir():
            return "ordner", []
        import babierlos_zert as ZE
        if not ZE.verfuegbar():
            return "cryptography", []
        import babierlos_handyserver as HS
        t0 = time.monotonic()
        adressen = HS.lan_adressen_gemerkt()
        self._handy_messung["adressen_s"] = round(time.monotonic() - t0, 2)
        if not adressen:
            return "kein_netz", []
        return None, adressen

    def handy_vorab(self):
        grund, adressen = self.handy_voraussetzung()
        meldung = ""
        if grund == "konflikt":
            meldung = self.ordner_konflikt()
        elif grund:
            meldung = self._handy_fehlertext(grund)
        return {"bereit": grund is None, "grund": grund, "meldung": meldung, "adressen": adressen,
                "minuten": int(self.settings["handy_minuten"])}

    def handy_status(self):
        d = self._handy
        if d is None:
            return {"aktiv": False, "grund": None, "dateien": 0}
        st = d.status()
        st.update({"dateien": self._handy_dateien, "adresse": d.adresse})
        return st

    def _handy_fehlertext(self, grund: str) -> str:
        """Alltagstext zu einem Grund aus handy_voraussetzung(); „cryptography“ nennt den Weg je nach System."""
        if grund == "cryptography" and sys.platform.startswith("linux"):
            grund = "cryptography_deb" if K.ist_systempaket() else "cryptography_lin"
        return SP.t('handy.fehler_' + grund, pfad=str(self.settings["eingang_pfad"]))

    @staticmethod
    def _handy_seite() -> str:
        """Die Seite fürs Handy: Vorlage aus web/handy_seite.html, Texte beider Sprachen eingesetzt (das Handy wählt nach seiner Sprache)."""
        vorlage = (K.resource_dir() / "web" / "handy_seite.html").read_text(encoding="utf-8")
        texte = {c: {k[len("handyseite."):]: v for k, v in SP.lade(c).items() if k.startswith("handyseite.")} for c in ("de", "en")}
        return vorlage.replace("__TEXTE__", json.dumps(texte, ensure_ascii=False).replace("</", "<\\/"), 1)

    def _handy_fertig(self, dateien):
        self._handy_dateien = len(dateien)
        K.log(f"Handy-Übergabe abgeschlossen: {len(dateien)} Datei(en) im Eingangsordner")

    def handy_start(self, adresse=""):
        if self._handy is not None and self._handy.aktiv:
            return self._handy_start_antwort()
        if not isinstance(adresse, str):
            raise K.ArchiveError(SP.t('handy.fehler_adresse'))
        grund, adressen = self.handy_voraussetzung()
        if grund:
            if grund == "konflikt":
                raise K.ArchiveError(self.ordner_konflikt())
            raise K.ArchiveError(self._handy_fehlertext(grund))
        if adresse and adresse not in adressen:
            raise K.ArchiveError(SP.t('handy.fehler_adresse'))
        adresse = adresse or adressen[0]
        import babierlos_handy as HD
        import babierlos_handyserver as HS
        import babierlos_qr as QR
        import babierlos_zert as ZE
        self._handy_dateien = 0
        sitzung = HD.Sitzung(Path(self.settings["eingang_pfad"]) / "handy", dauer_s=int(self.settings["handy_minuten"]) * 60)
        zert = None
        dienst = None
        try:
            t0 = time.monotonic()
            zert = ZE.erzeuge([adresse])
            t1 = time.monotonic()
            dienst = HS.HandyDienst(sitzung, zert, adresse, bei_fertig=self._handy_fertig, seite=self._handy_seite, protokoll=K.log)
            dienst.starten()
            t2 = time.monotonic()
            self._handy_info = {"url": dienst.url(), "qr_svg": QR.svg(dienst.url())}
            m = self._handy_messung
            K.log(f"Handy-Übergabe gestartet: Adressen {m.get('adressen_s', '?')} s, Zertifikat {t1 - t0:.2f} s, "
                  f"Zuhörer {t2 - t1:.2f} s, QR-Code {time.monotonic() - t2:.2f} s")
        except Exception as e:
            if dienst is not None:
                dienst.beenden()
            else:
                if zert is not None:
                    zert.loeschen()
                sitzung.beenden()
            K.log("Handy-Übergabe konnte nicht gestartet werden", exc=True)
            raise K.ArchiveError(SP.t('handy.fehler_start', grund=str(e)))
        self._handy = dienst
        return self._handy_start_antwort()

    def _handy_start_antwort(self):
        st = self.handy_status()
        st.update(self._handy_info)
        return st

    def handy_stop(self):
        if self._handy is not None:
            self._handy.beenden()
        return self.handy_status()

    @property
    def indexing(self):
        return self._index_n > 0

    # Bilder aussortieren / Aufräumen ------------------------------------
    def bild_opts(self):
        st = self.settings
        return {"varianten": bool(st["bilder_varianten_zusammenfassen"]), "min_px": int(st["bilder_min_px"]),
                "seitenordner": bool(st["bilder_seitenordner_ueberspringen"])}

    def cleanup_info(self):
        with self._cl_lock:
            c = dict(self.cleanup)
        return c

    def start_cleanup(self):
        if self.archive is None:
            raise K.ArchiveError(SP.t('pb.000'))
        with self._cl_lock:
            if self.cleanup["state"] == "laeuft":
                return
            self.cleanup = {"state": "laeuft", "done": 0, "total": 0, "aktuell": "Starte …",
                            "meldung": "", "ergebnis": None, "gestartet": time.time()}
        arch, min_px = self.archive, int(self.settings["bilder_min_px"])

        def prog(done, total, text):
            with self._cl_lock:
                self.cleanup.update(done=done, total=total, aktuell=text)

        def work():
            try:
                res = arch.aufraeumen_analyse(min_px=min_px, progress=prog)
                with self._cl_lock:
                    self.cleanup.update(state="fertig", ergebnis=res, aktuell="")
            except Exception as e:
                K.log("Aufräum-Analyse fehlgeschlagen", exc=True)
                with self._cl_lock:
                    self.cleanup.update(state="fehler", meldung=f"{e.__class__.__name__}: {e}", aktuell="")
        threading.Thread(target=work, daemon=True, name="aufraeumen").start()

    # Quelle abgleichen -------------------------------------------------
    def quell_info(self):
        with self._q_lock:
            return dict(self.quell)

    def belege_info(self):
        with self._b_lock:
            return dict(self.belege)

    def start_belege(self, nachtragen=False):
        """1.8.0: Prüft PDF und Originale gegen die gespeicherten Prüfsummen. Nur lesend; `nachtragen` schreibt nur die fehlenden
        Prüfsummen der PDF in die Angaben (nie etwas anderes)."""
        if self.archive is None:
            raise K.ArchiveError(SP.t('pb.001'))
        with self._b_lock:
            if self.belege["state"] == "laeuft":
                return
            self._b_abbruch.clear()
            self.belege = {"state": "laeuft", "done": 0, "total": 0, "meldung": "", "ergebnis": None,
                           "gestartet": time.time(), "nachtragen": bool(nachtragen)}
        arch = self.archive

        def prog(done, total):
            with self._b_lock:
                self.belege.update(done=done, total=total)

        def work():
            try:
                res = arch.belege_pruefen(progress=prog, cancel=self._b_abbruch.is_set, nachtragen=bool(nachtragen))
                with self._b_lock:
                    self.belege.update(state="fertig", ergebnis=res)
            except K.ArchiveError as e:
                with self._b_lock:
                    self.belege.update(state="fehler", meldung=str(e))
            except Exception as e:
                K.log("Belege prüfen fehlgeschlagen", exc=True)
                with self._b_lock:
                    self.belege.update(state="fehler", meldung=f"{e.__class__.__name__}: {e}")
        threading.Thread(target=work, daemon=True, name="belege-pruefen").start()

    def belege_abbrechen(self):
        self._b_abbruch.set()

    def importierte_ordner(self, arch):
        """1.13.0: Abschnitt „Importierte Ordner“ der Seitenleiste – die Liste aus Einstellungen → Import mit Anzahl. Der
        Eingangsordner fehlt, solange kein Dokument auf ihn verweist (verschobene Scans behalten keinen Quellpfad)."""
        ein = K.pfad_schluessel(self.settings["eingang_pfad"])
        return [x for x in arch.ordner_zaehlen(self.settings["quellabgleich_ordner"])
                if x["n"] or K.pfad_schluessel(x["name"]) != ein]

    def quellordner_merken(self, ordner):
        """Importierten Ordner in die Liste des Quellabgleichs aufnehmen (falls nicht schon enthalten)."""
        try:
            liste = K.quell_ordner_liste(self.settings["quellabgleich_ordner"])
            neu = K.quell_ordner_liste(liste + [K.quell_pfad_norm(ordner)])
            if neu != liste:
                self.settings.update({"quellabgleich_ordner": "\n".join(neu)})
        except Exception:
            K.log("Ordner mit bisherigen Dokumenten nicht gemerkt", exc=True)

    def eingang_als_quelle(self):
        """Eingangsordner (Scanner) in die Quellordner-Liste aufnehmen – je Pfad nur einmal, damit ein
        bewusst aus der Liste entfernter Eingangsordner nicht wiederkommt. Verarbeitete Scans liegen
        in dessen Unterordner _verarbeitet und werden beim Abgleich mit gelesen."""
        try:
            ep = str(self.settings["eingang_pfad"] or "").strip()
            if not ep:
                return False
            ep = K.quell_pfad_norm(ep)
            if os.path.normcase(ep) == os.path.normcase(K.quell_pfad_norm(self.settings["quellabgleich_eingang"])):
                return False
            self.quellordner_merken(ep)
            self.settings.update({"quellabgleich_eingang": ep})
            return True
        except Exception:
            K.log("Eingangsordner nicht in die Ordnerliste aufgenommen", exc=True)
            return False

    def start_quellabgleich(self, ordner, alle=True):
        if self.archive is None:
            raise K.ArchiveError(SP.t('pb.001'))
        liste = K.quell_ordner_liste(ordner)
        if not liste:
            raise K.ArchiveError(SP.t('pb.002'))
        for o in liste:
            if not Path(o).is_dir():
                raise K.ArchiveError(SP.t('pb.003', o=o))
        ordner = "\n".join(liste)
        with self._q_lock:
            if self.quell["state"] == "laeuft":
                return
            self.quell = {"state": "laeuft", "done": 0, "total": 0, "aktuell": "Starte …",
                          "meldung": "", "ergebnis": None, "gestartet": time.time()}
        try:
            self.settings.update({"quellabgleich_ordner": ordner, "quellabgleich_alle": bool(alle)})
        except Exception:
            K.log("Ordner mit bisherigen Dokumenten nicht gemerkt", exc=True)
        arch = self.archive

        def prog(done, total, text):
            with self._q_lock:
                self.quell.update(done=done, total=total, aktuell=text)

        def work():
            try:
                res = arch.quellabgleich(liste, alle=bool(alle), progress=prog)
                with self._q_lock:
                    self.quell.update(state="fertig", ergebnis=res, aktuell="")
            except K.ArchiveError as e:
                with self._q_lock:
                    self.quell.update(state="fehler", meldung=str(e), aktuell="")
            except Exception as e:
                K.log("Quellabgleich fehlgeschlagen", exc=True)
                with self._q_lock:
                    self.quell.update(state="fehler", meldung=f"{e.__class__.__name__}: {e}", aktuell="")
        threading.Thread(target=work, daemon=True, name="quellabgleich").start()

    # OCR ---------------------------------------------------------------
    def refresh_ocr(self):
        exe = K.Ocr.find_exe(self.settings["tesseract_pfad"])
        self.ocr = K.Ocr(exe, self.settings["ocr_sprache"]) if exe else None
        if self.archive:
            self.archive.configure(ocr=self.ocr, render_dpi=self.settings["render_dpi"],
                                   tags_auslesen=self.settings["tags_auslesen"],
                                   bild_min_px=self.settings["bilder_min_px"],
                                   posteingang_quellen=self.settings["posteingang_quellen"],
                                   libreoffice_pfad=self.settings["libreoffice_pfad"],
                                   typ_lernen=self.settings["typ_lernen"],
                                   korr_erkennen=self.settings["korr_erkennen"],
                                   felder_vorbelegen=self.settings["felder_vorbelegen"],
                                   gs_pfad=self.settings["gs_pfad"], pdfa_import=self.settings["pdfa_import"],
                                   versionen_max=self.settings["versionen_max"])

    # Archiv ------------------------------------------------------------
    def default_archive_path(self):
        return str(Path.home() / "Babierlos" / "Archiv")

    def load_archive(self, path, sync=True, aelter_bestaetigt=False, ordnersprache=None):
        """Öffnet/legt ein Archiv an. Wirft ArchiveError bei Problemen. `aelter_bestaetigt`: Rückfrage „Ordner zuletzt mit
        einer neueren Version geöffnet“ ist mit Ja beantwortet (0.14.5)."""
        if not path:
            raise K.ArchiveError(SP.t('bl.err.kein_archivordner'))
        try:
            arch = K.Archive(path, aelter_bestaetigt=aelter_bestaetigt, ordnersprache=ordnersprache)
        except OSError as e:
            raise K.ArchiveError(SP.t('pb.004', e=e))
        arch.configure(ocr=self.ocr, render_dpi=self.settings["render_dpi"],
                       tags_auslesen=self.settings["tags_auslesen"],
                       bild_min_px=self.settings["bilder_min_px"],
                       posteingang_quellen=self.settings["posteingang_quellen"],
                       libreoffice_pfad=self.settings["libreoffice_pfad"],
                       typ_lernen=self.settings["typ_lernen"],
                       korr_erkennen=self.settings["korr_erkennen"],
                       felder_vorbelegen=self.settings["felder_vorbelegen"],
                       gs_pfad=self.settings["gs_pfad"], pdfa_import=self.settings["pdfa_import"],
                                   versionen_max=self.settings["versionen_max"])
        alt = self.archive
        if alt is not None and alt is not arch:
            alt.bei_aenderung = None
        self.archive, self.archive_error, self.archive_aelter = arch, "", ""
        self.archiv_fehlt = ""
        self.archiv_kandidaten = []
        self._kennung_merken(arch)
        arch.bei_aenderung = self.inhalt.anstossen          # 0.15.0: Inhaltsverzeichnis.html nach Änderungen
        self.inhalt.anstossen(sofort=True)                  # … und beim Öffnen
        if sync:
            self._index_starten(neu=False)
        return arch

    def _kennung_merken(self, arch):
        """0.15.0: Kennung des Dokumentenordners (konfig/archiv_id.json, legt sie bei Bedarf an) in den Einstellungen dieses
        Rechners merken. Fehlt der Ordner beim nächsten Start, findet umbenannt_suchen ihn daran wieder."""
        try:
            aid = SI.archiv_id(arch.root)
        except (SI.SicherungsFehler, OSError, ValueError) as e:
            K.log(f"Kennung des Dokumentenordners nicht gelesen: {e}")
            return
        if aid and self.settings["archiv_kennung"] != aid:
            try:
                self.settings.update({"archiv_kennung": aid})
            except (OSError, ValueError) as e:
                K.log(f"Kennung des Dokumentenordners nicht gemerkt: {e}")

    def umbenannt_suchen(self, alt):
        """0.15.0 (Fund D5 (3), 17.11.2026): Fehlt der Dokumentenordner, im Elternordner des alten Pfads nach Ordnern mit
        derselben Kennung suchen (umbenannt). Übergangen werden Sicherungskopien (Ordner „Babierlos-Sicherung“ bzw. mit
        sicherung.json). Rückgabe: Liste {pfad, dokumente, geaendert} – bei einer zurückgespielten Kopie auch mehrere."""
        kennung = self.settings["archiv_kennung"] or str((self.sicherung.letzte or {}).get("archiv_id") or "")
        if not re.fullmatch(r"[0-9a-f]{32}", kennung):
            return []
        try:
            alt_p = Path(str(alt).strip().strip('"'))
            eltern = alt_p.parent
            if eltern == alt_p or not eltern.is_dir():
                return []
            eintraege = []
            with os.scandir(eltern) as it:
                for n, e in enumerate(it):
                    if n >= UMBENANNT_MAX:
                        break
                    eintraege.append(e)
        except OSError:
            return []
        out = []
        for e in eintraege:
            try:
                if not e.is_dir(follow_symlinks=False):
                    continue
                d = Path(e.path)
                if d.name.casefold() == SI.ORDNER_NAME.casefold() or (d / SI.MANIFEST).exists():
                    continue
                if not (d / "konfig" / "einstellungen.json").is_file():
                    continue
                with open(d / "konfig" / "archiv_id.json", encoding="utf-8") as f:
                    daten = json.loads(f.read(4096))
                if not isinstance(daten, dict) or daten.get("id") != kennung:
                    continue
                dok = d / "dokumente"
                n_dok = sum(1 for x in dok.rglob("*.json") if not x.name.lower().endswith(K.LOESCHMARKE_ENDUNG)) if dok.is_dir() else 0
                zeiten = [dok.stat().st_mtime] + [j.stat().st_mtime for j in dok.iterdir() if j.is_dir()] if dok.is_dir() else []
                out.append({"pfad": str(d), "dokumente": n_dok,
                            "geaendert": SP.datum_zeit_anzeige(datetime.datetime.fromtimestamp(max(zeiten))) if zeiten else ""})
            except (OSError, ValueError):
                continue
        out.sort(key=lambda x: str(x["pfad"]).casefold())
        return out

    def _index_starten(self, neu, warte_auf=None):
        """Startet Abgleich (neu=False) oder Neuanlage der Index-Datei (neu=True) im Hintergrund."""
        with self._index_lk:
            self._index_n += 1
        t = threading.Thread(target=self._index_lauf, args=(self.archive, neu, warte_auf), daemon=True,
                             name="index-neu" if neu else "index")
        self._index_thread = t
        t.start()

    def _index_lauf(self, arch, neu, warte_auf):
        try:
            self.index_fehler = ""
            if warte_auf is not None and warte_auf.is_alive():
                warte_auf.join(K.INDEX_TIMEOUT_S + 20)        # der abgebrochene Lauf soll zuerst enden
            if neu:
                arch.index_loeschen()
            arch.sync_index(full=bool(neu))
            arch.lernen_vorbereiten()                        # 1.14.0: nur bei großen Beständen, in eigenen Fäden
        except K.IndexAbgebrochen:
            pass
        except K.ArchiveError as e:
            self.index_fehler = str(e)
            K.log(f"Index-Abgleich fehlgeschlagen: {e}")
        except Exception as e:
            self.index_fehler = f"{e.__class__.__name__}: {e}"
            K.log("Index-Abgleich fehlgeschlagen", exc=True)
        finally:
            with self._index_lk:
                self._index_n -= 1
                self._index_fertig += 1

    def index_neu_anlegen(self):
        """„Index neu anlegen“: laufenden Abgleich abbrechen, Index-Datei löschen, aus den JSON-Dateien neu
        aufbauen (Hintergrund, Fortschritt über /api/state)."""
        if self.archive is None:
            raise K.ArchiveError(SP.t('pb.005'))
        alt = self._index_thread
        self.archive.abbrechen()
        self._index_starten(neu=True, warte_auf=alt)

    def startup(self, anlegen=False):
        """Öffnet den eingestellten Dokumentenordner. 0.14.8: Fehlt er (verschoben, umbenannt, Laufwerk nicht da), wird er
        nicht mehr still neu und leer angelegt (bis 0.14.7), sondern die Oberfläche fragt nach dem neuen Ort.
        `anlegen=True` nur, wenn der Ordner ausdrücklich angegeben wurde (Befehlszeile --archiv)."""
        p = self.settings["archiv_pfad"]
        if not p:
            return
        if not anlegen and not self._ordner_da(p):
            self.archiv_fehlt = str(p)
            self.archive_error = archiv_fehlt_meldung(p)
            self.archiv_kandidaten = self.umbenannt_suchen(p)       # 0.15.0: umbenannt? gleiche Kennung daneben suchen
            K.log(f"Dokumentenordner nicht gefunden: {p} – nichts angelegt, Rückfrage in der Oberfläche"
                  + (f"; mit gleicher Kennung gefunden: {', '.join(k['pfad'] for k in self.archiv_kandidaten)}"
                     if self.archiv_kandidaten else ""))
            return
        try:
            self.load_archive(p)
        except K.OrdnerVonNeuererVersion as e:
            self.archive_error, self.archive_aelter = str(e), e.version
            K.log(f"Dokumentenordner nicht geöffnet: zuletzt mit Version {e.version} benutzt – Rückfrage in der Oberfläche")
        except K.ArchiveError as e:
            self.archive_error = str(e)

    # Zustand für die Oberfläche ---------------------------------------------
    def ocr_info(self):
        if not self.ocr:
            return {"verfuegbar": False, "exe": "", "version": "", "sprache": "", "sprachen": [],
                    "hinweis": SP.t('pc.015')}
        lang = self.ocr.pick_lang()
        have = sorted(self.ocr.langs())
        hint = ""
        if not lang:
            hint = SP.t('pc.016')
        elif "deu" in self.settings["ocr_sprache"] and "deu" not in have:
            hint = SP.t('pc.017')
        return {"verfuegbar": bool(lang), "exe": self.ocr.exe, "version": self.ocr.version(),
                "sprache": lang or "", "sprachen": have, "hinweis": hint}

    def office_info(self):
        exe = K.find_libreoffice(self.settings["libreoffice_pfad"])
        v = K.lo_version(exe) if exe else None             # 0.14.3 (Review C4, F4)
        return {"verfuegbar": bool(exe), "exe": exe or "", "link": K.LINK_LIBREOFFICE_SEITE,
                "endungen": sorted(K.OFFICE_EXT), "version": v or "", "zu_alt": K.lo_zu_alt(v),
                "mindest": K.lo_mindest_text(v)}

    def zusatz_veraltet(self, neu=False):
        """0.14.3 (Review C4, F4): Zusatzprogramme mit veralteter Fassung – für den ruhigen Hinweis in der Oberfläche.
        Zwischengespeichert (10 Minuten), weil /api/state oft abgefragt wird; neu=True nach „Jetzt prüfen“."""
        jetzt = time.monotonic()
        alt = self._zusatz_cache
        if not neu and alt and jetzt - alt[0] < 600:
            return alt[1]
        liste = []
        try:
            lo = self.office_info()
            if lo.get("verfuegbar") and lo.get("zu_alt"):
                liste.append({"id": "libreoffice", "name": "LibreOffice", "version": lo.get("version", "")})
            oc = self.ocr_info()
            if oc.get("version") and K.tess_zu_alt(oc.get("version")):
                liste.append({"id": "tesseract", "name": "Tesseract", "version": K.tess_fassung(oc.get("version"))})
            gi = self.ghostscript_info()
            if gi.get("verfuegbar") and gi.get("zu_alt"):
                liste.append({"id": "ghostscript", "name": "Ghostscript", "version": gi.get("version", "")})
        except Exception:                                   # noqa: BLE001 – ein Hinweis darf nie den Zustand verhindern
            K.log("Prüfung der Zusatzprogramme fehlgeschlagen", exc=True)
        self._zusatz_cache = (jetzt, liste)
        return liste

    def ghostscript_info(self):
        gs = K.find_ghostscript(self.settings["gs_pfad"])
        v = K.gs_version(gs) if gs else None
        zu_alt = K.gs_zu_alt(v, gs)
        # 0.9.9: „gesperrt“ = PDF/A ist jetzt nicht möglich (fehlt oder zu alt); „erklaerung“ ist der eine Text dazu (Oberfläche,
        # Meldungen und Sperre im Kern benutzen denselben Wortlaut)
        erklaerung = K.gs_zu_alt_text(v, mit_weg=False) if zu_alt else ("" if gs else gs_fehlt_text())
        return {"verfuegbar": bool(gs), "exe": gs or "", "version": v or "", "zu_alt": zu_alt,
                "gesperrt": (not gs) or zu_alt, "erklaerung": erklaerung,
                "mindest": K.GS_MINDEST, "link": K.LINK_GHOSTSCRIPT_SEITE, "stufe": K.PDFA_STUFE,
                "installierbar": os.name == "nt", "install": dict(self.gsinst)}

    def gs_install_starten(self, zustimmung):
        """Ghostscript laden und installieren – nur mit ausdrücklicher Zustimmung, nur unter Windows, einer zur Zeit."""
        if zustimmung is not True:
            raise K.ArchiveError(SP.t('pb.006'))
        erg = self.gsinst.get("ergebnis")
        gestartet = erg.get("datei") if isinstance(erg, dict) and self.gsinst.get("state") == "fertig" else ""
        if gestartet and GI.installer_laeuft(gestartet):        # 0.9.8: nicht ein zweites Mal laden, solange das Setup offen ist
            raise K.ArchiveError(SP.t('pb.007'))
        if os.name != "nt":
            raise K.ArchiveError(SP.t('pb.008'))
        if K.find_ghostscript(self.settings["gs_pfad"]) and not K.gs_zu_alt(
                K.gs_version(K.find_ghostscript(self.settings["gs_pfad"])), K.find_ghostscript(self.settings["gs_pfad"])):
            raise K.ArchiveError(SP.t('pb.009'))
        if not self._gs_lock.acquire(blocking=False):
            raise K.ArchiveError(SP.t('pb.010'))
        self.gsinst = {"state": "laeuft", "aktuell": "Wird vorbereitet", "meldung": "", "ergebnis": None}

        def lauf():
            try:
                def prog(t):
                    self.gsinst["aktuell"] = t
                r = GI.ablauf(K.data_dir() / "download", progress=prog)
                self.gsinst.update(state="fertig", aktuell="", ergebnis=r,
                                   meldung=SP.t('pc.018', version=r['version']))
                K.log(f"Ghostscript-Installer gestartet: {r['datei']} sha256={r['sha256']} signiert von {r['herausgeber']}")
            except GI.GsInstallFehler as e:
                self.gsinst.update(state="fehler", aktuell="", meldung=str(e))
                K.log(f"Ghostscript-Installation fehlgeschlagen: {e}")
            except Exception as e:
                K.log("Ghostscript-Installation abgestürzt", exc=True)
                self.gsinst.update(state="fehler", aktuell="", meldung=SP.t('bl.err.unerwartet', e=str(e)))
            finally:
                self._gs_lock.release()
        threading.Thread(target=lauf, daemon=True, name="gsinstall").start()
        return {"ok": True}

    def state(self):
        s = {"app": K.APP_NAME, "version": VERSION, "version_label": K.VERSION_LABEL, "autor": SP.t('autor.text'),
             "copyright_jahr": K.COPYRIGHT_YEAR, "lizenz": K.LICENSE_NAME, "lizenz_url": K.LICENSE_URL, "haftung": SP.t('kn.haftung'),
             "selbstbeschreibung": SP.t('kn.selbstbeschreibung'),
             "konfiguriert": self.archive is not None, "archiv_fehler": self.archive_error,
             "beendet_sich": self.beendet_sich.is_set(),            # 0.14.5 (Review C3, F1)
             "aelter_gestartet": self.aelter_gestartet,             # 0.14.5 (Review C3, F2)
             "autostart_vorlaeufig": bool((self.autostart_umgestellt or {}).get("vorlaeufig")),   # 0.14.5 (C3, F4)
             "scan_reste": list(self.scan_reste),                    # 0.14.8: beim Start aufbewahrte Scans
             "scans": self._scan.hintergrund_liste() if self._scan else [],   # 0.14.8: Scans mit geschlossenem Fenster
             "archiv_aelter": self.archive_aelter,                  # 0.14.5 (Review C2, F3)
             "sprache": SP.aktive_sprache(),                        # Entwurf 1.4.0: Sprache der Oberfläche (aufgelöst)
             "format": SP.aktives_format(),                         # 1.6.0: Datums- und Zahlenformat (aufgelöst: de, en-GB, en-US)
             "waehrung": SP.aktive_waehrung(),                      # 1.6.0: Standardwährung (ISO-Code)
             "ordnersprache": getattr(self.archive, "ordnersprache", "de"),   # Entwurf 1.4.0: Sprache des Dokumentenordners (nur lesen)
             "plattform": "windows" if os.name == "nt" else "linux",   # Linux-Entwurf: Beispieltexte der Oberfläche
             "deb": K.ist_systempaket(),                          # 1.12.0: Texte der Paket-Fassung
             "archiv_fehlt": self.archiv_fehlt,                     # 0.14.8: Dokumentenordner beim Start nicht gefunden
             "archiv_kandidaten": list(self.archiv_kandidaten),     # 0.15.0: gleiche Kennung daneben (umbenannt?)
             "scan_reste_ordner": self.scan_reste_info(),           # 0.15.0: dauerhafter Hinweis auf nicht übernommene Scans
             "inhaltsverzeichnis": dict(self.inhalt.letzte),        # 0.15.0
             "konfig_meldungen": list(self.archive.konfig_meldungen) if self.archive else [],   # 0.14.5 (C2, F2)
             "zusatz_veraltet": self.zusatz_veraltet(),             # 0.14.3 (Review C4, F4)
             "ziel_wunsch": self.ziel_wunsch,
             "archiv_pfad": str(self.archive.root) if self.archive else self.settings["archiv_pfad"],
             "standard_archiv": self.default_archive_path(),
             "einstellungen": dict(self.settings.data), "ocr": self.ocr_info(), "office": self.office_info(),
             "ghostscript": self.ghostscript_info(), "indexiert_gerade": self.indexing, "index_fertig": self._index_fertig, "jobs": self.jobs.list(),
             "index": self.archive.index_info() if self.archive else None, "index_fehler": self.index_fehler,
             "wiederhergestellt": list(self.archive.wiederhergestellt) if self.archive else [],
             "angeglichen": list(self.archive.angeglichen) if self.archive else [],
             "browser_start": self.browser_start_info(),
             "sicherung": self.sicherung.info(),
             "update": self.update.info(),
             "programm": self.programm_info(),
             "eingang": {"aktiv": bool(self.settings["eingang_aktiv"]),
                         "pfad": self.settings["eingang_pfad"], "fehler": self.watcher.fehler,
                         "letzte_pruefung": self.watcher.letzte}}
        if self.archive:
            s["stats"] = self.archive.stats()
            s["rueckgaengig"] = self.archive.rueckgaengig_info()
            s["warnungen"] = list(self.archive.warnings)
        return s

    def scan_reste_info(self):
        """0.15.0 (Windows-Fund 17.11.2026: Hinweis verschwand nach 34 s): Was liegt jetzt in „Scans-nicht-importiert“? Wird bei
        jeder Abfrage neu bestimmt – löscht der Nutzer den Ordner (oder leert ihn), verschwindet der Hinweis von selbst.
        Rückgabe: ordner, da, anzahl (Scan-Ordner), seiten (Bilder), signatur (für „Ausblenden“), ausgeblendet."""
        basis = K.data_dir() / SCAN_RESTE
        scans, seiten, namen = 0, 0, []
        try:
            if basis.is_dir():
                for n, e in enumerate(sorted(basis.iterdir())):
                    if n >= 500:
                        break
                    if e.is_dir():
                        bilder = [f for f in e.iterdir() if f.is_file() and f.suffix.lower() in SCAN_RESTE_BILDER]
                        if not bilder and not any(e.iterdir()):
                            continue
                        scans += 1
                        seiten += len(bilder)
                        namen.append(f"{e.name}/{len(bilder)}")
                    elif e.is_file() and e.suffix.lower() in SCAN_RESTE_BILDER:     # lose Seite direkt im Ordner
                        seiten += 1
                        namen.append(e.name)
        except OSError:
            pass
        da = bool(namen)
        sig = hashlib.sha256("\n".join(namen).encode("utf-8")).hexdigest()[:32] if da else ""
        teile = scan_reste_satz(scans, seiten) if da else {"kurz": "", "verb": "", "nicht_geloescht": ""}     # 0.15.1: richtig gebeugt
        return {"ordner": str(basis), "da": da, "anzahl": scans, "seiten": seiten, "signatur": sig,
                "ausgeblendet": bool(da and self.settings["scan_reste_ausgeblendet"] == sig), **teile}

    def scan_reste_ausblenden(self, signatur):
        """0.15.0: „Ausblenden“ am Hinweis – gilt nur für den jetzigen Inhalt; kommen neue Scans dazu, erscheint er wieder."""
        info = self.scan_reste_info()
        if not info["da"] or signatur != info["signatur"]:
            raise K.ArchiveError(SP.t('pb.011'))
        self.settings.update({"scan_reste_ausgeblendet": signatur})
        return {"ok": True}

    def tessdata_dir(self):
        """Ordner der Tesseract-Sprachdateien (neben der gefundenen tesseract.exe) oder None."""
        if not self.ocr:
            return None
        d = Path(self.ocr.exe).resolve().parent / "tessdata"
        return d if d.is_dir() else None

    def komponenten(self, mods, ocr, pakete=None):
        """Benötigte Programme/Pakete mit Status und Download-Links (für Systemprüfung/Einrichtung)."""
        def link(text, url, direkt=False):
            return {"text": text, "url": url, "direkt": direkt}
        out = []
        lin, deb = K.ist_linux(), K.ist_systempaket()       # 1.12.0: unter Linux keine Windows-Installer und -Downloads
        def nur_win(*links):
            return [] if lin else list(links)
        if not getattr(sys, "frozen", False):
            out.append({"id": "python", "name": SP.t('pd.python_name'), "status": "ok",
                        "detail": sys.version.split()[0], "pflicht": True,
                        "zweck": SP.t('pc.019_lin' if lin else 'pc.019'),
                        "links": nur_win(link(SP.t('pd.python_dl'), K.LINK_PYTHON))})
        deu_ok = "deu" in (ocr.get("sprachen") or [])
        tess_txt = SP.t('pc.020_deb' if deb else 'pc.020_lin' if lin else 'pc.020')
        tess_alt = bool(self.ocr) and K.tess_zu_alt(ocr.get("version"))     # 0.14.3 (Review C4, F4)
        if tess_alt:
            tess_txt = SP.t('pc.021_lin' if lin else 'pc.021')
        out.append({"id": "tesseract", "name": SP.t('pd.tess_name'),
                    "status": ("veraltet" if tess_alt else "ok") if self.ocr else "fehlt", "pflicht": False,
                    "detail": ((ocr.get("version") or "") + (SP.t('pd.tess_empfohlen', v=K.TESS_MINDEST) if tess_alt else ""))
                    if self.ocr else SP.t('pc.022'),
                    "zweck": SP.t('pc.023'),
                    "anleitung": tess_txt,
                    "links": nur_win(link(SP.t('pd.tess_installer'), K.LINK_TESSERACT_EXE, True),
                                     link(SP.t('pd.tess_seite'), K.LINK_TESSERACT_SEITE))})
        td = self.tessdata_dir()
        out.append({"id": "deu", "name": SP.t('pd.deu_name'),
                    "status": "ok" if deu_ok else "fehlt", "pflicht": False,
                    "detail": SP.t('pd.vorhanden') if deu_ok else (SP.t('pd.fehlt') if self.ocr else SP.t('pd.erst_nach_tess')),
                    "zweck": SP.t('pc.024'),
                    "anleitung": (SP.t('pd.deu_anleitung_lin') if lin else
                                  SP.t('pd.deu_anleitung') + (SP.t('pd.ordner_mit', ordner=td) if td else "")),
                    "ordner": "tessdata" if td else "",
                    "links": nur_win(link(SP.t('pd.deu_dl'), K.LINK_DEU_DATEI, True),
                                     link(SP.t('pd.deu_seite'), K.LINK_DEU_SEITE))})
        lo = self.office_info()
        lo_alt = bool(lo["verfuegbar"] and lo.get("zu_alt"))                  # 0.14.3 (Review C4, F4)
        lo_anl = SP.t('pc.026_lin' if lin else 'pc.026')
        if lo_alt:
            lo_anl = SP.t('pc.027_lin' if lin else 'pc.027')
        out.append({"id": "libreoffice", "name": SP.t('pd.lo_name'),
                    "status": ("veraltet" if lo_alt else "ok") if lo["verfuegbar"] else "optional", "pflicht": False,
                    "detail": ((lo["exe"] + (SP.t('pd.version_mit', v=lo['version']) if lo.get("version") else ""))
                               + (SP.t('pd.mindest_noetig', v=K.lo_mindest_text(lo.get('version'))) if lo_alt else ""))
                    if lo["verfuegbar"] else SP.t('pc.028'),
                    "zweck": (SP.t('pc.029')),
                    "anleitung": lo_anl,
                    "links": nur_win(link(SP.t('pd.lo_seite'), K.LINK_LIBREOFFICE_SEITE, True))})
        gi = self.ghostscript_info()
        out.append({"id": "ghostscript", "name": SP.t('pd.gs_name'),
                    "status": ("veraltet" if gi["zu_alt"] else "ok") if gi["verfuegbar"] else "optional", "pflicht": False,
                    "detail": ((gi["exe"] + (SP.t('pd.version_mit', v=gi["version"]) if gi["version"] else ""))
                               + (SP.t('pd.mindest_noetig', v=gi['mindest']) if gi["zu_alt"] else ""))
                    if gi["verfuegbar"] else SP.t('pc.030'),
                    "zweck": (SP.t('pc.031')),
                    "anleitung": SP.t('pc.032_lin' if lin else 'pc.032'),
                    "installierbar_gs": gi["installierbar"] and (not gi["verfuegbar"] or gi["zu_alt"]),
                    "links": nur_win(link(SP.t('pd.gs_seite'), K.LINK_GHOSTSCRIPT_SEITE, True))})
        for label, key, mod, pflicht, zweck in (
                ("Pillow", "Pillow", "Pillow", True, SP.t('pc.033')),
                ("pypdfium2", "pypdfium2", "pypdfium2", True, SP.t('pd.pdfium_zweck')),
                ("pypdf", "pypdf", "pypdf", True, SP.t('pd.pypdf_zweck')),
                ("pi-heif", "pi-heif", "pi-heif", False, SP.t('pd.heif_zweck'))):
            ok = bool(mods.get(key))
            pk = next((x for x in (pakete or []) if x["name"] == key), None)
            alt = bool(ok and pk and pk["status"] == "veraltet")
            mindest = K.PAKET_MINDEST.get(key)
            exe = bool(getattr(sys, "frozen", False))
            pip_aufruf = "py -m pip" if os.name == "nt" else f'"{sys.executable}" -m pip'     # 1.4.0: unter Linux gibt es „py“ nicht
            anleitung = ""
            if exe and not ok:                       # 0.6.1: pip wirkt nicht auf die EXE – klar sagen, was stattdessen hilft
                anleitung = (heif_exe_hinweis() if key == "pi-heif" else
                             SP.t('pc.034', label=label))
            if deb and (not ok or alt):
                anleitung = SP.t('pd.paket_deb')
            out.append({"id": mod.lower(), "name": label + ("" if pflicht else " (optional)"),
                        "status": "veraltet" if alt else ("ok" if ok else ("fehlt" if pflicht else "optional")),
                        "detail": (SP.t('pc.035', installiert=pk['installiert'], mindest=mindest) if alt
                                   else mods.get(key) or SP.t('pc.036')), "pflicht": pflicht,
                        "zweck": zweck, "anleitung": anleitung,
                        "befehl": "" if (exe or deb) else (f'{pip_aufruf} install --upgrade "{mod}>={mindest}"' if mindest
                                                  else f"{pip_aufruf} install {mod}"),
                        "installierbar": not exe and not deb and mod.lower() in self.PIP_PAKETE,
                        "links": [] if deb else [link(SP.t('pd.pypi'), K.LINK_PYPI.format(mod))]})
        return out

    PIP_PAKETE = {"pillow": "Pillow", "pypdfium2": "pypdfium2", "pypdf": "pypdf", "pi-heif": "pi-heif"}

    def install_package(self, komp_id):
        """Installiert ein Python-Paket aus der festen Liste per pip (nur Python-Version, nicht die EXE)."""
        pkg = self.PIP_PAKETE.get(str(komp_id))
        if not pkg:
            raise K.ArchiveError("Unbekanntes Paket.")
        if getattr(sys, "frozen", False):
            raise K.ArchiveError(SP.t('pb.012'))
        if K.ist_systempaket():                             # 1.12.0: nie mit pip am System-Python vorbei an der Paketverwaltung
            raise K.ArchiveError(SP.t('pb.012_deb'))
        if not self._pip_lock.acquire(blocking=False):
            raise K.ArchiveError(SP.t('pb.013'))
        try:
            exe = Path(sys.executable)
            if exe.name.lower() == "pythonw.exe" and (exe.parent / "python.exe").is_file():
                exe = exe.parent / "python.exe"
            mindest = K.PAKET_MINDEST.get(pkg)
            ziel = f"{pkg}>={mindest}" if mindest else pkg     # 0.3.0: bringt auch veraltete Pakete auf den Mindeststand
            base = [str(exe), "-m", "pip", "install", "--upgrade", "--disable-pip-version-check", "--no-input", ziel]
            out = ""
            for extra in ([], ["--user"]):
                cmd = base[:-1] + extra + base[-1:]
                try:
                    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                       timeout=600, **K._subprocess_kwargs())
                except subprocess.TimeoutExpired:
                    raise K.ArchiveError(SP.t('pb.014'))
                except OSError as e:
                    raise K.ArchiveError(SP.t('pb.015', e=e))
                out = ((r.stdout or "") + "\n" + (r.stderr or "")).strip()
                if r.returncode == 0:
                    import importlib
                    importlib.invalidate_caches()
                    K.log(f"Paket {pkg} installiert")
                    return {"ok": True, "paket": pkg, "ausgabe": out[-1500:],
                            "neustart": pkg != "pi-heif"}
                low = out.lower()
                if extra or not ("errno 13" in low or "permission" in low or "zugriff" in low or "denied" in low):
                    break
            K.log(f"Installation von {pkg} fehlgeschlagen: {out[-500:]}")
            return {"ok": False, "paket": pkg, "ausgabe": out[-1500:], "neustart": False}
        finally:
            self._pip_lock.release()

    def startcode(self):
        """0.14.3 (Review C4, F3): Einmal-Code für die Startadresse. Er gilt einmal und STARTCODE_S Sekunden; danach meldet
        sich der Browser über das Cookie an. So steht der Sitzungsschlüssel nicht mehr im Browserverlauf."""
        code = secrets.token_urlsafe(18)
        jetzt = time.monotonic()
        with self._startcode_lk:
            self._startcodes = {c: t for c, t in self._startcodes.items() if t > jetzt}
            self._startcodes[code] = jetzt + STARTCODE_S
        return code

    def startcode_einloesen(self, code):
        jetzt = time.monotonic()
        with self._startcode_lk:
            ablauf = self._startcodes.pop(str(code or ""), None)
        return ablauf is not None and ablauf > jetzt

    def start_url(self, ziel=None):
        return oeffnen_url(f"http://127.0.0.1:{self.port}/?t={self.startcode()}", ziel)

    def start_url_handbuch(self):
        """1.4.0: Handbuch-Adresse mit Einmal-Code. Ein nacktes /handbuch scheitert mit „Nicht angemeldet“, sobald der Browser
        nicht das Programmfenster-Profil ist (Debian: Firefox als Standard, Programmfenster in Chromium mit eigenem Profil)."""
        return f"http://127.0.0.1:{self.port}/?t={self.startcode()}&ziel=handbuch"

    def browser_start_info(self):
        """Letzter Browserstart; der Hinweis entfällt, sobald die Browser-Einstellung danach geändert wurde."""
        info = dict(LETZTER_START)
        if info.get("gewaehlt") != self.settings["browser"]:
            info["hinweis"] = ""
        return info

    def open_extern(self, doc_id, was, nr=0):
        """Öffnet die PDF oder ein Original im Standardprogramm von Windows (nur Dateien dieses Archivs,
        nur bekannte Dateitypen)."""
        a = self.archive
        if a is None:
            raise K.ArchiveError(SP.t('pb.016'))
        origs = []
        if was == "pdf":
            p = a.pdf_path(doc_id)
        elif was == "original":
            origs = a.original_paths(doc_id)
            if not 0 <= nr < len(origs) or not origs[nr][1].exists():
                raise K.NotFound(SP.t('pb.017'))
            p = origs[nr][1]
        else:
            raise K.ArchiveError("Unbekannte Angabe.")
        if p.suffix.lower() not in K.SUPPORTED_EXT:
            raise K.ArchiveError(SP.t('pb.018'))
        if not PL.oeffnen_moeglich():
            raise K.ArchiveError(SP.t('pb.019', p=str(p)))
        anzeige = origs[nr][0] if was == "original" and origs[nr][0] else p.name
        kopie = self._markierte_kopie(p, anzeige)
        markiert = internet_markierung(kopie)
        if not markiert:
            K.log(f"Markierung „aus dem Internet“ ließ sich nicht setzen: {kopie}")
        try:
            PL.oeffnen(kopie)               # Kopie einer Datei aus dem eigenen Archiv, Typ geprüft
        except OSError as e:
            raise K.ArchiveError(SP.t('pb.020', e=e))
        return {"ok": True, "datei": kopie.name, "markiert": markiert}

    def original_zeigen(self, doc_id, nr=0):
        """1.2.0 (Wunsch Nutzer 04.12.2026): zeigt die Originaldatei eines Dokuments im Explorer – im richtigen Jahresordner, die Datei
        markiert (`explorer.exe /select,<Datei>`). Der Pfad kommt aus den Metadaten des Dokuments (nur Dateien dieses Archivs), nie aus der Anfrage."""
        a = self.archive
        if a is None:
            raise K.ArchiveError(SP.t('pb.021'))
        origs = a.original_paths(doc_id)
        if not 0 <= nr < len(origs) or not origs[nr][1].is_file():
            raise K.NotFound(SP.t('pb.022'))
        p = origs[nr][1]
        if sys.platform != "win32":
            # Linux: der Ordner des Originals wird geöffnet (ohne Markierung der Datei, das kennt xdg-open nicht)
            if not PL.oeffnen_moeglich():
                raise K.ArchiveError(SP.t('pb.023', p=str(p)))
            try:
                PL.oeffnen(p.parent)
            except OSError as e:
                raise K.ArchiveError(SP.t('pb.024', e=e)) from e
            return {"ok": True, "datei": p.name, "ordner": str(p.parent)}
        s = str(p)
        if '"' in s or not p.is_absolute():
            raise K.ArchiveError(SP.t('pb.025', s=s))
        exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "explorer.exe")
        try:
            subprocess.Popen(f'"{exe}" /select,"{s}"')       # nosec B603 (fester Pfad zu explorer.exe, Datei aus dem eigenen Archiv)
        except OSError as e:
            raise K.ArchiveError(SP.t('pb.026', e=e)) from e
        return {"ok": True, "datei": p.name, "ordner": str(p.parent)}

    @staticmethod
    def _markierte_kopie(quelle, anzeige):
        """0.14.3 (Review C4, F1): Kopie im Datenordner (Unterordner „Geoeffnet“) statt der Datei im Dokumentenordner.
        Dateien aus E-Mails und Uploads tragen sonst keine Internet-Markierung, und Änderungen im Fremdprogramm würden den
        Beleg im Dokumentenordner verändern. Kopien, die älter als GEOEFFNET_TAGE sind, werden dabei weggeräumt."""
        basis = K.data_dir() / GEOEFFNET
        basis.mkdir(parents=True, exist_ok=True)
        grenze = time.time() - GEOEFFNET_TAGE * 86400
        for alt in basis.iterdir():
            try:
                if alt.is_dir() and alt.stat().st_mtime < grenze:
                    shutil.rmtree(alt, ignore_errors=True)   # noch geöffnete Dateien bleiben einfach liegen
            except OSError:
                pass
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", Path(str(anzeige)).name).strip(" .") or quelle.name
        if Path(name).suffix.lower() != quelle.suffix.lower():
            name += quelle.suffix
        ordner = basis / (time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3))
        ordner.mkdir()
        ziel = ordner / name[:150]
        shutil.copyfile(quelle, ziel)
        return ziel

    @staticmethod
    def programm_info():
        """0.10.23: Läuft das Programm als EXE und in welchem Ordner liegt es? (für die Schrittanleitung beim Update)"""
        exe = bool(getattr(sys, "frozen", False))
        pfad = Path(sys.executable) if exe else Path(__file__).resolve()
        return {"exe": exe, "ordner": str(pfad.parent), "datei": pfad.name, "deb": K.ist_systempaket()}

    @staticmethod
    def downloads_ordner():
        return Path.home() / "Downloads"

    @staticmethod
    def _ordner_neues_fenster(d):
        """0.10.27: Der Explorer von Windows 11 öffnet einen Ordner sonst als Reiter im schon offenen Fenster, oft unbemerkt
        im Hintergrund. `explorer.exe /n,/e,<Pfad>` verlangt ein neues Fenster. True, wenn gestartet; sonst übernimmt os.startfile."""
        p = str(d)
        if sys.platform != "win32" or "," in p or '"' in p or not Path(p).is_absolute():
            return False
        exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "explorer.exe")
        try:
            subprocess.Popen(f'"{exe}" /n,/e,"{p}"')       # nosec B603 (fester Pfad zu explorer.exe, Ordner aus festen Schlüsseln)
        except OSError:
            return False
        return True

    def open_folder(self, was):
        """Öffnet einen bekannten Ordner im Explorer (nur feste Schlüssel, keine freien Pfade)."""
        if was == "tessdata":
            d = self.tessdata_dir()
        elif was == "daten":
            d = K.data_dir()
        elif was == "archiv":
            d = self.archive.root if self.archive else None
        elif was == "update":                    # 0.5.0: eingestellter Update-Ordner
            d = self.settings["update_ordner"] or None
        elif was == "programm":                  # 0.10.23: Ordner der laufenden EXE bzw. der Python-Dateien
            d = self.programm_info()["ordner"]
        elif was == "downloads":                 # 0.10.23: Ordner „Downloads“ (dort landet die geladene EXE meist)
            d = self.downloads_ordner()
        elif was == "originale":                 # 1.2.0: Ordner mit den unveränderten Originaldateien
            d = (self.archive.root / "originale") if self.archive else None
        elif was == "scans":                     # 0.14.1: aufbewahrte Seiten eines gescheiterten Scan-Imports
            d = K.data_dir() / SCAN_RESTE
        else:
            raise K.ArchiveError(SP.t('pb.027'))
        if d is None or not Path(d).is_dir():
            raise K.ArchiveError(SP.t('pb.028'))
        if not PL.oeffnen_moeglich():
            raise K.ArchiveError(SP.t('pb.029', d=str(d)))
        try:
            if not self._ordner_neues_fenster(d):
                PL.oeffnen(d)               # nur feste, eigene Ordner
        except OSError as e:
            raise K.ArchiveError(SP.t('pb.030', e=e))
        return {"ok": True, "ordner": str(d)}

    @staticmethod
    def _inhalt_nach_vorn(ziel):
        """1.13.0: Fenster mit dem Inhaltsverzeichnis nach vorn (KDE, ab 1.13.1 Windows); gesucht wird nach dem Seitentitel."""
        try:
            with open(ziel, "r", encoding="utf-8") as f:
                m = re.search(r"<title>(.*?)</title>", f.read(4000), re.S)
            vorn = bool(m) and T.seite_nach_vorn(html.unescape(m.group(1)).strip())
            K.log(f"Inhaltsverzeichnis: Fenster nach vorn geholt: {vorn}")
        except Exception:                               # noqa: BLE001 – die Seite ist offen, nur der Vordergrund fehlt
            K.log("Inhaltsverzeichnis nach vorn holen fehlgeschlagen", exc=True)

    def inhaltsverzeichnis_oeffnen(self):
        """0.15.1 (Entscheidung Nutzer 17.11.2026 16:50): öffnet Inhaltsverzeichnis.html im Browser des Nutzers. Das Programm startet die
        Datei selbst (1.13.1 auch unter Windows im Browser des Programmfensters, sonst mit dem Standardprogramm) – file://-Links aus der Oberfläche blockiert der Browser. Die Seite wird vorher
        auf den letzten Stand gebracht (fehlt sie, wird sie geschrieben); ohne Fehlermeldung, solange danach eine Datei da ist."""
        a = self.archive
        if a is None:
            raise K.ArchiveError(SP.t('pb.031'))
        ziel = a.root / K.INHALTSVERZEICHNIS
        ergebnis = self.inhalt.jetzt("oeffnen", sperre_s=10.0)
        if ziel.is_symlink() or not ziel.is_file():            # ein Verweis unter diesem Namen wird nie gestartet
            if ergebnis == "belegt":
                raise K.ArchiveError(SP.t('pb.032'))
            grund = self.inhalt.letzte.get("fehler") or "unbekannter Grund"
            raise K.ArchiveError(SP.t('pb.033', inhaltsverzeichnis=K.INHALTSVERZEICHNIS, grund=grund))
        if seite_im_browser(ziel, self.settings["browser"], self.settings["browser_pfad"]):
            threading.Thread(target=self._inhalt_nach_vorn, args=(ziel,), daemon=True, name="inhalt-vorn").start()
            return {"ok": True, "datei": str(ziel), "neu_geschrieben": ergebnis == "geschrieben"}
        if not PL.oeffnen_moeglich():
            raise K.ArchiveError(SP.t('pb.034', ziel=str(ziel)))
        try:
            PL.oeffnen(ziel)                # feste, vom Programm selbst geschriebene Datei im Dokumentenordner
        except OSError as e:
            raise K.ArchiveError(SP.t('pb.035', e=e)) from e
        return {"ok": True, "datei": str(ziel), "neu_geschrieben": ergebnis == "geschrieben"}

    def systemcheck(self):
        info = {"python": sys.version.split()[0], "eingefroren": bool(getattr(sys, "frozen", False)),
                "system": sys.platform, "datenordner": str(K.data_dir()),
                "protokoll": str(K.data_dir() / "babierlos.log")}
        mods = {}
        for name, mod in (("Pillow", "PIL"), ("pypdfium2", "pypdfium2"), ("pypdf", "pypdf"),
                          ("pi-heif", "pi_heif")):
            try:
                m = __import__(mod)
                v = getattr(m, "__version__", None)
                if v is None and mod == "pypdfium2":
                    try:
                        import pypdfium2.version as pv
                        v = str(pv.PYPDFIUM_INFO)
                    except Exception:
                        v = "?"
                mods[name] = str(v or "vorhanden")
            except Exception:
                mods[name] = None
        if not mods.get("pi-heif"):                     # 0.7.2: in der Python-Variante genügt auch pillow-heif
            alt = "pillow_heif"                          # (als Variable, damit PyInstaller es nicht in die EXE zieht)
            try:
                m = __import__(alt)
                mods["pi-heif"] = "pillow-heif " + str(getattr(m, "__version__", "") or "vorhanden")
            except Exception:
                pass
        info["module"] = mods
        info["pakete"] = K.pakete_pruefen()            # 0.3.0: Mindestversionen (Sicherheitslücken in älteren Fassungen)
        import sqlite3
        info["sqlite"] = sqlite3.sqlite_version
        try:
            c = sqlite3.connect(":memory:")
            c.execute("CREATE VIRTUAL TABLE t USING fts5(a)")
            info["fts5"] = True
        except Exception:
            info["fts5"] = False
        info["browser"] = {"gefunden": {k: v for k, v in browsers_found().items()},
                           "namen": BROWSER_NAMEN, "auswahl": self.settings["browser"],
                           "pfad": self.settings["browser_pfad"], "letzter_start": self.browser_start_info()}
        info["ocr"] = self.ocr_info()
        komponenten = self.komponenten(mods, info["ocr"], info["pakete"])
        info["komponenten"] = komponenten
        hints = []
        for pk in info["pakete"]:
            if pk["status"] == "veraltet":
                hints.append(SP.t('pd.veraltet_exe' if getattr(sys, "frozen", False)
                                  else 'pd.veraltet_deb' if K.ist_systempaket() else 'pd.veraltet_py',
                                  name=pk['name'], installiert=pk['installiert'], mindest=pk['mindest']))
        for k in komponenten:                          # 0.14.3 (Review C4, F4): veraltete Zusatzprogramme mit Weg nennen
            if k["id"] in ("libreoffice", "tesseract") and k["status"] == "veraltet":
                hints.append(SP.t('pc.038', name=k['name'].split(' (')[0], detail=k['detail'].split(' – ', 1)[-1]))
        if self.browser_start_info().get("hinweis"):
            hints.append(self.browser_start_info()["hinweis"])
        if not mods["Pillow"]:
            hints.append(SP.t('pd.paket_fehlt_deb', name='Pillow') if K.ist_systempaket() else SP.t('pd.pillow_fehlt'))
        if not mods["pypdfium2"]:
            hints.append(SP.t('pd.paket_fehlt_deb', name='pypdfium2') if K.ist_systempaket() else SP.t('pd.pdfium_fehlt'))
        if not mods["pypdf"]:
            hints.append(SP.t('pd.paket_fehlt_deb', name='pypdf') if K.ist_systempaket() else SP.t('pd.pypdf_fehlt'))
        if not mods["pi-heif"]:
            hints.append(SP.t('pd.heif_exe' if getattr(sys, "frozen", False) else ('pd.heif_py' if os.name == "nt" else 'pd.heif_deb' if K.ist_systempaket() else 'pd.heif_py_lin')))
        sr = self.scan_reste_info()                    # 0.15.0: nicht übernommene Scans (Ordner wird jedes Mal neu angesehen)
        info["scan_reste"] = sr
        if sr["da"]:
            hints.append(SP.t('pc.040', kurz=sr['kurz'], verb=sr['verb'], scan_reste=SCAN_RESTE, ordner=sr['ordner']))
        if not info["fts5"]:
            hints.append(SP.t('pc.041'))
        if not K.find_libreoffice(self.settings["libreoffice_pfad"]):
            hints.append(SP.t('pc.042', link_libreoffice_seite=K.LINK_LIBREOFFICE_SEITE))
        if self.settings["pdfa_import"]:
            gs_exe = K.find_ghostscript(self.settings["gs_pfad"])
            if not gs_exe:
                hints.append(SP.t('pc.043'))
            elif K.gs_zu_alt(K.gs_version(gs_exe), gs_exe):
                hints.append(SP.t('pc.044', version=K.gs_version(gs_exe), gs_mindest=K.GS_MINDEST))
        if not self.ocr:
            hints.append(SP.t('pc.045_lin' if K.ist_linux() else 'pc.045'))
        elif info["ocr"]["hinweis"]:
            hints.append(info["ocr"]["hinweis"])
        if self.archive:
            info["archiv"] = str(self.archive.root)
            try:
                du = shutil.disk_usage(str(self.archive.root))
                info["frei_gb"] = round(du.free / 1024 ** 3, 1)
                if du.free < 2 * 1024 ** 3:
                    hints.append(SP.t('pd.wenig_platz'))
            except OSError:
                pass
            hints += self.archive.warnings
        info["hinweise"] = hints
        return info

    # Einstellungen ----------------------------------------------------------
    # Einstellungen übertragen (0.2.41) ----------------------------------------------------------------
    def einstellungen_export(self):
        """(Dateiname, Inhalt) der Exportdatei."""
        host = socket.gethostname() or "PC"
        daten = K.einstellungen_export(dict(self.settings.data), rechner=host)
        name = "Babierlos_Einstellungen_v" + VERSION + "_" \
            + (re.sub(r"[^A-Za-z0-9_-]+", "-", host).strip("-") or "PC") + "_" + time.strftime("%Y-%m-%d") + ".json"
        return name, daten

    def einstellungen_import(self, daten, mit_ansicht=False, anwenden=False):
        """Vorschau (anwenden=False) bzw. Übernahme der inhaltlichen Einstellungen aus einer Exportdatei.
        Archivordner und Programmpfade werden nie übernommen; Ansicht/Fenster nur mit mit_ansicht."""
        plan = K.einstellungen_import_plan(daten, dict(self.settings.data), bool(mit_ansicht))
        if not anwenden:
            return plan
        changes = {a["schluessel"]: a["wert"] for a in plan["aenderungen"]}
        fehler = []
        if changes:
            try:
                self.update_settings(changes)
            except K.ArchiveError:
                for k, v in changes.items():          # einzeln, damit ein unpassender Wert nicht alles verhindert
                    try:
                        self.update_settings({k: v})
                    except K.ArchiveError as e:
                        fehler.append({"schluessel": k, "name": K.EINST_NAMEN.get(k, k), "grund": str(e)})
        plan["fehler"] = fehler
        plan["uebernommen"] = len(changes) - len(fehler)
        K.log(f"Einstellungen importiert: {plan['uebernommen']} übernommen, {len(fehler)} abgelehnt, "
              f"Herkunft {plan['herkunft'].get('rechner') or '?'}")
        return plan

    def ordner_konflikt(self, archiv=None, eingang=None, sicherung=None):
        """0.14.1 (Review C1, F1): Text, wenn der Eingangsordner mit dem Dokumentenordner oder dem Ziel der Sicherungskopie
        ineinanderliegt, sonst "". Ohne Angabe gelten die aktuellen Werte. Liegen sie ineinander, würde die Überwachung
        Dateien des Dokumentenordners bzw. der Sicherungskopie als neue Dokumente importieren und nach „_verarbeitet“
        verschieben. Bis 0.14.0 wurde das nur geprüft, wenn der Eingangsordner selbst geändert wurde."""
        if archiv is None:
            archiv = str(self.archive.root) if self.archive else ""
        if eingang is None:
            eingang = self.settings["eingang_pfad"]
        if sicherung is None:
            sicherung = self.settings["sicherung_ordner"]
        eingang = str(eingang or "").strip().strip('"')
        if not eingang:
            return ""
        archiv = str(archiv or "").strip().strip('"')
        if archiv and SI.ineinander(eingang, archiv):
            return SP.t('pc.046')
        sicherung = str(sicherung or "").strip().strip('"')
        if sicherung and SI.ineinander(eingang, SI.effektiver_ordner(sicherung)):
            return SP.t('pc.047')
        return ""

    def archiv_einrichten(self, path, aelter_bestaetigt=False, nur_oeffnen=False, ordnersprache=None, neu_bestaetigt=False):
        """Willkommensfenster (/api/setup): Dokumentenordner öffnen oder anlegen – mit derselben Ordnerprüfung wie die
        Einstellungen (0.14.1). 0.14.8: `nur_oeffnen` („Erneut versuchen“ mit dem nicht gefundenen Pfad) legt nichts an."""
        p = str(path or "").strip().strip('"')
        try:
            ordnersprache = K.ordnersprache_pruefen(ordnersprache)
        except ValueError as e:
            raise K.ArchiveError(str(e)) from e
        if nur_oeffnen and p and not self._ordner_da(p):
            raise K.ArchiveError(archiv_fehlt_meldung(p))
        konflikt = self.ordner_konflikt(archiv=p) if p else ""
        if konflikt:
            raise K.ArchiveError(konflikt)
        self._neuer_ordner_pruefen(p, neu_bestaetigt)           # 1.9.1: nicht vorhandener Ordner nur nach Rückfrage anlegen
        arch = self.load_archive(p, aelter_bestaetigt=aelter_bestaetigt, ordnersprache=ordnersprache)
        self.settings.update({"archiv_pfad": str(arch.root)})
        return str(arch.root)

    def _neuer_ordner_pruefen(self, p, bestaetigt):
        """1.9.1: Gibt es den eingetragenen Dokumentenordner nicht, würde ein Tippfehler still einen neuen, leeren Ordner anlegen
        (Nutzer legte so versehentlich einen Ordner an). Darum Rückfrage; erst mit `bestaetigt` wird angelegt. Ohne Frage bleiben ein
        vorhandener (auch leerer) Ordner und der unveränderte Vorschlag des Willkommensfensters."""
        if bestaetigt or not p:
            return
        try:
            if Path(p).exists():
                return
            if os.path.normcase(os.path.abspath(p)) == os.path.normcase(os.path.abspath(self.default_archive_path())):
                return
        except (OSError, ValueError):
            return
        raise K.OrdnerNeuAnlegen(SP.t('ordner.neu_text', pfad=p), p)

    @staticmethod
    def _ordner_da(p):
        try:
            return Path(str(p).strip().strip('"')).is_dir()
        except OSError:
            return False

    def update_settings(self, changes):
        changes = dict(changes)
        aelter_ok = changes.pop("archiv_aelter_ok", None) is True       # 0.14.5 (Review C2, F3): Rückfrage bestätigt
        neu_ok = changes.pop("archiv_neu_ok", None) is True             # 1.9.1: Rückfrage „neuen Ordner anlegen“ bestätigt
        new_archive = None
        archiv_neu = ("archiv_pfad" in changes and str(changes["archiv_pfad"]).strip().strip('"') != (
            str(self.archive.root) if self.archive else ""))
        # 0.14.1: Ordner VOR dem Öffnen eines neuen Dokumentenordners prüfen (bis 0.14.0 war der neue Ordner bei einem
        # Fehler schon geöffnet, und ein Wechsel des Dokumentenordners in den Eingangsordner wurde gar nicht geprüft)
        if archiv_neu or changes.get("eingang_pfad") or changes.get("sicherung_ordner"):
            konflikt = self.ordner_konflikt(
                archiv=str(changes["archiv_pfad"]).strip().strip('"') if archiv_neu else None,
                eingang=changes.get("eingang_pfad"), sicherung=changes.get("sicherung_ordner"))
            if konflikt:
                raise K.ArchiveError(konflikt)
        sp = str(changes.get("sicherung_ordner") or "").strip().strip('"')
        if sp:
            wurzel = Path((str(changes["archiv_pfad"]).strip().strip('"') if archiv_neu else "")
                          or (self.archive.root if self.archive else self.settings["archiv_pfad"] or "") or ".")
            if (archiv_neu or self.archive) and SI.ineinander(SI.effektiver_ordner(sp), wurzel):
                raise K.ArchiveError(SP.t('pb.036'))
        if archiv_neu:
            path = str(changes["archiv_pfad"]).strip().strip('"')
            self._neuer_ordner_pruefen(path, neu_ok)
            # 1.5.0: Ein NEUER Ordner aus den Einstellungen bekommt die Sprache der Oberfläche (vorher immer „de“, denn nur das
            # Willkommensfenster fragte); ein vorhandener Ordner behält seine eigene (Vermerk im Ordner, Parameter gilt nur beim Anlegen).
            self.load_archive(path, aelter_bestaetigt=aelter_ok,
                              ordnersprache=SP.aktive_sprache() if SP.aktive_sprache() in K.ORDNERSPRACHEN else None)  # prüft, legt an, wirft bei Fehlern -> nichts wird gespeichert
            new_archive = path
            changes["archiv_pfad"] = str(self.archive.root)
        else:
            changes.pop("archiv_pfad", None)
        if "scan_adresse" in changes:            # 1.4.0: anderer Scanner → altes Zertifikat verwerfen (sonst Warnung „Zertifikat geändert“)
            alt = str(self.settings["scan_adresse"] or "").strip().lower()
            neu = str(changes["scan_adresse"] or "").strip().lower()
            if neu != alt and changes.get("scan_zertifikat", self.settings["scan_zertifikat"]) == self.settings["scan_zertifikat"]:
                changes["scan_zertifikat"] = ""
                changes["scan_zertifikat_fp"] = ""
        try:
            self.settings.update(changes)
        except (ValueError, TypeError) as e:
            raise K.ArchiveError(str(e))
        if new_archive and self.settings["archiv_pfad"] != new_archive:
            self.settings.update({"archiv_pfad": new_archive})
        if {"zahlformat", "waehrung"} & set(changes):
            self._format_anwenden()              # 1.6.0: gilt sofort (anders als die Sprache der Oberfläche)
        self.eingang_als_quelle()
        self.refresh_ocr()
        self.watcher.zuruecksetzen()
        if self._handy is not None and self._handy.aktiv and ({"handy_aktiv", "eingang_aktiv", "eingang_pfad"} & set(changes)):
            if not self.settings["handy_aktiv"] or not self.settings["eingang_aktiv"] \
                    or Path(self.settings["eingang_pfad"]) != Path(self._handy.sitzung.basis).parent:
                self.handy_stop()                # 1.11.0: Grundlage der laufenden Übergabe ist weggefallen
        if changes.get("tray_sichtbar"):
            self.tray_sichtbar_anwenden()
        upd = {"update_pruefen", "update_ordner", "update_web", "update_url"} & set(changes)
        if upd:                                  # 0.5.0: geänderte Update-Einstellungen gleich ausprobieren
            erzwingen = bool({"update_web", "update_url"} & upd)
            threading.Thread(target=self._update_nach_aenderung, args=(erzwingen,), daemon=True,
                             name="update-einst").start()

    def _format_anwenden(self):
        """1.6.0: Format (Datum, Zahlen) und Standardwährung aus den Einstellungen übernehmen; „system“ folgt der Oberfläche."""
        z = self.settings["zahlformat"]
        SP.setze_format("" if z == "system" else z)
        SP.setze_waehrung(self.settings["waehrung"])

    def tray_sichtbar_anwenden(self):
        """0.10.7: Symbol im sichtbaren Bereich des Infobereichs (Windows 11), im Hintergrund, nie mit Folgen für das Programm."""
        if not self.settings["tray_sichtbar"] or not self.tray:
            return

        def lauf():
            try:
                r = T.symbol_hervorheben()
                K.log(f"Symbol im Infobereich sichtbar machen: {r['grund']}" + (f" ({r['schluessel']})" if r["gefunden"] else ""))
            except Exception:
                K.log("Symbol im Infobereich sichtbar machen fehlgeschlagen", exc=True)
        threading.Thread(target=lauf, daemon=True, name="tray-sichtbar").start()

    def _update_nach_aenderung(self, erzwingen):
        try:
            self.update.pruefen(erzwingen=erzwingen)
        except Exception:
            K.log("Update-Prüfung nach Änderung der Einstellungen fehlgeschlagen", exc=True)

    # Sitzung ------------------------------------------------------------------
    def ping(self):
        self.last_ping = time.monotonic()
        self.seen_ping = True
        self.bye_at = None

    def bye(self):
        self.bye_at = time.monotonic()
        K.log("Fenster meldet Schließen (bye)")            # 1.4.0: Diagnose (Debian: Programm endete nach dem Handbuch-Fenster)

    def monitor(self, interval=1.0):
        """Beendet das Programm, wenn das Fenster geschlossen wurde („autoexit“). Ohne „autoexit“ läuft es
        weiter; mit Symbol im Infobereich erscheint dann einmal je Sitzung ein Hinweis (0.4.0)."""
        last_tick = time.monotonic()
        while not self.quit_flag.wait(interval):
            now = time.monotonic()
            if now - last_tick > 20:            # Rechner war im Ruhezustand
                self.last_ping = now
                self.bye_at = None
            last_tick = now
            self.tray_tooltip()
            try:
                self.eingang_meldung_pruefen()
            except Exception:
                K.log("Eingangsmeldung fehlgeschlagen", exc=True)
            if not self.seen_ping:
                continue
            gone = (self.bye_at is not None and now - self.bye_at > 8) or (now - self.last_ping > 180)
            if not gone or self.start_unterwegs(now):   # 1.11.3: neues Fenster oder Handbuch startet noch
                continue
            if not self.settings["autoexit"]:
                self.seen_ping = False          # gilt bis zum nächsten Öffnen des Fensters
                self.bye_at = None
                self.fenster_geschlossen_weiter()
                continue
            if self.jobs.active() or self.sicherung.aktiv():
                continue
            K.log(("Grund: „bye“ des Fensters vor %.0f s" % (now - self.bye_at)) if self.bye_at is not None
                  else ("Grund: kein Lebenszeichen seit %.0f s" % (now - self.last_ping)))
            K.log("Fenster geschlossen – Programm beendet sich")
            self.quit_flag.set()
            return

    # Infobereich / Mit Windows starten (0.4.0) ------------------------------------------------
    def fenster_geschlossen_weiter(self):
        K.log("Fenster geschlossen – Programm läuft weiter" + (" im Infobereich" if self.tray else ""))
        if self.tray and not self.tray_hinweis_gezeigt:
            self.tray_hinweis_gezeigt = True
            self.tray.hinweis(SP.t('tray.laeuft_weiter', app=K.APP_NAME),
                              SP.t('pc.050'))

    # Meldungen am Symbol (0.7.0) ---------------------------------------------------------------
    def fenster_offen(self, jetzt=None):
        """Ist gerade ein Programmfenster offen? Das Fenster meldet sich alle 10 s (Ping); als geschlossen gilt es
        nach „Fenster zu“ (bye) bzw. nach 180 s ohne Lebenszeichen – dieselben Regeln wie in monitor()."""
        jetzt = time.monotonic() if jetzt is None else jetzt
        if not self.seen_ping or self.bye_at is not None:
            return False
        return jetzt - self.last_ping <= 180

    FENSTER_AKTIV_S = 25            # Ping alle 10 s: nach 25 s ohne Lebenszeichen gilt das Fenster als weg
    FENSTER_START_S = 20            # so lange gilt ein gerade angeforderter Fensterstart als „kommt gleich“

    def fenster_aktiv(self, jetzt=None):
        """0.9.18: Gibt es ein Fenster – oder wird gerade eines geöffnet? Strenger als fenster_offen() (25 statt
        180 s), damit ein Klick auf die Verknüpfung nach dem Schließen sofort wieder ein Fenster bringt."""
        jetzt = time.monotonic() if jetzt is None else jetzt
        a = self.open_angefordert
        if a is not None and jetzt - a <= self.FENSTER_START_S and (self.bye_at is None or a > self.bye_at):
            return True
        if not self.seen_ping or self.bye_at is not None:
            return False
        return jetzt - self.last_ping <= self.FENSTER_AKTIV_S

    def fenster_anfordern(self, jetzt=None):
        self.open_angefordert = time.monotonic() if jetzt is None else jetzt

    def fenster_startet_gerade(self, jetzt=None):
        """1.7.2: Wurde ein Fenster angefordert, das noch kein Lebenszeichen (Ping) geschickt hat? Dann ist es unterwegs und noch
        nicht in der Fensterliste des Desktops; „läuft bereits – in der Taskleiste anklicken“ wäre eine Falschmeldung."""
        jetzt = time.monotonic() if jetzt is None else jetzt
        a = self.open_angefordert
        return (a is not None and jetzt - a <= self.FENSTER_START_S and self.last_ping <= a
                and (self.bye_at is None or a > self.bye_at))

    def handbuch_anfordern(self, jetzt=None):
        """1.11.3: merkt den Zeitpunkt, damit monitor() das Laden des Handbuchs abwartet."""
        self.handbuch_angefordert = time.monotonic() if jetzt is None else jetzt

    def start_unterwegs(self, jetzt=None):
        """1.11.3: Wurde nach dem Schließen ein Fenster oder das Handbuch angefordert, das noch lädt? Dann darf sich das
        Programm nicht beenden – sonst findet das neue Fenster keinen Server („refused to connect“)."""
        jetzt = time.monotonic() if jetzt is None else jetzt
        if self.fenster_startet_gerade(jetzt):
            return True
        h = self.handbuch_angefordert
        return (h is not None and jetzt - h <= self.FENSTER_START_S
                and (self.bye_at is None or h > self.bye_at))

    def zweitstart(self, ziel=None, melden=False, jetzt=None):
        """0.9.18: Ein zweiter Start (Verknüpfung, Symbol „Öffnen“) fragt hier an. True = es gibt schon ein Fenster
        (dann wird KEIN weiteres geöffnet); False = der Aufrufer soll eines öffnen – es gilt ab jetzt als angefordert,
        ein sofortiger dritter Klick öffnet also auch keins."""
        if not self.fenster_aktiv(jetzt):
            self.fenster_anfordern(jetzt)
            return False
        if ziel in OEFFNEN_ZIELE:
            self._ziel_nr += 1
            self.ziel_wunsch = {"nr": self._ziel_nr, "ziel": ziel}
        if melden and not self.fenster_startet_gerade(jetzt):       # 1.7.2: nicht, solange das Fenster erst startet
            self.tray_melden(SP.t('tray.laeuft_bereits', app=K.APP_NAME),
                             SP.t('pc.052'))
        return True

    def aelter_melden(self, version):
        """0.14.5 (Review C3, F2): Eine ältere Fassung wurde gestartet, während diese (neuere) läuft. Diese bleibt; Meldung am
        Symbol im Infobereich und im Fenster. Rückgabe: False bei ungültiger Angabe."""
        v = str(version or "")
        if len(v) > 20 or not re.fullmatch(r"\d+(\.\d+){1,3}", v):
            return False
        self.aelter_gestartet = {"version": v, "zeit": K.now_iso()}
        K.log(f"Ältere Version {v} wurde gestartet – {K.APP_NAME} {VERSION} läuft weiter")
        self.tray_melden(SP.t('tray.laeuft_bereits_v', app=K.APP_NAME, version=VERSION),
                         SP.t('pc.054', v=v, version=VERSION))
        return True

    def tray_melden(self, titel, text, warnung=False, ziel=None):
        """Benachrichtigung am Symbol im Infobereich. Rückgabe: True, wenn sie erscheinen kann."""
        tray = self.tray
        if not tray or not getattr(tray, "angezeigt", False):
            return False
        r = tray.hinweis(titel, text, warnung=warnung, ziel=ziel)
        return r is not False

    def eingang_auftrag_fertig(self, job):
        """Ein Auftrag aus dem Eingangsordner ist fertig: Ergebnis für die Sammelmeldung vormerken. Mehrere
        Aufträge kurz hintereinander (Scanner legt Seite für Seite ab) ergeben EINE Meldung."""
        z = job.zaehler
        with self._em_lock:
            summe = self._em_summe or {"importiert": 0, "duplikat": 0, "fehler": 0, "uebersprungen": 0,
                                       "verschieben": False, "duplikate": []}
            summe.setdefault("duplikate", []).extend(getattr(job, "duplikate", [])[:3])      # 0.12.2: Namen für die Meldung
            del summe["duplikate"][3:]
            for k in ("importiert", "duplikat", "fehler", "uebersprungen"):
                summe[k] += int(z.get(k, 0) or 0)
            summe["verschieben"] = summe["verschieben"] or bool(job.opts.get("verschieben"))
            self._em_summe = summe
            self._em_zuletzt = time.monotonic()

    EINGANG_MELDUNG_RUHE_S = 12     # so lange nach dem letzten Eingangsauftrag warten, ob noch etwas nachkommt

    def eingang_meldung_pruefen(self, jetzt=None):
        """Aus monitor() (jede Sekunde): Sammelmeldung senden, sobald im Eingang Ruhe ist. Gemeldet wird nur, wenn
        die Einstellung an ist und KEIN Fenster offen ist (das offene Fenster zeigt neue Dokumente selbst an).
        Rückgabe: (titel, text, ziel) der gesendeten Meldung oder None."""
        jetzt = time.monotonic() if jetzt is None else jetzt
        with self._em_lock:
            summe = self._em_summe
            if summe is None or jetzt - self._em_zuletzt < self.EINGANG_MELDUNG_RUHE_S:
                return None
            if self.jobs.pending_art("eingang"):
                return None
            self._em_summe = None
        if not self.settings["eingang_melden"] or self.fenster_offen(jetzt):
            return None
        m = self.eingang_meldung_text(summe)
        if m is None:
            return None
        titel, text, warnung, ziel = m
        if self.tray_melden(titel, text, warnung=warnung, ziel=ziel):
            K.log("Meldung am Symbol: " + titel + " – " + text)
            return titel, text, ziel
        return None

    def eingang_meldung_text(self, summe):
        """Titel, Text, Warnung, Ziel der Sammelmeldung oder None (nichts zu melden)."""
        imp, dup, feh, ueb = (int(summe.get(k, 0) or 0) for k in ("importiert", "duplikat", "fehler", "uebersprungen"))
        if not (imp or dup or feh or ueb):
            return None
        teile = []
        if imp:
            teile.append(SP.t('pc.055') if imp == 1 else SP.t('pc.056', imp=imp))
        if dup:
            teile.append(SP.t('pc.057') if dup == 1 else SP.t('pc.058', dup=dup))
        if ueb:
            teile.append(SP.t('pc.059') if ueb == 1 else SP.t('pc.060', ueb=ueb))
        if feh:
            t = SP.t('pc.061') if feh == 1 else SP.t('pc.062', feh=feh)
            if summe.get("verschieben"):
                t += SP.t('bl.sym.fehler_ordner1') if feh == 1 else SP.t('bl.sym.fehler_ordner_n')
            teile.append(t)
        if imp:
            titel = SP.t('bl.sym.imp1', app=K.APP_NAME) if imp == 1 else SP.t('bl.sym.imp_n', app=K.APP_NAME, n=imp)
            if {"Scanner", "E-Mail"} & set(K.posteingang_liste(self.settings["posteingang_quellen"])):   # 0.10.2: auch E-Mails kommen aus dem Eingang
                ziel, klick = "posteingang", SP.t('pc.063')
            else:
                ziel, klick = "neu", SP.t('pc.064')
        elif feh:
            titel, ziel, klick = SP.t('bl.sym.fehlgeschlagen', app=K.APP_NAME), "auftraege", SP.t('pc.065')
        else:
            titel, ziel, klick = SP.t('bl.sym.nichts_neu', app=K.APP_NAME), "auftraege", SP.t('pc.066')
        # 0.12.2: Bei Duplikaten die Datei und das vorhandene Dokument nennen (Windows-Meldungen sind kurz: gekürzt)
        details = "; ".join(f"{d.get('name', '')} – {d.get('meldung', '')}" for d in (summe.get("duplikate") or []) if d.get("meldung"))
        if len(details) > 120:
            details = details[:117].rstrip() + "…"
        text = "Eingangsordner: " + "; ".join(teile) + ". " + (details + ". " if dup and details else "") + klick
        return titel, text, bool(feh), ziel

    def tray_text(self):
        """Tooltip des Symbols: Version und was gerade läuft."""
        t = f"{K.APP_NAME} {VERSION}"
        try:
            laufend = [j for j in self.jobs.list() if j.get("state") in ("wartet", "laeuft")]
        except Exception:
            laufend = []
        if laufend:
            j = laufend[0]
            t += f" – {j.get('titel') or SP.t('tray.auftrag')} {j.get('done', 0)}/{j.get('total', 0)}"
        elif self.sicherung.aktiv():
            t += SP.t('tray.sicherung_laeuft')
        elif self.settings["eingang_aktiv"] and self.settings["eingang_pfad"]:
            t += SP.t('tray.ueberwacht')
        return t

    def tray_tooltip(self):
        if self.tray:
            try:
                self.tray.tooltip(self.tray_text())
            except Exception:
                K.log("Tooltip des Infobereichs nicht aktualisierbar", exc=True)

    def autostart_info(self):
        info = T.autostart_info()
        info["autoexit"] = bool(self.settings["autoexit"])
        info["sicherung_hinweis"] = T.sicherung_hinweis_dauerbetrieb(self.settings)
        info["infobereich"] = bool(self.tray and self.tray.angezeigt)
        info["umgestellt"] = self.autostart_umgestellt if (self.autostart_umgestellt or {}).get("umgestellt") else None
        info["nicht_umgestellt"] = self.autostart_umgestellt if (self.autostart_umgestellt or {}).get("vorlaeufig") else None
        return info

    def autostart_aendern(self, body):
        """POST /api/autostart: {"an": bool} und/oder {"sicherung_stuendlich": true}."""
        geaendert = {}
        if "an" in body:
            an = body.get("an")
            if not isinstance(an, bool):
                raise K.ArchiveError("„an“: Ja/Nein erwartet.")
            T.autostart_setzen(an)
            if an and self.settings["autoexit"]:
                # Dauerbetrieb: das Schließen des Fensters darf das Programm nicht beenden (Beschluss 07.10.2026)
                self.update_settings({"autoexit": False})
                geaendert["autoexit"] = False
        if body.get("sicherung_stuendlich") is True:
            wann = K.sicherung_wann_liste(self.settings["sicherung_wann"])
            if "stuendlich" not in wann:
                self.update_settings({"sicherung_wann": ",".join(wann + ["stuendlich"])})
                geaendert["sicherung_wann"] = self.settings["sicherung_wann"]
        info = self.autostart_info()
        info["geaendert"] = geaendert
        return info

    def tray_beenden(self):
        """Menü „Beenden“ am Symbol. Läuft ein Import, wird nachgefragt."""
        if self.jobs.active() and not T.frage(SP.t('tray.beenden_frage', app=K.APP_NAME),
                                              SP.t('pc.069')):
            return
        K.log("Beenden über das Symbol im Infobereich")
        self.quit_flag.set()

    def windows_sitzungsende(self, warte_s=4.0):
        """Windows fährt herunter bzw. meldet ab (WM_ENDSESSION). Windows wartet nur wenige Sekunden –
        deshalb ohne Sicherung beim Beenden; danach beendet Windows den Prozess."""
        self.sitzungsende = True
        K.log("Windows wird beendet bzw. abgemeldet – Programm beendet sich (ohne Sicherung beim Beenden)")
        self.quit_flag.set()
        self.beendet.wait(warte_s)


# ────────────────────────────────────────────────────────────────────────────
#  HTTP
# ────────────────────────────────────────────────────────────────────────────

OEFFNEN_ZIELE = ("posteingang", "neu", "sicherung", "auftraege")   # 0.7.0: erlaubte Ziele beim Öffnen (?ziel=)


def internet_markierung(pfad):
    """0.14.3 (Review C4, F1): Windows-Markierung „aus dem Internet“ setzen (Datenstrom Zone.Identifier, ZoneId=3). Office
    öffnet so markierte Dateien in der geschützten Ansicht und sperrt Makros; Adobe Reader nutzt den geschützten Modus.
    Rückgabe True, wenn geschrieben. Außerhalb von Windows oder auf Laufwerken ohne Datenströme (FAT, exFAT): False."""
    if os.name != "nt":
        return False
    try:
        with open(str(pfad) + ":Zone.Identifier", "w", encoding="ascii", newline="") as f:
            f.write("[ZoneTransfer]\r\nZoneId=3\r\n")
        return True
    except OSError:
        return False


def zweitstart_url(info, anfrage=None):
    """0.14.3 (Review C4, F3): Zweiter Start – Einmal-Code bei der laufenden Instanz holen. Ältere Fassungen ohne den
    Endpunkt (z. B. während eines Updates) bekommen wie bisher den Schlüssel in der Adresse."""
    code = None
    try:
        code = (anfrage or _instance_request)(info, "/api/startcode", "POST").get("code")
    except Exception:                                   # noqa: BLE001 – ältere Instanz oder nicht erreichbar
        code = None
    if not (isinstance(code, str) and re.fullmatch(r"[A-Za-z0-9_-]{16,64}", code)):
        code = info["token"]
    return f"http://127.0.0.1:{int(info['port'])}/?t={code}"


def oeffnen_url(basis, ziel=None):
    """Adresse zum Öffnen des Fensters, optional mit Ziel (nur bekannte Ziele)."""
    if ziel in OEFFNEN_ZIELE:
        return f"{basis}&ziel={ziel}"
    return basis


def _ascii_name(name):
    a = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    return re.sub(r'[^A-Za-z0-9._-]+', "_", a) or "datei"


def _disposition(kind, name):
    return f"{kind}; filename=\"{_ascii_name(name)}\"; filename*=UTF-8''{urllib.parse.quote(name)}"



def _zahl(wert, vorgabe, mini, maxi):
    """0.3.0: Ganzzahl aus einem URL-Parameter; Unsinn → Vorgabe, Ausreißer → Grenzen (statt „Interner Fehler“)."""
    try:
        n = int(str(wert).strip())
    except (TypeError, ValueError):
        return vorgabe
    return max(mini, min(maxi, n))


class Handler(BaseHTTPRequestHandler):
    server_version = "Babierlos"
    protocol_version = "HTTP/1.1"
    timeout = 120
    app = None          # wird in make_server gesetzt

    def log_message(self, *a):
        pass

    # Hilfen ---------------------------------------------------------------------
    def _allowed_hosts(self):
        p = self.app.port
        return {f"127.0.0.1:{p}", f"localhost:{p}"}

    def _cookie_ok(self):
        raw = self.headers.get("Cookie", "")
        for part in raw.split(";"):
            k, _, v = part.strip().partition("=")
            if k == COOKIE and secrets.compare_digest(v, self.app.token):
                return True
        h = self.headers.get("X-BB-Token", "")
        return bool(h) and secrets.compare_digest(h, self.app.token)

    def _origin_ok(self):
        o = self.headers.get("Origin")
        if not o or o == "null":
            return o is None
        p = self.app.port
        return o in (f"http://127.0.0.1:{p}", f"http://localhost:{p}")

    def _send(self, status, body=b"", ctype="text/plain; charset=utf-8", headers=None, close=False):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        if close:
            self.send_header("Connection", "close")
            self.close_connection = True
            self._rest_verwerfen()
        self.end_headers()
        if body and self.command != "HEAD":
            self.wfile.write(body)

    def _rest_verwerfen(self, max_bytes=1024 * 1024):
        """0.5.4: Noch ungelesenen Anfrageinhalt lesen und verwerfen, bevor die Verbindung schließt. Sonst schickt Windows
        beim Schließen ein „Reset“, und der Browser bekommt statt der Fehlermeldung einen Verbindungsabbruch
        (gefunden im Windows-Testlauf 09.10.2026: test_stage_fehler, WinError 10053; unter Linux nicht sichtbar)."""
        n = min(max(int(getattr(self, "_rest", 0) or 0), 0), max_bytes)
        self._rest = 0
        if n <= 0:
            return
        try:
            self.connection.settimeout(2)
            while n > 0:
                stueck = self.rfile.read(min(65536, n))
                if not stueck:
                    break
                n -= len(stueck)
        except OSError:
            pass

    def _json(self, obj, status=200, close=False):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8",
                   {"Cache-Control": "no-store"}, close)

    def _err(self, status, msg, close=False):
        self._json({"fehler": msg}, status, close)

    def _read_json(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise K.ArchiveError(SP.t('pb.037'))
        if n < 0:                                      # 0.3.0: negative Länge ließ die Anfrage hängen
            raise K.ArchiveError(SP.t('pb.038'))
        if n > MAX_JSON:
            raise K.ArchiveError(SP.t('pb.039'))
        raw = self.rfile.read(n) if n else b""
        self._rest = 0
        if not raw:
            return {}
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            raise K.ArchiveError(SP.t('pb.040'))
        return data if isinstance(data, dict) else {}

    # Zugriffsprüfung + Verteilung --------------------------------------------------------------
    def _guard(self, post):
        if self.headers.get("Host", "") not in self._allowed_hosts():
            self._err(403, SP.t('pc.070'), close=True)
            return False
        if post and not self._origin_ok():
            self._err(403, SP.t('pc.071'), close=True)
            return False
        return True

    @staticmethod
    def _beim_beenden_erlaubt(path, post):
        """0.14.5 (Review C3, F1): Während des Beendens nur noch Zustand und Lebenszeichen – nichts, was in den
        Dokumentenordner schreibt oder Aufträge startet."""
        if post:
            return path in ("/api/ping", "/api/bye")
        return path in ("/api/alive", "/api/state", "/handbuch") or path.startswith("/static/")

    def do_GET(self):
        self._dispatch(False)

    def do_HEAD(self):
        self._dispatch(False)

    def do_POST(self):
        self._dispatch(True)

    def _dispatch(self, post):
        try:                                           # 0.5.4: ungelesener Inhalt (siehe _rest_verwerfen)
            self._rest = max(int(self.headers.get("Content-Length") or 0), 0)
        except ValueError:
            self._rest = 0
        try:
            if not self._guard(post):
                return
            url = urllib.parse.urlsplit(self.path)
            path = url.path
            qs = urllib.parse.parse_qs(url.query, keep_blank_values=True)
            if path == "/" and not post:
                return self._index(qs)
            if not self._cookie_ok():
                return self._err(401, SP.t('pc.072'),
                                 close=post)
            if cast(Any, self.app).beendet_sich.is_set() and not self._beim_beenden_erlaubt(path, post):
                return self._err(503, SP.t('pc.073'), close=post)
            (self._route_post if post else self._route_get)(path, qs)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True
        except K.NotFound as e:
            self._err(404, str(e), close=post)
        except K.OrdnerVonNeuererVersion as e:          # 0.14.5: die Oberfläche fragt nach und schickt die Bestätigung mit
            self._json({"fehler": str(e), "aelter": e.version}, 400, close=post)
        except K.OrdnerNeuAnlegen as e:                # 1.9.1: die Oberfläche fragt „neuen Ordner anlegen?“ und schickt die Bestätigung mit
            self._json({"fehler": str(e), "neu": True}, 400, close=post)
        except K.ArchiveError as e:
            self._err(400, str(e), close=post)
        except OSError as e:                           # 0.3.0: Dateisystem lehnt ab (Pfad zu lang, Laufwerk fehlt …) → verständliche Meldung
            K.log(f"Dateisystemfehler bei {self.command} {self.path}", exc=True)
            grund = e.strerror or e.__class__.__name__
            self._err(400, SP.t('pc.074', grund=grund), close=post)
        except Exception as e:
            K.log(f"Fehler bei {self.command} {self.path}", exc=True)
            try:
                self._err(500, SP.t('bl.err.http_intern', k=e.__class__.__name__, e=str(e)), close=True)
            except Exception:
                pass

    # Seiten & Dateien -----------------------------------------------------------------------
    def _index(self, qs):
        t = (qs.get("t") or [""])[0]
        if t and self.app.startcode_einloesen(t):        # 0.14.3: nur Einmal-Codes, nie der Sitzungsschlüssel selbst
            ziel = (qs.get("ziel") or [""])[0]           # 0.7.0: Klick auf eine Meldung am Symbol → Ansicht/Fenster
            ort = "/#" + ziel if ziel in OEFFNEN_ZIELE else "/"
            if ziel == "handbuch":                       # 1.4.0: Handbuch aus dem Symbolmenü – mit Anmeldung, nicht als nacktes Adressen-Öffnen
                ort = "/handbuch"
            return self._send(302, b"", headers={
                "Location": ort, "Cache-Control": "no-store",
                "Set-Cookie": f"{COOKIE}={self.app.token}; Path=/; HttpOnly; SameSite=Strict"})
        if not self._cookie_ok():
            body = (SP.t('pc.075')).encode("utf-8")
            return self._send(403, body, "text/html; charset=utf-8")
        self._static("index.html")

    def _static(self, name):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
            return self._err(404, SP.t('bl.err.nicht_gefunden'))
        p = K.resource_dir() / "web" / name
        if not p.is_file():
            return self._err(404, SP.t('bl.err.nicht_gefunden'))
        ctype = mimetypes.guess_type(name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "image/svg+xml"):
            ctype += "; charset=utf-8"
        hdr = {"Cache-Control": "no-cache"}
        if name == "index.html":
            hdr["Content-Security-Policy"] = ("default-src 'self'; img-src 'self' data:; "
                                              "style-src 'self' 'unsafe-inline'; frame-src 'self'; "
                                              "object-src 'none'; base-uri 'none'; form-action 'self'")
            hdr["X-Frame-Options"] = "DENY"
        self._send(200, p.read_bytes(), ctype, hdr)

    def _handbuch(self):
        # 1.4.0 Entwurf: in der englischen Oberfläche die englische Kurzfassung, wenn sie beiliegt; sonst das deutsche Handbuch
        namen = ("Handbuch.en.html", "Handbuch.html") if SP.aktive_sprache() == "en" else ("Handbuch.html",)
        for base, name in ((b, n) for n in namen for b in (K.resource_dir(), K.app_dir())):
            p = base / name
            if p.is_file():
                return self._send(200, p.read_bytes(), "text/html; charset=utf-8",
                                  {"Cache-Control": "no-cache"})
        self._err(404, SP.t('pc.076'))

    def _fremdlizenzen(self):
        """1.14.1: Übersicht und vollständige Lizenztexte der eingebauten Pakete; in der EXE sonst nicht erreichbar."""
        teile = []
        for name in ("THIRD-PARTY-NOTICES.txt", "THIRD-PARTY-LICENSES.txt"):
            p = next((b / name for b in (K.resource_dir(), K.app_dir()) if (b / name).is_file()), None)
            if p is not None:
                teile.append(p.read_text(encoding="utf-8"))
        if not teile:
            return self._err(404, SP.t('pc.076'))
        self._send(200, "\n\n".join(teile).encode("utf-8"), "text/plain; charset=utf-8", {"Cache-Control": "no-cache"})

    def _serve_file(self, path, ctype, disp):
        size = path.stat().st_size
        rng = self.headers.get("Range")
        start, end, status = 0, size - 1, 200
        if rng:
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", rng.strip())
            if m and (m.group(1) or m.group(2)):
                if m.group(1):
                    start = int(m.group(1))
                    end = int(m.group(2)) if m.group(2) else size - 1
                else:
                    start = max(0, size - int(m.group(2)))
                end = min(end, size - 1)
                if start > end or start >= size:
                    return self._send(416, b"", headers={"Content-Range": f"bytes */{size}"})
                status = 206
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Disposition", disp)
        self.send_header("Cache-Control", "private, max-age=0, must-revalidate")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(path, "rb") as f:
            f.seek(start)
            left = length
            while left > 0:
                chunk = f.read(min(1024 * 256, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)

    # GET-Routen -----------------------------------------------------------------------------
    def _arch(self):
        if self.app.archive is None:
            raise K.ArchiveError(SP.t('pb.041'))
        return self.app.archive

    def _route_get(self, path, qs):
        app = self.app
        q1 = lambda k, d="": (qs.get(k) or [d])[0]          # noqa: E731
        if path.startswith("/static/"):
            return self._static(path[len("/static/"):])
        if path == "/handbuch":
            return self._handbuch()
        if path == "/fremdlizenzen":
            return self._fremdlizenzen()
        if path == "/api/alive":
            return self._json({"app": K.APP_NAME, "version": VERSION, "beendet_sich": cast(Any, app).beendet_sich.is_set()})
        if path == "/api/state":
            return self._json(app.state())
        if path == "/api/systemcheck":
            if q1("neu") == "1":                            # 0.14.3: „Jetzt prüfen“ – Zusatzprogramme sofort neu ansehen
                app.zusatz_veraltet(neu=True)
            return self._json(app.systemcheck())
        if path == "/api/jobs":
            return self._json({"jobs": app.jobs.list()})
        if path == "/api/sprache":                       # Entwurf 1.4.0: Texte der aktiven Sprache (Deutsch als Rückfall)
            code = SP.aktive_sprache()
            texte = dict(SP.lade(SP.REFERENZ))
            texte.update(SP.lade(code))
            return self._json({"code": code, "texte": texte})
        if path.startswith("/api/scan/"):
            return self._scan_get(path[len("/api/scan/"):], q1)
        if path == "/api/handy/status":
            return self._json(self.app.handy_status())
        if path == "/api/handy/vorab":
            return self._json(self.app.handy_vorab())
        if path == "/api/regeln":
            d = dict(self._arch().load_rules_data())
            d["quellen"] = list(K.QUELLEN)                            # 0.12.0: erlaubte Herkünfte für die Regeln
            d["beispiele"] = K.regex_beispiele()                  # 0.2.31: Hilfe im Regeldialog
            return self._json(d)
        if path == "/api/docs":
            a = self._arch()
            felder = None
            if q1("felder"):
                try:
                    felder = json.loads(q1("felder"))
                except ValueError:
                    raise K.ArchiveError(SP.t('pb.042'))
                if not isinstance(felder, list):
                    raise K.ArchiveError(SP.t('pb.043'))
            res = a.search(q1("q"), korr=q1("korr") or None, typ=q1("typ") or None,
                           tag=q1("tag") or None, jahr=q1("jahr") or None, ocr=q1("ocr") or None,
                           felder=felder, papierkorb=q1("papierkorb") == "1", mit_papierkorb=q1("mit_papierkorb") == "1", pruefen=q1("pruefen") == "1", neu=q1("neu") == "1",
                           bereich=q1("bereich") or None, ordner=q1("ordner") or None, ohne_posteingang=q1("ohne_posteingang") == "1",
                           faellig=q1("faellig") == "1", faellig_tage=app.settings["erinnerung_tage"],
                           sort=q1("sort", "datum"),
                           desc=q1("richtung", "ab") != "auf", offset=_zahl(q1("offset", "0"), 0, 0, 10_000_000),
                           limit=_zahl(q1("limit", "100"), 100, 1, 100_000))
            aus = a.ordner_je_dokument([x["id"] for x in res["items"]], app.settings["quellabgleich_ordner"])   # 1.13.0: Kennzeichnung
            for x in res["items"]:
                x["ordner"] = aus.get(x["id"], "")
            return self._json(res)
        if path == "/api/aufraeumen":
            return self._json(app.cleanup_info())
        if path == "/api/quellabgleich":
            return self._json(app.quell_info())
        if path == "/api/archiv/belege-pruefen":          # 1.8.0: Stand des Hintergrundauftrags „Belege prüfen“
            return self._json(app.belege_info())
        if path == "/api/sicherung":
            return self._json(app.sicherung.info())
        if path == "/api/autostart":                        # 0.4.0: Mit Windows starten
            return self._json(app.autostart_info())
        if path == "/api/update":                           # 0.5.0: neue Version?
            return self._json(app.update.info())
        if path == "/api/laufwerke":
            return self._json({"laufwerke": SI.laufwerke_liste(), "windows": SI.laufwerksliste_vorhanden()})
        if path == "/api/ordner":                           # 0.2.28: Ordnerauswahl für das Sicherungsziel
            try:
                return self._json({**SI.ordner_liste(q1("pfad")), "windows": SI.laufwerksliste_vorhanden()})
            except SI.SicherungsFehler as e:
                raise K.ArchiveError(str(e))
        if path == "/api/rueckgaengig":
            return self._json(self._arch().rueckgaengig_info())
        if path == "/api/stammdaten":
            return self._json({"art": q1("art"), "eintraege": self._arch().stammdaten(q1("art"))})
        if path == "/api/themen":
            return self._json({"themen": self._arch().themen_info(), "muster": list(K.THEMEN_MUSTER)})
        if path == "/api/felder":
            return self._json({"felder": self._arch().felder_info(), "arten": K.FELD_ARTEN})
        if path == "/api/ansichten":
            return self._json({"ansichten": self._arch().load_ansichten()})
        if path == "/api/facets":
            a = self._arch()
            f = a.facets(faellig_tage=app.settings["erinnerung_tage"])
            f["typ_vorschlaege"] = a.known_types()
            f["themen"] = a.load_themen()
            f["felder"] = a.load_felder()
            f["ansichten"] = a.load_ansichten()
            f["ordner"] = app.importierte_ordner(a)
            return self._json(f)
        m = re.fullmatch(r"/api/doc/([a-z0-9]{4,16})", path)
        if m:
            meta = self._arch().get(m.group(1))
            text = meta.pop("text", "")
            meta["text_laenge"] = len(text)
            q, n = K.text_qualitaet(text)                  # 0.2.41: Hinweis im Dokument bei Zeichensalat
            meta["text_qualitaet"] = round(q, 3) if n >= K.TEXTQ_MIN_ZEICHEN else None
            meta["text_unbrauchbar"] = bool(n >= K.TEXTQ_MIN_ZEICHEN and q < K.TEXTQ_UNBRAUCHBAR)
            meta["mail_beziehung"] = self._arch().mail_beziehung(m.group(1))      # 1.2.0: Anhänge bzw. zugehörige Mail
            return self._json(meta)
        if path == "/api/settings/export":                 # 0.2.41: Einstellungen als Datei (Übertragung auf anderen PC)
            name, daten = app.einstellungen_export()
            body = json.dumps(daten, ensure_ascii=False, indent=2).encode("utf-8")
            return self._send(200, body, "application/json; charset=utf-8",
                              {"Cache-Control": "no-store", "Content-Disposition": _disposition("attachment", name),
                               "X-BB-Dateiname": urllib.parse.quote(name)})
        if path == "/api/archiv/pruefen":                 # 0.2.42: Dokumente mit fehlender Metadaten-Datei (nur lesend)
            return self._json({"fehlend": self._arch().metadateien_pruefen(reparieren=False),
                               "namen": self._arch().dateinamen_pruefen(reparieren=False),   # 0.2.43
                               "wiederhergestellt": list(self._arch().wiederhergestellt),
                               "angeglichen": list(self._arch().angeglichen)})
        if path == "/api/textqualitaet":                  # 0.2.41: Dokumente mit schlechter Scanner-Textebene finden
            return self._json(self._arch().textqualitaet_pruefen())
        m = re.fullmatch(r"/api/doc/([a-z0-9]{4,16})/tagvorschlaege", path)
        if m:
            return self._json(self._arch().tag_suggestions(m.group(1)))
        m = re.fullmatch(r"/api/doc/([a-z0-9]{4,16})/vorschlaege", path)
        if m:                                       # 0.2.30: Betrag/Fälligkeit aus dem Text (nichts wird gespeichert)
            return self._json(self._arch().feld_vorschlaege(m.group(1)))
        if path == "/api/typ_lernen":                 # 0.2.40: Zustand des Typ-Lernens (Einstellungen, Regeldialog)
            return self._json(self._arch().typ_lernen_status())
        m = re.fullmatch(r"/api/doc/([a-z0-9]{4,16})/typvorschlag", path)
        if m:                                       # 0.2.40: gelernte Typ-Vorschläge (nichts wird gespeichert)
            return self._json(self._arch().typ_vorschlaege(m.group(1)))
        m = re.fullmatch(r"/api/doc/([a-z0-9]{4,16})/korrvorschlag", path)
        if m:                                       # 0.2.43: Korrespondent über Namen/Kennzeichen (nichts wird gespeichert)
            return self._json(self._arch().korr_vorschlaege(m.group(1)))
        m = re.fullmatch(r"/api/doc/([a-z0-9]{4,16})/themenvorschlag", path)
        if m:                                       # 0.2.43: gelernte Themen (nichts wird gespeichert)
            return self._json(self._arch().themen_vorschlaege(m.group(1)))
        if path == "/api/korr_erkennung":           # 0.2.43: Verwalten → Korrespondent-Erkennung
            return self._json(self._arch().korr_info())
        if path == "/api/korr_nachtragen":          # 0.2.43: Vorschau – Dokumente ohne Korrespondent mit sicherem Treffer
            return self._json({"dokumente": self._arch().korr_nachtragen_vorschau()})
        m = re.fullmatch(r"/api/doc/([a-z0-9]{4,16})/tagbericht", path)
        if m:
            return self._json(self._arch().tag_report(m.group(1)))
        m = re.fullmatch(r"/api/doc/([a-z0-9]{4,16})/text", path)
        if m:
            return self._json({"text": self._arch().get(m.group(1))["text"]})
        m = re.fullmatch(r"/api/doc/([a-z0-9]{4,16})/versionen", path)
        if m:                                       # 0.14.0: frühere Stände eines Dokuments
            a = self._arch()
            a.get(m.group(1))                       # unbekanntes Dokument → 404
            return self._json({"versionen": a.versionen_liste(m.group(1)), "max": a.versionen_max})
        m = re.fullmatch(r"/doc/([a-z0-9]{4,16})/version/(\d{8}-\d{6}-[0-9a-f]{4})/pdf", path)
        if m:                                       # 0.14.0: PDF-Kopie einer Version ansehen (nur Lesen)
            p = self._arch().version_pdf_pfad(m.group(1), m.group(2))
            return self._serve_file(p, "application/pdf", _disposition("inline", p.name))
        m = re.fullmatch(r"/doc/([a-z0-9]{4,16})/pdf", path)
        if m:
            a = self._arch()
            p = a.pdf_path(m.group(1))
            return self._serve_file(p, "application/pdf", _disposition("inline", p.name))
        m = re.fullmatch(r"/doc/([a-z0-9]{4,16})/seite/(\d{1,4})", path)
        if m:
            size = 260
            try:
                size = max(80, min(900, int(q1("w", "260") or 260)))
            except ValueError:
                pass
            data = self._arch().seite_bild(m.group(1), int(m.group(2)), size)
            return self._send(200, data, "image/jpeg", {"Cache-Control": "no-store"})
        m = re.fullmatch(r"/doc/([a-z0-9]{4,16})/thumb", path)
        if m:
            data = self._arch().thumb(m.group(1))
            return self._send(200, data, "image/jpeg", {"Cache-Control": "private, max-age=600"})
        m = re.fullmatch(r"/doc/([a-z0-9]{4,16})/original/(\d{1,3})", path)
        if m:
            origs = self._arch().original_paths(m.group(1))
            n = int(m.group(2))
            if n >= len(origs) or not origs[n][1].exists():
                raise K.NotFound(SP.t('pb.044'))
            name, p = origs[n]
            ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
            return self._serve_file(p, ctype, _disposition("attachment", name or p.name))
        self._err(404, SP.t('bl.err.nicht_gefunden'))

    # POST-Routen ------------------------------------------------------------------------------
    def _route_post(self, path, qs):
        app = self.app
        q1 = lambda k, d="": (qs.get(k) or [d])[0]          # noqa: E731
        if path == "/api/oberflaeche/fehler":               # 0.9.5: JavaScript-Fehler der Oberfläche → babierlos.log
            try:                                            # klein halten, bevor etwas gelesen wird
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = -1
            if n < 0 or n > K.OBERFLAECHE_MAX_ANFRAGE:
                raise K.ArchiveError(SP.t('pc.077') if n > 0 else SP.t('pc.078'))
            return self._json({"ok": True, "protokolliert": K.oberflaeche_fehler_loggen(self._read_json())})
        if path == "/api/ping":
            self._read_json()
            app.ping()
            return self._json({"ok": True})
        if path == "/api/startcode":                       # 0.14.3: zweiter Start holt einen Einmal-Code
            self._read_json()
            return self._json({"code": app.startcode()})
        if path == "/api/aelter_gestartet":                 # 0.14.5 (Review C3, F2)
            b = self._read_json()
            return self._json({"ok": cast(Any, app).aelter_melden(b.get("version"))})
        if path == "/api/zweitstart":
            b = self._read_json()
            ziel = b.get("ziel") if isinstance(b, dict) else None
            melden = bool(b.get("melden")) if isinstance(b, dict) else False
            return self._json({"ok": True, "offen": cast(Any, app).zweitstart(ziel if isinstance(ziel, str) else None, melden)})
        if path == "/api/bye":
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            self._rest = 0
            app.bye()
            return self._json({"ok": True})
        if path == "/api/quit":
            self._read_json()
            self._json({"ok": True})
            app.quit_flag.set()
            return
        if path == "/api/stage":
            return self._stage(q1("session"), q1("name"), q1("mtime"))
        # alles Weitere hat einen JSON-Körper
        body = self._read_json()
        if path == "/api/setup":                          # 0.14.1: mit Ordnerprüfung (Eingang, Sicherungskopie)
            return self._json({"ok": True, "archiv_pfad": cast(Any, app).archiv_einrichten(
                body.get("archiv_pfad"), aelter_bestaetigt=body.get("aelter_bestaetigt") is True,
                nur_oeffnen=body.get("nur_oeffnen") is True, ordnersprache=body.get("ordnersprache"),
                neu_bestaetigt=body.get("neu_bestaetigt") is True)})
        if path == "/api/archiv/reparieren":              # 0.2.42: fehlende Metadaten-Dateien wiederherstellen
            a = self._arch()
            erg = a.metadateien_pruefen(reparieren=True)
            namen = a.dateinamen_pruefen(reparieren=True)              # 0.2.43: danach Schreibweise der Dateinamen
            a.angeglichen.extend(e for e in namen if e.get("ok"))
            return self._json({"ok": True, "ergebnis": erg, "namen": namen})
        if path == "/api/settings/import":                 # 0.2.41: Vorschau bzw. Übernahme
            return self._json({"ok": True, **app.einstellungen_import(body.get("daten"), body.get("mit_ansicht") is True,
                                                                     body.get("anwenden") is True)})
        if path == "/api/autostart":                        # 0.4.0: Mit Windows starten (sofort wirksam)
            return self._json(app.autostart_aendern(body))
        if path == "/api/update/pruefen":                   # 0.5.0: jetzt prüfen (auch Website)
            return self._json(app.update.pruefen(erzwingen=True))
        if path == "/api/update/ignorieren":                # 0.5.0: diese Version nicht mehr melden ("" = wieder melden)
            v = body.get("version", "")
            if not isinstance(v, str):
                raise K.ArchiveError("Versionsnummer als Text erwartet.")
            return self._json(app.update.ignorieren(v))
        if path == "/api/settings":
            app.update_settings(body)
            return self._json({"ok": True, "einstellungen": dict(app.settings.data)})
        if path == "/api/regeln":
            clean = self._arch().save_rules(body)
            return self._json({"ok": True, "regeln": clean})
        if path == "/api/regeln/test":                                # 0.2.31: Muster an Beispieltext ausprobieren
            return self._json(K.regex_testen_sicher(body.get("muster"), body.get("text")))
        if path == "/api/regeln/treffer":                             # 0.2.31: auf wie viele Archivdokumente passt die Regel
            a = self._arch()
            return self._json(a.regel_trefferzahl(body.get("regel")))
        m = re.fullmatch(r"/api/doc/([a-z0-9]{4,16})/original-zeigen", path)
        if m:                                                       # 1.2.0: Original im Explorer markieren
            try:
                nr = int(body.get("nr") or 0)
            except (TypeError, ValueError):
                nr = -1
            return self._json(cast("App", app).original_zeigen(m.group(1), nr))
        m = re.fullmatch(r"/api/doc/([a-z0-9]{4,16})/open-extern", path)
        if m:
            try:
                nr = int(body.get("nr") or 0)
            except (TypeError, ValueError):
                nr = -1
            return self._json(app.open_extern(m.group(1), str(body.get("was") or ""), nr))
        if path == "/api/gs-install":
            return self._json(app.gs_install_starten(body.get("zustimmung")))
        if path == "/api/install-package":
            return self._json(app.install_package(str(body.get("paket") or "")))
        if path == "/api/scan-reste/ausblenden":          # 0.15.0
            return self._json(cast(Any, app).scan_reste_ausblenden(str(body.get("signatur") or "")))
        if path == "/api/inhaltsverzeichnis/oeffnen":     # 0.15.1
            return self._json(cast(Any, app).inhaltsverzeichnis_oeffnen())
        if path == "/api/open-folder":
            return self._json(app.open_folder(str(body.get("was") or "")))
        if path == "/api/aufraeumen/start":
            app.start_cleanup()
            return self._json({"ok": True})
        if path == "/api/archiv/belege-pruefen/start":    # 1.8.0: nachtragen=True schreibt nur fehlende Prüfsummen der PDF
            app.start_belege(nachtragen=body.get("nachtragen") is True)
            return self._json({"ok": True})
        if path == "/api/archiv/belege-pruefen/abbrechen":
            app.belege_abbrechen()
            return self._json({"ok": True})
        if path == "/api/quellabgleich/start":
            app.start_quellabgleich(body.get("ordner"), alle=body.get("alle", True) is not False)
            return self._json({"ok": True})
        if path == "/api/sicherung/start":
            art = str(body.get("art") or "sichern")
            if art not in SI.ART_TEXT:
                raise K.ArchiveError("Unbekannte Aktion.")
            neuer = str(body.get("neuer_ordner") or "").strip().strip('"')
            if art == "wiederherstellen" and not neuer:
                raise K.ArchiveError(SP.t('pb.046'))
            try:
                gestartet = app.sicherung.starten(art, "manuell", erzwingen=bool(body.get("erzwingen")),
                                                  neu_anlegen=bool(body.get("neu_anlegen")), neuer_ordner=neuer,
                                                  ziel_vorgabe=str(body.get("ordner") or ""))
            except SI.SicherungsFehler as e:
                raise K.ArchiveError(str(e))
            return self._json({"ok": True, "gestartet": gestartet})
        if path == "/api/sicherung/abbrechen":
            app.sicherung.abbrechen()
            return self._json({"ok": True})
        if path == "/api/ordner-anlegen":                   # 0.2.28: neuen Ordner für das Sicherungsziel anlegen
            try:
                return self._json(SI.ordner_anlegen(body.get("pfad"), body.get("name")))
            except SI.SicherungsFehler as e:
                raise K.ArchiveError(str(e))
        if path == "/api/sicherung/ziel-pruefen":
            a = self._arch()
            ordner = str(body.get("ordner") or "").strip().strip('"')
            try:
                aid = SI.archiv_id(a.root)
            except SI.SicherungsFehler as e:                  # 0.14.9: fehlender Dokumentenordner, nichts wird angelegt
                return self._json({"ok": False, "meldung": str(e)})
            return self._json(SI.ziel_testen(ordner, aid, a.root))
        if path == "/api/sicherung/wh-ziel-pruefen":         # 0.9.18: Zielordner der Wiederherstellung vorab prüfen
            a = self._arch()
            quelle = str(body.get("quelle") or "").strip().strip('"')      # 0.10.32: Ziel aus dem Fenster, ungespeichert
            if not quelle:
                try:
                    quelle = cast(Any, app).sicherung.einst()[0]
                except (KeyError, ValueError):
                    quelle = ""
            if not quelle:
                raise K.ArchiveError(SP.t('pb.047'))
            try:                                      # wie beim Start: findet auch einen USB-Stick mit neuem Laufwerksbuchstaben
                info = SI.ziel_aufloesen(quelle, SI.archiv_id(a.root), bekannt=False, neu_anlegen=False,
                                         fremd_erlaubt=True)          # 0.14.8: auch die Kopie eines anderen Dokumentenordners
            except SI.SicherungsFehler as e:
                return self._json({"ok": False, "art": "keine_sicherung", "meldung": str(e)})
            if info["neu"]:
                return self._json({"ok": False, "art": "keine_sicherung",
                                   "meldung": SP.t('pc.079')})
            erg = SI.wiederherstellung_testen(body.get("ordner"), info["eff"], a.root)
            if info.get("fremd"):
                erg["fremd"] = True
                if erg.get("ok"):
                    erg["meldung"] = (SP.t('pc.080', meldung=str(erg.get('meldung') or ''))).strip()
            return self._json(erg)
        if path == "/api/index/neu":
            app.index_neu_anlegen()
            return self._json({"ok": True})
        if path == "/api/index/rebuild":
            a = self._arch()
            n = a.rebuild_index()
            return self._json({"ok": True, "geaendert": n, "warnungen": list(a.warnings)})
        if path == "/api/stage/commit":
            return self._stage_commit(body)
        if path.startswith("/api/scan/"):
            return self._scan_post(path[len("/api/scan/"):], body)
        if path == "/api/handy/start":
            return self._json(app.handy_start(body.get("adresse", "")))
        if path == "/api/handy/stop":
            return self._json(app.handy_stop())
        if path == "/api/import-folder":
            return self._import_folder(body)
        if path == "/api/jobs/clear":
            app.jobs.clear_finished()
            return self._json({"ok": True})
        m = re.fullmatch(r"/api/jobs/([0-9a-f]{8})/cancel", path)
        if m:
            return self._json({"ok": app.jobs.cancel(m.group(1))})
        if path == "/api/rueckgaengig":
            a = self._arch()
            text = a.rueckgaengig()
            info = a.rueckgaengig_info()
            return self._json({"ok": True, "text": text, "anzahl": info["anzahl"], "naechster": info["text"]})
        m = re.fullmatch(r"/api/doc/([a-z0-9]{4,16})/seiten", path)
        if m:
            a, doc_id = self._arch(), m.group(1)
            seiten, teilen = body.get("seiten"), body.get("teilen") or []
            reihenfolge = body.get("reihenfolge")
            if not isinstance(seiten, list) and not isinstance(reihenfolge, list):
                raise K.ArchiveError("Seitenangaben fehlen.")
            if not isinstance(teilen, list):
                raise K.ArchiveError(SP.t('pb.048'))
            titel = a.get(doc_id).get("titel") or doc_id
            with a.aufzeichnen(_jt(a, "pj.geteilt" if teilen else "pj.seiten", titel=titel), [doc_id]) as v:
                v.pdf_sichern(doc_id)
                if isinstance(seiten, list):
                    r = a.seiten_bearbeiten(doc_id, seiten, teilen)
                else:
                    r = {"meta": a.seiten_umsortieren(doc_id, reihenfolge), "neu": []}
                v.neu.extend(r["neu"])
            meta = r["meta"]
            meta.pop("text", None)
            meta["neu"] = r["neu"]
            return self._json(meta)
        m = re.fullmatch(r"/api/doc/([a-z0-9]{4,16})/version/(\d{8}-\d{6}-[0-9a-f]{4})/restore", path)
        if m:                                       # 0.14.0: Dokument auf einen früheren Stand zurücksetzen
            a, doc_id, vid = self._arch(), m.group(1), m.group(2)
            titel = a.get(doc_id).get("titel") or doc_id
            with a.aufzeichnen(_jt(a, "pj.version_zurueck", titel=titel), [doc_id]) as v:
                v.pdf_sichern(doc_id)               # der heutige Stand bleibt als Version und über „Rückgängig“ erreichbar
                meta = a.version_wiederherstellen(doc_id, vid)
            meta.pop("text", None)
            return self._json(meta)
        if path == "/api/korr_erkennung":           # 0.2.43: Kennzeichen speichern (rückgängig machbar)
            a = self._arch()
            liste = body.get("korrespondenten")
            if not isinstance(liste, list):
                raise K.ArchiveError(SP.t('pb.049'))
            with a.aufzeichnen(_jt(a, "pj.korr_kennzeichen"), []) as v:
                v.korr_sichern()
                a.save_korr_konfig({"korrespondenten": liste})
            return self._json({"ok": True, **a.korr_info()})
        if path == "/api/korr_nachtragen":          # 0.2.43: ausgewählte Vorschläge übernehmen (rückgängig machbar)
            a = self._arch()
            zu = body.get("zuordnung")
            if not isinstance(zu, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in zu.items()):
                raise K.ArchiveError(SP.t('pb.050'))
            with a.aufzeichnen(_jt(a, "pj.korr_eingetragen", n=len(zu)), list(zu)):
                r = a.korr_nachtragen(zu)
            return self._json({"ok": True, **r})
        if path == "/api/themen":
            a = self._arch()
            liste = body.get("themen")
            if not isinstance(liste, list):
                raise K.ArchiveError("Themenliste fehlt.")
            with a.aufzeichnen(_jt(a, "pj.themenliste"), []) as v:
                v.themen_sichern()
                a.save_themen(liste)
            return self._json({"ok": True, "themen": a.themen_info()})
        if path == "/api/themen/umstellen":
            a = self._arch()
            roh = body.get("datei")
            if not isinstance(roh, str) or not roh:
                raise K.ArchiveError(SP.t('pb.051'))
            try:
                daten = base64.b64decode(roh, validate=True)
            except (ValueError, binascii.Error):
                raise K.ArchiveError(SP.t('pb.052'))
            if len(daten) > 2_000_000:
                raise K.ArchiveError(SP.t('pb.053'))
            zuordnung = a.themen_zuordnung_lesen(daten)
            rest = "behalten" if body.get("rest") == "behalten" else "loeschen"
            if body.get("vorschau", True):
                return self._json({"ok": True, **a.themen_umstellen_vorschau(zuordnung, rest)})
            con_ids = a.alle_ids()
            with a.aufzeichnen(_jt(a, "pj.themen_umgestellt", n=len(zuordnung)), con_ids) as v:
                v.regeln_sichern()
                v.themen_sichern()
                r = a.themen_umstellen(zuordnung, rest)
            return self._json({"ok": True, **r})
        if path == "/api/felder":
            a = self._arch()
            akt = str(body.get("aktion") or "")
            fid = str(body.get("feld") or "")
            if akt == "neu":
                name = str(body.get("name") or "")
                with a.aufzeichnen(_jt(a, "pj.feld_angelegt", name=name.strip()), []) as v:
                    v.felder_sichern()
                    neu = a.feld_anlegen(name, str(body.get("art") or ""))
                return self._json({"ok": True, "feld": neu, "felder": a.felder_info()})
            alt = next((d for d in a.load_felder() if d["id"] == fid), None)
            if akt in ("umbenennen", "loeschen") and not alt:
                raise K.ArchiveError(SP.t('pb.054'))
            if akt == "umbenennen":
                with a.aufzeichnen(_jt(a, "pj.feld_umbenannt", alt=alt["name"], neu=str(body.get("name") or "").strip()), []) as v:
                    v.felder_sichern()
                    a.feld_umbenennen(fid, str(body.get("name") or ""))
                return self._json({"ok": True, "felder": a.felder_info()})
            if akt == "reihenfolge":
                ids = body.get("ids")
                if not isinstance(ids, list):
                    raise K.ArchiveError("Reihenfolge fehlt.")
                with a.aufzeichnen(_jt(a, "pj.feld_reihenfolge"), []) as v:
                    v.felder_sichern()
                    a.feld_reihenfolge([str(i) for i in ids])
                return self._json({"ok": True, "felder": a.felder_info()})
            if akt == "loeschen":
                with a.aufzeichnen(_jt(a, "pj.feld_geloescht", name=alt["name"]), a.feld_betroffen(fid)) as v:
                    v.felder_sichern()
                    r = a.feld_loeschen(fid)
                return self._json({"ok": True, **r, "felder": a.felder_info()})
            raise K.ArchiveError("Unbekannte Aktion.")
        if path == "/api/ansichten":
            a = self._arch()
            liste = body.get("ansichten")
            if not isinstance(liste, list):
                raise K.ArchiveError("Ansichtenliste fehlt.")
            text = str(body.get("text") or "")[:120]
            with a.aufzeichnen(text if text else _jt(a, "pj.ansichten"), []) as v:
                v.ansichten_sichern()
                clean = a.save_ansichten(liste)
            return self._json({"ok": True, "ansichten": clean})
        if path == "/api/stammdaten":
            a = self._arch()
            art, alte, neu = str(body.get("art") or ""), body.get("alte"), str(body.get("neu") or "")
            if not isinstance(alte, list):
                raise K.ArchiveError(SP.t('pb.055'))
            namen = {"tag": "begriff.tag", "korrespondent": "begriff.korrespondent", "typ": "begriff.dokumenttyp"}
            if art not in namen:
                raise K.ArchiveError("Unbekannte Art.")
            if not neu.strip():
                text = _jt(a, "pj.stamm_geloescht", begriff=namen[art], liste=alte)
            elif len(alte) > 1:
                text = _jt(a, "pj.stamm_zusammengefuehrt", begriff=namen[art], liste=alte, neu=neu.strip())
            else:
                text = _jt(a, "pj.stamm_umbenannt", begriff=namen[art], liste=alte, neu=neu.strip())
            with a.aufzeichnen(text, a.stammdaten_betroffen(art, alte)) as v:
                v.regeln_sichern()
                v.themen_sichern()
                r = a.stammdaten_aendern(art, alte, neu)
            return self._json({"ok": True, **r})
        if path == "/api/bulk":
            return self._bulk(body)
        m = re.fullmatch(r"/api/doc/([a-z0-9]{4,16})(?:/(delete|restore|purge|reocr|pdfa|rules|tags))?", path)
        if m:
            a, doc_id, act = self._arch(), m.group(1), m.group(2)
            if act in (None, "delete", "restore", "tags", "rules"):
                titel = a.get(doc_id).get("titel") or doc_id
            if act is None:
                with a.aufzeichnen(_jt(a, "pj.angaben", titel=titel), [doc_id]):
                    meta = a.update_meta(doc_id, body)
            elif act == "delete":
                mit = [doc_id]
                if isinstance(body, dict) and body.get("anhaenge"):            # 1.2.0: Anhänge der Mail ebenfalls
                    mit += [x["id"] for x in a.mail_beziehung(doc_id)["anhaenge"] if not x["geloescht"]]
                with a.aufzeichnen(_jt(a, "pj.papierkorb", titel=titel), mit):
                    meta = a.set_deleted(doc_id, True)
                    for i in mit[1:]:
                        a.set_deleted(i, True)
            elif act == "restore":
                with a.aufzeichnen(_jt(a, "pj.wiederhergestellt", titel=titel), [doc_id]):
                    meta = a.set_deleted(doc_id, False)
            elif act == "purge":
                a.purge(doc_id)
                return self._json({"ok": True})
            elif act == "reocr":
                job = Job("ocr", SP.t('bl.job.ocr'), ids=[doc_id])
                app.jobs.submit(job)
                return self._json({"ok": True, "job": job.id})
            elif act == "pdfa":
                job = Job("pdfa", "PDF/A", ids=[doc_id])
                app.jobs.submit(job)
                return self._json({"ok": True, "job": job.id})
            elif act == "tags":
                with a.aufzeichnen(_jt(a, "pj.tags_datei", titel=titel), [doc_id]):
                    a.reread_tags([doc_id])
                meta = a.get(doc_id)
            else:
                with a.aufzeichnen(_jt(a, "pj.regeln", titel=titel), [doc_id]):
                    a.apply_rules([doc_id])
                meta = a.get(doc_id)
            meta.pop("text", None)
            return self._json(meta)
        self._err(404, SP.t('bl.err.nicht_gefunden'))

    def _bulk(self, body):
        a = self._arch()
        roh = body.get("ids") or []
        if not isinstance(roh, list):                  # 0.3.0
            raise K.ArchiveError(SP.t('pb.056'))
        ids = [i for i in roh if isinstance(i, str) and re.fullmatch(r"[a-z0-9]{4,16}", i)]
        act, val = body.get("aktion"), body.get("wert")
        if not ids:
            raise K.ArchiveError(SP.t('pb.057'))
        texte = {k: _jt(a, "pj.b_" + k, dok=len(ids)) for k in (
            "tags_hinzu", "tags_entfernen", "korrespondent", "typ", "papierkorb", "wiederherstellen", "regeln",
            "tags_einlesen", "erledigt", "zu_pruefen", "faellig_erledigt", "faellig_offen")}
        if act in ("tags_hinzu", "tags_entfernen"):
            tags = [t.strip() for t in re.split(r"[,\n]", str(val or "")) if t.strip()]
            if not tags:
                raise K.ArchiveError(SP.t('tag.mindestens_einen'))
            with a.aufzeichnen(texte[act], ids):
                r = a.bulk_update(ids, **({"add_tags": tags} if act == "tags_hinzu" else {"remove_tags": tags}))
        elif act == "korrespondent":
            with a.aufzeichnen(texte[act], ids):
                r = a.bulk_update(ids, korrespondent=str(val or ""))
        elif act == "typ":
            with a.aufzeichnen(texte[act], ids):
                r = a.bulk_update(ids, typ=str(val or ""))
        elif act == "feld":
            opt = val if isinstance(val, dict) else {}
            fid = str(opt.get("feld") or "")
            d = next((x for x in a.load_felder() if x["id"] == fid), None)
            if not d:
                raise K.ArchiveError(SP.t('pb.058'))
            wert = a.feld_wert_pruefen(d, opt.get("wert"))          # Fehler vor jeder Änderung
            texte[act] = _jt(a, "pj.b_feld_geleert" if wert is None else "pj.b_feld_gesetzt", dok=len(ids), name=d["name"])
            with a.aufzeichnen(texte[act], ids):
                r = a.bulk_update(ids, felder={fid: wert})
        elif act in ("erledigt", "zu_pruefen"):
            with a.aufzeichnen(texte[act], ids):
                r = a.bulk_update(ids, pruefen=(act == "zu_pruefen"))
        elif act in ("faellig_erledigt", "faellig_offen"):
            with a.aufzeichnen(texte[act], ids):
                r = a.bulk_update(ids, faellig_erledigt=(act == "faellig_erledigt"))
        elif act in ("papierkorb", "wiederherstellen"):
            n, err = 0, []
            with a.aufzeichnen(texte[act], ids):
                for i in ids:
                    try:
                        a.set_deleted(i, act == "papierkorb")
                        n += 1
                    except K.ArchiveError as e:
                        err.append(f"{i}: {e}")
            r = {"geaendert": n, "fehler": err}
        elif act == "purge":                                        # endgültig: nicht rückgängig zu machen
            n, err = 0, []
            for i in ids:
                try:
                    a.purge(i)
                    n += 1
                except K.ArchiveError as e:
                    err.append(f"{i}: {e}")
            r = {"geaendert": n, "fehler": err}
        elif act == "zusammenfuegen":
            opt = val if isinstance(val, dict) else {}
            with a.aufzeichnen(_jt(a, "pj.b_zusammengefuegt", dok=len(ids)), ids) as v:
                m = a.merge_documents(ids, titel=str(opt.get("titel") or ""),
                                      alte_in_papierkorb=bool(opt.get("alte_in_papierkorb", True)))
                v.neu.append(m["id"])
            r = {"geaendert": len(ids), "fehler": [], "neu": m["id"]}
        elif act == "regeln":
            with a.aufzeichnen(texte[act], ids):
                r = {"geaendert": a.apply_rules(ids), "fehler": []}
        elif act == "tags_einlesen":
            with a.aufzeichnen(texte[act], ids):
                r = {"geaendert": a.reread_tags(ids), "fehler": []}
        elif act == "pdfa":
            job = Job("pdfa", f"PDF/A ({len(ids)})", ids=ids)
            self.app.jobs.submit(job)
            r = {"geaendert": 0, "fehler": [], "job": job.id}
        elif act == "reocr":
            job = Job("ocr", SP.t('bl.job.ocr_n', n=len(ids)), ids=ids)
            self.app.jobs.submit(job)
            r = {"geaendert": 0, "fehler": [], "job": job.id}
        else:
            raise K.ArchiveError("Unbekannte Aktion.")
        self._json({"ok": True, **r})

    # Upload (in Zwischenablage-Ordner) -------------------------------------------------------------
    def _stage(self, session, name, mtime=""):
        self._arch()
        if not re.fullmatch(r"[a-f0-9]{8,32}", session or ""):
            return self._err(400, SP.t('pc.101'), close=True)
        name = Path(urllib.parse.unquote(name or "")).name
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .") or "datei"
        try:
            n = int(self.headers.get("Content-Length", ""))
        except ValueError:
            return self._err(411, "Content-Length fehlt.", close=True)
        if n <= 0 or n > MAX_UPLOAD:
            return self._err(413, SP.t('pc.102'), close=True)
        d = self.app.stage_dir / session
        d.mkdir(parents=True, exist_ok=True)
        idx = len(list(d.iterdir())) + 1
        target = d / f"{idx:04d}__{name}"
        got = 0
        try:
            with open(target, "wb") as f:
                while got < n:
                    chunk = self.rfile.read(min(1024 * 1024, n - got))
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
                    self._rest = n - got
        except OSError as e:
            target.unlink(missing_ok=True)
            return self._err(507, SP.t('bl.err.speichern', e=str(e)), close=True)
        if got != n:
            target.unlink(missing_ok=True)
            self.close_connection = True
            return
        # Der Browser kennt das Änderungsdatum der Datei (File.lastModified, Millisekunden) – ohne diese Angabe
        # trüge jede hochgeladene Datei das heutige Datum (Ersatz für ein fehlendes Datum im Text).
        try:
            ms = int(mtime or 0)
        except (ValueError, TypeError):
            ms = 0
        if ms:
            sek = ms / 1000.0
            if 631152000 <= sek <= time.time() + 86400:      # 1990 bis morgen
                try:
                    os.utime(target, (sek, sek))
                except OSError:
                    pass
        self._json({"ok": True, "name": name})

    def _stage_commit(self, body, scan=False):
        self._arch()                                   # prüft nur, dass ein Archiv geöffnet ist
        session = str(body.get("session") or "")
        if not re.fullmatch(r"[a-f0-9]{8,32}", session):
            raise K.ArchiveError(SP.t('pb.059'))
        d = self.app.stage_dir / session
        if not d.is_dir():
            raise K.ArchiveError(SP.t('bl.err.keine_uploads'))
        quelle = body.get("quelle") if body.get("quelle") in K.QUELLEN else ""
        items = []
        for p in sorted(d.iterdir()):
            name = p.name.split("__", 1)[-1]
            items.append({"path": p, "name": name, "quelle": quelle or (
                "Foto" if Path(name).suffix.lower() in K.SUPPORTED_IMAGE_EXT else "Datei")})
        if not items:
            shutil.rmtree(d, ignore_errors=True)
            raise K.ArchiveError(SP.t('pb.060'))
        job = Job("upload", SP.t('bl.job.import', n=len(items)), items=items,
                  opts={"zusammenfassen": bool(body.get("zusammenfassen")), "quelle": quelle or "Foto", "scan": bool(scan)},
                  cleanup=d)
        self.app.jobs.submit(job)
        self._json({"ok": True, "job": job.id, "anzahl": len(items)})

    # Scannen (0.10.0) ------------------------------------------------------------------------------
    def _scan_get(self, aktion, q1):
        dienst = self.app.scan_dienst()
        if aktion == "optionen":
            return self._json(dienst.optionen())
        if aktion == "status":
            return self._json(dienst.fortschritt(q1("id")))
        if aktion == "seite":
            try:
                breite = int(q1("w", "0") or 0)
            except ValueError:
                breite = 0
            anp = {n: q1(n[:1], "0") for n in ("helligkeit", "kontrast", "gamma")}      # Abfrage: h, k, g
            daten = dienst.seite(q1("id"), q1("nr"), breite, anp)
            return self._send(200, daten, "image/jpeg", {"Cache-Control": "no-store"})
        raise K.NotFound("Unbekannte Anfrage.")

    def _scan_post(self, aktion, body):
        dienst = self.app.scan_dienst()
        if aktion == "suchen":
            return self._json(dienst.suchen())
        if aktion == "pruefen":
            return self._json(dienst.pruefen(body.get("adresse"), body.get("port"), body.get("https")))
        if aktion == "vertrauen":
            return self._json(dienst.vertrauen(body.get("adresse"), body.get("port"), body.get("fingerprint")))
        if aktion == "zertifikat-vergessen":
            return self._json(dienst.zertifikat_vergessen())
        if aktion == "start":
            return self._json(dienst.start(body))
        if aktion == "abbrechen":
            return self._json(dienst.abbrechen(str(body.get("id") or "")))
        if aktion == "verwerfen":
            return self._json(dienst.verwerfen(str(body.get("id") or "")))
        if aktion == "hintergrund":                        # 0.14.8: Fenster während des Scans geschlossen
            return self._json(dienst.hintergrund(str(body.get("id") or "")))
        if aktion == "erledigt":                           # 0.14.8: Hintergrund-Scan gescheitert, gemeldet
            return self._json(dienst.erledigt(str(body.get("id") or "")))
        if aktion == "uebernehmen":
            session = dienst.uebernehmen(str(body.get("id") or ""), body.get("auswahl"), body.get("anpassung"))
            return self._stage_commit({"session": session, "quelle": "Scanner", "zusammenfassen": True}, scan=True)
        raise K.NotFound("Unbekannte Anfrage.")

    def _import_folder(self, body):
        self._arch()
        p = Path(str(body.get("pfad") or "").strip().strip('"'))
        if not p.is_dir():
            s = str(p)
            raise K.ArchiveError(SP.t('pb.061', w=s if len(s) <= 300 else s[:150] + ' … ' + s[-60:]))
        root = self.app.archive.root.resolve()
        try:
            rp = p.resolve()
            if rp == root or root in rp.parents:
                raise K.ArchiveError(SP.t('pb.062'))
        except OSError:
            pass
        skip_dirs = []
        files = K.list_import_files(p, recursive=bool(body.get("rekursiv", True)),
                                    skip_seitenordner=bool(self.app.settings["bilder_seitenordner_ueberspringen"]),
                                    skipped=skip_dirs)
        vorab = []
        for d in skip_dirs:
            n_in = len(K.list_import_files(d))
            vorab.append({"status": "uebersprungen", "name": d.name,
                          "meldung": SP.t('bl.skip_webseite', n=n_in)})
        if not files:
            if skip_dirs:
                raise K.ArchiveError(SP.t('pb.063'))
            raise K.ArchiveError(SP.t('pb.064'))
        quelle = body.get("quelle") if body.get("quelle") in K.QUELLEN else "Ordner"
        ft = bool(self.app.settings["tags_aus_ordnern"])
        items = [{"path": f, "name": f.name, "quelle": quelle, "quell_pfad": str(f),
                  "tags": K.folder_tags(p, f) if ft else []} for f in files]
        self.app.quellordner_merken(p)
        job = Job("ordner", SP.t('bl.job.ordner', name=p.name, n=len(items)), items=items, opts={"vorab": vorab})
        self.app.jobs.submit(job)
        self._json({"ok": True, "job": job.id, "anzahl": len(items)})


# ────────────────────────────────────────────────────────────────────────────
#  Start / Browser
# ────────────────────────────────────────────────────────────────────────────

def make_server(app, port=0):
    handler = type("BoundHandler", (Handler,), {"app": app})
    srv = ThreadingHTTPServer(("127.0.0.1", port), handler)
    srv.daemon_threads = True
    app.port = srv.server_address[1]
    return srv


BROWSER_NAMEN = {"chromium": "Chromium", "chrome": "Google Chrome", "edge": "Microsoft Edge",
                 "firefox": "Firefox", "standard": "Standardbrowser (Tab)"}
BROWSER_FALLBACK = ("chromium", "chrome", "firefox", "edge")      # Edge zuletzt
LETZTER_START = {}      # Was open_ui zuletzt getan hat (für Systemprüfung/Protokoll)


def _linux_browser_aus_desktopname(name):
    """1.4.0: ordnet den Namen der .desktop-Datei (z. B. „org.mozilla.firefox.desktop“) einer Browserart zu; sonst ""."""
    n = str(name).strip().lower()
    for kind, merkmal in (("firefox", "firefox"), ("chromium", "chromium"), ("chrome", "google-chrome"),
                          ("edge", "microsoft-edge"), ("edge", "msedge")):
        if merkmal in n:
            return kind
    return ""


def _linux_default_browser():
    """1.4.0: Standardbrowser unter Linux über `xdg-settings get default-web-browser`; ohne das Programm oder bei Fehler ""."""
    exe = K.programm_suchen("xdg-settings")
    if not exe:
        return ""
    try:
        r = subprocess.run([exe, "get", "default-web-browser"], capture_output=True, text=True, timeout=3, check=False,  # nosec B603
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return ""
    return _linux_browser_aus_desktopname(r.stdout) if r.returncode == 0 else ""


def _win_default_browser():
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice")
        prog, _ = winreg.QueryValueEx(key, "ProgId")
        prog = str(prog).lower()
        if "firefox" in prog:
            return "firefox"
        if "chromium" in prog:
            return "chromium"
        if "chrome" in prog:
            return "chrome"
        if "msedge" in prog or "edge" in prog:
            return "edge"
    except Exception:
        pass
    return ""


def _browser_exe(kind, custom=""):
    """Programmdatei des Browsers (eigener Pfad hat Vorrang) oder None."""
    if custom:
        return str(custom) if Path(custom).is_file() else None
    cands = []
    env = os.environ.get
    if os.name == "nt":
        pf, pf86, la = env("ProgramFiles", ""), env("ProgramFiles(x86)", ""), env("LOCALAPPDATA", "")
        table = {
            "edge": [(pf86, "Microsoft/Edge/Application/msedge.exe"), (pf, "Microsoft/Edge/Application/msedge.exe")],
            "chrome": [(pf, "Google/Chrome/Application/chrome.exe"), (pf86, "Google/Chrome/Application/chrome.exe"),
                       (la, "Google/Chrome/Application/chrome.exe")],
            "chromium": [(la, "Chromium/Application/chrome.exe"), (pf, "Chromium/Application/chrome.exe"),
                         (pf86, "Chromium/Application/chrome.exe")],
            "firefox": [(pf, "Mozilla Firefox/firefox.exe"), (pf86, "Mozilla Firefox/firefox.exe"),
                        (la, "Mozilla Firefox/firefox.exe")],
        }
        cands = [Path(b) / r for b, r in table.get(kind, []) if b]
    else:
        names = {"edge": ["microsoft-edge", "microsoft-edge-stable"],
                 "chrome": ["google-chrome", "google-chrome-stable"],
                 "chromium": ["chromium", "chromium-browser"],
                 "firefox": ["firefox"]}
        cands = [Path(w) for n in names.get(kind, []) if (w := K.programm_suchen(n))]
    for c in cands:
        if c.is_file():
            return str(c)
    return None


def browsers_found(custom=""):
    """Alle gefundenen Browser {kind: exe} (für die Systemprüfung); `custom` gilt hier nicht."""
    return {k: _browser_exe(k) for k in ("chromium", "chrome", "edge", "firefox")}


def browser_plan(setting, custom=""):
    """Reihenfolge der Startversuche als Liste (kind, exe). Der gewählte Browser steht vorn (mit eigenem
    Pfad, falls angegeben); danach folgen die übrigen gefundenen (Edge zuletzt)."""
    if setting == "standard":
        return []
    first = []
    if setting in BROWSER_FALLBACK:
        first = [setting]
    elif setting == "auto":
        d = _win_default_browser() if os.name == "nt" else _linux_default_browser()
        first = [d] if d else []
    order = first + [k for k in BROWSER_FALLBACK if k not in first]
    plan = []
    for k in order:
        exe = _browser_exe(k, custom if (k == setting and custom) else "")
        if exe:
            plan.append((k, exe))
    return plan


def chromium_profil_args():
    """1.4.0: Eigenes Browserprofil für das App-Fenster (Chromium, Chrome, Edge). Anlass (Linux, 10.12.2026): Im gemeinsamen
    Alltagsprofil kamen Werbemeldungen einer Website, Erweiterungen und der Übersetzungshinweis ins Programmfenster.
    Das Profil liegt im Datenordner des Programms; ohne Schreibrecht dort startet der Browser wie bisher mit dem Alltagsprofil."""
    try:
        p = K.data_dir() / "browser-profil"
        p.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        K.log(f"Eigenes Browserprofil nicht anlegbar, Alltagsprofil wird benutzt: {e}")
        return []
    return [f"--user-data-dir={p}", "--no-first-run", "--no-default-browser-check", "--disable-features=Translate,TranslateUI"]   # 1.7.1: ein einziger Schalter (bei mehreren gilt nur der letzte)


def _ist_windows():
    return os.name == "nt"


def hinweis_ohne_app_modus(setting, info, plan):
    """1.4.0: Läuft die Oberfläche in einem normalen Browserfenster mit Tabs (Firefox oder Standardbrowser), obwohl der Nutzer
    keinen Browser festgelegt hat, sagt der Hinweis, wie er das Fenster ohne Tabs bekommt. Wer Firefox oder „standard“
    ausdrücklich wählt, bekommt keinen Hinweis. Das Programm installiert selbst nichts."""
    if setting in ("firefox", "standard") or info["kind"] in ("chromium", "chrome", "edge"):
        return ""
    andere = [k for k, _ in plan if k in ("chromium", "chrome", "edge")]
    if andere:
        return SP.t('browser.hinweis_wechseln', name=BROWSER_NAMEN.get(andere[0], andere[0]))
    return SP.t('browser.hinweis_ohne_win' if _ist_windows() else 'browser.hinweis_ohne_lin')


def open_ui(url, setting="auto", custom=""):
    """Öffnet die Oberfläche. Rückgabe/LETZTER_START: {"kind", "exe", "gewaehlt", "modus", "hinweis"}."""
    info = {"kind": "standard", "exe": "", "gewaehlt": setting, "modus": "tab", "hinweis": ""}
    plan = browser_plan(setting, custom)
    for kind, exe in plan:
        try:
            if kind == "firefox":
                subprocess.Popen([exe, "-new-window", url], **K._subprocess_kwargs())
                info["modus"] = "fenster"
            else:
                subprocess.Popen([exe, *chromium_profil_args(), f"--app={url}", "--window-size=1440,920"], **K._subprocess_kwargs())
                info["modus"] = "app-fenster"
            info.update(kind=kind, exe=exe)
            break
        except OSError as e:
            K.log(f"Browser {kind} ({exe}) ließ sich nicht starten: {e}")
    else:
        webbrowser.open(url)
    if setting not in ("auto", "standard") and info["kind"] != setting:
        info["hinweis"] = SP.t('bl.browser.ersatz', a=BROWSER_NAMEN.get(setting, setting), b=BROWSER_NAMEN.get(info['kind'], info['kind']))
    zusatz = hinweis_ohne_app_modus(setting, info, plan)
    if zusatz:
        info["hinweis"] = (info["hinweis"] + " " + zusatz).strip()
    K.log(f"Fenster geöffnet: Auswahl={setting}, gestartet={info['kind']} ({info['exe'] or 'Standardbrowser'}), "
          f"Modus={info['modus']}" + (f" – {info['hinweis']}" if info["hinweis"] else ""))
    LETZTER_START.clear()
    LETZTER_START.update(info)
    return info


def seite_im_browser(datei, setting="auto", custom=""):
    """1.13.0 (Meldung Nutzer, Debian 13/KDE, 26.12.2026: Klick auf „Inhaltsverzeichnis öffnen“ öffnet die Seite unbemerkt im Hintergrund): öffnet eine eigene
    HTML-Datei in einem neuen Fenster des Browsers, in dem auch das Programmfenster läuft (ab 1.13.1 auch unter Windows). `xdg-open` nimmt den
    Standardbrowser; ist der schon offen, kommt dort nur ein Tab hinzu, ohne dass das Fenster nach vorn kommt. False: kein Browser gefunden oder
    keiner ließ sich starten (der Aufrufer nimmt dann das Standardprogramm).
    Windows: Der Endcode beim Übergeben an ein laufendes Fenster ist nicht zugesichert; ein gelungener Start gilt dort als geöffnet, wie in open_ui."""
    url = Path(datei).absolute().as_uri()
    for kind, exe in browser_plan(setting, custom):
        cmd = [exe, "-new-window", url] if kind == "firefox" else [exe, *chromium_profil_args(), "--new-window", url]
        try:
            proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,   # nosec B603
                                    start_new_session=not _ist_windows())
        except OSError as e:
            K.log(f"Seite im Browser: {kind} ({exe}) ließ sich nicht starten: {e}")
            continue
        try:
            rc = proc.wait(timeout=PL.WARTE_S)      # läuft schon ein Fenster, übergibt der Browser die Seite und endet sofort mit 0
        except subprocess.TimeoutExpired:
            rc = 0
        if rc == 0 or _ist_windows():
            K.log(f"Seite im Browser geöffnet: {kind} ({exe}), Endcode {rc}")
            return True
        K.log(f"Seite im Browser: {kind} ({exe}) endete mit Code {rc}")
    return False


def _instance_file():
    return K.data_dir() / "instance.json"


def _instance_request(info, path, method="GET", timeout=3, daten=None):
    req = urllib.request.Request(f"http://127.0.0.1:{int(info['port'])}{path}", method=method,
                                 data=(json.dumps(daten).encode("utf-8") if daten is not None else b"{}")
                                 if method == "POST" else None,
                                 headers={"X-BB-Token": info["token"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def fenster_schon_offen(info, ziel=None):
    """0.9.18: Zweiter Start bei laufender Instanz: Gibt es dort schon ein Fenster, wird es nach vorn geholt
    (bzw. – geht das nicht – am Symbol gemeldet) und True geliefert; der Aufrufer öffnet dann nichts.
    Ältere Instanz ohne diesen Endpunkt oder Fehler → False (wie bisher: Fenster öffnen).
    0.9.20: Maßgeblich ist, ob wirklich ein Fenster da ist (Windows: Suche nach dem Fenstertitel). Ein Fenster im
    Hintergrund oder minimiert meldet sich beim Server oft nur noch selten (der Browser bremst es aus); wer nur
    nach den Meldungen urteilt, öffnete dann ein zweites Fenster."""
    try:
        offen = bool(_instance_request(info, "/api/zweitstart", "POST", daten={"ziel": ziel}).get("offen"))
    except Exception:
        offen = False
    try:
        vorn = T.fenster_nach_vorn()
    except Exception:
        K.log("Fenster nach vorn holen fehlgeschlagen", exc=True)
        vorn = False
    K.log(f"Zweitstart: Server meldet Fenster {'offen' if offen else 'nicht offen'}; Fenster gefunden und nach vorn geholt: {'ja' if vorn else 'nein'}")
    if not offen:
        return bool(vorn)           # Server kennt kein Fenster – gefunden wurde trotzdem eins (und nach vorn geholt)
    if not vorn:
        try:
            _instance_request(info, "/api/zweitstart", "POST", daten={"ziel": ziel, "melden": True})
        except Exception:
            pass
    return True


INSTANZ_WARTEZEIT_S = 25        # so lange wartet der Start auf das Ende einer alten Instanz
INSTANZ_SICHERUNG_MAX_S = SI.SICHERUNG_ENDE_MAX_S + 60     # 0.14.5: … oder so lange, solange sie beim Beenden sichert


def _pid_laeuft(pid):
    """Läuft der Prozess mit dieser Nummer noch? (Windows: über die Windows-Schnittstelle – os.kill würde
    dort den Prozess beenden.)"""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.OpenProcess.restype = ctypes.c_void_p
            k32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
            k32.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
            k32.CloseHandle.argtypes = [ctypes.c_void_p]
            h = k32.OpenProcess(0x1000, 0, pid)         # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return ctypes.get_last_error() == 5     # 5 = Zugriff verweigert (Prozess existiert), sonst weg
            try:
                code = ctypes.c_ulong()
                if k32.GetExitCodeProcess(h, ctypes.byref(code)):
                    return code.value == 259            # STILL_ACTIVE
                return True
            finally:
                k32.CloseHandle(h)
        except Exception:
            return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


SI.pid_laeuft = _pid_laeuft         # Sicherung: erkennt verwaiste Sperrdateien dieses Rechners


def _warte_auf_ende(info, max_s=None):
    """Wartet, bis die alte Instanz WIRKLICH beendet ist: ihr Server antwortet nicht mehr UND der Prozess
    ist weg (erst dann hat er die Index-Datei freigegeben). True = beendet, False = Zeit abgelaufen.
    0.14.5 (Review C3, F1): Meldet die alte Instanz „beendet sich“ (Sicherung beim Beenden läuft), wartet der Start bis
    INSTANZ_SICHERUNG_MAX_S und zeigt das einmal an – bis 0.14.4 startete er nach 25 s parallel zur alten Instanz."""
    limit = INSTANZ_WARTEZEIT_S if max_s is None else max_s
    t0 = time.monotonic()
    gemeldet = False
    while True:
        try:
            alive = _instance_request(info, "/api/alive", timeout=1)
            antwortet = True
        except Exception:
            alive, antwortet = {}, False
        if not antwortet and not _pid_laeuft(info.get("pid")):
            K.log(f"Alte Instanz beendet (nach {time.monotonic() - t0:.1f} s)")
            return True
        if antwortet and alive.get("beendet_sich") and max_s is None:
            limit = max(limit, INSTANZ_SICHERUNG_MAX_S)
            if not gemeldet:
                gemeldet = True
                K.log(f"Alte Instanz sichert beim Beenden – Start wartet bis zu {INSTANZ_SICHERUNG_MAX_S:.0f} s")
                T.meldung(SP.t('tray.startet_gleich_titel', app=K.APP_NAME, ver=K.VERSION),
                          SP.t('tray.startet_gleich', alt=alive.get('version') or '', app=K.APP_NAME, ver=K.VERSION))
        if time.monotonic() - t0 >= limit:
            K.log(f"Alte Instanz läuft nach {limit:.0f} s noch (Server: {'ja' if antwortet else 'nein'}, "
                  f"Prozess {info.get('pid')}) – der Start geht trotzdem weiter")
            return False
        time.sleep(0.2)


def _try_existing_instance():
    """Läuft schon eine Instanz derselben Version? Dann nur deren Fenster öffnen.
    Läuft eine Instanz einer ANDEREN Version (z. B. nach einem Update ohne Beenden), wird sie beendet und
    ersetzt – sonst würde der alte Programmcode mit den neuen Dateien arbeiten. Läuft dort gerade ein
    Import, bleibt die alte Instanz bestehen (nichts wird abgebrochen)."""
    try:
        info = json.loads(_instance_file().read_text(encoding="utf-8"))
        alive = _instance_request(info, "/api/alive", timeout=2)
        if alive.get("app") != K.APP_NAME:
            return None
        if alive.get("beendet_sich"):                   # 0.14.5 (Review C3, F1): sie beendet sich gerade – abwarten
            K.log(f"Laufende Instanz {alive.get('version')} beendet sich gerade – Start wartet")
            _warte_auf_ende(info)
            return None
        if alive.get("version") == K.VERSION:
            return info
        lv = K.version_tupel(alive.get("version"))
        if lv and lv > K.version_tupel(K.VERSION):
            # 0.14.5 (Review C3, F2): Eine NEUERE Fassung läuft (z. B. alte Verknüpfung oder alte EXE gestartet). Bis 0.14.4
            # wurde sie still beendet und die ältere lief weiter – ein Rückfall ohne Rückfrage (Entscheidung E-C2-1).
            K.log(f"Neuere Version {alive.get('version')} läuft bereits – sie bleibt, die gestartete {K.VERSION} endet")
            try:
                _instance_request(info, "/api/aelter_gestartet", "POST", daten={"version": K.VERSION})
            except Exception:
                pass
            return info
        try:
            busy = any(j.get("state") in ("wartet", "laeuft")
                       for j in _instance_request(info, "/api/state").get("jobs", []))
        except Exception:
            busy = False
        if busy:
            K.log(f"Ältere Version {alive.get('version')} läuft noch (Import aktiv) – wird weiterverwendet")
            return info
        K.log(f"Ältere Version {alive.get('version')} läuft noch – wird beendet und durch {K.VERSION} ersetzt")
        try:
            _instance_request(info, "/api/quit", "POST")
        except Exception:
            pass
        _warte_auf_ende(info)                       # bis die alte Instanz wirklich weg ist (Prozess + Index-Datei frei)
        return None
    except Exception:
        pass
    return None


def _say(msg):
    try:
        if sys.stdout:
            print(msg)
    except Exception:
        pass


def run_check():
    app = App()
    app.startup()
    info = app.systemcheck()
    _say(f"{K.APP_NAME} {VERSION} – Systemprüfung")
    _say(f"Python {info['python']}  SQLite {info['sqlite']}  FTS5: {'ja' if info['fts5'] else 'NEIN'}")
    for k, v in info["module"].items():
        _say(f"  {k}: {v or 'FEHLT'}")
    o = info["ocr"]
    _say(f"Tesseract: {o['exe'] or 'nicht gefunden'} {o['version']}  Sprache: {o['sprache'] or '-'}")
    for h in info["hinweise"]:
        _say(" * " + h)
    fehlend = [c for c in info["komponenten"] if c["status"] != "ok"]
    if fehlend:
        _say("")
        _say("Fehlende bzw. optionale Komponenten und Download-Links:")
        for c in fehlend:
            _say(f"  - {c['name']} [{c['status']}]: {c['zweck']}")
            if c.get("anleitung"):
                _say(f"      {c['anleitung']}")
            if c.get("befehl"):
                _say(f"      Installieren mit: {c['befehl']}")
            for l in c["links"]:
                _say(f"      {l['text']}: {l['url']}")
    return 0 if (info["fts5"] and info["module"]["Pillow"] and info["module"]["pypdfium2"]
                 and info["module"]["pypdf"]) else 1


def versionsdatei_schreiben(ziel, dringend=False, download_exe="", download_zip="", download_deb=""):
    """0.5.0: <key>_version.json für die Website (Format „replikant-version“) aus README.md („Neu in …“) und CHANGELOG.md.
    Ist ZIEL ein Ordner, wird die Datei darin unter ihrem Standardnamen angelegt."""
    ordner = Path(__file__).resolve().parent
    try:
        text = (ordner / "CHANGELOG.md").read_text(encoding="utf-8")
        readme = (ordner / "README.md").read_text(encoding="utf-8")
    except OSError as e:
        _say(f"README.md/CHANGELOG.md nicht lesbar: {e}")
        return 1
    daten = U.versionsdatei_erzeugen(text, readme_text=readme, dringend=dringend, download_exe=download_exe,
                                     download_zip=download_zip, download_deb=download_deb)
    z = Path(ziel)
    if z.is_dir():
        z = z / f"{U.KEY}_version.json"
    K.write_json_atomic(z, daten)
    _say(f"Versionsdatei geschrieben: {z} (Version {daten['version']}, {len(daten['neu'])} Neuerungen)")
    return 0


def pakete_check():
    """0.3.0: für start_babierlos.bat – 0 = alle Pflichtpakete in Mindestversion vorhanden, sonst 1."""
    schlecht = 0
    for pk in K.pakete_pruefen():
        if pk["status"] in ("fehlt", "veraltet"):
            schlecht += 1
            _say(f"  {pk['name']}: {pk['installiert'] or 'fehlt'} (mindestens {pk['mindest']})")
    return 1 if schlecht else 0


def main(argv=None):
    av = sys.argv[1:] if argv is None else list(argv)
    if av[:1] == ["--regex-worker"] and len(av) == 3:               # Hilfsprozess für RegEx-Test/-Zählung (0.2.31)
        return K.regex_worker_main(av[1], av[2])
    ap = argparse.ArgumentParser(description=f"{K.APP_NAME} {VERSION} – Dokumentenarchiv")
    ap.add_argument("--archiv", help="Archivordner (überschreibt die gespeicherte Einstellung)")
    ap.add_argument("--no-browser", action="store_true", help="Fenster nicht automatisch öffnen")
    ap.add_argument("--check", action="store_true", help="Systemprüfung ausgeben und beenden")
    ap.add_argument("--version", action="store_true")
    ap.add_argument("--pakete", action="store_true", help="Python-Pakete prüfen (Rückgabe 1 = fehlt/veraltet)")
    ap.add_argument("--versionsdatei", metavar="ZIEL",
                    help="Versionsdatei für die Website schreiben (babierlos_bl_version.json, aus README.md/CHANGELOG.md)")
    ap.add_argument("--dringend", action="store_true",
                    help="mit --versionsdatei: als wichtiges Update kennzeichnen (Hinweis im Programm nicht dauerhaft ausblendbar)")
    ap.add_argument("--download-exe", metavar="URL", default="", help="mit --versionsdatei: Adresse der fertigen EXE")
    ap.add_argument("--download-zip", metavar="URL", default="", help="mit --versionsdatei: Adresse des ZIPs")
    ap.add_argument("--download-deb", metavar="URL", default="", help="mit --versionsdatei: Adresse der .deb")
    ap.add_argument(T.TRAY_ARG, dest="tray", action="store_true",
                    help="Ohne Fenster starten, nur Symbol im Infobereich (für „Mit Windows starten“)")
    args = ap.parse_args(argv)
    if args.version:
        _say(f"{K.APP_NAME} {VERSION}" + (f" „{K.VERSION_LABEL}“" if K.VERSION_LABEL else ""))
        return 0
    if args.pakete:
        return pakete_check()
    if args.versionsdatei:
        return versionsdatei_schreiben(args.versionsdatei, args.dringend, args.download_exe, args.download_zip,
                                      args.download_deb)
    if args.check:
        return run_check()
    if not args.no_browser:
        inst = _try_existing_instance()
        if inst and args.tray:
            K.log("Start im Infobereich: Programm läuft bereits – nichts zu tun")
            return 0
        if inst:
            s = K.Settings()
            if fenster_schon_offen(inst):
                K.log("Zweiter Start: Das Fenster ist schon offen – kein weiteres geöffnet")
                return 0
            open_ui(zweitstart_url(inst), s["browser"], s["browser_pfad"])
            return 0
    settings = K.Settings()
    if args.archiv:
        settings.update({"archiv_pfad": args.archiv})
    app = App(settings)
    app.startup(anlegen=bool(args.archiv))
    srv = make_server(app)
    inst_file = _instance_file()
    inst_file.write_text(json.dumps({"port": app.port, "token": app.token, "pid": os.getpid()}),
                         encoding="utf-8")

    def _cleanup():
        try:
            info = json.loads(inst_file.read_text(encoding="utf-8"))
            if info.get("pid") == os.getpid():
                inst_file.unlink()
        except Exception:
            pass
    atexit.register(_cleanup)
    K.log(f"{K.APP_NAME} {VERSION} gestartet auf Port {app.port}")
    app.watcher.start()
    app.sicherung.start()
    threading.Thread(target=srv.serve_forever, daemon=True, name="http").start()
    tray_starten(app)
    app.update.melden = lambda v, text: app.tray and app.tray.hinweis(SP.t('tray.update_verfuegbar', app=K.APP_NAME, v=v), text)
    app.update.start()
    threading.Thread(target=app.monitor, daemon=True, name="monitor").start()
    if args.no_browser:
        _say(app.start_url())
        _say(f"(Die Adresse gilt einmal und {STARTCODE_S} Sekunden.)")
    elif args.tray and app.tray:
        K.log("Gestartet ohne Fenster – Symbol im Infobereich (Mit Windows starten)")
    else:
        if args.tray:
            K.log("Symbol im Infobereich nicht verfügbar – Fenster wird stattdessen geöffnet")
        app.fenster_anfordern()
        open_ui(app.start_url(), settings["browser"], settings["browser_pfad"])
    try:
        app.quit_flag.wait()
    except KeyboardInterrupt:
        pass
    beenden(app, srv, _cleanup)
    return 0


def tray_starten(app):
    """0.4.0: Symbol im Infobereich und Autostart-Eintrag nach einem Update nachziehen. Unter Windows das Symbol über die
    Windows-Schnittstelle (babierlos_tray.Tray), unter Linux seit 1.4.0 über StatusNotifierItem (babierlos_tray_linux.LinuxTray,
    braucht das Paket jeepney). Fehler hier dürfen das Programm nie verhindern."""
    try:
        app.autostart_umgestellt = T.autostart_nachziehen()
    except Exception:
        K.log("Autostart-Eintrag nicht prüfbar", exc=True)
    tray_klasse: Any
    if T.IST_WINDOWS:
        tray_klasse = T.Tray
    else:
        try:
            import babierlos_tray_linux as TL
            tray_klasse = TL.LinuxTray if TL.JEEPNEY_DA else None
        except Exception:
            K.log("Symbol im Infobereich (Linux) nicht ladbar", exc=True)
            tray_klasse = None
        if tray_klasse is None:
            K.log("Kein Symbol im Infobereich: Paket jeepney fehlt (pip install jeepney)")
            return None

    def vorhanden(ziel=None):                    # 0.9.18: Fenster schon offen → nach vorn statt zweites Fenster
        offen = app.zweitstart(ziel)
        try:
            vorn = T.fenster_nach_vorn()         # 0.9.20: maßgeblich ist das echte Fenster, nicht nur die Meldungen
        except Exception:
            K.log("Fenster nach vorn holen fehlgeschlagen", exc=True)
            vorn = False
        if not offen:
            return bool(vorn)
        if not vorn:
            app.zweitstart(ziel, melden=True)
        return True

    def oeffnen():
        if not vorhanden():
            open_ui(app.start_url(), app.settings["browser"], app.settings["browser_pfad"])

    def oeffnen_ziel(ziel):                      # 0.7.0: Klick auf eine Meldung → Posteingang, Sicherung …
        if not vorhanden(ziel):
            open_ui(app.start_url(ziel), app.settings["browser"], app.settings["browser_pfad"])

    def handbuch():                              # 1.4.0: über Einmal-Code im selben Browser/Profil wie das Programmfenster
        app.handbuch_anfordern()
        open_ui(app.start_url_handbuch(), app.settings["browser"], app.settings["browser_pfad"])

    try:
        tray = tray_klasse(f"{K.APP_NAME} {VERSION}", oeffnen, app.tray_beenden, handbuch, app.windows_sitzungsende,
                           oeffnen_ziel=oeffnen_ziel)
        if tray.start():
            app.tray = tray
            app.tray_tooltip()
            if T.IST_WINDOWS:
                app.tray_sichtbar_anwenden()
        else:
            K.log(f"Kein Symbol im Infobereich: {tray.fehler}")
    except Exception:
        K.log("Symbol im Infobereich ließ sich nicht starten", exc=True)
    return app.tray


def beenden(app, srv, cleanup):
    """Geordnetes Ende. Beim Herunterfahren von Windows (app.sitzungsende) ohne Sicherung beim Beenden –
    Windows ließe ihr keine Zeit; die stündliche Sicherung bzw. „nach Änderungen“ deckt das ab.
    0.14.5 (Review C3, F1): zuerst Eingangs-Überwachung, Update-Dienst und schreibende Schnittstellen stoppen, dann sichern.
    Bis 0.14.4 lief die Sicherung (bis 15 min) zuerst: Das alte Fenster blieb bedienbar, der alte Überwacher arbeitete weiter,
    und weil die Instanzdatei schon weg war, startete eine neue Instanz parallel. Jetzt bleibt die Instanzdatei bis zum Ende;
    ein neuer Start sieht „beendet sich“ und wartet mit Anzeige (_warte_auf_ende)."""
    app.beendet_sich.set()
    try:
        app.handy_stop()                        # 1.11.0: Handy-Übergabe zuerst beenden (Port zu, Zertifikat gelöscht)
    except Exception:
        K.log("Handy-Übergabe ließ sich nicht beenden", exc=True)
    for dienst in (app.watcher, app.update):
        try:
            dienst.stop()
        except Exception:
            K.log("Dienst ließ sich nicht anhalten", exc=True)
    try:                                        # 0.15.0: Inhaltsverzeichnis.html auf den letzten Stand – vor der Sicherung
        app.inhalt.jetzt("ende", sperre_s=10.0)
    except Exception:                           # noqa: BLE001 – das Beenden geht in jedem Fall weiter
        K.log("Inhaltsverzeichnis beim Beenden nicht geschrieben", exc=True)
    try:
        if app.sitzungsende:
            K.log("Sicherung beim Beenden übersprungen (Windows wird beendet)")
        else:
            app.sicherung.beim_beenden()
    except Exception:
        K.log("Sicherung beim Beenden fehlgeschlagen", exc=True)
    srv.shutdown()
    srv.server_close()
    cleanup()
    app.beendet.set()
    if app.tray:
        app.tray.stop()


if __name__ == "__main__":
    sys.exit(main())
