# -*- mode: python ; coding: utf-8 -*-
# PyInstaller-Spezifikation Babierlos – Version wird aus babierlos_kern.py gelesen
import re
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

HERE = Path(SPECPATH)
VERSION = re.search(r'^VERSION\s*=\s*"([^"]+)"', (HERE / "babierlos_kern.py").read_text(encoding="utf-8"),
                    re.M).group(1)
NAME = "babierlos_v" + VERSION.replace(".", "_")

datas = [(str(HERE / "web"), "web"), (str(HERE / "sprachen"), "sprachen"), (str(HERE / "Handbuch.html"), "."), (str(HERE / "Handbuch.en.html"), "."), (str(HERE / "babierlos.png"), "."),
         (str(HERE / "babierlos.ico"), "."),          # 0.4.0: Symbol im Infobereich
         (str(HERE / "THIRD-PARTY-NOTICES.txt"), "."),
         (str(HERE / "LICENSE"), ".")]      # 0.9.4: Hinweise zu den Fremdlizenzen in der EXE
# 0.9.6: certifi (cacert.pem) muss in die EXE - sonst scheitern https-Downloads auf frischem Windows (CERTIFICATE_VERIFY_FAILED).
datas += collect_data_files("certifi")
datas += collect_data_files("pypdfium2")
datas += collect_data_files("pypdfium2_raw")
binaries = collect_dynamic_libs("pypdfium2") + collect_dynamic_libs("pypdfium2_raw")
hiddenimports = ["certifi", "babierlos_kern", "babierlos", "babierlos_sicherung", "babierlos_erechnung", "babierlos_msg", "babierlos_gsinstall", "babierlos_tray", "babierlos_plattform", "babierlos_sprache", "babierlos_update",
                 "babierlos_scan", "babierlos_scandienst",       # 0.10.0: Scan-Modul, wird erst bei Bedarf importiert (nicht sichtbar für PyInstaller)
                 "babierlos_handy", "babierlos_handyserver", "babierlos_qr", "babierlos_zert",   # 1.11.0: Handy-Übergabe, wird erst bei Bedarf importiert
                 "cryptography", "cryptography.hazmat.primitives.asymmetric.ec", "cryptography.x509",   # 1.11.0: Zertifikat der Handy-Übergabe
                 "pypdfium2", "pypdfium2.raw", "pypdfium2_raw", "pypdf", "PIL.Image"]

# 0.6.1: pi-heif (HEIC-Fotos; bis 0.7.1 pillow-heif) einbauen, wenn es in der Bau-Umgebung installiert ist – sonst ohne bauen.
import importlib.util
HEIF = importlib.util.find_spec("pi_heif") is not None
if HEIF:
    from PyInstaller.utils.hooks import collect_submodules
    hiddenimports += ["pi_heif"] + collect_submodules("pi_heif")
    if importlib.util.find_spec("_pi_heif") is not None:       # C-Teil (je nach Fassung eigenes Modul)
        hiddenimports.append("_pi_heif")
    binaries += collect_dynamic_libs("pi_heif")
    try:                                                           # Windows-Räder legen libheif-DLLs in pi_heif.libs
        from PyInstaller.utils.hooks import collect_delvewheel_libs_directory
        datas, binaries = collect_delvewheel_libs_directory("pi_heif", datas=datas, binaries=binaries)
    except Exception as e:                                         # noqa: BLE001 – ältere PyInstaller/kein Libs-Ordner
        print("pi-heif: kein delvewheel-Ordner eingebunden:", e)
print("pi-heif wird " + ("MIT eingebaut (HEIC-Fotos gehen)." if HEIF else
                            "NICHT eingebaut (nicht installiert) – HEIC-Fotos gehen in dieser EXE nicht."))

a = Analysis(
    [str(HERE / "start_babierlos.pyw")],
    pathex=[str(HERE)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "unittest", "test_babierlos", "numpy", "matplotlib", "PyQt5", "PyQt6", "PySide6",
              "pillow_heif", "_pillow_heif"],      # 0.7.2: pillow-heif enthält GPL-Code (x265) – nie in die EXE
    noarchive=False,
)
# 1.14.1: THIRD-PARTY-LICENSES.txt für die EXE entsteht aus den Paketen, die PyInstaller wirklich eingebaut hat. Sie können mehr
# sein und andere Fassungen haben als in der Datei dieses Ordners (die gilt für Quelltext und .deb).
_s = importlib.util.spec_from_file_location("lizenztexte_erzeugen", HERE / "werkzeuge" / "lizenztexte_erzeugen.py")
_lizenztexte = importlib.util.module_from_spec(_s)
_s.loader.exec_module(_lizenztexte)
_ziel = Path(workpath) / "THIRD-PARTY-LICENSES.txt"
_lizenztexte.schreiben(_ziel, _lizenztexte.pakete_aus(n for teil in (a.pure, a.binaries) for n, _, _ in teil))
a.datas += [("THIRD-PARTY-LICENSES.txt", str(_ziel), "DATA")]
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name=NAME,
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(HERE / "babierlos.ico"),
    version=str(HERE / "version_info.txt"),
)
