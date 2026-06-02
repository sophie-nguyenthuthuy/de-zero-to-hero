-- =====================================================================
-- Buổi 3 — 04_queries.sql
-- 12+ truy vấn phân tích: DATE_TRUNC, LAG, RANK, window, CTE, cohort...
-- Chạy: make queries  (psql -f sql/04_queries.sql)
-- Mỗi truy vấn có \echo tiêu đề để dễ đọc output.
-- =====================================================================
\pset pager off

\echo '== Q1. Doanh thu theo tháng & chi nhánh (DATE_TRUNC) =='
SELECT b.code AS chi_nhanh,
       DATE_TRUNC('month', i.issued_at)::date AS thang,
       SUM(i.total_amount) AS doanh_thu
FROM invoices i
JOIN appointments a ON a.appointment_id = i.appointment_id
JOIN branches b     ON b.branch_id = a.branch_id
GROUP BY b.code, DATE_TRUNC('month', i.issued_at)
ORDER BY b.code, thang
LIMIT 15;

\echo '== Q2. Tăng trưởng doanh thu MoM toàn hệ thống (LAG) =='
WITH m AS (
    SELECT DATE_TRUNC('month', issued_at)::date AS thang,
           SUM(total_amount) AS doanh_thu
    FROM invoices
    GROUP BY 1
)
SELECT thang,
       doanh_thu,
       LAG(doanh_thu) OVER (ORDER BY thang) AS thang_truoc,
       round(100.0 * (doanh_thu - LAG(doanh_thu) OVER (ORDER BY thang))
             / NULLIF(LAG(doanh_thu) OVER (ORDER BY thang), 0), 1) AS mom_pct
FROM m
ORDER BY thang;

\echo '== Q3. Top bác sĩ theo doanh thu, RANK trong từng chuyên khoa =='
SELECT * FROM (
    SELECT s.name AS chuyen_khoa,
           d.full_name AS bac_si,
           SUM(i.total_amount) AS doanh_thu,
           RANK() OVER (PARTITION BY s.specialty_id
                        ORDER BY SUM(i.total_amount) DESC) AS hang
    FROM invoices i
    JOIN appointments a ON a.appointment_id = i.appointment_id
    JOIN doctors d      ON d.doctor_id = a.doctor_id
    JOIN specialties s  ON s.specialty_id = d.specialty_id
    GROUP BY s.specialty_id, s.name, d.doctor_id, d.full_name
) t
WHERE hang <= 2
ORDER BY chuyen_khoa, hang;

\echo '== Q4. Tỉ lệ tái khám (follow-up) trên tổng lượt completed =='
SELECT round(100.0 * COUNT(*) FILTER (WHERE is_follow_up)
             / NULLIF(COUNT(*), 0), 1) AS ti_le_tai_kham_pct,
       COUNT(*) AS tong_completed
FROM appointments
WHERE status = 'completed';

\echo '== Q5. No-show rate theo chi nhánh =='
SELECT b.code AS chi_nhanh,
       COUNT(*) AS tong_lich,
       COUNT(*) FILTER (WHERE a.status = 'no_show') AS so_no_show,
       round(100.0 * COUNT(*) FILTER (WHERE a.status = 'no_show')
             / NULLIF(COUNT(*), 0), 1) AS no_show_pct
FROM appointments a
JOIN branches b ON b.branch_id = a.branch_id
GROUP BY b.code
ORDER BY no_show_pct DESC;

\echo '== Q6. Phân bố lượt khám theo chuyên khoa =='
SELECT s.name AS chuyen_khoa,
       COUNT(*) AS so_luot,
       round(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM appointments a
JOIN doctors d     ON d.doctor_id = a.doctor_id
JOIN specialties s ON s.specialty_id = d.specialty_id
GROUP BY s.name
ORDER BY so_luot DESC;

\echo '== Q7. Running total doanh thu theo tháng (window SUM) =='
WITH m AS (
    SELECT DATE_TRUNC('month', issued_at)::date AS thang,
           SUM(total_amount) AS doanh_thu
    FROM invoices GROUP BY 1
)
SELECT thang, doanh_thu,
       SUM(doanh_thu) OVER (ORDER BY thang
                            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS luy_ke
FROM m ORDER BY thang;

\echo '== Q8. % đóng góp doanh thu mỗi chi nhánh (window over total) =='
SELECT b.code AS chi_nhanh,
       SUM(i.total_amount) AS doanh_thu,
       round(100.0 * SUM(i.total_amount) / SUM(SUM(i.total_amount)) OVER (), 1) AS pct_dong_gop
FROM invoices i
JOIN appointments a ON a.appointment_id = i.appointment_id
JOIN branches b     ON b.branch_id = a.branch_id
GROUP BY b.code
ORDER BY doanh_thu DESC;

\echo '== Q9. Cohort giữ chân bệnh nhân theo tháng đăng ký =='
-- cohort = tháng đăng ký; đo số bệnh nhân có lượt khám ở từng tháng sau đó
WITH cohort AS (
    SELECT patient_id, DATE_TRUNC('month', registered_at)::date AS cohort_month
    FROM patients
),
acts AS (
    SELECT DISTINCT a.patient_id,
           DATE_TRUNC('month', a.scheduled_at)::date AS act_month
    FROM appointments a
    WHERE a.status = 'completed'
)
SELECT c.cohort_month,
       COUNT(DISTINCT c.patient_id) AS size_cohort,
       COUNT(DISTINCT ac.patient_id) AS active_patients
FROM cohort c
LEFT JOIN acts ac ON ac.patient_id = c.patient_id
GROUP BY c.cohort_month
ORDER BY c.cohort_month
LIMIT 12;

\echo '== Q10. Bệnh nhân CHƯA TỪNG tái khám (LEFT JOIN / IS NULL) =='
SELECT COUNT(*) AS so_benh_nhan_chua_tai_kham
FROM patients p
LEFT JOIN appointments a
       ON a.patient_id = p.patient_id AND a.is_follow_up = TRUE
WHERE a.appointment_id IS NULL;

\echo '== Q11. Top 10 chẩn đoán phổ biến =='
SELECT icd_code, COUNT(*) AS so_lan
FROM diagnoses
GROUP BY icd_code
ORDER BY so_lan DESC, icd_code
LIMIT 10;

\echo '== Q12. Tuổi trung bình bệnh nhân theo giới tính (generated col) =='
SELECT gender, COUNT(*) AS so_luong, round(AVG(age_years), 1) AS tuoi_tb
FROM patients
GROUP BY gender
ORDER BY so_luong DESC;

\echo '== Q13. Tìm bệnh nhân gần đúng theo tên (pg_trgm ILIKE) =='
SELECT full_name, gender, age_years
FROM patients
WHERE full_name ILIKE '%Nguyễn%'
ORDER BY full_name
LIMIT 5;

\echo '== Q14. Khoảng cách giữa 2 lần khám của cùng bệnh nhân (LAG window) =='
SELECT * FROM (
    SELECT a.patient_id,
           a.scheduled_at::date AS lan_kham,
           a.scheduled_at::date
             - LAG(a.scheduled_at::date) OVER (PARTITION BY a.patient_id
                                               ORDER BY a.scheduled_at) AS so_ngay_cach
    FROM appointments a
    WHERE a.status = 'completed'
) t
WHERE so_ngay_cach IS NOT NULL
ORDER BY so_ngay_cach DESC
LIMIT 10;

-- Hết 04_queries.sql
