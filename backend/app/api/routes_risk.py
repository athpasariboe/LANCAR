from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException

from app.auth import require_dlh
from app.services import db_service, priority, wilayah

# Skor risiko hanya untuk petugas DLH.
router = APIRouter(dependencies=[Depends(require_dlh)])
WIB = timezone(timedelta(hours=7))


@router.get("/")
def risk_root():
    return {"module": "risk", "status": "ready", "formula": priority.formula_description()}


@router.get("/all")
def get_all_risk_scores():
    """
    Skor semua kelurahan dari formula tetap.
    - data: kelurahan yang punya laporan, urut dari skor tertinggi.
    - belum_ada_data: kelurahan resmi tanpa laporan (tidak diberi angka).
    """
    reports, _ = db_service.list_reports()
    with_data, no_data = priority.area_scores(reports)
    return {
        "total": len(with_data),
        "data": with_data,
        "belum_ada_data": [{"kelurahan_kode": a["kelurahan_kode"], "kelurahan": a["kelurahan"],
                            "kecamatan": a["kecamatan"]} for a in no_data],
        "total_kelurahan": len(with_data) + len(no_data),
        "formula": priority.formula_description(),
        "last_updated": datetime.now(WIB).isoformat(),
    }


@router.get("/score/{kelurahan_kode}")
def get_risk_score(kelurahan_kode: str):
    """Skor satu kelurahan (kode Kepmendagri, mis. 31.72.01.1005)."""
    if not wilayah.get(kelurahan_kode):
        raise HTTPException(status_code=404, detail="Kelurahan tidak dikenal.")
    reports, _ = db_service.list_reports()
    with_data, no_data = priority.area_scores(r for r in reports if r.get("kelurahan_kode") == kelurahan_kode)
    area = next(a for a in with_data + no_data if a["kelurahan_kode"] == kelurahan_kode)
    return {**area, "last_updated": datetime.now(WIB).isoformat()}
