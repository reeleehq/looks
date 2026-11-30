"""The ``region`` effect (issue #78): an effect inside a tracked box, on decoded pixels."""

import shutil
import subprocess

import pytest

from looks import ClipSpec, Effect, Look, compile_look, vf
from looks.environment import probe
from looks.region import RegionError, region_condition, region_schedule

SIZE = 64
FPS = 10
CLIP = ClipSpec(width=SIZE, height=SIZE, fps=FPS)
SOURCE = f"testsrc2=size={SIZE}x{SIZE}:rate={FPS}:d=3"
#: One box at t=0, covering the middle half, held 0.25 s (the default).
BOX = [(0, 0.25, 0.25, 0.5, 0.5)]


@pytest.fixture(scope="module")
def env():
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg not on PATH")
    e = probe()
    if not e.available:
        pytest.skip("ffmpeg not usable")
    return e


def _frames(env, fragment):
    argv = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", SOURCE]
    if fragment:
        argv += ["-vf", fragment]
    argv += ["-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    out = subprocess.run(argv, capture_output=True, check=True).stdout
    size = SIZE * SIZE * 3
    return [out[i : i + size] for i in range(0, len(out), size)]


def _changed(a: bytes, b: bytes) -> set[tuple[int, int]]:
    return {
        (i // 3 % SIZE, i // 3 // SIZE) for i in range(len(a)) if a[i] != b[i]
    }


def _region(env, **params):
    effect = Effect(name="region", params={"regions": BOX, "cell": 8, **params})
    return vf(compile_look(Look(steps=(effect,)), clip=CLIP, env=env))


def test_only_the_box_is_processed_while_it_holds(env):
    plain = _frames(env, "")
    got = _frames(env, _region(env))
    changed = _changed(plain[0], got[0])
    assert changed, "the box was not pixelated"
    xs = [x for x, _ in changed]
    ys = [y for _, y in changed]
    assert min(xs) >= SIZE // 4 and max(xs) < 3 * SIZE // 4
    assert min(ys) >= SIZE // 4 and max(ys) < 3 * SIZE // 4


def test_a_frame_with_no_box_is_treated_whole(env):
    plain = _frames(env, "")
    got = _frames(env, _region(env))
    # frame 20 (t=2 s) is past the hold: the whole frame is the region
    assert len(_changed(plain[20], got[20])) > SIZE * SIZE * 0.8


@pytest.mark.parametrize("mode", ["blur", "fill"])
def test_other_modes_stay_inside_the_box(env, mode):
    plain = _frames(env, "")
    got = _frames(env, _region(env, mode=mode))
    changed = _changed(plain[0], got[0])
    assert changed and all(SIZE // 4 <= x < 3 * SIZE // 4 for x, _ in changed)


def test_union_pad_and_floor_grow_the_box():
    (one,) = region_schedule([(0, 0.4, 0.4, 0.1, 0.1)])
    assert one[2] == pytest.approx((0.4, 0.4, 0.5, 0.5))
    (padded,) = region_schedule([(0, 0.4, 0.4, 0.1, 0.1)], pad=0.1)
    assert padded[2] == pytest.approx((0.3, 0.3, 0.6, 0.6))
    (floored,) = region_schedule([(0, 0.4, 0.4, 0.1, 0.1)], min_size=0.3)
    assert floored[2] == pytest.approx((0.3, 0.3, 0.6, 0.6))
    rows = [(0, 0.1, 0.1, 0.1, 0.1), (1, 0.8, 0.8, 0.1, 0.1)]
    union = region_schedule(rows, union_s=1)
    assert union[0][2] == union[1][2] == pytest.approx((0.1, 0.1, 0.9, 0.9))


def test_gaps_and_the_edges_fail_closed():
    schedule = region_schedule(
        [(1, 0.1, 0.1, 0.1, 0.1), (3, 0.1, 0.1, 0.1, 0.1)], max_gap_s=0.5
    )
    assert [(a, b) for a, b, _ in schedule] == [(1.0, 1.5), (3.0, 3.5)]
    condition = region_condition(schedule)
    assert condition.count(",1)") + condition.count(",1,") >= 2  # whole-frame leaves


@pytest.mark.parametrize(
    "bad", [[], [(0, 0, 0, 1)], [(0, 0, 0, -1, 1)], [(0, 0, 0, 1, 1), (0, 0, 0, 1, 1)]]
)
def test_malformed_regions_are_refused(bad):
    with pytest.raises(RegionError):
        region_schedule(bad)
