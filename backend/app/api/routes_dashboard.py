from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends

from app.auth import require_dlh
from app.models.schemas import (
    AlertNotification,
    DashboardSummary,
    FloodRiskScore,
    MaintenanceTask,
)
from app.services import db_service, priority

# Seluruh dashboard hanya untuk petugas DLH.
router = APIRouter(dependencies=[Depends(require_dlh)])
WIB = timezone(timedelta(hours=7))

LEVEL_ID = {"low": "rendah", "moderate": "sedang", "high": "tinggi", "critical": "kritis"}
QUEUE_SIZE = 10
P1_MIN_PRIORITY = 3.0  # mis. "sangat tersumbat" di mana saja, atau "tersumbat" di wilayah rawan banjir


@router.get("/")
def dashboard_root():
    return {"module": "dashboard", "status": "ready"}


@router.get("/summary", response_model=DashboardSummary)
def get_dashboard_summary():
    reports, _ = db_service.list_reports()
    now = datetime.now(WIB)
    today_str = now.strftime("%Y-%m-%d")

    # ── Kartu angka ──────────────────────────────────────────
    open_reports = [r for r in reports if r.get("status") != "handled"]
    total_completed_today = len([
        r for r in reports
        if r.get("status") == "handled"
        and r.get("handled_at")
        and datetime.fromisoformat(r["handled_at"]).astimezone(WIB).strftime("%Y-%m-%d") == today_str
    ])

    # ── Skor per kelurahan (formula tetap) ───────────────────
    with_data, no_data = priority.area_scores(reports)
    risk_scores = [FloodRiskScore(**a) for a in with_data]
    high_areas = [a for a in with_data if a["risk_level"] in ("high", "critical")]

    # ── Peringatan: kelurahan dengan level tinggi/kritis ─────
    active_alerts = [
        AlertNotification(
            alert_id=f"ALERT-{a['kelurahan_kode']}",
            kelurahan=a["kelurahan"],
            risk_score=a["risk_score"],
            risk_level=a["risk_level"],
            message=(f"Risiko {LEVEL_ID[a['risk_level']]} — skor {a['risk_score']:g}/100, "
                     f"{a['open_reports']} laporan belum ditangani"
                     + (" (wilayah rawan " + "/".join(a["flood_prone_categories"]) + ")" if a["flood_prone"] else "")),
            triggered_at=now,
            is_acknowledged=False,
        )
        for a in high_areas
    ]

    # ── Antrian pemeliharaan: kasus terbuka, urut prioritas formula ──
    ranked = []
    for r in open_reports:
        p = priority.case_priority(r["severity_class"], 1, r.get("kelurahan_kode"))
        if p["priority"] > 0:
            ranked.append((p, r))
    ranked.sort(key=lambda pr: (-pr[0]["priority"], pr[1].get("timestamp") or ""))

    maintenance_queue = [
        MaintenanceTask(
            task_id=r["id"],
            priority=1 if p["priority"] >= P1_MIN_PRIORITY else 2,
            priority_score=p["priority"],
            priority_explanation=(f"{p['severity_weight']} × {p['confirmation_factor']:g} × "
                                  f"{p['flood_prone_factor']:g} = {p['priority']:g}"),
            kelurahan=r.get("kelurahan", "-"),
            location_detail=r.get("reporter_note") or f"Titik laporan warga — {r.get('kelurahan', '-')}",
            latitude=r.get("latitude", 0.0),
            longitude=r.get("longitude", 0.0),
            severity_class=r["severity_class"],
            blockage_percentage=r.get("blockage_percentage", 0.0),
            assigned_team=None,
            status="pending",
            created_at=r.get("timestamp") or now,
        )
        for p, r in ranked[:QUEUE_SIZE]
    ]

    return DashboardSummary(
        total_active_blockages=len(open_reports),
        total_high_risk_areas=len(high_areas),
        total_completed_today=total_completed_today,
        total_citizen_reports=len(reports),
        risk_scores=risk_scores,
        no_data_count=len(no_data),
        total_kelurahan=len(with_data) + len(no_data),
        active_alerts=active_alerts,
        maintenance_queue=maintenance_queue,
        formula=priority.formula_description(),
        last_updated=now,
    )
