"""Build the version of Snappy Play that installs on someone else's computer.

    python tools/build_dist.py              assemble dist/Snappy Play and the installer script
    python tools/build_dist.py --download   also fetch the embeddable Python if it is not cached

What it produces:
    dist/Snappy Play/        a complete, self-contained copy: its own Python, the
                             mpv library, the speech library and the program
    build/SnappyPlay.iss     an Inno Setup script that turns that folder into
                             "Snappy Play Setup <version>.exe"

Nothing is downloaded unless --download is given.
"""
import hashlib
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from snappy import APP_NAME, __version__  # noqa: E402
from snappy.playlist import MEDIA_EXTENSIONS  # noqa: E402
from snappy.register import CAPABILITIES, DESCRIPTION, PROG_ID, compile_launcher  # noqa: E402

# The embeddable Python: a small official build meant for bundling with a program.
PYTHON_VERSION = "3.13.9"
PYTHON_URL = f"https://www.python.org/ftp/python/{PYTHON_VERSION}/python-{PYTHON_VERSION}-embed-amd64.zip"
# Set after the first download has been checked, so a changed file is refused.
PYTHON_SHA256 = "91d828c2da3a029b41699e918674a0cb379c02cf20dab9c501306885f837402a"

BUILD = os.path.join(ROOT, "build")
CACHE = os.path.join(BUILD, "cache")
DIST = os.path.join(ROOT, "dist")
APP_DIR = os.path.join(DIST, APP_NAME)
ICON = os.path.join(ROOT, "launcher", "SnappyPlay.ico")
PYTHON_ZIP = os.path.join(CACHE, os.path.basename(PYTHON_URL))

# A fixed identity for the installer, so a new version upgrades the old one.
INSTALLER_APP_ID = "{{6C0B5F0E-6B7C-4E55-9B1B-5A9E2D1B7A41}"

# Not shipped: it registers the development copy and compiles the launcher.
EXCLUDED_MODULES = {"register.py"}


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def get_python_zip(download):
    if not os.path.exists(PYTHON_ZIP):
        if not download:
            raise SystemExit(
                f"The embeddable Python is not cached yet.\n"
                f"Run again with --download to fetch {PYTHON_URL}\n"
                f"or put that file at {PYTHON_ZIP}")
        os.makedirs(CACHE, exist_ok=True)
        print(f"Downloading {PYTHON_URL}")
        urllib.request.urlretrieve(PYTHON_URL, PYTHON_ZIP)
    actual = sha256(PYTHON_ZIP)
    if PYTHON_SHA256 is None:
        print(f"Note: PYTHON_SHA256 is not set. This file's hash is {actual}")
    elif actual != PYTHON_SHA256:
        raise SystemExit(f"{PYTHON_ZIP} does not match the expected hash; delete it and download again.")
    return PYTHON_ZIP


def find_mpv_module():
    """The python-mpv package is a single file, mpv.py."""
    import importlib.util
    spec = importlib.util.find_spec("mpv")
    if spec is None or not spec.origin or not spec.origin.endswith("mpv.py"):
        raise SystemExit("Cannot find the mpv package. Install it with: python -m pip install mpv")
    return spec.origin


def assemble(download):
    python_zip = get_python_zip(download)
    mpv_dll = os.path.join(ROOT, "bin", "libmpv-2.dll")
    if not os.path.exists(mpv_dll):
        raise SystemExit(f"Missing {mpv_dll}; see README.md for where to download it.")

    if os.path.exists(APP_DIR):
        remove_tree(APP_DIR)
    os.makedirs(APP_DIR, exist_ok=True)

    # The program.
    shutil.copy2(os.path.join(ROOT, "snappy_play.pyw"), APP_DIR)
    os.makedirs(os.path.join(APP_DIR, "snappy"), exist_ok=True)
    for name in sorted(os.listdir(os.path.join(ROOT, "snappy"))):
        if name.endswith(".py") and name not in EXCLUDED_MODULES:
            shutil.copy2(os.path.join(ROOT, "snappy", name), os.path.join(APP_DIR, "snappy"))

    # The libraries.
    shutil.copytree(os.path.join(ROOT, "bin"), os.path.join(APP_DIR, "bin"), dirs_exist_ok=True)

    # Its own Python. The ._pth file lists where that Python may import from:
    # its standard library, the program folder above it, and site-packages.
    python_dir = os.path.join(APP_DIR, "python")
    with zipfile.ZipFile(python_zip) as z:
        z.extractall(python_dir)
    pth = [n for n in os.listdir(python_dir) if n.endswith("._pth")]
    if len(pth) != 1:
        raise SystemExit(f"Expected one ._pth file in the embeddable Python, found {pth}")
    stdlib_zip = pth[0].replace("._pth", ".zip")
    with open(os.path.join(python_dir, pth[0]), "w", encoding="utf-8") as f:
        f.write(f"{stdlib_zip}\n.\n..\nLib\\site-packages\n")
    site_packages = os.path.join(python_dir, "Lib", "site-packages")
    os.makedirs(site_packages, exist_ok=True)
    shutil.copy2(find_mpv_module(), site_packages)

    # Licences of everything shipped.
    licenses = os.path.join(APP_DIR, "licenses")
    os.makedirs(licenses, exist_ok=True)
    for source, name in (
        (os.path.join(ROOT, "LICENSE"), "Snappy Play and mpv - GPL.txt"),
        (os.path.join(ROOT, "THIRD-PARTY-NOTICES.md"), "Third-party notices.txt"),
        (os.path.join(ROOT, "bin", "nvdaControllerClient-license.txt"), "NVDA controller client.txt"),
        (os.path.join(python_dir, "LICENSE.txt"), "Python.txt"),
    ):
        if os.path.exists(source):
            shutil.copy2(source, os.path.join(licenses, name))
        else:
            raise SystemExit(f"Licence file missing: {source}")

    # The launcher exe. With no launcher.cfg beside it, it uses python\pythonw.exe.
    compile_launcher(os.path.join(APP_DIR, APP_NAME + ".exe"))


