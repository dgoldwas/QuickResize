import sys
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
S = Path(sys.argv[1]); D = S / 'X' / 'Docs'; D.mkdir(parents=True, exist_ok=True)
P = S / 'X' / 'Photos' / 'Summer 2026'
FG = Path(r'P:\Codex\FrameGrabber\artifacts\promo\hype\gen')
W, H = 612, 792
pages = [('Summer 2026', 'A lookbook', S/'raw/hiker.png'), ('Lisbon', 'Trams at golden hour', S/'raw/tram.png'),
         ('Kyoto', 'Cherry blossom season', S/'raw/kyoto.png'), ('Faces', 'Portraits on the ridge', S/'raw/portrait.png'),
         ('Water', 'Chasing the swell', S/'raw/surfer.png'), ('Wild', 'Garden visitors', FG/'bird.png'),
         ('Night', 'Harbor fireworks', FG/'fireworks.png'), ('Speed', 'Dirt at sunset', FG/'moto.png'),
         ('Weather', 'The mesa storm', FG/'storm.png'), ('Launch', 'Liftoff', FG/'launch.png'),
         ('Motion', 'Finish line', FG/'sprint.png'), ('Thanks', 'See you next summer', FG/'surf.png')]
c = canvas.Canvas(str(D / 'Summer Lookbook.pdf'), pagesize=(W, H))
for i, (t, sub, img) in enumerate(pages):
    c.setFillColor(HexColor('#F6F1E7')); c.rect(0, 0, W, H, fill=1, stroke=0)
    c.drawImage(str(img), 0, 300, width=W, height=W*9/16+150, preserveAspectRatio=True, anchor='c')
    c.setFillColor(HexColor('#1B1B1B')); c.setFont('Helvetica-Bold', 44); c.drawString(48, 200, t)
    c.setFont('Helvetica', 18); c.setFillColor(HexColor('#6B5B45')); c.drawString(48, 168, sub)
    c.setFont('Helvetica', 10); c.drawString(48, 48, f'{i+1:02d}')
    c.showPage()
c.save()
