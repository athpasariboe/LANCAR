from PIL import Image
import io
import numpy as np
import os


def preprocess_image(source, target_size: tuple = (640, 640)) -> np.ndarray:
    """
    Preprocessing gambar sebelum masuk ke model.
    `source` boleh path file atau isi file (bytes).
    - Resize ke 640x640
    - Normalisasi pixel ke range 0-1
    - Convert ke RGB kalau RGBA/grayscale
    """

    if isinstance(source, (bytes, bytearray)):
        img = Image.open(io.BytesIO(source))
    else:
        if not os.path.exists(source):
            raise FileNotFoundError(f"File tidak ditemukan: {source}")
        img = Image.open(source)

    if img.mode != "RGB":
        img = img.convert("RGB")

    img = img.resize(target_size, Image.LANCZOS)

    img_array = np.array(img) / 255.0

    return img_array


def validate_image(image_path: str) -> bool:
    try:
        img = Image.open(image_path)
        img.verify()
        return True
    except Exception:
        return False


def get_image_info(image_path: str) -> dict:
    img = Image.open(image_path)
    return {
        "width": img.width,
        "height": img.height,
        "mode": img.mode,
        "format": img.format,
        "size_kb": round(os.path.getsize(image_path) / 1024, 2)
    } 
