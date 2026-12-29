# Changes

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
