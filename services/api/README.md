# TBC² API (FastAPI)

```bash
uv sync                          # install Python packages into .venv
uv run fastapi dev app/main.py   # start the server on http://localhost:8000
uv run pytest                    # run the tests (in memory, no login)
uv run ruff check . && uv run ruff format --check .
```

Open http://localhost:8000/docs to see and try every endpoint.

## Endpoints

| Router (`app/routers/`) | Endpoints | Who |
| --- | --- | --- |
| `screen.py` | `POST /screen`: the counter check (answers + WAV cough, optional X-ray) | practitioner |
| `counter.py` | `POST /abha/lookup` (simulated, consent first), `/screenings`, `POST /screenings/{id}/forward\|dismiss` | practitioner |
| `cases.py` | `/cases?sort=priority`, `/van-slots`, `/overview`, and the case steps `contact → sputum → schedule → xray \| van-reading → combine → naat → start-treatment` (+ `close`) | ASHA |
| `patients.py` | `/districts`, `/patients`, `/risk/weekly`, `POST /patients/{id}/doses`, `/isoscreen` | ASHA |
| `actions.py` | `/actions`, `POST /actions/{id}/approve\|reject`, `POST /actions/draft?district=` (runs the agent) | ASHA |
| `meta.py` | `/me`, plus `/health` and `/status` in `main.py` | anyone signed in |

Coordinators can use both portals. Every step refuses with 409 when a case isn't at that step,
and a decision (forward, dismiss, approve, reject) can be made only once.

## Folders

- `app/main.py`: CORS, upload limits, routers and role checks
- `app/routers/`: one file per group of endpoints (above)
- `app/inference/`: everything that turns inputs into scores
  - `image.py`, `audio.py`: preparing X-rays and coughs (training imports the same code)
  - `registry.py`: loads `MODEL_DIR/{xray,cough}/model.onnx` + `model.json`
  - `scoring.py`: `score_cough` (up to 5 coughs, averaged), `score_xray` (+ Grad-CAM heatmap)
  - `referral.py`: the programme rules (`decide()`); symptoms always mean NAAT
  - `fusion.py`: late fusion with capped likelihood ratios; sets priority only
  - `calibration.py`, `dropout.py`, `trees.py`: Platt calibration and the outcome model
- `app/agent/graph.py`: the TBC² agent (LangGraph: gather → triage → draft → guard → save)
- `app/integrations/abha.py`: ABHA lookups behind an interface (simulated only)
- `app/mock_data.py`: every in-memory store and the seeded demo data
- `app/db.py`, `app/auth.py`: optional Supabase sync and login
- `tests/`: pytest; `conftest.py` makes tiny fake ONNX models and resets the stores

## Settings (`.env`, see `.env.example`)

| Name | What |
| --- | --- |
| `MODEL_DIR` | Where the model files are (default `models`) |
| `FRONTEND_ORIGIN` | The website's address(es), comma-separated, for CORS |
| `ABHA_HASH_KEY` | Secret for hashing ABHA numbers |
| `SUPABASE_URL`, `SUPABASE_SECRET_KEY` | Turn on the database and login (server-only key) |
| `REQUIRE_LOGIN` | Default true when Supabase is on |
| `FUSION_PRIOR` | Chance of TB before any test, for fusion (placeholder 0.10) |

## Models

Git never holds the model files. Locally, `ml/export/` writes them into `models/`
(`export_cxr_v2.py`, `export_cough.py`, `export_dropout.py`). The deployed API downloads them
from a private Hugging Face repo at start-up (`scripts/fetch_models.py`, `MODEL_REPO`, `HF_TOKEN`).
A missing model just leaves its score empty. Every score carries `is_mock`.

Demo accounts (when Supabase is on): `uv run python scripts/create_demo_users.py`
(passwords live only in `.env`).
