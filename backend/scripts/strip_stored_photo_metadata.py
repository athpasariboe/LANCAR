"""
Hapus metadata (GPS, kamera, waktu, dll.) dari foto yang SUDAH tersimpan di
bucket 'report-photos' — untuk laporan yang diunggah sebelum fix #3.
Lokasi laporan tidak diubah. Aman dijalankan berulang kali.

Jalankan dari folder backend/:
    venv\\Scripts\\python.exe scripts\\strip_stored_photo_metadata.py
"""
import os
import sys

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND_DIR)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(BACKEND_DIR, ".env"))

from PIL import Image  # noqa: E402
import io  # noqa: E402

from app.services import db_service  # noqa: E402
from app.utils.photo_privacy import clean_photo  # noqa: E402


def has_metadata(data: bytes) -> bool:
    img = Image.open(io.BytesIO(data))
    return bool(img.getexif()) or any(k in img.info for k in ("exif", "xmp", "XML:com.adobe.xmp", "comment", "icc_profile"))


def main() -> None:
    photos = db_service.list_photo_paths()
    print(f"{len(photos)} foto laporan ditemukan.")
    cleaned = 0
    for report_id, path in photos:
        try:
            original = db_service.download_photo(path)
        except db_service.DatabaseError as e:
            print(f"  {report_id}: gagal diunduh ({e})")
            continue
        if not has_metadata(original) and path.endswith(".jpg"):
            print(f"  {report_id}: sudah bersih")
            continue

        photo = clean_photo(original)
        new_path = path.rsplit(".", 1)[0] + "." + photo.ext
        db_service.upload_photo(new_path, photo.data, photo.content_type, overwrite=True)
        if new_path != path:
            db_service.set_photo_path(report_id, new_path)
            db_service.delete_photo(path)
        cleaned += 1
        print(f"  {report_id}: dibersihkan (GPS di file: {'ada' if photo.gps else 'tidak ada'}, "
              f"{len(original) // 1024} KB -> {len(photo.data) // 1024} KB)")
    print(f"Selesai: {cleaned} foto dibersihkan.")


if __name__ == "__main__":
    main()
