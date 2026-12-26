# Snappy Play: design and build plan

A light, fast, keyboard-only audio previewer for Windows, built in Python and designed for use with NVDA.

## Goals

- Opens and starts playing almost instantly.
- Reliably takes focus when files are opened.
- Every function is on the keyboard; all feedback is spoken through NVDA.
- Plays any audio format, plus the audio track of video files.

## Decisions

- Name: "Snappy Play". Window title: "filename - Snappy Play".
- Audio engine: mpv (libmpv, about 100 MB, one-time download) through the python-mpv package.
- Window: a bare native Windows window made with ctypes. No GUI toolkit.
- Speech: NVDA controller client DLL from NV Access. If NVDA is not running, speech is silently skipped.
- Single instance: later launches hand their file to the running copy and exit.
- Global hotkeys use Windows hotkey registration, not a keyboard hook.
- Escape quits.
- Chapters: whatever mpv reports (MP3 ID3 chapters from Reaper, M4B, M4A, MKV, MP4). WAV cue points are out of scope.
- Settings and saved data live in %APPDATA%\Snappy Play.

## Keys

Playback:
- Space: play or pause.
- Page Up, Page Down: previous, next file.
- Escape: quit.
- Up, Down: volume.
- Alt+Up, Alt+Down: speed faster, slower (pitch is preserved).
- Backspace: reset speed to normal.

Jumping:
- Left, Right: 5 seconds.
- Shift+Left, Shift+Right: 1 second.
- Ctrl+Left, Ctrl+Right: 30 seconds.
- Alt+Left, Alt+Right: 5 minutes.
- Ctrl+Shift+Left, Ctrl+Shift+Right: the adjustable jump.
- Ctrl+Shift+Up, Ctrl+Shift+Down: step the adjustable jump length through 1, 2, 5, 10, 15, 30 seconds, then 1, 2, 5, 10, 30 minutes. The new length is spoken.
- Home: start of file.
- 1 to 9: jump to 10 to 90 percent.

Chapters:
- Ctrl+Page Up, Ctrl+Page Down: previous, next chapter; the chapter name is spoken.
- Previous chapter goes to the start of the current chapter first, and to the one before if pressed again within 2 seconds.
- C: speak current chapter name and number.
- Shift+C: speak the chapter count, or "no chapters".

Speaking information:
- T: elapsed time.
- R: time remaining.
- D: total duration.
- F: file name and place in the list, for example "3 of 12".

Files:
- Ctrl+V: replace the list with the files copied in Explorer and play. A pasted folder plays every media file in it.
- Ctrl+Shift+V: add the copied files to the end of the list.

Loop and bookmarks:
- Left bracket, right bracket: set loop start, loop end.
- Backslash: clear the loop.
- K: add a bookmark at the current position.
- Comma, period: previous, next bookmark.
- Shift+K: delete the nearest bookmark.

Global hotkeys (work from any application):
- Media keys: play/pause, next, previous.
- Ctrl+Alt+Shift+P: play or pause. (Ctrl+Alt+Shift+Space never arrives on this machine; something else swallows it.)
- Ctrl+Alt+Shift+Left, Ctrl+Alt+Shift+Right: jump 5 seconds.

## Other behaviour

- Resume: files longer than 10 minutes reopen where you left off. Shorter files always start at the beginning.
- End of file: moves to the next file and speaks its name. At the end of the list it stops and stays open.
- Several files opened together are sorted by name, using natural number order (track 2 before track 10).
- Bookmarks are saved per file and survive restarts. Loops are not saved.
- Jump lengths and hotkeys can be changed in a config file.
- Announce jumps (setting, on by default): each jump speaks its length. Under a minute it is just the number ("5", "15"); a minute or more adds the word ("1 minute", "5 minutes").

## File layout

