"""Render deck/posters/*.html to deck/png (3840x2160), then build the pptx and pdf.
Run: python deck/render_deck.py   (uses installed Edge via Playwright)"""
import re, pathlib
from playwright.sync_api import sync_playwright
from PIL import Image
from pptx import Presentation
from pptx.util import Inches

root = pathlib.Path(__file__).parent
posters = sorted((root / "posters").glob("[0-9][0-9]-*.html"))
png = root / "png"; png.mkdir(exist_ok=True)

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    pg = b.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=2)
    for f in posters:
        pg.goto(f.as_uri()); pg.wait_for_load_state("networkidle")
        pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(400)
        pg.screenshot(path=str(png / (f.stem + ".png")))
        print("rendered", f.stem)
    b.close()

# speaker notes from SLIDES.md table (last column of rows 1..9)
notes = {}
for line in (root / "SLIDES.md").read_text(encoding="utf8").splitlines():
    m = re.match(r"\|\s*(\d)\s*\|", line)
    if m:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        notes[int(m.group(1))] = cells[-1]

prs = Presentation(); prs.slide_width = Inches(13.333); prs.slide_height = Inches(7.5)
imgs = sorted(png.glob("[0-9][0-9]-*.png"))
for i, im in enumerate(imgs, 1):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.shapes.add_picture(str(im), 0, 0, prs.slide_width, prs.slide_height)
    s.notes_slide.notes_text_frame.text = notes.get(i, "")
prs.save(str(root / "say-it-back.pptx"))
pil = [Image.open(i).convert("RGB").resize((1920, 1080)) for i in imgs]
pil[0].save(root / "say-it-back.pdf", save_all=True, append_images=pil[1:], resolution=144)
print("slides", len(imgs))
