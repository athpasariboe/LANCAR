-- DRAIN-EYE: where each report's location came from (fix #3)
-- Run once in Supabase > SQL Editor after 001_init.sql. Safe to run again.
--
--   gps      : the citizen's browser/phone GPS at upload time
--   photo    : GPS read from the photo's EXIF metadata (browser GPS unavailable);
--              the metadata itself is removed before the photo is stored
--   default  : no location available; the point is only an approximation
--   NULL     : reports created before this column existed
alter table public.reports
  add column if not exists location_source text
  check (location_source in ('gps', 'photo', 'default'));
