# SPDX-License-Identifier: GPL-3.0-or-later
"""babierlos_handyserver.py - Zuhörer für die Handy-Übergabe (1.11.0, Stufe 4).

Ein zweiter, kurzlebiger HTTPS-Server, der nur während einer Sitzung läuft und nur an der Heimnetz-Adresse des PCs lauscht.
Der Hauptserver (127.0.0.1) wird nicht berührt. Der Zuhörer kennt genau drei Wege:
  GET  /        die Aufnahmeseite (nur mit gültiger Marke)
  POST /up      eine Datei annehmen (Marke, Größe, Typ nach Inhalt, Pixel; Dateiname vergibt der Server)
  POST /fertig  Sitzung abschließen (Fotos werden zu einer PDF, Ablage im Unterordner `handy`)
Alles andere: 404. Fremde (nicht private) Adressen werden vor dem TLS-Handshake abgewiesen. Der Handshake läuft im
Handler-Thread mit Zeitgrenze, damit ein schweigender Client niemanden aufhält. Beim Ende der Sitzung (fertig, abgelaufen,
gesperrt, beendet) wird der Port geschlossen und Zertifikat samt Schlüssel und Zwischenordner gelöscht.

Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
"""

from __future__ import annotations

import json
import socket
import ssl
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import babierlos_handy as HD

HANDSHAKE_S = 3.0          # Zeit für den TLS-Handshake
LESE_S = 60.0              # Gesamtzeit für den Empfang einer Datei
MAX_VERBINDUNGEN = 16      # gleichzeitige Verbindungen

_STANDARDSEITE = "<!doctype html><meta charset=utf-8><title>Babierlos</title><body>Babierlos</body>"
_CSP = ("default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; "
        "img-src data: blob:; form-action 'none'; frame-ancestors 'none'; base-uri 'none'")
_STATUS = {"marke": 403, "abgelaufen": 410, "gesperrt": 410, "leer": 400, "zu_gross": 413, "pixel": 413,
           "gesamt_zu_gross": 413, "zu_viele": 409, "typ": 415, "heic_fehlt": 415}


def _kandidaten() -> list[str]:
    """Mögliche eigene IPv4-Adressen: zuerst die der Standardroute, dann die zum Rechnernamen gehörenden."""
    aus: list[str] = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("192.0.2.1", 9))                  # sendet nichts; wählt nur die Route
            aus.append(s.getsockname()[0])
        finally:
            s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            aus.append(info[4][0])
    except OSError:
        pass
    return aus


def _rang(a: str) -> int:
    """Reihenfolge der Auswahl: Heimnetze (192.168.…) zuerst, dann 10.…, dann 172.16–31.…; das Host-only-Netz von VirtualBox
    (192.168.56.…) zuletzt. VPN-Tunnel und virtuelle Netze liegen meist in 10.… oder 172.…, das Handy erreicht sie nicht.
    Nur eine Vorauswahl: der Nutzer kann im Fenster jede Adresse wählen."""
    if a.startswith("192.168.56."):
        return 3
    if a.startswith("192.168."):
        return 0
    if a.startswith("10."):
        return 1
    return 2


_CACHE: dict = {"zeit": None, "adressen": []}
CACHE_S = 30.0                        # Vorprüfung und Start folgen dicht aufeinander: die Adresssuche nur einmal


def lan_adressen_gemerkt(uhr=time.monotonic) -> list[str]:
    """lan_adressen(), für CACHE_S Sekunden gemerkt. Unter Windows kann die Suche über den Rechnernamen (mit VPN) Sekunden
    dauern (Meldung des Nutzers, 21.12.2026: etwa 4 s bis zum QR-Fenster); Vorprüfung und Start fragten bisher je einmal."""
    jetzt = uhr()
    z = _CACHE["zeit"]
    if z is not None and 0 <= jetzt - z < CACHE_S and _CACHE["adressen"]:
        return list(_CACHE["adressen"])
    a = lan_adressen()
    _CACHE["zeit"], _CACHE["adressen"] = jetzt, list(a)
    return a


