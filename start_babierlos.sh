#!/usr/bin/env bash
# Babierlos - Start unter Linux (Entwurf, nicht auf einem echten Desktop geprueft)
# Zweck: Python >= 3.11 finden, die benoetigten Pakete in eine eigene Umgebung (venv) legen - nur nach
# Ihrer Zustimmung - und das Programm starten. Es wird nichts im System veraendert und nichts als root getan.
set -u
cd "$(dirname "$(readlink -f "$0")")" || exit 1

NAME="Babierlos"
SKRIPT="babierlos.py"
VENV="${XDG_DATA_HOME:-$HOME/.local/share}/Babierlos/venv"

if [ ! -f "$SKRIPT" ]; then
    echo "Die Datei $SKRIPT fehlt in diesem Ordner. Bitte das ZIP vollstaendig entpacken."
    exit 1
fi

# --- 1. Python >= 3.11 suchen ------------------------------------------------------
PY=""
for kandidat in python3.14 python3.13 python3.12 python3.11 python3 python; do
    if command -v "$kandidat" >/dev/null 2>&1 &&
       "$kandidat" -c 'import sys; sys.exit(0 if sys.version_info[:2] >= (3, 11) else 1)' >/dev/null 2>&1; then
        PY="$(command -v "$kandidat")"
        break
    fi
done
if [ -z "$PY" ]; then
    echo "$NAME braucht Python ab Version 3.11, gefunden wurde keines."
    echo "Installieren Sie es mit dem Paketmanager Ihrer Distribution, zum Beispiel:"
    echo "  Debian/Ubuntu:  sudo apt install python3 python3-venv"
    echo "  Fedora:         sudo dnf install python3"
    echo "  Arch:           sudo pacman -S python"
    echo "Starten Sie danach diese Datei noch einmal."
    exit 1
fi

# --- 2. Pakete: eigene Umgebung, nur nach Zustimmung ---------------------------------
if [ -x "$VENV/bin/python" ] && "$VENV/bin/python" "$SKRIPT" --pakete >/dev/null 2>&1; then
    PY="$VENV/bin/python"
elif "$PY" "$SKRIPT" --pakete >/dev/null 2>&1; then
    : # System-Python hat schon alles in ausreichender Fassung
else
    echo "Es fehlen Python-Pakete (oder sie sind zu alt): Pillow, pypdfium2, pypdf, certifi."
    echo
    echo "Ich kann sie fuer Sie installieren, wenn Sie J eingeben:"
    echo "  Was:      die Pakete aus requirements.txt"
    echo "  Woher:    https://pypi.org (der offizielle Python-Paketserver)"
    echo "  Wohin:    nur in den Ordner $VENV"
    echo "  Rechte:   keine, kein sudo; das System bleibt unveraendert"
    printf "Pakete jetzt installieren? J = ja, N = nein: "
    read -r antwort
    case "$antwort" in
        j|J) ;;
        *) echo "Nichts installiert. Alternativ: Pakete selbst mit dem Paketmanager installieren."; exit 1 ;;
    esac
    if ! "$PY" -m venv "$VENV"; then
        echo "Die Python-Umgebung konnte nicht angelegt werden."
        echo "Unter Debian/Ubuntu fehlt meist das Paket python3-venv:  sudo apt install python3-venv"
        exit 1
    fi
    if ! "$VENV/bin/python" -m pip install --upgrade -r requirements.txt; then
        echo "Die Installation der Pakete ist fehlgeschlagen. Pruefen Sie die Internetverbindung."
        exit 1
    fi
    if ! "$VENV/bin/python" "$SKRIPT" --pakete; then
        echo "Die Pakete sind installiert, werden aber nicht in ausreichender Fassung geladen."
        exit 1
    fi
    PY="$VENV/bin/python"
fi

# --- 3. Starten -------------------------------------------------------------------------
exec "$PY" "$SKRIPT" "$@"
