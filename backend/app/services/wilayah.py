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


@lru_cache(maxsize=1)
def _data() -> dict:
    with open(DATA_PATH, encoding="utf-8") as f:
        data = json.load(f)
    data["_by_kode"] = {row["kode"]: row for row in data["kelurahan"]}
    return data


def all_kelurahan() -> list[dict]:
    return _data()["kelurahan"]


def get(kode: str) -> Optional[dict]:
    return _data()["_by_kode"].get(kode)


def summary() -> dict:
    d = _data()
    return {"sumber": d["sumber"], "sumber_data": d["sumber_data"], "jumlah": d["jumlah"]}
