"""Find and load the exported models.

Each model lives in its own folder, as two files:
    <MODEL_DIR>/xray/model.onnx    and  model.json
    <MODEL_DIR>/cough/model.onnx   and  model.json

To replace a model, replace those two files and restart the server. No code changes.
Git ignores the folder (weights never go in git). If a model's files are missing, its
score is simply left out of the response.
"""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

import numpy as np
import onnxruntime as ort

from app.config import settings

Task = Literal["xray", "cough"]


@dataclass(frozen=True)
class LoadedModel:
    """A model ready to run, plus the facts about it from model.json."""

    version: str
    threshold: float
    counts_towards_referral: bool
    status: str  # e.g. "experimental"
    note: str  # shown to the user with the score
    session: ort.InferenceSession
    # How the model wants its input. Cough: features168, log_mel or log_mel_clinical.
    # X-ray: rgb_imagenet (v1, 3 colour channels) or grey_0_255 (v2, one grey channel).
    input_kind: str = "features168"
    # Two numbers that turn the raw score into a probability (Platt calibration), if known.
    platt: tuple[float, float] | None = None
    # TB share of the data the calibration was fitted on; fusion.py compares against it.
    base_rate: float | None = None

    def run(self, inputs: np.ndarray) -> list[np.ndarray]:
        name = self.session.get_inputs()[0].name
        return self.session.run(None, {name: inputs})


def _base_rate(meta: dict) -> float | None:
    """model.json's base_rate, else the TB share of its main test set, else unknown."""
    if meta.get("base_rate") is not None:
        return float(meta["base_rate"])
    test = meta.get("test_results", {}).get("test")
    if test and test.get("n"):
        return test["n_tb"] / test["n"]
    return None


@lru_cache
def get_model(task: Task) -> LoadedModel | None:
    """Load a model once and keep it. Returns None if its files aren't there."""
    folder = Path(settings.model_dir) / task
    if not (folder / "model.onnx").exists() or not (folder / "model.json").exists():
        return None
    meta = json.loads((folder / "model.json").read_text())
    return LoadedModel(
        version=meta["version"],
        threshold=float(meta["threshold"]),
        counts_towards_referral=bool(meta["counts_towards_referral"]),
        status=meta["status"],
        note=meta["note"],
        input_kind=meta.get("input_kind", "rgb_imagenet" if task == "xray" else "features168"),
        platt=tuple(meta["platt"]) if meta.get("platt") else None,
        base_rate=_base_rate(meta),
        session=ort.InferenceSession(folder / "model.onnx", providers=["CPUExecutionProvider"]),
    )
