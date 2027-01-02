"""The live traces of the auxiliary recorder, worked out piece by piece (engine/auxrec/rolling.py)."""

import numpy as np
import pytest

from pyris.engine.auxrec.rolling import BEHIND_S, Rolling

RATE, KEPT = 2000.0, 20000


class Recorder:
    """What Rolling asks of the engine, with all samples at hand."""

    def __init__(self, columns=2):
        self.v, self.listened = np.zeros((0, columns)), 1

    def comes(self, n):
        new = np.random.default_rng(len(self.v)).normal(0, 1, (n, self.v.shape[1]))
        self.v = np.concatenate([self.v, new])

    def shown_since(self, at, listened, seconds):
        first = at if at is not None and listened == self.listened and len(self.v) - at <= KEPT else max(0, len(self.v) - round(seconds * RATE))
        return self.listened, RATE, first, self.v[first:].copy()


def expected(e, r, n):
    """Lowest and highest of the last n stretches, from all samples at once."""
    last = (len(e.v) - 1) // r.step
    return np.array([f(e.v[k * r.step:(k + 1) * r.step], axis=0) for k in range(last - n + 1, last + 1) for f in (np.min, np.max)])


@pytest.mark.parametrize("blocks", [(100,), (1, 7, 40, 333), (3000, 11)])
def test_piece_by_piece_it_is_the_same_as_at_once(blocks):
    e = Recorder()
    r = Rolling(e)
    for i in range(60):
        e.comes(blocks[i % len(blocks)])
        t, v, low, top = r.picture(4.0, 300, now=i * 0.05)
        assert len(t) == len(v) and (np.diff(t[::2]) > 0).all()
        assert np.array_equal(v, expected(e, r, len(v) // 2))
        assert np.array_equal(low, v.min(axis=0)) and np.array_equal(top, v.max(axis=0))
    assert len(v) >= 2 * min(300, len(e.v) // r.step)


def test_a_pulse_keeps_its_shape_while_it_moves():
    e = Recorder(1)
    r, seen = Rolling(e), set()
    e.v = np.zeros((9000, 1))
    e.v[8990:8997] = 5
    for i in range(40):
        e.v = np.concatenate([e.v, np.zeros((100, 1))])
        _t, v, _low, _top = r.picture(4.0, 300, now=i * 0.05)
        seen.add(int((v > 1).sum()))
    assert len(seen) == 1


def test_it_goes_on_evenly_although_the_samples_come_in_blocks():
    e = Recorder(1)
    r, shown, at, now = Rolling(e), [], [], 0.0
    e.comes(10000)
    for i in range(200):
        now += (0.033, 0.066, 0.05)[i % 3]
        if (n := int(now / 0.05) * 100 + 10000 - len(e.v)) > 0:  # blocks of 50 ms
            e.comes(n)
        r.picture(4.0, 300, now)
        shown.append(r._head / RATE)
        at.append(now)
    off = (np.array(shown) - at)[60:]
    assert np.abs(np.diff(off)).max() < 0.004  # from one picture to the next; with the newest sample at the edge up to 50 ms
    assert ((5 - 0.05 - BEHIND_S < off) & (off < 5)).all()


def test_other_seconds_a_new_start_and_a_long_pause_begin_afresh():
    e = Recorder()
    r = Rolling(e)
    assert len(r.picture(4.0, 300, now=0.0)[0]) == 0  # nothing has come yet
    e.comes(30000)
    for seconds in (4.0, 2.0, 8.0):
        t, v, *_ = r.picture(seconds, 300, now=1.0)
        assert np.array_equal(v, expected(e, r, len(v) // 2)) and t[0] == pytest.approx(-seconds, abs=0.1)
    e.comes(KEPT + 5000)
    t, v, *_ = r.picture(8.0, 300, now=2.0)
    assert np.array_equal(v, expected(e, r, len(v) // 2)) and t[0] == pytest.approx(-8, abs=0.1)
    e.listened, e.v = 2, e.v[:0]
    e.comes(50)
    t, v, *_ = r.picture(8.0, 300, now=2.1)
    assert np.array_equal(v, expected(e, r, len(v) // 2)) and len(v) == 2 * np.ceil(50 / r.step)


def test_few_samples_are_drawn_as_they_are():
    e = Recorder()
    r = Rolling(e)
    e.comes(5000)
    t, v, *_ = r.picture(0.5, 1200, now=0.0)
    assert r.step == 1 and np.array_equal(v, e.v[-len(v):])
