"""
Daftar resmi kelurahan DKI Jakarta (Kepmendagri No 300.2.2-2138 Tahun 2025).
Data dibangun oleh data/scripts/build_kelurahan.py ke data/wilayah/dki_kelurahan.json.
Satu-satunya sumber daftar wilayah untuk backend dan frontend.
"""
import json
import os
from functools import lru_cache
from typing import Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
DATA_PATH = os.path.join(BASE_DIR, "data", "wilayah", "dki_kelurahan.json")
FLOOD_PRONE_PATH = os.path.join(BASE_DIR, "data", "wilayah", "rawan_banjir.json")


@lru_cache(maxsize=1)
def _data() -> dict:
    with open(DATA_PATH, encoding="utf-8") as f:
        data = json.load(f)
    data["_by_kode"] = {row["kode"]: row for row in data["kelurahan"]}
    return data


@lru_cache(maxsize=1)
def _flood_prone() -> dict[str, list[str]]:
    """kode kelurahan -> kategori (['banjir'], ['rob'] atau keduanya)."""
    with open(FLOOD_PRONE_PATH, encoding="utf-8") as f:
        rows = json.load(f)["kelurahan"]
    by_kode = _data()["_by_kode"]
    for row in rows:
        official = by_kode.get(row["kode"])
        if not official or official["kelurahan"] != row["kelurahan"]:
            raise ValueError(f"rawan_banjir.json: {row['kode']} {row['kelurahan']} tidak cocok dengan daftar resmi")
    return {row["kode"]: row["kategori"] for row in rows}


def flood_prone_categories(kode: str) -> list[str]:
    return _flood_prone().get(kode, [])


def flood_prone_count() -> int:
    return len(_flood_prone())


def all_kelurahan() -> list[dict]:
    return _data()["kelurahan"]


def get(kode: str) -> Optional[dict]:
    return _data()["_by_kode"].get(kode)


def summary() -> dict:
    d = _data()
    return {"sumber": d["sumber"], "sumber_data": d["sumber_data"], "jumlah": d["jumlah"]}
