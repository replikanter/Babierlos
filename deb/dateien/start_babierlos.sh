#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Start der .deb-Fassung. Der Autostart des Programms zeigt auf diese Datei.
hier=$(dirname "$(readlink -f "$0")")
/usr/bin/python3 -s -B "$hier/uebernahme.py" "$@"
rc=$?
if [ "${1:-}" = "--alte-installation-entfernen" ]; then
    exit "$rc"
fi
PYTHONPATH="$hier/pakete" exec /usr/bin/python3 -s "$hier/babierlos.py" "$@"
