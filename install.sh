#!/usr/bin/env bash
# Babierlos - Installer fuer Debian/Ubuntu mit KDE (Entwurf 1.4.0, nicht auf einem echten Desktop geprueft)
#
# Was das Skript tut (und nur nach Ihrer Zustimmung):
#   1. fehlende Systempakete mit apt installieren (Rechte ueber pkexec, ersatzweise sudo)
#   2. das Programm in einen festen Ordner kopieren:   ~/.local/share/Babierlos/programm
#   3. Python-Pakete in eine eigene Umgebung legen:    ~/.local/share/Babierlos/venv   (ohne Administratorrechte)
#   4. einen Eintrag im Anwendungsmenue anlegen:        ~/.local/share/applications/babierlos.desktop
# Ihre Dokumente und Einstellungen beruehrt es nicht. "Beim Anmelden starten" schalten Sie im Programm selbst ein.
#
# Aufruf:  ./install.sh                  Installieren oder Aktualisieren
#          ./install.sh --deinstallieren Programm, Umgebung und Menueeintrag entfernen
# Weitere Schalter:  --text (keine Fenster)   --trocken (nur anzeigen, nichts aendern)   --hilfe
set -u

NAME="Babierlos"
QUELLE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
DATEN="${XDG_DATA_HOME:-$HOME/.local/share}/$NAME"
ZIEL="$DATEN/programm"
VENV="$DATEN/venv"
MENUE_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
MENUE="$MENUE_DIR/babierlos.desktop"
AUTOSTART="${XDG_CONFIG_HOME:-$HOME/.config}/autostart/babierlos.desktop"
PROTOKOLL="$DATEN/installer.log"

# Pakete: Pflicht = ohne sie laeuft das Programm nicht richtig; optional = Zusatzfunktionen (siehe Handbuch)
PFLICHT_PAKETE=(python3 python3-venv tesseract-ocr tesseract-ocr-deu xdg-utils)
OPT_PAKETE=(chromium libreoffice ghostscript)
OPT_TEXTE=("Chromium - Programmfenster ohne Tabs und Adressleiste (empfohlen; ohne Chromium öffnet sich ein normales Firefox-Fenster)"
           "LibreOffice - Word-, Excel- und andere Office-Dateien importieren (gross, mehrere hundert MB)"
           "Ghostscript - PDF/A erzeugen (Debian 13 liefert 10.05.1, das Programm verlangt 10.08.0 und sperrt PDF/A bei älteren Fassungen; Hinweis dazu im Programm)")

TROCKEN=0
TEXTMODUS=0
DEINSTALL=0
for arg in "$@"; do
    case "$arg" in
        --trocken) TROCKEN=1 ;;
        --text) TEXTMODUS=1 ;;
        --deinstallieren) DEINSTALL=1 ;;
        --hilfe|-h|--help) sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Unbekannter Schalter: $arg   (Hilfe: ./install.sh --hilfe)"; exit 2 ;;
    esac
done

# ---------------------------------------------------------------- Fenster oder Text
DIALOG=""
if [ "$TEXTMODUS" -eq 0 ] && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    if command -v kdialog >/dev/null 2>&1; then DIALOG="kdialog"
    elif command -v zenity >/dev/null 2>&1; then DIALOG="zenity"
    fi
fi

# ja_nein "Text"  -> 0 = ja, 1 = nein
ja_nein() {
    case "$DIALOG" in
        kdialog) kdialog --title "$NAME" --yesno "$1" ;;
        zenity)  zenity --question --title "$NAME" --width 520 --text "$1" ;;
        *)       printf '%s\n[J = ja, N = nein] ' "$1"; local a; read -r a; case "$a" in j|J|ja|Ja) return 0 ;; *) return 1 ;; esac ;;
    esac
}

# hinweis "Text"   (Nachricht, mit OK bestaetigen)
hinweis() {
    case "$DIALOG" in
        kdialog) kdialog --title "$NAME" --msgbox "$1" ;;
        zenity)  zenity --info --title "$NAME" --width 520 --text "$1" ;;
        *)       printf '%s\n' "$1" ;;
    esac
}

