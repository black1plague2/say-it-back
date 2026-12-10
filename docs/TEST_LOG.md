# Test log

## Voice mode (iteration 3)

**Models probed (Vertex AI, location global, ADC).**
- Speech to text: `gemini-3.5-transcribe` works and is the fastest (about 0.9 to 1.9 s for a 5 to 7 s clip). `gemini-3.5-transcribe-preview` is the same speed. `gemini-3.5-flash` with an audio part and a verbatim prompt also works but takes 1.2 to 3.1 s. Chosen: `gemini-3.5-transcribe`, with the other two as fallbacks in that order.
- Text to speech: `gemini-3.8-flash-tts` (2.4 to 6.2 s, returns a ready WAV) and `gemini-2.5-flash-tts` (3.5 to 3.8 s, returns raw 24 kHz 16-bit PCM that we wrap as WAV). Chosen: `gemini-3.8-flash-tts` first, `gemini-2.5-flash-tts` as the fallback. Voice: Vindemiatrix (gentle).

**Measured latency (single runs, so rough).**
| Step | Time |
|---|---|
| Transcription, 7 s clip from the browser (webm/opus) | 1.3 to 1.9 s |
| Turn (grader + speaker, same `turn()` as typed) | 2.8 to 10 s, one run 26 s in the browser |
| TTS of one agent line, first time | 3.2 to 3.5 s (up to 6 s on a cold call) |
| TTS of the same line again (in-memory cache) | under 10 ms |

The front end fetches every line of a turn at once and plays them in order, so a turn with 3 lines costs about one TTS call before the voice starts.

**Automated.**
- Backend: `pytest` 118 passed, 3 skipped (live). New `tests/test_voice.py` covers audio size, type and magic-byte limits, the WAV wrapper, TTS only for server-produced message ids (free text is rejected), the per-session rate limits, and a voice turn that goes through `turn()` and returns the transcript.
- Live (`pytest --live -k voice`): TTS of a short line, then transcription of that WAV, round trip matches word for word.
- `npm run build` is clean.
- Edge (Playwright, `--use-fake-ui-for-media-stream --use-fake-device-for-media-stream --use-file-for-fake-audio-capture`) drove the whole flow: switch to Voice, hold to talk (aria-pressed true, meter moves), "Heard" box shows the transcript, Send, the agent's hint appears as text, and its audio plays ("Speaking" state with a Stop button). With the microphone refused, the screen falls back to Type with a clear message. Screenshot: `docs/screenshots/session-voice-1440.png`.

**Not done.** Hindi (`language=hi`) was skipped: the fixed messages (emergency, closing) and the grader gloss would all need reviewed translations, and a wrong emergency line is not a risk worth taking in this iteration.

## Iteration 4: review fixes and turn latency

