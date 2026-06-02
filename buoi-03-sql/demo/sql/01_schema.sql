-- =====================================================================
-- Buổi 3 — 01_schema.sql
-- Lược đồ CSDL Phòng Khám An Tâm (PostgreSQL 16)
-- Chuẩn hoá, có CHECK / FK / UUID / extensions / generated columns / COMMENT
-- Idempotent: chạy lại được nhiều lần (DROP ... CASCADE đầu file).
-- =====================================================================

-- 1) Extensions ------------------------------------------------------
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";  -- uuid_generate_v4()
CREATE EXTENSION IF NOT EXISTS pg_trgm;      -- tìm gần đúng tên bệnh nhân (GIN trgm)

-- 2) Dọn dẹp để chạy lại ---------------------------------------------
DROP TABLE IF EXISTS prescription_items CASCADE;
DROP TABLE IF EXISTS prescriptions      CASCADE;
DROP TABLE IF EXISTS diagnoses          CASCADE;
DROP TABLE IF EXISTS invoices           CASCADE;
DROP TABLE IF EXISTS appointments       CASCADE;
DROP TABLE IF EXISTS patients           CASCADE;
DROP TABLE IF EXISTS doctors            CASCADE;
DROP TABLE IF EXISTS specialties        CASCADE;
DROP TABLE IF EXISTS branches           CASCADE;

-- 3) Bảng tham chiếu --------------------------------------------------

-- Chi nhánh phòng khám
CREATE TABLE branches (
    branch_id    SMALLINT      PRIMARY KEY,
    code         TEXT          NOT NULL UNIQUE,
    name         TEXT          NOT NULL,
    city         TEXT          NOT NULL,
    opened_on    DATE          NOT NULL,
    created_at   TIMESTAMPTZ   NOT NULL DEFAULT now()
);
COMMENT ON TABLE  branches      IS 'Chi nhánh phòng khám An Tâm';
COMMENT ON COLUMN branches.code IS 'Mã chi nhánh viết tắt, vd ATQ1, ATTD';

-- Chuyên khoa
CREATE TABLE specialties (
    specialty_id SMALLINT  PRIMARY KEY,
    name         TEXT      NOT NULL UNIQUE,   -- Nội, Nhi, Da liễu...
    description  TEXT
);
COMMENT ON TABLE specialties IS 'Chuyên khoa: Nội, Nhi, Da liễu, Tai-Mũi-Họng...';

-- Bác sĩ
CREATE TABLE doctors (
    doctor_id    INTEGER       PRIMARY KEY,
    full_name    TEXT          NOT NULL,
    specialty_id SMALLINT      NOT NULL REFERENCES specialties(specialty_id),
    branch_id    SMALLINT      NOT NULL REFERENCES branches(branch_id),
    phone        TEXT,
    base_fee     NUMERIC(12,0) NOT NULL DEFAULT 200000
                 CHECK (base_fee >= 0),  -- phí khám cơ bản (VND)
    active       BOOLEAN       NOT NULL DEFAULT TRUE,
    created_at   TIMESTAMPTZ   NOT NULL DEFAULT now()
);
COMMENT ON TABLE  doctors          IS 'Bác sĩ thuộc một chuyên khoa và một chi nhánh';
COMMENT ON COLUMN doctors.base_fee IS 'Phí khám cơ bản tính bằng VND';

-- 4) Bệnh nhân --------------------------------------------------------
CREATE TABLE patients (
    patient_id   UUID          PRIMARY KEY DEFAULT uuid_generate_v4(),
    full_name    TEXT          NOT NULL,
    gender       TEXT          NOT NULL CHECK (gender IN ('Nam','Nữ','Khác')),
    birth_date   DATE          NOT NULL CHECK (birth_date >= DATE '1900-01-01'),
    bhyt_card    TEXT          UNIQUE,            -- số thẻ BHYT (có thể NULL)
    phone        TEXT,
    home_branch  SMALLINT      NOT NULL REFERENCES branches(branch_id),
    registered_at DATE         NOT NULL DEFAULT CURRENT_DATE,
    -- Cột sinh (generated) tính tuổi theo năm tại mốc dữ liệu cố định.
    -- Generated column STORED đòi hỏi biểu thức IMMUTABLE -> KHÔNG dùng được
    -- CURRENT_DATE. Lưu ý: age() trên timestamptz là STABLE (phụ thuộc timezone),
    -- nên phải ÉP ::timestamp để chọn overload age(timestamp,timestamp) IMMUTABLE,
    -- neo vào mốc "dữ liệu tính đến" 2026-06-01.
    age_years    INTEGER       GENERATED ALWAYS AS
                 (EXTRACT(YEAR FROM age(TIMESTAMP '2026-06-01', birth_date::timestamp))::INT) STORED,
    created_at   TIMESTAMPTZ   NOT NULL DEFAULT now()
);
COMMENT ON TABLE  patients            IS 'Bệnh nhân; PK là UUID để ẩn thông tin tuần tự';
COMMENT ON COLUMN patients.bhyt_card  IS 'Số thẻ BHYT, duy nhất, có thể NULL nếu không có thẻ';
COMMENT ON COLUMN patients.age_years  IS 'Generated column: tuổi theo năm, neo vào mốc dữ liệu 2026-06-01 (immutable)';