fehler() {
    case "$DIALOG" in
        kdialog) kdialog --title "$NAME" --error "$1" ;;
        zenity)  zenity --error --title "$NAME" --width 520 --text "$1" ;;
        *)       printf 'FEHLER: %s\n' "$1" >&2 ;;
    esac
}

# optionen_waehlen  -> schreibt die Nummern (0-basiert) der angekreuzten optionalen Pakete, je eine pro Zeile
optionen_waehlen() {
    local i
    case "$DIALOG" in
        kdialog)
            local args=()
            for i in "${!OPT_PAKETE[@]}"; do args+=("$i" "${OPT_TEXTE[$i]}" off); done
            kdialog --title "$NAME" --separate-output --checklist "Zusatzprogramme (alles andere ist Pflicht und wird gleich gezeigt). Nichts ankreuzen ist in Ordnung:" "${args[@]}" 2>/dev/null
            ;;
        zenity)
            local args=()
            for i in "${!OPT_PAKETE[@]}"; do args+=(FALSE "$i" "${OPT_TEXTE[$i]}"); done
            zenity --list --checklist --title "$NAME" --width 640 --height 280 --separator=$'\n' --hide-column=2 --print-column=2 \
                --text "Zusatzprogramme (optional, nichts ankreuzen ist in Ordnung):" --column "Wählen" --column "Nr" --column "Programm" "${args[@]}" 2>/dev/null
            ;;
        *)
            echo "Zusatzprogramme (optional):" >&2
            for i in "${!OPT_PAKETE[@]}"; do
                printf '  %s) %s\n' "$((i + 1))" "${OPT_TEXTE[$i]}" >&2
            done
            printf 'Nummern mit Leerzeichen getrennt, Enter = keine: ' >&2
            local zeile n
            read -r zeile
            for n in $zeile; do
                case "$n" in *[!0-9]*|"") continue ;; esac
                [ "$n" -ge 1 ] && [ "$n" -le "${#OPT_PAKETE[@]}" ] && echo "$((n - 1))"
            done
            ;;
    esac
}

log() { [ "$TROCKEN" -eq 1 ] && return 0; mkdir -p "$DATEN" 2>/dev/null; printf '%s %s\n' "$(date '+%F %T')" "$*" >> "$PROTOKOLL" 2>/dev/null; }

# lauf "Beschreibung" befehl args...   (im Trockenlauf nur anzeigen)
lauf() {
    local was="$1"; shift
    if [ "$TROCKEN" -eq 1 ]; then echo "[trocken] $was: $*"; return 0; fi
    log "$was: $*"
    "$@" >> "$PROTOKOLL" 2>&1
}

# Abbruch durch den Nutzer (Strg+C, Fenster geschlossen, Beenden): ins Protokoll schreiben und sagen, was schon geschehen ist.
STAND="vor der Zustimmung"
bei_abbruch() {
    trap - INT TERM HUP
    log "Abbruch durch den Nutzer (Signal $1), Stand: $STAND"
    if [ "$STAND" = "vor der Zustimmung" ]; then
        printf '\nAbgebrochen. Es wurde nichts installiert oder entfernt.\n' >&2
    else
        printf '\nAbgebrochen im Schritt „%s“. Schon Erledigtes bleibt bestehen (Einzelheiten: %s). Sie können ./install.sh erneut starten.\n' "$STAND" "$PROTOKOLL" >&2
    fi
    exit 130
}
trap 'bei_abbruch INT' INT
trap 'bei_abbruch TERM' TERM
trap 'bei_abbruch HUP' HUP

abbruch() { fehler "$1"; log "Abbruch: $1"; exit 1; }

[ "$(id -u)" -eq 0 ] && { echo "Bitte nicht als root starten. Das Skript fragt selbst nach, wenn Administratorrechte nötig sind."; exit 1; }
[ "$(uname -s)" = "Linux" ] || { echo "Dieses Skript ist nur für Linux."; exit 1; }

# ---------------------------------------------------------------- Deinstallieren
if [ "$DEINSTALL" -eq 1 ]; then
    ja_nein "$NAME von diesem Konto entfernen?

Entfernt werden: das kopierte Programm ($ZIEL), die Python-Umgebung ($VENV), der Menüeintrag und der Eintrag „Beim Anmelden starten“.

