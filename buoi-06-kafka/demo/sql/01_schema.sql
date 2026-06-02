-- =====================================================================
-- Buổi 6 — Schema nguồn cho CDC (XeÔm)
-- Yêu cầu Postgres chạy với wal_level = logical (xem docker-compose.yml).
-- REPLICA IDENTITY FULL để Debezium có đủ "before" image khi UPDATE/DELETE.
-- =====================================================================

CREATE TABLE IF NOT EXISTS drivers (
    driver_id    SERIAL PRIMARY KEY,
    full_name    TEXT        NOT NULL,         -- tên tài xế (VN)
    bien_so_xe   TEXT        NOT NULL,         -- biển số xe, vd '59-X1 234.56'
    phone        TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS riders (
    rider_id     SERIAL PRIMARY KEY,
    full_name    TEXT        NOT NULL,
    phone        TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Trạng thái vòng đời chuyến đi.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'trip_status') THEN
        CREATE TYPE trip_status AS ENUM (
            'CREATED', 'ACCEPTED', 'ONGOING', 'COMPLETED', 'CANCELLED'
        );
    END IF;
END$$;

CREATE TABLE IF NOT EXISTS trips (
    trip_id       BIGINT       PRIMARY KEY,    -- key cũng dùng làm Kafka message key
    driver_id     INT          REFERENCES drivers(driver_id),
    rider_id      INT          REFERENCES riders(rider_id),
    status        trip_status  NOT NULL DEFAULT 'CREATED',
    pickup_quan   TEXT,                        -- quận đón
    dropoff_quan  TEXT,                        -- quận trả
    fare_vnd      BIGINT       NOT NULL DEFAULT 0,
    distance_km   NUMERIC(6,1) NOT NULL DEFAULT 0,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS payments (
    payment_id   BIGSERIAL    PRIMARY KEY,
    trip_id      BIGINT       REFERENCES trips(trip_id),
    amount_vnd   BIGINT       NOT NULL,
    method       TEXT         NOT NULL DEFAULT 'CASH',  -- CASH | MOMO | ZALOPAY
    paid_at      TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- Sink tables (consumer/sink.py ghi kết quả dẫn xuất vào đây).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS trip_summary (
    trip_id      BIGINT PRIMARY KEY,
    status       TEXT,
    driver_id    INT,
    rider_id     INT,
    pickup_quan  TEXT,
    fare_vnd     BIGINT,
    distance_km  NUMERIC(6,1)
);

CREATE TABLE IF NOT EXISTS revenue_by_quan (
    quan         TEXT   PRIMARY KEY,
    revenue_vnd  BIGINT NOT NULL DEFAULT 0
);

-- =====================================================================
-- CDC: REPLICA IDENTITY FULL + publication cho Debezium (pgoutput plugin).
-- =====================================================================
ALTER TABLE trips    REPLICA IDENTITY FULL;
ALTER TABLE drivers  REPLICA IDENTITY FULL;
ALTER TABLE riders   REPLICA IDENTITY FULL;
ALTER TABLE payments REPLICA IDENTITY FULL;

-- Publication để Debezium subscribe (server name khớp connector config).
DROP PUBLICATION IF EXISTS dbz_xeom_pub;
CREATE PUBLICATION dbz_xeom_pub FOR TABLE trips, drivers, riders, payments;
