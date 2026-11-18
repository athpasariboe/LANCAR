"""
Bangun daftar resmi kelurahan DKI Jakarta (fix #6).

Sumber: kode wilayah Kepmendagri No 300.2.2-2138 Tahun 2025, dari repositori
github.com/cahyadsn/wilayah (lisensi MIT), dipatok ke satu commit supaya hasil
selalu sama. Output: data/wilayah/dki_kelurahan.json (di-commit; dipakai backend).

Jalankan dari folder root project:
    backend\\venv\\Scripts\\python.exe data\\scripts\\build_kelurahan.py
Opsi: --source <path ke wilayah.sql>  (pakai file lokal, tanpa download)
"""
import argparse
import collections
import json
import os
import re
import sys
import urllib.request

COMMIT = "d68e8d5516f969d1905d0b2940f20034becb0db7"
SOURCE_URL = f"https://raw.githubusercontent.com/cahyadsn/wilayah/{COMMIT}/db/wilayah.sql"
SOURCE_NOTE = "Kepmendagri No 300.2.2-2138 Tahun 2025"
PROVINCE = "31"  # DKI Jakarta

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_PATH = os.path.join(ROOT, "data", "wilayah", "dki_kelurahan.json")

ROW = re.compile(r"\('(\d{2}(?:\.\d{2}(?:\.\d{2}(?:\.\d{4})?)?)?)','([^']*)'\)")


def load_sql(path: str | None) -> str:
    if path:
        with open(path, encoding="utf-8") as f:
            return f.read()
    print(f"Mengunduh {SOURCE_URL}")
    req = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "drain-eye-build-script"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", help="path ke wilayah.sql yang sudah diunduh")
    args = ap.parse_args()

    sql = load_sql(args.source)
    if SOURCE_NOTE not in sql:
        sys.exit(f"Berhenti: file sumber tidak menyebut '{SOURCE_NOTE}'.")

    names = {code: name.strip() for code, name in ROW.findall(sql) if code.split(".")[0] == PROVINCE}
    kota = {c: n for c, n in names.items() if c.count(".") == 1}
    kecamatan = {c: n for c, n in names.items() if c.count(".") == 2}
    kelurahan = {c: n for c, n in names.items() if c.count(".") == 3}

    rows = []
    for code in sorted(kelurahan):
        kec_code = code.rsplit(".", 1)[0]
        kota_code = kec_code.rsplit(".", 1)[0]
        if kec_code not in kecamatan or kota_code not in kota:
            sys.exit(f"Berhenti: induk wilayah untuk {code} tidak ditemukan.")
        rows.append({
            "kode": code,
            "kelurahan": kelurahan[code],
            "kecamatan": kecamatan[kec_code],
            "kode_kecamatan": kec_code,
            "kota": kota[kota_code],
            "kode_kota": kota_code,
        })

    # Pemeriksaan: kode unik per baris, pasangan (kelurahan, kecamatan) unik.
    pairs = collections.Counter((r["kelurahan"].lower(), r["kecamatan"].lower()) for r in rows)
    dup_pairs = [p for p, n in pairs.items() if n > 1]
    if dup_pairs:
        sys.exit(f"Berhenti: pasangan kelurahan/kecamatan ganda: {dup_pairs}")

    print(f"DKI Jakarta: {len(kota)} kota/kabupaten, {len(kecamatan)} kecamatan, {len(rows)} kelurahan")
    for kc in sorted(kota):
        n_kec = sum(1 for c in kecamatan if c.startswith(kc + "."))
        n_kel = sum(1 for r in rows if r["kode_kota"] == kc)
        print(f"  {kc}  {kota[kc]:<32} {n_kec:>3} kecamatan  {n_kel:>3} kelurahan")
    same_name = [n for n, c in collections.Counter(r["kelurahan"] for r in rows).items() if c > 1]
    if same_name:
        print(f"Nama kelurahan yang dipakai di >1 kecamatan (dibedakan lewat kode): {same_name}")

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8", newline="\n") as f:
        json.dump({
            "sumber": SOURCE_NOTE,
            "sumber_data": f"https://github.com/cahyadsn/wilayah (MIT), commit {COMMIT[:12]}",
            "provinsi": "DKI Jakarta",
            "jumlah": {"kota": len(kota), "kecamatan": len(kecamatan), "kelurahan": len(rows)},
            "kelurahan": rows,
        }, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"Ditulis: {os.path.relpath(OUT_PATH, ROOT)}")


if __name__ == "__main__":
    main()
