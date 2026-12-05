# Phase II → Phase III: what changed

Phase II evaluation: 23 Nov 2026. Phase III: 11 Dec 2026. Everything here is in `main`;
numbers and sources are in `data/README.md`. Still a prototype for learning, not for clinical use.

## At a glance

| Area | Phase II (23 Nov) | Phase III (11 Dec) |
| --- | --- | --- |
| X-ray model | v1: frozen EfficientNet-B0 + logistic regression, JU-TB only | v2 (X4): DenseNet-121 pretrained on X-rays, fine-tuned on JU-TB + TBX11K on a GPU, Platt-calibrated |
| X-ray results | JU-TB 0.989; outside test "pending" (slide had blanks) | JU-TB 0.99; **Shenzhen 0.69 (n = 662), Montgomery 0.76 (n = 138)**; shuffled-label check 0.48 |
| Heatmap | computed, not shown | Grad-CAM shown in the ASHA case drawer once after an upload, never saved |
| Cough scoring | loudest 1 second of the recording | up to 5 separate coughs, scored and averaged (per person, like training) |
| Counter model (cough + clinical) | planned | **trained** on CODA TB: S2 test AUROC 0.79, but 0.78 without the cough; not yet in the app |
| Combined score | the higher of the two scores (a rule) | **late fusion**: prior × capped likelihood ratios; sets priority only, shows its sums |
| Dropout model | rule points on 5,000 synthetic patients | **XGBoost** on 50,000 synthetic patients, served in plain Python with per-split reasons |
| Dropout results | blanks on slide 10 | AUROC 0.68; 41% of bad outcomes in the top 20% vs 34% for the missed-dose rule; logistic regression ties (synthetic labels) |
| TBC² suggestions | fixed rules, drafted once at start-up | **LangGraph agent** (gather → triage → draft → guard → save), "Ask TBC² for New Suggestions" button, always pending |
| District view | planned "blind-spot map" | **Karnataka map**: 2018 notifications vs the state rate per district; Chamarajanagar at 70% |
| ABHA lookup | simulated, inline | simulated, behind an `AbhaProvider` interface (ready for an ABDM sandbox provider) |
| Demo kit | v1 X-ray scores; 6 JU-TB X-rays | v2 scores; 4 Shenzhen X-rays showing a false alarm and a miss; scenarios J (agent, map) and K (honest failure) |
| Hosting | v1 models on the private HF model repo | v2 X-ray + outcome model uploaded (5 Dec); the live API downloads them at start |
| Tests | 25 API tests | 68 API tests (fusion, agent, cough windows, ABHA consent before any provider) |

## Promised on Phase II slide 11, and where it stands

| Promise | Status |
| --- | --- |
| Fine-tuned X-ray model + outside test (Shenzhen, Montgomery) | Done (v2 X4) |
| Cough CNN + symptom score; calibrate both | Trained on CODA (C4 cough CNN, S2 cough + clinical); X-ray calibrated; **S2 not in the app** (needs the export from the training PC) |
| Late fusion | Done in the app, with the v1 cough model standing in for S2 |
| 10,000 simulated patients | 50,000 |
| Dropout model with SHAP vs the 3/7 rule | Done (the data keeps only missed-dose counts, so "≥ 3 missed in 4 weeks" stands in for the ladder) |
| Agent drafts actions a health worker approves | Done (rule-based wording, no LLM key needed) |
| Connect models to the counter and dashboard | Done |
| Karnataka blind-spot map (notified ÷ expected, + travel time) | Done without travel time (raster too large for the laptop) |
| EL report, poster, IEEE paper draft | Not code: the team's to write; this file and `data/README.md` hold the numbers |

## Honest limits to say out loud

- The X-ray model doesn't generalise yet: 0.69 on Shenzhen, where it flags most healthy X-rays.
  No outside set meets the WHO triage target (90% sensitivity, 70% specificity).
- The cough sound adds little beyond symptoms and measurements (CODA: 0.79 vs 0.78).
- Fusion assumes the cough and X-ray are independent; its prior (10%) and the van-reading
  likelihood ratios are placeholders to cite before quoting.
- Dropout numbers are on synthetic patients with labels from our own rule: they show the
  pipeline works, not real-world accuracy.
- The blind-spot map uses 2018 notifications over 2011 population; a low ratio can mean missed
  TB or less TB.
- Already-seeded cases in the Supabase database keep their old "higher score" combined number
  until combined again or reseeded.
