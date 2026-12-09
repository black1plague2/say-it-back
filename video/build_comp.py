"""Build video/composition/index.html from the clips, deck PNGs, VO files and caption plan.
Run: python video/build_comp.py   (needs video/clips/v2_*.mp4 and video/vo/trim/*.wav)"""
import json, pathlib, re, shutil, subprocess
from PIL import Image
H = pathlib.Path(__file__).parent; R = H.parent; C = H / "composition"; A = C / "assets"
GAP, XF = 0.15, 0.2
FW, FH, BAND = 1616, 909, 171   # media frame and caption band
for d in ("clips", "deck", "stills", "vo"): (A / d).mkdir(parents=True, exist_ok=True)
for f in (H / "clips").glob("v2_*.mp4"): shutil.copy(f, A / "clips" / f.name)
for f in (R / "deck/png").glob("0*.png"): Image.open(f).convert("RGB").resize((1920, 1080)).save(A / "deck" / (f.stem[:2] + ".jpg"), quality=93)
for n in ("plans", "review"): shutil.copy(R / f"docs/screenshots/v2/{n}-1440.png", A / "stills" / f"{n}.png")
for f in (H / "vo/trim").glob("*.wav"): shutil.copy(f, A / "vo" / f.name)

def dur(p): return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(p)]).decode())
def silences(p):
    o = subprocess.run(["ffmpeg","-hide_banner","-i",str(p),"-af","silencedetect=noise=-38dB:d=0.12","-f","null","-"],capture_output=True,text=True).stderr
    s = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", o)]; e = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", o)]
    return [(a+b)/2 for a, b in zip(s, e) if a > 0.3]
vo = json.loads((H / "vo_lines.json").read_text(encoding="utf-8"))["beats"]
text = {b["id"]: b["text"] for b in vo}
def sents(t): return [s for s in re.split(r"(?<=[.?])\s+", t) if s]

# (kind, src, media_start, weight) items per segment; weight None = rest; tag text or None
SEG = {
 "b1": ([("v","v2_report",6.0,5.3),("i","01",0,None)], "Synthetic data", [("She said she understood.",1),("This is what she understood.",1),("She is on a blood thinner. She thinks a normal painkiller is fine.",1)]),
 "b2": ([("i","02",0,.55),("i","03",0,None)], None, [("Patients go home with plans they can't use.",1),("Even rewritten letters left 24.3% of key information unrecognised.",1),("Teach-back works. Nurses rarely have time for it.",2)]),
 "b3": ([("v","v2_landing",0.5,3.6),("i","05",0,.5),("i","06",0,None)], None, [("Checks whether a patient can use the plan, not just repeat it.",1),("The loop runs in code. Only checked lines are spoken.",1),("It shows the nurse where it did not land.",1)]),
 "b4a": ([("s","plans",0,.45),("s","review",0,None)], "Synthetic data", [("A nurse picks a plan and checks the key points.",2)]),
 "b4b": ([("v","v2_replay",0.3,None)], "Recorded session", [("The echo is caught by code.",2),("Wrong answer: one hint, one fresh explanation.",3),("In her own words: \u201cSaid after re-teaching\u201d.",1)]),
 "b4c": ([("v","v2_replay",37.0,None)], "Recorded session", [("Still wrong on painkillers.",1),("It stays red: \u201cNot yet\u201d.",2)]),
 "b5": ([("v","v2_report",3.0,None)], "Synthetic data", [("One page for the care team.",1),("Every point has a level. Her own words are the proof.",1),("A prompt for a conversation, never a sign-off.",1)]),
 "b6": ([("v","v2_evaluation",0,15.2),("i","07",0,None)], None, [("Tested on 180 labelled replies.",1),("Dangerous false passes: 0 of 57, for every system.",2),("Parrots caught: 30 of 30 vs 2 of 30.",3),("Agreement: 97.8% vs 76.7%.",1),("Labels written by an AI, not a clinician.",1)]),
 "b7": ([("i","08",0,None)], None, [("Speaks only from the plan. Fixed emergency script.",2),("Unsure means \u201cnot yet\u201d.",1),("Synthetic data only. One grader run, speech not tested on older voices.",1)]),
 "b8": ([("i","09",0,None)], None, [("Say It Back",1),("\u201cYes, I understand\u201d is not proof.",1),("Watch a sample session. No microphone needed.",2)]),
}
html_media, html_caps, html_tags, html_audio, js = [], [], [], [], []
t = 0.0; ids = 0; report = []
for bid, (items, tag, caps) in SEG.items():
    vd = dur(H / "vo/trim" / f"{bid}.wav")
    sd = round(vd + (0.4 if bid == "b8" else GAP), 3)
    html_audio.append(f'<audio id="a-{bid}" data-start="{t:.3f}" data-duration="{vd:.3f}" data-track-index="{10+len(html_audio)%2}" src="assets/vo/{bid}.wav" data-volume="1"></audio>')
    # media items
    fixed = sum(w for _, _, _, w in items if w and w > 1); frac = [w for _, _, _, w in items if w and w <= 1]
    rest = sd - fixed; pos = t; durs = []
    for k, (kind, src, ms, w) in enumerate(items):
        if w is None: d = sd - (pos - t)
        elif w > 1: d = w
        else: d = rest * w
        durs.append(d); pos += d
    pos = t
    for k, ((kind, src, ms, w), d) in enumerate(zip(items, durs)):
        ids += 1; tid = f"m{ids}"; ext = d + (XF if k < len(items) - 1 or bid != "b8" and False else 0)
        if k == len(items) - 1 and bid != "b8": ext = d + XF   # overlap into next segment
        elif k < len(items) - 1: ext = d + XF
        else: ext = d
        tr = ids % 2
        common = f'id="{tid}" class="clip media" data-start="{pos:.3f}" data-duration="{ext:.3f}" data-track-index="{tr}" style="z-index:{ids}"'
        if kind == "v": html_media.append(f'<video {common} data-media-start="{ms}" src="assets/clips/{src}.mp4" muted playsinline></video>')
        elif kind == "i": html_media.append(f'<img {common} src="assets/deck/{src}.jpg">')
        else: html_media.append(f'<img {common} src="assets/stills/{src}.png" class="still">')
        if pos > 0: js.append(f'tl.from("#{tid}",{{opacity:0,duration:{XF},ease:"power1.out"}},{pos:.3f});')
        if kind == "s": js.append(f'tl.fromTo("#{tid}",{{y:0}},{{y:{-380 if src=="review" else -90},duration:{ext:.2f},ease:"none"}},{pos:.3f});')
        pos += d
    # captions: boundaries by cumulative sentence words, snapped to silences
    ss = sents(text[bid]); words = [len(s.split()) for s in ss]; tot = sum(words)
    sil = silences(H / "vo/trim" / f"{bid}.wav"); cum = 0; si = 0; bounds = [0.0]
    for _, n in caps[:-1]:
        cum += sum(words[si:si+n]); si += n; guess = vd * cum / tot
        near = min(sil, key=lambda x: abs(x-guess), default=None)
        bounds.append(near if near is not None and abs(near-guess) < 1.0 else guess)
    bounds.append(sd)
    for k, (ctext, _) in enumerate(caps):
        ids += 1; cid = f"c{ids}"; a, b = t + bounds[k], t + bounds[k+1]
        if k < len(caps) - 1 or True: b = min(b + 0.12, t + sd + XF) if (k < len(caps)-1 or bid != "b8") else b
        html_caps.append(f'<div id="{cid}" class="clip cap" data-start="{a:.3f}" data-duration="{b-a:.3f}" data-track-index="{4+k%2}" style="z-index:{ids}"><span>{ctext}</span></div>')
        if a > 0: js.append(f'tl.from("#{cid}",{{opacity:0,y:10,duration:0.12,ease:"power2.out"}},{a:.3f});')
        report.append((bid, round(a,2), ctext))
    if tag:
        ids += 1; html_tags.append(f'<div id="g{ids}" class="clip tag" data-start="{t:.3f}" data-duration="{sd+XF:.3f}" data-track-index="7">{tag}</div>')
        if t > 0: js.append(f'tl.from("#g{ids}",{{opacity:0,duration:0.2}},{t:.3f});')
    t += sd
