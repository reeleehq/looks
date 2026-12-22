"""A camera path, compiled to an ffmpeg fragment — the compile half of RULE G.

RULE G splits authored geometry from its compilation. ``burns`` owns the
**authored** side: a ``BurnsPath`` with keyframes and easing, which exists
because someone chose it as the shot. ``looks`` owns the **compiled** side,
because a moving window expressed as ``crop=x='iw*(...)'`` is ffmpeg vocabulary
and nothing else — the same reason ``looks`` owns every other filter string.

So this module takes keyframes and returns a string. It does not ease, does not
sample a path, does not decide where a camera should go, and **never imports
burns** — the dependency points ``burns -> looks``, which is legal because
``looks`` is stdlib-only, and the reverse stays forbidden because ``burns``
pulls ``moviepy``, which pulls a GPL ffmpeg binary. A window here is anything
with ``.x``/``.y``/``.w``/``.h`` in burns' normalised, top-left, window-fraction
convention. Adopting a third rect convention is the mistake ``muvid.CropWindow``'s
docstring already exists to prevent.

Easing lives on the far side of this boundary on purpose. An eased path is
sampled by its owner into as many keyframes as it needs, and what arrives here
is interpolated **linearly** between them. That is not a limitation being
tolerated; it is what makes the seam a seam: ``looks`` never has to know what
`ease_in_out_cubic` means, and ``burns`` never has to know what ``in_time`` is.

## Which filter, and why it is not a matter of taste

Measured on ffmpeg 8.1, 2026-09-02 — the full transcript is
``docs/research/00f_motion_filters_evidence.md``.

===================================  ==========  ==================================
motion                               filter      why
===================================  ==========  ==================================
static window                        ``crop``    no clock needed; any aspect
**pan** (position varies)            ``crop``    per-frame ``x``/``y``; any aspect
**zoom** (window size varies)        ``zoompan`` ``crop`` structurally cannot
===================================  ==========  ==================================

The third row is the one that decides the module. ``crop``'s ``w``/``h`` do not
merely evaluate once — ``t`` is not in scope for them and the filter **refuses
to configure**, which is structural: a filter link has one fixed frame size. So
a Ken Burns path, which is a zoom by definition, is not compilable to ``crop``
at all.

This **overturns a recorded fleet fact.** ``muvid._crop_filter``'s docstring —
propagated by two of this package's own research notes into a warning aimed at
the ``burns`` owner — says *"Not zoompan: its expression vocabulary has no t at
all, and it duplicates frames on video input."* Both premises are true and the
conclusion is wrong: ``t`` is undefined but ``in_time`` is not, and the
duplication is the default ``d`` rather than a property of the filter (``d=1``
gives exactly 1:1, measured 20 frames from 20). ``muvid``'s own code is correct
— it compiles a *pan*, which is the case where ``crop`` is right and simpler.

Four ``zoompan`` traps are compiled away here so that no caller has to
remember them, the last one only when asked:

- its ``x``/``y`` are in **original input pixels**, not zoomed ones (60.5 dB
  against the reference versus 6.3 dB for the other reading);
- its ``fps`` **silently retimes** — at ``fps=25`` on a 10 fps source the frame
  count is unchanged and the clip is 60% shorter, so it is required here, never
  defaulted;
- its ``zoom`` is one scalar, so the visible window is always geometrically
  similar to the source frame, and a window that is not is refused rather than
  distorted on one axis;
- it **rounds the window to whole input pixels** (even ones on 4:2:0), so a slow push
  stalls and jumps, and a pan through ``crop`` does too. ``compile_motion(oversample=)``
  enlarges the input until a step is too small to see.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional, Protocol, Sequence, Union, runtime_checkable

from looks.geometry import GeometryError, Size
from looks.params import is_whole

#: Two normalised fractions are the same window edge within this. Tighter than
#: any authoring tool's precision and looser than float noise from easing
#: arithmetic, which is where these numbers come from.
EPSILON = 1e-9

#: How many decimals of a normalised fraction reach the filter string. At 1e-6
#: of a 3840-pixel frame that is 0.004 px — far below the integer rounding both
#: filters do anyway, and it keeps the emitted string readable.
PRECISION = 6

#: ``zoompan`` clamps its ``zoom`` here, **silently**. Measured: against a
#: reference built with ``crop``+``scale``, z=10 scores 54.4 dB and z=12 scores
#: 13.2 dB — the second is not a worse rendering of the window asked for, it is
#: a correct rendering of a different one. So the smallest window ``zoompan``
#: can show is 1/10 of the frame, and asking for less is refused here rather
#: than honoured as something else.
MAX_ZOOM = 10.0

#: The consequence of :data:`MAX_ZOOM`, in the units this module speaks.
MIN_WINDOW_FRACTION = 1.0 / MAX_ZOOM

#: How far two windows' aspect ratios may differ, relatively, and still count as
#: the same shape. Float noise only — this is NOT a place to absorb quantisation.
#: A caller reading windows out of integer pixel boxes (burns' `sample_box` does)
#: gets ratios spread by up to a pixel's worth, and the fix is for that caller to
#: normalise the aspect it intended, not for this to look the other way: widening
#: it here would silently render a shape nobody asked for.
ASPECT_TOLERANCE = 1e-6

#: Prepended to a moving ``crop`` and never to a static one. ``t`` must start at
#: 0 for a ramp to mean anything; adding it unconditionally would change a path
#: that already works. Inherited verbatim, reason included, from
#: ``muvid.footage.assemble._crop_filter``.
TIMEBASE_RESET = "setpts=PTS-STARTPTS"


class MotionError(GeometryError):
    """A path that cannot be compiled, or that would compile to a lie."""


@runtime_checkable
class WindowLike(Protocol):
    """Burns' convention: normalised, top-left origin, window fractions.

    Structural on purpose — ``burns.Rect`` satisfies it without ``looks``
    importing ``burns``, and so does anything else a caller already has.
    """

    x: float
    y: float
    w: float
    h: float


@dataclass(frozen=True)
class Window:
    """A concrete :class:`WindowLike`, for callers who do not already have one.

    >>> Window(0.25, 0.25, 0.5, 0.5)
    Window(x=0.25, y=0.25, w=0.5, h=0.5)

    The whole frame is the identity window:

    >>> Window.full()
    Window(x=0.0, y=0.0, w=1.0, h=1.0)
    """

    x: float
    y: float
    w: float
    h: float

    @classmethod
    def full(cls) -> "Window":
        """The window covering the whole frame."""
        return cls(0.0, 0.0, 1.0, 1.0)


@dataclass(frozen=True)
class Keyframe:
    """A window, at a time in seconds from the start of the clip.

    >>> Keyframe(0.0, Window.full())
    Keyframe(t=0.0, window=Window(x=0.0, y=0.0, w=1.0, h=1.0))
    """

    t: float
    window: WindowLike


def _num(value: float) -> str:
    """A float as the filter string sees it, without a trailing-zero tail.

    >>> _num(0.5), _num(1.0), _num(1 / 3)
    ('0.5', '1', '0.333333')
    """
    text = f"{value:.{PRECISION}f}".rstrip("0").rstrip(".")
    return text or "0"


def _check(keyframes: Sequence[Keyframe]) -> tuple[Keyframe, ...]:
    """Every refusal this module makes about a path, in one place."""
    frames = tuple(keyframes)
    if not frames:
        raise MotionError("a path needs at least one keyframe; got none")
    last: Optional[float] = None
    for i, k in enumerate(frames):
        for name in ("x", "y", "w", "h"):
            if not hasattr(k.window, name):
                raise MotionError(
                    f"keyframe {i}'s window has no .{name} — a window is "
                    "burns' convention: normalised x/y/w/h, top-left origin"
                )
            value = getattr(k.window, name)
            if not isinstance(value, (int, float)) or value != value:
                raise MotionError(
                    f"keyframe {i}'s .{name} is {value!r}, which is not a "
                    "number. An unreadable window is a refusal, not a default."
                )
        if k.window.w <= 0 or k.window.h <= 0:
            raise MotionError(
                f"keyframe {i} has a window of zero or negative extent "
                f"({_num(k.window.w)} x {_num(k.window.h)})"
            )
        if (
            k.window.x < -EPSILON
            or k.window.y < -EPSILON
            or k.window.x + k.window.w > 1 + EPSILON
            or k.window.y + k.window.h > 1 + EPSILON
        ):
            raise MotionError(
                f"keyframe {i}'s window leaves the frame: x+w="
                f"{_num(k.window.x + k.window.w)}, y+h="
                f"{_num(k.window.y + k.window.h)}. ffmpeg would clamp this to "
                "a different framing than the one authored, silently."
            )
        if not math.isfinite(k.t):
            raise MotionError(
                f"keyframe {i} is at t={k.t!r}, which is not a finite time. "
                "A keyframe needs a real moment, not NaN or infinity."
            )
        if last is not None and k.t <= last:
            raise MotionError(
                f"keyframe {i} is at t={_num(k.t)}, not after t={_num(last)}. "
                "Keyframes must be strictly increasing in time — a path that "
                "revisits a moment is not a path."
            )
        last = k.t
    if frames[0].t < -EPSILON:
        raise MotionError(f"the first keyframe is at t={_num(frames[0].t)}, before 0")
    return frames


def is_static(keyframes: Sequence[Keyframe]) -> bool:
    """Does the window never move? Then no clock is needed at all.

    >>> a, b = Window(0, 0, 0.5, 0.5), Window(0, 0, 0.5, 0.5)
    >>> is_static([Keyframe(0, a), Keyframe(2, b)])
    True
    >>> is_static([Keyframe(0, a), Keyframe(2, Window(0.5, 0, 0.5, 0.5))])
    False
    """
    frames = _check(keyframes)
    first = frames[0].window
    return all(
        abs(getattr(k.window, n) - getattr(first, n)) <= EPSILON
        for k in frames
        for n in ("x", "y", "w", "h")
    )


def zooms(keyframes: Sequence[Keyframe]) -> bool:
    """Does the window's SIZE change? That is the question that picks a filter.

    >>> full, half = Window.full(), Window(0.25, 0.25, 0.5, 0.5)
    >>> zooms([Keyframe(0, full), Keyframe(2, half)])
    True

    A pan is a move at constant size, and does not zoom:

    >>> zooms([Keyframe(0, Window(0, 0, 0.5, 1)), Keyframe(2, Window(0.5, 0, 0.5, 1))])
    False
    """
    frames = _check(keyframes)
    first = frames[0].window
    return any(
        abs(getattr(k.window, n) - getattr(first, n)) > EPSILON
        for k in frames
        for n in ("w", "h")
    )


def ramp(points: Sequence[tuple[float, float]], clock: str) -> str:
    """Piecewise-linear interpolation of ``points`` as one ffmpeg expression.

    A sum of clamped ramps rather than nested ``if()``: it is exact at every
    knot, linear between them, and — the property that matters — **flat outside
    the path on both sides**, because every term saturates. That is the clamping
    ``muvid._crop_filter`` does at two keyframes, generalised to N without
    growing a branch.

    >>> ramp([(0.0, 10.0)], "t")
    '10'
    >>> ramp([(0.0, 0.0), (2.0, 1.0)], "t")
    '(0+(1)*min(max((t-0)/2,0),1))'

    Held before the first keyframe and after the last, which is what stops a
    clip that outlives its path from drifting off the end:

    >>> ramp([(1.0, 5.0), (3.0, 9.0)], "in_time")
    '(5+(4)*min(max((in_time-1)/2,0),1))'

    A segment that does not move contributes ``0 * something``, so it is not
    emitted; an axis that never moves collapses to the constant it is. This is
    not cosmetic — it is the difference between ffmpeg evaluating an expression
    per frame and reading a number once:

    >>> ramp([(0.0, 0.4), (2.0, 0.4), (5.0, 0.9)], "t")
    '(0.4+(0.5)*min(max((t-2)/3,0),1))'
    >>> ramp([(0.0, 0.25), (2.0, 0.25)], "t")
    '0.25'
    """
    if not points:
        raise MotionError("a ramp needs at least one point")
    terms = []
    for (t0, v0), (t1, v1) in zip(points, points[1:]):
        span = t1 - t0
        if span <= 0:
            raise MotionError(f"a ramp segment has non-positive span {_num(span)}")
        if abs(v1 - v0) <= EPSILON:
            continue
        terms.append(
            f"({_num(v1 - v0)})*min(max(({clock}-{_num(t0)})/{_num(span)},0),1)"
        )
    start = _num(points[0][1])
    if not terms:
        return start
    return "(" + "+".join([start, *terms]) + ")"


def crop_fragment(keyframes: Sequence[Keyframe]) -> str:
    """A path of constant window size, compiled to ``crop``.

    Normalised fractions become pixels only once the source dimensions are
    known, and the only thing that knows them is ffmpeg — hence ``iw``/``ih``
    rather than arithmetic here. That is what makes the fragment
    resolution-independent and input-index-free, which is what lets a consumer
    splice it into a filter string it already owns.

    >>> crop_fragment([Keyframe(0, Window(0.25, 0.1, 0.5, 0.5))])
    "crop=w='iw*0.5':h='ih*0.5':x='iw*0.25':y='ih*0.1'"

    A moving window gets its clock reset, and only then:

    >>> print(crop_fragment([
    ...     Keyframe(0, Window(0, 0, 0.5, 1)),
    ...     Keyframe(2, Window(0.5, 0, 0.5, 1)),
    ... ]))
    setpts=PTS-STARTPTS,crop=w='iw*0.5':h='ih*1':x='iw*(0+(0.5)*min(max((t-0)/2,0),1))':y='ih*0'

    Raises:
        MotionError: If the window's size varies. ``crop``'s ``w``/``h`` do not
            accept ``t`` — the filter refuses to configure — so this is not a
            missing feature that could be added later.
    """
    frames = _check(keyframes)
    if zooms(frames):
        raise MotionError(
            "this path zooms, and `crop` cannot express a zoom: `t` is not in "
            "scope for its `w`/`h` and the filter refuses to configure. Use "
            "compile_motion(), which picks `zoompan` for this case."
        )
    first = frames[0].window
    w = f"iw*{_num(first.w)}"
    h = f"ih*{_num(first.h)}"
    if is_static(frames):
        body = f"crop=w='{w}':h='{h}':x='iw*{_num(first.x)}':y='ih*{_num(first.y)}'"
        return body
    x = "iw*" + ramp([(k.t, k.window.x) for k in frames], "t")
    y = "ih*" + ramp([(k.t, k.window.y) for k in frames], "t")
    return f"{TIMEBASE_RESET},crop=w='{w}':h='{h}':x='{x}':y='{y}'"


def is_source_shaped(keyframes: Sequence[Keyframe]) -> bool:
    """Is every window geometrically similar to the whole frame?

    The condition ``zoompan`` needs, in the units this module speaks. A window's
    pixel aspect is ``(w*iw)/(h*ih)`` and the source's is ``iw/ih``, so the two
    are similar exactly when the normalised ``w`` and ``h`` are equal — which is
    why this reads as a suspiciously simple comparison.

    >>> is_source_shaped([Keyframe(0, Window(0.1, 0.1, 0.5, 0.5))])
    True
    >>> is_source_shaped([Keyframe(0, Window(0, 0, 1.0, 0.5))])
    False
    """
    frames = _check(keyframes)
    return all(abs(k.window.w - k.window.h) <= EPSILON for k in frames)


def reframe(
    keyframes: Sequence[Keyframe],
    *,
    aspect_tolerance: float = ASPECT_TOLERANCE,
) -> tuple[Optional[Window], tuple[Keyframe, ...]]:
    """Split a path into a static reframing crop and a path relative to it.

    ``zoompan``'s ``zoom`` is one scalar, so it can only ever show a window
    similar to its input. A Ken Burns path over a 4:3 still delivered at 16:9 is
    therefore not directly compilable — and that is the headline case, not an
    edge one.

    The fix is derived geometry, which is why it lives here rather than with
    whoever authored the path: nobody *chooses* the reframe, it falls out of the
    mismatch between the source's shape and the delivery's. Crop the source once
    to the windows' own aspect, then move within that — and the windows, being
    that aspect, are similar to it.

    The crop is the **bounding box of every window**, grown on one axis to reach
    the required aspect and nudged to stay inside the frame. Bounding box rather
    than a centred crop because a centred one can exclude a window the path
    actually visits, which would silently reframe the shot.

    Returns:
        ``(None, keyframes)`` when no reframe is needed — so a path that already
        worked compiles to the identical fragment it did before. Otherwise the
        crop and the path re-expressed against it.

    A path already shaped like its source needs nothing:

    >>> reframe([Keyframe(0, Window(0.25, 0.25, 0.5, 0.5))])[0] is None
    True

    A 16:9-shaped window over a square-normalised frame is reframed, and the
    re-expressed window comes out square — which is what ``zoompan`` requires:

    >>> crop, path = reframe([Keyframe(0, Window(0.0, 0.25, 1.0, 0.5))])
    >>> crop
    Window(x=0.0, y=0.25, w=1.0, h=0.5)
    >>> path[0].window
    Window(x=0.0, y=0.0, w=1.0, h=1.0)

    Raises:
        MotionError: If the windows are not all the same shape (an anisotropic
            zoom, which ``zoompan`` cannot express at all), or if the source
            cannot supply a frame of the needed aspect containing the whole path.
    """
    frames = _check(keyframes)
    if is_source_shaped(frames):
        return None, frames

    ratio = frames[0].window.w / frames[0].window.h
    spread = max(abs(k.window.w / k.window.h - ratio) / ratio for k in frames)
    if spread > aspect_tolerance:
        seen = sorted({round(k.window.w / k.window.h, 6) for k in frames})
        raise MotionError(
            f"the windows are not all the same shape — aspect ratios spread by "
            f"{spread:.2e} relative (seen: {seen[:4]}{'...' if len(seen) > 4 else ''}), "
            f"over a tolerance of {aspect_tolerance:.0e}. `zoompan` scales both "
            "axes by one scalar, so no reframing makes an anisotropic zoom "
            "expressible. If these came from integer pixel boxes, normalise "
            "them to the aspect you meant before compiling — do not widen the "
            "tolerance, which would render a shape nobody asked for."
        )

    left = min(k.window.x for k in frames)
    top = min(k.window.y for k in frames)
    right = max(k.window.x + k.window.w for k in frames)
    bottom = max(k.window.y + k.window.h for k in frames)
    width, height = right - left, bottom - top

    # Grow the deficient axis to reach the required aspect. Growing (never
    # shrinking) is what keeps every window inside the result.
    if width / height < ratio:
        width, height = height * ratio, height
    else:
        width, height = width, width / ratio
    if width > 1 + EPSILON or height > 1 + EPSILON:
        raise MotionError(
            f"this path needs a {_num(width)} x {_num(height)} reframe of the "
            "source to be expressible, which is larger than the source. The "
            "path visits windows too far apart for a frame of that shape to "
            "contain them all."
        )

    # Centre the growth on the bounding box, then slide back inside the frame.
    x = min(max((left + right) / 2 - width / 2, 0.0), 1.0 - width)
    y = min(max((top + bottom) / 2 - height / 2, 0.0), 1.0 - height)
    crop = Window(x, y, width, height)

    moved = tuple(
        Keyframe(
            k.t,
            Window(
                (k.window.x - x) / width,
                (k.window.y - y) / height,
                k.window.w / width,
                k.window.h / height,
            ),
        )
        for k in frames
    )
    return crop, moved


def zoompan_fragment(
    keyframes: Sequence[Keyframe],
    *,
    output: Size,
    fps: float,
    aspect_tolerance: float = ASPECT_TOLERANCE,
) -> str:
    """A path whose window size varies, compiled to ``zoompan``.

    Args:
        output: The delivery size. ``zoompan`` must be told one — it resamples
            the window to a fixed output rather than emitting the window's own
            pixels.
        fps: **The source's frame rate**, required rather than defaulted.
            ``zoompan``'s own default is 25, and passing the wrong one preserves
            the frame *count* while restamping it: 20 frames at 10 fps became 20
            frames at 25 fps, i.e. a 2.0 s clip silently became 0.8 s. A frame
            count check — the obvious check — passes in both cases.

    >>> zoompan_fragment(
    ...     [Keyframe(0, Window.full()), Keyframe(2, Window(0.25, 0.25, 0.5, 0.5))],
    ...     output=Size(1920, 1080), fps=30,
    ... )
    "zoompan=d=1:s=1920x1080:fps=30:z='1/(1+(-0.5)*min(max((in_time-0)/2,0),1))':x='iw*(0+(0.25)*min(max((in_time-0)/2,0),1))':y='ih*(0+(0.25)*min(max((in_time-0)/2,0),1))'"

    Raises:
        MotionError: If any window is not geometrically similar to the source
            frame. ``zoom`` is a single scalar, so the visible region is always
            ``(iw/zoom, ih/zoom)`` — one axis cannot be zoomed differently from
            the other, and honouring one while distorting the other silently is
            the failure this refuses.
    """
    frames = _check(keyframes)
    if fps <= 0:
        raise MotionError(f"fps must be positive; got {_num(fps)}")
    for i, k in enumerate(frames):
        if k.window.w < MIN_WINDOW_FRACTION - EPSILON:
            raise MotionError(
                f"keyframe {i} asks for a window {_num(k.window.w)} of the "
                f"frame, i.e. {_num(1 / k.window.w)}x magnification. `zoompan` "
                f"clamps zoom at {_num(MAX_ZOOM)} and does so SILENTLY — it "
                "would render a different framing, not a worse one. The "
                f"smallest window it can show is {_num(MIN_WINDOW_FRACTION)}."
            )
        # `aspect_tolerance`, NOT `EPSILON`. This check used to hardcode
        # EPSILON (1e-9), which silently overrode the tolerance
        # `compile_motion` documents and accepts — so a caller who widened it
        # was refused anyway, and by a message about the wrong thing: it named
        # the window's size where the real complaint was a 5e-7 aspect drift.
        if abs(k.window.w - k.window.h) > aspect_tolerance:
            raise MotionError(
                f"keyframe {i}'s window is {_num(k.window.w)} x "
                f"{_num(k.window.h)} of the frame, so it is not the source's "
                "shape. `zoompan`'s zoom is one scalar: it can only show a "
                "window similar to the whole frame. Reframe first with a "
                "static crop, then move within it."
            )
    # zoom = 1/nw, and nw is what ramps. Dividing the ramp is exact at every
    # keyframe; ramping 1/nw directly would be exact at the keyframes too but
    # would interpolate the RECIPROCAL between them, which is a different — and
    # visibly non-linear — move.
    size = ramp([(k.t, k.window.w) for k in frames], "in_time")
    x = "iw*" + ramp([(k.t, k.window.x) for k in frames], "in_time")
    y = "ih*" + ramp([(k.t, k.window.y) for k in frames], "in_time")
    rate = _num(fps)
    return (
        f"zoompan=d=1:s={output.width}x{output.height}:fps={rate}:"
        f"z='1/{size}':x='{x}':y='{y}'"
    )


#: A move whose fastest window edge travels less than this many INPUT pixels per frame is
#: "slow": ``zoompan`` and ``crop`` round the window's corner to whole input pixels, so
#: frames repeat and the window then jumps (a judder, not a glide; looks#84).
SLOW_MOVE_PX_PER_FRAME = 1.0

#: How large ``oversample="auto"`` lets the moving filter's input get, in delivery sizes
#: (each way, so 4 is at most 16 times the delivery's pixels). Each step of the move should
#: fall below half an output pixel, which a deep zoom would ask 20x for; those pixels are
#: the cost, so the automatic choice is capped and ``oversample=`` is the way past it.
MAX_AUTO_OVERSAMPLE = 4

#: One input pixel, as a fraction of an output pixel, that a step may not exceed.
STEP_TARGET_PX = 0.5

#: How much of one more whole multiple an input may lack and still be left as it is: an
#: input one pixel short of enough would otherwise be doubled.
OVERSAMPLE_SLACK = 0.02

#: How many input pixels a path asks for, per axis, in delivery sizes. 0: it asks nothing
#: of that axis.
_Need = tuple[float, float]


def _travel(p: Window, q: Window) -> tuple[float, float]:
    """How far the furthest-moving edge goes from ``p`` to ``q``, per axis, as a fraction.

    Under :data:`EPSILON` is standing still, as :func:`is_static` has it: ``x + w`` of two
    identical windows need not cancel exactly, and a hold taken for a slow move would be
    enlarged.
    """
    x = max(abs(q.x - p.x), abs((q.x + q.w) - (p.x + p.w)))
    y = max(abs(q.y - p.y), abs((q.y + q.h) - (p.y + p.h)))
    return (x if x > EPSILON else 0.0, y if y > EPSILON else 0.0)


def _slow_need(frames: Sequence[Keyframe], size: Size, fps: float) -> _Need:
    """What the slow segments of a path over a ``size`` frame need, uncapped.

    One rounding step is ``1 / (k * w)`` of an output pixel when the input is ``k`` times
    the delivery size and the window ``w`` of the frame, so ``k = 1 / (STEP_TARGET_PX * w)``,
    on each axis that moves.
    """
    if fps <= 0:
        raise MotionError(f"fps must be positive; got {_num(fps)}")
    need = [0.0, 0.0]
    for a, b in zip(frames, frames[1:]):
        n = (b.t - a.t) * fps  # frames in the segment
        p, q = a.window, b.window
        x, y = _travel(p, q)
        travel = (x * size.width / n, y * size.height / n)
        # a hold does not move, so it cannot judder; a fast segment does not show it, and
        # does not hide a slow one elsewhere (an eased path has slow tails)
        if not 0.0 < max(travel) < SLOW_MOVE_PX_PER_FRAME:
            continue
        for axis, extent in enumerate((min(p.w, q.w), min(p.h, q.h))):
            if travel[axis] > 0.0:
                need[axis] = max(need[axis], 1.0 / (STEP_TARGET_PX * extent))
    return need[0], need[1]


def _forced_need(frames: Sequence[Keyframe], k: int) -> _Need:
    """An input ``k`` times the delivery size, along the axes the path moves on."""
    moves = [_travel(a.window, b.window) for a, b in zip(frames, frames[1:])]
    return k if any(x for x, _ in moves) else 0, k if any(y for _, y in moves) else 0


def oversample_factor(
    keyframes: Sequence[Keyframe],
    *,
    output: Size,
    fps: float,
    source: Optional[Size] = None,
    cap: int = MAX_AUTO_OVERSAMPLE,
) -> int:
    """How many times the delivery size the moving filter's input should be, so a slow
    move glides (looks#84); 1 when nothing needs doing.

    The filter rounds the window corner to whole input pixels. Where the fastest window
    edge moves under :data:`SLOW_MOVE_PX_PER_FRAME` input pixels per frame, that rounding
    shows, and this is the smallest whole number that brings a rounding step under
    :data:`STEP_TARGET_PX` in every slow segment, at most ``cap``. A fast segment asks for
    nothing, however deep its window.

    ``source`` is the size of the frame the windows are fractions of. Omitted, it is taken
    to be about the delivery size. Given, a small source delivered large is judged by its
    own pixels (it judders at speeds a big one would not), and one that already has the
    pixels needs no scaling.

    >>> out = Size(1920, 1080)
    >>> slow = [Keyframe(0, Window.full()), Keyframe(10, Window(0.035, 0.035, 0.93, 0.93))]
    >>> oversample_factor(slow, output=out, fps=24)
    3
    >>> oversample_factor(slow, output=out, fps=24, source=Size(7680, 4320))
    1
    >>> fast = [Keyframe(0, Window.full()), Keyframe(1, Window(0.02, 0.02, 0.96, 0.96))]
    >>> oversample_factor(fast, output=out, fps=24)
    1
    >>> oversample_factor(fast, output=out, fps=24, source=Size(480, 270))
    3
    """
    frames = _check(keyframes)
    need = _slow_need(frames, source or output, fps)
    if not any(need) or cap < 2:
        return 1
    if source and _multiple(need, output=output, source=source, cap=cap) == 1:
        return 1
    return max(2, min(cap, math.ceil(max(need) - OVERSAMPLE_SLACK)))


def _multiple(
    need: _Need, *, output: Size, source: Size, cap: Optional[int] = None
) -> int:
    """The whole number to scale ``source`` by so it has the pixels ``need`` asks for.

    Never below 1 (an input with more is left as it is), and with a ``cap``, never past
    ``cap`` squared times the delivery's pixels. Only an axis with a need counts: a 16:9
    frame panned sideways for a 9:16 delivery is not enlarged for the height it keeps.

    >>> hd, tall = Size(1920, 1080), Size(1080, 1920)
    >>> _multiple((3, 3), output=hd, source=hd), _multiple((3, 3), output=hd, source=Size(8000, 4500))
    (3, 1)
    >>> _multiple((6.33, 0), output=tall, source=hd, cap=4)
    4
    """
    short = max(
        need[0] * output.width / source.width, need[1] * output.height / source.height
    )
    m = math.ceil(short - OVERSAMPLE_SLACK)
    if cap is not None:
        room = output.width * output.height / (source.width * source.height)
        m = min(m, math.floor(cap * math.sqrt(room)))
    return max(1, m)


def _oversample_filter(
    need: _Need, *, output: Size, source: Optional[Size], cap: Optional[int] = None
) -> str:
    """The ``scale`` that gives the moving filter the input ``need`` asks for, or ``""``.

    Both axes are multiplied by the same whole number (:func:`_multiple`). Scaling to
    ``k`` times the delivery size instead would change the frame's aspect whenever the
    source's differs, and ``scale`` records that in the sample aspect ratio, which
    ``zoompan`` passes on: a 4:3 source came out 640x360 with SAR 3:4, and a reframe one
    pixel off 16:9 with SAR 321:320, which ``concat`` refuses. With no ``source``, ffmpeg
    works the same number out from the frame it is given.
    """
    if not any(need):
        return ""
    if source is not None:
        m = _multiple(need, output=output, source=source, cap=cap)
        return "" if m == 1 else f"scale=iw*{m}:ih*{m}:flags=bicubic,"
    wide, high = _num(need[0] * output.width), _num(need[1] * output.height)
    m = f"ceil(max({wide}/iw,{high}/ih)-{_num(OVERSAMPLE_SLACK)})"
    if cap is not None:
        m = f"min({m},floor({cap}*sqrt({output.width * output.height}/(iw*ih))))"
    return f"scale=w='iw*max(1,{m})':h='ih*max(1,{m})':flags=bicubic,"


def _checked_oversample(value: Union[int, float, str]) -> Union[int, str]:
    """``"auto"``, or a positive whole number as an ``int`` (``2.0`` and numpy's are fine)."""
    if isinstance(value, str) and value == "auto":
        return value
    if not is_whole(value) or value < 1:
        raise MotionError(
            f"oversample must be 'auto' or a positive whole number, got {value!r}"
        )
    return int(value)


def compile_motion(
    keyframes: Sequence[Keyframe],
    *,
    output: Optional[Size] = None,
    fps: Optional[float] = None,
    aspect_tolerance: float = ASPECT_TOLERANCE,
    oversample: Union[int, float, str] = 1,
    source: Optional[Size] = None,
) -> str:
    """A camera path to an ffmpeg fragment, filter chosen by what the path does.

    The one entry point. Which filter is not a caller's decision, because it is
    not a matter of taste — it follows from whether the window's size varies,
    and getting it wrong is a configure-time error or a silent retime.

    A static window needs no clock:

    >>> compile_motion([Keyframe(0, Window(0, 0, 0.5, 0.5))])
    "crop=w='iw*0.5':h='ih*0.5':x='iw*0':y='ih*0'"

    A pan compiles to ``crop`` and needs nothing else:

    >>> print(compile_motion([
    ...     Keyframe(0.0, Window(0.0, 0.0, 0.5, 1.0)),
    ...     Keyframe(2.0, Window(0.5, 0.0, 0.5, 1.0)),
    ... ]))
    setpts=PTS-STARTPTS,crop=w='iw*0.5':h='ih*1':x='iw*(0+(0.5)*min(max((t-0)/2,0),1))':y='ih*0'

    A pan given a delivery size is scaled to it, because ``crop`` otherwise
    emits the window's own odd-numbered pixel size and the encoder refuses:

    >>> compile_motion(
    ...     [Keyframe(0.0, Window(0.0, 0.0, 0.5, 1.0)),
    ...      Keyframe(2.0, Window(0.5, 0.0, 0.5, 1.0))],
    ...     output=Size(1280, 720),
    ... ).endswith(",scale=1280:720")
    True

    A zoom compiles to ``zoompan``, and must be told the delivery size and the
    source's rate:

    >>> fragment = compile_motion(
    ...     [Keyframe(0, Window.full()), Keyframe(3, Window(0.1, 0.1, 0.8, 0.8))],
    ...     output=Size(1280, 720), fps=25,
    ... )
    >>> fragment.startswith("zoompan=d=1:s=1280x720:fps=25:")
    True

    A zooming path whose windows are not the source's shape — the Ken Burns
    case, a 4:3 still delivered at 16:9 — is **reframed** rather than refused:
    a static crop to the windows' aspect is emitted first, and the motion runs
    inside it. See :func:`reframe`.

    >>> compile_motion(
    ...     [Keyframe(0.0, Window(0.0, 0.2, 1.0, 0.5)),
    ...      Keyframe(2.0, Window(0.1, 0.3, 0.8, 0.4))],
    ...     output=Size(1920, 1080), fps=25,
    ... ).startswith("crop=")
    True

    A slow move can be **oversampled** (looks#84): both filters round their window to whole
    input pixels, so a move under a pixel per frame judders. ``oversample="auto"`` puts a
    ``scale`` ahead of the filter when some moving segment is slow, by the smallest whole
    number that brings each step under half an output pixel, or as near as an input
    :data:`MAX_AUTO_OVERSAMPLE` times the delivery size gets. A whole number asks for an
    input of about that many times the delivery size, slow or not, and nothing is added
    when the source already has it. The enlarged input is what it costs.

    Give ``source``, the size of the incoming frame, when it is known: "slow" is then
    judged in its own pixels rather than taking it to be about the delivery size.

    The default is ``1`` (off) for now: the scale makes even an unmoved frame differ
    slightly from the source, and consumers assert on the fragment's shape.

    On 4:2:0 input both filters round to EVEN pixels (measured on 9.0.1: 24 px over 48
    frames is 23 steps on ``yuv444p`` and 11 on ``yuv420p``). An oversampled pan asks
    ``crop`` for ``exact``; ``zoompan`` has no such option, so a zoom's steps are twice
    what ``"auto"`` counts on, and a larger number helps.

    >>> push = [Keyframe(0, Window.full()), Keyframe(10, Window(0.035, 0.035, 0.93, 0.93))]
    >>> slow = compile_motion(
    ...     push, output=Size(1920, 1080), fps=24, oversample="auto", source=Size(1920, 1080)
    ... )
    >>> slow.startswith("scale=iw*3:ih*3:flags=bicubic,zoompan=")
    True

    A pan is oversampled only when it has an ``output`` to come back down to; ``"auto"``
    also needs ``fps`` to tell how slow it is, and leaves the pan alone without them.

    Raises:
        MotionError: If a zoom is asked for without ``output`` and ``fps``.
            They are not defaultable: ``zoompan``'s own ``fps`` default retimes
            the clip, and there is no honest guess for a delivery size. Also if
            ``oversample`` is neither ``"auto"`` nor a positive whole number, or
            forces a factor on a pan that has no ``output``.
    """
    frames = _check(keyframes)
    oversample = _checked_oversample(oversample)

    def scaled(path, size: Optional[Size]) -> str:
        """The scale ahead of the filter that runs ``path`` over a ``size`` frame."""
        if oversample == 1:
            return ""
        if oversample == "auto":
            need, cap = _slow_need(path, size or output, fps), MAX_AUTO_OVERSAMPLE
        else:
            need, cap = _forced_need(path, oversample), None
        return _oversample_filter(need, output=output, source=size, cap=cap)

    if not zooms(frames):
        fragment = crop_fragment(frames)
        moving = not is_static(frames)
        if moving and output is None and oversample not in (1, "auto"):
            raise MotionError(
                "oversampling a pan needs output: the pan runs over an enlarged frame, "
                "and there is no delivery size to bring it back down to"
            )
        judged = output is not None and (oversample != "auto" or fps is not None)
        if moving and judged:
            enlarge = scaled(frames, source)
            if enlarge:
                # `exact`: on 4:2:0 `crop` otherwise rounds to EVEN pixels
                fragment = f"{enlarge}{fragment}:exact=1"
        if output is not None:
            # `crop` emits the window's own pixel size, which is arbitrary: a
            # drift over a 640x480 source emitted 575x431 and libx264 refused
            # it outright ("width not divisible by 2"). Scaling to the delivery
            # size is what every caller wants anyway, and doing it here means no
            # consumer has to rediscover that failure.
            fragment += f",scale={output.width}:{output.height}"
        return fragment
    missing = [
        name for name, value in (("output", output), ("fps", fps)) if value is None
    ]
    if missing:
        raise MotionError(
            f"this path zooms, so it compiles to `zoompan`, which needs "
            f"{' and '.join(missing)}. Neither is defaultable: zoompan's own "
            "fps default silently retimes the clip, and a delivery size cannot "
            "be guessed."
        )
    assert output is not None and fps is not None  # narrowed by `missing`
    crop, moved = reframe(frames, aspect_tolerance=aspect_tolerance)
    fragment = zoompan_fragment(
        moved, output=output, fps=fps, aspect_tolerance=aspect_tolerance
    )
    if crop is None:
        return scaled(moved, source) + fragment
    cropped = source and Size(
        max(1, round(source.width * crop.w)), max(1, round(source.height * crop.h))
    )
    reframing = crop_fragment([Keyframe(moved[0].t, crop)])
    return f"{reframing},{scaled(moved, cropped)}{fragment}"
