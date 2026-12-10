"""FastAPI app: typed-mode API plus static front end if frontend/dist exists."""
from __future__ import annotations

import json
import os
import threading
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from pydantic import BaseModel, Field, field_validator, model_validator

from . import guard
from . import plans as plan_lib
from .excerpt import with_excerpts
from .extract import MAX_PLAN_CHARS, cached_points, extract_points, validate_points
from .gemini import TURN_TIMEOUT_MS, GeminiLLM
from .grader import grade_answer
from .models import ExtractedPoint, ExtractionResult, KeyPoint
from .report import build_report
from .session import Session
from .speaker import Speaker
from .store import SessionStore, StoreFull
from .guard import RateLimiter
from .voice import MAX_AUDIO_BYTES, AudioRejected, check_audio, get_voice

FIXTURE_DIR = Path(__file__).parent / "fixtures"
_ROOT = Path(__file__).resolve().parents[2]  # repo root; in Docker, the folder holding backend/ and eval/
DIST = _ROOT / "frontend" / "dist"
EVAL_RESULTS = _ROOT / "eval" / "results.json"

store = SessionStore(ttl=1800, cap=200)
_llm = None


def get_llm():
    global _llm
    if _llm is None:
        _llm = GeminiLLM()
    return _llm


def _turn_llm(llm, retries: int | None = None):
    """The model handle for grading and speaking during a session: a 12 s limit per call.
    A call that has not answered after 4 s is hedged with a second one (live calls sometimes hang for 10 s)."""
    return llm.with_timeout(TURN_TIMEOUT_MS, retries) if isinstance(llm, GeminiLLM) else llm


def warm_up() -> threading.Thread:
    """One tiny model call in the background at server start, so the first patient does not pay for
    the credentials and the first connection (about 4 s on a cold start)."""
    def go():
        try:
            get_llm().text("Reply with the word ok.")
        except Exception:
            pass
    t = threading.Thread(target=go, daemon=True)
    t.start()
    return t


@asynccontextmanager
async def lifespan(_app):
    warm_up()
    yield


_prod = os.environ.get("ENV", "").lower() == "prod"
app = FastAPI(title="Say It Back", version="0.1", lifespan=lifespan,
              docs_url=None if _prod else "/docs", redoc_url=None if _prod else "/redoc",
              openapi_url=None if _prod else "/openapi.json")


MAX_BODY_BYTES = 2_500_000  # a little above the 2 MB audio cap


@app.middleware("http")
async def limit_body_size(request: Request, call_next):
    """Refuse an oversize request from its Content-Length before the framework reads the body."""
    try:
        declared = int(request.headers.get("content-length", "0"))
    except ValueError:
        declared = 0
    if declared > MAX_BODY_BYTES:
        return JSONResponse({"detail": "That upload is too large."}, status_code=413)
    return await call_next(request)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    for k, v in guard.SECURITY_HEADERS.items():
        response.headers[k] = v
    return response


@app.exception_handler(guard.ModelBusy)
async def model_busy(_request: Request, _exc: guard.ModelBusy):
    return JSONResponse({"detail": guard.BUSY_MESSAGE}, status_code=503)


class ExtractIn(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_PLAN_CHARS)


class KeyPointIn(KeyPoint):
    """A key point sent by the client. Length limits apply here only, so a long model extraction never fails."""
    id: str = Field(max_length=32)
    title: str = Field(max_length=120)
    patient_should_know: str = Field(max_length=400)
    source_line: str = Field(max_length=600)
    source_excerpt: str | None = Field(default=None, max_length=2000)


class SessionIn(BaseModel):
    plan_id: str | None = Field(default=None, max_length=64)
    points: list[KeyPointIn] | None = Field(default=None, max_length=8)
    plan_text: str | None = Field(default=None, max_length=MAX_PLAN_CHARS)

    @model_validator(mode="after")
    def _one(self):
        if not self.plan_id and not self.points:
            raise ValueError("Give plan_id or points.")
        return self


class TurnIn(BaseModel):
    text: str = Field(max_length=2000)

    @field_validator("text")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Say or type something first.")
        return v


class TtsIn(BaseModel):
    message_id: str = Field(min_length=1, max_length=16)


def _points_for_plan(plan: dict, llm) -> ExtractionResult:
    cached = None
    f = FIXTURE_DIR / f"extract_{plan['id']}.json"
    if f.exists():
        cached = ExtractionResult.model_validate(json.loads(f.read_text(encoding="utf-8")))
    res = cached or extract_points(llm, plan["text"])
    return res.model_copy(update={"points": with_excerpts(res.points, plan["text"])})


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/plans")
def plans():
    return plan_lib.list_plans()


@app.get("/api/plans/{plan_id}")
def plan(plan_id: str, llm=Depends(get_llm)):
    p = plan_lib.get_plan(plan_id)
    if not p:
        raise HTTPException(404, "Unknown plan")
    res = _points_for_plan(p, llm)
    return {**p, "points": [x.model_dump() for x in res.points], "warnings": res.warnings}


@app.post("/api/extract", dependencies=[Depends(guard.limit_extract)])
def extract(body: ExtractIn, llm=Depends(get_llm)):
    try:
        res = extract_points(llm, body.text)
        return res.model_copy(update={"points": with_excerpts(res.points, body.text)})
    except ValueError as e:
        raise HTTPException(422, str(e))
    except RuntimeError:
        raise HTTPException(502, "The model is unavailable right now. Try again.")


