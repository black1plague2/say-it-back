"""Deterministic frame-stepped capture for scroll clips (screencast shows tearing while scrolling).
Usage: python record4.py landing report evaluation   (server on :8080)"""
import sys, pathlib, shutil, subprocess
from playwright.sync_api import sync_playwright
HERE = pathlib.Path(__file__).parent; BASE = "http://localhost:8080"; FPS = 30
def ease(x): return x*x*(3-2*x)

def plan(name, pg):
    """list of (kind, seconds, arg). kinds: hold, scroll(dy), hover(x,y), click(text), scrollto(text)"""
    if name == "landing": return [("hold",3,0),("scroll",2.5,700),("hold",2.5,0)]
    if name == "report":  return [("hold",3,0),("scroll",1.8,650),("hold",1.0,0),("scrollto",1.6,"3. Apixaban"),("hover",0.1,(960,470)),("hold",3.2,0),("scroll",1.8,900),("hold",2.0,0)]
    if name == "evaluation": return [("hold",3.5,0),("scroll",1.8,550),("hold",4.5,0),("scrollto",1.4,"Confusion matrix"),("hold",0.6,0),("click",0.1,"Confusion matrix"),("hold",3.5,0)]

def run(name, b):
    ctx = b.new_context(viewport={"width":1536,"height":864}, device_scale_factor=1.25)
    pg = ctx.new_page(); pg.goto(BASE + {"landing":"/","report":"/report/sample","evaluation":"/evaluation"}[name])
    pg.wait_for_timeout(1800)
    d = HERE/"raw"/("v4_"+name); shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    n = 0
    def shot():
        nonlocal n; pg.screenshot(path=str(d/f"{n:05d}.jpg"), type="jpeg", quality=92); n += 1
    y = 0.0
    for kind, secs, arg in plan(name, pg):
        frames = max(1, round(secs*FPS))
        if kind == "scrollto":
            tgt = pg.evaluate("t=>{const e=[...document.querySelectorAll('summary,span,h2,h3,h4,button')].find(x=>x.textContent.trim().startsWith(t));return e.getBoundingClientRect().top+scrollY-420}", arg)
            arg = tgt - y; kind = "scroll"
        if kind == "hover": pg.mouse.move(*arg, steps=1)
        if kind == "click":
            pg.get_by_text(arg).first.click()
        y0 = y
        for i in range(frames):
            if kind == "scroll":
                y = y0 + arg*ease((i+1)/frames); pg.evaluate(f"window.scrollTo(0,{y})")
            shot()
    ctx.close()
    out = HERE/"clips"/f"v2_{name}.mp4"
    subprocess.run(["ffmpeg","-y","-loglevel","error","-framerate",str(FPS),"-i",str(d/"%05d.jpg"),"-vf","scale=1920:1080,format=yuv420p","-c:v","libx264","-crf","18","-preset","veryfast",str(out)],check=True)
    print(name, n/FPS, "s")
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    for nm in sys.argv[1:]: run(nm, b)
    b.close()
