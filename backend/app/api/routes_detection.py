from datetime import datetime, timezone, timedelta
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile

from app.auth import CurrentUser, get_current_user, require_dlh
from app.models.schemas import UploadResponse
from app.services import db_service
from app.services.yolo_service import detect_blockage
from app.utils.image_preprocess import preprocess_image

router = APIRouter()
WIB = timezone(timedelta(hours=7))

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_NOTE_CHARS = 500
# content type -> (content type baku, ekstensi file)
ALLOWED_TYPES = {
    "image/jpeg": ("image/jpeg", "jpg"),
    "image/jpg":  ("image/jpeg", "jpg"),
    "image/png":  ("image/png", "png"),
}


def _risk_level(blockage_pct: float) -> str:
    if blockage_pct < 25:
        return "low"
    if blockage_pct < 50:
        return "moderate"
    if blockage_pct < 75:
        return "high"
    return "critical"


def _new_report_id() -> str:
    for _ in range(5):
        candidate = uuid.uuid4().hex[:8].upper()
        if not db_service.report_id_exists(candidate):
            return candidate
    raise HTTPException(status_code=500, detail="Gagal membuat ID laporan. Coba lagi.")


@router.post("/upload", response_model=UploadResponse)
async def upload_drainage_photo(
    file:          UploadFile     = File(...),
    latitude:      float          = Form(..., ge=-90, le=90),
    longitude:     float          = Form(..., ge=-180, le=180),
    kelurahan:     str            = Form(..., min_length=1, max_length=100),
    kecamatan:     str            = Form(..., min_length=1, max_length=100),
    reporter_note: Optional[str]  = Form(None),
    user:          CurrentUser    = Depends(get_current_user),
):
    """Warga (atau petugas) yang sudah login mengirim foto drainase.
    Identitas pelapor diambil dari token login, bukan dari form."""
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail="Format file tidak didukung. Gunakan JPG atau PNG.")
    content_type, ext = ALLOWED_TYPES[file.content_type]

    contents = await file.read()
    if len(contents) > MAX_FILE_BYTES:
        raise HTTPException(status_code=400, detail="Ukuran file terlalu besar. Maksimal 5MB.")

    note = (reporter_note or "").strip() or None
    if note and len(note) > MAX_NOTE_CHARS:
        raise HTTPException(status_code=400, detail=f"Catatan terlalu panjang. Maksimal {MAX_NOTE_CHARS} karakter.")

    try:
        processed = preprocess_image(contents)
    except Exception:
        raise HTTPException(status_code=400, detail="File bukan gambar yang valid.")

    try:
        result = detect_blockage(processed)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gagal memproses gambar: {e}")

    blockage_pct = result["blockage_percentage"]
    risk_level = _risk_level(blockage_pct)

    detection_id = _new_report_id()
    photo_path = f"{user.id}/{detection_id}.{ext}"
    db_service.upload_photo(photo_path, contents, content_type)

    try:
        db_service.insert_report({
            "id":                  detection_id,
            "user_id":             user.id,
            "kelurahan":           kelurahan.strip(),
            "kecamatan":           kecamatan.strip(),
            "latitude":            latitude,
            "longitude":           longitude,
            "blockage_percentage": blockage_pct,
            "severity_class":      result["severity_class"],
            "waste_type":          result.get("waste_type"),
            "confidence_score":    result.get("confidence_score"),
            "risk_level":          risk_level,
            "reporter_note":       note,
            "photo_path":          photo_path,
        })
    except Exception:
        db_service.delete_photo(photo_path)
        raise

    return UploadResponse(
        success=True,
        message=f"Foto berhasil diproses. Tingkat sumbatan: {blockage_pct:.1f}%",
        detection_id=detection_id,
        blockage_percentage=blockage_pct,
        severity_class=result["severity_class"],
        risk_level=risk_level,
    )


@router.get("/history")
def get_history(
    limit: int = Query(50, ge=1, le=1000),
    mine: bool = False,
    user: CurrentUser = Depends(get_current_user),
):
    """
    Riwayat laporan.
    - Warga: selalu hanya laporan miliknya sendiri.
    - Petugas DLH: semua laporan (atau hanya miliknya dengan ?mine=true).
    Tidak ada email atau identitas pelapor di respons.
    """
    own_only = mine or not user.is_dlh
    rows, total = db_service.list_reports(user_id=user.id if own_only else None, limit=limit)
    return {"total": total, "data": rows}


@router.get("/history/{kelurahan}")
def get_history_by_kelurahan(
    kelurahan: str,
    limit: int = Query(20, ge=1, le=1000),
    _: CurrentUser = Depends(require_dlh),
):
    rows, total = db_service.list_reports(kelurahan=kelurahan, limit=limit)
    return {"kelurahan": kelurahan, "total": total, "data": rows}


@router.get("/stats")
def get_stats(_: CurrentUser = Depends(require_dlh)):
    rows, _total = db_service.list_reports()
    return {
        "total_detections_today": len(rows),
        "severely_blocked": len([r for r in rows if r["severity_class"] == "severely_blocked"]),
        "blocked":          len([r for r in rows if r["severity_class"] == "blocked"]),
        "partial":          len([r for r in rows if r["severity_class"] == "partial"]),
        "clear":            len([r for r in rows if r["severity_class"] == "clear"]),
        "last_updated":     datetime.now(WIB).isoformat(),
    }


@router.patch("/history/{detection_id}/handled")
def mark_as_handled(detection_id: str, user: CurrentUser = Depends(require_dlh)):
    updated = db_service.mark_handled(detection_id, handled_by=user.id)
    if not updated:
        raise HTTPException(status_code=404, detail="Laporan tidak ditemukan")
    return {"success": True, "message": f"Laporan {detection_id} ditandai sebagai ditangani"}
