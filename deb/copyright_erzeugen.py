# SPDX-License-Identifier: GPL-3.0-or-later
"""Erzeugt debian/copyright (DEP-5) aus den Metadaten der beigelegten Pakete."""
import sys
from email.parser import Parser
from pathlib import Path

pakete = Path(sys.argv[1])
print("""Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: Babierlos
Source: https://replikant.net/

Files: *
Copyright: 2026-2027 Bernhard Lickert (developed with Claude, Anthropic)
License: GPL-3.0-or-later
 On Debian systems the full text is in /usr/share/common-licenses/GPL-3.
 This program comes with no warranty.
""")
for info in sorted(pakete.glob("*.dist-info"), key=lambda p: p.name.lower()):
    m = Parser().parsestr((info / "METADATA").read_text(encoding="utf-8"))
    lizenz = m.get("License-Expression") or ""
    if not lizenz:
        kl = [c.split("::")[-1].strip() for c in m.get_all("Classifier", []) if c.startswith("License ::")]
        lizenz = ", ".join(kl) or (m.get("License", "").strip().splitlines() or ["see license files"])[0]
    dateien = sorted(str(p.relative_to(pakete)) for p in info.rglob("*")
                     if p.is_file() and any(k in p.name.upper() for k in ("LICEN", "COPYING", "NOTICE")))
    autor = m.get("Author") or m.get("Author-email") or m.get("Maintainer-email") or f"the {m['Name']} authors"
    print(f"Files: usr/lib/babierlos/pakete/{info.name.split('-')[0]}*\nCopyright: {autor}\nLicense: bundled-{m['Name']}")
    print(f" {m['Name']} {m['Version']}: {lizenz}\n Full license texts under /usr/lib/babierlos/pakete/:")
    for d in dateien or [f"{info.name}/METADATA"]:
        print(f"   {d}")
    print()