NICHT entfernt werden: Ihre Dokumente (der Dokumentenordner), Systempakete (Tesseract usw. nutzen auch andere Programme) und Ihre Einstellungen." || { echo "Nichts geändert."; exit 0; }
    STAND="Deinstallation"
    lauf "Programm entfernen" rm -rf -- "$ZIEL"
    lauf "Umgebung entfernen" rm -rf -- "$VENV"
    lauf "Menüeintrag entfernen" rm -f -- "$MENUE"
    lauf "Autostart entfernen" rm -f -- "$AUTOSTART"
    if ja_nein "Auch die Einstellungen, den Index und das Protokoll löschen ($DATEN)?

Ihre Dokumente liegen im Dokumentenordner und bleiben in jedem Fall erhalten. Ohne Einstellungen und Index fragt das Programm beim nächsten Start neu nach dem Dokumentenordner und liest ihn neu ein."; then
        lauf "Daten entfernen" rm -rf -- "$DATEN"
    fi
    hinweis "$NAME wurde entfernt. Ihr Dokumentenordner ist unverändert."
    exit 0
fi

# ---------------------------------------------------------------- Prüfungen
[ -f "$QUELLE/babierlos.py" ] || abbruch "Die Datei babierlos.py fehlt neben install.sh. Bitte das ZIP vollständig entpacken und install.sh aus dem entpackten Ordner starten."
[ -f "$QUELLE/start_babierlos.sh" ] || abbruch "Die Datei start_babierlos.sh fehlt. Bitte das ZIP vollständig entpacken."

[ "$TROCKEN" -eq 1 ] || mkdir -p "$DATEN" 2>/dev/null || abbruch "Der Ordner $DATEN lässt sich nicht anlegen."
log "Installer gestartet (Quelle $QUELLE, Dialog: ${DIALOG:-Text}, trocken=$TROCKEN)"

HAT_APT=0; command -v apt-get >/dev/null 2>&1 && HAT_APT=1
paket_da() { dpkg -s "$1" >/dev/null 2>&1; }

# ---------------------------------------------------------------- Zusatzprogramme wählen
GEWAEHLT=()
if [ "$HAT_APT" -eq 1 ]; then
    for n in $(optionen_waehlen); do
        case "$n" in *[!0-9]*|"") continue ;; esac
        [ "$n" -lt "${#OPT_PAKETE[@]}" ] && GEWAEHLT+=("${OPT_PAKETE[$n]}")
    done
fi

_gewaehlt="${GEWAEHLT[*]+${GEWAEHLT[*]}}"
log "Zusatzprogramme gewählt: ${_gewaehlt:-keine}"

FEHLEND=()
if [ "$HAT_APT" -eq 1 ]; then
    for p in "${PFLICHT_PAKETE[@]}" ${GEWAEHLT[@]+"${GEWAEHLT[@]}"}; do
        paket_da "$p" || FEHLEND+=("$p")
    done
fi

# ---------------------------------------------------------------- Zusammenfassung und Zustimmung
SCHRITTE="Das passiert jetzt:

1. Systempakete: "
if [ "$HAT_APT" -eq 0 ]; then
    SCHRITTE+="Dieses System hat kein apt. Bitte installieren Sie selbst: Python ab 3.11 mit venv, Tesseract mit deutschem Sprachpaket (siehe LIES-MICH-LINUX.txt). Das Skript macht ohne diesen Schritt weiter."
elif [ "${#FEHLEND[@]}" -eq 0 ]; then
    SCHRITTE+="alles Nötige ist schon installiert."
else
    SCHRITTE+="fehlen noch: ${FEHLEND[*]}
   Sie werden einmal nach Ihrem Passwort gefragt (Administratorrechte nur für diesen Schritt, Quelle: die Paketquellen Ihres Systems)."
fi
SCHRITTE+="

2. Programm kopieren nach $ZIEL
3. Python-Pakete (Pillow, pypdfium2, pypdf, certifi, cryptography) in $VENV laden - Quelle pypi.org, ohne Administratorrechte
4. Eintrag „$NAME“ im Anwendungsmenü anlegen