**Review findings fixed (each with a failing test first).**
1. Numbers are checked only against the source line (and its list excerpt), never the model-written summary. `validate_points` drops a point whose `patient_should_know` has a dose, time or date that is not in its source (reported in `dropped` with a warning). The 6 fixtures in `app/fixtures/extract_*.json` all still pass, so none was regenerated.
2. The emergency check works per clause: a symptom with a present-tense marker ("right now", "at the moment", "currently", "I have", "I am having", "can't breathe") counts, and an if-word only cancels it when it comes before the symptom in the same clause. "I have chest pain right now, what if it is the clot?" and "I can't breathe right now" trigger; "If I had chest pain I would call 911" does not.
3. The patient's words go into the speaker prompt between `<<<` and `>>>` as data only, and a code guard sends any reply with cleared / safe to stop / you can stop / no need to call / ignore the plan wording back to the template ("You are cleared to stop apixaban" is covered).
4. Posted key points need `plan_text` or `plan_id` (checked against that plan's text), otherwise 422; an unknown `plan_id` is 404. The Review screen already sends `plan_text` with edited points, so no front-end change was needed.
5. A blank answer is 422 over the API, and `Session.turn("   ")` re-asks without an attempt or a cue.
7. A parroted say-back now counts like a hint: the level is at best `after_cue`, and the report's next step says the first answer repeated the wording it was given. The sample session was re-recorded with the real model; levels and storyline are the same (reteach, unprompted, not yet, unprompted, after cue), and the landing replay reads the same fields.

**Latency: one real session, 5 scripted turns on the blood-thinner plan, every model call timed** (`backend/scripts/profile_turn.py`). Calls use `thinking_level` LOW (grader) and MINIMAL (speaker), checked in `gemini.py`.

| Run | Turn times (s) | Median | Worst |
|---|---|---|---|
| Before (grader then speaker, one at a time, 30 s timeout, retry) | 3.5, 3.0, 3.3, 61.5, 4.7 | 3.5 s | 61.5 s (one grader call hung 50 s) |
| After, patient replies at once | 1.9, 4.6, 2.6, 1.8, 2.0 | 2.0 s | 4.6 s |
| After, patient thinks 8 s | 2.6, 2.7, 7.9, 3.1, 2.0 | 2.7 s | 7.9 s |
| After, patient thinks 6 s (final code) | 1.7, 6.8, 2.5, 3.8, 2.3 | 2.5 s | 6.8 s |

- Grader call: 1.7 to 2.3 s typical, speaker call 0.8 to 1.5 s typical, first call after a cold start 4 to 8 s (the server now makes one tiny call at startup to warm it).
- Session start used to write explain and say-back one after the other (10.2 s cold). Now point 1's two lines are written together (4.5 to 6 s cold, about 1.5 s warm), then every other point's explain, say-back and (for critical points) application question are written in parallel (6 workers) while the patient reads. Advancing to the next point makes no speaker call. Prepared lines go through the same number check and phrase guard.
- Each call has a 12 s limit. Live, about 1 call in 14 hangs for about 10 s with `504 DEADLINE_EXCEEDED`, with or without parallel load. A call that has not answered after 4 s is now hedged with a second identical call and the first answer wins. The speaker still falls back to the template if both fail.
- Found while profiling: the cached model client was created by several threads at once on first use, and a dropped duplicate closed the shared connection ("client has been closed"). It is now created once under a lock.
- Turns that need a live speaker line (cue, re-teach, application after a parrot) still cost grader plus speaker, so they are the slow ones (2.5 to 8 s). Turns that pass and advance cost only the grader.
- Backend: `pytest` 161 passed, 4 skipped; `pytest --live` 165 passed. `npm run build` clean.

## 10 Dec 2026, iteration 2 (echo v2)
- Backend `pytest` 203 passed, 4 skipped (4 new tests for the first person guard, red first then green). `npm run build` clean.
- Frozen holdout (eval/holdout_echo_v2.jsonl, frozen in feabc34) run exactly once with the final rule, 0 errors: reworded echoes caught 0/30 before, 29/30 after; real answers wrongly flagged 0/30 before and after; real answers passed 29/30 both.
- Dev sets rescored offline from stored rows with the final rule: harder test echoes 1/40 to 31/40 (real 0/11 flagged); first 180 real answers flagged 2/45 to 4/45 (without the guard it was 9/45). Wrong passes unchanged on every set.
- Live revision say-it-back-00003-plv: all pages 200, API docs off (SPA shell), live session plus 2 graded turns ok (15 s cold, 3 s warm), /api/eval serves the holdout numbers, no ERROR logs.

## 10 Dec 2026, afternoon
- `tests/test_speaker.py` 19 passed (2 new: dashes become commas, ranges read "to"); targeted session, pregen and safety tests 61 passed. Full suite not run (RAM rule).
- Live rev say-it-back-00004-grw then 00005-v9p: pages 200, /api/eval shows 0.967 live agreement, live graded turn ok with no dash in the reply.
- Video v3 draft 3: 156.3 s, -14.2 LUFS, peak -1.0; largest speech gap outside the title beat 0.39 s.
