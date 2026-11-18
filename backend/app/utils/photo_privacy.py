"""
Privasi foto laporan (fix #3).

Foto dari HP biasanya membawa metadata EXIF: koordinat GPS tempat foto
diambil, waktu, merek/serial kamera, kadang thumbnail. Modul ini:
1. membaca GPS dari EXIF (dipakai sebagai lokasi cadangan kalau GPS browser
   tidak tersedia), lalu
2. membuat salinan bersih: piksel saja, diputar tegak sesuai EXIF
   Orientation, maksimal 2048 px, disimpan ulang sebagai JPEG tanpa
   EXIF/XMP/ICC/komentar apa pun.
Hanya salinan bersih yang dianalisis AI dan disimpan.
"""
import io
import math
from dataclasses import dataclass
from typing import Optional

from PIL import Image, ImageOps

MAX_SIDE_PX = 2048
JPEG_QUALITY = 88
GPS_IFD = 0x8825

# Kotak batas kasar DKI Jakarta (termasuk Kepulauan Seribu). GPS foto di luar
# kotak ini diabaikan (mis. foto lama yang diambil di kota lain).
JAKARTA_BOUNDS = {"lat_min": -6.45, "lat_max": -5.10, "lon_min": 106.35, "lon_max": 107.05}


class InvalidImage(ValueError):
    """File bukan gambar yang bisa dibaca."""


@dataclass(frozen=True)
class CleanPhoto:
    data: bytes                              # JPEG tanpa metadata
    content_type: str                        # selalu "image/jpeg"
    ext: str                                 # selalu "jpg"
    gps: Optional[tuple[float, float]]       # (lat, lon) dari EXIF, kalau ada & valid


def _to_degrees(value) -> float:
    d, m, s = (float(x) for x in value)
    return d + m / 60.0 + s / 3600.0


def read_exif_gps(img: Image.Image) -> Optional[tuple[float, float]]:
    try:
        gps = img.getexif().get_ifd(GPS_IFD)
        if not gps or 2 not in gps or 4 not in gps:
            return None
        lat = _to_degrees(gps[2])
        lon = _to_degrees(gps[4])
        if str(gps.get(1, "N")).upper().startswith("S"):
            lat = -lat
        if str(gps.get(3, "E")).upper().startswith("W"):
            lon = -lon
    except Exception:
        return None
    if not (math.isfinite(lat) and math.isfinite(lon)) or (lat == 0 and lon == 0):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return round(lat, 6), round(lon, 6)


def in_jakarta(lat: float, lon: float) -> bool:
    b = JAKARTA_BOUNDS
    return b["lat_min"] <= lat <= b["lat_max"] and b["lon_min"] <= lon <= b["lon_max"]


def clean_photo(data: bytes) -> CleanPhoto:
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception as e:  # termasuk DecompressionBombError
        raise InvalidImage(str(e)) from e

    gps = read_exif_gps(img)

    img = ImageOps.exif_transpose(img)          # putar tegak sebelum Orientation dibuang
    img.thumbnail((MAX_SIDE_PX, MAX_SIDE_PX))   # hanya mengecilkan, tidak membesarkan

    if img.mode in ("RGBA", "LA", "P"):
        rgba = img.convert("RGBA")
        rgb = Image.new("RGB", rgba.size, (255, 255, 255))
        rgb.paste(rgba, mask=rgba.split()[-1])
    else:
        rgb = img.convert("RGB")

    # Gambar baru dari piksel saja -> tidak ada info/metadata yang terbawa.
    clean = Image.new("RGB", rgb.size)
    clean.paste(rgb)
    out = io.BytesIO()
    clean.save(out, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    return CleanPhoto(data=out.getvalue(), content_type="image/jpeg", ext="jpg", gps=gps)
