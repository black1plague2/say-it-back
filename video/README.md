# Say It Back: video build

Final cut: `say-it-back.mp4` (1920x1080, 30 fps, voiceover, burned-in captions, no music). `say-it-back-captions-only.mp4` is the same cut without voice (made before the voice was available).

Pipeline
1. `record2.py replay` (CDP screencast) and `record4.py landing report evaluation` (frame-stepped screenshots, no scroll tearing) record the app on :8080 into `clips/v2_*.mp4`. `clips/`, `raw/` and renders are git-ignored.
2. `vo_lines.json` holds the voiceover text for each beat. The voice is the backend Gemini TTS (gemini-3.8-flash-tts, voice Vindemiatrix).
3. `build_comp.py` writes `composition/index.html` (HyperFrames): clip and deck inserts, captions and the synthetic-data tag, with beat lengths taken from the real voiceover lengths. Identity: `composition/DESIGN.md`.
4. HyperFrames renders it; ffmpeg loudness-normalises the audio to about -16 LUFS.

Change a voiceover line and rebuild everything with one command (from the repo root, with `GOOGLE_CLOUD_PROJECT` set):

    sh video/make_final.sh

Delete `video/vo/<beat>.wav` for any beat whose text you changed, so it is regenerated. Beat ids: b1, b2, b3, b4a, b4b, b4c, b5, b6, b7, b8.
