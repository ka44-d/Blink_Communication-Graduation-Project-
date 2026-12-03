"""Per-user calibration: eye-open reference, blink/wink closed levels, long-blink duration."""
from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path

import numpy as np

from .config import CalibrationConfig, GestureConfig
from .signals import Signals

log = logging.getLogger("blink.calibration")
PROFILE_VERSION = 3
PHASE_GRACE_S = 1.0      # seconds at the start of a wink/long phase before samples are recorded


class CalibrationError(Exception):
    """Raised with a user-readable reason when calibration cannot produce usable thresholds."""


@dataclass
class EyeRef:
    ear_open: float
    ear_closed: float
    bs_open: float | None = None
    bs_closed: float | None = None


@dataclass
class CalibrationProfile:
    left: EyeRef
    right: EyeRef
    blink_median_s: float = 0.2
    long_blink_s: float = 0.9
    created_at: float = field(default_factory=time.time)
    version: int = PROFILE_VERSION

    @staticmethod
    def default() -> "CalibrationProfile":
        return CalibrationProfile(EyeRef(0.30, 0.10), EyeRef(0.30, 0.10))

    def save(self, path: str | Path) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        os.replace(tmp, p)

    @staticmethod
    def load(path: str | Path) -> "CalibrationProfile | None":
        p = Path(path)
        if not p.exists():
            return None
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if d.get("version") != PROFILE_VERSION:
                return None
            return CalibrationProfile(EyeRef(**d["left"]), EyeRef(**d["right"]), d["blink_median_s"],
                                      d["long_blink_s"], d["created_at"], d["version"])
        except (OSError, ValueError, KeyError, TypeError) as exc:
            log.warning("Ignoring unreadable calibration file %s: %s", p, exc)
            return None


def _robust_open(values: list[float]) -> float:
    """Median of the upper 70% of samples (excludes blinks that happened during the open phase)."""
    a = np.sort(np.asarray(values))
    return float(np.median(a[int(len(a) * 0.3):]))


class Calibrator:
    def __init__(self, cfg: CalibrationConfig, gesture_cfg: GestureConfig) -> None:
        self.cfg, self.gcfg = cfg, gesture_cfg
        self._open: list[Signals] = []
        self._blink: list[Signals] = []
        self._right: list[Signals] = []
        self._left: list[Signals] = []
        self._long: list[Signals] = []

    def feed_open(self, s: Signals) -> None:
        if s.valid and s.stable:
            self._open.append(s)

    def feed_blink(self, s: Signals) -> None:
        if s.valid and s.stable:
            self._blink.append(s)

    def feed_right(self, s: Signals) -> None:
        if s.valid and s.stable:
            self._right.append(s)

    def feed_left(self, s: Signals) -> None:
        if s.valid and s.stable:
            self._left.append(s)

    def feed_long(self, s: Signals) -> None:
        if s.valid and s.stable:
            self._long.append(s)

    def build(self) -> CalibrationProfile:
        c = self.cfg
        if len(self._open) < c.min_open_samples:
            raise CalibrationError("Face not tracked reliably during the open-eyes phase. "
                                   "Face the camera, keep your head still and improve lighting.")
        o_l = _robust_open([s.left_ear for s in self._open])
        o_r = _robust_open([s.right_ear for s in self._open])
        bs_l = [s.left_bs for s in self._open if s.left_bs is not None]
        bs_r = [s.right_bs for s in self._open if s.right_bs is not None]
        bso_l = float(np.median(bs_l)) if bs_l else None
        bso_r = float(np.median(bs_r)) if bs_r else None

        # --- natural blinks (either eye dropping counts) ---
        blinks = self._segments(self._blink, o_l, o_r,
                                lambda rl, rr: min(rl, rr) < c.blink_ratio, max_dur=1.2)
        if len(blinks) < c.min_blinks:
            raise CalibrationError(f"Only {len(blinks)} natural blinks detected (need {c.min_blinks}). "
                                   "Blink normally during the blink phase and try again.")
        min_l = float(np.percentile([b["min_l"] for b in blinks], 25))
        min_r = float(np.percentile([b["min_r"] for b in blinks], 25))

        # --- winks: one eye closed, the other clearly open ---
        wr = self._segments(self._right, o_l, o_r,
                            lambda rl, rr: rr < c.blink_ratio and rl >= c.wink_other_open_ratio, max_dur=1.5)
        wl = self._segments(self._left, o_l, o_r,
                            lambda rl, rr: rl < c.blink_ratio and rr >= c.wink_other_open_ratio, max_dur=1.5)
        for name, w, other in (("RIGHT", wr, "left"), ("LEFT", wl, "right")):
            if len(w) < c.min_winks:
                raise CalibrationError(f"Only {len(w)} clean {name} winks detected (need {c.min_winks}). "
                                       f"Close ONLY your {name.lower()} eye and keep the {other} eye open.")

        # Closed level: use the weaker of blink / wink closure so a real wink reaches closure ~1.
        closed_r = max(min_r, float(np.median([w["min_r"] for w in wr])))
        closed_l = max(min_l, float(np.median([w["min_l"] for w in wl])))
        for name, o, m in (("left", o_l, closed_l), ("right", o_r, closed_r)):
            if (o - m) / o < c.min_relative_gap:
                raise CalibrationError(f"{name.capitalize()} eye barely changes when closing "
                                       f"(open {o:.2f}, closed {m:.2f}). Close it fully, check lighting/glasses and retry.")

        # --- long blink: both eyes closed for a while ---
        longs = self._segments(self._long, o_l, o_r,
                               lambda rl, rr: max(rl, rr) < c.blink_ratio, min_dur=0.35, max_dur=4.0)
        if len(longs) < c.min_long_blinks:
            raise CalibrationError(f"Only {len(longs)} long blinks detected (need {c.min_long_blinks}). "
                                   "Close BOTH eyes firmly for about one second, then open.")
        median_s = float(np.median([b["dur"] for b in blinks]))
        median_long = float(np.median([b["dur"] for b in longs]))
        long_s = max(c.long_blink_fraction * median_long, 1.5 * median_s)
        long_s = min(max(long_s, self.gcfg.long_blink_min_s), self.gcfg.long_blink_max_s)

        # --- blendshape closed level: from blinks + that eye's own winks ---
        mx_l = [b["max_bl"] for b in blinks + wl if b["max_bl"] is not None]
        mx_r = [b["max_br"] for b in blinks + wr if b["max_br"] is not None]
        prof = CalibrationProfile(
            EyeRef(o_l, closed_l, bso_l, float(np.median(mx_l)) if mx_l else None),
            EyeRef(o_r, closed_r, bso_r, float(np.median(mx_r)) if mx_r else None),
            median_s, long_s)
        log.info("Calibration: L open=%.3f closed=%.3f | R open=%.3f closed=%.3f | blinks=%d winks R/L=%d/%d "
                 "long=%d (median %.2fs) -> long blink %.2fs", o_l, closed_l, o_r, closed_r,
                 len(blinks), len(wr), len(wl), len(longs), median_long, long_s)
        return prof

    @staticmethod
    def _segments(samples: list[Signals], o_l: float, o_r: float, pred,
                  min_dur: float = 0.0, max_dur: float = 1.2) -> list[dict]:
        """Group consecutive samples satisfying pred(left_ratio, right_ratio) into closure segments."""
        out: list[dict] = []
        cur: list[Signals] = []

        def close_segment() -> None:
            if len(cur) >= 2:
                dur = cur[-1].ts - cur[0].ts + 1 / 30
                if min_dur <= dur <= max_dur:
                    bl = [s.left_bs for s in cur if s.left_bs is not None]
                    br = [s.right_bs for s in cur if s.right_bs is not None]
                    out.append({"dur": dur, "min_l": min(s.left_ear for s in cur),
                                "min_r": min(s.right_ear for s in cur),
                                "max_bl": max(bl) if bl else None, "max_br": max(br) if br else None})
            cur.clear()

        prev_ts = None
        for s in samples:
            if prev_ts is not None and s.ts - prev_ts > 0.2:
                close_segment()
            prev_ts = s.ts
            if pred(s.left_ear / o_l, s.right_ear / o_r):
                cur.append(s)
            else:
                close_segment()
        close_segment()
        return out