@app.post("/api/sessions", dependencies=[Depends(guard.limit_session_create)])
def create_session(body: SessionIn, llm=Depends(get_llm)):
    title = None
    if body.points:
        plan_text = body.plan_text
        if not plan_text:
            built_in = plan_lib.get_plan(body.plan_id) if body.plan_id else None
            if body.plan_id and not built_in:
                raise HTTPException(404, "Unknown plan")
            if not built_in:
                raise HTTPException(422, "Key points need plan_text or plan_id so they can be checked against the plan.")
            plan_text, title = built_in["text"], built_in["title"]
        res = validate_points([ExtractedPoint(**p.model_dump(exclude={"id"})) for p in body.points], plan_text)
        if res.dropped:
            raise HTTPException(422, "A key point's source line is not in the plan text, or its summary adds a number the plan does not have.")
        pts = with_excerpts(res.points, plan_text)
    else:
        p = plan_lib.get_plan(body.plan_id)
        if not p:
            raise HTTPException(404, "Unknown plan")
        pts, title = _points_for_plan(p, llm).points, p["title"]
    if not pts:
        raise HTTPException(422, "No key points to teach.")
    turn_llm = _turn_llm(llm)
    sess = Session(pts, lambda pt, q, t, h="": grade_answer(turn_llm, pt, q, t, h), Speaker(turn_llm))
    sess.plan_title = title  # type: ignore[attr-defined]
    try:
        sid = store.add(sess)
    except StoreFull as e:
        raise HTTPException(503, str(e))
    try:
        first = sess.start()
    except RuntimeError:
        raise HTTPException(502, "The model is unavailable right now. Try again.")
    return {"session_id": sid, **first.model_dump()}


def _get(sid: str) -> Session:
    s = store.get(sid)
    if s is None:
        raise HTTPException(404, "Session not found or expired")
    return s


BUSY_TURN = "Still working on your last answer."


@contextmanager
def _turn_lock(s: Session):
    """One turn at a time per session. A second turn is refused at once instead of holding a worker thread."""
    if not s.lock.acquire(blocking=False):
        raise HTTPException(409, BUSY_TURN)
    try:
        yield
    finally:
        s.lock.release()


@app.post("/api/sessions/{sid}/turn", dependencies=[Depends(guard.require_model), Depends(guard.limit_turn)])
def turn(sid: str, body: TurnIn):
    s = _get(sid)
    with _turn_lock(s):
        return s.turn(body.text)


_voice_limit = RateLimiter(limit=30, window=60)  # per session, per minute, for each of voice-turn and tts
_tts_limit = RateLimiter(limit=60, window=60)


@app.post("/api/sessions/{sid}/voice-turn", dependencies=[Depends(guard.require_model), Depends(guard.limit_turn)])
def voice_turn(sid: str, audio: UploadFile = File(...), send: bool = Form(True), voice=Depends(get_voice)):
    """Audio in, transcript out. With send=true (default) the transcript goes through the same turn() as
    typed mode. With send=false only the transcript is returned so the patient can check it first."""
    s = _get(sid)
    if not _voice_limit.allow(sid):
        raise HTTPException(429, "That is a lot of recordings. Wait a moment, or type your answer.")
    data = audio.file.read(MAX_AUDIO_BYTES + 1)  # never read more than the cap
    try:
        mime = check_audio(data, audio.content_type)
    except AudioRejected as e:
        raise HTTPException(e.status, str(e))
    try:
        transcript = voice.transcribe(data, mime)
    except RuntimeError:
        raise HTTPException(502, "Could not understand the recording right now. Try again, or type your answer.")
    if not transcript:
        raise HTTPException(422, "I did not hear anything. Hold the button while you speak, or type your answer.")
    if not send:
        return {"transcript": transcript, "sent": False}
    with _turn_lock(s):
        return {"transcript": transcript, "sent": True, **s.turn(transcript).model_dump()}


@app.post("/api/sessions/{sid}/tts", dependencies=[Depends(guard.require_model)])
def tts(sid: str, body: TtsIn, voice=Depends(get_voice)):
    """Speak one message the session produced. Takes a message id, never free text."""
    s = _get(sid)
    text = s.spoken.get(body.message_id)
    if text is None:
        raise HTTPException(404, "Unknown message")
    if not _tts_limit.allow(sid):
        raise HTTPException(429, "Too many voice requests. Wait a moment.")
    try:
        wav = voice.speak(text)
    except RuntimeError:
        raise HTTPException(502, "The voice is unavailable right now. The text is still on screen.")
    return Response(wav, media_type="audio/wav", headers={"Cache-Control": "private, max-age=600"})


@app.get("/api/sessions/{sid}/report")
def report(sid: str):
    s = _get(sid)
    return build_report(s, getattr(s, "plan_title", None))


@app.get("/api/eval")
def evaluation():
    if not EVAL_RESULTS.exists():
        raise HTTPException(404, "No evaluation results")
    return JSONResponse(json.loads(EVAL_RESULTS.read_text(encoding="utf-8")))


@app.get("/api/sample-session")
def sample_session():
    f = FIXTURE_DIR / "sample_session.json"
    if not f.exists():
        raise HTTPException(404, "No sample session recorded")
    return JSONResponse(json.loads(f.read_text(encoding="utf-8")))


class SPAFiles(StaticFiles):
    """Static files that fall back to index.html so client routes survive a reload."""

    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as e:
            if e.status_code == 404 and not scope["path"].startswith("/api/"):
                return await super().get_response("index.html", scope)
            raise


if DIST.exists():
    app.mount("/", SPAFiles(directory=DIST, html=True), name="static")
else:
    @app.get("/")
    def root():
        return {"app": "Say It Back", "status": "ok", "docs": "/docs"}
