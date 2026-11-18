"""
Cek login Supabase & role untuk setiap request.

Frontend mengirim header `Authorization: Bearer <access token Supabase>`.
- Token ES256/RS256 (project Supabase baru) dicek lokal dengan public key dari
  JWKS project: tanda tangan, masa berlaku, audience, issuer.
- Token HS256 (project lama dengan JWT secret) dicek ke endpoint Supabase Auth.
Role diambil dari tabel `profiles` (bukan dari token atau dari form), jadi
pengguna tidak bisa mengaku sebagai DLH.
"""
import time
from dataclasses import dataclass
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.services import db_service

DLH_ROLES = {"dlh_operator", "dlh_manager"}
ROLE_CACHE_SECONDS = 60

_bearer = HTTPBearer(auto_error=False)
_jwks_client: Optional[jwt.PyJWKClient] = None
_role_cache: dict[str, tuple[str, float]] = {}


@dataclass(frozen=True)
class CurrentUser:
    id: str
    role: str

    @property
    def is_dlh(self) -> bool:
        return self.role in DLH_ROLES


def _unauthorized(message: str = "Sesi login tidak valid atau sudah habis. Silakan masuk lagi.") -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=message,
                         headers={"WWW-Authenticate": "Bearer"})


def _jwks() -> jwt.PyJWKClient:
    global _jwks_client
    if _jwks_client is None:
        url = f"{db_service.supabase_url()}/auth/v1/.well-known/jwks.json"
        _jwks_client = jwt.PyJWKClient(url, cache_keys=True, lifespan=3600)
    return _jwks_client


def verify_token(token: str) -> str:
    """Kembalikan user id kalau token sah; lempar 401 kalau tidak."""
    try:
        alg = jwt.get_unverified_header(token).get("alg")
    except jwt.PyJWTError:
        raise _unauthorized()

    if alg == "HS256":
        user_id = db_service.get_auth_user_id(token)
        if not user_id:
            raise _unauthorized()
        return user_id

    try:
        signing_key = _jwks().get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256", "RS256"],
            audience="authenticated",
            issuer=f"{db_service.supabase_url()}/auth/v1",
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWKClientConnectionError as e:
        # Supabase tidak bisa dihubungi -> 503, bukan salah pengguna.
        raise db_service.DatabaseError(f"Gagal mengambil public key login Supabase: {e}") from e
    except jwt.PyJWTError:
        # Termasuk key id tidak dikenal, tanda tangan salah, token kedaluwarsa.
        raise _unauthorized()
    return claims["sub"]


def _role_for(user_id: str) -> Optional[str]:
    cached = _role_cache.get(user_id)
    if cached and cached[1] > time.monotonic():
        return cached[0]
    role = db_service.get_role(user_id)
    if role:
        _role_cache[user_id] = (role, time.monotonic() + ROLE_CACHE_SECONDS)
    return role


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
) -> CurrentUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized("Silakan masuk terlebih dahulu.")
    user_id = verify_token(credentials.credentials)
    role = _role_for(user_id)
    if not role:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Profil akun belum ada. Hubungi admin DRAIN-EYE.")
    return CurrentUser(id=user_id, role=role)


def require_dlh(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not user.is_dlh:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Hanya petugas DLH yang dapat mengakses data ini.")
    return user
