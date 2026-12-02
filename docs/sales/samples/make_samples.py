import sys
from pathlib import Path
from PIL import Image, ImageOps
import pillow_heif
pillow_heif.register_heif_opener()
S = Path(sys.argv[1]); RAW = S / 'raw'; FG = Path(r'P:\Codex\FrameGrabber\artifacts\promo\hype\gen')
OUT = S / 'X' / 'Photos' / 'Summer 2026'; OUT.mkdir(parents=True, exist_ok=True)
def src(name):
    p = RAW / f'{name}.png'
    return Image.open(p if p.exists() else FG / f'{name}.png').convert('RGB')
def fit(im, size):
    return ImageOps.fit(im, size, Image.LANCZOS)
plan = [
    ('hiker', 'DSC_0412.JPG', (6000, 4000)),
    ('tram', 'DSC_0413.JPG', (6000, 4000)),
    ('kyoto', 'DSC_0419.JPG', (6000, 4000)),
    ('portrait', 'IMG_2041.HEIC', (3024, 4032)),
    ('surfer', 'IMG_2058.HEIC', (4032, 3024)),
    ('bird', 'DSC_0447.JPG', (6000, 4000)),
    ('fireworks', 'Fireworks_harbor.png', (5120, 2880)),
    ('moto', 'Moto_sunset.tif', (4500, 3000)),
    ('storm', 'DSC_0451.JPG', (6000, 4000)),
    ('launch', 'Launch_day.webp', (4000, 2667)),
    ('splash', 'IMG_2099.HEIC', (4032, 3024)),
    ('sprint', 'DSC_0460.JPG', (6000, 4000)),
]
for name, fn, size in plan:
    im = fit(src(name), size); p = OUT / fn
    ext = p.suffix.lower()
    if ext == '.jpg': im.save(p, 'JPEG', quality=93)
    elif ext == '.heic': im.save(p, 'HEIF', quality=80)
    elif ext == '.webp': im.save(p, 'WEBP', quality=90)
    elif ext == '.tif': im.save(p, 'TIFF', compression='tiff_lzw')
    else: im.save(p)
    print(fn, p.stat().st_size // 1024, 'KB')
