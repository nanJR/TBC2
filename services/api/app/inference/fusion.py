"""Late fusion: join the cough score and the X-ray into one chance of TB, to set priority.

No dataset has a cough recording and an X-ray from the same people, so we can't train one
model on both. Instead each test is treated as a separate witness, using likelihood ratios:

    chance after the tests (as odds) = chance before (as odds) x LR(cough) x LR(X-ray)

A likelihood ratio (LR) says how much more common a result is in people with TB than in
people without. LR 3 means "this result is 3 times more common with TB"; LR 1 means the
test told us nothing; LR 0.2 means the result is 5 times more common without TB.

Rules, so the number can't do harm:
- Each LR is capped, so one over-confident model can't shout down everything else. The cough
  model is capped much tighter because its honest clinic-only AUROC is only 0.67.
- A missing test counts as LR 1 (it changes nothing).
- The result sets **priority only**. The next step still comes from decide() in referral.py:
  symptoms always mean NAAT, and a fused score can never cancel a referral or rule TB out.
- It assumes the cough and the X-ray are independent, which is not fully true. The note says so.
"""

from pydantic import BaseModel, Field

from app.config import settings
from app.inference.calibration import calibrated
from app.inference.registry import LoadedModel, get_model

# (lowest LR, highest LR) each test may contribute.
XRAY_LR_CAP = (0.2, 10.0)
COUGH_LR_CAP = (0.5, 2.0)  # weak model (clinic-only AUROC 0.67): at most halve or double

# A van reading without an image: a person read the X-ray as normal or abnormal.
# PLACEHOLDER: roughly a reader's "any abnormality" sensitivity ~95% and specificity ~73%
# (LR+ = 0.95 / 0.27 = 3.5, LR- = 0.05 / 0.73 = 0.07, capped to 0.2). Cite before quoting.
VAN_READING_LR = {"abnormal": 3.5, "normal": 0.2}

HIGH_PRIORITY = 0.30
MEDIUM_PRIORITY = 0.10
# The colour band shown for each priority.
BAND_OF_PRIORITY = {"routine": "low", "medium": "moderate", "high": "high"}

NOTE = (
    "Simulated. Assumes the cough and the X-ray are independent. Sets priority only and "
    "never rules TB out: NAAT confirms."
)


class FusionResult(BaseModel):
    """The fused chance of TB and how it was reached, so a person can check the sums."""

    prior: float = Field(description="Chance of TB before the tests (a placeholder setting)")
    lr_cough: float = Field(description="1 means the cough score was missing or told nothing")
    lr_xray: float = Field(description="1 means no X-ray result")
    posterior: float = Field(ge=0, le=1, description="Chance of TB after both tests")
    priority: str = Field(description="high (>= 30%), medium (>= 10%) or routine")
    note: str = NOTE


def odds(p: float) -> float:
    p = min(max(p, 1e-6), 1 - 1e-6)
    return p / (1 - p)


def capped(value: float, cap: tuple[float, float]) -> float:
    return min(max(value, cap[0]), cap[1])


def unrescale(risk: float, threshold: float) -> float:
    """Undo rescale() in referral.py: from the shown risk back to the raw score."""
    if risk <= 0.5:
        return 2 * risk * threshold
    return threshold + (risk - 0.5) * 2 * (1 - threshold)


def model_lr(model: LoadedModel, risk: float, cap: tuple[float, float]) -> float:
    """The LR of one model's result.

    With calibration numbers and a known training TB share (the X-ray), the LR compares the
    calibrated probability with that share: probability = share means LR 1.
    Without them (the v1 cough model), the model's own threshold is treated as the neutral
    point: a score right at the threshold gives LR 1, above it more, below it less.
    """
    raw = unrescale(risk, model.threshold)
    probability = calibrated(raw, model.platt)
    if probability is not None and model.base_rate is not None:
        return round(capped(odds(probability) / odds(model.base_rate), cap), 3)
    return round(capped(odds(raw) / odds(model.threshold), cap), 3)


def priority_of(posterior: float) -> str:
    if posterior >= HIGH_PRIORITY:
        return "high"
    if posterior >= MEDIUM_PRIORITY:
        return "medium"
    return "routine"


def fuse(
    cough_risk: float | None,
    xray_risk: float | None,
    van_reading: str | None = None,
    prior: float | None = None,
) -> FusionResult:
    """Fuse whatever results there are. Risks are the shown 0-1 values (threshold at 0.5)."""
    prior = settings.fusion_prior if prior is None else prior
    cough_model, xray_model = get_model("cough"), get_model("xray")

    lr_cough = 1.0
    if cough_risk is not None and cough_model is not None:
        lr_cough = model_lr(cough_model, cough_risk, COUGH_LR_CAP)

    lr_xray = 1.0
    if xray_risk is not None and xray_model is not None:
        lr_xray = model_lr(xray_model, xray_risk, XRAY_LR_CAP)
    elif van_reading in VAN_READING_LR:
        lr_xray = VAN_READING_LR[van_reading]

    posterior_odds = odds(prior) * lr_cough * lr_xray
    posterior = posterior_odds / (1 + posterior_odds)
    return FusionResult(
        prior=prior,
        lr_cough=lr_cough,
        lr_xray=lr_xray,
        posterior=round(posterior, 4),
        priority=priority_of(posterior),
    )
