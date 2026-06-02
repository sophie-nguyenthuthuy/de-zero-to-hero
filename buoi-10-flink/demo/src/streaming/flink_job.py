"""PyFlink job thực tế cho stream cảm biến nông trại.

Gồm 2 phần, minh hoạ 2 API của Flink:

A) TABLE API (SQL)  — `build_table_pipeline`:
   Kafka source (JSON) -> WATERMARK trên event_time -> TUMBLING window
   AVG theo (farm, metric) -> phát alert ngưỡng -> Kafka sink.

B) DATASTREAM API   — `build_datastream_pipeline`:
   keyBy (farm, metric) + KeyedProcessFunction giữ KEYED STATE để phát hiện
   "nhiệt độ vượt ngưỡng KÉO DÀI" (CEP-style) — đúng logic trong windowing.py.

LƯU Ý: file này CÓ THỂ không chạy được ở môi trường không có cluster Flink.
Toàn bộ ngữ nghĩa (window/avg/threshold/sustained/late-drop) đã được phản chiếu
trong `windowing.py` và kiểm thử bằng unit test + simulator. Import pyflink được
đặt TRỄ trong từng hàm để module này vẫn import an toàn khi thiếu pyflink.
"""

from __future__ import annotations

from .config import SETTINGS


# ---------------------------------------------------------------------------
# A) TABLE API + SQL
# ---------------------------------------------------------------------------
def build_table_pipeline() -> None:  # pragma: no cover - cần cluster Flink
    """Dựng pipeline Table API: Kafka -> tumbling AVG -> alert -> Kafka."""
    from pyflink.table import EnvironmentSettings, TableEnvironment

    t_env = TableEnvironment.create(EnvironmentSettings.in_streaming_mode())

    k = SETTINGS.kafka
    win_s = SETTINGS.windows.tumbling_size_ms // 1000
    lateness_s = SETTINGS.windows.allowed_lateness_ms // 1000

    # --- Source: Kafka JSON, khai báo event_time + WATERMARK ---------------
    t_env.execute_sql(
        f"""
        CREATE TABLE sensor_readings (
            device_id     STRING,
            farm          STRING,
            metric        STRING,
            `value`       DOUBLE,
            event_time_ms BIGINT,
            -- chuyển epoch-ms sang TIMESTAMP_LTZ làm trục event-time
            event_time AS TO_TIMESTAMP_LTZ(event_time_ms, 3),
            -- WATERMARK: cho phép trễ tối đa {lateness_s}s (bounded out-of-orderness)
            WATERMARK FOR event_time AS event_time - INTERVAL '{lateness_s}' SECOND
        ) WITH (
            'connector' = 'kafka',
            'topic' = '{k.topic_readings}',
            'properties.bootstrap.servers' = '{k.bootstrap_servers}',
            'properties.group.id' = '{k.group_id}',
            'scan.startup.mode' = 'earliest-offset',
            'format' = 'json',
            'json.ignore-parse-errors' = 'true'
        )
        """
    )

    # --- Sink: Kafka alerts ------------------------------------------------
    t_env.execute_sql(
        f"""
        CREATE TABLE sensor_alerts (
            kind            STRING,
            farm            STRING,
            metric          STRING,
            window_start_ms BIGINT,
            window_end_ms   BIGINT,
            observed        DOUBLE,
            threshold       DOUBLE,
            message         STRING
        ) WITH (
            'connector' = 'kafka',
            'topic' = '{k.topic_alerts}',
            'properties.bootstrap.servers' = '{k.bootstrap_servers}',
            'format' = 'json'
        )
        """
    )

    thr = SETTINGS.thresholds
    # --- TUMBLING window AVG theo (farm, metric); phát alert khi vi phạm ----
    t_env.execute_sql(
        f"""
        INSERT INTO sensor_alerts
        SELECT
            CASE
                WHEN metric = 'do_am_dat' AND avg_val < {thr.do_am_dat_low}
                    THEN 'low_threshold'
                WHEN metric = 'nhiet_do' AND avg_val > {thr.nhiet_do_high}
                    THEN 'high_threshold'
            END AS kind,
            farm, metric,
            UNIX_TIMESTAMP(CAST(win_start AS STRING)) * 1000 AS window_start_ms,
            UNIX_TIMESTAMP(CAST(win_end   AS STRING)) * 1000 AS window_end_ms,
            avg_val AS observed,
            CASE WHEN metric = 'do_am_dat' THEN {thr.do_am_dat_low}
                 ELSE {thr.nhiet_do_high} END AS threshold,
            CONCAT('Window avg vi pham nguong: ', CAST(avg_val AS STRING)) AS message
        FROM (
            SELECT
                farm, metric,
                AVG(`value`) AS avg_val,
                window_start AS win_start,
                window_end   AS win_end
            FROM TABLE(
                TUMBLE(TABLE sensor_readings,
                       DESCRIPTOR(event_time),
                       INTERVAL '{win_s}' SECOND)
            )
            GROUP BY farm, metric, window_start, window_end
        )
        WHERE (metric = 'do_am_dat' AND avg_val < {thr.do_am_dat_low})
           OR (metric = 'nhiet_do'  AND avg_val > {thr.nhiet_do_high})
        """
    )


