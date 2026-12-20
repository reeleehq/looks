# looks.ffmpeg

The ffmpeg backend: filter strings, escaping, and the first effects.

This is where a `Step`’s payload becomes text another process will parse, which
is the whole reason the escaping in here is not a detail. Everything else in the
package produces data; this module produces a *string handed to a parser*, and
the flagship effect takes a caller-supplied file path.

### Escaping, and why once is not enough

ffmpeg unescapes a filter option **twice**. The filtergraph parser reads the
whole graph first, splitting on `,` `;` `[` `]` and consuming one layer
of quoting; only then is each surviving per-filter argument split into options
on `:`, consuming a second. So escaping runs in the **mirror order** — option
level first, graph level over that result — and each ffmpeg pass peels off
exactly one layer.

Ported from `muvid.visualize.canvas.escape_filter_value`, with its recorded
negative kept: **\`\`%\`\` is deliberately not escaped.** Neither parser treats it
as special, so `\%` was simply unescaped back to `%` and escaping it never
did anything. `drawtext`’s `%{...}` expansion is a third level belonging to
one filter’s `text` option, and is out of scope for a general escaper.

Verified here rather than inherited: `-vf "lut3d=file=id,with:comma.cube"`
fails, and the escaped form works.

### LGPL first, and the alternate says why

Where an effect has both a GPL-gated and an LGPL implementation, \*\*both are
registered\*\* and the LGPL one carries the lower `preference`. That is not a
licence judgement made here — the registry records what exists and a
[`Policy`](looks.licence.html.md#looks.licence.Policy) refuses at selection — it is an ordering, so that
a caller who never thinks about licences gets the portable answer by default and
a caller who needs the GPL one can still pin it.

`eq` is the case worth naming: the obvious grade filter is GPL-only, three of
its jobs have LGPL substitutes in the same binary, and `muvid` ships a single
`eq=` for a cosmetic dim. That one filter call is the concrete argument for
this package existing.

### What is deliberately absent

No encoder arguments, no output file, no process. A payload here is a filter
fragment and nothing more — the moment this module grows an opinion about
`-c:v` it has become the second muvid, and the `-f null -` invariant that
keeps the package honest would have nothing left to protect.

### Module Attributes

| [`OPTION_LEVEL_SPECIALS`](#looks.ffmpeg.OPTION_LEVEL_SPECIALS)      | Characters the **option** parser gives meaning to, within one filter's arguments.                                                                                                                                                |
|-----------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| [`GRAPH_LEVEL_SPECIALS`](#looks.ffmpeg.GRAPH_LEVEL_SPECIALS)       | Characters the **filtergraph** parser gives meaning to across the graph: `,` chains, `;` separates, `[]` delimit pad labels, `\\` and `'` do that parser's quoting.                                                              |
| [`EDGE_WHITESPACE`](#looks.ffmpeg.EDGE_WHITESPACE)            | What ffmpeg's `av_get_token` trims from both ends of a token unless escaped.                                                                                                                                                     |
| [`RGB_DOMAIN_FILTERS`](#looks.ffmpeg.RGB_DOMAIN_FILTERS)         | Filters that only take RGB, so ffmpeg converts YUV to RGB and back around them.                                                                                                                                                  |
| [`YUV_DOMAIN_FILTERS`](#looks.ffmpeg.YUV_DOMAIN_FILTERS)         | Filters that only take YUV (or gray), so ffmpeg converts an RGB input to YUV and back around them, with a matrix nothing declares: the mirror of [`RGB_DOMAIN_FILTERS`](#looks.ffmpeg.RGB_DOMAIN_FILTERS), issue #56. |
| [`RGB_RUN`](#looks.ffmpeg.RGB_RUN)                    | The two kinds of run `vf` wraps in the clip's colour matrix.                                                                                                                                                                     |
| [`YUV_RUN`](#looks.ffmpeg.YUV_RUN)                    | The two kinds of run `vf` wraps in the clip's colour matrix.                                                                                                                                                                     |
| [`RGB_ONLY_IMPL_VERSION`](#looks.ffmpeg.RGB_ONLY_IMPL_VERSION)      | The version of an implementation that sits in an RGB-only run.                                                                                                                                                                   |
| [`YUV_ONLY_IMPL_VERSION`](#looks.ffmpeg.YUV_ONLY_IMPL_VERSION)      | The version of a YUV-only implementation, since `vf` declares the matrix around it on an RGB clip (issue #56), which moves that clip's pixels.                                                                                   |
| [`LUTYUV_FIXED_REVISION`](#looks.ffmpeg.LUTYUV_FIXED_REVISION)      | The revision of an implementation whose `lutyuv` became depth-independent and stopped clamping chroma (issue #63): its pixels moved on clips above 8 bits and on chroma outside 16..240.                                         |
| [`CONTRAST_PIVOT_8BIT`](#looks.ffmpeg.CONTRAST_PIVOT_8BIT)        | the mid grey `eq` turns about.                                                                                                                                                                                                   |
| [`LUTYUV_DEPTH_SCALE`](#looks.ffmpeg.LUTYUV_DEPTH_SCALE)         | 1, 4, 16, 256 at 8, 10, 12, 16 bits.                                                                                                                                                                                             |
| [`LUTYUV_CHROMA_UNTOUCHED`](#looks.ffmpeg.LUTYUV_CHROMA_UNTOUCHED)    | `lutyuv`'s chroma left as it is.                                                                                                                                                                                                 |
| [`SETSAR_MAX`](#looks.ffmpeg.SETSAR_MAX)                 | `setsar`'s largest allowed rational term.                                                                                                                                                                                        |
| [`LABEL_NAMESPACE`](#looks.ffmpeg.LABEL_NAMESPACE)            | Prefix of the pad labels a branching effect uses internally, so they stay clear of a host's own (`[a]`, `[bg]`: note 05, label rule 2).                                                                                          |
| [`RIPPLE_HARMONIC`](#looks.ffmpeg.RIPPLE_HARMONIC)            | Weight of the second horizontal harmonic against the first.                                                                                                                                                                      |
| [`RIPPLE_SPEEDS`](#looks.ffmpeg.RIPPLE_SPEEDS)              | Phase speeds of the two horizontal harmonics, radians per second.                                                                                                                                                                |
| [`RIPPLE_VERTICAL`](#looks.ffmpeg.RIPPLE_VERTICAL)            | Vertical wander, as a fraction of the horizontal amplitude.                                                                                                                                                                      |
| [`RIPPLE_VERTICAL_WAVELENGTH`](#looks.ffmpeg.RIPPLE_VERTICAL_WAVELENGTH) | Wavelength of the vertical wander along x, as a fraction of the width.                                                                                                                                                           |
| [`RIPPLE_VERTICAL_SPEED`](#looks.ffmpeg.RIPPLE_VERTICAL_SPEED)      | Phase speed of the vertical wander, radians per second.                                                                                                                                                                          |
| [`RIPPLE_BLOOM_SIGMA`](#looks.ffmpeg.RIPPLE_BLOOM_SIGMA)         | The bloom's blur, as a fraction of the frame's height (14 px at 576).                                                                                                                                                            |
| [`RIPPLE_BLOOM_GAIN`](#looks.ffmpeg.RIPPLE_BLOOM_GAIN)          | a luma gain, and a lift as a fraction of `lutyuv`'s `maxval`.                                                                                                                                                                    |
| [`RIPPLE_BLOOM_PLANES`](#looks.ffmpeg.RIPPLE_BLOOM_PLANES)        | luma and both chroma, never alpha, so a transparent edge is not softened by the glow.                                                                                                                                            |

### Functions

| [`escape_filter_value`](#looks.ffmpeg.escape_filter_value)(value)     | Escape a value for use as a filter option inside a filtergraph.               |
|---------------------------------------------------------------------------------|-------------------------------------------------------------------------------|
| [`filter_string`](#looks.ffmpeg.filter_string)(name[, options]) | One filter, with its options escaped.                                         |
| [`gated`](#looks.ffmpeg.gated)(fragment, at)            | Restrict a fragment to a span, using ffmpeg's own timeline support.           |
| [`has_scale_matrix`](#looks.ffmpeg.has_scale_matrix)(color_space)  | Whether a declared colour space names a matrix `scale` knows.                 |
| [`is_rgb_domain`](#looks.ffmpeg.is_rgb_domain)(filters)         | Whether any of these ffmpeg filters only takes RGB.                           |
| [`is_rgb_pix_fmt`](#looks.ffmpeg.is_rgb_pix_fmt)(pix_fmt)        | Whether a pixel format is RGB; an undeclared one reads as not.                |
| [`is_yuv_domain`](#looks.ffmpeg.is_yuv_domain)(filters)         | Whether any of these ffmpeg filters only takes YUV.                           |
| [`matrix_wrap`](#looks.ffmpeg.matrix_wrap)(clip)              | The `scale` that makes a YUV<->RGB conversion use the clip's own matrix.      |
| [`register_defaults`](#looks.ffmpeg.register_defaults)([registry])  | Register the built-in ffmpeg effects.                                         |
| [`split_filters`](#looks.ffmpeg.split_filters)(fragment)        | A chain into its filters, splitting on the commas ffmpeg reads as separators. |
| [`vf`](#looks.ffmpeg.vf)(plan, \*[, gate])           | A whole plan as one `-vf` fragment: input-index-free, splice-ready.           |

### Exceptions

| [`FfmpegBackendError`](#looks.ffmpeg.FfmpegBackendError)   | A step that cannot be expressed as a filter fragment.   |
|-----------------------------------------------------------------------|---------------------------------------------------------|

### looks.ffmpeg.CONTRAST_PIVOT_8BIT *= 128*

the mid grey `eq` turns about.

* **Type:**
  Contrast’s pivot in 8-bit code values

### looks.ffmpeg.EDGE_WHITESPACE *= ' \\n\\t\\r'*

What ffmpeg’s `av_get_token` trims from both ends of a token unless escaped.

### *exception* looks.ffmpeg.FfmpegBackendError

Bases: [`SpecError`](looks.spec.html.md#looks.spec.SpecError)

A step that cannot be expressed as a filter fragment.

### looks.ffmpeg.GRAPH_LEVEL_SPECIALS *= ('\\\\', "'", ',', ';', '[', ']')*

Characters the **filtergraph** parser gives meaning to across the graph:
`,` chains, `;` separates, `[]` delimit pad labels, `\\` and `'`
do that parser’s quoting.

### looks.ffmpeg.LABEL_NAMESPACE *= 'lk_'*

Prefix of the pad labels a branching effect uses internally, so they stay
clear of a host’s own (`[a]`, `[bg]`: note 05, label rule 2).

### looks.ffmpeg.LUTYUV_CHROMA_UNTOUCHED *= {'u': 'val', 'v': 'val'}*

`lutyuv`’s chroma left as it is. Its defaults are `clipval`, which clamp
chroma to 16..240 even when only `y` is given (issue #63).

### looks.ffmpeg.LUTYUV_DEPTH_SCALE *= 'pow(2,round(log(maxval+1)/log(2))-8)'*

1, 4, 16, 256 at 8, 10, 12,
16 bits. `lutyuv` names no bit depth, and `maxval` is 235 scaled to the
depth on a limited format but 255 on a `yuvj` one (and on gray, which
ffmpeg converts to `yuvj444p` for it), so the depth is read off it rounded:
exact on every format `lutyuv` takes, 8 to 16 bits, both builds. A ratio
such as `maxval/235` is not: 1.085 on `yuvj`.

* **Type:**
  A `lutyuv` expression for `2**(depth - 8)`

### looks.ffmpeg.LUTYUV_FIXED_REVISION *= '1'*

The revision of an implementation whose `lutyuv` became depth-independent
and stopped clamping chroma (issue #63): its pixels moved on clips above
8 bits and on chroma outside 16..240. A revision is appended to the
domain’s version (“2.1”), so a later bump of the domain still moves it.

### looks.ffmpeg.OPTION_LEVEL_SPECIALS *= ('\\\\', "'", ':')*

Characters the **option** parser gives meaning to, within one filter’s
arguments. Must lead with `\\`: the backslashes introduced for the later
characters must not themselves be escaped by the `\\` pass.

### looks.ffmpeg.RGB_DOMAIN_FILTERS *= frozenset({'ciescope', 'colorbalance', 'colorchannelmixer', 'colorcontrast', 'colorhold', 'colorkey', 'colorlevels', 'colortemperature', 'curves', 'dctdnoiz', 'despill', 'elbg', 'epx', 'exposure', 'grayworld', 'greyedge', 'histeq', 'hqx', 'huesaturation', 'lut1d', 'lut3d', 'lutrgb', 'normalize', 'palettegen', 'photosensitivity', 'rgbashift', 'selectivecolor', 'stereo3d', 'super2xsai', 'tonemap', 'vibrance', 'xbr'})*

Filters that only take RGB, so ffmpeg converts YUV to RGB and back around
them. On ffmpeg 6.1 that auto-inserted conversion ignores the colour tags:
a flat BT.709 frame lost about 7 luma through any of these, a colour test
pattern 6.4 mean luma (against 0.16 on ffmpeg 9), issue #29. A YUV-capable
filter (`lutyuv`, `gblur`) is untouched by it and so is not listed.

### looks.ffmpeg.RGB_ONLY_IMPL_VERSION *= '2'*

The version of an implementation that sits in an RGB-only run.

### looks.ffmpeg.RGB_RUN *= 'rgb'*

The two kinds of run `vf` wraps in the clip’s colour matrix.

### looks.ffmpeg.RIPPLE_BLOOM_GAIN *= 1.15*

a luma gain, and a lift as a fraction of
`lutyuv`’s `maxval`. That is nominal white, 235 at 8 bits and 940 at 10
whatever the range tag (measured on 9.0 and 6.1), so the lift is the same
proportion at any depth.

* **Type:**
  The bloom’s brightening

### looks.ffmpeg.RIPPLE_BLOOM_PLANES *= 7*

luma and both chroma, never alpha, so a
transparent edge is not softened by the glow.

* **Type:**
  `gblur` planes for the bloom

### looks.ffmpeg.RIPPLE_BLOOM_SIGMA *= 0.024305555555555556*

The bloom’s blur, as a fraction of the frame’s height (14 px at 576).

### looks.ffmpeg.RIPPLE_HARMONIC *= 0.45*

Weight of the second horizontal harmonic against the first.

### looks.ffmpeg.RIPPLE_SPEEDS *= (7, -11)*

Phase speeds of the two horizontal harmonics, radians per second. Opposite
signs, so the pattern churns rather than scrolls.

### looks.ffmpeg.RIPPLE_VERTICAL *= 0.35*

Vertical wander, as a fraction of the horizontal amplitude.

### looks.ffmpeg.RIPPLE_VERTICAL_SPEED *= 5*

Phase speed of the vertical wander, radians per second.

### looks.ffmpeg.RIPPLE_VERTICAL_WAVELENGTH *= 0.13671875*

Wavelength of the vertical wander along x, as a fraction of the width.

### looks.ffmpeg.SETSAR_MAX *= 2147483647*

`setsar`’s largest allowed rational term. Its default of 100 rewrites any
SAR with a bigger term (118/81 -> 67/46, 1001/1000 -> 1/1).

### looks.ffmpeg.YUV_DOMAIN_FILTERS *= frozenset({'bbox', 'blackdetect', 'blackframe', 'chromahold', 'chromakey', 'chromanr', 'chromashift', 'codecview', 'colorcorrect', 'colorize', 'cover_rect', 'dedot', 'deflicker', 'deshake', 'eq', 'fftfilt', 'framerate', 'geq', 'hqdn3d', 'hsvhold', 'hsvkey', 'hue', 'idet', 'interlace', 'lumakey', 'lutyuv', 'mcdeint', 'mestimate', 'minterpolate', 'monochrome', 'ocr', 'owdenoise', 'pullup', 'readeia608', 'readvitc', 'repeatfields', 'sab', 'showpalette', 'signalstats', 'siti', 'smartblur', 'swapuv', 'tiltandshift', 'tinterlace', 'unsharp', 'uspp', 'vmafmotion'})*

Filters that only take YUV (or gray), so ffmpeg converts an RGB input to
YUV and back around them, with a matrix nothing declares: the mirror of
[`RGB_DOMAIN_FILTERS`](#looks.ffmpeg.RGB_DOMAIN_FILTERS), issue #56. Measured on 6.1 and 9.0 by sweeping
every V->V filter with default arguments on an rgb24 source and reading its
`auto_scale` line (`test_yuv_domain_filters.py` repeats the sweep). The cost
of the undeclared matrix is small, an identity round trip moved 1/255, but a
luma operation then acts on BT.601 luma whatever the clip says. Listed for
the union of both builds.
`geq` is listed because it takes YUV when given lum=/cb=/cr= expressions,
which is the form an implementation here emits (`ripple`); one that emits
r=/g=/b= declares `rgb_only=True`, which wins.

### looks.ffmpeg.YUV_ONLY_IMPL_VERSION *= '2'*

The version of a YUV-only implementation, since `vf` declares the matrix
around it on an RGB clip (issue #56), which moves that clip’s pixels.

### looks.ffmpeg.YUV_RUN *= 'yuv'*

The two kinds of run `vf` wraps in the clip’s colour matrix.

### looks.ffmpeg.escape_filter_value(value)

Escape a value for use as a filter option inside a filtergraph.

```pycon
>>> escape_filter_value("plain.cube")
'plain.cube'
```

A comma would end the filter and a colon would end the option, so both are
escaped twice — once for each parser that will read them:

```pycon
>>> escape_filter_value("id,with:comma.cube")
'id\\,with\\\\:comma.cube'
```

`%` is left alone, on purpose — neither parser treats it as special, so
escaping it only produced a backslash that was unescaped away again:

```pycon
>>> escape_filter_value("100%.cube")
'100%.cube'
```

Whitespace at either end would be trimmed by both parsers, so it is escaped
at both levels; whitespace inside the value is kept as it is:

```pycon
>>> escape_filter_value(" my lut.cube ")
'\\\\ my lut.cube\\\\\\ '
```

(The leading space follows `file=`, so the graph parser does not trim it; only
the option parser does. The trailing one can end the whole argument string.)

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.ffmpeg.filter_string(name, options=None)

One filter, with its options escaped.

```pycon
>>> filter_string("gblur", {"sigma": 2})
'gblur=sigma=2'
>>> filter_string("null")
'null'
```

A path with a comma in it survives, which is the whole point:

```pycon
>>> filter_string("lut3d", {"file": "a,b.cube"})
'lut3d=file=a\\,b.cube'
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.ffmpeg.gated(fragment, at)

Restrict a fragment to a span, using ffmpeg’s own timeline support.

```pycon
>>> gated("gblur=sigma=2", None)
'gblur=sigma=2'
>>> gated("gblur=sigma=2", Span(1.0, 3.5))
"gblur=sigma=2:enable='between(t,1,3.5)'"
```

A fragment of several filters is gated **per filter**, because `enable` is
an option on a filter and not on a chain — writing it once at the end would
gate only the last one, silently:

```pycon
>>> gated("scale=2:2,crop=1:1", Span(0.0, 1.0))
"scale=2:2:enable='between(t,0,1)',crop=1:1:enable='between(t,0,1)'"
```

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)

### looks.ffmpeg.has_scale_matrix(color_space)

Whether a declared colour space names a matrix `scale` knows.

The one predicate behind both the compile-time refusal (rule 22) and
[`matrix_wrap()`](#looks.ffmpeg.matrix_wrap): `"unknown"` (what ffprobe prints for an untagged
stream) and any other unmapped name is *not* a declaration.

```pycon
>>> has_scale_matrix("bt709")
True
>>> has_scale_matrix("unknown")
False
>>> has_scale_matrix(None)
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### looks.ffmpeg.is_rgb_domain(filters)

Whether any of these ffmpeg filters only takes RGB.

This is what derives `ImplRef.rgb_only` for the built-ins; the
compiler and [`vf()`](#looks.ffmpeg.vf) read the flag, never this list.

```pycon
>>> is_rgb_domain(("curves",))
True
>>> is_rgb_domain(("gblur",))
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### looks.ffmpeg.is_rgb_pix_fmt(pix_fmt)

Whether a pixel format is RGB; an undeclared one reads as not.

```pycon
>>> is_rgb_pix_fmt("gbrp10le"), is_rgb_pix_fmt("yuv420p"), is_rgb_pix_fmt(None)
(True, False, False)
>>> [is_rgb_pix_fmt(f) for f in ("rgba", "bgr0", "x2rgb10le", "gray", "ya8")]
[True, True, True, False, False]
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### looks.ffmpeg.is_yuv_domain(filters)

Whether any of these ffmpeg filters only takes YUV.

```pycon
>>> is_yuv_domain(("lutyuv",)), is_yuv_domain(("gblur",))
(True, False)
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### looks.ffmpeg.matrix_wrap(clip)

The `scale` that makes a YUV<->RGB conversion use the clip’s own matrix.

Rule 24’s mechanism: declare the matrix instead of trusting ffmpeg to read
the tag. Placed on either side of each run of RGB-only steps, and on an RGB
clip of each run of YUV-only ones (issue #56), it is where that conversion
happens (ffmpeg’s negotiation moves it into the `scale`), and costs
nothing where the two sides already agree.

An RGB clip’s range tag is not passed on: it describes the RGB, and the
YUV in between is limited range, as ffmpeg’s own conversion makes it.
Declared full, `lutyuv` (which clamps chroma to 16..240 whatever the
range) moved an identity contrast by up to 29/255. **Absent** when the
clip does not say its colour space: the conversion is then left to ffmpeg,
which is what it always was. [`looks.compile.compile_look()`](looks.compile.html.md#looks.compile.compile_look) refuses
before this is reached (rule 22), unless the colour was explicitly assumed.

```pycon
>>> from looks.spec import ClipSpec
>>> matrix_wrap(ClipSpec(width=2, height=2, fps=1, color_space="bt709"))
'scale=in_color_matrix=bt709:out_color_matrix=bt709'
>>> matrix_wrap(ClipSpec(width=2, height=2, fps=1, color_space="bt709", color_range="pc"))
'scale=in_color_matrix=bt709:out_color_matrix=bt709:in_range=full:out_range=full'
>>> matrix_wrap(ClipSpec(width=2, height=2, fps=1)) is None
True
```

* **Return type:**
  [`Optional`](https://docs.python.org/3/library/typing.html#typing.Optional)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### looks.ffmpeg.register_defaults(registry=None)

Register the built-in ffmpeg effects. Idempotent per registry.

Called once on `import looks`. Pass your own registry to get an
independent set — the module-level default is the one
[`looks.compile.compile_look()`](looks.compile.html.md#looks.compile.compile_look) uses.

### Examples

```pycon
>>> reg = register_defaults(EffectRegistry())
>>> "saturation" in reg.effects() and "lut3d" in reg.effects()
True
```

Both ways to saturate are registered, and the LGPL one sorts first:

```pycon
>>> [i.impl for i in reg.implementations("saturation")]
['saturation.ffmpeg.colorchannelmixer', 'saturation.ffmpeg.eq']
```

* **Return type:**
  [`EffectRegistry`](looks.registry.html.md#looks.registry.EffectRegistry)

### looks.ffmpeg.split_filters(fragment)

A chain into its filters, splitting on the commas ffmpeg reads as separators.

A comma inside a filter option is escaped (rule 21; this package’s own
[`escape_filter_value()`](#looks.ffmpeg.escape_filter_value) produces it routinely) or sits in a single-quoted
run. Splitting on every comma cuts *inside* an expression: the shipped
`gamma` effect compiles to `lutrgb=r=maxval*pow(val/maxval\,0.833333):...`,
and the naive split turned that into an unparseable chain. This is
[`looks.fflex.split_significant()`](looks.fflex.html.md#looks.fflex.split_significant) on `","`, so it reads a fragment with
the same rules the escaper writes with, **both** of ffmpeg’s escape
mechanisms: backslash and single-quoted run.

```pycon
>>> split_filters("scale=2:2,crop=1:1")
['scale=2:2', 'crop=1:1']
```

An escaped comma stays inside its filter:

```pycon
>>> split_filters(r"lutrgb=r=pow(val\,2),gblur=sigma=1") == [
...     r"lutrgb=r=pow(val\,2)", "gblur=sigma=1"]
True
```

So does a quoted one, which a backslash-only splitter cut in two:

```pycon
>>> split_filters("crop=x='min(a,b)',hue=s=0")
["crop=x='min(a,b)'", 'hue=s=0']
```

An escaped BACKSLASH does not escape the comma after it:

```pycon
>>> split_filters("a=x\\\\,b=y") == ["a=x\\\\", "b=y"]
True
```

* **Raises:**
  [**FilterSyntaxError**](looks.fflex.html.md#looks.fflex.FilterSyntaxError) – (a `ValueError`) when the fragment ends
      inside a quote or on a dangling backslash: it is not a closed chain,
      and would swallow whatever is spliced after it.

### looks.ffmpeg.vf(plan, `*`, gate=True)

A whole plan as one `-vf` fragment: input-index-free, splice-ready.

The seam every consumer asked for is one string — `muvid` splices it into
the filter chain `_render_part` already builds, and that only works if
nothing here names a stream.

Every YUV<->RGB conversion the chain needs is declared in the clip’s matrix
([`matrix_wrap()`](#looks.ffmpeg.matrix_wrap)): around RGB-only steps on any clip, and around
YUV-only ones on an RGB clip (issue #56). An RGB clip that declares no
YUV matrix (`gbr` is the honest tag for one) is not refused for a YUV-only
step, unlike rule 22: ffmpeg then makes both conversions with one guess,
and an identity round trip measured 1/255.

* **Raises:**
  [**FfmpegBackendError**](#looks.ffmpeg.FfmpegBackendError) – If a step’s filter fragment is not lexically closed
      (an open quote or a dangling backslash), if a step is not ffmpeg-backed, or is gated to a
      span its filter cannot honour. The second is why
      [`timeline`](looks.spec.html.md#looks.spec.ImplRef.timeline) exists: `zoompan` and
      `elbg` carry no timeline support, so an `at` on them would be
      accepted by the string and ignored by the binary.
* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)
