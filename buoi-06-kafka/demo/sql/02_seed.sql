-- =====================================================================
-- Buổi 6 — Seed dữ liệu tài xế & hành khách (VN)
-- =====================================================================

INSERT INTO drivers (driver_id, full_name, bien_so_xe, phone) VALUES
    (1, 'Nguyễn Văn Tài',   '59-X1 234.56', '0901234561'),
    (2, 'Trần Quốc Hùng',   '59-H2 567.89', '0901234562'),
    (3, 'Lê Thị Mỹ Duyên',  '51-F3 111.22', '0901234563'),
    (4, 'Phạm Minh Quân',   '50-K4 888.99', '0901234564'),
    (5, 'Võ Thành Long',    '59-P5 246.80', '0901234565')
ON CONFLICT (driver_id) DO NOTHING;

INSERT INTO riders (rider_id, full_name, phone) VALUES
    (1, 'Đặng Thu Hà',      '0911000001'),
    (2, 'Bùi Anh Khoa',     '0911000002'),
    (3, 'Hoàng Bảo Ngọc',   '0911000003'),
    (4, 'Ngô Gia Bảo',      '0911000004'),
    (5, 'Dương Thuý Vy',    '0911000005')
ON CONFLICT (rider_id) DO NOTHING;

-- Đồng bộ sequence (driver/rider dùng SERIAL).
SELECT setval(pg_get_serial_sequence('drivers', 'driver_id'),
              (SELECT MAX(driver_id) FROM drivers));
SELECT setval(pg_get_serial_sequence('riders', 'rider_id'),
              (SELECT MAX(rider_id) FROM riders));
