-- =====================================================================
-- Buổi 3 — 03_seed.sql
-- Dữ liệu mẫu VN, TẤT ĐỊNH (deterministic) nhờ setseed(0.42).
-- Khối lượng: 6 chi nhánh, 8 chuyên khoa, 30 bác sĩ, 500 bệnh nhân,
--             3000 lịch khám -> chẩn đoán/đơn thuốc/hoá đơn cho lượt completed.
-- Chạy lại được: TRUNCATE đầu file.
--
-- LƯU Ý random(): trong 1 phiên psql/lệnh, setseed() trước rồi gọi random()
-- trong CÙNG câu lệnh sinh dữ liệu cho kết quả lặp lại. Ta gọi setseed()
-- ngay trước mỗi INSERT lớn để cố định chuỗi ngẫu nhiên.
-- =====================================================================

TRUNCATE prescription_items, prescriptions, diagnoses, invoices,
         appointments, patients, doctors, specialties, branches
         RESTART IDENTITY CASCADE;

-- 1) Chi nhánh (6) ----------------------------------------------------
INSERT INTO branches (branch_id, code, name, city, opened_on) VALUES
 (1,'ATQ1','An Tâm Quận 1',     'TP.HCM',   DATE '2018-03-01'),
 (2,'ATTD','An Tâm Thủ Đức',    'TP.HCM',   DATE '2019-06-15'),
 (3,'ATHN','An Tâm Hà Nội',     'Hà Nội',   DATE '2020-01-10'),
 (4,'ATDN','An Tâm Đà Nẵng',    'Đà Nẵng',  DATE '2021-05-20'),
 (5,'ATCT','An Tâm Cần Thơ',    'Cần Thơ',  DATE '2022-09-01'),
 (6,'ATBD','An Tâm Bình Dương', 'Bình Dương',DATE '2023-02-14');

-- 2) Chuyên khoa (8) --------------------------------------------------
INSERT INTO specialties (specialty_id, name, description) VALUES
 (1,'Nội tổng quát','Khám và điều trị bệnh nội khoa'),
 (2,'Nhi','Khám trẻ em'),
 (3,'Da liễu','Bệnh về da'),
 (4,'Tai-Mũi-Họng','TMH'),
 (5,'Mắt','Nhãn khoa'),
 (6,'Răng-Hàm-Mặt','Nha khoa'),
 (7,'Sản phụ khoa','Sức khoẻ phụ nữ'),
 (8,'Cơ-Xương-Khớp','Chấn thương chỉnh hình');

-- 3) Bác sĩ (30) ------------------------------------------------------
SELECT setseed(0.42);
INSERT INTO doctors (doctor_id, full_name, specialty_id, branch_id, phone, base_fee, active)
SELECT
    g,
    (ARRAY['BS. Nguyễn Văn','BS. Trần Thị','BS. Lê Hoàng','BS. Phạm Minh',
           'BS. Hoàng Thu','BS. Vũ Đức','BS. Đặng Quốc','BS. Bùi Ngọc'])[1 + (g % 8)]
        || ' ' ||
    (ARRAY['An','Bình','Cường','Dung','Giang','Hà','Khoa','Lan','Minh','Phúc'])[1 + (g % 10)],
    1 + (g % 8),                              -- specialty_id 1..8
    1 + (g % 6),                              -- branch_id 1..6
    '09' || lpad((10000000 + g)::text, 8, '0'),
    (ARRAY[150000,200000,250000,300000])[1 + (g % 4)],
    (g % 15 <> 0)                             -- ~1 trong 15 nghỉ việc
FROM generate_series(1,30) AS g;

-- 4) Bệnh nhân (500) --------------------------------------------------
SELECT setseed(0.42);
INSERT INTO patients (full_name, gender, birth_date, bhyt_card, phone, home_branch, registered_at)
SELECT
    (ARRAY['Nguyễn','Trần','Lê','Phạm','Hoàng','Huỳnh','Phan','Vũ','Võ','Đặng'])[1+(g%10)]
      || ' ' ||
    (ARRAY['Văn','Thị','Hữu','Ngọc','Minh','Thanh','Quang','Kim'])[1+((g/10)%8)]
      || ' ' ||
    (ARRAY['An','Bảo','Chi','Dũng','Em','Phong','Giang','Hạnh','Khôi','Linh',
           'Mai','Nam','Oanh','Phúc','Quân','Sơn','Trang','Uyên','Vy','Yến'])[1+(g%20)],
    (ARRAY['Nam','Nữ','Khác'])[1 + (CASE WHEN g % 50 = 0 THEN 2 ELSE g % 2 END)],
    DATE '1950-01-01' + (random() * 27000)::int,   -- ngày sinh 1950..~2024
    CASE WHEN g % 5 = 0 THEN NULL                  -- ~20% không thẻ BHYT
         ELSE 'DN' || (4 + g % 6) || '-' || lpad(g::text, 9, '0') END,
    '03' || lpad((20000000 + g)::text, 8, '0'),
    1 + (g % 6),
    DATE '2023-01-01' + (g % 365)                  -- đăng ký rải đều 2023 (cho cohort)
