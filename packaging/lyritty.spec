# PyInstaller: one folder with the console program and the Studio. FFmpeg is not bundled.
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

root = Path(SPECPATH).parent
datas = collect_data_files("lyritty") + collect_data_files("textual")
hidden = collect_submodules("lyritty") + collect_submodules("textual.widgets") + ["_cffi_backend", "_miniaudio"]
unused = ["tkinter", "unittest", "pytest", "hypothesis", "IPython", "PIL", "PySide6.QtNetwork", "PySide6.QtQml"]


def analyse(script):
    return Analysis([str(root / "packaging" / script)], pathex=[str(root / "src")], datas=datas,
                    hiddenimports=hidden, excludes=unused)


cli, studio = analyse("entry_cli.py"), analyse("entry_studio.py")
icon = str(root / "packaging" / "lyritty.ico")
cli_exe = EXE(PYZ(cli.pure), cli.scripts, exclude_binaries=True, name="lyritty", console=True, icon=icon, upx=False)
studio_exe = EXE(PYZ(studio.pure), studio.scripts, exclude_binaries=True, name="LyriTTY Studio", console=False,
                 icon=icon, upx=False)
COLLECT(cli_exe, cli.binaries, cli.datas, studio_exe, studio.binaries, studio.datas, name="LyriTTY", upx=False)
