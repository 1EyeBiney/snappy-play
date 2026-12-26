# Third-party software in Snappy Play

Snappy Play itself is Copyright (C) 2026 Brian Clark and is free software under the GNU General Public License, version 3 or (at your option) any later version. See the file `LICENSE`.

The installer also contains the following software, which belongs to its own authors and comes under its own licences. Each is passed on unmodified.

## mpv (libmpv-2.dll)

- What it does: plays the audio.
- Version: mpv v0.42.0-3-g902818753, built with FFmpeg N-128504-g9f690c6a4.
- Licence: GNU General Public License. mpv is GPL version 2 or later; this build includes FFmpeg configured under GPL version 3, so the combined library is distributed under GPL version 3. The licence text is in `LICENSE`.
- Binary from: the shinchiro Windows builds, release 20261106, file `mpv-dev-x86_64-20261106-git-9028187538.7z`, at https://github.com/shinchiro/mpv-winbuild-cmake/releases
- Source code: mpv at https://github.com/mpv-player/mpv (commit 902818753); FFmpeg at https://git.ffmpeg.org/ffmpeg.git (commit 9f690c6a4); the build scripts, which fetch the exact sources of mpv and every library compiled into it, at https://github.com/shinchiro/mpv-winbuild-cmake

## python-mpv (mpv.py)

- What it does: lets Python talk to the mpv library.
- Version: 1.0.8.
- Licence: GPL version 2 or later, or LGPL version 2.1 or later, at your choice.
- Source code: https://github.com/jaseg/python-mpv

## NVDA Controller Client (nvdaControllerClient.dll)

- What it does: sends speech to the NVDA screen reader.
- Version: from NVDA 2025.3.3.
- Licence: GNU Lesser General Public License, version 2.1. The licence text is in `bin/nvdaControllerClient-license.txt`.
- Source code: https://github.com/nvaccess/nvda (the `extras/controllerClient` folder)

## Python (the `python` folder in the installed program)

- What it does: runs the program.
- Version: 3.13.9, the official embeddable package from https://www.python.org
- Licence: Python Software Foundation License Version 2. The licence text is in `LICENSE.txt` inside that folder.
- Source code: https://github.com/python/cpython

## JAWS

Snappy Play can speak through the JAWS screen reader when JAWS is installed, by calling the programming interface that JAWS itself provides. No part of JAWS is included with Snappy Play.

## Getting the source code

The complete source code of Snappy Play is at https://github.com/1EyeBiney/snappy-play

If you cannot get the source code of any GPL or LGPL component above from the links given, open an issue at that address and it will be provided.
