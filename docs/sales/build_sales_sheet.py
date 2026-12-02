"""Build the six-page QuickResize sales sheet, in the style of the VideoTrimmer, WBTunes and WBDAW sales sheets.

The screenshots in docs/sales/shots are captures of the real app from shoot_screenshots.py. The sample
photos and the lookbook PDF in them are stills from the QuickResize promo's own renders and the
FrameGrabber promo stills. Rebuild with: python docs/sales/build_sales_sheet.py
"""
from pathlib import Path
import io
import math
from PIL import Image, ImageOps
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
import pymupdf

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
QA = OUT / 'preview'
QA.mkdir(exist_ok=True)
for name, file in [('Regular', 'segoeui.ttf'), ('Bold', 'segoeuib.ttf'), ('Light', 'segoeuil.ttf')]:
    pdfmetrics.registerFont(TTFont(name, str(Path('C:/Windows/Fonts') / file)))
W, H = 1000, 700
# Warm Butter suite palette.
DARK = '#0D0F13'; WHITE = '#F2F4F8'; INK = '#14161A'; MUTED = '#A6AEBD'
BUTTER = '#F5C451'; PANEL = '#1A1C21'; GROUP = '#15171C'; RULE = '#2A2E36'; FRAME = '#4C525D'
ICON = ROOT / 'assets/quickresize-icon.png'
SHOTS = {k: OUT / 'shots' / f'{k}.png'
         for k in ['queue', 'presets', 'running', 'done', 'pdf-picker', 'pdf-rows',
                   'light', 'settings-light', 'settings-dark', 'shortcuts']}
NAMES = ['Fit', 'Batch', 'Convert', 'Look']
REPO_URL = 'https://github.com/dgoldwas/QuickResize'
DOWNLOAD_URL = REPO_URL + '/releases/latest'
PAGE_COUNT = 6
PDF_PATH = OUT / 'QuickResize-Sales-Sheet.pdf'
pdf = canvas.Canvas(str(PDF_PATH), pagesize=(W, H), pageCompression=1)
pdf.setTitle('QuickResize | Every photo, the right size')
pdf.setAuthor('Warm Butter Design')
pdf.setSubject('Six-page product sales sheet: overview, four features and feature summary')


def rect(x, y, w, h, color, r=0):
    pdf.setFillColor(HexColor(color))
    if r: pdf.roundRect(x, H - y - h, w, h, r, fill=1, stroke=0)
    else: pdf.rect(x, H - y - h, w, h, fill=1, stroke=0)


def line(x, y, x2, y2, color, width=.7):
    pdf.setStrokeColor(HexColor(color)); pdf.setLineWidth(width)
    pdf.line(x, H - y, x2, H - y2)


def text(s, x, y, size=12, color=WHITE, font='Regular'):
    pdf.setFont(font, size); pdf.setFillColor(HexColor(color)); pdf.drawString(x, H - y - size, s)


def badge(label, x, y, diameter, accent):
    rect(x, y, diameter, diameter, accent, diameter / 2)
    pdf.setFont('Bold', 9); pdf.setFillColor(HexColor(INK))
    # Digits sit on the baseline with a cap height of about 0.7 em: center that box in the circle.
    pdf.drawCentredString(x + diameter / 2, H - y - diameter / 2 - 9 * .35, label)


def para(s, x, y, w, size=12, color=WHITE, font='Regular', leading=None):
    leading = leading or size * 1.5
    rows = []; row = ''
    for word in s.split():
        test = (row + ' ' + word).strip()
        if pdfmetrics.stringWidth(test, font, size) > w and row: rows.append(row); row = word
        else: row = test
    if row: rows.append(row)
    for i, row in enumerate(rows): text(row, x, y + i * leading, size, color, font)
    return y + len(rows) * leading


def shot(key, x, y, w, shadow=True, maxh=None, crop=None):
    im = Image.open(SHOTS[key]).convert('RGB')
    if crop: im = im.crop(crop)
    h = w * im.height / im.width
    if maxh and h > maxh:
        neww = w * maxh / h
        x += (w - neww) / 2
        w, h = neww, maxh
    if shadow: rect(x + 5, y + 7, w, h, '#050608', 5)
    rect(x - 1, y - 1, w + 2, h + 2, FRAME, 3)
    # JPEG keeps the PDF small; at this size the screenshots stay sharp.
    data = io.BytesIO(); im.save(data, 'JPEG', quality=92, subsampling=0); data.seek(0)
    pdf.drawImage(ImageReader(data), x, H - y - h, width=w, height=h)
    return x, h


