from fastapi import APIRouter, Response

from app.services import wilayah

router = APIRouter()


@router.get("/kelurahan")
def list_kelurahan(response: Response):
    """Daftar resmi kelurahan DKI Jakarta. Data publik (tanpa login)."""
    response.headers["Cache-Control"] = "public, max-age=86400"
    return {
        **wilayah.summary(),
        "kelurahan": [
            {"kode": r["kode"], "kelurahan": r["kelurahan"], "kecamatan": r["kecamatan"], "kota": r["kota"]}
            for r in wilayah.all_kelurahan()
        ],
    }
