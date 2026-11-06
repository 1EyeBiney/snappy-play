# Snappy Play

A light, fast, keyboard-only audio previewer for Windows, built for use with the NVDA screen reader. It has no visual interface: every function is a key press and all feedback is spoken through NVDA.

It plays any audio format, and the audio track of video files, using the mpv library.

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

## Setting up on a new machine

1. Install Python 3.13 or later, and NVDA.
2. Install the mpv package: `python -m pip install mpv`
3. Download the mpv library. Get the latest `mpv-dev-x86_64` archive from https://github.com/shinchiro/mpv-winbuild-cmake/releases and put the `libmpv-2.dll` from it in the `bin` folder. It is too large to keep in this repository.
4. From this folder, run `python -m snappy.register`. This builds `Snappy Play.exe` and adds Snappy Play to Explorer's Open With list.
5. To make it the default for a file type: select a file in Explorer, open the context menu, choose Open with, then Choose another app, pick Snappy Play, and choose Always.

To remove it from Explorer: `python -m snappy.register --remove`

If this folder is moved, run `python -m snappy.register` again from the new location.

## Running the tests

`python -m unittest discover -s tests`

## Layout

- `snappy_play.pyw`: the launcher script.
- `snappy/`: the program. `window.py` holds the window and all key handling; `player.py` wraps mpv.
- `launcher/SnappyPlay.cs`: source of `Snappy Play.exe`, the small program Explorer starts.
- `bin/`: the mpv library and NVDA's controller client.
- `tests/`: automated tests for the parts that need no audio or window.
- `PLAN.md`: the original design and build plan.

## Credits

- mpv, https://mpv.io, plays the audio.
- NVDA Controller Client, from NV Access, provides speech. Its license is in `bin/nvdaControllerClient-license.txt`.
