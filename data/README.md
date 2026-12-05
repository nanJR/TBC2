# Data

**No dataset files go into git.** They are large, and even open-licence data
must not be re-uploaded from this repo. Each dataset lives in `data/raw/` on
your own machine (git ignores that folder):

```
data/raw/
├── Cough_Audio/   # cough model
└── CXR/           # chest X-ray model
```

On WSL, keep them inside the Linux filesystem (`~/code/TBC2/data/raw`), not
under `/mnt/c`, which is far too slow for tens of thousands of files. From
Windows Explorer the folder is `\\wsl.localhost\Ubuntu-24.04\home\panni\code\TBC2\data\raw`.

| Dataset | Used for | Where to get it | Notes |
| --- | --- | --- | --- |
| [Tuberculosis Cough Acoustics Curated Dataset](https://www.kaggle.com/datasets/elffff/tuberculosis-cough-acoustics-curated-dataset) → `Cough_Audio/` | Cough model | Kaggle | 1,267 WAV clips from 198 people, plus CWT scalogram PNGs and `metadata_kaggle.csv`. TB coughs (GeneXpert/culture confirmed) and clinic non-TB coughs come from TBscreen (`PID_*` files); extra healthy coughs come from Coswara (`COSWARA_*`). CC BY 4.0 |
| [JU-TBv1](https://data.mendeley.com/datasets/g46k8s49hj/3) → `CXR/` | X-ray model | Mendeley Data, DOI 10.17632/g46k8s49hj.3 | 55,336 JPG chest X-rays, TB vs Normal (about 42% TB). Jadavpur University. CC BY 4.0, cite Ghosh and Singh |
| CODA TB → `CODA_TB/` (used on a friend's GPU PC, not stored here) | v2 cough and counter models | CODA TB DREAM Challenge, registration required | 1,105 patients with clinical data; solicited coughs from 1,082 patients (9,772 files, 0.43 GB); longitudinal coughs from 565 patients (714,922 files, 31.6 GB, training only). Check the data terms before use. See `docs/cough-training-runbook.md` |
| [TBX11K](https://www.kaggle.com/datasets/usmanshams/tbx-11) (used on the GPU PC only) | v2 X-ray model, extra training images | Kaggle | 11,200 chest X-rays incl. TB. Cite Liu et al., CVPR 2020 |
| Shenzhen and Montgomery (NLM) → `CXR_external/` | Outside X-ray test only, never trained on | NLM | Cite Jaeger et al. 2014. Only 40 Shenzhen images are kept on this laptop |
| Synthetic patients | Dropout model, dashboard | `data/synthetic/` generator | Built from India TB Report statistics |

All patients in this project are either from these public research datasets
or fully synthetic. Never add real patient records.

## Folder layout

Both datasets come already split. Use these splits as they are.

| Folder | train | val | test |
| --- | --- | --- | --- |
| `Cough_Audio/audio_wav/<split>/{Healthy,TB}/*.wav` | 839 clips / 137 people | 229 / 30 | 199 / 31 |
| `CXR/<split>/{Normal,tb}/*.jpg` | 47,035 | 5,533 | 2,768 |

**JU-TB has exact duplicate images**, some across splits (103 test and 229
val images also sit in train). `ml/cxr/find_duplicates.py` writes
`ml/cxr/exclude.txt` (1,361 files), and training and evaluation skip
everything in it. Nothing in `data/raw` is deleted. Cleaned X-ray sizes:

| Split | TB | Normal | Total |
| --- | --- | --- | --- |
| train | 19,003 | 27,014 | 46,017 |
| val | 2,160 | 3,139 | 5,299 |
| test | 1,083 | 1,576 | 2,659 |

Near-duplicates (same X-ray, resized or re-saved) were checked with a perceptual
hash in v2, but the check doesn't work for chest X-rays (see "v2 results" below).

**Since 5 Dec 2026 the raw JU-TB and Kaggle cough files are deleted from the dev
laptop** to save disk space. Download them again before running `ml/cxr` or `ml/cough`.

`Cough_Audio/cwt_scalograms/` has the same splits as images. In `train` only,
each clip appears twice, as `_clean` and `_noisy` (added noise for training).

## Watch out for

- **Don't reshuffle the cough clips.** One person has many clips, and the
  provided splits keep each person in one split only (checked). Mixing clips
  at random would put the same person in train and test and inflate the score.
- **Evaluate on clean audio.** The `_noisy` scalograms are only for training.
- **Recording source can leak the label.** Coswara coughs were recorded at
  home on people's phones, and they are all labelled Healthy. A model can
  learn "home recording = healthy" instead of TB. Also report results on the
  TBscreen clips alone (`PID_*`, or `source_dataset` in `metadata_kaggle.csv`).
- **The cough test set is small** (31 people), so report confidence intervals.
- **JU-TB doesn't say where its images came from**, so its test score may be
  higher than real-world performance.
- **No person has both a cough and an X-ray.** The two models are trained
  separately and their scores are combined by a simple rule (the higher of the
  two, each rescaled so its threshold is 0.5) in `services/api/app/routers/cases.py`.

## X-ray model results (22 Nov 2026)

EfficientNet-B0 as a fixed feature extractor plus logistic regression, threshold
0.7536, scored through the same code `/screen` uses. 95% CIs by bootstrap.

| Test set | Images (TB) | Sensitivity | Specificity | AUROC (95% CI) |
| --- | --- | --- | --- | --- |
| JU-TB test, deduplicated | 2,659 (1,083) | 90.4% | 98.5% | 0.989 (0.986–0.992) |
| JU-TB, grey images only | 2,453 (877) | 88.1% | 98.5% | 0.987 (0.982–0.990) |
| JU-TB, 640×640 only | 2,127 (894) | 89.0% | 98.6% | 0.987 (0.982–0.991) |
| **Shenzhen** (NLM, outside test) | 40 (20) | 45% | 90% | **0.78** (0.61–0.92) |
| **Montgomery** (NLM, outside test) | 117 (37) | 78% | 47.5% | **0.67** (0.57–0.77) |

- Removing the tint and size shortcuts barely changes the JU-TB score, so the
  model does read the lungs. But on X-rays from other hospitals it is far
  weaker, and one threshold doesn't transfer (Shenzhen misses TB, Montgomery
  over-calls). Padding images to a square instead of centre-cropping made the
  outside results worse, so this is domain shift, not a preprocessing bug.
- Shenzhen is a 40-image sample (wide CI); 21 of 138 Montgomery images were not
  downloaded. Both live in `data/raw/CXR_external/` (git-ignored). Cite Jaeger
  et al. 2014 (NLM).
- Say it this way: "95% accuracy on a deduplicated same-source test; outside
  test AUROC 0.67–0.78, so the next step is fine-tuning on mixed sources."
- Demo images (grey, 640×640, all scored correctly): TB `tb5494`, `tb184`,
  `tb18989`; Normal `normal4104`, `normal25087`, `normal25333`. Copies are in
  `data/raw/demo/` (git-ignored).

## v2 results (friend's RTX 5070, early Dec 2026)

Trained in `TBC2_training_v2.ipynb` (kept outside the repo). The full numbers are in
`ml/checkpoints/v2/results_v2.json` (git-ignored). 95% CIs by bootstrap. Thresholds were
chosen on development data for 90% sensitivity, never on test.

### X-ray

torchxrayvision DenseNet-121 (pretrained on chest X-rays), fine-tuned end to end.

| Run | Trained on | JU-TB test AUROC | Shenzhen AUROC (n=662) | Montgomery AUROC (n=138) |
| --- | --- | --- | --- | --- |
| X2 | JU-TB | 0.992 | 0.64 (0.60–0.68) | 0.75 (0.66–0.84) |
| **X4 (chosen)** | JU-TB + TBX11K | **0.993** (0.989–0.996) | **0.69** (0.65–0.72) | **0.76** (0.66–0.84) |
| X5 | JU-TB + TBX11K + Shenzhen | | | 0.81 (0.73–0.89) |
| X6 | JU-TB + TBX11K + Montgomery | | 0.68 (0.64–0.72) | |
| X7 (labels shuffled, sanity check) | JU-TB + TBX11K | 0.48 | | |

- At X4's own threshold (0.8697): JU-TB test sensitivity 87.5%, specificity 99.0%;
  Shenzhen 91.1% / **21.8%**; Montgomery 65.5% / 77.5%. Specificity at 90% sensitivity
  on Shenzhen is 24%, below the 40% WHO asked of CAD products. **No outside set meets the
  WHO triage target.**
- X5 and X6 are "leave one hospital out" runs: adding Shenzhen to training helps on
  Montgomery (0.76 → 0.81), but adding Montgomery doesn't help on Shenzhen.
- The JU-TB test here is 1,371 images, not 2,659: v2 also dropped near-copies of training images.
- The shuffled-label run scores 0.48, as it should, so nothing leaks through the pipeline.
- Grad-CAM: the share of the heatmap that falls on the image border (not the lungs) is
  16–27% for correct and false-positive calls but 26–46% for missed TB, so when it misses,
  it is often looking in the wrong place.
- Say it this way: "0.99 on the same source, 0.69–0.76 on hospitals it never saw.
  Better than v1 on Montgomery (0.67 → 0.76) but it still doesn't generalise."

**The perceptual-hash near-duplicate check is unreliable.** At a distance of 4 bits or
less it says 47% of JU-TB val and 48% of test images match a training image, but it also
says 57% of Shenzhen and 63% of Montgomery images match, and those come from other
hospitals. Chest X-rays all look alike to a 64-bit hash, so don't quote the JU-TB figure as leakage.

### Counter screen (CODA TB, 7 countries, not India)

People, not clips: development 920 people (247 TB, 5-fold CV), test 162 (44 TB).

| Model | Inputs | Dev CV AUROC | Test AUROC (95% CI) | Test sens / spec |
| --- | --- | --- | --- | --- |
| C4 cough only | 5-fold EfficientNet-B0 on log-mel, mean per person | 0.68 | 0.66 (0.57–0.75) | 97.7% / 10.2% |
| K questions | 9 questions + age, sex (random forest) | 0.74 | 0.76 (0.68–0.84) | 93.2% / 33.9% |
| K clinical v2 | questions + height, weight, pulse, temperature, BMI | 0.82 | 0.78 (0.70–0.86) | 77.3% / 56.8% |
| S1 | cough score + questions (logistic regression) | 0.75 | 0.77 (0.68–0.85) | 90.9% / 36.4% |
| **S2** | cough score + clinical v2 (logistic regression) | 0.81 | **0.79** (0.71–0.87) | 84.1% / 53.4% |
| C5 (labels shuffled) | cough | | 0.43 | |

- **The cough sound adds little.** S2 (0.79) is close to clinical v2 without any cough
  (0.78). Weight, pulse, cough duration and fever carry most of the signal.
- None meets the WHO triage target (90% / 70%) on test. Treat the counter score as a
  way to set priority, never to rule TB out. Symptoms always go to NAAT.
- 162 people is small: the CIs are about ±0.08.

### Late fusion

`posterior odds = prior odds × LR(counter) × LR(X-ray)`, each likelihood ratio capped to
0.2–10 and worked out against the base rates in development data (counter 26.9% TB,
X-ray 33.9%). Priority: high ≥ 30%, medium ≥ 10%. This assumes the two tests are
independent given TB status, which nobody has checked, because no dataset has both
a cough and an X-ray from the same person.

**What the app serves since 5 Dec** (`services/api/app/inference/fusion.py`): S2 isn't in the app yet,
so the counter side is the v1 cough model, with its LR capped much tighter (0.5–2) because its clinic-only
AUROC is 0.67 and it has no calibration (its own threshold counts as LR 1). The X-ray LR uses X4's Platt
probability against the TB share of its test set (33.3%; `model.json` has no `base_rate`, and 33.9% from
development would barely change it). A van reading without an image uses a placeholder LR (abnormal 3.5,
normal 0.2). The prior is a placeholder 10% (`fusion_prior`). Fusion sets priority only; `decide()` still
sets the next step.

## Synthetic outcome model (5 Dec 2026)

`ml/dropout/train.py` on 50,000 synthetic patients (India rates: 3.6% died, 2.1% lost to
follow-up, 1.9% failed). XGBoost, test set 7,500 patients:

| Model | Test AUROC | Share of bad outcomes in the top 10% of scores |
| --- | --- | --- |
| Day 1 (start of treatment) | 0.65 | |
| Weekly (adds missed doses, days on treatment) | 0.68 | 27% |

**This only shows that the pipeline works.** The outcomes come from our own rule in
`generate_patients.py`, so the model is learning that rule back. Never quote these as
real-world accuracy.

Compared with simpler ways to pick whom to follow up (`ml/dropout/compare_baselines.py`, same
test set of 7,500 patients, 594 bad outcomes):

| Ranking | Test AUROC | Bad outcomes caught in the top 20% of the list |
| --- | --- | --- |
| XGBoost, weekly model | 0.68 | 41% |
| Logistic regression, same features | 0.68 | 40% |
| Missed-dose rule (rank by doses missed in 4 weeks) | 0.59 | 34% |

Flagging everyone with ≥ 3 missed doses in 4 weeks flags 12% of patients and catches 24% of bad
outcomes. (The synthetic data keeps only the count of missed doses, not their order, so the real
"3 days in a row → call, 7 → visit" ladder can't be replayed exactly.) XGBoost doesn't beat logistic
regression because the synthetic outcomes come from our own, mostly additive rule. Features that move
the score most (mean |SHAP|): doses missed, underweight, previously treated, side effects, age.

## Karnataka blind-spot map (5 Dec 2026)

`data/blindspot/build_map.py` (standard library only) writes `apps/web/lib/karnataka-blindspots.json`,
shown at the bottom of the ASHA portal. Inputs live in `data/raw/blindspot/` (git-ignored):

| File | Source | Licence |
| --- | --- | --- |
| `district_2018_karnataka.csv` | TB cases notified in 2018 per district: India TB Report 2019, Annexure 1.13 (Central TB Division, MoHFW), as extracted by Siddalingaiah H S, [india-tb-priority-tool](https://github.com/hssling/india-tb-priority-tool) `data/extracted/district_2018.csv` (Karnataka rows) | CC BY 4.0 (derived data) |
| `population_2011.csv` | Census of India 2011, per district, copied from [Wikipedia's list of districts](https://en.wikipedia.org/wiki/List_of_districts_of_Karnataka). Ballari = Ballari + Vijayanagara (split in 2020). The 30 add up exactly to the state total, 61,095,297 | public |
| `karnataka.topo.json` | District outlines, Census 2011 boundaries: [indian-district-boundaries](https://github.com/guneetnarula/indian-district-boundaries) `topojson/state-wise/karnataka.json` | MIT |

Method: expected cases = district population × the state's rate (136 per 100,000), so the
ratio notified ÷ expected is 1.0 for an average district; under 0.75 is marked a possible blind spot
(the idea follows Pardeshi et al. 2021). Bangalore City and Bangalore Urban are added together to
match the Census district. Chamarajanagar is at 0.70.

Limits: 2018 cases over 2011 population (growth differs by district); a low ratio can mean missed
TB or simply less TB; the Lok Sabha answer cited in Phase II (Unstarred Q. 1891, 2 Aug 2024) has an
annexure heading but no table in the copy the india-tb-priority-tool authors checked, so it is not used.
No travel-time layer (the raster is too large for this laptop).

## Official figures for calibration

Use these when replacing placeholder rates. Page numbers are PDF pages.

**Treatment outcomes of drug-sensitive TB patients notified in 2022**, from the
[India TB Report 2024](https://tbcindia.mohfw.gov.in/wp-content/uploads/2024/10/TB-Report_for-Web_08_10-2024-1.pdf)
Annexure tables 3.1 to 3.3 (pp. 218-223):

| Group | Notified | Success | Died | Lost to follow-up | Failed | Regimen changed |
| --- | --- | --- | --- | --- | --- | --- |
| India, total | 23,60,036 | 87.6% | 3.6% | 2.1% | 0.5% | 1.4% |
| India, public sector | 18,00,258 | 86.9% | 3.9% | 1.9% | 0.5% | 1.6% |
| India, private sector | 5,59,778 | 89.5% | 2.7% | 2.6% | 0.4% | 0.8% |
| Karnataka, total | 76,687 | 84.6% | 6.7% | 2.1% | 0.5% | 2.5% |
| Karnataka, public sector | 64,794 | 83.9% | 7.3% | 2.3% | 0.5% | 2.7% |
| Karnataka, private sector | 11,893 | 88.0% | 3.0% | 0.9% | 0.3% | 1.0% |

- **More patients die than are lost to follow-up**, nationally and in Karnataka.
- Lost to follow-up varies by state, from 0.1% (Andhra Pradesh) to 7.5%
  (Arunachal Pradesh), with Delhi and Nagaland at 4.7% and Bihar at 4.5% (pp. 222-223).
- Drug-resistant TB is much worse (p. 58). On the shorter MDR/RR regimen (2022
  cohort, 21,285 patients): 75% success, 10% died, 10% lost to follow-up. On all
  MDR/RR treatment (2021 cohort, 33,555 patients): 74%, 12% and 9%.
- 95% of diagnosed drug-sensitive patients started treatment in 2023 (p. 57).
- 7.1% of the TB patients screened for alcohol use in 2023 were identified as users
  (Section 7.6), while the studies it cites give 20.3-31.5%.

**Screening and care rules**, from the
[TB Mukt Bharat Abhiyaan 2026 campaign document](https://tbcindia.mohfw.gov.in/wp-content/uploads/2026/03/TB-Mukt-Bharat-Abhiyan-Campaign-2026-v6.pdf):

- 7 Dec 2024 to 30 Dec 2025: 27.28 lakh new TB cases, of which 9.48 lakh had no
  symptoms (pp. 3-4).
- **Vulnerable groups (p. 7):** over 60, BMI under 18.5, diabetes, HIV, smokers,
  alcohol use, past TB, household contacts of TB patients.
- **Symptoms (p. 8, "10-S"):** cough over 2 weeks (any duration if vulnerable), fever,
  night sweats, coughing blood, chest pain, shortness of breath, weight loss, loss of
  appetite, fatigue, lymph node swelling or other extrapulmonary signs.
- **Patient care (pp. 12-13):** differentiated care assessment for all patients, BMI
  check, energy-dense supplements if BMI is under 18.5 for the first 2 months,
  nutrition payment within 15 days, 99DOTS-lite missed calls for adherence, call
  centre checks, ASHA visits weekly and CHO visits fortnightly.
- **Tracked indicators (pp. 54-55):** vulnerable people reached, X-ray screening, NAAT
  for presumptive cases, high-risk assessment, nutrition and Ni-kshay Mitra linkage,
  preventive treatment.

**Accuracy targets**, from WHO:

| Source | Test type | Minimum sensitivity / specificity | Optimal |
| --- | --- | --- | --- |
| [2025 target profiles](https://www.who.int/publications/i/item/9789240113572) | One-step screening | 90% / 80% | 95% / 95% |
| 2025 target profiles | First step of two-step screening | 90% / 60% | 95% / 85% |
| 2025 target profiles | High-specificity screening | 60% / 98% | 70% / 98% |
| Older triage target (the one our results files check) | Triage | 90% / 70% | |

The same 2025 document says people with TB symptoms should go straight to diagnostic
evaluation without further screening.

[WHO's June 2025 CAD assessment](https://www.who.int/publications/i/item/9789240110373)
required partial AUC of at least 0.9 in the 40-60% specificity range (the upper
confidence limit could reach it) and at least 40% specificity at 90% sensitivity.
CAD4TB v7, DrAid v2.4.4-6, Genki Edge v3.4.2, InferRead DR Chest v1.0.1.1, Insight CXR
v3.1 and qXR v4.0 met this. JVIEWER-X v5.0.0 and Radify Chest v3.8.0 did not.

**Figures that disagree:** PIB reports 90% treatment success under the campaign, while
the India TB Report gives 87.6% for the 2022 cohort. These cover different periods, and
the PIB releases don't state a cohort, so use the report's table for calibration.

## Synthetic patients

```bash
python data/synthetic/generate_patients.py --n 50000                    # India rates
python data/synthetic/generate_patients.py --n 50000 --rates karnataka
```

This writes `data/processed/synthetic_patients.csv`, which git ignores. Outcome
rates come from the India TB Report table above. Each characteristic in the
script is marked CITED, DERIVED or PLACEHOLDER; about 10 are still placeholders.
Outcome labels come from a rule we wrote ourselves, so any model accuracy on this
data only shows that the pipeline works.
