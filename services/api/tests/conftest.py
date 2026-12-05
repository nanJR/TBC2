"""Tiny fake models, so tests can run the real code path without real weights.

Their scores mean nothing. They only prove the wiring works.
"""

import copy
import json

import numpy as np
import onnx
import pytest
from onnx import TensorProto, helper

from app import mock_data
from app.config import settings
from app.inference.registry import get_model


def _save_xray_model(folder):
    # Score: average of all pixels, squashed to 0-1. Heatmap: average over 32 x 32 patches.
    graph = helper.make_graph(
        [
            helper.make_node("ReduceMean", ["image"], ["mean"], axes=[1, 2, 3], keepdims=0),
            helper.make_node("Sigmoid", ["mean"], ["probability"]),
            helper.make_node(
                "AveragePool", ["image"], ["patches"], kernel_shape=[32, 32], strides=[32, 32]
            ),
            helper.make_node("ReduceMean", ["patches"], ["cam"], axes=[1], keepdims=0),
        ],
        "tiny_xray",
        [helper.make_tensor_value_info("image", TensorProto.FLOAT, [None, 3, 224, 224])],
        [
            helper.make_tensor_value_info("probability", TensorProto.FLOAT, [None]),
            helper.make_tensor_value_info("cam", TensorProto.FLOAT, [None, 7, 7]),
        ],
    )
    _write(folder, graph, threshold=0.0, counts=True, status="test")


def _save_grey_xray_model(folder):
    """Like the v2 X-ray model: one grey channel, pixels 0-255, plus calibration numbers."""
    graph = helper.make_graph(
        [
            helper.make_node("ReduceMean", ["grey_0_255"], ["mean"], axes=[1, 2, 3], keepdims=0),
            # Pixels are 0-255 here, so shift and shrink before squashing to 0-1.
            helper.make_node("Sub", ["mean", "half"], ["centred"]),
            helper.make_node("Div", ["centred", "spread"], ["z"]),
            helper.make_node("Sigmoid", ["z"], ["probability"]),
            helper.make_node(
                "AveragePool", ["grey_0_255"], ["patches"], kernel_shape=[32, 32], strides=[32, 32]
            ),
            helper.make_node("ReduceMean", ["patches"], ["cam"], axes=[1], keepdims=0),
        ],
        "tiny_grey_xray",
        [helper.make_tensor_value_info("grey_0_255", TensorProto.FLOAT, [None, 1, 224, 224])],
        [
            helper.make_tensor_value_info("probability", TensorProto.FLOAT, [None]),
            helper.make_tensor_value_info("cam", TensorProto.FLOAT, [None, 7, 7]),
        ],
        initializer=[
            helper.make_tensor("half", TensorProto.FLOAT, [], [127.5]),
            helper.make_tensor("spread", TensorProto.FLOAT, [], [10.0]),
        ],
    )
    _write(
        folder,
        graph,
        threshold=0.5,
        counts=True,
        status="test",
        extra={"input_kind": "grey_0_255", "platt": [1.0, -1.0]},
    )


def _save_cough_model(folder):
    graph = helper.make_graph(
        [
            helper.make_node("ReduceMean", ["features"], ["mean"], axes=[1], keepdims=0),
            helper.make_node("Sigmoid", ["mean"], ["probability"]),
        ],
        "tiny_cough",
        [helper.make_tensor_value_info("features", TensorProto.FLOAT, [None, 168])],
        [helper.make_tensor_value_info("probability", TensorProto.FLOAT, [None])],
    )
    _write(folder, graph, threshold=0.0, counts=False, status="experimental")


def _write(folder, graph, threshold, counts, status, extra=None):
    folder.mkdir(parents=True)
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 13)])
    model.ir_version = 8
    onnx.save(model, folder / "model.onnx")
    meta = {
        "version": "test",
        "threshold": threshold,
        "counts_towards_referral": counts,
        "status": status,
        "note": "Test model.",
        **(extra or {}),
    }
    (folder / "model.json").write_text(json.dumps(meta))


@pytest.fixture(autouse=True)
def no_supabase(monkeypatch):
    """Tests never use the real Supabase project, even if services/api/.env has a key:
    no network calls, no saved test data, and no login (tests that need login turn it
    on themselves with a fake, see test_auth.py)."""
    monkeypatch.setattr(settings, "supabase_url", None)
    monkeypatch.setattr(settings, "supabase_secret_key", None)


@pytest.fixture
def tiny_models(tmp_path, monkeypatch):
    """Point the server at the fake models for one test."""
    _save_xray_model(tmp_path / "xray")
    _save_cough_model(tmp_path / "cough")
    monkeypatch.setattr(settings, "model_dir", str(tmp_path))
    get_model.cache_clear()
    yield
    get_model.cache_clear()


@pytest.fixture
def grey_xray_model(tmp_path, monkeypatch):
    """Point the server at a fake v2-style (grey, calibrated) X-ray model."""
    _save_grey_xray_model(tmp_path / "xray")
    monkeypatch.setattr(settings, "model_dir", str(tmp_path))
    get_model.cache_clear()
    yield
    get_model.cache_clear()


@pytest.fixture
def no_models(tmp_path, monkeypatch):
    """Point the server at an empty folder, as on a machine without weights."""
    monkeypatch.setattr(settings, "model_dir", str(tmp_path))
    get_model.cache_clear()
    yield
    get_model.cache_clear()


@pytest.fixture
def cough_wav():
    """Half a second of quiet, then a loud burst: a stand-in for a cough."""
    import io

    import soundfile

    rng = np.random.default_rng(0)
    sound = np.concatenate([np.zeros(8000), rng.uniform(-1, 1, 16000)]).astype(np.float32)
    buffer = io.BytesIO()
    soundfile.write(buffer, sound, 16000, format="WAV")
    return buffer.getvalue()


@pytest.fixture
def xray_png():
    """A plain grey picture, wider than it is tall."""
    import io

    from PIL import Image

    buffer = io.BytesIO()
    Image.new("L", (300, 200), 128).save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture(autouse=True)
def clean_store():
    """Undo everything a test adds or changes, so tests don't affect each other."""
    stores = [
        mock_data.SCREENINGS,
        mock_data.CASES,
        mock_data.PATIENTS,
        mock_data.VAN_SLOTS,
        mock_data.ACTIONS,
    ]
    saved = [copy.deepcopy(store) for store in stores]
    yield
    for store, before in zip(stores, saved, strict=True):
        store.clear()
        store.update(before)