def header(label):
    pdf.drawImage(str(ICON), 40, H - 62, width=30, height=30, mask='auto')
    text('QuickResize', 75, 30, 22, WHITE, 'Bold')
    text('THE FAST BATCH IMAGE RESIZER FOR WINDOWS', 75 + pdfmetrics.stringWidth('QuickResize', 'Bold', 22) + 26, 40, 8.6, MUTED, 'Bold')
    tw = pdfmetrics.stringWidth(label, 'Bold', 9)
    text(label, W - 44 - tw, 40, 9, MUTED, 'Bold')
    line(44, 75, 956, 75, RULE)


def footer(page, label):
    line(44, 662, 956, 662, RULE)
    text('QUICKRESIZE  /  PRODUCT OVERVIEW', 44, 676, 8, MUTED, 'Bold')
    text(label, 391, 676, 8, MUTED)
    text(f'{page:02d} / {PAGE_COUNT:02d}', 914, 675, 9, MUTED, 'Bold')


def backdrop():
    rect(0, 0, W, H, DARK)
    pdf.saveState()
    pdf.radialGradient(120, H + 40, 620, [HexColor('#2A2418'), HexColor(DARK)], extend=False)
    pdf.restoreState()
    pdf.saveState()
    pdf.radialGradient(W - 60, -60, 560, [HexColor('#171B24'), HexColor(DARK)], extend=False)
    pdf.restoreState()


def fit_boxes(x, y, w, h):
    """Faint nested frames that shrink to fit, corner-anchored: the resizer's counterpart of VideoTrimmer's film."""
    rect(x, y, w, h, GROUP)
    pdf.saveState()
    p = pdf.beginPath(); p.rect(x, H - y - h, w, h); pdf.clipPath(p, stroke=0, fill=0)
    pdf.setLineWidth(3)
    bw, bh = 300, 200
    for i in range(7):
        pdf.setStrokeColor(HexColor('#2A2620' if i == 3 else '#20232A'))
        pdf.rect(x + 22, H - y - 30 - bh, bw, bh, stroke=1, fill=0)
        bw, bh = bw * .78, bh * .78
    pdf.restoreState()


# ---- 1. Cover --------------------------------------------------------------------------------------------------
backdrop()
fit_boxes(810, 76, 190, 474)
header('DROP IT. SIZE IT. DONE.')
text('FIT  /  BATCH  /  CONVERT  /  LOOK', 44, 104, 9, BUTTER, 'Bold')
for words, y, font, color in [('Thousands of photos.', 140, 'Light', WHITE), ('All the wrong size.', 186, 'Bold', WHITE),
                              ('Fixed in', 250, 'Light', WHITE)]:
    text(words, 44, y, 40, color, font)
    assert 44 + pdfmetrics.stringWidth(words, font, 40) < 420, words
text('seconds.', 44 + pdfmetrics.stringWidth('Fixed in ', 'Light', 40), 250, 40, BUTTER, 'Bold')
para('A fast batch resizer and converter for Windows. Drop in photos, RAW files, PDFs and Photoshop documents; get every one the right size.',
     44, 330, 360, 16, WHITE, leading=24)
para('For sharing, posting, emailing and uploading. In the batch shown here, twelve full-size photos came out 91% smaller in under three seconds.',
     44, 470, 350, 11.5, MUTED)
shot('queue', 431, 130, 520, maxh=325)
shot('light', 606, 344, 330, maxh=206)
text('THE REAL APP, DARK OR LIGHT, WITH TWELVE PHOTOS QUEUED.', 435, 555, 8.5, MUTED, 'Bold')
for i, name in enumerate(NAMES):
    x = 44 + i * 231
    rect(x, 585, 219, 59, PANEL, 4)
    text(f'0{i + 1}', x + 12, 592, 9, BUTTER, 'Bold')
    text(name, x + 12, 611, 12, WHITE, 'Bold')
    line(x + 12, 639, x + 205, 639, BUTTER if i == 0 else FRAME, 1.5)
