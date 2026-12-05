"""Pack the v2 chest X-ray model (X4) into one ONNX file the server can run without PyTorch.

X4 is a torchxrayvision DenseNet-121, fine-tuned on JU-TB + TBX11K on a GPU PC with
TBC2_training_v2.ipynb. Only its checkpoint is needed here. Run from the ml/ folder:
    uv run python export/export_cxr_v2.py

The file takes one grey channel with pixels 0-255 (1 x 1 x 224 x 224) and gives two outputs:
- probability: the raw score for each image
- cam: a 7 x 7 heatmap of where the model looked

The heatmap needs no gradients. The last layer is a plain weighted sum of the averaged
network maps, so applying the same weights to each map, before averaging, shows how much
each part of the image added to the score.

Before saving, this checks the exported model against PyTorch on the Shenzhen images
kept on this laptop, using the server's own image code. It stops if they disagree.

Output (git ignores it): services/api/models/xray/model.onnx and model.json
"""

import json
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
import torch
import torch.nn.functional as F
import torchxrayvision as xrv
from PIL import Image
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services" / "api"))
from app.inference.image import preprocess_grey

RUN = "X4_cxr_pretrained_jutb_tbx11k"
CHECKPOINT = ROOT / "ml" / "checkpoints" / "v2" / f"cxr_{RUN}_best.pt"
RESULTS = ROOT / "ml" / "checkpoints" / "v2" / "results_v2.json"
SHENZHEN = ROOT / "data" / "raw" / "CXR_external" / "shenzhen"
OUT_DIR = ROOT / "services" / "api" / "models" / "xray"
MAX_SCORE_DIFFERENCE = 0.001


class XrvNet(torch.nn.Module):
    """The same network as in the v2 notebook: DenseNet-121 maps, then one output."""

    def __init__(self):
        super().__init__()
        self.features = xrv.models.DenseNet(weights=None).features
        self.head = torch.nn.Linear(1024, 1)

    def forward_features(self, x):
        return F.relu(self.features(x))

    def forward_head(self, maps):
        return self.head(F.adaptive_avg_pool2d(maps, 1).flatten(1))

    def forward(self, x):
        return self.forward_head(self.forward_features(x))


class XrayDeploy(torch.nn.Module):
    """Pixels 0-255 in; probability and 7 x 7 heatmap out."""

    def __init__(self, net):
        super().__init__()
        self.net = net

    def forward(self, grey_0_255):
        # torchxrayvision models expect pixels from -1024 to 1024.
        maps = self.net.forward_features(grey_0_255 / 255.0 * 2048 - 1024)
        probability = torch.sigmoid(self.net.forward_head(maps)).squeeze(1)
        cam = (maps * self.net.head.weight[0][None, :, None, None]).sum(1)
        return probability, cam


def main() -> None:
    checkpoint = torch.load(CHECKPOINT, map_location="cpu", weights_only=False)
    if checkpoint.get("kind") != "xrv":
        raise SystemExit(f"Expected a torchxrayvision checkpoint, got {checkpoint.get('kind')}")
    net = XrvNet()
    net.load_state_dict(checkpoint["model"])
    model = XrayDeploy(net.eval()).eval()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    onnx_path = OUT_DIR / "model.onnx"
    torch.onnx.export(
        model,
        (torch.zeros(1, 1, 224, 224),),
        onnx_path,
        input_names=["grey_0_255"],
        output_names=["probability", "cam"],
        dynamic_axes={"grey_0_255": {0: "n"}, "probability": {0: "n"}, "cam": {0: "n"}},
        opset_version=17,
        dynamo=False,
    )

    # Parity check: the server's image code + ONNX must give the same score as PyTorch.
    paths = sorted(SHENZHEN.glob("*/*.png"))
    if not paths:
        raise SystemExit(f"No Shenzhen images in {SHENZHEN} to check against")
    labels = np.array([int(p.parent.name.lower() == "tb") for p in paths])
    batch = np.concatenate([preprocess_grey(Image.open(p)) for p in paths])
    with torch.no_grad():
        expected = model(torch.from_numpy(batch))[0].numpy()
    session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    got, cams = session.run(None, {"grey_0_255": batch})
    difference = float(np.abs(expected - got).max())
    print(f"Parity on {len(paths)} Shenzhen images: worst difference {difference:.6f}")
    if difference > MAX_SCORE_DIFFERENCE:
        onnx_path.unlink()
        raise SystemExit("The ONNX model disagrees with PyTorch. Nothing was saved.")
    print(f"Heatmap shape {cams.shape[1:]}")

    threshold = float(checkpoint["threshold"])
    flagged = got >= threshold
    print(
        f"Shenzhen sample ({labels.sum()} TB, {len(labels) - labels.sum()} Normal): "
        f"AUROC {roc_auc_score(labels, got):.3f}, sensitivity {flagged[labels == 1].mean():.0%}, "
        f"specificity {(~flagged[labels == 0]).mean():.0%}"
    )

    results = json.loads(RESULTS.read_text())["xray"][RUN]
    (OUT_DIR / "model.json").write_text(
        json.dumps(
            {
                "version": "xrv-densenet121-jutb-tbx11k-v2",
                "task": "xray",
                "input_kind": "grey_0_255",
                "threshold": round(threshold, 6),
                "platt": [round(float(v), 6) for v in checkpoint["platt"]],
                "counts_towards_referral": True,
                "status": "unvalidated",
                "note": (
                    "Scores 0.99 on JU-TB but only 0.69 on Shenzhen and 0.76 on Montgomery, "
                    "hospitals it never saw. Treat as a prototype. NAAT confirms TB."
                ),
                "training_data": "JU-TB (duplicates removed) + TBX11K",
                "population": "Digital chest X-rays. Use for people aged 15 and over.",
                "test_results": {
                    name: {
                        key: results[name][key]
                        for key in ("n", "n_tb", "auroc", "sensitivity", "specificity")
                    }
                    for name in ("test", "Shenzhen", "Montgomery")
                },
            },
            indent=2,
        )
        + "\n"
    )
    print(f"Saved {onnx_path} ({onnx_path.stat().st_size / 1e6:.0f} MB) and model.json")


if __name__ == "__main__":
    main()
