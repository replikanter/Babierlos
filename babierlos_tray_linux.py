# SPDX-License-Identifier: GPL-3.0-or-later
"""babierlos_tray_linux.py - Symbol im Infobereich unter Linux (KDE Plasma und andere Umgebungen mit StatusNotifierItem).

Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)

Das Gegenstück zu `babierlos_tray.Tray` (Windows) mit derselben Schnittstelle: start, hinweis, tooltip, stop, angezeigt, fehler.

Weg: Das Symbol wird über den D-Bus-Standard „StatusNotifierItem“ beim Infobereich angemeldet (org.kde.StatusNotifierWatcher).
  * Linksklick und Mittelklick öffnen das Fenster, Rechtsklick zeigt das Menü (Öffnen, Handbuch, Beenden) über das
    Menü-Protokoll „com.canonical.dbusmenu“.
  * Hinweise erscheinen als Benachrichtigung (org.freedesktop.Notifications); ein Klick darauf öffnet das Ziel.
  * KDE reicht vor dem Öffnen ein Aktivierungs-Token (Wayland) herüber; es wird dem Browser über die Umgebungsvariable
    XDG_ACTIVATION_TOKEN mitgegeben, damit dessen Fenster nach vorn kommt.
Die Verbindung zum D-Bus stellt das kleine reine Python-Paket „jeepney“ her (nur unter Linux nötig, siehe requirements.txt).
Fehlt es oder gibt es keinen Infobereich, meldet start() False und das Programm öffnet wie bisher sein Fenster.
Der Spike dazu: Werkzeuge/Linux-Spikes/Tray-Spike (auf Debian 13/KDE Plasma, Wayland, am 10.12.2026 geprüft).
"""
from __future__ import annotations

import os
import queue
import threading
from pathlib import Path

import babierlos_kern as K
import babierlos_sprache as SP

try:
    from jeepney import (DBusAddress, HeaderFields, MatchRule, MessageType, message_bus, new_error, new_method_call,
                         new_method_return, new_signal)
    from jeepney.io.blocking import open_dbus_connection
    JEEPNEY_DA = True
except ImportError:                                    # Windows oder jeepney nicht installiert
    JEEPNEY_DA = False

HERE = Path(__file__).resolve().parent

WATCHER = "org.kde.StatusNotifierWatcher"
SNI = "org.kde.StatusNotifierItem"
PFAD = "/StatusNotifierItem"
MENUE_PFAD = "/MenuBar"
MENUE_SCHNITTSTELLE = "com.canonical.dbusmenu"
PROPS = "org.freedesktop.DBus.Properties"
NOTIFY = "org.freedesktop.Notifications"
ICON_GROESSEN = (16, 22, 32, 48, 64)
ICON_ERSATZ = "folder-documents"                       # Name aus dem Symbolthema, falls die PNG fehlt
MAX_MELDUNGEN = 20

ID_OEFFNEN, ID_HANDBUCH, ID_TRENNER, ID_BEENDEN = 1, 2, 3, 4


def icon_pixmaps(png_pfad=None, groessen=ICON_GROESSEN):
    """Symbol als Liste (Breite, Höhe, Bytes ARGB32) für die Eigenschaft IconPixmap; leer, wenn die Datei fehlt oder nicht lesbar ist."""
    pfad = Path(png_pfad) if png_pfad else HERE / "babierlos.png"
    try:
        from PIL import Image
        with Image.open(pfad) as quelle:
            roh = quelle.convert("RGBA")
            ergebnis = []
            for g in groessen:
                bild = roh.resize((g, g), Image.Resampling.LANCZOS)
                r, gr, b, a = bild.split()
                ergebnis.append((g, g, Image.merge("RGBA", (a, r, gr, b)).tobytes()))      # Bytefolge A, R, G, B je Bildpunkt
            return ergebnis
    except Exception:                                   # noqa: BLE001 - kein Symbolbild ist kein Fehler fürs Programm
        return []


