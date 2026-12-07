"""Read version information without passing Python source through a shell."""
import argparse
from pathlib import Path
import platform
import runpy
import struct
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("check-python", "app-version", "runtime-versions"))
    mode = parser.parse_args().mode

    if mode == "check-python":
        if (sys.version_info[:2] != (3, 12) or struct.calcsize("P") != 8
                or platform.machine().upper() not in ("AMD64", "X86_64")):
            sys.exit("Use x64 Python 3.12.")
    elif mode == "app-version":
        source = Path(__file__).resolve().parents[1] / "core" / "version.py"
        print(runpy.run_path(str(source))["VERSION"])
    else:
        from PySide6 import __version__ as pyside_version
        from PySide6.QtCore import qVersion

        print(f"Python {platform.python_version()}; PySide6 {pyside_version}; Qt {qVersion()}")


if __name__ == "__main__":
    main()
