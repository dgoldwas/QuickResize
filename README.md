# QuickResize v2026.12.28.4

QuickResize is a lightweight Windows desktop batch converter for photos, camera RAW files, PDFs, and Photoshop documents. It resizes each input to fit inside a maximum width and height while preserving the original aspect ratio, then saves the result in a chosen output format.

## Download

Get one from [Releases](https://github.com/dgoldwas/QuickResize/releases). All three are the same app, for 64-bit Windows 10 or later.

| | `QuickResize-<version>-Setup.exe` | `QuickResize.exe` | `QuickResize-<version>-portable.zip` |
| --- | --- | --- | --- |
| **Best for** | Everyday use on your own PC | One file that is easy to carry | Faster starts, no install |
| **To run** | Run setup, then open QuickResize from the Start menu | Open it | Unzip it, then open `QuickResize.exe` inside the folder |
| **Installs to** | `C:\Program Files\WarmButter\QuickResize` | Nowhere | Nowhere |
| **Updates** | Installs new versions itself | Download the new version | Download the new version |
| **Settings** | `%APPDATA%\QuickResize\settings.json` | `settings.json` beside the EXE | `settings.json` beside the EXE |
| **Starts in** | About 1.5 seconds | About 2.7 seconds | About 1.5 seconds |

To remove the installed copy, uninstall it from Settings > Apps. To remove a portable copy, delete the EXE and `settings.json`, or the whole folder.

### Updates

**Help → Check for Updates…** asks GitHub for the latest release. Packaged copies also check quietly at startup and every six hours, and the menu item changes to **Update to …** when one is out. Every result shows in the update window. An installed copy downloads the new Setup.exe while you keep working, checks it against GitHub's SHA-256, and asks before it closes. It installs after a Windows permission prompt, and opens again. A portable copy opens the release page.

Because the app is not code-signed, Windows may warn about an unrecognized app the first time. Choose More info, then Run anyway.

## Highlights

- Drop files or folders anywhere on the window, including subfolders. The window stays responsive while large folders are scanned.
- Drop files or folders onto `QuickResize.exe` or its desktop shortcut to add them to the queue. They go to the window already open, if there is one. Windows limits how many files it can pass this way, so for hundreds of files drop their folder instead.
- Every queued file shows a thumbnail and its size change before you start, such as `6000 × 4000 → 1600 × 1067`.
- Batches run in parallel across CPU cores, with progress, cancel, and the total space saved.
- Reorder by dragging, including several selected rows at once. Removing and clearing can be undone.
- Each failure is explained on its own row, and Retry failed reruns only what failed.
- Saved sizes live in the Fit inside dropdown. Save the current size, or add, rename, change, and remove sizes without leaving it.
- Problems such as an invalid size appear next to the control before you start, rather than in a pop-up.
- Choose where files go and what happens to existing files as two separate, always-visible choices.
- Originals are never overwritten, and an interrupted save never damages an existing file.
- Color profiles are kept, so wide-gamut photos such as iPhone HEIC keep their color.
- Size, format, quality, destination, and window size are remembered between sessions.
- **Edit → Preferences**, or the gear at the top right, sets the theme and accent. Choices preview at once; **OK** keeps them and **Cancel** puts everything back. System follows Windows' app mode. The default is Dark with Butter, and the other accents are Graphite, Sky, Mint, Rose, Violet, and Coral.
- **Edit → Preferences → Back up** has **Export**, which saves your preferences and saved sizes to a file right away, and **Import**, which loads them on another PC when you choose OK. Importing adds only the sizes you don't already have, and uses the saved folder only if it exists on that PC.
- PDF page picker with thumbnails. Pages start unselected. Click to toggle, Shift+click for a run, or enter a range. Each chosen page is its own row in the queue, so one page can be removed without redoing the others. Pages can be changed later from the list.
- HEIC/HEIF through `pillow-heif`, Canon CRW/CR3 through `rawpy` and LibRaw, and PSD as a flattened composite.
- PDF pages become separate images, with names like `document_page_001.png`.
- EXIF orientation is corrected. Other metadata is not copied to the output.
- Sharp at any display scale, and usable down to an 860 × 600 window.

## Help

Press F1, or choose **Help → QuickResize Help**, for the full guide with search. It works offline, and is also here as [docs/HELP.md](docs/HELP.md). **Help → Report a problem…** opens a new GitHub issue with your QuickResize version, Windows version, and processor type filled in. Nothing is sent until you submit it.

## Keyboard

**Help → Keyboard shortcuts** lists these in the app.

| Keys | Action |
| --- | --- |
| Ctrl+O / Ctrl+Shift+O | Add files / add folder |
| Delete | Remove selected |
| Ctrl+Z | Undo a removal |
| Alt+Up / Alt+Down | Move selected |
| Enter | Choose pages for the selected PDF |
| Ctrl+Enter | Start, or cancel a running batch |
| Esc | Cancel a running batch |
| Ctrl+, | Preferences |
| Ctrl+A | Select everything in the list |
| F1 | Help |

## Supported inputs

JPG/JPEG, PNG, WEBP, TIFF, BMP, GIF, HEIC/HEIF, CRW, CR3, PDF, and PSD. Only the first picture of an animated GIF or a TIFF with several pages is used. PSD files need 8 bits per channel. Photoshop's PSB files are refused with a message, and the other files are still added; save them as PSD first, unless the picture has more than about 178 million pixels.

## Supported outputs

JPG, PNG, WEBP, TIFF, and BMP.

## Run from source

Install Python 3.10+ and run:

```powershell
py -m pip install -r requirements.txt
py quickresize.py
```

HEIC, RAW, and PDF input require `pillow-heif`, `rawpy`, and `pymupdf` respectively, and the app explains which is missing when one is needed. `requirements.txt` installs everything.

## Run the tests

```powershell
py -m pip install -r requirements-dev.txt
py -m pytest tests
```

## Build

```powershell
./packaging/build.ps1             # dist\QuickResize.exe and the portable folder and zip
./packaging/build-installer.ps1   # all of the above, plus dist\QuickResize-<version>-Setup.exe
```

`packaging\build.ps1` runs the tests in a private `.venv`, then creates `dist\QuickResize.exe`, the `dist\QuickResize` folder, and its archive `dist\QuickResize-<version>-portable.zip`. The build recipe, including what is left out to keep them small, is in `packaging\QuickResize.spec`.

`packaging\build-installer.ps1` also packs the folder into an installer with [Inno Setup 6](https://jrsoftware.org/isinfo.php) (`winget install JRSoftware.InnoSetup --scope user`), from `packaging\QuickResize.iss`. Add `-Install` to install it on this PC, or `-Release` to publish GitHub release `v<version>` with all three downloads. Installed copies only offer releases that include a `-Setup.exe`.

## Release versioning

The project uses `YYYY.MM.DD.counter` versioning. The first three components identify the date and the final component is the daily release counter. The current release, `2026.12.28.4`, is the fourth release on December 28, 2026. See [CHANGELOG.md](CHANGELOG.md) for release history.

## License

Third-party components are listed in [THIRD-PARTY-NOTICES.txt](THIRD-PARTY-NOTICES.txt). No license has been selected for QuickResize itself yet. Add a license before redistributing the project publicly.
