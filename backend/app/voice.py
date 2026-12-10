"""Voice pieces: audio checks, speech to text, text to speech, a WAV wrapper and a small rate limiter.

The voice never invents words. It transcribes what the patient said (the text then goes through the
same Session.turn() as typed mode) and it speaks only text the session itself produced, looked up by
message id. Nothing here decides what the agent says.
"""
from __future__ import annotations

import hashlib
import io
import os
import re
import threading
import time
import wave
from collections import OrderedDict, deque

from . import guard
from .gemini import get_client
from .guard import RateLimiter  # noqa: F401  (kept importable from here)

MAX_AUDIO_BYTES = 2 * 1024 * 1024  # about 30 s of webm/opus; a 30 s mono 16 kHz wav is about 1 MB
MAX_AUDIO_SECONDS = 30
MAX_TRANSCRIPT_CHARS = 2000
ALLOWED_AUDIO = {"audio/webm", "audio/ogg", "audio/wav", "audio/x-wav", "audio/wave", "audio/mp4", "audio/mpeg"}

TRANSCRIBE_MODELS = ["gemini-3.5-transcribe", "gemini-3.5-transcribe-preview", "gemini-3.5-flash"]
TTS_MODELS = ["gemini-3.8-flash-tts", "gemini-2.5-flash-tts"]
TTS_VOICE = os.environ.get("TTS_VOICE", "Vindemiatrix")  # a gentle prebuilt voice
TRANSCRIBE_PROMPT = (
    "Transcribe this audio verbatim. Output only the words that were spoken: no commentary, no quotes, "
    "no labels. Keep the original language. If nobody speaks, output nothing."
)
_NO_SPEECH = re.compile(r"^\W*(\[?(silence|no speech|inaudible|blank_audio)\]?)\W*$", re.I)


class AudioRejected(ValueError):
    """The upload is not acceptable audio. The message is safe to show to the user."""

    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.status = status


def check_audio(data: bytes, content_type: str | None) -> str:
    """Return the clean mime type, or raise AudioRejected. Size, type and magic bytes are all checked."""
    mime = (content_type or "").split(";")[0].strip().lower()
    if mime not in ALLOWED_AUDIO:
        raise AudioRejected("That file type is not accepted. Record again, or type your answer.", 415)
    if len(data) > MAX_AUDIO_BYTES:
        raise AudioRejected("That recording is too long. Keep it under 30 seconds.", 413)
    if len(data) < 800:
        raise AudioRejected("That recording was too short. Hold the button while you speak.")
    head = data[:12]
    ok = {
        "audio/webm": head.startswith(b"\x1a\x45\xdf\xa3"),
        "audio/ogg": head.startswith(b"OggS"),
        "audio/wav": head.startswith(b"RIFF"), "audio/x-wav": head.startswith(b"RIFF"), "audio/wave": head.startswith(b"RIFF"),
        "audio/mp4": head[4:8] == b"ftyp",
        "audio/mpeg": head.startswith(b"ID3") or head[:1] == b"\xff",
    }[mime]
    if not ok:
        raise AudioRejected("That does not look like an audio recording. Record again, or type your answer.")
    if mime in ("audio/wav", "audio/x-wav", "audio/wave"):
        try:
            with wave.open(io.BytesIO(data)) as w:
                if w.getnframes() / max(w.getframerate(), 1) > MAX_AUDIO_SECONDS + 1:
                    raise AudioRejected("That recording is too long. Keep it under 30 seconds.")
        except wave.Error:
            raise AudioRejected("That does not look like an audio recording. Record again, or type your answer.")
    return mime


def pcm_to_wav(pcm: bytes, rate: int = 24000, channels: int = 1, width: int = 2) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


def to_wav(data: bytes, mime: str) -> bytes:
    """Gemini TTS returns raw 16-bit PCM (audio/L16;rate=24000) or a ready WAV, depending on the model."""
    if "wav" in mime or data[:4] == b"RIFF":
        return data
    m = re.search(r"rate=(\d+)", mime or "")
    return pcm_to_wav(data, int(m.group(1)) if m else 24000)


class LRU:
    def __init__(self, size: int = 200):
        self.size, self._d, self._lock = size, OrderedDict(), threading.Lock()

    def get(self, k):
        with self._lock:
            if k in self._d:
                self._d.move_to_end(k)
                return self._d[k]
        return None

    def put(self, k, v):
        with self._lock:
            self._d[k] = v
            self._d.move_to_end(k)
            while len(self._d) > self.size:
                self._d.popitem(last=False)


MAX_TTS_CHARS = 500


class GeminiVoice:
    """Speech to text and text to speech on Vertex AI. Tries each candidate model in order and
    remembers the first one that works."""

    def __init__(self, stt_models=None, tts_models=None, voice: str | None = None):
        self.stt_models = list(stt_models or TRANSCRIBE_MODELS)
        self.tts_models = list(tts_models or TTS_MODELS)
        self.voice = voice or TTS_VOICE
        self._cache = LRU(200)
        self.last_stt_model: str | None = None
        self.last_tts_model: str | None = None

    @staticmethod
    def _try(models: list[str], fn):
        last = None
        for i, m in enumerate(models):
            try:
                out = fn(m)
                if i:  # promote the working model so we do not probe the broken ones again
                    models.insert(0, models.pop(i))
                return m, out
            except guard.ModelBusy:
                raise
            except Exception as e:
                last = e
        raise RuntimeError(f"Voice model call failed: {last}") from last

    def transcribe(self, audio: bytes, mime: str) -> str:
        from google.genai import types

        def go(model: str) -> str:
            cfg = types.GenerateContentConfig(temperature=0) if "transcribe" not in model else None
            guard.record_model_call()
            r = get_client().models.generate_content(
                model=model,
                contents=[TRANSCRIBE_PROMPT, types.Part.from_bytes(data=audio, mime_type=mime)],
                config=cfg,
            )
            return (r.text or "").strip()

        self.last_stt_model, text = self._try(self.stt_models, go)
        if _NO_SPEECH.match(text):
            return ""
        return text[:MAX_TRANSCRIPT_CHARS]

    def speak(self, text: str) -> bytes:
        """WAV bytes for `text`. Cached by text hash, so fixed messages are only generated once."""
        text = text[:MAX_TTS_CHARS]
        key = hashlib.sha256(text.encode("utf-8")).hexdigest()
        hit = self._cache.get(key)
        if hit is not None:
            return hit
        from google.genai import types

        def go(model: str) -> bytes:
            guard.record_model_call()
            r = get_client().models.generate_content(
                model=model, contents=text,
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=self.voice))),
                ),
            )
            part = r.candidates[0].content.parts[0].inline_data
            if not part or not part.data:
                raise ValueError("no audio returned")
            return to_wav(part.data, part.mime_type or "")

        self.last_tts_model, wav = self._try(self.tts_models, go)
        self._cache.put(key, wav)
        return wav


_voice: GeminiVoice | None = None


def get_voice() -> GeminiVoice:
    global _voice
    if _voice is None:
        _voice = GeminiVoice()
    return _voice