footer(1, 'Free download. Windows 10 and 11. Installer, single EXE or portable.')
pdf.showPage()


def section(page, key, index, title, headline, sub, features, caption, ribbon, verb, inset=None):
    backdrop()
    header(f'0{index + 1}  /  {title.upper()}')
    text(f'0{index + 1}', 874, 92, 71, '#24272E', 'Light')
    text(title.upper(), 44, 99, 10, BUTTER, 'Bold')
    text(headline, 44, 122, 39, WHITE, 'Bold')
    para(sub, 44, 179, 802, 13, MUTED, leading=19)
    sx, sh = shot(key, 44, 234, 666, maxh=366)
    if inset:
        ikey, iw, crop = inset
        im = Image.open(SHOTS[ikey])
        cw, ch = (crop[2] - crop[0], crop[3] - crop[1]) if crop else im.size
        ih = iw * ch / cw
        shot(ikey, sx + 585 - iw + 18, 234 + sh - ih + 14, iw, crop=crop)
    text(caption, 44, 613, 9, MUTED)
    x = 744; y = 234
    for n, (heading, body) in enumerate(features):
        badge(str(n + 1), x, y + 3, 21, BUTTER)
        text(heading, x + 32, y, 14.1, WHITE, 'Bold')
        end = para(body, x, y + 34, 210, 11.5, MUTED, leading=17)
        assert end <= 610, heading
        y = max(y + 117, end + 21)
    rect(44, 627, 912, 23, PANEL, 3)
    rect(44, 627, 3, 23, BUTTER)
    text(ribbon, 57, 631, 10.1, WHITE, 'Bold')
    footer(page, title + '  /  ' + verb)
    pdf.showPage()


# The shots are 1920 x 1200; the crops pull out the result card and the shortcuts dialog.
section(2, 'presets', 0, 'Fit', 'Fits the box. Every time.',
        'Pick the largest width and height you want. Every image shrinks to fit inside, keeping its shape.',
        [('Never crops or stretches', 'Proportions are always kept, and images already small enough stay their original size.'),
         ('See it before you start', 'Every row shows the change, like 6000 \u00d7 4000 \u2192 1920 \u00d7 1280, with a thumbnail.'),
         ('Saved sizes', 'Keep the sizes you use in the Fit inside list. Add, rename, change and remove them right there.')],
        'Fit / the saved sizes list open over twelve queued photos.',
        'PROBLEMS UP FRONT  /  An invalid size shows next to the control before you start, never in a pop-up.', 'Size')

section(3, 'running', 1, 'Batch', 'Every core, all at once.',
        'Batches run in parallel across your CPU cores, and the window stays responsive the whole time.',
        [('Progress you can follow', 'Each row says Working, then Done. Cancel at any time with Esc.'),
         ('The space you saved', 'A summary shows the total before and after, and how long the batch took.'),
         ('Failures explained', 'Each problem is explained on its own row, and Retry failed reruns only those files.')],
        'Batch / halfway through twelve photos, with the finished batch\u2019s summary in the corner.',
        'ORIGINALS ARE SAFE  /  Originals are never overwritten, and an interrupted save never damages a file.', 'Run',
        inset=('done', 220, (1436, 910, 1920, 1200)))

section(4, 'pdf-picker', 2, 'Convert', 'Any image in. The format you need out.',
        'JPG, PNG, WEBP, TIFF, BMP, GIF, iPhone HEIC, Canon RAW, PDF pages and Photoshop PSD in; JPG, PNG, WEBP, TIFF or BMP out.',
        [('PDF pages as images', 'Pick pages from thumbnails, by Shift+click or by range. Each page becomes its own row.'),
         ('RAW and Photoshop', 'Canon CRW and CR3 through LibRaw; PSD and PSB as their flattened composite.'),
         ('Color kept right', 'Color profiles are kept, so wide-gamut photos like iPhone HEIC keep their color.')],
        'Convert / choosing six pages of a twelve-page PDF lookbook.',
        'SENSIBLE DEFAULTS  /  EXIF rotation is applied, and other metadata is left out of the new files.', 'Change')

