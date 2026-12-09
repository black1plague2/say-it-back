"""L4 audit numbers for the final cut. Usage: python video/audit.py video/say-it-back.mp4"""
import subprocess, sys, re, json, pathlib
f = sys.argv[1]; H = pathlib.Path(__file__).parent
def run(a): return subprocess.run(a, capture_output=True, text=True)
dur = float(run(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",f]).stdout)
print("runtime", round(dur,2), "s")
si = run(["ffmpeg","-hide_banner","-i",f,"-af","silencedetect=noise=-45dB:d=0.4","-f","null","-"]).stderr
print("silences >=0.4s at -45dB:", re.findall(r"silence_start: ([0-9.]+)", si), re.findall(r"silence_duration: ([0-9.]+)", si))
bl = run(["ffmpeg","-hide_banner","-i",f,"-vf","blackdetect=d=0.2:pix_th=0.05","-an","-f","null","-"]).stderr
print("black frames:", re.findall(r"black_start:([0-9.]+) black_end:([0-9.]+)", bl))
fz = run(["ffmpeg","-hide_banner","-i",f,"-vf","freezedetect=n=-60dB:d=6","-an","-f","null","-"]).stderr
print("frozen video >=6 s:", re.findall(r"freeze_start: ([0-9.]+)", fz), re.findall(r"freeze_duration: ([0-9.]+)", fz))
ln = run(["ffmpeg","-hide_banner","-i",f,"-af","ebur128=peak=true","-f","null","-"]).stderr
m = re.findall(r"I:\s+(-?[0-9.]+) LUFS", ln); print("integrated LUFS", m[-1] if m else "?")
idx = (H / "composition/index.html").read_text(encoding="utf-8")
print("word demo on screen:", bool(re.search(r"demo", re.sub(r"<[^>]+>", " ", idx), re.I)))
