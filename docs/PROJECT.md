# QuickResize Project Notes

## Purpose

QuickResize provides a focused Windows workflow for reducing or converting many visual files at once. The central rule is that an image is resized to fit within the requested maximum width and height; it is never stretched or cropped.

## Architecture

- `quickresize.py` is the entry point. It creates the application and shows the window.
- `qr/handoff.py` handles files dropped on the EXE or a shortcut, which Windows passes as arguments. It sends them with `WM_COPYDATA` to a window already open from the same EXE; otherwise the new process opens them itself. Starting the app without files still opens another window.
- `qr/core.py` is the image pipeline: finding inputs, naming outputs, decoding, resizing, and saving. It has no UI dependency.
- `qr/settings.py` reads and writes the settings: `settings.json` beside a portable EXE, or `%APPDATA%\QuickResize\settings.json` for an installed copy or from source. A copy counts as installed when Inno Setup's `unins000.exe` sits beside the EXE.
- `qr/held.py` moves finished files into place and waits out another program's short hold on them. Everything that replaces a file goes through it. It blocks, so windows save settings with `settings.save_later`, on a background thread.
- `qr/updates.py` asks GitHub for the latest release, downloads and verifies its `-Setup.exe`, and starts a hidden PowerShell helper that waits for the app to exit, runs setup through UAC, and reopens the app. `qr/update_ui.py` drives Check for Updates in the Help menu, and `qr/update_window.py` is the window all its results show in, the same as in WBTunes and the other Warm Butter apps. Only an automatic check stays quiet. They use Python's `ssl` and `urllib`, so `ssl` must stay in the build.
- `packaging/QuickResize.iss` is the Inno Setup script. It installs the portable folder build into Program Files. Never change its `AppId`.
- `qr/window.py` is the main window, and owns the queue and batch state.
- `qr/widgets.py` holds the reusable controls and the virtualized file list. `qr/pdf_picker.py` is the page picker.
- `qr/size_presets.py` is the Fit inside dropdown. Saved sizes are picked, added, edited, and removed inline in its popup, and stored as `presets` in the settings. A missing list means the four defaults; an empty list stays empty.
- Settings export writes a `QuickResize settings` JSON file without the window size. Import applies its values over the current ones and adds only saved sizes whose width and height are not already saved. The save folder is exported too, but an imported folder is used only if it exists on this PC; otherwise the current one stays. A plain `settings.json` imports too.
- `qr/thumbnails.py` loads previews on background threads, newest request first, with a bounded cache.
- `qr/topbar.py` is the two-row top bar shared with Spreadshot, WBTunes, and VideoStacker. `qr/frame.py` removes Windows' title bar from the main window while keeping Windows' own resizing, snapping, and system menu. Only the first row drags the window. Both files should stay close to VideoStacker's copies. The other windows keep Windows' title bar.
- `qr/app_menu.py` owns the File, Edit, and Help menus. `qr/preferences.py` is the Preferences window. It edits a copy of the settings and emits previews; `qr/window.py` applies the copy on OK and puts the saved look back on Cancel. If the app is about to close, such as for an update, it asks about unsaved changes first.
- `docs/HELP.md` is the user guide, built into the app and read by `qr/help_content.py`: `#` starts a group and `##` a topic. It uses only the Markdown that file draws. Keep it true when a feature, menu name, or shortcut changes. `qr/help_window.py` is the Help window, and `qr/help_links.py` holds the web pages the Help menu opens. The Help menu has the same items in the same order in every Warm Butter app.
- `qr/glass.py` holds the parts of the shared WBTunes look that a stylesheet cannot draw: the keyboard focus ring, dialogs, toasts, and side tabs. With the tokens and `_CONTROLS` block in `qr/theme.py`, it can be copied to the other PySide6 apps. Use `glass.ask` rather than `QMessageBox`. News about the queue goes in the line under it (`_say`), and other news is a toast (`notify`).
- `qr/placement.py` remembers the place, size, monitor, and maximized state of the main window, Preferences, Help, and the PDF page picker, under `windows` in `settings.json`. Create a `WindowPlacement` after setting a window's default size and flags, and before showing it. A main window place without `own_title_bar` comes from a version that had Windows' title bar, and grows upward by its height once. The older `geometry` value is still read when `windows` has no main window.
- `qr/theme.py` holds the shared Warm Butter accent colors, the live Qt palette and stylesheet, and the icons.
- PySide6 (Qt) provides the interface. Only `PySide6-Essentials` is needed.
- Pillow handles standard raster images and Photoshop composites.
- `pillow-heif`, `rawpy`/LibRaw, and PyMuPDF are imported on first use, because they cost more startup time than everything else combined.

