# Changelog

## 2026.12.29.2 — 2026-12-29

### Fixed

- QuickResize no longer forgets your settings or window places when another program, such as a virus scanner, briefly holds its settings file while you open the app or one of its windows. It waits and tries again.
- If the file still can't be read when QuickResize opens, a message says so, and the standard settings are used without being saved over yours. Restart QuickResize to get yours back.
- If only a window's place can't be read, that window opens in its standard place. The place it had is kept unless you move or resize the window.

## 2026.12.29.1 — 2026-12-29

### Added

- Help → QuickResize Help opens a searchable guide that works offline: getting started, every part of the app, questions, shortcuts, updates, and troubleshooting. The window remembers its place and size.
- The Help menu has Frequently asked questions, Report a problem, What's new, QuickResize on GitHub, and Warm Butter Design website, the same as in the other Warm Butter apps. Report a problem opens a GitHub issue with the QuickResize version, Windows version, and processor type filled in, and sends nothing itself.
- About shows Warm Butter Design, the copyright, and both web addresses.

### Changed

- Photoshop's PSB files are refused as soon as you add them, with a message that names the file and says when saving it as PSD helps. They never worked: QuickResize added them and then failed. Other files added with them are still added.
- F1 opens Help. Keyboard shortcuts stays in the Help menu, without a key of its own.

## 2026.12.28.4 — 2026-12-28

### Changed

- Check for updates always answers in one window, the same as in WBTunes, instead of a notification: checking, up to date, a new version, or why it failed.
- An update downloads while you keep working, also during a batch, and can be canceled. QuickResize then asks before closing to install it, once no batch is running.

## 2026.12.28.3 — 2026-12-28

### Fixed

- Replacing an existing image no longer fails when a virus scanner or another program holds the file for a moment. If the file stays in use, the old one is kept, the message names it, and the rest of the list continues. Saving preferences and window places waits the same way.
- Settings that another program was reading at that moment are no longer treated as empty.

## 2026.12.28.2 — 2026-12-28

### Changed

- The main window has the same top bar as Spreadshot and WBTunes in place of Windows' title bar: the icon and name, the first queued file and how many more there are, a gear that opens Preferences, and the window buttons, with the menus in a row below. The gear is extra; Preferences is still in the Edit menu.
- A window place saved by an earlier version reopens with the same outline.
- Uninstalling also removes the WarmButter folder in the Start menu when no other Warm Butter app uses it.

## 2026.12.28.1 — 2026-12-28

### Added

- Preferences and the PDF page picker remember their place and size, as the main window does. All three are saved shortly after each move, not only on closing, and reopen on the same monitor. If that monitor is gone, or the place is off screen, the window moves to where it can be reached.

### Changed

- Settings is now Preferences, with tabs down the side and Cancel and OK. The theme and accent still preview at once, but nothing is kept until you choose OK, including an import. Export still writes its file right away.
- If an update is ready to install while Preferences has unsaved changes, QuickResize asks about them first.
- Buttons, fields, sliders, tooltips, and dialogs match WBTunes. Buttons and sliders reached with the keyboard have an accent ring.
- News about updates, and files that could not be opened, appear as notifications at the bottom right of the file list. Warnings stay until dismissed.
- A PDF that cannot be opened now gets a reason in plain words: it needs a password, no longer exists, or may be damaged or not a PDF.

## 2026.12.24.1 — 2026-12-24

### Added

- Drop files or folders onto QuickResize.exe, or a shortcut to it, to add them to the queue. If QuickResize is already open they go to that window. If it is resizing, they are added when the batch finishes.

### Changed

- The installer puts the QuickResize shortcut in a WarmButter folder in the Start menu. Updating removes the shortcut earlier versions placed at the top level.

## 2026.11.25.2 — 2026-11-25

### Added

- Edit → Settings can export your preferences and saved sizes to a file and import them, such as on another PC. Importing adds only saved sizes whose width and height you don't already have, so importing twice adds nothing. The save folder is used only if it exists on this PC; otherwise your current folder stays.

### Changed

- Each chosen PDF page is its own row in the queue, so one page can be removed, with Undo, without choosing the pages again. Choosing pages again keeps the rows still chosen and places new pages beside their neighbors.
- The queue header counts files and PDF pages separately, and counts each PDF's size once.

## 2026.11.25.1 — 2026-11-25

### Changed

