import os
import sys

# Windows: saat output dialihkan (pipe/log file), Python memakai code page cp1252
# dan crash ketika mencetak emoji di pesan startup. Paksa UTF-8.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Baca backend/.env (kalau ada) sebelum modul lain membaca os.environ.
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

from app.api import routes_detection, routes_risk, routes_dashboard, routes_wilayah  # noqa: E402
from app.services.db_service import DatabaseError, DatabaseNotConfigured, supabase_url  # noqa: E402

try:
    supabase_url()
    if not os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip():
        raise DatabaseNotConfigured("SUPABASE_SERVICE_ROLE_KEY belum diisi di backend/.env")
except DatabaseNotConfigured as e:
    print(f"⚠️  {e} — login & laporan tidak akan berfungsi.")

app = FastAPI(
    title="LANCAR API",
    description="LANCAR — Lapor Saluran & Drainase Warga: laporan drainase tersumbat dari warga, analisis foto AI, dan prioritas penanganan DLH DKI Jakarta",
    version="1.0.0"
)

# Alamat frontend yang boleh memanggil API, dipisah koma. Contoh:
# ALLOWED_ORIGINS=http://localhost:5173,https://lancar-kita.vercel.app
ALLOWED_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(DatabaseError)
def database_error_handler(_request: Request, exc: DatabaseError):
    # Detail teknis hanya di log server; pengguna mendapat pesan umum.
    print(f"⚠️  {exc}")
    return JSONResponse(status_code=503,
                        content={"detail": "Layanan data sedang bermasalah. Coba lagi beberapa saat."})


app.include_router(routes_detection.router, prefix="/api/detection", tags=["Detection"])
app.include_router(routes_risk.router,      prefix="/api/risk",      tags=["Risk Score"])
app.include_router(routes_dashboard.router, prefix="/api/dashboard", tags=["Dashboard"])
app.include_router(routes_wilayah.router,   prefix="/api/wilayah",   tags=["Wilayah"])

@app.get("/")
def root():
    return {
        "status": "online",
        "project": "LANCAR",
        "version": "1.0.0",
        "docs": "/docs"
    }

@app.get("/health")
def health_check():
    return {"status": "healthy"}