Fortfahren?"
ja_nein "$SCHRITTE" || { echo "Nichts geändert."; exit 0; }
STAND="Systempakete"

# ---------------------------------------------------------------- 1. Systempakete
if [ "$HAT_APT" -eq 1 ] && [ "${#FEHLEND[@]}" -gt 0 ]; then
    APT="$(command -v apt-get)"
    ROOT_CMD=()
    if command -v pkexec >/dev/null 2>&1 && [ "$TEXTMODUS" -eq 0 ] && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
        ROOT_CMD=(pkexec)
    elif command -v sudo >/dev/null 2>&1; then
        ROOT_CMD=(sudo)
    else
        abbruch "Weder pkexec noch sudo gefunden. Installieren Sie als Administrator selbst: ${FEHLEND[*]}"
    fi
    if ! lauf "Systempakete" "${ROOT_CMD[@]}" /bin/sh -c 'DEBIAN_FRONTEND=noninteractive "$0" update && DEBIAN_FRONTEND=noninteractive "$0" install -y "$@"' "$APT" "${FEHLEND[@]}"; then
        abbruch "Die Systempakete konnten nicht installiert werden (Passwort abgebrochen oder keine Verbindung zu den Paketquellen). Einzelheiten: $PROTOKOLL"
    fi
fi

# ---------------------------------------------------------------- Python suchen
STAND="Programm kopieren"
PY=""
for kandidat in python3.14 python3.13 python3.12 python3.11 python3; do
    if command -v "$kandidat" >/dev/null 2>&1 &&
       "$kandidat" -c 'import sys, venv; sys.exit(0 if sys.version_info[:2] >= (3, 11) else 1)' >/dev/null 2>&1; then
        PY="$(command -v "$kandidat")"; break
    fi
done
if [ "$TROCKEN" -eq 0 ] && [ -z "$PY" ]; then
    abbruch "Python ab Version 3.11 mit dem Modul venv wurde nicht gefunden. Unter Debian/Ubuntu: sudo apt install python3 python3-venv"
fi
[ -z "$PY" ] && PY="python3"

# ---------------------------------------------------------------- 2. Programm kopieren
if [ "$TROCKEN" -eq 1 ]; then
    echo "[trocken] Programm kopieren: $QUELLE -> $ZIEL"
else
    TMP_ZIEL="$ZIEL.neu.$$"
    rm -rf -- "$TMP_ZIEL"
    mkdir -p "$TMP_ZIEL" || abbruch "Der Ordner $TMP_ZIEL lässt sich nicht anlegen."
    # Prüfdateien, Beispiele und Windows-Bauskripte brauchen Sie zum Betrieb nicht
    if ! tar -C "$QUELLE" --exclude='./__pycache__' --exclude='./testdaten' --exclude='./testpaket' --exclude='./test_*.py' \
            --exclude='./codepruefer_geprueft.json' --exclude='./*.bat' --exclude='./*.spec' --exclude='./version_info.txt' \
            --exclude='./*.pyw' --exclude='./*.ico' --exclude='./layout-test' --exclude='./werkzeuge' -cf - . | tar -C "$TMP_ZIEL" -xf -; then
        rm -rf -- "$TMP_ZIEL"; abbruch "Das Kopieren des Programms ist fehlgeschlagen."
    fi
    chmod +x "$TMP_ZIEL/start_babierlos.sh" 2>/dev/null
    rm -rf -- "$ZIEL.alt"
    [ -d "$ZIEL" ] && mv -- "$ZIEL" "$ZIEL.alt"
    mv -- "$TMP_ZIEL" "$ZIEL" || abbruch "Das Programm konnte nicht an seinen Platz gelegt werden."
    rm -rf -- "$ZIEL.alt"
    log "Programm kopiert nach $ZIEL"
fi

# ---------------------------------------------------------------- 3. Python-Umgebung
STAND="Python-Umgebung"
if [ "$TROCKEN" -eq 1 ]; then
    echo "[trocken] Umgebung: $PY -m venv $VENV; pip install -r requirements.txt"
