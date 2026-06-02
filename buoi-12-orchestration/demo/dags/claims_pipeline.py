"""Airflow DAG — pipeline claims BảoHiểmAn.

Luồng:
    ingest >> wait_for_raw (FileSensor)
           >> validate (DQ gate)
           >> branch  --(gate PASS)--> enrich >> anomaly >> aggregate >> publish
                      --(gate FAIL)--> quarantine
           >> done (TriggerRule.NONE_FAILED_MIN_ONE_SUCCESS)

Đặc tả minh hoạ kiến thức Buổi 12:
  - retries / retry_delay (mỗi task tự retry khi lỗi tạm thời)
  - FileSensor (poke) đợi file raw xuất hiện
  - BranchPythonOperator rẽ nhánh theo kết quả DQ gate
  - OpenLineage tự bật qua provider (openlineage-airflow) + env trong docker-compose

QUAN TRỌNG — import được khi KHÔNG có Airflow:
  toàn bộ import Airflow nằm trong try/except. Khi airflow vắng mặt, module vẫn
  import OK (dag = None) để `make lint`/CI parse file mà không lỗi. Logic nghiệp vụ
  luôn nằm ở src/claims/tasks/* (đã unit-test), DAG chỉ wiring.
"""
from __future__ import annotations

import json
import sys
from datetime import timedelta
from pathlib import Path

# Cho phép import package src/claims khi Airflow nạp file từ thư mục dags/.
_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from claims.config import RAW_CLAIMS_FILE  # noqa: E402
from claims.generate_claims import write_files  # noqa: E402
from claims.tasks.aggregate import aggregate_payouts  # noqa: E402
from claims.tasks.anomaly import detect_anomalies  # noqa: E402
from claims.tasks.enrich import enrich_claims  # noqa: E402
from claims.tasks.ingest import ingest_claims, ingest_policy_dim  # noqa: E402
from claims.tasks.validate import validate_claims  # noqa: E402

# --- Callable cho từng task (pure-ish, đẩy/lấy qua XCom) ----------------------

def task_ingest(**_):
    write_files(include_dirty=True)
    claims = ingest_claims()
    policy = ingest_policy_dim()
    return {"claims": claims, "policy": policy}


def task_validate(ti=None, **_):
    data = ti.xcom_pull(task_ids="ingest")
    report = validate_claims(data["claims"], data["policy"])
    # Đẩy dữ liệu cần cho nhánh sau qua XCom.
    ti.xcom_push(key="valid_rows", value=report.valid_rows)
    ti.xcom_push(key="policy", value=data["policy"])
    ti.xcom_push(key="passed", value=report.passed)
    ti.xcom_push(key="bad_rows", value=report.bad_rows)
    ti.xcom_push(key="rule_failures", value=report.rule_failures)
    return {"passed": report.passed, "bad_count": report.bad_count}


def choose_branch(ti=None, **_):
    """BranchPythonOperator callable — chọn task tiếp theo theo DQ gate."""
    passed = ti.xcom_pull(task_ids="validate", key="passed")
    return "enrich" if passed else "quarantine"


def task_enrich(ti=None, **_):
    valid = ti.xcom_pull(task_ids="validate", key="valid_rows")
    policy = ti.xcom_pull(task_ids="validate", key="policy")
    enriched = enrich_claims(valid, policy)
    return enriched


def task_anomaly(ti=None, **_):
    enriched = ti.xcom_pull(task_ids="enrich")
    return detect_anomalies(enriched)


def task_aggregate(ti=None, **_):
    flagged = ti.xcom_pull(task_ids="anomaly")
    return aggregate_payouts(flagged)


def task_publish(ti=None, **_):
    report = ti.xcom_pull(task_ids="aggregate")
    print("PAYOUT REPORT:\n" + json.dumps(report, ensure_ascii=False, indent=2))
    return report


def task_quarantine(ti=None, **_):
    bad = ti.xcom_pull(task_ids="validate", key="bad_rows")
    rules = ti.xcom_pull(task_ids="validate", key="rule_failures")
    print(f"QUARANTINE: {len(bad)} bản ghi lỗi; luật vi phạm={rules}")
    return {"quarantined": len(bad), "rule_failures": rules}


# --- Wiring Airflow (guarded) -------------------------------------------------
try:
    import pendulum
    from airflow import DAG
    from airflow.operators.python import BranchPythonOperator, PythonOperator
    from airflow.sensors.filesystem import FileSensor
    from airflow.utils.trigger_rule import TriggerRule

    _DEFAULT_ARGS = {
        "owner": "data-eng",
        "retries": 2,
        "retry_delay": timedelta(minutes=2),
        "retry_exponential_backoff": True,
    }

    with DAG(
        dag_id="claims_pipeline",
        description="BảoHiểmAn claims: ingest->validate(DQ)->branch->enrich->anomaly->aggregate->publish",
        schedule="@daily",
        start_date=pendulum.datetime(2026, 1, 1, tz="Asia/Ho_Chi_Minh"),
        catchup=False,
        default_args=_DEFAULT_ARGS,
        tags=["baohieman", "buoi-12", "orchestration", "dq", "lineage"],
    ) as dag:
        ingest = PythonOperator(task_id="ingest", python_callable=task_ingest)

        wait_for_raw = FileSensor(
            task_id="wait_for_raw",
            filepath=str(RAW_CLAIMS_FILE),
            poke_interval=10,
            timeout=120,
            mode="poke",
        )

        validate = PythonOperator(task_id="validate", python_callable=task_validate)
        branch = BranchPythonOperator(task_id="branch", python_callable=choose_branch)

        enrich = PythonOperator(task_id="enrich", python_callable=task_enrich)
        anomaly = PythonOperator(task_id="anomaly", python_callable=task_anomaly)
        aggregate = PythonOperator(task_id="aggregate", python_callable=task_aggregate)
        publish = PythonOperator(task_id="publish", python_callable=task_publish)

        quarantine = PythonOperator(task_id="quarantine", python_callable=task_quarantine)

        done = PythonOperator(
            task_id="done",
            python_callable=lambda **_: print("DAG hoàn tất."),
            trigger_rule=TriggerRule.NONE_FAILED_MIN_ONE_SUCCESS,
        )

        ingest >> wait_for_raw >> validate >> branch
        branch >> enrich >> anomaly >> aggregate >> publish >> done
        branch >> quarantine >> done

except ImportError:
    # Airflow không cài: vẫn import được file (CI/lint parse OK). DAG = None.
    dag = None
