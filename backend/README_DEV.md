# Say It Back: backend dev notes

Python 3.12, FastAPI, Gemini on Vertex AI (Application Default Credentials only, no API keys).

## Run
```
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows; use source .venv/bin/activate elsewhere
pip install -r requirements.txt
gcloud auth application-default login   # once
uvicorn app.main:app --reload --port 8080
```
If `frontend/dist` exists it is served at `/`; otherwise `/` returns a small JSON status. API docs at `/docs`.

Env (all optional): `GOOGLE_CLOUD_PROJECT` (default: the project from `gcloud auth application-default login`), `GEMINI_TEXT_MODEL` (default gemini-3.5-flash). Location is `global`.

## Test
```
pytest -q            # unit tests, fakes only, no network
pytest -q --live     # also calls the real model (extract, grade, speaker smoke tests)
```

## Layout
- `app/checks.py` parrot score and number check (pure code)
- `app/safety.py` fixed emergency and "ask your care team" text, emergency phrase check
- `app/extract.py` plan text to key points; every source line verified against the text
- `app/grader.py` per-answer structured grader, pass rule, naive baseline grader
- `app/speaker.py` agent wording from Gemini, number-checked, template fallback
- `app/session.py` the teaching loop state machine (UI-agnostic: call `start()` and `turn(text)`)
- `app/report.py` care-team report; `app/store.py` in-memory sessions (30 min TTL, cap 200)
- `app/fixtures/` cached extraction for the 6 plans and `sample_session.json` (recorded with `scripts/record_sample.py`)
- `scripts/gen_fixtures.py` regenerates the extraction fixtures with the real model

## API
`GET /api/plans`, `GET /api/plans/{id}`, `POST /api/extract {text}`, `POST /api/sessions {plan_id | points, plan_text?}`,
`POST /api/sessions/{id}/turn {text}`, `GET /api/sessions/{id}/report`, `GET /api/sample-session`.
Nothing is written to disk. All data is synthetic.
