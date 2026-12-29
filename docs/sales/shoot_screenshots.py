"""Capture the QuickResize screenshots for the sales sheet from the real app.

Usage (from the repo, with the app's venv):
    .venv\\Scripts\\python docs\\sales\\shoot_screenshots.py <photos folder> <pdf file> <output folder>

The sample photos and PDF were made from the promo's own renders (see build_sales_sheet.py).
Settings are written to a throwaway APPDATA, so your own QuickResize settings are never touched.
"""
import os
import sys
import tempfile
from pathlib import Path

import hidden_desktop

hidden_desktop.rerun()  # the windows open on a desktop nobody sees

os.environ["APPDATA"] = tempfile.mkdtemp(prefix="qr-shots-")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
PHOTOS, PDF, RESULTS, SHOTS = (Path(a) for a in sys.argv[1:5])
SHOTS.mkdir(parents=True, exist_ok=True)
RESULTS.mkdir(parents=True, exist_ok=True)

from PIL import Image, ImageDraw, ImageFilter  # noqa: E402
from PySide6.QtCore import QBuffer, QIODevice, QPoint, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from quickresize import create_application  # noqa: E402
from qr.pdf_picker import PdfPagePicker  # noqa: E402
from qr.preferences import PreferencesDialog  # noqa: E402
from qr.settings import Settings  # noqa: E402
from qr.size_presets import PresetPopup  # noqa: E402
from qr.window import MainWindow  # noqa: E402

app = create_application(sys.argv[:1])
win = MainWindow(Settings(width="1920", height="1920", destination=str(RESULTS), replace=False))
win.resize(1280, 800)
win.move(60, 60)
win.show()


def pil(widget) -> Image.Image:
    buf = QBuffer(); buf.open(QIODevice.OpenModeFlag.WriteOnly)
    widget.grab().save(buf, "PNG")
    from io import BytesIO
    return Image.open(BytesIO(bytes(buf.data()))).convert("RGBA")


def save_window(name: str) -> None:
    pil(win).convert("RGB").save(SHOTS / f"{name}.png")
    print("shot", name)


def save_composite(name: str, popup, dim: bool = True) -> None:
    """The window with a popup where it really sits, or a dialog (dim=True) centered over it, with a soft shadow."""
    base = pil(win)
    over = pil(popup)
    scale = base.width / win.width()
    offset = popup.mapToGlobal(QPoint(0, 0)) - win.mapToGlobal(QPoint(0, 0))
    x, y = round(offset.x() * scale), round(offset.y() * scale)
    if dim:
        x, y = (base.width - over.width) // 2, (base.height - over.height) // 2
        base = Image.alpha_composite(base, Image.new("RGBA", base.size, (0, 0, 0, 70)))
    shadow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    pad = round(6 * scale)
    shadow.paste((0, 0, 0, 150), (x - pad // 2, y + pad, x + over.width + pad // 2, y + over.height + pad * 2))
    base = Image.alpha_composite(base, shadow.filter(ImageFilter.GaussianBlur(14 * scale)))
    base.alpha_composite(over, (x, y))
    if dim:  # A hairline edge, as Windows draws around a dialog.
        ImageDraw.Draw(base).rectangle((x - 1, y - 1, x + over.width, y + over.height), outline=(110, 116, 128, 255))
    base.convert("RGB").save(SHOTS / f"{name}.png")
    print("shot", name)


def find(kind):
    return next((w for w in QApplication.topLevelWidgets() if isinstance(w, kind) and w.isVisible()), None)


def center(dialog: QDialog) -> None:
    """Center the dialog's client area on the window's client area."""
    target = win.mapToGlobal(win.rect().center()) - QPoint(dialog.width() // 2, dialog.height() // 2)
    dialog.move(dialog.pos() + target - dialog.mapToGlobal(QPoint(0, 0)))


def dialog_over(opener, kind, name):
    """Open a modal dialog, center it on the window and capture both."""
    QTimer.singleShot(0, opener)
    yield 700
    dlg = find(kind)
    center(dlg)
    yield 300
    save_composite(name, dlg)
    dlg.reject()
    yield 400


def wait_for_picker():
    for _ in range(50):
        yield 100
        if find(PdfPagePicker):
            return


def script():
    yield 600
    win.add_paths([PHOTOS])
    yield 6000  # scan, sizes and thumbnails
    win.file_list.setCurrentIndex(win.file_list.model().index(1, 0))
    yield 300
    save_window("queue")

    # Saved sizes popup.
    win.size_picker.toggle_popup()
    yield 500
    popup = find(PresetPopup)
    save_composite("presets", popup, dim=False)
    popup.close()
    yield 400
    win.file_list.clearSelection()
    yield 200

    yield from dialog_over(win.menu.show_shortcuts, QDialog, "shortcuts")

    # Light theme with Sky, and the Settings dialog over it, then back to Dark with Butter.
    win.settings.theme_mode, win.settings.accent = "Light", "Sky"
    win._set_color_scheme()
    yield 800
    save_window("light")
    yield from dialog_over(win.show_preferences, PreferencesDialog, "settings-light")
    win.settings.theme_mode, win.settings.accent = "Dark", "Butter"
    win._set_color_scheme()
    yield 500
    yield from dialog_over(win.show_preferences, PreferencesDialog, "settings-dark")

    # The batch, grabbed as it runs.
    frames = []
    win.start_or_cancel()
    while win.is_running:
        frames.append((win._finished_jobs, pil(win)))
        yield 15
    yield 800
    save_window("done")
    half = min(frames, key=lambda f: abs(f[0] - 5))[1]
    half.convert("RGB").save(SHOTS / "running.png")
    print("shot running", len(frames), "frames")

    # A PDF: the page picker opens as soon as it is added. First over the finished batch.
    win.add_paths([PDF])
    yield from wait_for_picker()
    picker = find(PdfPagePicker)
    yield 400
    center(picker)
    picker.grid.set_selected_pages([0, 1, 2, 4, 6, 7])
    yield 3000  # page thumbnails
    save_composite("pdf-picker", picker)
    picker.reject()
    yield 600

    # Then on its own, to show one row per page.
    win.clear_all()
    yield 300
    win.add_paths([PDF])
    yield from wait_for_picker()
    picker = find(PdfPagePicker)
    picker.grid.set_selected_pages([0, 1, 2, 4, 6, 7])
    yield 300
    picker.accept()
    yield 4000
    save_window("pdf-rows")
    win.clear_all()
    app.quit()


steps = script()


def advance():
    try:
        QTimer.singleShot(next(steps), advance)
    except StopIteration:
        pass


QTimer.singleShot(0, advance)
app.exec()
