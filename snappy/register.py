"""Tell Windows Explorer about Snappy Play, or remove every trace of that.

    python -m snappy.register            add Snappy Play to Open With
    python -m snappy.register --remove   take it all out again

Everything is written under the current user's part of the registry only.
This does not make Snappy Play the default program for anything: Windows
only lets the user choose that.
"""
import ctypes
import glob
import os
import subprocess
import sys
import winreg

from . import APP_NAME, ROOT
from .playlist import MEDIA_EXTENSIONS

PROG_ID = "SnappyPlay.Media"
CLASSES = r"Software\Classes"
CAPABILITIES = r"Software\SnappyPlay\Capabilities"
REGISTERED_APPS = r"Software\RegisteredApplications"
DESCRIPTION = "A light, fast, keyboard-only audio previewer."

HKCU = winreg.HKEY_CURRENT_USER


EXE_NAME = APP_NAME + ".exe"
EXE_PATH = os.path.join(ROOT, EXE_NAME)
APPLICATION_KEY = rf"{CLASSES}\Applications\{EXE_NAME}"


def compile_launcher(exe_path):
    """Compile launcher/SnappyPlay.cs with the C# compiler that is part of Windows."""
    windows = os.environ.get("SystemRoot", r"C:\Windows")
    compilers = sorted(glob.glob(os.path.join(windows, r"Microsoft.NET\Framework64\v4*\csc.exe")))
    if not compilers:
        raise SystemExit("Cannot find the C# compiler (csc.exe) that normally comes with Windows.")
    source = os.path.join(ROOT, "launcher", "SnappyPlay.cs")
    icon = os.path.join(ROOT, "launcher", "SnappyPlay.ico")
    result = subprocess.run(
        [compilers[-1], "/nologo", "/target:winexe", "/optimize+", f"/win32icon:{icon}",
         f"/out:{exe_path}", source],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise SystemExit(f"Building {os.path.basename(exe_path)} failed:\n{result.stdout}{result.stderr}")


def build_launcher():
    """Build Snappy Play.exe in the project folder, and note where Python is."""
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(pythonw):
        raise SystemExit(f"Cannot find pythonw.exe next to {sys.executable}")
    with open(os.path.join(ROOT, "launcher.cfg"), "w", encoding="utf-8") as f:
        f.write(pythonw + "\n")
    compile_launcher(EXE_PATH)


def command_line():
    return f'"{EXE_PATH}" "%1"'


def _set(key_path, name, value):
    with winreg.CreateKey(HKCU, key_path) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)


def _delete_tree(key_path):
    try:
        with winreg.OpenKey(HKCU, key_path, 0, winreg.KEY_ALL_ACCESS) as key:
            while True:
                try:
                    child = winreg.EnumKey(key, 0)
                except OSError:
                    break
                _delete_tree(key_path + "\\" + child)
        winreg.DeleteKey(HKCU, key_path)
    except FileNotFoundError:
        pass


def _delete_value(key_path, name):
    try:
        with winreg.OpenKey(HKCU, key_path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
    except FileNotFoundError:
        pass


def _delete_key_if_empty(key_path):
    try:
        with winreg.OpenKey(HKCU, key_path) as key:
            subkeys, values, _ = winreg.QueryInfoKey(key)
        if not subkeys and not values:
            winreg.DeleteKey(HKCU, key_path)
    except FileNotFoundError:
        pass


def _tell_explorer():
    SHCNE_ASSOCCHANGED = 0x08000000
    ctypes.WinDLL("shell32").SHChangeNotify(SHCNE_ASSOCCHANGED, 0, None, None)


def register():
    build_launcher()
    # Two entries point at the exe: one as a file type handler, one as an
    # application. Windows uses both when it builds the Open With list.
    for base in (rf"{CLASSES}\{PROG_ID}", APPLICATION_KEY):
        verb = base + r"\shell\open"
        _set(verb, "FriendlyAppName", APP_NAME)
        # "Player" lets Enter open more than 15 selected files at once.
        _set(verb, "MultiSelectModel", "Player")
        _set(verb + r"\command", "", command_line())
    _set(APPLICATION_KEY, "FriendlyAppName", APP_NAME)

    # Listed in Settings, Default apps, as "Snappy Play".
    _set(CAPABILITIES, "ApplicationName", APP_NAME)
    _set(CAPABILITIES, "ApplicationDescription", DESCRIPTION)
    _set(REGISTERED_APPS, APP_NAME, CAPABILITIES)

    for extension in sorted(MEDIA_EXTENSIONS):
        # Listed under Open With for this file type.
        _set(rf"{CLASSES}\{extension}\OpenWithProgids", PROG_ID, "")
        _set(CAPABILITIES + r"\FileAssociations", extension, PROG_ID)
        _set(APPLICATION_KEY + r"\SupportedTypes", extension, "")
    _tell_explorer()


def unregister():
    for extension in sorted(MEDIA_EXTENSIONS):
        _delete_value(rf"{CLASSES}\{extension}\OpenWithProgids", PROG_ID)
        # Tidy up keys that only existed because of us.
        _delete_key_if_empty(rf"{CLASSES}\{extension}\OpenWithProgids")
        _delete_key_if_empty(rf"{CLASSES}\{extension}")
    _delete_value(REGISTERED_APPS, APP_NAME)
    _delete_tree(r"Software\SnappyPlay")
    _delete_tree(rf"{CLASSES}\{PROG_ID}")
    _delete_tree(APPLICATION_KEY)
    _tell_explorer()


def main(argv):
    if argv == ["--remove"]:
        unregister()
        print(f"{APP_NAME} has been removed from Explorer.")
    elif not argv:
        register()
        print(f"{APP_NAME} is now in Open With for {len(MEDIA_EXTENSIONS)} audio and video file types.")
        print(f"The program file is {EXE_PATH}")
        print("To make it the default for a file type: select a file of that type in Explorer,")
        print("open its context menu, choose Open with, then Choose another app,")
        print(f"pick {APP_NAME}, and choose Always.")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