section(5, 'settings-light', 3, 'Look', 'At home on your desktop.',
        'Dark, light or follow Windows, with seven accent colors. Sharp at any display scale.',
        [('Theme and accent', 'Pick both in Settings (Ctrl+,). Changes show instantly and are remembered.'),
         ('Keyboard first', 'Add files, reorder, choose PDF pages and start the batch without the mouse. F1 lists them all.'),
         ('Take it with you', 'Export your preferences and saved sizes to a file, and import them on another PC.')],
        'Look / the light theme with Sky, and the shortcuts sheet in dark with Butter.',
        'ALWAYS CURRENT  /  The installed copy updates itself from GitHub releases, with a checksum check.', 'Style',
        inset=('shortcuts', 200, (666, 317, 1253, 882)))

# ---- 6. Features and download ---------------------------------------------------------------------------------
backdrop()
header('AT A GLANCE  /  FEATURES & DOWNLOAD')
text('THE FAST BATCH IMAGE RESIZER', 44, 99, 10, BUTTER, 'Bold')
text('Every photo the right size.', 44, 122, 39, WHITE, 'Bold')
para('Drop files or whole folders anywhere on the window, including subfolders, choose a size, press Resize.',
     44, 179, 880, 13, MUTED, leading=19)
summary = [
    ('Fit inside a box', 'Resizes to a maximum width and height, keeping proportions. Never crops, stretches or enlarges.'),
    ('Fast in parallel', 'Uses every CPU core, decodes JPEGs and RAW files at reduced scale, and shows the space saved.'),
    ('Many formats in', 'JPG, PNG, WEBP, TIFF, BMP, GIF, HEIC and HEIF, Canon CRW and CR3, PDF, PSD and PSB.'),
    ('Five formats out', 'JPG, PNG, WEBP, TIFF or BMP, with a quality slider for JPG and WEBP.'),
    ('PDF page picker', 'Thumbnails of every page; each chosen page is saved as its own image.'),
    ('A queue you control', 'Drag to reorder, remove with undo, and retry only the files that failed.'),
    ('Safe by design', 'Originals are never overwritten, and saving to a temporary file first protects existing files.'),
    ('Your way', 'Dark or light, seven accents, keyboard shortcuts, and settings you can carry to another PC.'),
]
for i, (heading, body) in enumerate(summary):
    x = 44 + (i % 2) * 466; y = 222 + (i // 2) * 89
    rect(x, y, 446, 78, PANEL, 5)
    rect(x, y + 13, 3, 51, BUTTER, 1)
    text(heading, x + 17, y + 10, 14, WHITE, 'Bold')
    bottom = para(body, x + 17, y + 34, 411, 11, MUTED, leading=15)
    assert bottom <= y + 76, heading
rect(44, 591, 912, 59, '#3E3829', 4)
text('DOWNLOAD FOR WINDOWS', 60, 600, 9, BUTTER, 'Bold')
text('github.com/dgoldwas/QuickResize', 60, 617, 16, WHITE, 'Bold')
pdf.linkURL(DOWNLOAD_URL, (60, H - 641, 420, H - 615), relative=0, thickness=0)
para('Free. For 64-bit Windows 10 and 11: an installer that keeps itself up to date, a single EXE, or a portable zip.',
     555, 600, 385, 10, MUTED, leading=14)
footer(6, 'Features & download  /  QuickResize')
pdf.showPage()
pdf.save()

# Render every page for a visual check; the PDF's text stays selectable.
doc = pymupdf.open(PDF_PATH)
assert len(doc) == PAGE_COUNT
thumbs = []
for i, p in enumerate(doc):
    assert len(p.get_text()) > 300
    pix = p.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5), alpha=False)
    pix.save(QA / f'page-{i + 1}.png')
    thumbs.append(ImageOps.contain(Image.open(QA / f'page-{i + 1}.png').convert('RGB'), (700, 490)))
montage = Image.new('RGB', (1420, 10 + math.ceil(len(thumbs) / 2) * 500), '#697274')
for i, im in enumerate(thumbs): montage.paste(im, (10 + (i % 2) * 710, 10 + (i // 2) * 500))
montage.save(QA / 'all-pages.jpg', quality=95)
print(f'Created {len(doc)} pages: {PDF_PATH}')
