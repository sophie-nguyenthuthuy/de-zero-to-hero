"""Test DQ gate: dữ liệu sạch PASS, dữ liệu bẩn bị gắn cờ + hard-fail raise."""
import pytest

from claims.tasks.validate import DataQualityError, validate_claims
from tests.fixtures import POLICY_DIM, clean_claims, dirty_claims


def test_clean_data_passes_gate():
    report = validate_claims(clean_claims(), POLICY_DIM)
    assert report.total == 5
    assert report.bad_count == 0
    assert report.valid_rows and len(report.valid_rows) == 5
    assert report.bad_ratio == 0.0
    assert report.passed is True
    # assert_gate không raise khi PASS
    assert report.assert_gate() is report


def test_dirty_data_flagged_with_exact_rules():
    report = validate_claims(dirty_claims(), POLICY_DIM)
    assert report.total == 8
    assert report.bad_count == 4
    assert report.bad_ratio == 0.5
    assert report.passed is False
    # Mỗi luật vi phạm đúng 1 lần.
    assert report.rule_failures.get("R2_range") == 1
    assert report.rule_failures.get("R1_schema") == 1
    assert report.rule_failures.get("R4_referential") == 1
    assert report.rule_failures.get("R3_not_null") == 1
    bad_ids = {r.get("claim_id") for r in report.bad_rows}
    assert bad_ids == {"B1", "B2", "B3", ""}


def test_gate_hard_fail_raises():
    report = validate_claims(dirty_claims(), POLICY_DIM)
    with pytest.raises(DataQualityError) as exc:
        report.assert_gate()
    assert "DQ gate FAIL" in str(exc.value)


def test_duplicate_claim_id_flagged():
    claims = clean_claims()
    dup = dict(claims[0])  # trùng C1
    report = validate_claims(claims + [dup], POLICY_DIM)
    assert report.rule_failures.get("R5_unique") == 1
    assert any("duplicate_claim_id:C1" in r["_errors"] for r in report.bad_rows)


def test_amount_above_cap_flagged():
    claims = clean_claims()[:1]
    claims[0]["claim_amount"] = 6_000_000_000  # > MAX 5 tỷ
    report = validate_claims(claims, POLICY_DIM)
    assert report.bad_count == 1
    assert report.rule_failures.get("R2_range") == 1
