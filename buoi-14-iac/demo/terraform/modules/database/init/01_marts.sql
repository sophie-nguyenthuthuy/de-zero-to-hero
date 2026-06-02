-- Schema kho marts công-tơ điện ĐiệnLực.
-- Chạy tự động khi container Postgres khởi tạo lần đầu.

CREATE SCHEMA IF NOT EXISTS marts;

-- Bảng fact: chỉ số công-tơ điện đã ingest.
CREATE TABLE IF NOT EXISTS marts.meter_readings (
    id            BIGSERIAL PRIMARY KEY,
    meter_id      TEXT        NOT NULL,
    customer      TEXT        NOT NULL,
    tinh          TEXT        NOT NULL,          -- tỉnh/thành
    kwh           NUMERIC(12, 2) NOT NULL CHECK (kwh >= 0),
    reading_ts    TIMESTAMPTZ NOT NULL,
    ingested_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (meter_id, reading_ts)               -- chống ingest trùng (idempotent)
);

CREATE INDEX IF NOT EXISTS idx_meter_readings_tinh
    ON marts.meter_readings (tinh);

CREATE INDEX IF NOT EXISTS idx_meter_readings_ts
    ON marts.meter_readings (reading_ts);

-- Mart tổng hợp tiêu thụ theo tỉnh (làm tươi từ pipeline).
CREATE TABLE IF NOT EXISTS marts.consumption_by_tinh (
    tinh          TEXT        NOT NULL,
    reading_date  DATE        NOT NULL,
    total_kwh     NUMERIC(16, 2) NOT NULL DEFAULT 0,
    meter_count   INTEGER     NOT NULL DEFAULT 0,
    PRIMARY KEY (tinh, reading_date)
);

-- View tiện ích: top tỉnh tiêu thụ.
CREATE OR REPLACE VIEW marts.v_top_tinh AS
SELECT tinh,
       SUM(kwh)          AS total_kwh,
       COUNT(*)          AS reading_count
FROM marts.meter_readings
GROUP BY tinh
ORDER BY total_kwh DESC;
