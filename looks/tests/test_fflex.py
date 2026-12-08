"""The filtergraph parse beside the escape (reeleehq/looks#68).

Pins carried from muvid's gate: both escape mechanisms, both levels, the
positional-slot rule, and that reading inverts :func:`escape_filter_value`.
"""

import pytest

from looks.ffmpeg import escape_filter_value, split_filters
from looks.fflex import (
    FilterSyntaxError,
    filter_names,
    first_unescaped,
    links,
    options,
    significant,
    split_significant,
    strip_unescaped,
    unquote,
)

VALUES = [
    "plain",
    "a,b",
    "a:b",
    "it's",
    "back\\slash",
    "[x];y",
    "mix ,:'[]; \\ end",
    "",
    "/tmp/with space/a,b:c.cube",
    "trailing\\",
    "'",
    "\\'",
    " lead",
    "trail ",
    "  ",
    "\t tab and newline\n",
    " a,b:c ",
    "trail\\ ",
    "line\nbreak",
    "caf\u00e9 \u2603",
    "  padded  ",
]


@pytest.mark.parametrize("value", VALUES)
def test_reading_inverts_the_escape(value):
    """One package, both directions: what escape_filter_value writes, the parse reads back."""
    text = f"lut3d=file={escape_filter_value(value)}:interp=nearest"
    ((name, args),) = links(text)
    assert name == "lut3d"
    opts, overflow = options(args, ("file", "interp"))
    assert overflow == []
    assert unquote(opts["file"]) == value
    assert opts["interp"] == "nearest"


@pytest.mark.parametrize("value", [v for v in VALUES if v])
def test_an_escaped_value_never_splits_the_chain(value):
    chain = f"lut3d=file={escape_filter_value(value)},hue=s=0"
    assert filter_names(chain) == ["lut3d", "hue"]
    assert len(split_filters(chain)) == 2


def test_both_escape_mechanisms_are_syntax_hiding():
    assert split_filters("crop=x='min(a,b)',hue=s=0") == [
        "crop=x='min(a,b)'",
        "hue=s=0",
    ]
    assert split_filters(r"crop=x=min(a\,b),hue=s=0") == [
        r"crop=x=min(a\,b)",
        "hue=s=0",
    ]


@pytest.mark.parametrize("bad", ["hue='open", "hue=s=0\\"])
def test_an_unclosed_fragment_is_a_syntax_error_not_a_character_to_refuse(bad):
    with pytest.raises(FilterSyntaxError):
        list(significant(bad))
    with pytest.raises(ValueError):
        split_filters(bad)


def test_a_graph_escaped_colon_is_a_separator_at_the_option_level():
    """Reading one level where ffmpeg reads two lets this through as one value."""
    opts, _ = options(r"interp=nearest\:file=/elsewhere.cube", ("file",))
    assert opts == {"interp": "nearest", "file": "/elsewhere.cube"}


def test_a_bare_argument_after_a_named_one_is_overflow_never_a_later_slot():
    """ffmpeg 9.0.1 refuses ``scale=w=100:8000`` and 6.1.6 reads 100x8000, so no reading is safe."""
    opts, overflow = options("w=100:8000", ("w", "h"))
    assert opts == {"w": "100"}
    assert overflow == [("8000", True)]
    # positional first is fine, and a bare argument past the last slot is reported too
    assert options("100:h=8000", ("w", "h"))[0] == {"w": "100", "h": "8000"}
    assert options("64:48:0:0:black", ("w", "h", "x", "y"))[1] == [("black", False)]


def test_an_empty_argument_list_declares_nothing():
    assert options("", ("w", "h")) == ({}, [])


def test_only_ffmpegs_own_whitespace_is_trimmed():
    assert strip_unescaped("  hue  ") == "hue"
    assert strip_unescaped("hue\\ ") == "hue\\ "  # the escaped space stays
    assert filter_names("hue =s=0") == ["hue"]


def test_names_resolve_through_unquote_and_instance_labels():
    assert filter_names(r"\m\e\t\a\d\a\t\a=mode=print") == ["metadata"]
    assert filter_names("hue@grade=s=0") == ["hue"]


def test_first_unescaped_sees_only_syntax():
    assert first_unescaped(r"lut3d=file=a\[b\].cube", "[];") is None
    assert first_unescaped("lut3d=file='a[b].cube'", "[];") is None
    assert first_unescaped("[0:v]scale=2", "[];") == "["


def test_split_significant_is_the_one_splitter_for_both_levels():
    assert split_significant("w='min(iw,2)':h=100", ":") == ["w='min(iw,2)'", "h=100"]


def test_a_quoted_comma_survives_gating():
    """The regression: the old splitter cut inside a quoted expression."""
    from looks.ffmpeg import gated
    from looks.spec import Span

    out = gated("lutyuv=y='clip(val+80,0,255)'", Span(1.0, 2.0))
    assert out == "lutyuv=y='clip(val+80,0,255)':enable='between(t,1,2)'"


def test_an_unclosed_fragment_is_refused_by_vf_with_a_message_not_a_character():
    import dataclasses

    from looks import probe
    from looks.compile import compile_look
    from looks.ffmpeg import FfmpegBackendError, vf
    from looks.spec import ClipSpec, Effect, Look

    env = probe()
    if not env.available:
        pytest.skip("ffmpeg not usable (compiling a plan probes the binary)")
    clip = ClipSpec(width=320, height=240, fps=10, color_space="bt709")
    plan = compile_look(
        Look(steps=(Effect(name="blur", params={"sigma": 2}),)),
        clip=clip,
        env=env,
    )
    for bad in ("hue='open", "hue=s=0\\"):
        step = dataclasses.replace(plan.steps[0], payload={"filter": bad})
        with pytest.raises(FfmpegBackendError, match="not closed"):
            vf(dataclasses.replace(plan, steps=(step,)))


@pytest.mark.parametrize("value", ["  padded  ", " lead", "trail "])
@pytest.mark.parametrize("tail", ["", ":interp=nearest"])
def test_ffmpeg_itself_keeps_whitespace_at_the_ends_of_an_escaped_value(value, tail):
    """Both of ffmpeg's parsers trim unescaped whitespace at a token's ends, so a value
    with a leading or trailing space must arrive whole (here: lut3d names the file it
    could not open). The lexer above does not model that trimming, so ffmpeg is the judge."""
    import shutil
    import subprocess

    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg not on PATH")
    graph = f"lut3d=file={escape_filter_value(value)}{tail}"
    run = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", "-f", "lavfi", "-i",
         "color=c=red:s=16x16:d=0.04", "-vf", graph, "-f", "null", "-"],
        capture_output=True, text=True, timeout=60,
    )  # fmt: skip
    assert f"] {value}: No such file or directory" in run.stderr, run.stderr[-400:]
