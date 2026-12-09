#!/bin/sh
# Rebuild the final video from vo_lines.json. Run from the repo root: sh video/make_final.sh
# Needs: GOOGLE_CLOUD_PROJECT set, backend venv, ffmpeg, node. Server NOT needed (clips already in video/clips).
set -e
(cd backend && .venv/Scripts/python ../video/make_vo2.py)                 # one WAV per beat into video/vo/ (skips existing; delete a wav to redo it)
mkdir -p video/vo/trim
for f in video/vo/b*.wav; do
  ffmpeg -loglevel error -y -i "$f" -af "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-42dB:stop_periods=-1:stop_duration=0.3:stop_threshold=-42dB:stop_silence=0.12,areverse,silenceremove=start_periods=1:start_silence=0.08:start_threshold=-42dB,areverse" "video/vo/trim/$(basename "$f")"
done
python video/build_comp.py                                                # timings follow the real VO lengths
(cd video/composition && npx hyperframes render --output renders/raw.mp4 --workers 2)
ffmpeg -y -loglevel error -i video/composition/renders/raw.mp4 -c:v copy -af loudnorm=I=-16:TP=-1.5:LRA=7 -c:a aac -b:a 192k video/say-it-back.mp4
