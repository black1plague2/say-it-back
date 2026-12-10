"""Retake the README and Devpost screenshots from the live app.
Run: python docs/screenshots/retake.py   (uses installed Edge via Playwright, one page at a time)"""
import pathlib
from playwright.sync_api import sync_playwright

URL = "https://say-it-back-508139759160.us-central1.run.app"
OUT = pathlib.Path(__file__).parent
PAGES = {"landing": "/", "evaluation": "/evaluation", "plans": "/plans", "replay": "/replay"}
SIZES = {"1440": (1440, 900), "375": (375, 812)}

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    for tag, (w, h) in SIZES.items():
        pg = b.new_page(viewport={"width": w, "height": h})
        for name, path in PAGES.items():
            pg.goto(URL + path)
            pg.wait_for_load_state("networkidle")
            pg.evaluate("document.fonts.ready")
            pg.wait_for_timeout(1500 if name == "replay" else 600)
            pg.screenshot(path=str(OUT / f"{name}-{tag}.png"), full_page=True)
            print("saved", f"{name}-{tag}.png")
        pg.close()
    b.close()
