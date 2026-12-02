# QuickResize sales sheet

`QuickResize-Sales-Sheet.pdf` is a six-page landscape brochure in the same Warm Butter design as the VideoTrimmer, WBTunes and WBDAW sales sheets: the `#0D0F13` base with a soft warm backdrop, a Butter `#F5C451` accent, framed screenshots, butter-edged ribbons and the QuickResize icon in each page header. The text is selectable and the fonts are embedded. Page 1 introduces the product. Pages 2-5 cover Fit, Batch, Convert and Look. Page 6 summarizes the features and links to the latest release.

Rebuild on Windows with `python docs/sales/build_sales_sheet.py` (ReportLab, Pillow and PyMuPDF; Segoe UI fonts). The script also renders every page into `preview/` for checking.

## The screenshots

`shots/` holds captures of the real app, made by `shoot_screenshots.py` at 1280 × 800 on a 150% display. It drives the window through the queue, the saved sizes list, the shortcuts sheet, the light theme with Sky, Settings, a 12-photo batch (grabbed while running and when done) and the PDF page picker. Dialogs are composited centered over the window with a shadow. It writes settings to a throwaway `APPDATA`, so your own settings are untouched.

The sample photos are stills from the QuickResize promo's MiniMax H3 opening (hiker, Lisbon tram, Kyoto, portrait, surfer) and the FrameGrabber promo stills, upscaled to camera sizes and saved as JPG, HEIC, PNG, TIFF and WEBP by `samples/make_samples.py`. `samples/make_pdf.py` makes the 12-page "Summer Lookbook.pdf" from the same pictures (system Python with ReportLab). The folder was mapped to `X:` with `subst` so the paths read `X:\Photos\Summer 2026`.

```powershell
.venv\Scripts\python -I docs\sales\samples\make_samples.py <scratch>   # needs <scratch>\raw\{hiker,tram,kyoto,portrait,surfer}.png from promo\source\h3
python -I docs\sales\samples\make_pdf.py <scratch>
subst X: <scratch>\X
.venv\Scripts\python docs\sales\shoot_screenshots.py "X:\Photos\Summer 2026" "X:\Docs\Summer Lookbook.pdf" "X:\Photos\Resized" docs\sales\shots
subst X: /d
python docs\sales\build_sales_sheet.py
```

The H3 stills were taken with `ffmpeg -i promo\source\h3\qr_open_final.mp4 -ss <t> -frames:v 1` at 3.6, 4.2, 5.1, 5.7 and 6.6 seconds.
