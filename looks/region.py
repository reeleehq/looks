"""A tracked region, compiled to a per-frame condition: the data half of ``region``.

The caller holds per-frame boxes (from pose or face landmarks, say); this module
turns them into one ffmpeg expression, true where a pixel is inside the box
that is active at time ``T``. It detects nothing and knows no filter but the
expression vocabulary.

A box is ``(t, x, y, w, h)``: seconds, then the box as fractions of the frame,
top-left origin (the convention of :mod:`looks.motion`). Four rules, all of
them fail-closed, because a missed detection must not unmask a frame:

- **padding** grows each box on every side; **min_size** is a floor on its
  width and height;
- **union**: a box covers the bounding box of every sample within ``union_s``
  of it, so a frame whose own detection is missing or small is still covered
  by its neighbours';
- a sample holds until the next one, but never longer than ``max_gap_s``;
- anywhere no sample holds (before the first, after the last, inside a longer
  gap) the **whole frame** is the region.

>>> sched = region_schedule([(0, .1, .1, .2, .2), (1, .5, .5, .2, .2)], max_gap_s=2)
>>> [(a, b) for a, b, _ in sched]
[(0.0, 1.0), (1.0, 3.0)]
>>> region_condition(sched)
'if(lt(T,1),if(lt(T,0),1,gte(X,0.1*W)*lt(X,0.3*W)*gte(Y,0.1*H)*lt(Y,0.3*H)),if(lt(T,3),gte(X,0.5*W)*lt(X,0.7*W)*gte(Y,0.5*H)*lt(Y,0.7*H),1))'
"""

from __future__ import annotations

import math
from typing import Optional, Sequence

#: The whole frame, as a box.
WHOLE_FRAME = (0.0, 0.0, 1.0, 1.0)


class RegionError(ValueError):
    """The region data cannot be honoured."""


def _num(value: float) -> str:
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    return text or "0"


def _clean(regions) -> list[tuple]:
    rows = []
    for row in regions:
        if not (
            isinstance(row, Sequence)
            and len(row) == 5
            and all(
                isinstance(c, (int, float))
                and not isinstance(c, bool)
                and math.isfinite(c)
                for c in row
            )
        ):
            raise RegionError(f"a region is (t, x, y, w, h) numbers, got {row!r}")
        t, x, y, w, h = map(float, row)
        if t < 0 or w < 0 or h < 0:
            raise RegionError(f"a region needs t, w, h >= 0, got {row!r}")
        rows.append((t, x, y, w, h))
    if not rows:
        raise RegionError("regions is empty: nothing says where the effect applies")
    rows.sort()
    for a, b in zip(rows, rows[1:]):
        if a[0] == b[0]:
            raise RegionError(f"two regions at t={a[0]}")
    return rows


def region_schedule(
    regions,
    *,
    pad: float = 0.0,
    min_size: float = 0.0,
    union_s: float = 0.0,
    max_gap_s: float = 0.25,
) -> list[tuple[float, float, tuple[float, float, float, float]]]:
    """``(start, end, (x0, y0, x1, y1))`` per sample, boxes clipped to the frame."""
    rows = _clean(regions)
    if min(pad, min_size, union_s) < 0 or max_gap_s <= 0:
        raise RegionError("pad, min_size, union_s must be >= 0 and max_gap_s > 0")
    out = []
    for i, (t, *_rest) in enumerate(rows):
        near = [r for r in rows if abs(r[0] - t) <= union_s] if union_s else [rows[i]]
        x0 = min(r[1] for r in near) - pad
        y0 = min(r[2] for r in near) - pad
        x1 = max(r[1] + r[3] for r in near) + pad
        y1 = max(r[2] + r[4] for r in near) + pad
        for lo, hi, size in ((x0, x1, "x"), (y0, y1, "y")):
            if hi - lo < min_size:
                grow = (min_size - (hi - lo)) / 2
                if size == "x":
                    x0, x1 = lo - grow, hi + grow
                else:
                    y0, y1 = lo - grow, hi + grow
        box = tuple(min(1.0, max(0.0, v)) for v in (x0, y0, x1, y1))
        nxt = rows[i + 1][0] if i + 1 < len(rows) else math.inf
        out.append((t, min(nxt, t + max_gap_s), box))
    return out


def region_condition(schedule) -> str:
    """An expression of ``T``, ``X``, ``Y``, ``W``, ``H``: 1 inside the active box.

    A balanced ``if`` tree over the schedule's boundaries (depth ``log2 n``,
    inside ffmpeg's expression nesting limit however many frames), with ``1``
    (the whole frame) wherever no sample holds.
    """
    pieces = []  # (start, end, leaf) tiling [-inf, inf)
    cursor = -math.inf
    for start, end, (x0, y0, x1, y1) in schedule:
        if start > cursor:
            pieces.append((cursor, start, "1"))
        leaf = (
            f"gte(X,{_num(x0)}*W)*lt(X,{_num(x1)}*W)"
            f"*gte(Y,{_num(y0)}*H)*lt(Y,{_num(y1)}*H)"
        )
        pieces.append((start, end, leaf))
        cursor = end
    if math.isfinite(cursor):
        pieces.append((cursor, math.inf, "1"))

    def tree(lo: int, hi: int) -> str:
        if hi - lo == 1:
            return pieces[lo][2]
        mid = (lo + hi) // 2
        return f"if(lt(T,{_num(pieces[mid][0])}),{tree(lo, mid)},{tree(mid, hi)})"

    return tree(0, len(pieces))
