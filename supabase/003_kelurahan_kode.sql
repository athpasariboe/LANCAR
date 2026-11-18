-- DRAIN-EYE: official kelurahan code on every report (fix #6)
-- Run once in Supabase > SQL Editor after 002. Safe to run again.
--
-- kelurahan_kode is the Kepmendagri code (No 300.2.2-2138 Tahun 2025),
-- e.g. '31.72.01.1001' = Kelurahan Penjaringan. The backend only accepts codes
-- from data/wilayah/dki_kelurahan.json and fills kelurahan/kecamatan names from
-- that list. NULL = report created before this column existed.
alter table public.reports
  add column if not exists kelurahan_kode text
  check (kelurahan_kode ~ '^31\.\d{2}\.\d{2}\.\d{4}$');

create index if not exists reports_kelurahan_kode_idx on public.reports (kelurahan_kode);
