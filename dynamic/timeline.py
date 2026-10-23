"""Observation-window arithmetic.

One time unit is 15 minutes.  The generator simulates [0, 222): the first 126
units are warm-up and are discarded, leaving a 24-hour observation window split
into twelve 2-hour slots.  Re-optimization happens at the start of each slot.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Tuple

MINUTES_PER_UNIT = 15.0


@dataclass(frozen=True)
class Timeline:
    warmup: float = 126.0
    horizon: float = 222.0
    window: float = 8.0
    minutes_per_unit: float = MINUTES_PER_UNIT

    def __post_init__(self) -> None:
        span = self.horizon - self.warmup
        if span <= 0:
            raise ValueError(f"horizon {self.horizon} must exceed warmup {self.warmup}")
        if self.window <= 0:
            raise ValueError(f"window must be positive, got {self.window}")
        slots = span / self.window
        if abs(slots - round(slots)) > 1e-9:
            raise ValueError(
                f"Observation span {span} is not a whole number of "
                f"{self.window}-unit windows"
            )

    @property
    def num_slots(self) -> int:
        return int(round((self.horizon - self.warmup) / self.window))

    def reopt_time(self, slot: int) -> float:
        """Instant at which slot ``slot`` is re-optimized."""
        self._check(slot)
        return self.warmup + slot * self.window

    def window_bounds(self, slot: int) -> Tuple[float, float]:
        start = self.reopt_time(slot)
        return start, start + self.window

    def snapshot_id(self, slot: int) -> str:
        """Matches the generator's own ``s000``..``s011`` labelling."""
        self._check(slot)
        return f"s{slot:03d}"

    def to_hours(self, t: float) -> float:
        """Observation time in hours, 0 at the end of warm-up."""
        return (t - self.warmup) * self.minutes_per_unit / 60.0

    def slot_of(self, t: float) -> int:
        """Slot whose window contains ``t``; raises outside the observation."""
        if t < self.warmup or t >= self.horizon:
            raise ValueError(
                f"t={t} is outside the observation window "
                f"[{self.warmup}, {self.horizon})"
            )
        return int((t - self.warmup) // self.window)

    def _check(self, slot: int) -> None:
        if not 0 <= slot < self.num_slots:
            raise IndexError(f"slot {slot} outside 0..{self.num_slots - 1}")

    def as_dict(self) -> dict:
        return {
            "warmup": self.warmup,
            "horizon": self.horizon,
            "window": self.window,
            "minutes_per_unit": self.minutes_per_unit,
        }

    @classmethod
    def from_json(cls, path: str | Path) -> "Timeline":
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(
            warmup=float(payload.get("warmup", 126.0)),
            horizon=float(payload.get("horizon", 222.0)),
            window=float(payload.get("window", 8.0)),
            minutes_per_unit=float(payload.get("minutes_per_unit", MINUTES_PER_UNIT)),
        )


DEFAULT_TIMELINE = Timeline()
