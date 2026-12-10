# Say It Back

A voice helper that checks whether a patient can actually **use** their care plan after a hospital visit, then tells the nurse exactly which parts did not land.

> "Yes, I understand" is not proof.

**Live app:** https://say-it-back-508139759160.us-central1.run.app · Everything in it uses made up (synthetic) patients and plans.

![Care team report](docs/screenshots/report-sample-1440.png)

## The problem

People leave hospital with new medicines and warning signs to watch for, and they nod along. Later they take two pills to catch up on a missed dose, or keep taking ibuprofen with a blood thinner. Even plain language rewrites of discharge letters left about a quarter of key facts unrecognised in a 2026 randomised study ([JMIR](https://www.jmir.org/2026/1/e81243)). Nurses know the fix, called teach back (ask the patient to explain it in their own words), but they rarely have the time.

## How it works

```mermaid
flowchart LR
  A[Care plan] --> B[Key points with their source line]
  B --> C[Nurse checks the points]
  C --> D[Patient talks or types with Say It Back]
  D --> E[Understanding map fills in live]
  E --> F[Report for the care team]
```

For every point the helper explains it, asks the patient to say it back, then for the important ones asks **"what would you do if..."**. If the answer is shaky it gives one hint, then one fresh explanation, then marks it for the nurse.

```mermaid
flowchart TD
  S[Explain the point] --> Q[Say it back in your own words]
  Q -->|just repeated my words| A[What would you do if...]
  Q -->|right| A
  A -->|right| L[Mark how much help it took]
  A -->|not yet| H[One hint, then one new explanation]
  H --> L
```

## What makes it different

* **Repeating is not understanding.** Every critical point ends with a real life "what would you do if" question, so a patient who only repeats the words still has to show they can use them. A check in plain code flags word for word echoes, and the grader also flags answers that only reword the helper's sentence, unless the patient speaks in their own voice ("I call the clinic").
* **A ladder, not pass or fail.** Each point ends as said unprompted, said after a hint, said after re teaching, or not yet. The nurse sees how hard each one was, with the patient's own words as proof.
* **It shows its own mistakes.** An Evaluation page publishes how often the grader gets it wrong, next to a simple baseline.
* **The voice cannot improvise.** It only speaks lines our code produced and checked. Every dose, time and date it says is matched against the original plan line first.

Related work: Homeward (lablab.ai AMD Developer Hackathon; its project page has since been taken down) also did voice teach back with nurse escalation, and other hackathon teams have built discharge teach back helpers too. Say It Back adds the "what would you do" test, the parrot check, the four step ladder and a published error rate.

## How well the grader works

We wrote 180 patient replies across 30 plan points (150 English, 30 Hindi and Hinglish), labelled each one **before** running any grader, and compared three systems. Full method and every reply: the in app Evaluation page and [eval/](eval/).

| | Say It Back | Grader on its own | One line baseline |
|---|---|---|---|
| Agreement with labels | **96.7%** | 82.2% | 76.7% |
| Cohen's kappa | **0.91** | 0.61 | 0.53 |
| Word for word echoes caught | **30 of 30** | 0 of 30 | 2 of 30 |
| Correct answers let through | 40 of 45 | 44 of 45 | 45 of 45 |
| Wrong or dangerous answers on critical points marked as understood | 0 of 57 | 0 of 57 | 0 of 57 |

The Say It Back column is the live app, with the newer echo check described below (the first run without it scored 97.8%, kappa 0.94, 42 of 45 correct answers let through).

Honest reading: none of the three systems passed a dangerous answer, so safety on its own does not separate them. Say It Back wins on catching vague and parroted answers. The parrot rule was changed once after the first run; the new rule was then checked on 30 separate replies written beforehand (30 of 30 right). The labels were written by an AI (Claude), not a clinician.

**Harder test (added after a judge said the echoes were too easy).** 70 newer replies, also written and labelled by an AI before grading: 40 echoes with the helper's sentence reworded, and 30 tricky ones (hedged, incomplete, wrong numbers, half right, typos). Reworded echoes caught: Say It Back 1 of 40, grader alone 0 of 40, baseline 0 of 40. So the parrot rule only catches near copies. Tricky replies judged right: 30 of 30 for Say It Back and for the grader alone, 27 of 30 for the baseline. We did not change the rule to fit this set. Run to run, a second pass over the first 180 replies changed 2 grader verdicts and no pass or fail decisions.

**Newer echo check (10 Dec).** We added the grader's "only restates the helper" flag, plus a rule that an answer in the patient's own voice is never flagged on that alone. Before running it, we froze 60 new AI written replies (30 reworded echoes, 30 real answers in the patient's own words) and ran them exactly once. Reworded echoes caught went from 0 of 30 to 29 of 30, with 0 of 30 real answers wrongly flagged. On the harder test it went from 1 of 40 to 31 of 40. The cost: on the first 180 replies, real answers wrongly flagged rose from 2 of 45 to 4 of 45. Wrong passes did not rise on any set. The own voice rule was added after the harder test run and before the single run on the new replies.

## AI inside

| Model (Google Vertex AI) | Job |
|---|---|
| Gemini 3.5 Flash | Pulls key points out of a plan, grades each answer against one point (with a quote from the patient as evidence), writes the helper's lines |
| Gemini 3.5 Transcribe | Turns the patient's speech into text, which they can check and fix before it is graded |
| Gemini 3.8 Flash TTS | Speaks the helper's lines in a calm voice |

Plain code (no AI) decides what happens next, checks every dose, time, date and frequency against the plan, catches parroting and handles emergencies with a fixed message.

## Safety and limits

* Speaks only from the plan, and shows the plan line under every statement. Questions outside the plan get "please ask your care team" and are listed in the report.
* If the patient says they have an emergency symptom right now, a fixed message tells them to call emergency services and the session stops.
* When the grader is unsure it marks "not yet", never "understood". The report is a prompt for a nurse conversation, not a sign off.
* Synthetic data only. Nothing is saved to disk, the server forgets a session after 30 idle minutes, and there are no accounts. Answers go to Vertex AI for grading.
* Limits: replies in the evaluation are written, not spoken; speech recognition was not tested on older or impaired voices; one repeat run of the grader; small sample. Not a medical device.

More: [security review](docs/SECURITY_REVIEW.md) · [design notes](docs/DESIGN.md) · [test log](docs/TEST_LOG.md)

## Screens

| Landing | Live session | Evaluation |
|---|---|---|
| ![Landing](docs/screenshots/landing-1440.png) | ![Session](docs/screenshots/session-voice-1440.png) | ![Evaluation](docs/screenshots/evaluation-1440.png) |

## Run it yourself

You need Python 3.12, Node 22 and a Google Cloud project with Vertex AI turned on.

1. `gcloud auth application-default login`
2. `cd frontend && npm install && npm run build`
3. `cd ../backend && python -m venv .venv && .venv\Scripts\activate && pip install -r requirements.txt`
4. `set GOOGLE_CLOUD_PROJECT=your-project` (or `export` on Mac and Linux)
5. `uvicorn app.main:app --port 8080`, then open http://localhost:8080

Tests: `pytest -q` (no network) or `pytest -q --live` (calls the real models).

To put it on Cloud Run: `gcloud run deploy say-it-back --source . --region us-central1 --allow-unauthenticated --max-instances 1 --set-env-vars ENV=prod,GOOGLE_CLOUD_PROJECT=your-project`. The app limits requests per visitor, caps the length of every field and pauses itself after a set number of model calls per hour and per day. One instance keeps those limits exact. Set a billing budget as well.

Built for SLAY HACKS 2026.