def lan_adressen() -> list[str]:
    """Private IPv4-Adressen dieses Rechners ohne Loopback und Link-Local, ohne Doppelte; Heimnetz-Adressen zuerst
    (innerhalb gleichen Rangs die der Standardroute vor den übrigen)."""
    aus: list[str] = []
    for a in _kandidaten():
        if (a not in aus and ":" not in a and not a.startswith("127.") and not a.startswith("169.254.")
                and HD.ist_privat(a)):
            aus.append(a)
    return sorted(aus, key=_rang)           # stabil: die Reihenfolge der Kandidaten bleibt innerhalb eines Rangs


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 32

    def __init__(self, adresse, port, dienst):
        self.dienst = dienst
        self.address_family = socket.AF_INET6 if ":" in adresse else socket.AF_INET
        self._offen: set = set()
        self._sperre = threading.Lock()
        super().__init__((adresse, port), _Handler)

    def server_bind(self):
        """Wie HTTPServer.server_bind, aber ohne socket.getfqdn(): Diese Namensabfrage der eigenen Adresse dauerte unter
        Windows mit VPN rund 5 s (Protokoll des Nutzers, 21.12.2026: „Zuhörer 4.98 s“) und wird hier nicht gebraucht."""
        import socketserver
        socketserver.TCPServer.server_bind(self)
        host, port = self.server_address[:2]
        self.server_name = str(host)
        self.server_port = port

    def get_request(self):
        roh, addr = self.socket.accept()
        return self.dienst._ctx.wrap_socket(roh, server_side=True, do_handshake_on_connect=False), addr

    def verify_request(self, request, client_address):
        d = self.dienst
        with self._sperre:
            if not HD.ist_privat(client_address[0]) or len(self._offen) >= d.max_verbindungen:
                d._abgewiesen += 1
                return False
            self._offen.add(id(request))
        return True

    def shutdown_request(self, request):
        with self._sperre:
            self._offen.discard(id(request))
        super().shutdown_request(request)

    def handle_error(self, request, client_address):
        # Kein Traceback auf die Konsole: Handshake-Abbrüche (Warnseite, schweigender Client) sind normal.
        art = sys.exc_info()[0]
        if art is not None and issubclass(art, (ssl.SSLError, OSError)):
            self.dienst._tls_abbrueche += 1
        else:
            self.dienst._interne_fehler += 1


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 30

    def setup(self):
        self.request.settimeout(self.server.dienst.handshake_zeit)
        self.request.do_handshake()                       # Fehler/Zeitgrenze: Server zählt sie in handle_error
        super().setup()

    def version_string(self):
        return "Babierlos"

    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", _CSP)
        self.send_header("Connection", "close")
        self.close_connection = True
        super().end_headers()

    # --- Antworten ---
    def _senden(self, status, daten: bytes, typ):
        self.send_response(status)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(daten)))
        self.end_headers()
        try:
            self.wfile.write(daten)
        except OSError:
            pass

    def _json(self, status, obj):
        self._senden(status, json.dumps(obj).encode(), "application/json; charset=utf-8")

    def _text(self, status, text):
        self._senden(status, text.encode(), "text/plain; charset=utf-8")

    def _fehler_code(self, code):
        self._json(_STATUS.get(code, 400), {"ok": False, "code": "beendet" if code in ("abgelaufen", "gesperrt") else code})

    def _teile(self):
        t = urllib.parse.urlsplit(self.path)
        m = urllib.parse.parse_qs(t.query).get("m", [""])[0]
        return t.path, m

    def _sicher(self, fn):
        try:
            fn()
        except (OSError, ssl.SSLError):
            self.close_connection = True
        except Exception:
            self.server.dienst._interne_fehler += 1
            self.server.dienst._log("Handy-Übergabe: interner Fehler bei einer Anfrage", exc=True)
            try:
                self._json(500, {"ok": False, "code": "intern"})
            except Exception:
                pass

    # --- Wege ---
    def do_GET(self):
        self._sicher(self._get)

    def do_POST(self):
        self._sicher(self._post)

    def _nicht_erlaubt(self):
        self._inhalt_verwerfen()
        self._text(501, "not implemented")

    def do_PUT(self):
        self._sicher(self._nicht_erlaubt)

    def do_DELETE(self):
        self._sicher(self._nicht_erlaubt)

    def do_PATCH(self):
        self._sicher(self._nicht_erlaubt)

    def _inhalt_verwerfen(self, hoechstens: int = 65536):
        """Einen kleinen mitgeschickten Inhalt lesen, bevor abgelehnt wird. Sonst bricht Windows die Verbindung beim
        Schließen hart ab (RST), und das Gerät sieht statt der Antwort einen Verbindungsfehler (Windows-Testlauf 21.12.2026)."""
        roh = self.headers.get("Content-Length")
        if roh and roh.isdigit() and 0 < int(roh) <= hoechstens:
            try:
                self.request.settimeout(2)
                self.rfile.read(int(roh))
            except OSError:
                pass
        else:
            self.close_connection = True

    def _get(self):
        pfad, marke = self._teile()
        if pfad != "/":
            return self._text(404, "not found")
        st = self.server.dienst.sitzung.pruefe_marke(marke)
        if st == "ok":
            self.server.dienst.sitzung.belebe()            # Seite geöffnet: die Restzeit beginnt wieder voll
            self.server.dienst._log("Handy-Übergabe: Seite auf dem Handy geöffnet")
            return self._senden(200, self.server.dienst._seite().encode(), "text/html; charset=utf-8")
        self._text(403 if st == "falsch" else 410, "invalid" if st == "falsch" else "ended")

    def _post(self):
        pfad, marke = self._teile()
        d = self.server.dienst
        if pfad == "/up":
            return self._hochladen(d, marke)
        if pfad == "/fertig":
            return self._abschliessen(d, marke)
        self._inhalt_verwerfen()
        self._text(404, "not found")

    def _marke_ok(self, d, marke) -> bool:
        st = d.sitzung.pruefe_marke(marke)
        if st == "ok":
            return True
        self._fehler_code("marke" if st == "falsch" else st)
        return False

    def _hochladen(self, d, marke):
        if not self._marke_ok(d, marke):
            return
        if self.headers.get("Transfer-Encoding") is not None:
            return self._json(411, {"ok": False, "code": "laenge"})
        roh = self.headers.get("Content-Length")
        if roh is None:
            return self._json(411, {"ok": False, "code": "laenge"})
        if not roh.isdigit():
            return self._json(400, {"ok": False, "code": "laenge"})
        n = int(roh)
        if n > d.sitzung._max_datei:
            return self._fehler_code("zu_gross")
        ende = time.monotonic() + d.lese_zeit
        teile, rest = [], n
        while rest > 0:
            uebrig = ende - time.monotonic()
            if uebrig <= 0:
                return self._json(408, {"ok": False, "code": "zeit"})
            self.request.settimeout(uebrig)
            try:
                stueck = self.rfile.read(min(65536, rest))
            except (TimeoutError, socket.timeout):
                return self._json(408, {"ok": False, "code": "zeit"})
            if not stueck:
                return self._json(400, {"ok": False, "code": "abgebrochen"})
            teile.append(stueck)
            rest -= len(stueck)
        erg = d.sitzung.annehmen(b"".join(teile), marke)
        if erg.code == "ok":
            d._log(f"Handy-Übergabe: Datei {d.sitzung.zaehler} angenommen ({n} Bytes)")
            return self._json(200, {"ok": True, "n": d.sitzung.zaehler})
        d._log(f"Handy-Übergabe: Datei abgelehnt ({erg.code}, {n} Bytes)")
        self._fehler_code(erg.code)

    def _abschliessen(self, d, marke):
        if not self._marke_ok(d, marke):
            return
        d._log("Handy-Übergabe: „Fertig“ vom Handy")
        dateien = d._fertig()
        if dateien is None:
            return self._fehler_code("abgelaufen")
        self._json(200, {"ok": True, "dateien": len(dateien)})