-- 5) Lịch khám --------------------------------------------------------
CREATE TABLE appointments (
    appointment_id BIGINT       PRIMARY KEY,
    patient_id     UUID         NOT NULL REFERENCES patients(patient_id),
    doctor_id      INTEGER      NOT NULL REFERENCES doctors(doctor_id),
    branch_id      SMALLINT     NOT NULL REFERENCES branches(branch_id),
    scheduled_at   TIMESTAMPTZ  NOT NULL,
    status         TEXT         NOT NULL DEFAULT 'scheduled'
                   CHECK (status IN ('scheduled','completed','no_show','cancelled')),
    is_follow_up   BOOLEAN      NOT NULL DEFAULT FALSE,  -- lượt tái khám?
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT now()
);
COMMENT ON TABLE  appointments              IS 'Lịch khám: trạng thái scheduled/completed/no_show/cancelled';
COMMENT ON COLUMN appointments.is_follow_up IS 'TRUE nếu là lượt tái khám của bệnh nhân';

-- 6) Chẩn đoán (1-1 với lượt khám đã hoàn thành) ----------------------
CREATE TABLE diagnoses (
    diagnosis_id   BIGINT      PRIMARY KEY,
    appointment_id BIGINT      NOT NULL UNIQUE REFERENCES appointments(appointment_id),
    icd_code       TEXT        NOT NULL,   -- mã giống ICD: J00, K29, L20...
    note           TEXT
);
COMMENT ON TABLE  diagnoses          IS 'Chẩn đoán cho một lượt khám (1-1 qua UNIQUE)';
COMMENT ON COLUMN diagnoses.icd_code IS 'Mã bệnh kiểu ICD-10 rút gọn';

-- 7) Đơn thuốc + chi tiết --------------------------------------------
CREATE TABLE prescriptions (
    prescription_id BIGINT      PRIMARY KEY,
    appointment_id  BIGINT      NOT NULL UNIQUE REFERENCES appointments(appointment_id),
    issued_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
COMMENT ON TABLE prescriptions IS 'Đơn thuốc gắn với một lượt khám';

CREATE TABLE prescription_items (
    item_id         BIGINT       PRIMARY KEY,
    prescription_id BIGINT       NOT NULL REFERENCES prescriptions(prescription_id),
    drug_name       TEXT         NOT NULL,
    quantity        INTEGER      NOT NULL CHECK (quantity > 0),
    unit_price      NUMERIC(12,0) NOT NULL CHECK (unit_price >= 0),
    -- Generated column: thành tiền = số lượng * đơn giá
    line_total      NUMERIC(14,0) GENERATED ALWAYS AS (quantity * unit_price) STORED
);
COMMENT ON TABLE  prescription_items            IS 'Chi tiết thuốc trong đơn';
COMMENT ON COLUMN prescription_items.line_total IS 'Generated: quantity * unit_price (VND)';

-- 8) Hoá đơn ----------------------------------------------------------
CREATE TABLE invoices (
    invoice_id     BIGINT        PRIMARY KEY,
    appointment_id BIGINT        NOT NULL UNIQUE REFERENCES appointments(appointment_id),
    consult_fee    NUMERIC(12,0) NOT NULL CHECK (consult_fee >= 0),   -- phí khám
    drug_fee       NUMERIC(14,0) NOT NULL DEFAULT 0 CHECK (drug_fee >= 0),
    bhyt_covered   NUMERIC(14,0) NOT NULL DEFAULT 0 CHECK (bhyt_covered >= 0), -- BHYT chi trả
    -- Generated column: tổng bệnh nhân phải trả
    total_amount   NUMERIC(14,0) GENERATED ALWAYS AS
                   (consult_fee + drug_fee - bhyt_covered) STORED,
    paid           BOOLEAN       NOT NULL DEFAULT TRUE,
    issued_at      TIMESTAMPTZ   NOT NULL DEFAULT now()
);
COMMENT ON TABLE  invoices              IS 'Hoá đơn cho lượt khám hoàn thành (VND)';
COMMENT ON COLUMN invoices.total_amount IS 'Generated: consult_fee + drug_fee - bhyt_covered';

-- Hết 01_schema.sql