total = round(t, 3)
page = f'''<!doctype html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=1920, height=1080">
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>
@font-face{{font-family:'Figtree';src:url('assets/fonts/Figtree.ttf') format('truetype');font-weight:100 900}}
:root{{--stage:#0B1220;--ink:#F8FAFC;--soft:#94A3B8}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1920px;height:1080px;overflow:hidden;background:var(--stage)}}
#root{{position:relative;width:1920px;height:1080px;background:var(--stage);font-family:"Figtree",sans-serif}}
#frame{{position:absolute;left:{(1920-FW)//2}px;top:0;width:{FW}px;height:{FH}px;overflow:hidden;background:#fff}}
.media{{position:absolute;left:0;top:0;width:{FW}px;height:{FH}px;object-fit:cover;object-position:top}}
img.still{{height:auto;object-fit:initial}}
#band{{position:absolute;left:0;top:{FH}px;width:1920px;height:{BAND}px;background:var(--stage)}}
.cap{{position:absolute;left:380px;width:1160px;top:{FH}px;height:{BAND}px;display:flex;align-items:center;justify-content:center;text-align:center;color:var(--ink);font-weight:700;font-size:46px;line-height:1.18;letter-spacing:-.01em;z-index:50}}
.tag{{position:absolute;left:40px;top:{FH+62}px;border:2px dashed var(--soft);color:var(--soft);font-weight:700;font-size:28px;letter-spacing:.06em;text-transform:uppercase;padding:6px 16px;border-radius:8px;z-index:60}}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1920" data-height="1080">
<div id="band"></div>
<div id="frame">
'''
# media must be inside the frame area: clip-path via wrapper is not allowed for timed items, so offset each media element
media = "\n".join(html_media).replace('class="clip media"', f'class="clip media" ')
page += media + "\n</div>\n" +"\n".join(html_caps) + "\n" + "\n".join(html_tags) + "\n" + "\n".join(html_audio) + f'''
</div>
<script>
window.__timelines = window.__timelines || {{}};
const tl = gsap.timeline({{paused:true}});
{chr(10).join(js)}
window.__timelines["main"] = tl;
</script></body></html>'''
page = page.replace(".media{position:absolute;left:0;top:0;", f".media{{position:absolute;left:{(1920-FW)//2}px;top:0;") if False else page
(C / "index.html").write_text(page, encoding="utf-8")
json.dump({"total": total, "captions": report}, open(H / "caption_plan.json", "w"), indent=1)
print("total", total)
