# Snappy Play

A light, fast, keyboard-only audio previewer for Windows, built for screen reader users. It has no visual interface: every function is a key press and all feedback is spoken through your screen reader. It works with NVDA and JAWS.

It plays any audio format, and the audio track of video files, using the mpv library.

## Installing

1. Download `Snappy Play Setup` from the Releases page: https://github.com/1EyeBiney/snappy-play/releases
2. Run it. Windows may show "Windows protected your PC", because the installer is not signed. Choose "More info", then "Run anyway".
3. The installer needs no administrator rights. It installs for your user account only and adds Snappy Play to Explorer's Open With list.
4. To make it the default for a file type: select a file in Explorer, open the context menu, choose Open with, then Choose another app, pick Snappy Play, and choose Always.

It needs 64-bit Windows 10 or 11, and NVDA or JAWS running for speech. Nothing else has to be installed: it brings its own copy of Python and the mpv player library.

To remove it, uninstall Snappy Play from Windows Settings, Apps, Installed apps.

## Keys

Playback:
- Space: play or pause. At the end of a file, play it again.
- Page Up, Page Down: previous, next file.
- Escape: quit.
- Up, Down: volume.
- Alt+Up, Alt+Down: speed faster, slower. Pitch is preserved.
- Backspace: back to normal speed.

Jumping:
- Left, Right: 5 seconds.
- Shift+Left, Shift+Right: 1 second.
- Ctrl+Left, Ctrl+Right: 30 seconds.
- Alt+Left, Alt+Right: 5 minutes.
- Ctrl+Shift+Left, Ctrl+Shift+Right: the adjustable jump, 10 seconds to begin with.
- Ctrl+Shift+Up, Ctrl+Shift+Down: make the adjustable jump longer or shorter.
- Home: start of the file.
- 1 to 9: jump to 10 to 90 percent.

Chapters:
- Ctrl+Page Down: next chapter.
- Ctrl+Page Up: start of this chapter, or the one before if within 2 seconds of the start.
- C: current chapter name and number.
- Shift+C: how many chapters the file has.

Spoken information:
- T: elapsed time.
- R: time remaining.
- D: total length.
- F: file name, and place in the list.

Files:
- Ctrl+V: play the files or folder copied in Explorer, replacing the list.
- Ctrl+Shift+V: add the copied files to the end of the list.

Loop:
- Left bracket: set the loop start.
- Right bracket: set the loop end and start looping.
- Backslash: loop off.

Bookmarks, saved per file:
- K: add a bookmark here.
- Comma, period: previous, next bookmark.
- Shift+K: delete the nearest bookmark.

Menus and help:
- Alt: the menu bar. Every command is in the menus, with its key beside it.
- F1: the key list, in a text window you can read line by line. Escape closes it.
- Ctrl+O: open files. Ctrl+Shift+O: open a folder.

The window, for sighted and low-vision users:
- Ctrl+T: next colour theme: Dark, Light, High contrast, Follow Windows.
- Ctrl+Plus, Ctrl+Minus: larger, smaller text.

Mouse:
- Click or drag on the progress bar: go to that point.
- Click the three buttons: previous file, play or pause, next file.
- Mouse wheel: volume.
- Drag files or folders from Explorer onto the window: play them.

Global hotkeys, which work while another program has focus:
- Ctrl+Alt+Shift+P: play or pause.
- Ctrl+Alt+Shift+Left, Ctrl+Alt+Shift+Right: jump back, forward.
- The keyboard's media keys: play/pause, next, previous.

## Behaviour

- Only one copy runs. Opening more files hands them to the running copy, which takes focus.
- Files opened together play in name order, with track 2 before track 10.
- At the end of a file the next one starts. Opening a new selection replaces the list.
- A file of 10 minutes or more reopens where you left off.
- Opening or pasting a folder plays every audio and video file in it, including subfolders.

## Settings and saved data

Both live in `%APPDATA%\Snappy Play`:
- `config.ini`: settings, with a comment above each one. Created on first run. Restart Snappy Play after changing it.
- `state.json`: bookmarks and resume positions.
- `error.log`: anything that went wrong.

## Working on the code

To run Snappy Play from this source folder instead of the installer:

1. Install Python 3.13 or later.
2. Install the mpv package: `python -m pip install mpv`
3. Download the mpv library. Get the `mpv-dev-x86_64` archive from https://github.com/shinchiro/mpv-winbuild-cmake/releases and put the `libmpv-2.dll` from it in the `bin` folder. It is too large to keep in this repository.
4. From this folder, run `python -m snappy.register`. This builds `Snappy Play.exe` and adds this copy to Explorer's Open With list.

To take this copy out of Explorer: `python -m snappy.register --remove`

If this folder is moved, run `python -m snappy.register` again from the new location.

## Building the installer

1. Install Inno Setup 6 from https://jrsoftware.org
2. Run `python tools/build_dist.py --download`. This fetches the embeddable Python the first time, assembles a self-contained copy in `dist/Snappy Play`, and writes `build/SnappyPlay.iss`.
3. Compile that script with Inno Setup's `ISCC.exe`. The result is `dist/Snappy Play Setup <version>.exe`.

## Running the tests

`python -m unittest discover -s tests`

## Layout

- `snappy_play.pyw`: the launcher script.
- `snappy/`: the program. `window.py` holds the window and all key handling; `player.py` wraps mpv.
- `launcher/SnappyPlay.cs`: source of `Snappy Play.exe`, the small program Explorer starts.
- `bin/`: the mpv library and NVDA's controller client.
- `tools/build_dist.py`: builds the installable version.
- `tests/`: automated tests for the parts that need no audio or window.
- `PLAN.md`: the original design and build plan.

## Licence

Snappy Play is Copyright (C) 2026 Brian Clark.

It is free software: you can redistribute it and modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version. It is distributed in the hope that it will be useful, but without any warranty. The full text is in the file `LICENSE`.

The software bundled with it, and where to get its source code, is listed in `THIRD-PARTY-NOTICES.md`.

## Credits

- mpv, https://mpv.io, plays the audio.
- NVDA Controller Client, from NV Access, provides speech through NVDA.
- Python, https://www.python.org, runs the program.