# ---------------------------------------------------------------------------
# B) DATASTREAM API + KEYED STATE (sustained breach / CEP-style)
# ---------------------------------------------------------------------------
def build_datastream_pipeline() -> None:  # pragma: no cover - cần cluster Flink
    """DataStream: keyBy(farm,metric) + KeyedProcessFunction giữ keyed state.

    Phát hiện nhiệt độ vượt ngưỡng LIÊN TỤC >= sustained_breach_ms (event-time).
    """
    import json

    from pyflink.common import Types, WatermarkStrategy
    from pyflink.common.watermark_strategy import TimestampAssigner
    from pyflink.datastream import StreamExecutionEnvironment
    from pyflink.datastream.connectors.kafka import (
        KafkaOffsetsInitializer,
        KafkaSource,
    )
    from pyflink.datastream.functions import KeyedProcessFunction
    from pyflink.datastream.state import ValueStateDescriptor

    env = StreamExecutionEnvironment.get_execution_environment()
    k = SETTINGS.kafka
    thr_high = SETTINGS.thresholds.nhiet_do_high
    sustained_ms = SETTINGS.windows.sustained_breach_ms
    lateness_ms = SETTINGS.windows.allowed_lateness_ms

    source = (
        KafkaSource.builder()
        .set_bootstrap_servers(k.bootstrap_servers)
        .set_topics(k.topic_readings)
        .set_group_id(k.group_id)
        .set_starting_offsets(KafkaOffsetsInitializer.earliest())
        .set_value_only_deserializer(
            # JSON string -> dict ở downstream map
            __import__(
                "pyflink.common.serialization", fromlist=["SimpleStringSchema"]
            ).SimpleStringSchema()
        )
        .build()
    )

    class _Assigner(TimestampAssigner):
        def extract_timestamp(self, value, record_timestamp):  # noqa: ANN001
            return int(json.loads(value)["event_time_ms"])

    wm = WatermarkStrategy.for_bounded_out_of_orderness(
        __import__("datetime").timedelta(milliseconds=lateness_ms)
    ).with_timestamp_assigner(_Assigner())

    stream = env.from_source(source, wm, "kafka-sensor-readings")

    parsed = stream.map(lambda s: json.loads(s), output_type=Types.PICKLED_BYTE_ARRAY())
    keyed = parsed.key_by(lambda d: f"{d['farm']}|{d['metric']}")

    class SustainedBreach(KeyedProcessFunction):
        """Keyed state: lưu mốc event-time bắt đầu vi phạm liên tục."""

        def open(self, ctx):  # noqa: ANN001
            self._since = ctx.get_state(ValueStateDescriptor("breach_since", Types.LONG()))

        def process_element(self, value, ctx):  # noqa: ANN001
            if value["metric"] != "nhiet_do":
                return
            et = int(value["event_time_ms"])
            if float(value["value"]) > thr_high:
                start = self._since.value()
                if start is None:
                    start = et
                    self._since.update(start)
                if et - start >= sustained_ms:
                    yield json.dumps(
                        {
                            "kind": "sustained_high",
                            "farm": value["farm"],
                            "metric": "nhiet_do",
                            "window_start_ms": start,
                            "window_end_ms": et,
                            "observed": value["value"],
                            "threshold": thr_high,
                            "message": "Nhiet do vuot nguong keo dai",
                        }
                    )
            else:
                self._since.clear()

    alerts = keyed.process(SustainedBreach(), output_type=Types.STRING())
    alerts.print()  # demo: in ra stdout của TaskManager
    env.execute("smartfarm-sustained-breach")


def main() -> None:  # pragma: no cover - entrypoint cluster
    """Mặc định submit pipeline Table API."""
    build_table_pipeline()


if __name__ == "__main__":  # pragma: no cover
    main()
