# -*- mode: python ; coding: utf-8 -*-
"""Freeze the application and explicitly enumerate its development-independent assets."""
from importlib.metadata import distribution
from pathlib import Path
import runpy
import sys

ROOT = Path(SPECPATH).resolve().parent
version = runpy.run_path(str(ROOT / "core" / "version.py"))["VERSION"]
assets = ROOT / "assets"

datas = [(str(assets / filename), "assets")
         for filename in ("amber.qss", "systempulse.ico", "waveform.svg", "systempulse.svg")]
datas += [(str(assets / "fonts" / filename), "assets/fonts") for filename in (
    "Inter-Medium.ttf", "Inter-Regular.ttf", "Inter-OFL.txt", "Manrope-Regular.ttf",
    "Manrope-SemiBold.ttf", "OFL.txt",
)]
datas += [(str(path), "assets/lucide") for path in (assets / "lucide").glob("*.svg")]
datas += [(str(assets / "lucide" / "LICENSE"), "assets/lucide")]
datas += [(str(ROOT / "LICENSE"), "."), (str(ROOT / "packaging/THIRD-PARTY.txt"), "licenses")]
datas += [(str(path), "licenses") for path in (ROOT / "packaging/licenses").glob("*.txt")]
for package in ("psutil", "numpy", "pyqtgraph", "colorama"):
    installed = distribution(package)
    for file in installed.files or ():
        if ".dist-info" in file.parts[0] and any(
            term in file.name.lower() for term in ("license", "copying", "notice")
        ):
            datas.append((str(installed.locate_file(file)),
                          str(Path("licenses") / package / Path(*file.parts[1:-1]))))

version_resource = None
if sys.platform == "win32":
    from PyInstaller.utils.win32.versioninfo import (
        FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct,
        VSVersionInfo,
    )

    file_version = (*map(int, version.split(".")), 0)
    version_resource = VSVersionInfo(
        ffi=FixedFileInfo(filevers=file_version, prodvers=file_version, mask=0x3F,
                          flags=0, OS=0x40004, fileType=0x1, subtype=0, date=(0, 0)),
        kids=[
            StringFileInfo([StringTable("040904B0", [
                StringStruct("CompanyName", "SystemPulse"),
                StringStruct("FileDescription", "SystemPulse Desktop System Monitor"),
                StringStruct("FileVersion", version),
                StringStruct("InternalName", "SystemPulse"),
                StringStruct("OriginalFilename", "SystemPulse.exe"),
                StringStruct("ProductName", "SystemPulse"),
                StringStruct("ProductVersion", version),
                StringStruct("LegalCopyright", "Copyright (c) 2026 mrvivek397-hue"),
            ])]),
            VarFileInfo([VarStruct("Translation", [0x0409, 1200])]),
        ],
    )

a = Analysis(
    [str(ROOT / "main.py")], pathex=[str(ROOT)], datas=datas,
    hiddenimports=["PySide6.QtSvg"], excludes=["pytest", "PyQt5", "PyQt6", "PySide2"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name="SystemPulse",
    console=False, upx=False, icon=str(ROOT / "packaging/SystemPulse.ico"),
    version=version_resource,
)
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name="SystemPulse")
