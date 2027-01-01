#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Baut babierlos_<Fassung>_amd64.deb aus dem Programmordner, in dem dieser Ordner deb/ liegt.
# Aufruf: sh deb/build_deb.sh [Paketfassung] [Ausgabeordner]   (ohne Angabe: Programmversion, aktueller Ordner)
# Vorabfassung: Paketfassung mit Tilde, z. B. 1.13.0~rc1 (gilt für apt als älter als 1.13.0).
# Neubau nach einer Lieferung: Paketfassung mit Plus, z. B. 1.13.0+2. Bei gleicher Fassung lässt apt das alte Paket stehen.
# Braucht: dpkg-deb, python3 mit pip und Pillow, Internet (pypi.org).
set -eu
hier=$(cd "$(dirname "$0")" && pwd); quelle=$(cd "$hier/.." && pwd)
version=$(sed -n 's/^VERSION = "\([0-9.]*\)".*/\1/p' "$quelle/babierlos_kern.py")
fassung=${1:-$version}; aus=$(mkdir -p "${2:-.}" && cd "${2:-.}" && pwd)
case "$fassung" in
    "$version"|"$version~"*|"$version+"*) ;;
    *) echo "Paketfassung $fassung passt nicht zur Programmversion $version." >&2; exit 1 ;;
esac
export LC_ALL=C.UTF-8 SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-$(stat -c %Y "$quelle/babierlos.py")}"
umask 022
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
r="$tmp/wurzel"; lib="$r/usr/lib/babierlos"; doc="$r/usr/share/doc/babierlos"
mkdir -p "$r/DEBIAN" "$lib/pakete" "$r/usr/bin" "$r/usr/share/applications" "$r/usr/share/metainfo" \
         "$r/usr/share/man/man1" "$doc" "$tmp/wheels"

# 1. Programm
cp "$quelle"/babierlos*.py "$quelle/babierlos.png" "$lib/"
cp -r "$quelle/web" "$quelle/sprachen" "$lib/"
cp "$quelle/CHANGELOG.md" "$quelle/README.md" "$quelle/README.en.md" "$quelle/THIRD-PARTY-NOTICES.txt" "$quelle/THIRD-PARTY-LICENSES.txt" "$quelle/LICENSE" "$lib/"
cp "$quelle/Handbuch.html" "$quelle/Handbuch.en.html" "$lib/"
ln -s ../../../lib/babierlos/Handbuch.html "$doc/Handbuch.html"
ln -s ../../../lib/babierlos/Handbuch.en.html "$doc/Handbuch.en.html"
cp "$hier/dateien/uebernahme.py" "$hier/dateien/start_babierlos.sh" "$lib/"

# 2. Python-Pakete: nur die festgeschriebenen Dateien (Prüfsummen)
pip download -q --no-deps --require-hashes --only-binary=:all: --python-version 3.13 --implementation cp \
    --abi cp313 --abi abi3 --abi none --platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 \
    --platform manylinux_2_17_x86_64 --platform manylinux_2_27_x86_64 -d "$tmp/wheels" -r "$hier/requirements-deb.txt"