## Processing flow

1. Files or folders enter the queue by dropping them anywhere on the window, on the EXE or a shortcut to it, or with Add files or Add folder. A background thread scans folders recursively.
2. PDFs open the page picker immediately. Pages start unselected, and thumbnails load as they scroll into view. Each chosen page becomes its own queue row. Choosing pages again, or adding the same PDF again, keeps the rows still chosen, drops the rest, and places new pages beside their neighbors.
3. Queue order is controlled by dragging rows, or with the move buttons or Alt+Up and Alt+Down.
4. All output names are assigned in queue order before any decoding starts, so results are deterministic while files finish out of order. An output never takes the name of another output or any source in the batch, even when replacing existing files is allowed.
5. Worker threads process the batch in parallel. Pillow releases the GIL while decoding, resizing, and encoding. All PyMuPDF calls share a lock because it is not thread-safe.
6. Each input is decoded and shrunk in one step. JPEGs decode at reduced scale, and RAW files use half-size demosaicing when that still reaches the target. PDF pages render directly at the target size.
7. Palette and 1-bit images are converted first, because Pillow can only resize those modes with nearest-neighbor sampling. EXIF orientation is applied. Images already small enough stay at their original size.
8. The image is converted for the output format: 16-bit grayscale is scaled to 8 bits where needed, CMYK is converted to RGB, and transparency is composited onto white for JPG and BMP. The ICC profile is kept when it still describes the output.
9. The result is written to a temporary file and moved into place, so a failed write cannot damage an existing file. PDF pages receive a `_page_###` suffix. JPG and WEBP use the selected quality.

## Version policy

QuickResize uses `YYYY.MM.DD.counter` versioning. For example, `2026.11.03.2` means the second release published on November 3, 2026. The final component resets to `1` at the start of each day and increments for each release that day. Keep the exact version in `VERSION`, `APP_VERSION` in `qr/__init__.py`, the changelog, release tag, and executable documentation synchronized.

## Build and verify

```powershell
py -m pip install -r requirements-dev.txt
py -m pytest tests
./packaging/build.ps1
```

The build creates `dist\QuickResize.exe`, the `dist\QuickResize` folder, and `dist\QuickResize-<version>-portable.zip`. `./packaging/build-installer.ps1` also creates `dist\QuickResize-<version>-Setup.exe`. The portable forms must keep running with nothing installed, and write only `settings.json` beside the EXE and the chosen output folder. The single file also uses a temporary folder that it removes on exit. The tests run without showing a window. They do not cover a real RAW file or a native drag from File Explorer, so a practical smoke test should also cover a RAW file when a sample is available, a drag from Explorer, a window on a scaled display, and dragging and snapping the window between monitors.

## Release checklist

- Update `VERSION`, `APP_VERSION` in `qr/__init__.py`, `CHANGELOG.md`, and this documentation.
- Run the tests and the smoke test above.
- Run `./packaging/build-installer.ps1 -Install` to build all three downloads and install the Setup.exe, then confirm the installed copy opens.
- Inspect `git status` and stage only intended project files.
- Commit with the release version in the message.
- Push `main` to GitHub, then run `./packaging/build-installer.ps1 -Release`. It creates release `v<version>` at the built commit with the Setup.exe, `QuickResize.exe`, the portable zip, and `THIRD-PARTY-NOTICES.txt`. Installed copies only see releases that include the Setup.exe.