def smoke_test():
    """Check the bundled Python can load the whole program, using nothing from this machine's Python."""
    python = os.path.join(APP_DIR, "python", "python.exe")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
    code = ("import sys, snappy.window, snappy.config, snappy.store; "
            "assert sys.prefix.lower().startswith(sys.argv[1].lower()), sys.prefix; "
            "print('bundled Python', sys.version.split()[0], 'loads Snappy Play')")
    result = subprocess.run([python, "-c", code, APP_DIR], capture_output=True, text=True, env=env, cwd=APP_DIR)
    print((result.stdout + result.stderr).strip())
    if result.returncode != 0:
        raise SystemExit("The assembled copy failed its check.")


def write_installer_script():
    exe = "{app}\\" + APP_NAME + ".exe"
    command = f'""{exe}"" ""%1""'
    lines = []

    def reg(subkey, name, data, flags=""):
        entry = f'Root: HKCU; Subkey: "{subkey}"; ValueType: string; ValueName: "{name}"; ValueData: "{data}"'
        lines.append(entry + (f"; Flags: {flags}" if flags else ""))

    application = rf"Software\Classes\Applications\{APP_NAME}.exe"
    for base in (rf"Software\Classes\{PROG_ID}", application):
        reg(base + r"\shell\open", "FriendlyAppName", APP_NAME, "uninsdeletekey")
        reg(base + r"\shell\open", "MultiSelectModel", "Player")
        reg(base + r"\shell\open\command", "", command)
    reg(application, "FriendlyAppName", APP_NAME, "uninsdeletekey")
    reg(rf"Software\Classes\{PROG_ID}", "FriendlyAppName", APP_NAME, "uninsdeletekey")
    reg(CAPABILITIES, "ApplicationName", APP_NAME, "uninsdeletekey")
    reg(CAPABILITIES, "ApplicationDescription", DESCRIPTION)
    reg(r"Software\SnappyPlay", "Installed", "1", "uninsdeletekey")
    reg(r"Software\RegisteredApplications", APP_NAME, CAPABILITIES, "uninsdeletevalue")
    for extension in sorted(MEDIA_EXTENSIONS):
        reg(rf"Software\Classes\{extension}\OpenWithProgids", PROG_ID, "", "uninsdeletevalue")
        reg(CAPABILITIES + r"\FileAssociations", extension, PROG_ID)
        reg(application + r"\SupportedTypes", extension, "")

    script = f"""\
; Generated by tools/build_dist.py. Do not edit by hand; edit that script.
[Setup]
AppId={INSTALLER_APP_ID}
AppName={APP_NAME}
AppVersion={__version__}
AppVerName={APP_NAME} {__version__}
AppPublisher=Brian Clark
AppPublisherURL=https://github.com/1EyeBiney/snappy-play
AppCopyright=Copyright (C) 2026 Brian Clark
VersionInfoVersion={__version__}
VersionInfoDescription={APP_NAME} Setup
SetupIconFile={ICON}
DefaultDirName={{localappdata}}\\Programs\\{APP_NAME}
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
ChangesAssociations=yes
Compression=lzma2/max
SolidCompression=yes
OutputDir={DIST}
OutputBaseFilename={APP_NAME} Setup {__version__}
UninstallDisplayName={APP_NAME}
UninstallDisplayIcon={exe}
WizardStyle=classic
CloseApplications=yes

[Files]
Source: "{APP_DIR}\\*"; DestDir: "{{app}}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{{autoprograms}}\\{APP_NAME}"; Filename: "{exe}"

[Registry]
{chr(10).join(lines)}

[UninstallDelete]
; Python writes these caches the first time the program runs.
Type: filesandordirs; Name: "{{app}}\\snappy\\__pycache__"
Type: filesandordirs; Name: "{{app}}\\python\\Lib\\site-packages\\__pycache__"
"""
    os.makedirs(BUILD, exist_ok=True)
    path = os.path.join(BUILD, "SnappyPlay.iss")
    with open(path, "w", encoding="utf-8-sig", newline="\r\n") as f:
        f.write(script)
    return path


def remove_tree(path):
    """Delete a folder, waiting out the brief lock Windows security scanning can hold on it.

    Another program can keep an emptied folder open for much longer. Empty
    folders are harmless, since the build fills them again, so only files
    that cannot be deleted stop the build.
    """
    for attempt in range(15):
        try:
            shutil.rmtree(path)
            return
        except PermissionError:
            time.sleep(1)
    shutil.rmtree(path, ignore_errors=True)  # delete everything that can be deleted
    left = [os.path.join(folder, name) for folder, _dirs, names in os.walk(path) for name in names]
    if left:
        raise SystemExit(f"Could not delete {left[0]} and {len(left) - 1} more; is Snappy Play running from {path}?")


def folder_size_mb(path):
    total = sum(os.path.getsize(os.path.join(folder, name))
                for folder, _dirs, names in os.walk(path) for name in names)
    return total / (1 << 20)


def main(argv):
    if any(a not in ("--download",) for a in argv):
        raise SystemExit(__doc__)
    assemble(download="--download" in argv)
    smoke_test()
    script = write_installer_script()
    print(f"Assembled {APP_DIR} ({folder_size_mb(APP_DIR):.0f} MB)")
    print(f"Installer script written to {script}")
    print("Next: compile it with Inno Setup (ISCC.exe) to produce the Setup exe.")


if __name__ == "__main__":
    main(sys.argv[1:])