- snappy_play.pyw: the launcher. Does the hand-off to a running copy before loading anything heavy.
- snappy/window.py: the window, message loop, key handling, hotkeys, clipboard.
- snappy/player.py: the wrapper around mpv (play, seek, speed, chapters, loop).
- snappy/speech.py: NVDA speech.
- snappy/playlist.py: the file list, sorting, folder expansion.
- snappy/store.py: resume positions, bookmarks, config.
- snappy/register.py: Explorer registration and removal.
- bin/: the mpv and NVDA controller client DLLs.
- tests/: automated tests for the parts that need no audio or window.

## Build phases

Each phase ends with something you can try with NVDA.

### Phase 1: Setup and proof of sound
- Install python-mpv; download the mpv library and NVDA controller client into bin/.
- A tiny script that plays one file and speaks one phrase through NVDA.
- Check: you hear the file and hear NVDA speak.

### Phase 2: Window and basic playback
- The native window with the correct title, taking key presses.
- Open a file from the command line; Space, Escape, Left and Right.
- Check: NVDA reads the title; the keys respond with no perceptible lag.

### Phase 3: All jumps, readouts, volume and speed
- Every jump key, the adjustable jump, Home, the percent keys.
- T, R, D and F readouts; volume; speed with reset.
- Automated tests for time wording and jump-length stepping.

### Phase 4: Multiple files
- File list, Page Up and Page Down, auto-advance, natural sorting.
- Single-instance hand-off and reliable focus grab.
- Ctrl+V and Ctrl+Shift+V paste, including folders.
- Check: paste a batch of files from Explorer and move through them.

### Phase 5: Chapters, loop, bookmarks, resume
- Chapter keys, tested against one of your Reaper MP3 exports.
- A-B loop, bookmarks, resume for long files.
- Automated tests for saved data.

### Phase 6: Global hotkeys and config file
- Media keys and the Ctrl+Alt+Shift combinations.
- Config file for jump lengths and hotkeys.
- Check: control playback while another application has focus, with NVDA running.

### Phase 7: Explorer integration
- Register Snappy Play in Open With for audio and video file types, running without a console window.
- Register as a player so Enter works on more than 15 selected files.
- An unregister command that removes all of it.
- You choose Snappy Play as the default app yourself in Windows; a program is not allowed to set that.
- Check: select several files in Explorer, press Enter, and they play in order with focus on Snappy Play.

### Phase 8: Speed check and polish
- Measure time from Enter to first sound and trim anything slow in startup.
- Fix whatever you found awkward in daily use.
- A short README listing the keys.

### Phase 9: Visual display, mouse and menus (agreed 2026-12-26)

For sighted and low-vision users. Speech and every existing key stay exactly as they are; nothing drawn is a keyboard focus stop.

- Step 1, display (done 2026-12-26): file name, place in list, chapter, progress bar with chapter, bookmark and loop marks, times, three buttons, status line. Themes: Dark, Light, High contrast, Follow Windows (Ctrl+T cycles). Text sizes: Normal, Large, Extra large (Ctrl+Plus, Ctrl+Minus). Both are saved in state.json. Windows' own high-contrast mode always wins.
- Step 2, mouse (done 2026-12-26; dropping files not machine-tested): click or drag the bar to seek, click the buttons, wheel for volume, drag files onto the window.
- Step 3, menus and help (done 2026-12-26; adds Ctrl+O, Ctrl+Shift+O and a sixth menu, Speak): a standard menu bar (File, Playback, Go to, View, Help) showing each shortcut, and F1 for the key list in a read-only text window.

Also on 2026-12-26: the launcher gained publisher and copyright details and an icon (launcher/SnappyPlay.ico, drawn with tools/make_icon.py), after Windows security blocked it on another computer. Cause not yet confirmed.

## Later ideas

Considered and declined on 2026-11-06: Delete to recycle the current file, Ctrl+C to copy its path, a key to open its folder, WAV cue points as chapters, and a different phrase for backward jumps.
