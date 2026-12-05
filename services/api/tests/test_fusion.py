"""Late fusion (app/inference/fusion.py): caps, missing tests, and that it never cancels a NAAT."""

from fastapi.testclient import TestClient

from app.inference.fusion import COUGH_LR_CAP, XRAY_LR_CAP, fuse, model_lr, unrescale
from app.inference.referral import rescale
from app.inference.registry import LoadedModel
from app.main import app

client = TestClient(app)


def fake_model(threshold, platt=None, base_rate=None):
    return LoadedModel(
        version="fake",
        threshold=threshold,
        counts_towards_referral=False,
        status="test",
        note="",
        session=None,
        platt=platt,
        base_rate=base_rate,
    )


def test_unrescale_undoes_rescale():
    for threshold in (0.2, 0.41, 0.87):
        for score in (0.0, 0.1, threshold, 0.95, 1.0):
            assert abs(unrescale(rescale(score, threshold), threshold) - score) < 1e-9


def test_likelihood_ratios_stay_inside_their_caps():
    xray = fake_model(0.87, platt=(1.0, 0.0), base_rate=1 / 3)
    cough = fake_model(0.41)
    for risk in (0.0, 0.01, 0.5, 0.99, 1.0):
        assert XRAY_LR_CAP[0] <= model_lr(xray, risk, XRAY_LR_CAP) <= XRAY_LR_CAP[1]
        assert COUGH_LR_CAP[0] <= model_lr(cough, risk, COUGH_LR_CAP) <= COUGH_LR_CAP[1]
    # Without calibration, the model's own threshold is neutral: LR 1.
    assert model_lr(cough, 0.5, COUGH_LR_CAP) == 1.0


def test_missing_tests_change_nothing(no_models):
    result = fuse(None, None, prior=0.1)
    assert result.lr_cough == 1.0 and result.lr_xray == 1.0
    assert abs(result.posterior - 0.1) < 1e-3 and result.priority == "medium"


def test_van_reading_counts_when_there_is_no_image(no_models):
    assert fuse(None, None, "abnormal", prior=0.1).posterior > 0.1
    assert fuse(None, None, "normal", prior=0.1).priority == "routine"


def forwarded(symptoms):
    body = {"age": 40, "sex": "M", "district": "Chamarajanagar", "symptoms": symptoms}
    screening = client.post("/screen", data=body).json()
    url = f"/screenings/{screening['screening_id']}/forward"
    return client.post(url, json={"consent_contact": True}).json()["case_id"]


def combined(case_id, reading):
    client.post(f"/cases/{case_id}/contact", json={"reached": True})
    slot = client.get("/van-slots?district=Chamarajanagar").json()[0]["slot_id"]
    client.post(f"/cases/{case_id}/schedule", json={"slot_id": slot})
    client.post(f"/cases/{case_id}/van-reading", json={"reading": reading})
    return client.post(f"/cases/{case_id}/combine").json()


def test_symptoms_mean_naat_even_when_the_fused_chance_is_low():
    case = combined(forwarded(["fever"]), "normal")
    assert case["fusion"]["priority"] == "routine" and case["combined_band"] == "low"
    assert case["combined_action"] == "naat"


def test_cases_can_be_sorted_by_fused_priority():
    high = combined(forwarded([]), "abnormal")["case_id"]
    ordered = client.get("/cases", params={"sort": "priority"}).json()
    risks = [c["combined_risk"] for c in ordered if c["combined_risk"] is not None]
    assert risks == sorted(risks, reverse=True)
    assert all(c["combined_risk"] is None for c in ordered[len(risks) :])
    assert high in [c["case_id"] for c in ordered[: len(risks)]]