FROM generate_series(1,500) AS g;

-- 5) Lịch khám (3000) -------------------------------------------------
-- Gắn patient/doctor bằng số thứ tự để tất định; thời gian trải năm 2024.
SELECT setseed(0.42);
WITH pat AS (
    SELECT patient_id, row_number() OVER (ORDER BY registered_at, patient_id) AS rn
    FROM patients
)
INSERT INTO appointments
    (appointment_id, patient_id, doctor_id, branch_id, scheduled_at, status, is_follow_up)
SELECT
    g AS appointment_id,
    p.patient_id,
    1 + (g % 30) AS doctor_id,
    d.branch_id,
    TIMESTAMPTZ '2024-01-01 08:00+07' + (g % 360) * INTERVAL '1 day'
        + (g % 9) * INTERVAL '1 hour',
    (ARRAY['completed','completed','completed','completed','completed',
           'completed','completed','no_show','cancelled','scheduled'])[1 + (g % 10)] AS status,
    (g % 3 = 0) AS is_follow_up          -- 1/3 lượt là tái khám
FROM generate_series(1,3000) AS g
JOIN pat p ON p.rn = 1 + (g % 500)        -- map đều vào 500 bệnh nhân
JOIN doctors d ON d.doctor_id = 1 + (g % 30);

-- 6) Chẩn đoán cho lượt completed ------------------------------------
INSERT INTO diagnoses (diagnosis_id, appointment_id, icd_code, note)
SELECT
    a.appointment_id,
    a.appointment_id,
    (ARRAY['J00','J02','K29','L20','H66','M54','E11','I10','B34','R51'])[1 + (a.appointment_id % 10)],
    'Chẩn đoán tự động (seed)'
FROM appointments a
WHERE a.status = 'completed';

-- 7) Đơn thuốc cho ~70% lượt completed -------------------------------
SELECT setseed(0.42);
INSERT INTO prescriptions (prescription_id, appointment_id)
SELECT a.appointment_id, a.appointment_id
FROM appointments a
WHERE a.status = 'completed' AND a.appointment_id % 10 < 7;  -- ~70%

-- 8) Chi tiết thuốc: 1-3 dòng mỗi đơn ---------------------------------
INSERT INTO prescription_items (item_id, prescription_id, drug_name, quantity, unit_price)
SELECT
    p.prescription_id * 10 + s.k                          AS item_id,
    p.prescription_id,
    (ARRAY['Paracetamol 500mg','Amoxicillin 500mg','Loratadin 10mg',
           'Omeprazol 20mg','Vitamin C','Cetirizin 10mg'])[1 + ((p.prescription_id + s.k) % 6)],
    (ARRAY[10,14,20,30])[1 + ((p.prescription_id + s.k) % 4)],
    (ARRAY[2000,5000,8000,12000])[1 + ((p.prescription_id + s.k) % 4)]
FROM prescriptions p
CROSS JOIN LATERAL generate_series(0, p.prescription_id % 3) AS s(k);  -- 1..3 dòng

-- 9) Hoá đơn cho lượt completed --------------------------------------
SELECT setseed(0.42);
INSERT INTO invoices (invoice_id, appointment_id, consult_fee, drug_fee, bhyt_covered, paid)
SELECT
    a.appointment_id,
    a.appointment_id,
    d.base_fee,
    COALESCE(pi.drug_total, 0),
    -- BHYT chi trả 0/40/80% phí khám nếu bệnh nhân có thẻ
    CASE WHEN pt.bhyt_card IS NULL THEN 0
         ELSE round(d.base_fee * (ARRAY[0,0.4,0.8])[1 + (a.appointment_id % 3)]) END,
    (a.appointment_id % 11 <> 0)   -- ~1/11 hoá đơn chưa thanh toán
FROM appointments a
JOIN doctors  d  ON d.doctor_id  = a.doctor_id
JOIN patients pt ON pt.patient_id = a.patient_id
LEFT JOIN (
    SELECT pr.appointment_id, SUM(it.line_total) AS drug_total
    FROM prescriptions pr
    JOIN prescription_items it ON it.prescription_id = pr.prescription_id
    GROUP BY pr.appointment_id
) pi ON pi.appointment_id = a.appointment_id
WHERE a.status = 'completed';

-- 10) Cập nhật thống kê cho planner ----------------------------------
ANALYZE;

-- Hết 03_seed.sql
