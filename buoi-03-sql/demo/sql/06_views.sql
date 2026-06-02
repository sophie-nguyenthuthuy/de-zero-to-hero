-- =====================================================================
-- Buổi 3 — 06_views.sql
-- View thường (v_monthly_revenue) + materialized view (v_doctor_kpi).
-- Materialized view cần REFRESH khi dữ liệu đổi (xem ghi chú cuối).
-- =====================================================================

-- 1) View doanh thu theo tháng & chi nhánh ---------------------------
CREATE OR REPLACE VIEW v_monthly_revenue AS
SELECT b.branch_id,
       b.code AS branch_code,
       DATE_TRUNC('month', i.issued_at)::date AS month,
       COUNT(*)              AS so_hoa_don,
       SUM(i.total_amount)   AS doanh_thu,
       SUM(i.bhyt_covered)   AS bhyt_chi_tra
FROM invoices i
JOIN appointments a ON a.appointment_id = i.appointment_id
JOIN branches b     ON b.branch_id = a.branch_id
GROUP BY b.branch_id, b.code, DATE_TRUNC('month', i.issued_at);

COMMENT ON VIEW v_monthly_revenue IS 'Doanh thu theo tháng x chi nhánh (view thường)';

-- 2) Materialized view: KPI bác sĩ -----------------------------------
DROP MATERIALIZED VIEW IF EXISTS v_doctor_kpi;
CREATE MATERIALIZED VIEW v_doctor_kpi AS
SELECT d.doctor_id,
       d.full_name,
       s.name AS specialty,
       b.code AS branch_code,
       COUNT(a.appointment_id)                                  AS tong_lich,
       COUNT(*) FILTER (WHERE a.status = 'completed')           AS so_completed,
       COUNT(*) FILTER (WHERE a.status = 'no_show')             AS so_no_show,
       COALESCE(SUM(i.total_amount), 0)                         AS doanh_thu
FROM doctors d
JOIN specialties s ON s.specialty_id = d.specialty_id
JOIN branches b    ON b.branch_id = d.branch_id
LEFT JOIN appointments a ON a.doctor_id = d.doctor_id
LEFT JOIN invoices i     ON i.appointment_id = a.appointment_id
GROUP BY d.doctor_id, d.full_name, s.name, b.code
WITH DATA;

-- Index trên materialized view để truy vấn nhanh
CREATE UNIQUE INDEX IF NOT EXISTS idx_doctor_kpi_pk ON v_doctor_kpi(doctor_id);

COMMENT ON MATERIALIZED VIEW v_doctor_kpi IS
  'KPI mỗi bác sĩ. GHI CHÚ: dữ liệu được "đóng băng"; sau khi seed/đổi dữ liệu '
  'phải làm mới bằng: REFRESH MATERIALIZED VIEW CONCURRENTLY v_doctor_kpi; '
  '(CONCURRENTLY cần unique index ở trên).';

-- Hết 06_views.sql
