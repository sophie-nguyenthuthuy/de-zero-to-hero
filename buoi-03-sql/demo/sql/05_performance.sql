-- =====================================================================
-- Buổi 3 — 05_performance.sql
-- EXPLAIN ANALYZE trước/sau index, ANALYZE, pg_stat_user_indexes,
-- demo partial index. Chạy: make perf
-- =====================================================================
\pset pager off
\timing on

\echo '############ PHẦN A: composite index (branch_id, scheduled_at) ############'

\echo '-- A0. Bỏ composite index để đo baseline --'
DROP INDEX IF EXISTS idx_appt_branch_time;
ANALYZE appointments;

\echo '-- A1. EXPLAIN ANALYZE KHI CHƯA CÓ composite index (kỳ vọng Seq Scan) --'
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF)
SELECT count(*)
FROM appointments
WHERE branch_id = 1
  AND scheduled_at >= TIMESTAMPTZ '2024-03-01'
  AND scheduled_at <  TIMESTAMPTZ '2024-06-01';

\echo '-- A2. Tạo lại composite index --'
CREATE INDEX idx_appt_branch_time ON appointments(branch_id, scheduled_at);
ANALYZE appointments;

\echo '-- A3. EXPLAIN ANALYZE SAU KHI CÓ index (kỳ vọng Index Scan / Bitmap) --'
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF)
SELECT count(*)
FROM appointments
WHERE branch_id = 1
  AND scheduled_at >= TIMESTAMPTZ '2024-03-01'
  AND scheduled_at <  TIMESTAMPTZ '2024-06-01';

\echo '############ PHẦN B: partial index cho lịch chưa hoàn thành ############'

\echo '-- B1. EXPLAIN: chỉ lấy status = scheduled (partial index idx_appt_open) --'
EXPLAIN (ANALYZE, COSTS OFF)
SELECT appointment_id, scheduled_at
FROM appointments
WHERE status = 'scheduled'
ORDER BY scheduled_at
LIMIT 20;

\echo '############ PHẦN C: GIN trgm tìm gần đúng tên ############'
\echo '-- C1. EXPLAIN: ILIKE dùng được idx_patients_name_trgm --'
EXPLAIN (ANALYZE, COSTS OFF)
SELECT patient_id, full_name
FROM patients
WHERE full_name ILIKE '%Trần%';

\echo '############ PHẦN D: thống kê sử dụng index ############'
\timing off
\echo '-- D1. pg_stat_user_indexes: số lần index được quét (relname/indexrelname) --'
SELECT relname        AS table_name,
       indexrelname   AS index_name,
       idx_scan       AS so_lan_quet,
       idx_tup_read,
       idx_tup_fetch
FROM pg_stat_user_indexes
WHERE schemaname = 'public'
ORDER BY idx_scan DESC, index_name;

\echo '-- D2. Kích thước index (để so partial vs full) --'
SELECT indexrelname AS index_name,
       pg_size_pretty(pg_relation_size(indexrelid)) AS kich_thuoc
FROM pg_stat_user_indexes
WHERE schemaname = 'public'
ORDER BY pg_relation_size(indexrelid) DESC;

-- Hết 05_performance.sql
