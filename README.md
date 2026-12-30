# Snappy Play

A light, fast audio previewer for Windows, built first for screen reader users. Every function is a key press, and everything it tells you is spoken through NVDA or JAWS. It opens almost instantly, takes focus reliably, and gets out of the way.

It also has a simple, high-contrast window with a mouse-friendly progress bar and menus, so sighted and low-vision people can use it too.

It plays any audio format, and the audio track of video files, using the mpv library.

![The Snappy Play window in its dark theme: a menu bar, the file name "Tech Tuesday - Episode 12.mp3" in large white text, the chapter name beneath it, a wide progress bar partly filled in gold with tick marks at each chapter, elapsed and remaining time, three large buttons for previous, pause and next, and a status line reading Playing, Volume 100%, Speed 1x, Jump 0:10.](docs/screenshot.png)

## What it does

- Starts playing in a fraction of a second.
- Jumps of 1 second, 5 seconds, 30 seconds and 5 minutes on the arrow keys, plus a jump whose length you set on the fly. Each jump is announced.
- Speaks the elapsed time, time remaining, length, file name and chapter on request.
- Chapters, including markers exported from Reaper into MP3 files.
- Bookmarks, an A to B loop, and resume for long files.
- Speed control that keeps the pitch.
- Select several files in Explorer and press Enter, or copy them and press Ctrl+V in Snappy Play.
- Global hotkeys that work from any program.
- Dark, light and high-contrast themes, and three text sizes.
- Every command is also in the menus, and F1 lists every key.

It collects nothing and makes no network connections.

## Installing

1. Download the installer, `Snappy.Play.Setup`, from the latest release: https://github.com/1EyeBiney/snappy-play/releases/latest
2. Run it. Your browser may say the file is not commonly downloaded, and Windows may show "Windows protected your PC". Both happen because the installer is new and not signed. In the Windows message choose "More info", then "Run anyway".
3. The installer needs no administrator rights. It installs for your user account only and adds Snappy Play to Explorer's Open With list.
4. To make it the default for a file type: select a file in Explorer, open the context menu, choose Open with, then Choose another app, pick Snappy Play, and choose Always.

It needs 64-bit Windows 10 or 11. For speech it needs NVDA or JAWS running; without one of them it still plays and shows everything on screen, but says nothing. Nothing else has to be installed: it brings its own copy of Python and the mpv player library.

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
- Ctrl+Home, Ctrl+End: first, last file in the list.

The file list:
- L: open the list of files in its own window. Escape closes it.
- Arrow keys, Home, End, Page Up and Page Down move through the names.
- Type the start of a name to go to the first file that begins that way. One letter, pressed again, steps through the names starting with it.
- Enter: play the selected file and close the list. Space: play it and stay in the list.
- Delete: take the file out of the list. The file itself is not deleted.
- Alt+Up, Alt+Down: move the file up or down the list.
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
- S: shuffle on or off. On plays the list in random order, starting from the current file; off returns to name order. Shuffle is off each time Snappy Play starts.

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
- Question mark: a short spoken reminder of the main keys.
- Help menu, Key list on the web: opens this page's key list in your browser.
- Ctrl+O: open files, or a playlist (m3u, m3u8). Ctrl+Shift+O: open a folder; browse to it, or paste its path.
- Ctrl+R: reopen the last folder. The File menu lists the last ten under Recent folders.
- Ctrl+S: save the list as a playlist file.
- Started without a file, for example from a shortcut, Snappy Play puts back the list from last time, paused at the file it was on. Space plays. Opening a single file does not replace that list. This can be turned off in the Options menu.
- Options menu: turn the spoken announcements on or off, including whether anything is spoken when the next file starts by itself; remember the place in folders; sort folders by file name. The choices are saved in `config.ini`.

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
- A folder reopens at the file you had reached in it. Ctrl+Home goes back to its first file. Reaching the end of the folder, or returning to the first file, forgets the place.
- Opening or pasting a folder plays every audio and video file in it, including subfolders. A very large folder takes a while to search: Snappy Play says "Searching", then the number of files found every 5 seconds, and Escape cancels the search instead of quitting. The search stops at 10,000 files and plays those; change `folder_file_limit` in `config.ini` for a different limit.

## Problems and questions

- **Windows security blocks it after installing.** This has happened on one computer. Snappy Play is a new program without a paid code-signing certificate, and some Windows security settings, such as Smart App Control, refuse programs like that. If it happens to you, please report the exact wording of the message.
- **It is silent.** Speech comes from NVDA or JAWS, so one of them has to be running.
- **A key does nothing.** Another program, or your screen reader, may have claimed that key. The global hotkeys can be changed or turned off in the settings file.
- **Anything else.** Report problems and ideas on the Issues page: https://github.com/1EyeBiney/snappy-play/issues

## Settings and saved data

Both live in `%APPDATA%\Snappy Play`:
- `config.ini`: settings, with a comment above each one. Created on first run. Restart Snappy Play after changing it.
- `state.json`: bookmarks, resume positions, the place reached in each folder, recent folders, and the chosen theme and text size.
- `last_list.json`: the list from last time, read only when Snappy Play starts without a file.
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
- `snappy/`: the program. `window.py` holds the window and all key handling; `player.py` wraps mpv; `display.py` draws the window; `menus.py` holds the menu bar, the Open dialogs and the key list.
- `launcher/SnappyPlay.cs`: source of `Snappy Play.exe`, the small program Explorer starts.
- `bin/`: the mpv library and NVDA's controller client.
- `tools/build_dist.py`: builds the installable version. `tools/make_icon.py` drew the icon.
- `CHANGELOG.md`: what changed in each version.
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
