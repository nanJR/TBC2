# TBC² — TB Care Coordinator

TBC² follows a person from a cough at the pharmacy counter to the end of TB treatment.
A **counter portal** lets a pharmacist or local practitioner screen someone (ABHA history,
symptoms, a cough recording) and forward them, by hand, to an ASHA. The **ASHA portal**
follows each case through the mobile X-ray van, a combined risk score and the NAAT to
treatment, then tracks daily doses, IsoScreen urine tests and the risk of stopping treatment.
The demo is set in rural Chamarajanagar (Hanur taluk), Karnataka.

> **Prototype for learning only. Not for clinical use.**
> Public research datasets and synthetic patients (`SYN-xxxxx`) only. No real patient data,
> and no connection to Ni-kshay or any ASHA system.

A project by **The MedMinds** (RV College of Engineering, Experiential Learning 2026).
Live demo: https://tbc-2.vercel.app · What changed for Phase III: [`docs/phase3-changes.md`](docs/phase3-changes.md)

## How it works

1. **Counter check** (`POST /screen`): age, sex, symptoms, history (optionally fetched from a
   simulated ABHA record, with consent) and a cough recording. Programme rules decide the next
   step: symptoms always mean a NAAT. The cough model can only add an X-ray, never a NAAT.
2. **Forward to an ASHA**: the practitioner's decision, with the person's consent to be contacted.
3. **ASHA case steps**, in order: contact → sputum → book the X-ray van → upload the X-ray
   (score + Grad-CAM heatmap, shown once, never saved) or record the van's own reading →
   **combined score by late fusion** (sets priority only) → NAAT → start treatment.
4. **On treatment**: daily dose log, IsoScreen spot checks, and a weekly **dropout risk** from an
   XGBoost model with the top reasons.
5. **TBC² suggestions**: a LangGraph agent drafts next steps (call, visit, IsoScreen, side-effect
   review). Every draft is `pending`; nothing happens until a person approves it.
6. **Karnataka blind-spot map**: districts that notify fewer TB cases per person than the state.

## Models and honest numbers

| Model | Data | Result | Used for |
| --- | --- | --- | --- |
| X-ray v2 (DenseNet-121, fine-tuned) | JU-TB + TBX11K | AUROC 0.99 same source; **0.69 Shenzhen, 0.76 Montgomery** (hospitals it never saw) | Adds a NAAT referral; heatmap |
| Cough v1 (logistic regression) | Kaggle TB cough set | Clinic-only AUROC 0.67 (CI 0.56–0.77) | Can only suggest an X-ray |
| Counter S2 (cough + clinical) | CODA TB, 7 countries | Test AUROC 0.79 (0.78 without the cough) | Trained, not yet in the app |
| Outcome model (XGBoost) | 50,000 synthetic patients | AUROC 0.68 on our own synthetic rule | Ranking whom to follow up (pipeline demo only) |

No model meets the WHO triage target on outside data, so the rules stay in charge and a NAAT
always confirms TB. Full numbers, confidence intervals and caveats: [`data/README.md`](data/README.md).

## Repo layout

| Folder | What lives there | Stack |
| --- | --- | --- |
| [`apps/web`](apps/web) | Counter portal, ASHA portal, login | Next.js 16, React 19, TypeScript, Tailwind v4, shadcn/ui |
| [`services/api`](services/api) | REST API, model serving, agent, Supabase sync | FastAPI, Pydantic, ONNX Runtime, LangGraph |
| [`ml`](ml) | Training: `cxr/`, `cough/`, `dropout/`, `export/` (to ONNX) | PyTorch, librosa, XGBoost, scikit-learn |
| [`data`](data) | Dataset notes, synthetic patient generator, blind-spot map builder | Python (stdlib) |
| [`supabase`](supabase) | Database schema, row-level security and grants | Postgres |
| [`demo-kit`](demo-kit) | Test files, scenarios and the printable demo guide | |
| [`agent`](agent) | Pointer to the agent in `services/api/app/agent/` | LangGraph |
| [`docs`](docs) | Phase notes, integrations, runbooks | |
| `sim` | District simulation (planned, empty) | Mesa |

## Run it locally

You need **Node.js 20+**, **Python 3.12+** and **[uv](https://docs.astral.sh/uv/)**.

```bash
./scripts/dev.sh                          # both servers: http://localhost:3000, API on :8000
API_PORT=8100 WEB_PORT=3100 ./scripts/dev.sh   # if those ports are taken
```

Or separately:

```bash
cd services/api && uv sync && uv run fastapi dev app/main.py   # API docs: http://localhost:8000/docs
cd apps/web && npm install && npm run dev                       # http://localhost:3000
```

Without Supabase keys everything runs in memory with no login (how tests and CI run). With
them, data is saved in Supabase (Mumbai) and login is required; see the `.env.example` files.
Model files are not in git: without them the scores are simply left empty. See
[`services/api/README.md`](services/api/README.md) for where they come from.

`./scripts/tmux-dev.sh` opens a tmux session `TBC2` with Claude Code, the servers and lazygit.
Under WSL, clone into the Linux filesystem (`~/code/TBC2`), not `/mnt/c`.

### Checks (the same as CI)

```bash
cd services/api && uv run ruff check . && uv run ruff format --check . && uv run pytest
cd apps/web && npm run lint && npm run build
```

## Deployment

Website on Vercel; API as a Docker image on Render (`render.yaml`), which downloads the models
from a private Hugging Face repo at start-up (`MODEL_REPO`, `HF_TOKEN`); database on Supabase.
The free API sleeps after 15 idle minutes: open the site a few minutes before a demo.

## What's next

S2 counter model in the app, X-ray training on more hospitals, Kannada wording, offline mode
for ASHAs, and a nutrition-payment check. Ranked list with evidence: [`docs/integrations.md`](docs/integrations.md).

## Team rules

- **Never commit secrets, datasets or model weights.** Check `git status` before every commit.
- Keys go in a local `.env` (copy `.env.example`).
- Synthetic or public data only. Nothing is sent without a person's approval.
- Small commits with a message that says what changed. Plain-language comments for teammates.

## Credits

Datasets: JU-TB (CC BY 4.0), TBX11K, the Kaggle TB cough set (TBscreen + Coswara, CC BY 4.0),
CODA TB, Shenzhen and Montgomery (U.S. NLM, Jaeger et al. 2014). Map data: India TB Report 2019
via hssling/india-tb-priority-tool (CC BY 4.0), Census 2011, guneetnarula/indian-district-boundaries
(MIT). Every source and licence: [`data/README.md`](data/README.md).