class LinuxTray:
    """Symbol im Infobereich mit eigenem Thread. Alle Rückrufe laufen in eigenen Threads."""

    def __init__(self, titel, oeffnen, beenden, handbuch=None, sitzungsende=None, oeffnen_ziel=None):
        self.titel = titel
        self.cb_oeffnen = oeffnen
        self.cb_oeffnen_ziel = oeffnen_ziel
        self.cb_beenden = beenden
        self.cb_handbuch = handbuch
        self.cb_sitzungsende = sitzungsende             # unter Linux ohne Bedeutung, nur der Schnittstelle wegen
        self.fehler = ""
        self.angezeigt = False
        self._tip = titel
        self._bereit = threading.Event()
        self._halt = threading.Event()
        self._thread = None
        self._conn = None
        self._auftraege: queue.Queue = queue.Queue()
        self._pixmaps = icon_pixmaps()
        self._name = f"org.kde.StatusNotifierItem-{os.getpid()}-1"
        self._token = ""                                # Aktivierungs-Token der letzten Anfrage von KDE
        self._offen = {}                                # Serial einer Benachrichtigung -> Ziel
        self._meldungen = {}                            # Nummer der Benachrichtigung -> Ziel

    # öffentliche Schnittstelle --------------------------------------------------------------
    def start(self, warte_s=5.0):
        """True = beim Infobereich angemeldet. False, wenn jeepney oder der Infobereich fehlt (Grund in `fehler`)."""
        if not JEEPNEY_DA:
            self.fehler = "Paket jeepney fehlt"
            return False
        self._thread = threading.Thread(target=self._lauf, daemon=True, name="tray-linux")
        self._thread.start()
        self._bereit.wait(warte_s)
        return self.angezeigt and not self.fehler

    def hinweis(self, titel, text, warnung=False, ziel=None):
        """Benachrichtigung; True, wenn das Symbol angezeigt wird und sie damit erscheinen kann."""
        if not self.angezeigt:
            return False
        self._auftraege.put(("hinweis", titel, text, bool(warnung), ziel))
        return True

    def tooltip(self, text):
        if text != self._tip:
            self._tip = text
            self._auftraege.put(("tip",))

    def stop(self, warte_s=3.0):
        self._halt.set()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(warte_s)

    # Menü ------------------------------------------------------------------------------------
    def _eintraege(self):
        """[(id, Eigenschaften)] des Menüs in der Reihenfolge der Anzeige."""
        liste = [(ID_OEFFNEN, {"label": ("s", SP.t('tray.menu_oeffnen')), "enabled": ("b", True), "visible": ("b", True)})]
        if self.cb_handbuch:
            liste.append((ID_HANDBUCH, {"label": ("s", SP.t('in.07')), "enabled": ("b", True), "visible": ("b", True)}))
        liste.append((ID_TRENNER, {"type": ("s", "separator"), "visible": ("b", True)}))
        liste.append((ID_BEENDEN, {"label": ("s", SP.t('rest.beenden_ok')), "enabled": ("b", True), "visible": ("b", True)}))
        return liste

    def _layout(self):
        kinder: list = [("(ia{sv}av)", (i, p, [])) for i, p in self._eintraege()]
        return (0, {"children-display": ("s", "submenu")}, kinder)

    def _menue_aktion(self, nummer):
        if nummer == ID_OEFFNEN:
            self._oeffnen()
        elif nummer == ID_HANDBUCH and self.cb_handbuch:
            self._im_thread(self.cb_handbuch)
        elif nummer == ID_BEENDEN:
            self._im_thread(self.cb_beenden)

    # Eigenschaften ----------------------------------------------------------------------------
    def _eigenschaften(self, schnittstelle):
        if schnittstelle == SNI:
            return {
                "Category": ("s", "ApplicationStatus"), "Id": ("s", "babierlos"), "Title": ("s", self.titel),
                "Status": ("s", "Active"), "WindowId": ("u", 0),
                "IconName": ("s", "" if self._pixmaps else ICON_ERSATZ),
                "IconPixmap": ("a(iiay)", list(self._pixmaps)),
                "OverlayIconName": ("s", ""), "OverlayIconPixmap": ("a(iiay)", []),
                "AttentionIconName": ("s", ""), "AttentionIconPixmap": ("a(iiay)", []), "AttentionMovieName": ("s", ""),
                "ToolTip": ("(sa(iiay)ss)", ("" if self._pixmaps else ICON_ERSATZ, [], self.titel, self._tip)),
                "ItemIsMenu": ("b", False), "Menu": ("o", MENUE_PFAD),
            }
        if schnittstelle == MENUE_SCHNITTSTELLE:
            return {"Version": ("u", 3), "TextDirection": ("s", "ltr"), "Status": ("s", "normal"), "IconThemePath": ("as", [])}
        return {}

    # Rückrufe ---------------------------------------------------------------------------------
    def _im_thread(self, fn, *args):
        def lauf():
            try:
                fn(*args)
            except Exception:                           # noqa: BLE001 - ein Rückruf darf den Infobereich nie lahmlegen
                K.log("Infobereich: Rückruf fehlgeschlagen", exc=True)
        threading.Thread(target=lauf, daemon=True, name="tray-rueckruf").start()

    def _oeffnen(self, ziel=None):
        token = self._token
        self._token = ""

        def lauf():
            if token:
                os.environ["XDG_ACTIVATION_TOKEN"] = token          # der Browser erbt es und holt sein Fenster nach vorn
            try:
                if ziel and self.cb_oeffnen_ziel:
                    self.cb_oeffnen_ziel(ziel)
                else:
                    self.cb_oeffnen()
            finally:
                os.environ.pop("XDG_ACTIVATION_TOKEN", None)
        self._im_thread(lauf)

    # Thread -----------------------------------------------------------------------------------
    def _lauf(self):
        conn = None
        try:
            conn = open_dbus_connection(bus="SESSION")
            self._conn = conn
            antwort = conn.send_and_get_reply(new_method_call(message_bus, "RequestName", "su", (self._name, 0)), timeout=5)
            if antwort.header.message_type == MessageType.error:
                raise RuntimeError(f"Name nicht erhältlich: {antwort.body}")
            for regel in (MatchRule(type="signal", interface=NOTIFY, member="ActionInvoked"),
                          MatchRule(type="signal", interface="org.freedesktop.DBus", member="NameOwnerChanged")):
                conn.send_and_get_reply(new_method_call(message_bus, "AddMatch", "s", (regel.serialise(),)), timeout=5)
            self._anmelden(conn, warten=True)
        except Exception as e:                          # noqa: BLE001 - jede Störung heißt nur: kein Symbol
            self.fehler = self.fehler or f"{type(e).__name__}: {e}"
            self.angezeigt = False
            self._bereit.set()
            if conn is not None:
                try:
                    conn.close()
                except Exception:                       # noqa: BLE001
                    pass
            return
        self._bereit.set()
        try:
            while not self._halt.is_set():
                self._auftraege_abarbeiten(conn)
                try:
                    msg = conn.receive(timeout=0.5)
                except TimeoutError:
                    continue
                self._verarbeiten(conn, msg)
        except Exception:                               # noqa: BLE001 - Verbindung weg: das Symbol verschwindet mit ihr
            K.log("Infobereich: Verbindung zum D-Bus beendet", exc=True)
        finally:
            self.angezeigt = False
            try:
                conn.close()
            except Exception:                           # noqa: BLE001
                pass

    def _anmelden(self, conn, warten=False):
        watcher = DBusAddress("/StatusNotifierWatcher", bus_name=WATCHER, interface=WATCHER)
        msg = new_method_call(watcher, "RegisterStatusNotifierItem", "s", (self._name,))
        if not warten:
            conn.send(msg)                              # nach einem Neustart des Infobereichs: Antwort wird nicht abgewartet
            return
        try:
            r = conn.send_and_get_reply(msg, timeout=5)
        except Exception as e:                          # noqa: BLE001
            raise RuntimeError(f"Infobereich (StatusNotifierWatcher) antwortet nicht: {e}") from e
        if r.header.message_type == MessageType.error:
            raise RuntimeError(f"Infobereich lehnt das Symbol ab: {r.header.fields.get(HeaderFields.error_name)}")
        self.angezeigt = True

    def _auftraege_abarbeiten(self, conn):
        while True:
            try:
                a = self._auftraege.get_nowait()
            except queue.Empty:
                return
            try:
                if a[0] == "hinweis":
                    _, titel, text, warnung, ziel = a
                    aktionen = ["default", SP.t('tray.menu_oeffnen')]
                    hinweise = {"urgency": ("y", 2 if warnung else 1)}
                    msg = new_method_call(DBusAddress("/org/freedesktop/Notifications", bus_name=NOTIFY, interface=NOTIFY),
                                          "Notify", "susssasa{sv}i",
                                          (K.APP_NAME, 0, "dialog-warning" if warnung else "dialog-information",
                                           str(titel), str(text), aktionen, hinweise, 15000))
                    serial = next(conn.outgoing_serial)         # jeepney schreibt die Nummer nicht in die Nachricht zurück
                    if len(self._offen) > MAX_MELDUNGEN:
                        self._offen.clear()
                    self._offen[serial] = ziel
                    conn.send(msg, serial=serial)
                elif a[0] == "tip":
                    conn.send(new_signal(DBusAddress(PFAD, interface=SNI), "NewToolTip"))
            except Exception:                           # noqa: BLE001 - eine fehlgeschlagene Meldung stört nichts weiter
                K.log("Infobereich: Auftrag nicht zustellbar", exc=True)

    def _verarbeiten(self, conn, msg):
        typ = msg.header.message_type
        kopf = msg.header.fields
        if typ == MessageType.method_call:
            self._aufruf(conn, msg)
        elif typ == MessageType.method_return:
            serial = kopf.get(HeaderFields.reply_serial)
            if serial in self._offen and msg.body:
                if len(self._meldungen) > MAX_MELDUNGEN:
                    self._meldungen.clear()
                self._meldungen[msg.body[0]] = self._offen.pop(serial)
        elif typ == MessageType.error:
            self._offen.pop(kopf.get(HeaderFields.reply_serial), None)
        elif typ == MessageType.signal:
            member = kopf.get(HeaderFields.member)
            if member == "ActionInvoked" and kopf.get(HeaderFields.interface) == NOTIFY and len(msg.body) >= 2:
                nummer = msg.body[0]
                if nummer in self._meldungen:
                    self._oeffnen(self._meldungen.pop(nummer))
            elif member == "NameOwnerChanged" and len(msg.body) == 3 and msg.body[0] == WATCHER and msg.body[2]:
                K.log("Infobereich neu gestartet – Symbol wird erneut angemeldet")
                self._anmelden(conn)

    def _aufruf(self, conn, msg):
        kopf = msg.header.fields
        schnittstelle = kopf.get(HeaderFields.interface, "")
        methode = kopf.get(HeaderFields.member, "")
        try:
            if schnittstelle == PROPS and methode == "Get":
                eig = self._eigenschaften(msg.body[0])
                if msg.body[1] in eig:
                    conn.send(new_method_return(msg, "v", (eig[msg.body[1]],)))
                else:
                    conn.send(new_error(msg, "org.freedesktop.DBus.Error.UnknownProperty"))
            elif schnittstelle == PROPS and methode == "GetAll":
                conn.send(new_method_return(msg, "a{sv}", (self._eigenschaften(msg.body[0]),)))
            elif schnittstelle == SNI and methode in ("Activate", "SecondaryActivate"):
                self._oeffnen()
                conn.send(new_method_return(msg))
            elif schnittstelle == SNI and methode == "ProvideXdgActivationToken":
                self._token = str(msg.body[0]) if msg.body else ""
                conn.send(new_method_return(msg))
            elif schnittstelle == SNI and methode in ("ContextMenu", "Scroll"):
                conn.send(new_method_return(msg))
            elif schnittstelle == MENUE_SCHNITTSTELLE:
                self._menue_aufruf(conn, msg, methode)
            elif schnittstelle == "org.freedesktop.DBus.Introspectable" and methode == "Introspect":
                conn.send(new_method_return(msg, "s", ("<node/>",)))
            else:
                conn.send(new_error(msg, "org.freedesktop.DBus.Error.UnknownMethod"))
        except Exception:                               # noqa: BLE001 - ein fehlerhafter Aufruf von außen darf nichts anhalten
            K.log(f"Infobereich: Aufruf {schnittstelle}.{methode} fehlgeschlagen", exc=True)
            try:
                conn.send(new_error(msg, "org.freedesktop.DBus.Error.Failed"))
            except Exception:                           # noqa: BLE001
                pass

    def _menue_aufruf(self, conn, msg, methode):
        if methode == "GetLayout":
            conn.send(new_method_return(msg, "u(ia{sv}av)", (1, self._layout())))
        elif methode == "GetGroupProperties":
            gewuenscht = set(msg.body[0])
            liste = [(i, p) for i, p in self._eintraege() if not gewuenscht or i in gewuenscht]
            conn.send(new_method_return(msg, "a(ia{sv})", (liste,)))
        elif methode == "GetProperty":
            props = dict(self._eintraege()).get(msg.body[0], {})
            if msg.body[1] in props:
                conn.send(new_method_return(msg, "v", (props[msg.body[1]],)))
            else:
                conn.send(new_error(msg, "org.freedesktop.DBus.Error.UnknownProperty"))
        elif methode == "Event":
            nummer, art = msg.body[0], msg.body[1]
            if art == "clicked":
                self._menue_aktion(nummer)
            conn.send(new_method_return(msg))
        elif methode == "EventGroup":
            for nummer, art, _daten, _zeit in msg.body[0]:
                if art == "clicked":
                    self._menue_aktion(nummer)
            conn.send(new_method_return(msg, "ai", ([],)))
        elif methode == "AboutToShow":
            conn.send(new_method_return(msg, "b", (False,)))
        elif methode == "AboutToShowGroup":
            conn.send(new_method_return(msg, "aiai", ([], [])))
        else:
            conn.send(new_error(msg, "org.freedesktop.DBus.Error.UnknownMethod"))