- Fit inside presets are now a dropdown of saved sizes in place of four fixed buttons. It shows which saved size matches the width and height, or Custom size.
- Save the current size, add new sizes, rename or change them, and remove them right in the dropdown. Sizes can have any width and height and an optional name, and are remembered in the settings.
- The defaults are Large 3000, Screen 1920, Medium 1080, and Small 900. Removed defaults stay removed.

## 2026.11.17.3 — 2026-11-17

### Appearance

- New app icon in the style of FrameGrabber and VideoTrimmer: a butter photo card on a dark tile, with an arrow shrinking a larger frame down to it.

## 2026.11.17.2 — 2026-11-17

### Appearance

- File, Edit, and Help menus group queue commands, settings, keyboard shortcuts, updates, and version information.
- Edit → Settings switches between System, Light, and Dark and offers the seven accents shared by FrameGrabber and VideoTrimmer. Changes apply and save immediately.
- Fit inside presets are now 3000, 1920, 1080, and 900 pixels.

## 2026.11.17.1 — 2026-11-17

### Fixed

- Retry failed protects all queued originals when Replace is enabled.
- Closed PDF page pickers release their memory.

### Performance

- Batches with repeated filenames prepare faster. Cancel stops preparing new jobs and lets work in progress finish.
- Large PDF selections update in one operation, and importing large folders yields to the window between groups of files.

## 2026.11.09.3 — 2026-11-09

### Fixed

- Check for updates now installs the update. The app quit after downloading, but the helper that runs Setup exited immediately and nothing was installed. Anyone on an earlier release needs to run this release's Setup.exe once by hand; updates work from then on.

## 2026.11.09.2 — 2026-11-09

### Installer

- Setup now installs into `C:\Program Files\WarmButter\QuickResize`, like the other WarmButter apps. Updating from an earlier release moves the install and removes the old `Program Files\QuickResize` folder. Settings in `%APPDATA%\QuickResize` are kept.

## 2026.11.09.1 — 2026-11-09

### Installer

- New `QuickResize-<version>-Setup.exe` installs QuickResize into `C:\Program Files\QuickResize`, with a Start menu entry, an optional desktop shortcut, and an uninstaller. It asks for administrator permission.
- An installed copy keeps its settings in `%APPDATA%\QuickResize`, because Program Files is not writable. Uninstalling keeps them.
- The single EXE and the portable zip are unchanged, and still keep settings beside the EXE.

### Check for updates

- A **Check for updates** button sits beside the version number. Packaged copies also check GitHub quietly at startup and every six hours, and the button changes to **Update to …** when a newer release is out.
- An installed copy downloads the new Setup.exe, verifies it against GitHub's SHA-256, closes, installs through a Windows permission prompt, and opens again. The next launch says whether the update installed.
- A portable copy opens the release page instead, since it cannot replace itself.
- Updating waits for a running batch to finish or be canceled.
- `build-installer.ps1` builds the Setup.exe along with the other two downloads. `-Install` installs it on this PC, and `-Release` publishes all three to GitHub.

## 2026.11.03.2 — 2026-11-03

- Added a portable folder download alongside the single EXE. It starts faster, and never unpacks to the temporary folder.
- Both downloads run the same app with nothing installed, and keep settings in `settings.json` beside the EXE.
- `build.ps1` now builds both.

## 2026.11.03.1 — 2026-11-03

### Portable

- QuickResize is one portable EXE. Run it from any folder or USB drive with nothing installed, and delete it to remove it.
- Settings live in `settings.json` beside the EXE and travel with it. The packaged app no longer uses `%APPDATA%`, so settings start fresh once.
- A saved folder on the app's own drive survives a change of drive letter, and one that does not exist on the current PC falls back to the default.

### Redesign

- Rebuilt the interface on Qt, with sharp rendering at every display scale and a dark title bar. The minimum window size drops from 960 x 860 to 860 x 600, so it now fits 768p screens.
- New first-run screen, and a full-window overlay confirming that a drop lands anywhere.
- Queue rows show a thumbnail, the size change before you start, and a status. Rows have their own remove and edit-pages buttons on hover.
- Output settings are always visible, with no dropdowns. Where files go and what happens to existing files are now two separate choices.
- Invalid settings are explained next to the controls, in place of error dialogs.
- Results appear in a card with the space saved, Open folder, and Retry failed. Each failure is explained on its row.
- Clearing and removing can be undone, in place of a confirmation dialog.
- Multi-select, dragging several rows at once, keyboard shortcuts, and PDF page editing from the list.
- The PDF picker adds Shift+click runs, and shows its thumbnails only as they scroll into view.

### Faster

