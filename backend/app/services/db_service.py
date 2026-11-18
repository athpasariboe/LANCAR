"""
Akses data ke Supabase (Postgres via PostgREST + Storage) memakai secret /
service role key dari backend/.env. Key ini melewati Row Level Security, jadi
HANYA dipakai di backend; setiap route wajib cek login & role dulu (app/auth.py).

Tabel dan bucket dibuat oleh supabase/001_init.sql.
"""
import os
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlparse

import httpx

PHOTO_BUCKET = "report-photos"

# Kolom yang boleh keluar ke frontend. user_id, photo_path, handled_by sengaja
# tidak ikut: frontend tidak butuh, dan makin sedikit data pribadi makin aman.
REPORT_COLUMNS = (
    "id,kelurahan_kode,kelurahan,kecamatan,latitude,longitude,location_source,blockage_percentage,severity_class,"
    "waste_type,confidence_score,risk_level,reporter_note,status,created_at,handled_at"
)


class DatabaseError(RuntimeError):
    """Supabase tidak bisa dihubungi atau menolak permintaan."""


class DatabaseNotConfigured(DatabaseError):
    """SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY belum diisi."""


def supabase_url() -> str:
    """Hanya 'https://<ref>.supabase.co' — path seperti '/rest/v1/' dibuang."""
    parsed = urlparse(os.getenv("SUPABASE_URL", "").strip())
    if not parsed.scheme or not parsed.netloc:
        raise DatabaseNotConfigured("SUPABASE_URL belum diisi di backend/.env")
    return f"{parsed.scheme}://{parsed.netloc}"


def _service_key() -> str:
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not key:
        raise DatabaseNotConfigured("SUPABASE_SERVICE_ROLE_KEY belum diisi di backend/.env")
    return key


_client: Optional[httpx.Client] = None


def _http() -> httpx.Client:
    global _client
    if _client is None:
        key = _service_key()
        headers = {"apikey": key}
        # Key lama (JWT 'service_role') juga harus dikirim sebagai Bearer.
        # Key baru 'sb_secret_...' cukup lewat header apikey.
        if key.startswith("eyJ"):
            headers["Authorization"] = f"Bearer {key}"
        _client = httpx.Client(base_url=supabase_url(), headers=headers, timeout=15.0)
    return _client


def _check(resp: httpx.Response, action: str) -> httpx.Response:
    if resp.status_code >= 400:
        raise DatabaseError(f"{action} gagal (HTTP {resp.status_code}): {resp.text[:300]}")
    return resp


def _request(method: str, url: str, action: str, **kwargs) -> httpx.Response:
    try:
        resp = _http().request(method, url, **kwargs)
    except httpx.HTTPError as e:
        raise DatabaseError(f"{action} gagal: tidak bisa terhubung ke Supabase ({e.__class__.__name__})") from e
    return _check(resp, action)


def to_api(row: dict) -> dict:
    """Bentuk record yang dipakai frontend (field waktu bernama 'timestamp')."""
    out = dict(row)
    out["timestamp"] = out.pop("created_at", None)
    return out


# ── Profiles ────────────────────────────────────────────────────────────────

def get_role(user_id: str) -> Optional[str]:
    resp = _request("GET", "/rest/v1/profiles", "Membaca profil",
                    params={"select": "role", "id": f"eq.{user_id}"})
    rows = resp.json()
    return rows[0]["role"] if rows else None


def get_auth_user_id(access_token: str) -> Optional[str]:
    """Cek token ke Supabase Auth (dipakai untuk project dengan JWT secret lama / HS256)."""
    try:
        resp = _http().get("/auth/v1/user", headers={"Authorization": f"Bearer {access_token}"})
    except httpx.HTTPError as e:
        raise DatabaseError(f"Cek login gagal: tidak bisa terhubung ke Supabase ({e.__class__.__name__})") from e
    if resp.status_code in (401, 403):
        return None
    return _check(resp, "Cek login").json().get("id")


# ── Reports ─────────────────────────────────────────────────────────────────

def insert_report(row: dict) -> dict:
    resp = _request("POST", "/rest/v1/reports", "Menyimpan laporan",
                    params={"select": REPORT_COLUMNS}, json=row,
                    headers={"Prefer": "return=representation"})
    return to_api(resp.json()[0])


def report_id_exists(report_id: str) -> bool:
    resp = _request("GET", "/rest/v1/reports", "Membaca laporan",
                    params={"select": "id", "id": f"eq.{report_id}"})
    return bool(resp.json())


def list_reports(*, user_id: Optional[str] = None, kelurahan: Optional[str] = None,
                 limit: Optional[int] = None) -> tuple[list[dict], int]:
    """Laporan terbaru dulu. Mengembalikan (data, total keseluruhan yang cocok)."""
    params = {"select": REPORT_COLUMNS, "order": "created_at.desc"}
    if user_id:
        params["user_id"] = f"eq.{user_id}"
    if kelurahan:
        params["kelurahan"] = f"ilike.{kelurahan}"
    if limit:
        params["limit"] = str(limit)
    resp = _request("GET", "/rest/v1/reports", "Membaca laporan", params=params,
                    headers={"Prefer": "count=exact"})
    rows = [to_api(r) for r in resp.json()]
    # Content-Range: "0-49/123" -> total 123
    total_part = resp.headers.get("content-range", "").split("/")[-1]
    total = int(total_part) if total_part.isdigit() else len(rows)
    return rows, total


def mark_handled(report_id: str, handled_by: str) -> Optional[dict]:
    resp = _request("PATCH", "/rest/v1/reports", "Memperbarui laporan",
                    params={"id": f"eq.{report_id}", "select": REPORT_COLUMNS},
                    json={"status": "handled",
                          "handled_at": datetime.now(timezone.utc).isoformat(),
                          "handled_by": handled_by},
                    headers={"Prefer": "return=representation"})
    rows = resp.json()
    return to_api(rows[0]) if rows else None


# ── Photos (Supabase Storage, bucket privat) ─────────────────────────────────

def upload_photo(path: str, data: bytes, content_type: str, *, overwrite: bool = False) -> str:
    _request("POST", f"/storage/v1/object/{PHOTO_BUCKET}/{path}", "Mengunggah foto",
             content=data, headers={"Content-Type": content_type,
                                    "x-upsert": "true" if overwrite else "false"})
    return path


def download_photo(path: str) -> bytes:
    return _request("GET", f"/storage/v1/object/{PHOTO_BUCKET}/{path}", "Mengunduh foto").content


def list_photo_paths() -> list[tuple[str, str]]:
    """(report id, photo_path) untuk semua laporan yang punya foto."""
    resp = _request("GET", "/rest/v1/reports", "Membaca laporan",
                    params={"select": "id,photo_path", "photo_path": "not.is.null"})
    return [(r["id"], r["photo_path"]) for r in resp.json()]


def set_photo_path(report_id: str, photo_path: str) -> None:
    _request("PATCH", "/rest/v1/reports", "Memperbarui laporan",
             params={"id": f"eq.{report_id}"}, json={"photo_path": photo_path})


def delete_photo(path: str) -> None:
    try:
        _request("DELETE", f"/storage/v1/object/{PHOTO_BUCKET}/{path}", "Menghapus foto")
    except DatabaseError as e:
        print(f"⚠️  {e}")
