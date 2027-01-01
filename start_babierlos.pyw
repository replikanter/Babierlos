# -*- coding: utf-8 -*-
# Autor: Bernhard Lickert, entwickelt mit Claude (Anthropic)
# Copyright 2026 – Nutzung auf eigene Gefahr, keine Haftung
# SPDX-License-Identifier: GPL-3.0-or-later
# Babierlos v1.14.1 – Start ohne Konsolenfenster (Doppelklick oder über start_babierlos.bat)
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
try:
    import babierlos
    sys.exit(babierlos.main())
except SystemExit:
    raise
except BaseException:
    try:
        import ctypes
        msg = traceback.format_exc()[-1500:]
        ctypes.windll.user32.MessageBoxW(
            0, "Babierlos konnte nicht gestartet werden:\n\n" + msg +
            "\n\nBitte start_babierlos.bat ausführen (Systemprüfung) und Handbuch lesen.",
            "Babierlos v1.14.1", 0x10)
    except Exception:
        traceback.print_exc()
    sys.exit(1)
