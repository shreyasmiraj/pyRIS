"""The live traces, worked out piece by piece: with each picture only what has come since the last one is looked at, however long the time that is shown.

A stretch of samples that gives one point of the picture always begins at the same sample. Otherwise a pulse would be in another stretch in each picture, and
the line would tremble although the signal stands still.
"""

from __future__ import annotations

import time

import numpy as np

PULL = 0.05  # so much of the distance to its place is made good with each picture
BEHIND_S = 0.03  # the right edge is so far behind the newest sample: these come in blocks, and without it the end of the line would be seen
LOST_S = 0.5  # further away than that, the edge jumps to its place


class Rolling:
    def __init__(self, engine):
        self.e = engine
        self._want = self._key = self._head = None  # (seconds, points); which listening it was; the sample at the right edge
        self._at, self._drawn = 0, 0.0  # samples looked at; time of the last picture

    def _begin(self, seconds: float, points: int, rate: float, first: int, v: np.ndarray) -> tuple[int, np.ndarray]:
        self.step = max(1, int(np.ceil(seconds * rate / max(1, points))))  # samples of a stretch
        self.n = int(np.ceil((seconds + LOST_S) * rate / self.step)) + 2  # stretches that are kept
        self._low, self._top = np.empty((self.n, v.shape[1])), np.empty((self.n, v.shape[1]))
        self._head = None
        if len(v) > (half := -first % self.step):  # the first stretch is not whole
            first, v = first + half, v[half:]
        self._oldest = first // self.step
        return first, v

    def _take(self, first: int, v: np.ndarray) -> None:
        """Samples from number first on into their stretches."""
        while len(v):
            begun = first % self.step
            if begun or len(v) < self.step:
                n = min(self.step - begun, len(v))
                part = v[None, :n]
            else:
                n = min(len(v) // self.step, self.n) * self.step
                part = v[:n].reshape(-1, self.step, v.shape[1])
            rows = (first // self.step + np.arange(len(part))) % self.n
            low, top = part.min(axis=1), part.max(axis=1)
            if begun:
                low, top = np.minimum(low, self._low[rows]), np.maximum(top, self._top[rows])
            self._low[rows], self._top[rows] = low, top
            first, v = first + n, v[n:]

    def _edge(self, rate: float, now: float) -> float:
        """The sample at the right edge. Samples come in blocks and pictures at times of their own, so the edge goes on by the clock."""
        place = self._at - 1 - BEHIND_S * rate
        head = place if self._head is None else self._head + (now - self._drawn) * rate
        self._head = place if abs(head - place) > LOST_S * rate else head + PULL * (place - head)
        self._drawn = now
        return self._head

    def picture(self, seconds: float, points: int, now: float | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """(times in s, 0 is the right edge; volts [times x channels]; lowest and highest of each channel), about 2 * points times at most."""
        since = self._at if self._want == (seconds, points) else None
        key, rate, first, v = self.e.shown_since(since, self._key, seconds)
        if first != since or key != self._key:
            first, v = self._begin(seconds, points, rate, first, v)
            self._want, self._key = (seconds, points), key
        self._take(first, v)
        self._at = first + len(v)
        if not self._at:
            return np.zeros(0), v[:0], np.zeros(0), np.zeros(0)
        last = (self._at - 1) // self.step
        k = np.arange(max(last - self.n + 1, self._oldest), last + 1)
        low, top = self._low[k % self.n], self._top[k % self.n]
        t = (k * self.step - self._edge(rate, time.perf_counter() if now is None else now)) / rate
        if self.step > 1:
            return np.repeat(t, 2), np.stack([low, top], axis=1).reshape(-1, low.shape[1]), low.min(axis=0), top.max(axis=0)
        return t, top, low.min(axis=0), top.max(axis=0)