- Batches run in parallel: a 32-photo test batch went from 14.1 s to 2.9 s on a 16-thread CPU.
- JPEGs decode at reduced scale, and RAW files use half-size demosaicing when that still reaches the target.
- Scanning and thumbnails no longer run on the UI thread, and the list handles thousands of files.
- HEIC, RAW, and PDF decoders load on first use. JPG output is optimized, about 3% smaller at the same quality. TIFF output is compressed.

### Fixed

- Same-named files from different folders overwrote each other when replacing existing files was on.
- A batch could overwrite one of its own source files, such as `x.png` saved as `x.jpg` over a queued `x.jpg`.
- A failed save could destroy the existing file it was replacing. Saves are now atomic.
- JPG and WEBP output dropped the color profile, so wide-gamut photos looked washed out.
- GIF and palette PNG images were resized with jagged nearest-neighbor sampling.
- CMYK images could not be saved as PNG.
- 16-bit grayscale images came out blank white when converted to JPG.
- Transparent images saved as BMP showed the hidden color under transparent pixels instead of white.
- A short, wide size box rendered PDF pages far larger than needed, which could exhaust memory. PDF renders now have a size limit.
- A drop during the PDF picker could open a second picker.
- Closing the window during a batch could leave a partial file. It now asks, and finishes the files in progress.
- A superscript digit in the settings file crashed the app at launch, and settings are now saved atomically.

## 2026.10.20.1 — 2026-10-20

- Show the current file and a progress bar while a batch runs, and let the user cancel after the current photo finishes.
- Lock the queue during a run, then mark each file pending, working, done, failed, or partial.
- Accept drops anywhere on the window, add an Add folder action, and include subfolders.
- Report added, skipped, and duplicate files, and warn when a HEIC, RAW, or PDF decoder is missing.
- Show each queued file's name, type, folder, and status, with a scrollbar.
- Open the PDF picker immediately, load thumbnails in the background, scroll them with the mouse wheel, highlight selected pages, and accept a page range such as `1-5, 8`.
- Remember width, height, format, JPG/WEBP quality, and the filename rule along with the destination folder.
- Add 1920, 1600, 1080, and 800 size presets, and state that smaller images stay at their original size.
- Let the user keep unique names, overwrite an existing file, or save next to each original.
- Show the finished batch in the window, with Open folder and a scrollable list of every error.
- Ask before clearing a queue of 8 or more files.
- Keep the window sharp on scaled displays.

## 2026.09.23.1 — 2026-09-23

- Made the dark interface permanent and removed the theme switch.
- Reorganized the main window into clear queue, resize settings, and destination sections.
- Remembered the destination folder between launches, including paths typed into the field.
- Added a custom application icon to the Windows build.

## 2026.08.02.7 — 2026-08-02

- Persisted the light/dark theme preference in the user’s Windows AppData settings.

## 2026.08.02.6 — 2026-08-02

- Fixed the queue card so Move up, Move down, Remove, and Clear queue remain visible while the file list expands.

## 2026.08.02.5 — 2026-08-02

- Fixed the main layout so the Resize photos action bar is reserved before the queue expands.

## 2026.08.02.4 — 2026-08-02

- Switched versioning to `YYYY.MM.DD.counter` format.
- The final number is the release counter for that calendar day.

## 0.26.8.5 — 2026-08-02

- Refreshed the UI with flatter modern controls, clearer hierarchy, a version badge, softer spacing, and updated light/dark color systems.

## 0.26.8.4 — 2026-08-02

- Fixed PDF picker layout so all three thumbnail columns remain visible.
- Moved PDF action buttons into a fixed bottom bar.
- Increased the main window default and minimum size so queue controls remain visible.

## 0.26.8.3 — 2026-08-02

- Fixed PDF rendering so selected pages can reach the requested maximum dimensions instead of being limited by a fixed 2x render scale.

## 0.26.8.2 — 2026-08-02

- PDF page selection opens with no pages selected.
- Added Select all and Clear selection controls.
- PDF thumbnails toggle selection when clicked.
- Added queue Clear, Remove, Move up, and Move down controls.
- Added drag-to-reorder support for queued files.
- Added consistent dark-theme styling for fields, dropdowns, and selections.
- Added HEIC, CRW, CR3, PDF, PSD, and PSB input support.

## Versioning

QuickResize uses `YYYY.MM.DD.counter` versioning. The first three components identify the release date and the final component is the daily release counter. `2026.11.03.2` is the second release on November 3, 2026.
