"""Generate one WAV per beat from video/vo_lines.json with the backend GeminiVoice.
Run from backend/:  GOOGLE_CLOUD_PROJECT=<project> .venv/Scripts/python ../video/make_vo2.py [beat ids]"""
import sys, json, pathlib
sys.path.insert(0, ".")
from app.voice import GeminiVoice, to_wav
here = pathlib.Path(__file__).parent; out = here / "vo"; out.mkdir(exist_ok=True)
lines = json.loads((here / "vo_lines.json").read_text(encoding="utf-8"))["beats"]
only = sys.argv[1:]; v = GeminiVoice()
for b in lines:
    p = out / f"{b['id']}.wav"
    if (only and b["id"] not in only) or (p.exists() and not only): continue
    data = v.speak(b["text"])
    p.write_bytes(data if data[:4] == b"RIFF" else to_wav(data, "audio/L16;rate=24000"))
    print(b["id"], len(data), v.last_tts_model, flush=True)