class HandyDienst:
    """Eine Übergabe: Zuhörer + Sitzung + Zertifikat. `starten()`, dann `url()` für den QR-Code, am Ende `beenden()`."""

    def __init__(self, sitzung: HD.Sitzung, zertifikat, adresse: str, port: int = 0, bei_fertig=None, seite=None, protokoll=None,
                 handshake_zeit: float = HANDSHAKE_S, lese_zeit: float = LESE_S, max_verbindungen: int = MAX_VERBINDUNGEN):
        self.sitzung, self.zert, self.adresse, self._port_wunsch = sitzung, zertifikat, adresse, port
        self._bei_fertig, self._seite_fn = bei_fertig, seite
        self._protokoll = protokoll        # protokoll(text, exc=False): Ende der Übergabe und Fehler ins Programmprotokoll
        self.handshake_zeit, self.lese_zeit, self.max_verbindungen = handshake_zeit, lese_zeit, max_verbindungen
        self._server = None
        self._ctx = None
        self.port = None
        self.grund = None                  # None solange aktiv; sonst fertig / abgelaufen / gesperrt / beendet
        self._lock = threading.Lock()
        self._fertig_erledigt = False
        self._fertig_laeuft = False        # „Fertig“ angekommen, Dateien werden noch abgelegt: die Wache wartet
        self._laeuft = False
        self._stopp = False
        self._abgewiesen = self._tls_abbrueche = self._interne_fehler = 0

    def _seite(self) -> str:
        return self._seite_fn() if self._seite_fn else _STANDARDSEITE

    @property
    def aktiv(self) -> bool:
        return self._laeuft

    def starten(self):
        with self._lock:
            if self._server is not None or self._stopp:
                raise RuntimeError("service already started")
            self._ctx = self.zert.server_kontext()
            self._server = _Server(self.adresse, self._port_wunsch, self)
            self.port = self._server.server_address[1]
            self._laeuft = True
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True).start()
        threading.Thread(target=self._wache, daemon=True).start()

    def url(self) -> str:
        host = f"[{self.adresse}]" if ":" in self.adresse else self.adresse
        return f"https://{host}:{self.port}/?m={self.sitzung.marke}"

    def _wache(self):
        while self._laeuft and not self._stopp:
            if self._fertig_laeuft:                # erst ablegen und melden lassen, dann beenden
                time.sleep(0.05)
                continue
            if not self.sitzung.offen:
                if self.sitzung.fehlversuche >= self.sitzung._max_fehl:
                    grund = "gesperrt"
                elif self._fertig_erledigt:
                    grund = "fertig"
                elif self.sitzung.verbleibend() == 0:
                    grund = "abgelaufen"
                else:
                    grund = "beendet"
                self._stoppen(grund)
                return
            time.sleep(0.2)

    def _fertig(self):
        """Schließt die Sitzung ab, meldet die Dateien. None, wenn schon abgeschlossen."""
        with self._lock:
            if self._fertig_erledigt:
                return None
            self._fertig_erledigt = True
            self._fertig_laeuft = True
        try:
            return self._fertig_ablegen()
        finally:
            self._fertig_laeuft = False

    def _fertig_ablegen(self):
        try:
            dateien = self.sitzung.fertig()
        except Exception:
            self._interne_fehler += 1
            self._log("Handy-Übergabe: Fehler beim Abschließen", exc=True)
            dateien = []
        else:
            if self.sitzung.fehler:
                self._log(f"Handy-Übergabe: Fotos ließen sich nicht zu einer PDF zusammenfassen ({self.sitzung.fehler}); "
                            "die Fotos liegen einzeln im Eingangsordner")
        if self._bei_fertig is not None:
            try:
                self._bei_fertig(dateien)
            except Exception:
                self._interne_fehler += 1
        return dateien

    def _log(self, text: str, exc: bool = False):
        if self._protokoll is not None:
            try:
                self._protokoll(text, exc=exc)
            except Exception:
                pass

    def _stoppen(self, grund: str):
        with self._lock:
            if self._stopp:
                return
            self._stopp = True
            self.grund = grund
            server = self._server
        s = self.sitzung
        self._log(f"Handy-Übergabe beendet: Grund {grund}, angenommen {s.zaehler}, Restzeit {s.verbleibend()} s, "
                    f"Fehlversuche {s.fehlversuche}, Verbindungsabbrüche {self._tls_abbrueche}, abgewiesen {self._abgewiesen}, "
                    f"interne Fehler {self._interne_fehler}")
        try:
            if server is not None:
                server.shutdown()
                server.server_close()             # erst danach gilt der Dienst als beendet (Port wirklich zu)
        finally:
            self.zert.loeschen()
            self.sitzung.beenden()
            self._laeuft = False

    def beenden(self):
        """Beendet die Übergabe, schließt den Port und löscht Zertifikat, Schlüssel und Zwischenordner. Mehrfach harmlos."""
        self._stoppen("beendet")
        # Stoppt gerade die Wache (Zeit um, „Fertig“), kehrt _stoppen sofort zurück: dann hier warten, bis der Port wirklich zu ist.
        # Sonst hielte ein sofortiger Neustart den sterbenden Dienst noch für laufend.
        ende = time.monotonic() + 10
        while self._laeuft and time.monotonic() < ende:
            time.sleep(0.01)

    def status(self) -> dict:
        s = self.sitzung
        return {"aktiv": self._laeuft, "grund": self.grund, "port": self.port, "zaehler": s.zaehler,
                "fehlversuche": s.fehlversuche, "verbleibend": s.verbleibend(), "fingerabdruck": self.zert.fingerabdruck,
                "tls_abbrueche": self._tls_abbrueche, "abgewiesen": self._abgewiesen, "interne_fehler": self._interne_fehler}
