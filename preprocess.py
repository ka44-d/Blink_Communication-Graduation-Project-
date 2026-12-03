from __future__ import annotations

import math

import cv2
import numpy as np

from .config import PreprocessConfig


class FramePreprocessor:
    def __init__(self, cfg: PreprocessConfig) -> None:
        self.cfg = cfg
        self._clahe = cv2.createCLAHE(clipLimit=cfg.clahe_clip,
                                      tileGridSize=(cfg.clahe_tile, cfg.clahe_tile))
        self._gamma = 1.0
        self._lut_key: float | None = None
        self._lut: np.ndarray | None = None

    def __call__(self, frame: np.ndarray) -> np.ndarray:
        c = self.cfg
        if not c.enabled:
            return frame
        out = frame
        if c.gamma_enabled:
            g = self._update_gamma(frame)
            if abs(g - 1.0) > 0.02:
                out = cv2.LUT(out, self._get_lut(g))
        if c.clahe_enabled:
            l, a, b = cv2.split(cv2.cvtColor(out, cv2.COLOR_BGR2LAB))
            out = cv2.cvtColor(cv2.merge((self._clahe.apply(l), a, b)), cv2.COLOR_LAB2BGR)
        return out

    def _update_gamma(self, frame: np.ndarray) -> float:
        c = self.cfg
        if c.fixed_gamma > 0:
            return c.fixed_gamma
        small = cv2.resize(frame, (64, 48), interpolation=cv2.INTER_AREA)
        mean = float(np.clip(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).mean() / 255.0, 0.02, 0.98))
        if abs(mean - c.gamma_target) <= c.gamma_deadband:
            desired = 1.0
        else:   # solve mean ** g == target; g < 1 brightens, g > 1 darkens
            desired = float(np.clip(math.log(c.gamma_target) / math.log(mean), c.gamma_min, c.gamma_max))
        self._gamma += c.gamma_smoothing * (desired - self._gamma)   # smooth: no flicker
        return self._gamma

    def _get_lut(self, g: float) -> np.ndarray:
        key = round(g, 2)
        if key != self._lut_key:
            self._lut_key = key
            self._lut = (np.power(np.arange(256) / 255.0, key) * 255).astype(np.uint8)
        return self._lut