class Phase(Enum):
    READY = "ready"
    OPEN = "open"
    BLINK = "blink"
    RIGHT_WINK = "right_wink"
    LEFT_WINK = "left_wink"
    LONG = "long"
    DONE = "done"


@dataclass
class SessionStatus:
    phase: Phase
    instruction: str
    progress: float            # 0..1 within the current phase
    done: bool = False


class CalibrationSession:
    """Time-driven wizard around Calibrator. UI-agnostic: the caller renders the status."""

    TEXT = {Phase.READY: "Get ready: sit comfortably, face the camera",
            Phase.OPEN: "Look at the camera with eyes naturally open",
            Phase.BLINK: "Blink naturally (normal blinks, about once every 2-3 seconds)",
            Phase.RIGHT_WINK: "Wink your RIGHT eye (keep left open), like you will use it. Repeat",
            Phase.LEFT_WINK: "Wink your LEFT eye (keep right open), like you will use it. Repeat",
            Phase.LONG: "Close BOTH eyes firmly for 1 second, open, wait, repeat",
            Phase.DONE: "Calibration complete"}
    ORDER = [Phase.READY, Phase.OPEN, Phase.BLINK, Phase.RIGHT_WINK, Phase.LEFT_WINK, Phase.LONG, Phase.DONE]

    def __init__(self, cfg: CalibrationConfig, gesture_cfg: GestureConfig) -> None:
        self.cfg = cfg
        self.calibrator = Calibrator(cfg, gesture_cfg)
        self.phase = Phase.READY
        self._t0: float | None = None

    def update(self, s: Signals) -> SessionStatus:
        if self._t0 is None:
            self._t0 = s.ts
        c = self.cfg
        length = {Phase.READY: c.ready_s, Phase.OPEN: c.open_s, Phase.BLINK: c.blink_s,
                  Phase.RIGHT_WINK: c.wink_s, Phase.LEFT_WINK: c.wink_s,
                  Phase.LONG: c.long_s}.get(self.phase, 1.0)
        in_grace = (s.ts - self._t0) < PHASE_GRACE_S
        if self.phase == Phase.OPEN:
            self.calibrator.feed_open(s)
        elif self.phase == Phase.BLINK:
            self.calibrator.feed_blink(s)
        elif self.phase == Phase.RIGHT_WINK and not in_grace:
            self.calibrator.feed_right(s)
        elif self.phase == Phase.LEFT_WINK and not in_grace:
            self.calibrator.feed_left(s)
        elif self.phase == Phase.LONG and not in_grace:
            self.calibrator.feed_long(s)
        progress = min((s.ts - self._t0) / length, 1.0)
        if progress >= 1.0 and self.phase != Phase.DONE:
            self.phase = self.ORDER[self.ORDER.index(self.phase) + 1]
            self._t0 = s.ts
            progress = 0.0
        return SessionStatus(self.phase, self.TEXT[self.phase], progress, self.phase == Phase.DONE)

    def result(self) -> CalibrationProfile:
        return self.calibrator.build()