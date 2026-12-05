# TBC² model training (`ml/`)

One uv project for all training. PyTorch is CPU-only by default (the dev laptop has no CUDA GPU
and WSL gets ~4 GB RAM); on a CUDA machine, drop the `pytorch-cpu` lines in `[tool.uv.sources]`
before `uv sync`. Datasets live in `data/raw/` (git-ignored) and are never re-uploaded.

| Folder | What | Run |
| --- | --- | --- |
| `cxr/` | Chest X-ray: duplicate check, feature extraction, v1 classifier | `uv run python cxr/find_duplicates.py`, then `cxr/extract_features.py`, `cxr/train_classifier.py` |
| `cough/` | Cough: features + logistic regression (v1), CNN trainer for CODA | `uv run python cough/extract_features.py`, `cough/train_classifier.py`; `cough/train_cnn.py --smoke` |
| `dropout/` | Outcome model on synthetic patients, and its baselines | `uv run python dropout/train.py`, then `dropout/compare_baselines.py` |
| `export/` | Turn trained models into the server's `model.onnx` + `model.json`, with a score-parity check | `export_cxr_v2.py`, `export_cough.py`, `export_dropout.py` |
| `evaluation.py` | Shared metrics (AUROC, sensitivity, specificity, bootstrap CIs) | |

The v2 X-ray model (X4) and the CODA counter models were trained on a GPU outside this repo
(`TBC2_training_v2.ipynb`); its checkpoint is in `checkpoints/v2/` (git-ignored).
Results and caveats: `../data/README.md`. Cough on CODA with a GPU: `../docs/cough-training-runbook.md`.

Rules: images and sound are prepared only through `services/api/app/inference/image.py` and
`audio.py` (training imports the same code); score per person, never per clip; never tune on test;
synthetic outcome results only show the pipeline works.
