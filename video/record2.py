"""Record app screens with Edge CDP screencast (no Playwright ffmpeg needed), encode with imageio's ffmpeg.
Usage: python record.py S1 S2 ...   (server must be running on :8080)"""
import time, asyncio, base64, pathlib, subprocess, sys, shutil
from playwright.async_api import async_playwright

FF = r"C:\Users\GARV BANSAL\AppData\Local\Programs\Python\Python312\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
BASE = "http://localhost:8080"
HERE = pathlib.Path(__file__).parent
ZOOM = "document.addEventListener('DOMContentLoaded',()=>{document.documentElement.style.zoom='1.25'})"

class Rec:
    def __init__(self, name): self.name, self.frames = name, []
    async def start(self, page):
        self.cdp = await page.context.new_cdp_session(page)
        self.dir = HERE / "raw" / ("v2_"+self.name); shutil.rmtree(self.dir, ignore_errors=True); self.dir.mkdir(parents=True)
        async def on(ev):
            i = len(self.frames); p = self.dir / f"{i:06d}.jpg"
            p.write_bytes(base64.b64decode(ev["data"])); self.frames.append((ev["metadata"]["timestamp"], p))
            await self.cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})
        self.cdp.on("Page.screencastFrame", lambda ev: asyncio.ensure_future(on(ev)))
        self.t0 = time.time()
        await self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": 1920, "maxHeight": 1080, "everyNthFrame": 1})
        await page.evaluate("window.scrollBy(0,1);window.scrollBy(0,-1)")  # force a first frame right away
    async def stop(self, end_pad=0.2):
        await asyncio.sleep(end_pad); self.end = time.time()
        await self.cdp.send("Page.stopScreencast")
        lst = self.dir / "list.txt"; fr = self.frames; lines = []
        fr[0] = (min(fr[0][0], self.t0), fr[0][1])
        for k, (t, p) in enumerate(fr):
            d = (fr[k+1][0] - t) if k+1 < len(fr) else max(self.end - t, 0.2)
            lines.append(f"file '{p.as_posix()}'\nduration {max(d,0.001):.4f}")
        lines.append(f"file '{fr[-1][1].as_posix()}'")
        lst.write_text("\n".join(lines))
        out = HERE / "clips" / f"v2_{self.name}.mp4"
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-vf", "fps=30,scale=1920:1080,format=yuv420p",
                        "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", str(out)], check=True)
        print(self.name, len(fr), "frames", round(self.end-fr[0][0], 1), "s ->", out)

async def smooth_scroll(page, dy, secs, steps=40):
    for _ in range(steps):
        await page.evaluate(f"window.scrollBy(0,{dy/steps})"); await asyncio.sleep(secs/steps)


async def landing(page, r):
    await page.goto(BASE + "/"); await page.wait_for_timeout(1500)
    await r.start(page); await page.wait_for_timeout(3000)
    await smooth_scroll(page, 700, 2.5); await page.wait_for_timeout(2500)

async def replay(page, r):
    await page.goto(BASE + "/replay"); await page.wait_for_timeout(1500)
    await r.start(page); await page.wait_for_timeout(500)
    b = page.get_by_role("button", name="1x")
    if await b.count(): await b.first.click()
    pl = page.get_by_role("button", name="Play")
    if await pl.count(): await pl.first.click()
    for _ in range(300):
        if "/report" in page.url: break
        await page.wait_for_timeout(500)
    await page.wait_for_timeout(300)

async def report(page, r):
    await page.goto(BASE + "/report/sample"); await page.wait_for_timeout(1500)
    await r.start(page); await page.wait_for_timeout(3000)
    for dy in (650, 650, 800):
        await smooth_scroll(page, dy, 1.8)
        if dy == 650 and not getattr(r, "hov", 0):
            r.hov = 1
            await page.mouse.move(900, 540, steps=10)
        await page.wait_for_timeout(1800)

async def evaluation(page, r):
    await page.goto(BASE + "/evaluation"); await page.wait_for_timeout(1500)
    await r.start(page); await page.wait_for_timeout(3500)
    await smooth_scroll(page, 550, 1.8); await page.wait_for_timeout(4500)
    sm = page.get_by_text("Confusion matrix").first
    await sm.scroll_into_view_if_needed(); await page.wait_for_timeout(600)
    await sm.click(); await page.wait_for_timeout(3500)

async def main(names):
    async with async_playwright() as p:
        b = await p.chromium.launch(channel="msedge", headless=True)
        for n in names:
            ctx = await b.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=1) if n=="replay" else await b.new_context(viewport={"width": 1536, "height": 864}, device_scale_factor=1.25)
            page = await ctx.new_page(); r = Rec(n)
            try: await globals()[n](page, r)
            finally:
                if r.frames or hasattr(r, "cdp"): await r.stop()
                await ctx.close()
        await b.close()

(HERE / "clips").mkdir(exist_ok=True)
asyncio.run(main(sys.argv[1:]))
