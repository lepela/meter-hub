"""출처가 주는 최근 60분 값을 이어 붙여 더 긴 구간(기본 180분)을 들고 있는 버퍼. 메모리에만 둔다."""
import threading

from .model import Bins

MINUTE = 60


class MinuteBuffer:
    def __init__(self, capacity: int = 180):
        self.capacity = capacity
        self._data: dict[int, int] = {}       # 분 시작 epoch 초 → 값
        self._lock = threading.Lock()

    def merge(self, bins: Bins) -> None:
        """같은 분은 새 값으로 덮는다. 가장 최근 분에서 capacity를 넘는 분은 버린다."""
        step = bins.bin_seconds or MINUTE
        with self._lock:
            for i, v in enumerate(bins.values):
                self._data[(bins.start_ts + i * step) // MINUTE * MINUTE] = v
            if self._data:
                floor = max(self._data) - (self.capacity - 1) * MINUTE
                for ts in [t for t in self._data if t < floor]:
                    del self._data[ts]

    def series(self, end_ts: int) -> Bins:
        """end_ts가 든 분까지 capacity칸. 빈 칸은 0."""
        end = int(end_ts) // MINUTE * MINUTE
        start = end - (self.capacity - 1) * MINUTE
        with self._lock:
            values = [self._data.get(start + i * MINUTE, 0) for i in range(self.capacity)]
        return Bins(start, MINUTE, values)