pip install -q --no-deps --no-compile --only-binary=:all: --python-version 3.13 --implementation cp \
    --abi cp313 --abi abi3 --abi none --platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 \
    --platform manylinux_2_17_x86_64 --platform manylinux_2_27_x86_64 --target "$lib/pakete" "$tmp"/wheels/*.whl
rm -rf "$lib/pakete/bin"
find "$lib" -name __pycache__ -type d -prune -exec rm -rf {} +
# Lizenztexte, die nicht in UTF-8 vorliegen, umkodieren
find "$lib/pakete" -path '*licenses*' -name '*.txt' | while read -r f; do
    iconv -f UTF-8 -t UTF-8 "$f" >/dev/null 2>&1 || { iconv -f ISO-8859-1 -t UTF-8 "$f" > "$tmp/l" && cp "$tmp/l" "$f"; }
done
mkdir -p "$r/usr/share/lintian/overrides"
cp "$hier/vorlagen/lintian-overrides" "$r/usr/share/lintian/overrides/babierlos"

# 3. Menü, Symbol, Befehl, Handbuchseite
cp "$hier/vorlagen/net.replikant.babierlos.desktop" "$r/usr/share/applications/"
# Chromium meldet das Programmfenster als chrome-127.0.0.1__-Default; dieser unsichtbare Eintrag gibt ihm Name und Symbol
cp "$hier/vorlagen/chrome-127.0.0.1__-Default.desktop" "$r/usr/share/applications/"
datum_kurz=$(date -u -d "@$SOURCE_DATE_EPOCH" +%F)
case "$fassung" in *~*) art=development ;; *) art=stable ;; esac
sed -e "s/@FASSUNG@/$fassung/" -e "s/@DATUM@/$datum_kurz/" -e "s/@ART@/$art/" \
    "$hier/vorlagen/net.replikant.babierlos.metainfo.xml" > "$r/usr/share/metainfo/net.replikant.babierlos.metainfo.xml"
for g in 48 64 128 256; do
    mkdir -p "$r/usr/share/icons/hicolor/${g}x$g/apps"
    python3 -c 'import sys; from PIL import Image; g=int(sys.argv[3]); Image.open(sys.argv[1]).convert("RGBA").resize((g,g), Image.LANCZOS).save(sys.argv[2])' \
        "$quelle/babierlos.png" "$r/usr/share/icons/hicolor/${g}x$g/apps/babierlos.png" "$g"
done
ln -s ../lib/babierlos/start_babierlos.sh "$r/usr/bin/babierlos"
sed -e "s/@FASSUNG@/$fassung/" -e "s/@DATUM@/$datum_kurz/" "$hier/vorlagen/babierlos.1" | gzip -9n > "$r/usr/share/man/man1/babierlos.1.gz"

# 4. Urheberrecht und Änderungsprotokoll
python3 "$hier/copyright_erzeugen.py" "$lib/pakete" > "$doc/copyright"
datum=$(date -R -u -d "@$SOURCE_DATE_EPOCH")
printf 'babierlos (%s) trixie; urgency=medium\n\n  * Babierlos %s for Debian 13.\n  * Changes: see /usr/lib/babierlos/CHANGELOG.md (German).\n\n -- Bernhard Lickert <babierlos@replikant.net>  %s\n' \
    "$fassung" "$version" "$datum" | gzip -9n > "$doc/changelog.gz"

# 5. Rechte
find "$r" -type d -exec chmod 755 {} +
find "$r" -type f -exec chmod 644 {} +
chmod 755 "$lib/start_babierlos.sh"

# 6. Steuerdateien
cat > "$r/DEBIAN/control" <<STEUER
Package: babierlos
Version: $fassung
Architecture: amd64
Maintainer: Bernhard Lickert <babierlos@replikant.net>
Installed-Size: $(du -sk --exclude=DEBIAN "$r" | cut -f1)
Depends: python3 (>= 3.13~), python3 (<< 3.14), libc6 (>= 2.28), libgcc-s1, libstdc++6, zlib1g, tesseract-ocr, tesseract-ocr-deu, tesseract-ocr-eng, xdg-utils
Recommends: chromium, kdialog | zenity
Suggests: libreoffice, ghostscript
Section: text
Priority: optional
Homepage: https://replikant.net/
Description: paperless document archive for your own computer
 Babierlos imports and scans documents, makes them searchable with text
 recognition and keeps the originals. It runs locally and shows its window in
 a browser.
 .
 This package bundles the Python libraries it needs below
 /usr/lib/babierlos/pakete. Updates of these libraries come with a new
 Babierlos package, not through Debian.
 .
 Developed by Bernhard Lickert with Claude (Anthropic). No warranty.
STEUER
cat > "$r/DEBIAN/postinst" <<'SKRIPT'
#!/bin/sh
set -e
if [ "$1" = "configure" ] && command -v py3compile >/dev/null 2>&1; then
    py3compile -p babierlos /usr/lib/babierlos
fi
SKRIPT
cat > "$r/DEBIAN/prerm" <<'SKRIPT'
#!/bin/sh
set -e
find /usr/lib/babierlos -name __pycache__ -type d -prune -exec rm -rf {} +
SKRIPT
chmod 755 "$r/DEBIAN/postinst" "$r/DEBIAN/prerm"
( cd "$r" && find . -type f ! -path './DEBIAN/*' -printf '%P\0' | sort -z | xargs -0 md5sum > DEBIAN/md5sums )
chmod 644 "$r/DEBIAN/control" "$r/DEBIAN/md5sums"
ziel="$aus/babierlos_${fassung}_amd64.deb"
dpkg-deb --root-owner-group -Zxz --build "$r" "$ziel" >/dev/null
echo "$ziel"
