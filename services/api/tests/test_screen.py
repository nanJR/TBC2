"""The rule that matters most: a model can add a referral but can never cancel one."""

import io
import json
import tempfile
from pathlib import Path

import numpy as np
import pytest
import soundfile
from fastapi.testclient import TestClient
from PIL import Image

from app.config import settings
from app.inference.audio import load_one_second, load_windows, log_mel
from app.inference.referral import decide, is_presumptive, rescale
from app.inference.registry import get_model
from app.main import app

client = TestClient(app)


def post(data=None, files=None):
    person = {"age": 40, "sex": "F", "district": "Chamarajanagar"}
    return client.post("/screen", data={**person, **(data or {})}, files=files)


def test_symptoms_go_to_naat_even_when_no_model_flags(no_models):
    body = post({"symptoms": ["fever"]}).json()
    assert body["next_step"] == "naat"


def test_short_cough_only_counts_for_vulnerable_people():
    assert not is_presumptive({"cough_under_2_weeks"}, set())
    assert is_presumptive({"cough_under_2_weeks"}, {"diabetes"})
    assert is_presumptive({"cough_over_2_weeks"}, set())


def test_vulnerable_person_without_symptoms_is_offered_an_xray(no_models):
    body = post({"vulnerabilities": ["household_contact"]}).json()
    assert body["next_step"] == "offer_xray"
    assert any("doesn't rule out TB" in note for note in body["notes"])


def test_age_over_60_counts_as_vulnerable(no_models):
    body = post({"age": 65}).json()
    assert body["next_step"] == "offer_xray"


def test_no_risk_recorded_is_routine_care_but_never_says_no_tb(no_models):
    body = post().json()
    assert body["next_step"] == "routine_care"
    assert any("doesn't rule out TB" in note for note in body["notes"])


def test_flagged_xray_goes_to_naat():
    assert decide(set(), set(), xray_flagged=True, xray_scored=True)[0] == "naat"


def test_experimental_cough_can_only_add_an_xray(tiny_models, cough_wav):
    # The tiny cough model always flags. It suggests an X-ray, but never a NAAT.
    body = post(files={"cough": ("c.wav", cough_wav, "audio/wav")}).json()
    assert body["cough"]["counts_towards_referral"] is False
    assert body["cough"]["flagged"] is True
    assert body["next_step"] == "offer_xray"
    assert body["risk_score"] is not None


def test_flagged_cough_never_means_naat_and_a_clear_xray_settles_it():
    assert decide(set(), set(), False, xray_scored=False, cough_flagged=True)[0] == "offer_xray"
    assert decide(set(), set(), False, xray_scored=True, cough_flagged=True)[0] == "routine_care"
    # Symptoms still go to NAAT whatever the cough model says.
    assert decide({"fever"}, set(), False, xray_scored=True, cough_flagged=False)[0] == "naat"


def test_real_xray_score_comes_with_heatmap(tiny_models, xray_png):
    response = post(files={"xray": ("x.png", xray_png, "image/png")})
    assert response.status_code == 200
    body = response.json()
    assert body["is_mock"] is False
    assert body["xray"]["flagged"] is True
    assert body["next_step"] == "naat"
    assert body["xray_heatmap_png"]
    assert 0 <= body["risk_score"] <= 1


def test_grey_v2_xray_model_gets_one_channel_and_a_calibrated_probability(
    grey_xray_model, xray_png
):
    # The test picture is plain grey 128, just above the fake model's midpoint of 127.5.
    body = post(files={"xray": ("x.png", xray_png, "image/png")}).json()
    assert body["xray"]["score"] > 0.5
    assert body["xray"]["flagged"] is True
    # Platt numbers (1, -1) pull the probability below the raw score.
    assert body["xray"]["probability"] < body["xray"]["score"]
    assert body["xray_heatmap_png"]


def test_grey_model_input_matches_training_steps():
    from app.inference.image import preprocess_grey

    tall = Image.new("RGB", (200, 400), (90, 90, 90))
    pixels = preprocess_grey(tall)
    assert pixels.shape == (1, 1, 224, 224)
    assert pixels.dtype == np.float32
    # Pixels stay 0-255: the model file does its own scaling.
    assert pixels.max() == 90


def test_calibration_is_left_out_when_a_model_has_none():
    from app.inference.calibration import calibrated

    assert calibrated(0.7, None) is None
    assert calibrated(0.7, (1.0, 0.0)) == pytest.approx(0.7)


def test_phone_photo_gets_a_warning(tiny_models, xray_png):
    body = post({"image_source": "phone_photo"}, {"xray": ("x.png", xray_png, "image/png")}).json()
    assert any("phone photos" in note for note in body["notes"])


