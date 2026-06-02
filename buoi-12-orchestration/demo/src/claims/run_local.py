"""run_local — chạy TOÀN BỘ pipeline tuần tự, KHÔNG cần Airflow/Docker.

Dùng đúng các hàm mà DAG dùng -> chứng minh logic độc lập với scheduler.
Áp DQ gate: nếu fail -> rẽ nhánh QUARANTINE (giống BranchPythonOperator trong DAG).

Chạy:
    python -m claims.run_local            # dữ liệu có bản ghi bẩn (demo quarantine/anomaly)
    python -m claims.run_local --clean    # chỉ dữ liệu sạch (gate PASS)
"""
from __future__ import annotations

import argparse
import json
import sys

from .generate_claims import generate, write_files
from .lineage import lineage_run
from .tasks.aggregate import aggregate_payouts
from .tasks.anomaly import detect_anomalies
from .tasks.enrich import enrich_claims
from .tasks.ingest import ingest_claims, ingest_policy_dim
from .tasks.validate import validate_claims


def run(include_dirty: bool = True, from_files: bool = True) -> dict:
    """Thực thi pipeline. Trả về dict kết quả (report hoặc quarantine info)."""
    # 0) Chuẩn bị dữ liệu nguồn.
    if from_files:
        write_files(include_dirty=include_dirty)
        with lineage_run("ingest", outputs=["claims_staging"]):
            claims = ingest_claims()
            policy_dim = ingest_policy_dim()
    else:
        claims, policy_dim = generate(include_dirty=include_dirty)

    print(f">> INGEST: {len(claims)} claims, {len(policy_dim)} policies")

    # 1) VALIDATE — DQ gate.
    with lineage_run("validate", inputs=["claims_staging"], outputs=["claims_valid", "claims_quarantine"]):
        report = validate_claims(claims, policy_dim)
    print(f">> VALIDATE: {len(report.valid_rows)} hợp lệ, {report.bad_count} lỗi "
          f"(ratio={report.bad_ratio:.2%}) -> gate {'PASS' if report.passed else 'FAIL'}")
    if report.rule_failures:
        print(f"   luật vi phạm: {report.rule_failures}")

    # 2) BRANCH — gate fail thì quarantine, dừng nhánh chính.
    if not report.passed:
        print(">> BRANCH -> QUARANTINE (DQ gate FAIL, dừng nhánh publish)")
        for bad in report.bad_rows:
            print(f"   [quarantine] {bad.get('claim_id')}: {bad.get('_errors')}")
        return {
            "status": "quarantined",
            "bad_count": report.bad_count,
            "bad_ratio": report.bad_ratio,
            "rule_failures": report.rule_failures,
        }

    # 3) ENRICH
    with lineage_run("enrich", inputs=["claims_valid", "policy_dim"], outputs=["claims_enriched"]):
        enriched = enrich_claims(report.valid_rows, policy_dim)
    print(f">> ENRICH: {len(enriched)} claims (đã join policy dim, derive loss_ratio)")

    # 4) ANOMALY
    with lineage_run("anomaly", inputs=["claims_enriched"], outputs=["claims_flagged"]):
        flagged = detect_anomalies(enriched)
    n_anom = sum(1 for c in flagged if c["is_anomaly"])
    print(f">> ANOMALY: {n_anom}/{len(flagged)} claim bị gắn cờ bất thường")

    # 5) AGGREGATE
    with lineage_run("aggregate", inputs=["claims_flagged"], outputs=["payout_report"]):
        report_dict = aggregate_payouts(flagged)

    # 6) PUBLISH (ở đây = in báo cáo).
    print(">> PUBLISH: payout report")
    print(json.dumps(report_dict, ensure_ascii=False, indent=2))
    return {"status": "published", "report": report_dict}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Chạy pipeline claims BảoHiểmAn (no Airflow).")
    parser.add_argument("--clean", action="store_true",
                        help="Chỉ dùng dữ liệu sạch (DQ gate PASS).")
    args = parser.parse_args(argv)
    result = run(include_dirty=not args.clean)
    # Exit code 0 dù quarantine — đây là kết quả hợp lệ của BRANCH.
    return 0 if result["status"] in ("published", "quarantined") else 1


if __name__ == "__main__":
    sys.exit(main())
