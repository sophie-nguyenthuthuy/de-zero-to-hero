-- =====================================================================
-- Buổi 3 — tests/test_sql.sql
-- Kiểm thử SQL thuần: dùng DO block RAISE EXCEPTION nếu số liệu sai.
-- Tất định vì seed dùng setseed() + công thức modulo cố định.
-- Chạy: make test  (psql -v ON_ERROR_STOP=1 -f tests/test_sql.sql)
-- Nếu mọi assert qua, in 'ALL SQL TESTS PASSED'.
-- =====================================================================
\set ON_ERROR_STOP on

DO $$
DECLARE
    v_branches      int;
    v_specialties   int;
    v_doctors       int;
    v_patients      int;
    v_appts         int;
    v_completed     int;
    v_diagnoses     int;
    v_invoices      int;
    v_no_show       int;
    v_revenue       numeric;
    v_followup      int;
BEGIN
    SELECT count(*) INTO v_branches    FROM branches;
    SELECT count(*) INTO v_specialties FROM specialties;
    SELECT count(*) INTO v_doctors     FROM doctors;
    SELECT count(*) INTO v_patients    FROM patients;
    SELECT count(*) INTO v_appts       FROM appointments;
    SELECT count(*) INTO v_completed   FROM appointments WHERE status='completed';
    SELECT count(*) INTO v_diagnoses   FROM diagnoses;
    SELECT count(*) INTO v_invoices    FROM invoices;
    SELECT count(*) INTO v_no_show     FROM appointments WHERE status='no_show';
    SELECT count(*) INTO v_followup    FROM appointments WHERE is_follow_up;
    SELECT COALESCE(SUM(total_amount),0) INTO v_revenue FROM invoices;

    -- Đếm cố định theo seed -------------------------------------------
    IF v_branches    <> 6   THEN RAISE EXCEPTION 'branches=% (mong đợi 6)', v_branches; END IF;
    IF v_specialties <> 8   THEN RAISE EXCEPTION 'specialties=% (mong đợi 8)', v_specialties; END IF;
    IF v_doctors     <> 30  THEN RAISE EXCEPTION 'doctors=% (mong đợi 30)', v_doctors; END IF;
    IF v_patients    <> 500 THEN RAISE EXCEPTION 'patients=% (mong đợi 500)', v_patients; END IF;
    IF v_appts       <> 3000 THEN RAISE EXCEPTION 'appointments=% (mong đợi 3000)', v_appts; END IF;

    -- status theo modulo %10: 'completed' xuất hiện 7/10 -> 2100 (g=1..3000)
    -- (chính xác: với g%10 in {0..6} là completed; 3000 chia hết 10 -> 70%)
    IF v_completed <> 2100 THEN RAISE EXCEPTION 'completed=% (mong đợi 2100)', v_completed; END IF;

    -- no_show ở vị trí index 8 (g%10=7) -> 300
    IF v_no_show <> 300 THEN RAISE EXCEPTION 'no_show=% (mong đợi 300)', v_no_show; END IF;

    -- diagnoses & invoices = số completed
    IF v_diagnoses <> v_completed THEN
        RAISE EXCEPTION 'diagnoses=% phải bằng completed=%', v_diagnoses, v_completed;
    END IF;
    IF v_invoices <> v_completed THEN
        RAISE EXCEPTION 'invoices=% phải bằng completed=%', v_invoices, v_completed;
    END IF;

    -- is_follow_up: g%3=0 -> 1000 trên 3000
    IF v_followup <> 1000 THEN RAISE EXCEPTION 'follow_up=% (mong đợi 1000)', v_followup; END IF;

    -- Toàn vẹn: không hoá đơn nào âm
    IF EXISTS (SELECT 1 FROM invoices WHERE total_amount < 0) THEN
        RAISE EXCEPTION 'Có hoá đơn total_amount < 0';
    END IF;

    -- Doanh thu phải dương
    IF v_revenue <= 0 THEN RAISE EXCEPTION 'Tổng doanh thu không dương: %', v_revenue; END IF;

    -- Mọi đơn thuốc/chẩn đoán chỉ gắn lượt completed
    IF EXISTS (
        SELECT 1 FROM prescriptions p
        JOIN appointments a ON a.appointment_id = p.appointment_id
        WHERE a.status <> 'completed'
    ) THEN RAISE EXCEPTION 'Đơn thuốc gắn lượt chưa completed'; END IF;

    RAISE NOTICE 'Counts OK: branches=%, doctors=%, patients=%, appts=%, completed=%, invoices=%, revenue=%',
        v_branches, v_doctors, v_patients, v_appts, v_completed, v_invoices, v_revenue;
END $$;

\echo 'ALL SQL TESTS PASSED'
