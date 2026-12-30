# Changes

## 1.0.4, 30 December 2026

- Opening a folder again starts at the file you had reached in it, and says so: "Resumed at file 37 of 400". Turn it off with `remember_place_in_folders` in `config.ini`.
- Ctrl+Home and Ctrl+End go to the first and last file in the list.
- Moving to another file speaks its place as well as its name: "Track 12, 37 of 400".
- A file list window, opened with L: every file in the list, by name. Type the start of a name to go to it, Enter or Space to play it, Delete to take it out of the list, Alt+Up and Alt+Down to move it.
- Recent folders: the File menu lists the last ten folders opened, and Ctrl+R reopens the newest.
- Playlists: Ctrl+O opens m3u and m3u8 files and plays them in their own order; Ctrl+S saves the list as one. A playlist's place is remembered like a folder's.
- Started without a file, for example from a shortcut, Snappy Play puts back the list from last time, paused at the file it was on. Opening a single file does not disturb that list. It can be turned off in the Options menu.
- Each menu's name is spoken with its first item when it opens, and Space switches an on/off menu item without closing the menu.
- A new Options menu turns the spoken announcements on and off without editing `config.ini`: jump lengths, file names, the place in the list, and whether anything is spoken when one file ends and the next starts by itself. Turn that last one off to listen to an album or a book without interruptions; Page Up and Page Down still speak.
- Options, Sort folders by file name: puts every file from a folder and its subfolders in one order by name. The default is still one subfolder after another.

## 1.0.3, 29 December 2026

- Shuffle: S, or Playback, Shuffle, plays the list in random order. Press it again for name order.
- Opening a very large folder no longer freezes the window. The search runs in the background, "Searching" is spoken if it takes more than a moment, then the number of files found every 5 seconds, and Escape cancels it.
- A folder search stops at 10,000 files and plays those. The limit is `folder_file_limit` in `config.ini`.
- A folder search skips the Recycle Bin and Windows' System Volume Information folder.

## 1.0.2, 29 December 2026

- Question mark speaks a short reminder of the main keys.
- The Help menu can open the key list on the web.

## 1.0.1, 26 December 2026

- A visual display: file name, current chapter, a progress bar with marks for chapters, bookmarks and the loop, the times, and the playback state.
- Themes for low vision: Dark, Light, High contrast, or Follow Windows (Ctrl+T), and three text sizes (Ctrl+Plus, Ctrl+Minus).
- Mouse support: click or drag on the progress bar, click the buttons, turn the wheel for volume, drop files on the window.
- A menu bar listing every command with its key.
- F1 opens the full key list in a text window.
- Open files (Ctrl+O) and Open folder (Ctrl+Shift+O).
- The program has its own icon and carries publisher details.

## 1.0.0, 26 December 2026

- First public release: keyboard-only playback with speech through NVDA and JAWS, variable jumps, chapters, bookmarks, loop, resume, speed control, paste from Explorer, global hotkeys, and an installer.
