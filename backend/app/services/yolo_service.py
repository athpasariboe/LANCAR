import numpy as np
import os
import json

from app.services import waste_service

# path model
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SEVERITY_MODEL_PATH = os.path.join(BASE_DIR, "model", "severity", "severity_classifier.onnx")
CLASS_NAMES_PATH = os.path.join(BASE_DIR, "model", "severity", "class_names.json")
INPUT_SIZE = 224

MODEL_AVAILABLE = False
session = None
class_names = {}

try:
    import onnxruntime as ort

    if os.path.exists(SEVERITY_MODEL_PATH) and os.path.exists(CLASS_NAMES_PATH):
        session = ort.InferenceSession(SEVERITY_MODEL_PATH, providers=["CPUExecutionProvider"])
        with open(CLASS_NAMES_PATH) as f:
            class_names = {int(k): v for k, v in json.load(f).items()}
        MODEL_AVAILABLE = True
        print(f"✅ Severity classifier (ONNX) loaded: {SEVERITY_MODEL_PATH}")
    else:
        print(f"⚠️  Severity classifier belum ada di {SEVERITY_MODEL_PATH} — upload foto akan ditolak")
except ImportError:
    print("⚠️  onnxruntime belum terinstall — upload foto akan ditolak")
except Exception as e:
    print(f"⚠️  Severity classifier load error: {e} — upload foto akan ditolak")

# titik tengah rentang persentase tiap kelas — dipakai untuk hitung blockage_percentage
# sebagai expected value dari distribusi confidence model (bukan cuma kelas top-1)
CLASS_MIDPOINT = {
    "clear":            10.0,
    "partial":          35.0,
    "blocked":          62.5,
    "severely_blocked": 87.5,
}


def detect_blockage(image: np.ndarray) -> dict:
    """
    Deteksi tingkat sumbatan drainase dari gambar.

    Memakai severity classifier (ONNX). Tidak ada hasil acak: kalau model tidak
    tersedia atau gagal, fungsi ini melempar error dan laporan tidak disimpan.

    Returns:
        dict dengan blockage_percentage, severity_class,
        waste_type, dan confidence_score
    """
    if not MODEL_AVAILABLE:
        raise RuntimeError("Model keparahan (severity classifier) tidak tersedia di server.")
    return _detect_with_model(image)


def _preprocess(image: np.ndarray) -> np.ndarray:
    """image sudah RGB ternormalisasi 0-1 (lihat image_preprocess.py) -> resize ke
    input size model, HWC -> CHW, tambah batch dimension."""
    from PIL import Image as PILImage

    img_uint8 = (image * 255).astype(np.uint8)
    img = PILImage.fromarray(img_uint8).resize((INPUT_SIZE, INPUT_SIZE))
    arr = np.array(img).astype(np.float32) / 255.0
    arr = arr.transpose(2, 0, 1)
    arr = np.expand_dims(arr, axis=0)
    return arr


def _softmax(x):
    e = np.exp(x - np.max(x))
    return e / e.sum()


def _detect_with_model(image: np.ndarray) -> dict:
    """Deteksi menggunakan severity classifier yang sudah ditraining."""
    input_tensor = _preprocess(image)
    input_name = session.get_inputs()[0].name
    outputs = session.run(None, {input_name: input_tensor})
    probs = outputs[0][0]
    if not np.isclose(probs.sum(), 1.0, atol=0.05):
        probs = _softmax(probs)

    top_idx = int(np.argmax(probs))
    confidence = float(probs[top_idx])
    severity = class_names[top_idx]

    # Perkiraan % sumbatan = rata-rata tertimbang titik tengah rentang tiap kelas.
    # Hanya untuk ditampilkan; skor prioritas memakai kelas keparahan (priority.py).
    blockage_pct = sum(
        float(probs[idx]) * CLASS_MIDPOINT[class_names[idx]]
        for idx in range(len(probs))
    )
    blockage_pct = min(100.0, max(0.0, blockage_pct))

    return {
        "blockage_percentage": round(blockage_pct, 1),
        "severity_class": severity,
        "waste_type": waste_service.predict_waste_type(image),
        "confidence_score": round(confidence, 3),
    }
