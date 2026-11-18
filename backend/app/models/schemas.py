from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


# ── REQUEST SCHEMAS ──────────────────────────────────────────

class DetectionRequest(BaseModel):
    """Data yang dikirim warga saat upload foto"""
    latitude: float
    longitude: float
    kelurahan: str
    kecamatan: str
    kota: str = "Jakarta"
    reporter_note: Optional[str] = None


# ── RESPONSE SCHEMAS ─────────────────────────────────────────

class BlockageResult(BaseModel):
    """Hasil deteksi YOLOv8 untuk satu titik drainase"""
    detection_id: str
    latitude: float
    longitude: float
    kelurahan: str
    blockage_percentage: float        # 0.0 - 100.0
    severity_class: str               # clear / partial / blocked / severely_blocked
    waste_type: Optional[str]         # organic / plastic / debris / mixed
    confidence_score: float           # 0.0 - 1.0
    timestamp: datetime
    image_url: Optional[str] = None


class FloodRiskScore(BaseModel):
    """Skor risiko per kelurahan dari formula tetap (app/services/priority.py)"""
    kelurahan_kode: str
    kelurahan: str
    kecamatan: str
    kota: str
    risk_score: Optional[float]       # 0.0 - 100.0; None = belum ada data
    risk_level: str                   # low / moderate / high / critical / no_data
    flood_prone: bool                 # ada di daftar rawan banjir/rob
    flood_prone_categories: List[str] # ['banjir'], ['rob'], keduanya, atau []
    total_reports: int
    open_reports: int                 # belum ditangani
    priority_points: Optional[float]  # jumlah prioritas kasus terbuka
    explanation: str                  # rincian perhitungan, mis. "10 × (3×1×1.5) = 45"


class AlertNotification(BaseModel):
    """Peringatan otomatis untuk petugas DLH"""
    alert_id: str
    kelurahan: str
    risk_score: float
    risk_level: str
    message: str
    triggered_at: datetime
    is_acknowledged: bool = False


class MaintenanceTask(BaseModel):
    """Tugas maintenance untuk antrian petugas lapangan"""
    task_id: str
    priority: int                     # 1 = tertinggi (P1/P2 untuk tampilan)
    priority_score: float             # prioritas kasus dari formula
    priority_explanation: str         # mis. "3 × 1 × 1.5 = 4.5"
    kelurahan: str
    location_detail: str
    latitude: float
    longitude: float
    severity_class: str
    blockage_percentage: float
    assigned_team: Optional[str] = None
    status: str = "pending"           # pending / in_progress / completed
    created_at: datetime


class DashboardSummary(BaseModel):
    """Ringkasan data untuk halaman utama dashboard DLH"""
    total_active_blockages: int
    total_high_risk_areas: int
    total_completed_today: int
    total_citizen_reports: int
    risk_scores: List[FloodRiskScore]     # hanya kelurahan yang punya laporan, urut skor
    no_data_count: int                    # kelurahan resmi tanpa laporan ("belum ada data")
    total_kelurahan: int
    active_alerts: List[AlertNotification]
    maintenance_queue: List[MaintenanceTask]
    formula: dict
    last_updated: datetime


# ── UPLOAD RESPONSE ──────────────────────────────────────────

class UploadResponse(BaseModel):
    """Response setelah warga upload foto"""
    success: bool
    message: str
    detection_id: Optional[str] = None
    blockage_percentage: Optional[float] = None
    severity_class: Optional[str] = None
    risk_level: Optional[str] = None
    location_source: Optional[str] = None  # gps / photo / default
