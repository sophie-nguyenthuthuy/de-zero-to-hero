-- =====================================================================
-- Buổi 3 — 02_indexes.sql
-- Chiến lược index: btree đơn, composite, partial, GIN trgm.
-- Idempotent nhờ IF NOT EXISTS.
-- =====================================================================

-- 1) B-tree đơn cho các khoá ngoại hay JOIN ---------------------------
CREATE INDEX IF NOT EXISTS idx_doctors_specialty   ON doctors(specialty_id);
CREATE INDEX IF NOT EXISTS idx_doctors_branch      ON doctors(branch_id);
CREATE INDEX IF NOT EXISTS idx_patients_home       ON patients(home_branch);
CREATE INDEX IF NOT EXISTS idx_appt_patient        ON appointments(patient_id);
CREATE INDEX IF NOT EXISTS idx_appt_doctor         ON appointments(doctor_id);

-- 2) Composite index: lọc theo chi nhánh + thời gian (báo cáo doanh thu)
--    Thứ tự cột: branch_id (equality) trước, scheduled_at (range) sau.
CREATE INDEX IF NOT EXISTS idx_appt_branch_time
    ON appointments(branch_id, scheduled_at);

-- 3) Partial index: chỉ các lịch CHƯA hoàn thành (hàng chờ vận hành).
--    Nhỏ gọn hơn nhiều so với index toàn bảng.
CREATE INDEX IF NOT EXISTS idx_appt_open
    ON appointments(scheduled_at)
    WHERE status = 'scheduled';

-- 4) Partial index cho hoá đơn chưa thanh toán (công nợ).
CREATE INDEX IF NOT EXISTS idx_invoices_unpaid
    ON invoices(appointment_id)
    WHERE paid = FALSE;

-- 5) GIN trgm: tìm gần đúng tên bệnh nhân (ILIKE '%nguyen%').
CREATE INDEX IF NOT EXISTS idx_patients_name_trgm
    ON patients USING gin (full_name gin_trgm_ops);

-- 6) Hỗ trợ JOIN invoice -> appointment theo thời gian báo cáo.
CREATE INDEX IF NOT EXISTS idx_invoices_issued ON invoices(issued_at);

-- Hết 02_indexes.sql