def test_models_are_not_used_under_15(tiny_models, xray_png):
    response = post({"age": 12}, {"xray": ("x.png", xray_png, "image/png")})
    body = response.json()
    assert body["xray"] is None
    assert any("aged 15 and over" in note for note in body["notes"])


@pytest.mark.parametrize("models", ["tiny_models", "grey_xray_model"])
def test_colour_photo_is_refused(models, request):
    request.getfixturevalue(models)
    buffer = io.BytesIO()
    Image.new("RGB", (100, 100), (255, 0, 0)).save(buffer, format="PNG")
    response = post(files={"xray": ("selfie.png", buffer.getvalue(), "image/png")})
    assert response.status_code == 422


def test_files_that_are_not_what_they_claim_are_refused(tiny_models):
    bad = b"this is not a real file"
    assert post(files={"xray": ("x.png", bad, "image/png")}).status_code == 422
    assert post(files={"cough": ("c.wav", bad, "audio/wav")}).status_code == 422


def test_oversized_upload_is_refused(tiny_models):
    too_big = b"0" * (21 * 1024 * 1024)
    response = post(files={"xray": ("x.png", too_big, "image/png")})
    assert response.status_code == 413


def test_missing_models_leave_scores_empty(no_models, cough_wav):
    body = post(files={"cough": ("c.wav", cough_wav, "audio/wav")}).json()
    assert body["cough"] is None


def test_cough_model_needing_clinical_answers_is_left_out(tiny_models, cough_wav):
    folder = Path(settings.model_dir) / "cough"
    meta = json.loads((folder / "model.json").read_text())
    (folder / "model.json").write_text(json.dumps({**meta, "input_kind": "log_mel_clinical"}))
    get_model.cache_clear()
    body = post(files={"cough": ("c.wav", cough_wav, "audio/wav")}).json()
    assert body["cough"] is None


def test_log_mel_is_the_shape_the_cough_network_expects():
    assert log_mel(np.random.default_rng(0).uniform(-1, 1, 16000)).shape == (64, 32)


def test_uploads_are_never_written_to_disk(tiny_models, monkeypatch):
    """Python writes a spooled upload to a temporary file only by "rolling over"."""

    def fail(self):
        raise AssertionError("An upload was written to disk")

    monkeypatch.setattr(tempfile.SpooledTemporaryFile, "rollover", fail)
    buffer = io.BytesIO()
    noise = Image.effect_noise((2000, 2000), 80)
    noise.save(buffer, format="PNG")
    assert buffer.tell() > 2 * 1024 * 1024
    response = post(files={"xray": ("x.png", buffer.getvalue(), "image/png")})
    assert response.status_code == 200


def test_rescale_puts_every_threshold_at_one_half():
    assert rescale(0.75, 0.75) == 0.5
    assert rescale(0.41, 0.41) == 0.5
    assert rescale(1.0, 0.75) == 1.0
    assert rescale(0.0, 0.75) == 0.0


def _wav(sound: np.ndarray) -> io.BytesIO:
    buffer = io.BytesIO()
    soundfile.write(buffer, sound.astype(np.float32), 16000, format="WAV")
    buffer.seek(0)
    return buffer


def test_one_cough_gives_the_same_clip_as_training():
    rng = np.random.default_rng(1)
    sound = np.concatenate([np.zeros(8000), rng.uniform(-1, 1, 16000), np.zeros(20000)])
    windows = load_windows(_wav(sound))
    assert len(windows) == 1
    assert np.allclose(windows[0], load_one_second(_wav(sound)))


def test_three_coughs_are_scored_separately_and_averaged(tiny_models):
    # Three loud bursts with silence between: three windows that don't overlap.
    rng = np.random.default_rng(2)
    gap = np.zeros(12000)
    sound = np.concatenate(
        [gap, *[np.concatenate([rng.uniform(-1, 1, 16000), gap]) for _ in range(3)]]
    )
    windows = load_windows(_wav(sound))
    assert len(windows) == 3
    body = post(files={"cough": ("c.wav", _wav(sound).getvalue(), "audio/wav")}).json()
    assert body["cough"]["windows"] == 3


def test_at_most_five_coughs_and_quiet_noise_is_skipped():
    rng = np.random.default_rng(3)
    loud = [np.concatenate([rng.uniform(-1, 1, 16000), np.zeros(8000)]) for _ in range(8)]
    hiss = rng.uniform(-0.01, 0.01, 48000)  # far below the loudness floor
    assert len(load_windows(_wav(np.concatenate([*loud, hiss])))) == 5
    assert len(load_windows(_wav(np.concatenate([loud[0], hiss])))) == 1
