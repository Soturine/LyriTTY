# PyInstaller: one folder with the console program and the Studio. FFmpeg is not bundled.
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

root = Path(SPECPATH).parent
datas = collect_data_files("lyritty") + collect_data_files("textual")
hidden = collect_submodules("lyritty") + collect_submodules("textual.widgets") + ["_cffi_backend", "_miniaudio"]
unused = ["tkinter", "unittest", "pytest", "hypothesis", "IPython", "PIL", "PySide6.QtNetwork", "PySide6.QtQml"]

ENTRIES = ("entry_cli", "entry_studio")
# One analysis for both programs: they share every library, and doing it twice doubles the build time.
found = Analysis([str(root / "packaging" / f"{e}.py") for e in ENTRIES], pathex=[str(root / "src")], datas=datas,
                 hiddenimports=hidden, excludes=unused)
modules = PYZ(found.pure)


def scripts(entry):
    """The start-up hooks plus only this program's own script."""
    return [s for s in found.scripts if s[0] == entry or s[0] not in ENTRIES]


icon = str(root / "packaging" / "lyritty.ico")
cli_exe = EXE(modules, scripts("entry_cli"), exclude_binaries=True, name="lyritty", console=True, icon=icon, upx=False)
studio_exe = EXE(modules, scripts("entry_studio"), exclude_binaries=True, name="LyriTTY Studio", console=False,
                 icon=icon, upx=False)
COLLECT(cli_exe, studio_exe, found.binaries, found.datas, name="LyriTTY", upx=False)