else
    if ! { [ -x "$VENV/bin/python" ] && "$VENV/bin/python" "$ZIEL/babierlos.py" --pakete >/dev/null 2>&1; }; then
        lauf "venv anlegen" "$PY" -m venv "$VENV" || abbruch "Die Python-Umgebung konnte nicht angelegt werden. Einzelheiten: $PROTOKOLL"
        lauf "Pakete laden" "$VENV/bin/python" -m pip install --upgrade -r "$ZIEL/requirements.txt" \
            || abbruch "Die Python-Pakete konnten nicht geladen werden (Internetverbindung prüfen). Einzelheiten: $PROTOKOLL"
        "$VENV/bin/python" "$ZIEL/babierlos.py" --pakete >> "$PROTOKOLL" 2>&1 \
            || abbruch "Die Pakete sind geladen, werden aber nicht in ausreichender Fassung erkannt. Einzelheiten: $PROTOKOLL"
    else
        # 1.11.0: Die Umgebung reicht für den Start, aber eine neue Fassung kann Pakete brauchen, die nicht zu den
        # Mindestpaketen gehören (z. B. cryptography für die Handy-Übergabe). Fehlende nachladen, vorhandene nicht anheben.
        # Bisher lud ein Update gar nichts nach (Befund auf Debian, 21.12.2026). Scheitert es (offline), läuft das
        # Programm trotzdem; nur die betroffene Funktion meldet das fehlende Paket.
        lauf "fehlende Pakete nachladen" "$VENV/bin/python" -m pip install -r "$ZIEL/requirements.txt" \
            || echo "Hinweis: Einige Python-Pakete konnten nicht nachgeladen werden (Internetverbindung?). Babierlos startet trotzdem; Einzelheiten: $PROTOKOLL"
    fi
fi

# ---------------------------------------------------------------- 4. Menüeintrag
STAND="Menüeintrag"
menue_text() {
    cat <<EOF
[Desktop Entry]
Type=Application
Name=$NAME
Comment=Dokumentenordner fürs papierlose Büro
Exec="$ZIEL/start_babierlos.sh"
Path=$ZIEL
Icon=$ZIEL/babierlos.png
Terminal=false
Categories=Office;
EOF
}
if [ "$TROCKEN" -eq 1 ]; then
    echo "[trocken] Menüeintrag: $MENUE"; menue_text | sed 's/^/    /'
else
    mkdir -p "$MENUE_DIR" && menue_text > "$MENUE" || abbruch "Der Menüeintrag konnte nicht geschrieben werden."
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$MENUE_DIR" >/dev/null 2>&1
    # KDE Plasma baut sein Menue aus einem eigenen Zwischenspeicher; ohne diesen Aufruf fehlt der neue Eintrag zunaechst
    # (belegt auf Debian 13/KDE am 10.12.2026: Eintrag erschien erst nach kbuildsycoca6 --noincremental).
    for kb in kbuildsycoca6 kbuildsycoca5; do
        if command -v "$kb" >/dev/null 2>&1; then "$kb" --noincremental >/dev/null 2>&1; break; fi
    done
fi

# ---------------------------------------------------------------- Ende
log "Fertig"
if [ "$TROCKEN" -eq 1 ]; then
    echo "[trocken] Nichts wurde verändert."
    exit 0
fi
HINWEISE=""
paket_da chromium || HINWEISE+="
- Ohne Chromium öffnet sich das Programm in einem normalen Browserfenster mit Tabs (Nachinstallieren: sudo apt install chromium)."
paket_da ghostscript || HINWEISE+="
- PDF/A ist aus, solange Ghostscript fehlt."
paket_da libreoffice || HINWEISE+="
- Word-/Excel-Dateien lassen sich ohne LibreOffice nicht importieren."
if ja_nein "$NAME ist installiert.

Programm: $ZIEL
Menü: Anwendungen → Büro → $NAME (je nach Menü kann es einen Moment dauern, bis der Eintrag erscheint).
Beim Anmelden starten: im Programm unter Einstellungen.
Protokoll des Installers: $PROTOKOLL${HINWEISE:+

Hinweise:$HINWEISE}

Jetzt starten?"; then
    nohup "$ZIEL/start_babierlos.sh" >/dev/null 2>&1 &
fi
exit 0
