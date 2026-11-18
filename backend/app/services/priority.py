"""
Formula prioritas & skor risiko (fix #4/#5) — tetap, transparan, tanpa angka acak.

Prinsip: AI hanya MENDESKRIPSIKAN foto (kelas keparahan). Prioritas dan skor
dihitung dari formula di bawah, sehingga hasilnya sama setiap kali dihitung dan
bisa dijelaskan langkah demi langkah ke petugas DLH.

  Prioritas kasus  = bobot keparahan x faktor konfirmasi x faktor rawan banjir
      bobot keparahan    : clear 0, partial 1, blocked 2, severely_blocked 3
      faktor konfirmasi  : 1 + log2(jumlah laporan untuk kasus yang sama)
      faktor rawan banjir: 1.5 kalau kelurahan ada di data/wilayah/rawan_banjir.json, selain itu 1.0

  Skor kelurahan   = min(100, 10 x jumlah prioritas kasus yang BELUM ditangani)
      level: < 25 rendah, < 50 sedang, < 75 tinggi, >= 75 kritis
      kelurahan tanpa laporan sama sekali -> "belum ada data" (bukan angka tebakan)

Sampai fitur penggabungan laporan ganda dibuat, setiap laporan dihitung sebagai
satu kasus dengan 1 konfirmasi.
"""
import math
from typing import Iterable, Optional

from app.services import wilayah

SEVERITY_WEIGHT = {"clear": 0, "partial": 1, "blocked": 2, "severely_blocked": 3}
SEVERITY_LABEL_ID = {"clear": "bersih", "partial": "sebagian", "blocked": "tersumbat",
                     "severely_blocked": "sangat tersumbat"}
FLOOD_PRONE_FACTOR = 1.5
POINTS_TO_SCORE = 10
MAX_SCORE = 100

# Label per laporan = terjemahan langsung kelas keparahan dari AI.
SEVERITY_RISK_LEVEL = {"clear": "low", "partial": "moderate", "blocked": "high",
                       "severely_blocked": "critical"}

NO_DATA = "no_data"


def confirmation_factor(confirmations: int) -> float:
    return 1.0 + math.log2(max(1, confirmations))


def score_to_level(score: float) -> str:
    if score >= 75:
        return "critical"
    if score >= 50:
        return "high"
    if score >= 25:
        return "moderate"
    return "low"


def case_priority(severity_class: str, confirmations: int = 1, kelurahan_kode: Optional[str] = None) -> dict:
    """Prioritas satu kasus beserta rinciannya."""
    weight = SEVERITY_WEIGHT[severity_class]
    conf = confirmation_factor(confirmations)
    categories = wilayah.flood_prone_categories(kelurahan_kode) if kelurahan_kode else []
    flood = FLOOD_PRONE_FACTOR if categories else 1.0
    return {
        "severity_weight": weight,
        "confirmations": confirmations,
        "confirmation_factor": round(conf, 3),
        "flood_prone_factor": flood,
        "flood_prone_categories": categories,
        "priority": round(weight * conf * flood, 2),
    }


def _fmt(x: float) -> str:
    return f"{x:g}"


def area_scores(reports: Iterable[dict]) -> tuple[list[dict], list[dict]]:
    """
    Skor semua kelurahan resmi dari daftar laporan.
    Mengembalikan (kelurahan dengan laporan, diurutkan prioritas; kelurahan tanpa laporan).
    """
    by_kode: dict[str, list[dict]] = {}
    for r in reports:
        if r.get("kelurahan_kode"):
            by_kode.setdefault(r["kelurahan_kode"], []).append(r)

    with_data, no_data = [], []
    for area in wilayah.all_kelurahan():
        kode = area["kode"]
        categories = wilayah.flood_prone_categories(kode)
        base = {
            "kelurahan_kode": kode,
            "kelurahan": area["kelurahan"],
            "kecamatan": area["kecamatan"],
            "kota": area["kota"],
            "flood_prone": bool(categories),
            "flood_prone_categories": categories,
        }
        rows = by_kode.get(kode, [])
        if not rows:
            no_data.append({**base, "risk_score": None, "risk_level": NO_DATA,
                            "total_reports": 0, "open_reports": 0, "priority_points": None,
                            "explanation": "Belum ada data: belum ada laporan warga dari kelurahan ini."})
            continue

        open_rows = [r for r in rows if r.get("status") != "handled"]
        cases = [case_priority(r["severity_class"], 1, kode) for r in open_rows]
        points = round(sum(c["priority"] for c in cases), 2)
        score = round(min(MAX_SCORE, POINTS_TO_SCORE * points), 1)

        if cases:
            terms = " + ".join(
                f"{c['severity_weight']}×{_fmt(c['confirmation_factor'])}×{_fmt(c['flood_prone_factor'])}"
                for c in sorted(cases, key=lambda c: -c["priority"])
            )
            capped = " (maks. 100)" if POINTS_TO_SCORE * points > MAX_SCORE else ""
            explanation = f"{POINTS_TO_SCORE} × ({terms}) = {_fmt(score)}{capped}"
        else:
            explanation = "Semua laporan sudah ditangani: skor 0."

        with_data.append({**base, "risk_score": score, "risk_level": score_to_level(score),
                          "total_reports": len(rows), "open_reports": len(open_rows),
                          "priority_points": points, "explanation": explanation})

    with_data.sort(key=lambda a: (-a["risk_score"], -a["open_reports"], a["kelurahan"]))
    return with_data, no_data


def formula_description() -> dict:
    """Ringkasan formula untuk ditampilkan di dashboard."""
    return {
        "prioritas_kasus": "bobot keparahan × faktor konfirmasi × faktor rawan banjir",
        "bobot_keparahan": SEVERITY_WEIGHT,
        "faktor_konfirmasi": "1 + log2(jumlah laporan kasus yang sama)",
        "faktor_rawan_banjir": FLOOD_PRONE_FACTOR,
        "jumlah_kelurahan_rawan": wilayah.flood_prone_count(),
        "skor_kelurahan": f"min({MAX_SCORE}, {POINTS_TO_SCORE} × jumlah prioritas kasus yang belum ditangani)",
        "level": {"low": "< 25", "moderate": "25–49", "high": "50–74", "critical": "≥ 75"},
    }
