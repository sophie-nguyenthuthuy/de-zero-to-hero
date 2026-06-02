"""Lõi xử lý stream THUẦN PYTHON — không phụ thuộc Flink/Kafka.

Đây là phần "sự thật" của bài học: cùng một logic window + alert mà Flink job
hiện thực bằng API phân tán, ở đây được viết tường minh để UNIT-TEST chính xác.
Simulator chạy đúng module này nên demo luôn reproducible, không cần cluster.

Cài đặt:
  * Tumbling window  : các cửa sổ rời nhau, cùng độ rộng.
  * Sliding window   : cửa sổ chồng lấn (size + slide).
  * Watermark        : W = max(event_time) - allowed_lateness. Sự kiện có
                       event_time < W bị coi là *late* và DROP (đúng ngữ nghĩa
                       Flink khi không cấu hình side-output).
  * Sustained alert  : keyed-state — theo dõi mốc bắt đầu vi phạm liên tục theo
                       (farm, metric); vi phạm đủ lâu (>= sustained_breach_ms)
                       theo trục event-time thì phát SUSTAINED_HIGH.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .config import Settings
from .models import Alert, AlertKind, Metric, SensorReading


def window_start(ts_ms: int, size_ms: int) -> int:
    """Mốc bắt đầu của tumbling window chứa ts_ms (căn theo epoch, như Flink)."""
    return ts_ms - (ts_ms % size_ms)


def sliding_windows_for(ts_ms: int, size_ms: int, slide_ms: int) -> list[tuple[int, int]]:
    """Trả về danh sách (start, end) các sliding window chứa ts_ms.

    Một sự kiện thuộc nhiều cửa sổ chồng lấn. Công thức giống Flink:
    cửa sổ bắt đầu tại các mốc bội của slide, sao cho start <= ts < start+size.
    """
    if slide_ms <= 0 or size_ms <= 0:
        raise ValueError("size_ms và slide_ms phải > 0")
    last_start = ts_ms - (ts_ms % slide_ms)
    out: list[tuple[int, int]] = []
    start = last_start
    while start > ts_ms - size_ms:
        if start <= ts_ms < start + size_ms:
            out.append((start, start + size_ms))
        start -= slide_ms
    out.sort()
    return out


@dataclass
class WindowAgg:
    """Trạng thái cộng dồn cho một window (count/sum -> average)."""

    count: int = 0
    total: float = 0.0

    def add(self, value: float) -> None:
        self.count += 1
        self.total += value

    @property
    def average(self) -> float:
        return self.total / self.count if self.count else math.nan


@dataclass
class StreamProcessor:
    """Bộ xử lý stream stateful, ăn từng `SensorReading` theo thứ tự tới.

    KHÔNG giả định input đã sắp xếp: nó tự duy trì watermark và DROP late events.
    """

    settings: Settings = field(default_factory=Settings)

    # state nội bộ
    _watermark_ms: int = field(default=-(2**62), init=False)
    _max_event_ms: int = field(default=-(2**62), init=False)
    # tumbling: {(farm, metric, win_start): WindowAgg}
    _tumbling: dict[tuple[str, str, int], WindowAgg] = field(default_factory=dict, init=False)
    # sliding: {(farm, metric, win_start): WindowAgg}
    _sliding: dict[tuple[str, str, int], WindowAgg] = field(default_factory=dict, init=False)
    # keyed-state cho sustained breach: {(farm, metric): event_time bắt đầu vi phạm}
    _breach_since: dict[tuple[str, str], int] = field(default_factory=dict, init=False)
    _sustained_fired: set[tuple[str, str, int]] = field(default_factory=set, init=False)

    dropped_late: int = field(default=0, init=False)

    # ---- watermark ----------------------------------------------------------
    @property
    def watermark_ms(self) -> int:
        return self._watermark_ms

    def _update_watermark(self, event_ms: int) -> None:
        if event_ms > self._max_event_ms:
            self._max_event_ms = event_ms
            self._watermark_ms = self._max_event_ms - self.settings.windows.allowed_lateness_ms

    def _is_late(self, event_ms: int) -> bool:
        """Late nếu event_time < watermark hiện tại (đã trừ allowed_lateness)."""
        return event_ms < self._watermark_ms

    # ---- ingest -------------------------------------------------------------
    def process(self, r: SensorReading) -> list[Alert]:
        """Nạp một reading, trả về danh sách Alert phát sinh ngay tại bước này."""
        # 1) late-event handling: so với watermark TRƯỚC khi advance
        if self._is_late(r.event_time_ms):
            self.dropped_late += 1
            return []

        self._update_watermark(r.event_time_ms)

        key = r.key()
        alerts: list[Alert] = []

        # 2) tumbling aggregate
        tw_start = window_start(r.event_time_ms, self.settings.windows.tumbling_size_ms)
        self._tumbling.setdefault((*key, tw_start), WindowAgg()).add(r.value)

        # 3) sliding aggregate
        for s_start, _s_end in sliding_windows_for(
            r.event_time_ms,
            self.settings.windows.sliding_size_ms,
            self.settings.windows.sliding_slide_ms,
        ):
            self._sliding.setdefault((*key, s_start), WindowAgg()).add(r.value)

        # 4) threshold alert tức thời + 5) keyed-state sustained
        alerts.extend(self._threshold_alerts(r))
        alerts.extend(self._sustained_alerts(r))
        return alerts

    # ---- rules --------------------------------------------------------------
    def _threshold_alerts(self, r: SensorReading) -> list[Alert]:
        thr = self.settings.thresholds
        out: list[Alert] = []
        tw_start = window_start(r.event_time_ms, self.settings.windows.tumbling_size_ms)
        tw_end = tw_start + self.settings.windows.tumbling_size_ms

        if r.metric is Metric.DO_AM_DAT and r.value < thr.do_am_dat_low:
            out.append(
                Alert(
                    kind=AlertKind.LOW_THRESHOLD,
                    farm=r.farm,
                    metric=r.metric,
                    window_start_ms=tw_start,
                    window_end_ms=tw_end,
                    observed=r.value,
                    threshold=thr.do_am_dat_low,
                    message=f"Độ ẩm đất {r.value:.0f}% < {thr.do_am_dat_low:.0f}% — cần tưới ngay.",
                )
            )
        if r.metric is Metric.NHIET_DO and r.value > thr.nhiet_do_high:
            out.append(
                Alert(
                    kind=AlertKind.HIGH_THRESHOLD,
                    farm=r.farm,
                    metric=r.metric,
                    window_start_ms=tw_start,
                    window_end_ms=tw_end,
                    observed=r.value,
                    threshold=thr.nhiet_do_high,
                    message=f"Nhiệt độ {r.value:.1f}°C vượt {thr.nhiet_do_high:.0f}°C.",
                )
            )
        return out

    def _sustained_alerts(self, r: SensorReading) -> list[Alert]:
        """Keyed-state CEP: nhiệt độ vượt ngưỡng LIÊN TỤC đủ lâu -> cảnh báo nặng."""
        if r.metric is not Metric.NHIET_DO:
            return []
        thr = self.settings.thresholds
        key = r.key()
        out: list[Alert] = []

        if r.value > thr.nhiet_do_high:
            start = self._breach_since.setdefault(key, r.event_time_ms)
            duration = r.event_time_ms - start
            fire_key = (*key, start)
            if (
                duration >= self.settings.windows.sustained_breach_ms
                and fire_key not in self._sustained_fired
            ):
                self._sustained_fired.add(fire_key)
                out.append(
                    Alert(
                        kind=AlertKind.SUSTAINED_HIGH,
                        farm=r.farm,
                        metric=r.metric,
                        window_start_ms=start,
                        window_end_ms=r.event_time_ms,
                        observed=r.value,
                        threshold=thr.nhiet_do_high,
                        message=(
                            f"Nhiệt độ vượt {thr.nhiet_do_high:.0f}°C kéo dài "
                            f"{duration // 1000}s — nguy cơ sốc nhiệt cây trồng."
                        ),
                    )
                )
        else:
            # hết vi phạm -> reset keyed-state
            self._breach_since.pop(key, None)
        return out

    # ---- truy vấn kết quả (sau khi chạy hết stream) ------------------------
    def tumbling_averages(self) -> dict[tuple[str, str, int], float]:
        """{(farm, metric, win_start): average} cho mọi tumbling window."""
        return {k: agg.average for k, agg in sorted(self._tumbling.items())}

    def sliding_averages(self) -> dict[tuple[str, str, int], float]:
        return {k: agg.average for k, agg in sorted(self._sliding.items())}


def run_stream(
    readings: list[SensorReading], settings: Settings | None = None
) -> tuple[StreamProcessor, list[Alert]]:
    """Tiện ích: chạy toàn bộ list reading, trả (processor, mọi alert theo thứ tự)."""
    proc = StreamProcessor(settings=settings or Settings())
    all_alerts: list[Alert] = []
    for r in readings:
        all_alerts.extend(proc.process(r))
    return proc, all_alerts
